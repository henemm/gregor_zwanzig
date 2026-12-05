"""#3571 (S1 von Epic #3090): Kanal-Validator SMS und Premium-SMS (Trip).

SPEC: docs/specs/modules/feat_3571_kanal_pruefung_s1.md (AC-5 bis AC-9, AC-11)

Pruefling: ``.claude/hooks/kanal_validator.py`` als Unterprozess (wie im
Betrieb), Ist-Texte aus dem ECHTEN Renderer (``TripReportFormatter.format_email``
-> ``sms_text`` / ``premium_sms_text``), Konfiguration = das rohe Trip-JSON,
das der Renderer bekam. Soll leitet der Validator selbst aus ``placements.rows``
und dem statischen Register ab. Kein Mock()/patch().

CLI-Vertrag, den diese Tests festschreiben
------------------------------------------
    kanal_validator.py --kanal sms|premium_sms --konfig PFAD
                       (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO])
                       [--sms-text-datei PFAD] [--lang de|en] [--log-dir DIR]

* Exit 0 bestanden, 1 Verstoss (Meldung nennt die betroffene Zeile: Metrik-ID
  oder Kuerzel), 2 Lade-/Argumentfehler.
* ``--kanal premium_sms`` braucht den SMS-Text derselben Sendung als Bezug:
  ``--sms-text-datei`` oder (Mitschrift-Modus) den juengsten ``sms``-Eintrag
  desselben Nutzers. Premium = SMS-Text, oder dessen Neukuerzung auf <= 153
  nach denselben Regeln (``sms_format.md`` §6).
* Mitschrift-Modus: liest nur Eintraege mit ``--user-id`` und ``zeit >= --seit``
  und prueft den juengsten passenden Eintrag des Kanals.
* Jeder Lauf schreibt ``*_kanal_validation.yaml`` (``_validator_log``) nach
  ``--log-dir`` (Standard: der gemeinsame Validator-Log-Ordner).
* SMS hat keine Roh/Einfach-Wahl (#3237); seit #3816 (#3260 S5) steht die
  Bewoelkung immer als Zahl (``CT70@4``), eine Stufe ``CT:SCT`` ist ein Verstoss.
"""
from __future__ import annotations

import ast
import copy
import dataclasses
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from tests.tdd._einstellung_auslieferung_fixtures import (
    STAGE_NAME, TZ, night_weather, segment,
)
from tests.tdd.test_3099_sms_resolver import GRUNDAUSWAHL, _liste, _trip, _trip_dict

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = REPO_ROOT / ".claude" / "hooks" / "kanal_validator.py"
PARSER = REPO_ROOT / ".claude" / "hooks" / "_kanal_parser.py"
SOLL = REPO_ROOT / ".claude" / "hooks" / "_soll_aus_konfiguration.py"

#: SMS-Liste: andere Folge als die Grundauswahl, Teilmenge (wie #3099 AC-2).
SMS_FOLGE = ["cloud_total", "precipitation", "gust", "wind", "temperature"]


# ---------------------------------------------------------------------------
# Echter Renderer
# ---------------------------------------------------------------------------

def _warnungen(anzahl: int = 1) -> list:
    """Amtliche Warnungen am Fixture-Tag; die erste ist Gewitter (``!TS``)."""
    from services.official_alerts.models import OfficialAlert

    arten = (("thunderstorm", "Gewitter"), ("rain", "Starkregen"),
             ("wind_gust", "Sturm"), ("snow", "Schnee"))
    return [OfficialAlert(source="meteoalarm", hazard=h, level=3, label=lbl,
                          region_label="Tirol",
                          valid_from=datetime(2026, 7, 20, 10, 0, tzinfo=TZ),
                          valid_to=datetime(2026, 7, 20, 20, 0, tzinfo=TZ))
            for h, lbl in arten[:anzahl]]


def _texte(data: dict, *, lang: str = "de", warnung: bool | int = False, wetter: dict | None = None,
           unabrufbar: bool = False, report_type: str = "evening") -> tuple[str, str]:
    """(sms_text, premium_sms_text) des echten Formatters fuer dieses Trip-JSON."""
    from output.renderers.trip_report import TripReportFormatter

    data = {k: v for k, v in data.items() if k != "_lang"}
    trip = _trip(copy.deepcopy(data))
    seg = segment()
    if wetter:
        seg.timeseries.data = [dataclasses.replace(dp, **wetter) for dp in seg.timeseries.data]
    if warnung:
        seg.official_alerts = _warnungen(int(warnung))
    if unabrufbar:
        seg.official_alerts_unavailable = True
    out = TripReportFormatter().format_email(
        [seg], trip_name="Issue3571", report_type=report_type,
        night_weather=night_weather(), display_config=trip.display_config,
        stage_name=STAGE_NAME, tz=TZ, trip=trip, lang=lang,
    )
    return out.sms_text, (out.premium_sms_text or out.sms_text)


def _lang_daten() -> dict:
    """Ueberlange SMS-Liste (26 Zeilen, Grundauswahl erweitert, Vorbild #3100
    AC-4). Mit einer amtlichen Warnung (``warnung=1``) liefert der echte
    Renderer eine SMS ueber 153 Zeichen und eine davon abweichende
    Premium-Neukuerzung auf <= 153. Der Marker ``_lang`` wird vor dem
    Rendern/Speichern entfernt (nicht Teil der Konfig)."""
    from tests.tdd.test_3100_premium_sms_fallliste import LANGE_LISTE

    extra = [m for m in LANGE_LISTE if m not in GRUNDAUSWAHL]
    d = _trip_dict(_liste(LANGE_LISTE), grund=_liste(GRUNDAUSWAHL + extra))
    d["_lang"] = True
    return d


# ---------------------------------------------------------------------------
# Aufruf
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class Lauf:
    code: int
    ausgabe: str
    log_dir: Path


def _pruefe(tmp_path: Path, kanal: str, konfig, text: str | None, *, sms_text: str | None = None,
            lang: str | None = None, extra: list[str] | None = None,
            ohne: tuple[str, ...] = ()) -> Lauf:
    assert VALIDATOR.exists(), f"Validator fehlt: {VALIDATOR}"
    tmp_path.mkdir(parents=True, exist_ok=True)
    log_dir = tmp_path / "log"
    argv = [sys.executable, str(VALIDATOR)]
    if "kanal" not in ohne:
        argv += ["--kanal", kanal]
    if "konfig" not in ohne:
        if isinstance(konfig, Path):
            kpfad = konfig
        else:
            kpfad = tmp_path / "konfig.json"
            konfig = {k: v for k, v in konfig.items() if k != "_lang"}
            kpfad.write_text(json.dumps(konfig, ensure_ascii=False), encoding="utf-8")
        argv += ["--konfig", str(kpfad)]
    if text is not None:
        tpfad = tmp_path / "text.txt"
        tpfad.write_text(text, encoding="utf-8")
        argv += ["--text-datei", str(tpfad)]
    if sms_text is not None:
        spfad = tmp_path / "sms.txt"
        spfad.write_text(sms_text, encoding="utf-8")
        argv += ["--sms-text-datei", str(spfad)]
    if lang:
        argv += ["--lang", lang]
    argv += ["--log-dir", str(log_dir)] + list(extra or [])
    env = {**os.environ, "OPENSPEC_ACTIVE_WORKFLOW": "tdd-3571"}
    p = subprocess.run(argv, capture_output=True, text=True, timeout=120, cwd=str(REPO_ROOT),
                       env=env)
    return Lauf(p.returncode, p.stdout + p.stderr, log_dir)


def _bestanden(lauf: Lauf, text: str) -> None:
    assert lauf.code == 0, f"Exit {lauf.code} fuer {text!r}:\n{lauf.ausgabe}"


def _verstoss(lauf: Lauf, *, nennt: tuple[str, ...]) -> None:
    assert lauf.code == 1, f"Exit {lauf.code} statt 1:\n{lauf.ausgabe}"
    assert any(n in lauf.ausgabe for n in nennt), (
        f"Meldung muss die Zeile nennen ({nennt}):\n{lauf.ausgabe}")


def _ohne_token(text: str, praefix: str) -> str:
    """Entfernt alle Token, die mit ``praefix`` beginnen (eine ganze Listenzeile)."""
    return " ".join(t for t in text.split(" ") if not t.startswith(praefix))


# ═══════════════════════════ AC-5: SMS bestanden ═════════════════════════════


@pytest.mark.parametrize("liste,report_type", [
    (SMS_FOLGE, "evening"),
    (SMS_FOLGE, "morning"),
    (["precipitation", "gust", "cloud_total"], "evening"),
    (list(reversed(GRUNDAUSWAHL)), "evening"),
], ids=["folge_evening", "folge_morning", "drei_zeilen", "grundauswahl_umgekehrt"])
def test_ac5_richtige_sms_besteht(tmp_path, liste, report_type):
    """AC-5: Given gespeicherte SMS-Liste (Folge ungleich Katalog) und die dazu
    gerenderte SMS / When ``--kanal sms`` / Then Exit 0."""
    data = _trip_dict(_liste(liste))
    sms, _ = _texte(data, report_type=report_type)
    _bestanden(_pruefe(tmp_path, "sms", data, sms), sms)


def test_ac5_abgewaehlte_zeilen_und_warnblock_bestehen(tmp_path):
    """AC-5: abgewaehlte Zeilen fehlen zu Recht, amtlicher Warnblock steht am
    Ende (keine Listenzeile) -> Exit 0."""
    from tests.tdd.test_3099_sms_resolver import _mc

    data = _trip_dict([_mc("gust", 0), _mc("temperature", 1, enabled=False),
                       _mc("precipitation", 2), _mc("thunder", 3)])
    sms, _ = _texte(data, warnung=True)
    assert "!" in sms, "Vorbedingung: Warnblock vorhanden"
    _bestanden(_pruefe(tmp_path, "sms", data, sms), sms)


def test_ac5_gekuerzte_lange_sms_besteht(tmp_path):
    """AC-5: ueberlange Liste -> der Renderer kuerzt vom Listenende auf <= 160,
    Warnblock bleibt; der Validator akzeptiert genau diese Kuerzung."""
    data = _lang_daten()
    sms, _ = _texte(data, warnung=1)
    assert 153 < len(sms) <= 160 and sms.endswith("!TS:M@10"), f"Vorbedingung: {sms!r}"
    _bestanden(_pruefe(tmp_path, "sms", data, sms), sms)


def test_ac5_soll_ohne_produkt_resolver():
    """AC-5 (Spiegel-Test-Verbot): weder Validator noch Parser noch Soll-Modul
    importieren einen Produkt-Resolver oder Renderer; kein Hook importiert
    ``tests``. # doc-compliance-test (Strukturwaechter, kein Verhaltensnachweis)"""
    verboten = ("services.channel_list_resolver", "output.renderers", "output.tokens",
                "services.placements_resolver", "tests")
    for datei in (VALIDATOR, PARSER):
        assert datei.exists(), f"{datei.name} fehlt"
    def _importe_pruefen(knoten_wurzel, name: str) -> None:
        for knoten in ast.walk(knoten_wurzel):
            namen = []
            if isinstance(knoten, ast.Import):
                namen = [a.name for a in knoten.names]
            elif isinstance(knoten, ast.ImportFrom) and knoten.module:
                namen = [knoten.module]
            for n in namen:
                assert not any(n == v or n.startswith(v + ".") for v in verboten), (
                    f"{name} importiert {n}")

    for datei in (VALIDATOR, PARSER):
        _importe_pruefen(ast.parse(datei.read_text(encoding="utf-8")), datei.name)
        assert "resolve_channel_lists" not in datei.read_text(encoding="utf-8"), datei.name

    # SOLL: das Modul liest fuer die Mail-Pruefung Bestandsregister/-funktionen;
    # geprueft wird deshalb genau der SMS-Soll-Pfad -- ``sms_soll`` und die
    # Modul-Funktionen, die es direkt aufruft (eine Ebene).
    quelle = SOLL.read_text(encoding="utf-8")
    baum = ast.parse(quelle)
    funktionen = {k.name: k for k in baum.body if isinstance(k, ast.FunctionDef)}
    assert "sms_soll" in funktionen, "_soll_aus_konfiguration.sms_soll fehlt"
    pfad = [funktionen["sms_soll"]]
    for k in ast.walk(funktionen["sms_soll"]):
        if (isinstance(k, ast.Call) and isinstance(k.func, ast.Name)
                and k.func.id in funktionen and funktionen[k.func.id] not in pfad):
            pfad.append(funktionen[k.func.id])
    for fn in pfad:
        _importe_pruefen(fn, f"{SOLL.name}:{fn.name}")
        segment = ast.get_source_segment(quelle, fn) or ""
        for wort in ("channel_list_resolver", "grundauswahl", "resolve_channel_lists",
                     "placements_resolver"):
            assert wort not in segment, f"{SOLL.name}:{fn.name} nutzt {wort}"


# ═══════════════════════════ AC-6: Premium ═══════════════════════════════════


def test_ac6_premium_gleich_sms_besteht(tmp_path):
    """AC-6: SMS <= 153 -> Premium ist derselbe Text -> Exit 0."""
    data = _trip_dict(_liste(SMS_FOLGE))
    sms, premium = _texte(data)
    assert premium == sms and len(sms) <= 153, "Vorbedingung"
    _bestanden(_pruefe(tmp_path, "premium_sms", data, premium, sms_text=sms), premium)


def test_ac6_premium_neukuerzung_auf_153_besteht(tmp_path):
    """AC-6: SMS > 153 -> Premium ist die Neukuerzung des Renderers (<= 153,
    gleiche Auswahl und Folge als Anfangsstueck, Warnblock bleibt) -> Exit 0."""
    data = _lang_daten()
    sms, premium = _texte(data, warnung=1)
    # Zeilen derselben Gruppe (TH:/TH+:) fallen gemeinsam (dto.py), daher liegt die
    # Neukuerzung je nach Fensterwahl bei <= 153, nicht zwingend genau darauf (#3091).
    assert len(sms) > 153 >= len(premium) and premium != sms, f"Vorbedingung {sms!r} {premium!r}"
    _bestanden(_pruefe(tmp_path, "premium_sms", data, premium, sms_text=sms), premium)


def test_ac6_premium_ueber_153_ist_verstoss(tmp_path):
    """AC-6: Premium-Text mit 154 Zeichen (die ungekuerzte SMS) -> Exit 1."""
    data = _lang_daten()
    sms, _ = _texte(data, warnung=1)
    assert len(sms) > 153, "Vorbedingung"
    lauf = _pruefe(tmp_path, "premium_sms", data, sms, sms_text=sms)
    _verstoss(lauf, nennt=("153", "Laenge", "Länge", "lang"))


def test_ac6_laengengrenzen_160_und_153(tmp_path):
    """AC-5/AC-6: Laengengrenze je Kanal: ein 161-Zeichen-SMS-Text und ein
    154-Zeichen-Premium-Text (gueltiger Text plus Fuelltoken) -> je Exit 1,
    die Meldung nennt die Laenge (der Validator meldet alle Verstoesse)."""
    data = _trip_dict(_liste(SMS_FOLGE))
    sms, _ = _texte(data)
    zu_lang = sms + " " + "x" * (161 - len(sms) - 1)
    assert len(zu_lang) == 161
    _verstoss(_pruefe(tmp_path / "sms", "sms", data, zu_lang),
              nennt=("160", "Laenge", "Länge", "lang"))
    premium_154 = sms + " " + "x" * (154 - len(sms) - 1)
    assert len(premium_154) == 154
    _verstoss(_pruefe(tmp_path / "p", "premium_sms", data, premium_154, sms_text=sms),
              nennt=("153", "Laenge", "Länge", "lang"))


def test_ac6_premium_abweichend_vom_sms_text_ist_verstoss(tmp_path):
    """AC-6: Premium traegt eine andere Folge als die SMS (eigene Auswahl gibt
    es nicht, ADR-0124 Nr. 8) -> Exit 1."""
    data = _trip_dict(_liste(SMS_FOLGE))
    sms, _ = _texte(data)
    andere, _ = _texte(_trip_dict(_liste(list(reversed(SMS_FOLGE)))))
    assert andere != sms and len(andere) <= 153
    lauf = _pruefe(tmp_path, "premium_sms", data, andere, sms_text=sms)
    assert lauf.code == 1, lauf.ausgabe


def test_ac6_premium_ohne_sms_bezug_ist_argumentfehler(tmp_path):
    """AC-6/AC-9: Premium ohne SMS-Text als Bezug -> Exit 2 (nicht 0)."""
    data = _trip_dict(_liste(SMS_FOLGE))
    sms, premium = _texte(data)
    assert _pruefe(tmp_path, "premium_sms", data, premium).code == 2


def test_ac6_premium_kuerzt_amtliche_warnung_vor_listenzeile(tmp_path):
    """AC-6/AC-8: Premium-Neukuerzung, die den Warnblock streicht, obwohl noch
    Listenzeilen stehen (Warnung muss zuletzt fallen) -> Exit 1, Meldung nennt
    die Warnung."""
    data = _lang_daten()
    sms, premium = _texte(data, warnung=1)
    falsch = _ohne_token(premium, "!")
    assert falsch != premium
    lauf = _pruefe(tmp_path, "premium_sms", data, falsch, sms_text=sms)
    _verstoss(lauf, nennt=("!TS", "Warn", "amtlich"))


def test_ac6_premium_ohne_x_fragezeichen_ist_verstoss(tmp_path):
    """AC-8: ``X?`` (Warndaten nicht abrufbar) faellt nie; fehlt es in der
    Premium-Neukuerzung, obwohl die SMS es traegt -> Exit 1."""
    data = _lang_daten()
    sms, premium = _texte(data, warnung=1, unabrufbar=True)
    assert "X?" in sms and "X?" in premium, f"Vorbedingung: {sms!r} / {premium!r}"
    falsch = _ohne_token(premium, "X?")
    lauf = _pruefe(tmp_path, "premium_sms", data, falsch, sms_text=sms)
    _verstoss(lauf, nennt=("X?",))


# ═══════════════════════════ AC-7: Sprache ═══════════════════════════════════


def test_ac7_de_und_en_gleiche_kurzform_bestehen(tmp_path):
    """AC-7: gleiche Konfiguration, Konto DE und EN -> gleiche Kurzform, beide
    Exit 0 (``--lang``)."""
    data = _trip_dict(_liste(SMS_FOLGE))
    de, _ = _texte(data, lang="de")
    en, _ = _texte(data, lang="en")
    assert de == en, f"Vorbedingung Produkt: {de!r} / {en!r}"
    _bestanden(_pruefe(tmp_path / "de", "sms", data, de, lang="de"), de)
    _bestanden(_pruefe(tmp_path / "en", "sms", data, en, lang="en"), en)


def test_ac7_uebersetztes_kuerzel_ist_verstoss(tmp_path):
    """AC-7: ein uebersetztes Kuerzel im EN-Text (``R`` Regen -> ``RAIN``,
    ``G`` Boe -> ``GU``) -> Exit 1, Meldung nennt die Zeile."""
    data = _trip_dict(_liste(SMS_FOLGE))
    en, _ = _texte(data, lang="en")
    assert "G45@4" in en, f"Vorbedingung: {en!r}"
    falsch = en.replace("G45@4", "GU45@4")
    lauf = _pruefe(tmp_path, "sms", data, falsch, lang="en")
    _verstoss(lauf, nennt=("gust", "G", "GU"))


# ═══════════════════════════ AC-8: Verstoesse ════════════════════════════════


def _gueltig(tmp_path) -> tuple[dict, str]:
    data = _trip_dict(_liste(SMS_FOLGE))
    sms, _ = _texte(data)
    # Vorbedingung: diese Form ist es, die die Mutationen verfaelschen.
    assert sms == "E1 CT70@4 R2.0@4 G45@4 W- N15 D15/15", sms
    return data, sms


def test_ac8_falsche_reihenfolge(tmp_path):
    data, sms = _gueltig(tmp_path)
    falsch = sms.replace("R2.0@4 G45@4", "G45@4 R2.0@4")
    _verstoss(_pruefe(tmp_path, "sms", data, falsch),
              nennt=("precipitation", "gust", "Reihenfolge", "Folge"))


def test_ac8_fehlende_gewaehlte_zeile(tmp_path):
    """Mitten in der Liste fehlt eine gewaehlte Zeile (kein Kuerzen vom Ende)."""
    data, sms = _gueltig(tmp_path)
    falsch = sms.replace(" R2.0@4", "")
    _verstoss(_pruefe(tmp_path, "sms", data, falsch), nennt=("precipitation", "R"))


def test_ac8_fehlende_letzte_zeile_ohne_platznot(tmp_path):
    """Die letzte Zeile fehlt, obwohl die SMS weit unter 160 bliebe -> kein
    zulaessiges Kuerzen -> Verstoss."""
    data, sms = _gueltig(tmp_path)
    falsch = sms.replace(" N15 D15/15", "")
    _verstoss(_pruefe(tmp_path, "sms", data, falsch), nennt=("temperature", "N", "D"))


def test_ac8_zusaetzliche_nicht_gewaehlte_zeile(tmp_path):
    data, sms = _gueltig(tmp_path)
    falsch = sms + " HU-"
    _verstoss(_pruefe(tmp_path, "sms", data, falsch), nennt=("humidity", "HU"))


def test_ac8_stufe_statt_zahl(tmp_path):
    """Bewoelkung als Stufe statt Zahl (#3816, #3260 S5: SMS immer Zahl, keine
    Stufe CLR..OVC) -> Verstoss."""
    data, sms = _gueltig(tmp_path)
    falsch = sms.replace("CT70@4", "CT:SCT@4")
    _verstoss(_pruefe(tmp_path, "sms", data, falsch), nennt=("cloud_total", "CT"))


def test_ac8_zu_lang(tmp_path):
    data = _lang_daten()
    sms, _ = _texte(data, warnung=1)
    falsch = sms + " " + "UV9@4 " * 3
    assert len(falsch) > 160
    _verstoss(_pruefe(tmp_path, "sms", data, falsch.strip()),
              nennt=("160", "Laenge", "Länge", "lang"))


def test_ac8_kuerzung_mit_luecke_statt_vom_listenende(tmp_path):
    """Gekuerzte lange SMS: eine Zeile in der Mitte gestrichen, dafuer eine
    weiter hinten behalten (Kuerzung nicht vom Listenende) -> Verstoss."""
    data = _lang_daten()
    sms, _ = _texte(data, warnung=1)
    tokens = sms.split(" ")
    # zweite Listenzeile (dewpoint, ``DP``) entfernen
    assert any(t.startswith("DP") for t in tokens), f"Vorbedingung: {sms!r}"
    falsch = " ".join(t for t in tokens if not t.startswith("DP"))
    _verstoss(_pruefe(tmp_path, "sms", data, falsch), nennt=("dewpoint", "DP"))


def test_ac8_warnblock_nicht_am_ende(tmp_path):
    """Amtlicher Warnblock vor einer Listenzeile statt am Ende -> Verstoss."""
    from tests.tdd.test_3099_sms_resolver import _mc

    data = _trip_dict([_mc("gust", 0), _mc("precipitation", 1)])
    sms, _ = _texte(data, warnung=True)
    assert sms.endswith(" !TS:M@10"), f"Vorbedingung: {sms!r}"
    kopf, rest = sms.split(" ", 1)
    falsch = f"{kopf} !TS:M@10 {rest.replace(' !TS:M@10', '')}"
    _verstoss(_pruefe(tmp_path, "sms", data, falsch), nennt=("!TS", "Warn", "amtlich"))


def test_ac8_x_fragezeichen_nicht_am_ende(tmp_path):
    """``X?`` gehoert in den Schlussblock (``sms_format.md`` §2/§6); steht es
    vor den Listenzeilen -> Verstoss. (Das Entfernen von ``X?`` prueft
    ``test_ac6_premium_ohne_x_fragezeichen_ist_verstoss`` gegen den SMS-Bezug.)"""
    data = _trip_dict(_liste(["gust", "precipitation"]))
    sms, _ = _texte(data, unabrufbar=True)
    assert "X?" in sms, f"Vorbedingung: {sms!r}"
    kopf, rest = sms.split(" ", 1)
    falsch = f"{kopf} X? {_ohne_token(rest, 'X?')}"
    _verstoss(_pruefe(tmp_path, "sms", data, falsch), nennt=("X?",))


# ═══════════════════════════ AC-9: Exit 2 und Log ════════════════════════════


def test_ac9_kaputtes_json_ist_exit_2(tmp_path):
    kaputt = tmp_path / "kaputt.json"
    kaputt.write_text("{ das ist kein json", encoding="utf-8")
    lauf = _pruefe(tmp_path, "sms", kaputt, "E1 G45@4")
    assert lauf.code == 2, lauf.ausgabe


def test_ac9_fehlende_konfig_datei_ist_exit_2(tmp_path):
    lauf = _pruefe(tmp_path, "sms", tmp_path / "gibt_es_nicht.json", "E1 G45@4")
    assert lauf.code == 2, lauf.ausgabe


def test_ac9_fehlende_mitschrift_ist_exit_2(tmp_path):
    data = _trip_dict(_liste(SMS_FOLGE))
    lauf = _pruefe(tmp_path, "sms", data, None,
                   extra=["--mitschrift", str(tmp_path / "keine.jsonl"), "--user-id", "u1"])
    assert lauf.code == 2, lauf.ausgabe


def test_ac9_fehlendes_kanal_argument_ist_exit_2(tmp_path):
    data = _trip_dict(_liste(SMS_FOLGE))
    lauf = _pruefe(tmp_path, "sms", data, "E1 G45@4", ohne=("kanal",))
    assert lauf.code == 2, lauf.ausgabe


def test_ac9_unbekannter_kanal_ist_exit_2(tmp_path):
    data = _trip_dict(_liste(SMS_FOLGE))
    assert _pruefe(tmp_path, "fax", data, "E1 G45@4").code == 2


@pytest.mark.parametrize("fall", ["bestanden", "verstoss", "ladefehler"])
def test_ac9_jeder_lauf_schreibt_das_log(tmp_path, fall):
    """AC-9: jeder Lauf (0, 1, 2) legt genau ein ``*_kanal_validation.yaml`` an,
    mit ``passed`` passend zum Exit."""
    import yaml

    data, sms = _gueltig(tmp_path)
    if fall == "bestanden":
        lauf = _pruefe(tmp_path, "sms", data, sms)
    elif fall == "verstoss":
        lauf = _pruefe(tmp_path, "sms", data, sms.replace(" R2.0@4", ""))
    else:
        lauf = _pruefe(tmp_path, "sms", tmp_path / "fehlt.json", sms)
    erwartet = {"bestanden": 0, "verstoss": 1, "ladefehler": 2}[fall]
    assert lauf.code == erwartet, lauf.ausgabe
    logs = list(lauf.log_dir.glob("*_kanal_validation.yaml"))
    assert len(logs) == 1, [p.name for p in lauf.log_dir.glob("*")]
    inhalt = yaml.safe_load(logs[0].read_text(encoding="utf-8"))
    assert inhalt["passed"] is (erwartet == 0), inhalt
    assert "tdd-3571" in logs[0].name


# ═══════════════════════════ Mitschrift-Modus ════════════════════════════════


def _mitschrift(pfad: Path, eintraege: list[dict]) -> Path:
    pfad.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eintraege),
                    encoding="utf-8")
    return pfad


def test_mitschrift_modus_liest_nur_eigenen_nutzer_ab_zeitpunkt(tmp_path):
    """AC-5/AC-10: Mitschrift mit Eintraegen zweier Nutzer und aelteren
    Eintraegen: geprueft wird nur der juengste SMS-Eintrag von ``--user-id``
    ab ``--seit``; der fremde (falsche) Eintrag stoert nicht."""
    data, sms = _gueltig(tmp_path)
    falsch = sms.replace(" R2.0@4", "")
    m = _mitschrift(tmp_path / "m.jsonl", [
        {"zeit": "2026-11-29T09:00:00+00:00", "kanal": "sms", "user_id": "u-eigen",
         "empfaenger": "*********123", "text": falsch},           # alt
        {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "sms", "user_id": "u-eigen",
         "empfaenger": "*********123", "text": sms},
        {"zeit": "2026-11-29T10:00:02+00:00", "kanal": "sms", "user_id": "u-fremd",
         "empfaenger": "*********456", "text": falsch},           # fremd, juenger
    ])
    gut = _pruefe(tmp_path / "a", "sms", data, None, extra=[
        "--mitschrift", str(m), "--user-id", "u-eigen", "--seit", "2026-11-29T10:00:00+00:00"])
    _bestanden(gut, sms)
    fremd = _pruefe(tmp_path / "b", "sms", data, None, extra=[
        "--mitschrift", str(m), "--user-id", "u-fremd", "--seit", "2026-11-29T10:00:00+00:00"])
    assert fremd.code == 1, fremd.ausgabe


def test_mitschrift_modus_ohne_passenden_eintrag_ist_exit_2(tmp_path):
    """Kein Eintrag des Nutzers ab dem Zeitpunkt -> Exit 2 (nichts zu pruefen
    ist nie bestanden)."""
    data, sms = _gueltig(tmp_path)
    m = _mitschrift(tmp_path / "m.jsonl", [
        {"zeit": "2026-11-29T09:00:00+00:00", "kanal": "sms", "user_id": "u-eigen",
         "empfaenger": "*********123", "text": sms}])
    lauf = _pruefe(tmp_path, "sms", data, None, extra=[
        "--mitschrift", str(m), "--user-id", "u-eigen", "--seit", "2026-11-29T10:00:00+00:00"])
    assert lauf.code == 2, lauf.ausgabe


def test_mitschrift_modus_premium_nimmt_sms_desselben_nutzers_als_bezug(tmp_path):
    """AC-6 im Mitschrift-Modus: Premium-Bezug ist der juengste SMS-Eintrag
    desselben Nutzers."""
    data = _lang_daten()
    sms, premium = _texte(data, warnung=1)
    m = _mitschrift(tmp_path / "m.jsonl", [
        {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "sms", "user_id": "u1",
         "empfaenger": "*********123", "text": sms},
        {"zeit": "2026-11-29T10:00:02+00:00", "kanal": "premium_sms", "user_id": "u1",
         "empfaenger": "**********789", "text": premium},
    ])
    lauf = _pruefe(tmp_path, "premium_sms", data, None, extra=[
        "--mitschrift", str(m), "--user-id", "u1", "--seit", "2026-11-29T10:00:00+00:00"])
    _bestanden(lauf, premium)


# ═══════════════════════════ AC-11: Parser-Umzug ═════════════════════════════


def test_ac11_parser_liegt_im_hook_und_orakel_importiert_von_dort():
    """AC-11: ``parse_sms_artig`` lebt in ``.claude/hooks/_kanal_parser.py``; das
    Orakel reicht genau diese Funktion weiter (eine Quelle)."""
    import importlib.util

    assert PARSER.exists(), "_kanal_parser.py fehlt"
    spec = importlib.util.spec_from_file_location("_kanal_parser_3571", PARSER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from tests.helpers import einstellung_auslieferung_orakel as orakel

    assert orakel.parse_sms_artig.__code__.co_filename == str(PARSER.resolve()) or \
        Path(orakel.parse_sms_artig.__code__.co_filename).resolve() == PARSER.resolve(), (
            orakel.parse_sms_artig.__code__.co_filename)
    ids, modi = mod.parse_sms_artig("E1 CT70@4 R2.0@4 G45@4")
    assert ids == ["cloud_total", "precipitation", "gust"], ids
    assert modi["cloud_total"] == "raw" and modi["precipitation"] == "raw", modi


def test_ac11_kein_hook_importiert_tests():
    """AC-11: kein Modul unter ``.claude/hooks`` importiert aus ``tests``.
    # doc-compliance-test (Strukturwaechter)"""
    for datei in sorted((REPO_ROOT / ".claude" / "hooks").glob("*.py")):
        baum = ast.parse(datei.read_text(encoding="utf-8"))
        for k in ast.walk(baum):
            if isinstance(k, ast.ImportFrom) and k.module and (
                    k.module == "tests" or k.module.startswith("tests.")):
                pytest.fail(f"{datei.name} importiert {k.module}")
            if isinstance(k, ast.Import):
                for a in k.names:
                    assert not re.match(r"tests(\.|$)", a.name), f"{datei.name} importiert {a.name}"


# ═══════════════ Fix-Runde 1, F005: weitere Validator-Zweige ═════════════════


def _hook_modul(datei: Path, name: str):
    """Hook-Modul im Prozess laden (fuer reine Funktionen wie ``kuerze``)."""
    import importlib.util

    if str(datei.parent) not in sys.path:
        sys.path.insert(0, str(datei.parent))
    spec = importlib.util.spec_from_file_location(name, datei)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _soll_von(data: dict) -> list[dict]:
    return _hook_modul(SOLL, "_soll_3571").sms_soll({k: v for k, v in data.items() if k != "_lang"})


def _zeile_aus(data: dict, mid: str) -> dict:
    data = copy.deepcopy(data)
    for zeile in data["display_config"]["placements"]["rows"]:
        if zeile["metric_id"] == mid:
            zeile["places"]["sms"] = False
    return data


def test_f005_fremdes_token_allein_ist_verstoss(tmp_path):
    """Ein Token ohne Register-Kuerzel (``FOO3``) ist allein schon ein Verstoss."""
    data, sms = _gueltig(tmp_path)
    _verstoss(_pruefe(tmp_path, "sms", data, sms + " FOO3"), nennt=("FOO3",))


def test_f005_doppeltes_ausrufezeichen_ist_verstoss(tmp_path):
    from tests.tdd.test_3099_sms_resolver import _mc

    data = _trip_dict([_mc("gust", 0), _mc("precipitation", 1)])
    sms, _ = _texte(data, warnung=True)
    assert sms.endswith(" !TS:M@10"), sms
    _verstoss(_pruefe(tmp_path, "sms", data, sms + " !RA:M@12"), nennt=("mehr als einmal",))


def test_f005_bereich_erwartet_wenn_beide_tageswerte_gewaehlt(tmp_path):
    data, sms = _gueltig(tmp_path)
    _verstoss(_pruefe(tmp_path, "sms", data, sms.replace("D15/15", "D15")), nennt=("Bereich",))


def test_f005_kein_bereich_ohne_tiefstwert_zeile(tmp_path):
    data = _zeile_aus(_trip_dict(_liste(SMS_FOLGE)), "temperature_day_low")
    sms, _ = _texte(data)
    assert sms.endswith(" D15") and "/" not in sms, f"Vorbedingung: {sms!r}"
    _bestanden(_pruefe(tmp_path / "ok", "sms", data, sms), sms)
    _verstoss(_pruefe(tmp_path / "f", "sms", data, sms.replace(" D15", " D15/15")),
              nennt=("Bereich",))


def test_f005_mehrkuerzel_zeile_faellt_nur_als_ganzes(tmp_path):
    data = _trip_dict(_liste(["gust", "thunder"]))
    sms, _ = _texte(data)
    assert "TH:M@4 TH+:-" in sms, f"Vorbedingung: {sms!r}"
    _bestanden(_pruefe(tmp_path / "ok", "sms", data, sms), sms)
    _verstoss(_pruefe(tmp_path / "f", "sms", data, sms.replace("TH:M@4 ", "")),
              nennt=("unvollstaendig",))


def test_f005_platznot_grenze_haengt_an_der_wertobergrenze(tmp_path):
    """Fehlt die letzte Pflichtzeile (``D``), gilt das nur dann als Kuerzung,
    wenn selbst ein maximal langer Wert (Kuerzel + 14 Zeichen + Leerzeichen)
    nicht mehr gepasst haette."""
    kv = _hook_modul(VALIDATOR, "_kv_3571")
    data, _sms = _gueltig(tmp_path)
    soll = _soll_von(data)
    text = "E1 CT70@4 R2.0@4 G45@4 W-"
    obergrenze = len("D") + 14 + 1
    assert kv.pruefe_struktur(text, soll, len(text) + obergrenze - 1) == []
    meldungen = kv.pruefe_struktur(text, soll, len(text) + obergrenze)
    assert any("obwohl Platz" in m and "temperature_day_high" in m for m in meldungen), meldungen


def test_f005_mitschrift_juengster_eintrag_gewinnt_nicht_die_dateifolge(tmp_path):
    data, sms = _gueltig(tmp_path)
    falsch = sms.replace(" R2.0@4", "")
    seit = "2026-11-29T10:00:00+00:00"

    def lauf(neu_text, alt_text, ordner):
        m = _mitschrift(tmp_path / f"{ordner}.jsonl", [
            {"zeit": "2026-11-29T10:00:09+00:00", "kanal": "sms", "user_id": "u1",
             "empfaenger": "*********123", "text": neu_text},
            {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "sms", "user_id": "u1",
             "empfaenger": "*********123", "text": alt_text}])
        return _pruefe(tmp_path / ordner, "sms", data, None,
                       extra=["--mitschrift", str(m), "--user-id", "u1", "--seit", seit])

    _bestanden(lauf(sms, falsch, "a"), sms)
    assert lauf(falsch, sms, "b").code == 1


def test_f008_mitschrift_juengster_eintrag_auch_wenn_er_zuletzt_in_der_datei_steht(tmp_path):
    """F008: aelterer (falscher) Eintrag zuerst in der Datei, juengerer (richtiger)
    danach -> Exit 0; umgekehrt -> Exit 1. Zusammen mit dem Test davor ist die
    Wahl weder an die erste noch an die letzte Dateizeile gebunden."""
    data, sms = _gueltig(tmp_path)
    falsch = sms.replace(" R2.0@4", "")
    seit = "2026-11-29T10:00:00+00:00"

    def lauf(alt_text, neu_text, ordner):
        m = _mitschrift(tmp_path / f"{ordner}.jsonl", [
            {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "sms", "user_id": "u1",
             "empfaenger": "*********123", "text": alt_text},
            {"zeit": "2026-11-29T10:00:09+00:00", "kanal": "sms", "user_id": "u1",
             "empfaenger": "*********123", "text": neu_text}])
        return _pruefe(tmp_path / ordner, "sms", data, None,
                       extra=["--mitschrift", str(m), "--user-id", "u1", "--seit", seit])

    _bestanden(lauf(falsch, sms, "a"), sms)
    assert lauf(sms, falsch, "b").code == 1


def test_f005_kuerze_streicht_dbg_zuerst():
    kv = _hook_modul(VALIDATOR, "_kv_3571")
    soll = _soll_von(_trip_dict(_liste(["gust", "precipitation"])))
    assert kv.kuerze("E1 G45@4 R2.0@4 DBG[om 80]", 15, soll) == "E1 G45@4 R2.0@4"


def test_f005_kuerze_amtliche_bausteine_zuletzt_einer_bleibt_x_nie():
    kv = _hook_modul(VALIDATOR, "_kv_3571")
    soll = _soll_von(_trip_dict(_liste(["gust"])))
    assert kv.kuerze("E1 G45@4 !TS:M@10 RA:M@12", 20, soll) == "E1 !TS:M@10 RA:M@12"
    assert kv.kuerze("E1 G45@4 !TS:M@10 RA:M@12", 12, soll) == "E1 !RA:M@12"
    assert kv.kuerze("E1 G45@4 !TS:M@10 RA:M@12", 5, soll) == "E1 !RA:M@12"
    assert kv.kuerze("E1 G45@4 !TS:M@10 Z:3", 11, soll) == "E1 !TS:M@10"
    assert kv.kuerze("E1 G45@4 X?", 3, soll) == "E1 X?"


def test_f005_premium_wird_auch_strukturell_geprueft(tmp_path):
    """Premium gleich dem (falschen) SMS-Text besteht nicht: die Zeile, die nicht
    gewaehlt ist, faellt auch in der Premium-Pruefung auf."""
    data, sms = _gueltig(tmp_path)
    falsch = sms + " HU-"
    _verstoss(_pruefe(tmp_path, "premium_sms", data, falsch, sms_text=falsch),
              nennt=("humidity",))


def test_f005_doppelte_tabellenzeile_zaehlt_einmal(tmp_path):
    data, sms = _gueltig(tmp_path)
    data = copy.deepcopy(data)
    rows = data["display_config"]["placements"]["rows"]
    rows.append(copy.deepcopy(rows[0]))
    assert rows[0]["metric_id"] == rows[-1]["metric_id"] == "cloud_total"
    _bestanden(_pruefe(tmp_path, "sms", data, sms), sms)


def test_f005_konfiguration_ohne_tabelle_ist_exit_2(tmp_path):
    data, sms = _gueltig(tmp_path)
    data = copy.deepcopy(data)
    del data["display_config"]["placements"]
    lauf = _pruefe(tmp_path, "sms", data, sms)
    assert lauf.code == 2 and "placements.rows" in lauf.ausgabe, lauf.ausgabe
