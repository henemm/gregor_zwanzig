"""#3574 (S4 von Epic #3090): Kanal-Validator Telegram, Orts-Vergleich.

SPEC: docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md (AC-1 bis AC-10)

Pruefling: ``.claude/hooks/kanal_validator.py --kanal telegram --kontext vergleich``
als Unterprozess (wie im Betrieb). Ist-Texte aus dem ECHTEN Versand-Einstieg
(``compare_kanaltexte_rendern``), Konfiguration = das rohe Preset, das der
Renderer bekam. Das Soll leitet der Validator selbst aus ``placements.rows`` und
dem statischen Register ab. Verstoesse entstehen durch gezielte Verfaelschung
eines gueltigen Textes oder durch eine andere Konfiguration als die, mit der
gerendert wurde. Kein Mock()/patch().

CLI-Vertrag, den diese Tests festschreiben
------------------------------------------
    kanal_validator.py --kanal telegram --kontext vergleich --konfig PFAD
                       (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO])
                       --lang de|en [--orte PFAD] [--briefing morning|evening] [--log-dir DIR]

* Eine Nachricht (``--text-datei``; Mitschrift: juengster Telegram-Eintrag des Nutzers).
* Exit 0 bestanden, 1 Verstoss (Meldung nennt Ort und Zeile), 2 Lade-/Argumentfehler.
* Kurzstil (``display_config.telegram_style == "kurzform"``): der Text ist die Orte-SMS.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from tests.tdd._telegram_orte_fixtures import (
    ACHT, ALLE_PAARE, FUENF, ORTE, PRESET_NAME, SIEBEN, ZEHN, preset, rendere, telegram,
    voll_result, zeile,
)
from tests.tdd.test_3571_kanal_validator import _bestanden, _mitschrift, _pruefe, _verstoss

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS = REPO_ROOT / ".claude" / "hooks"
MODUL = HOOKS / "_telegram_pruefung_orte.py"

KONTEXT = ["--kontext", "vergleich"]


def _lade(name: str, pfad: Path):
    if str(HOOKS) not in sys.path:
        sys.path.insert(0, str(HOOKS))
    spec = importlib.util.spec_from_file_location(name, pfad)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pruefe_orte(tmp_path: Path, roh: dict, text: str | None, *, lang: str | None = "de",
                 extra: list[str] | None = None, orte: dict | None = ORTE):
    argv = list(KONTEXT) + list(extra or [])
    if orte is not None:
        opfad = tmp_path / "orte.json"
        tmp_path.mkdir(parents=True, exist_ok=True)
        opfad.write_text(json.dumps(orte, ensure_ascii=False), encoding="utf-8")
        argv += ["--orte", str(opfad)]
    return _pruefe(tmp_path, "telegram", roh, text, lang=lang, extra=argv)


def _gueltig(zeilen: list, **kw) -> tuple[dict, str]:
    roh = preset(zeilen, **{k: v for k, v in kw.items() if k in ("aktiv", "ausblick", "stil")})
    return roh, telegram(roh, lang=kw.get("lang", "de"), report_type=kw.get("report_type"))


def _ort_zeilen(text: str, ort: str) -> tuple[int, int]:
    """(Index der Ortszeile, Index der ersten Zeile des naechsten Blocks bzw. Textende)."""
    zeilen = text.split("\n")
    start = zeilen.index(ort)
    ende = next((i for i in range(start + 1, len(zeilen)) if zeilen[i] in ORTE.values()), len(zeilen))
    return start, ende


def _werte(text: str, ort: str) -> list[int]:
    """Indizes der Wertzeilen (mit Zellentrenner) eines Ortes vor dem Ausblick."""
    zeilen = text.split("\n")
    start, ende = _ort_zeilen(text, ort)
    out = []
    for i in range(start + 1, ende):
        if zeilen[i].strip() in ("3-Tages-Ausblick", "3-day outlook"):
            break
        if (zeilen[i].startswith("   ") and not zeilen[i].strip().startswith("…")
                and not zeilen[i].strip().startswith(ort)):  # erste Zeile eines Warntextes
            out.append(i)
    return out


def _ersetze(text: str, i: int, neu: str | None) -> str:
    zeilen = text.split("\n")
    zeilen[i:i + 1] = [] if neu is None else [neu]
    return "\n".join(zeilen)


def _zellen(zeile: str) -> list[str]:
    return zeile.strip().split(" · ")


def _zeile(zellen: list[str]) -> str:
    return "   " + " · ".join(zellen)


# ═══════════ AC-1: Richtiger Text besteht (Auswahl, Folge, Plaetze 1-7 / ab 8) ═══════════


@pytest.mark.parametrize("zeilen", [FUENF, SIEBEN, ACHT, ZEHN, list(reversed(ZEHN)), []],
                         ids=["fuenf", "sieben", "acht", "zehn", "zehn_umgekehrt", "nie_eingestellt"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_richtiger_text_besteht(tmp_path, zeilen, lang):
    """AC-1: Given gespeicherte Telegram-Spalte (Folge ungleich Katalog) und der dazu
    echt gerenderte Text / When --kontext vergleich / Then Exit 0."""
    roh, text = _gueltig(zeilen, lang=lang)
    _bestanden(_pruefe_orte(tmp_path, roh, text, lang=lang), text)


def test_ac1_zehn_zeilen_stehen_sieben_plus_drei_je_ort():
    """Vorbedingung des Nachweises: der echte Renderer zeigt bei zehn Zeilen je Ort sieben
    Zellen in Zeile 1 und drei in Zeile 2, ohne Kappungshinweis. Die Gewitter-Zelle traegt
    ihre Herkunft mit demselben Trenner (``Gewitter mittel · CAPE, Blitzdichte · Hagel: ja``)
    und bleibt EINE Zelle."""
    from i18n import t

    modul = _lade("_telegram_pruefung_orte_zellen", MODUL)
    parser = _lade("_kanal_parser_zellen", HOOKS / "_kanal_parser.py")
    labels = [t(f"vergleich.zeile.{k}", "de") for k in modul.PAAR_ZU_KEY.values()]
    _roh, text = _gueltig(ZEHN)
    for ort in ORTE.values():
        ersten, zweite = (parser.telegram_zellen(text.split("\n")[i].strip(), labels)
                          for i in _werte(text, ort)[:2])
        assert (len(ersten), len(zweite)) == (7, 3), text
    assert "weitere" not in text and "vollständig" not in text


def test_ac1_telegram_aus_und_rest_hinten():
    """AC-1: ``places.telegram: false`` nimmt die Zeile heraus; eine Zeile der Grundauswahl
    ohne eigene Tabellenzeile steht hinten (ueberall an)."""
    roh = preset([("wind", None, True), ("gust", None, False), ("temperature", None, True)],
                 aktiv=[("temperature", "max"), ("wind", "max"), ("gust", "max"), ("uv_index", "max")])
    text = telegram(roh)
    assert "Böen" not in text and text.index("Wind") < text.index("Temp max") < text.index("UV max")


def test_ac1_aktive_auswahl_begrenzt_die_zeilen(tmp_path):
    """AC-1: die Tabelle zeigt mehr, als die Grundauswahl (``active_metrics``) erlaubt: es
    gilt der Schnitt; eine Zeile ausserhalb der Grundauswahl im Text ist ein Verstoss."""
    breit = preset(ZEHN)
    schmal = preset(ZEHN, aktiv=[("temperature", "max"), ("wind", "max"), ("gust", "max")])
    text_schmal = telegram(schmal)
    _bestanden(_pruefe_orte(tmp_path / "a", schmal, text_schmal), text_schmal)
    lauf = _pruefe_orte(tmp_path / "b", schmal, telegram(breit))
    _verstoss(lauf, nennt=("nicht gewaehlte",))


def test_ac1_slot_ohne_grundauswahl_kein_telegram_eintrag_ist_trotzdem_pruefbar(tmp_path):
    """AC-1: ein Preset OHNE ``rows`` (nie eingestellt) gilt wie die Grundauswahl-Tabelle:
    alle 25 Zeilen, Plaetze 1-7 / ab 8 in Zeile 2."""
    roh = preset([])
    del roh["display_config"]["placements"]
    text = telegram(roh)
    _bestanden(_pruefe_orte(tmp_path, roh, text), text)
    assert len(_werte(text, "Innsbruck")) == 2


def _mit_warnung(result):
    """Result mit einer amtlichen Warnung (Orange) am zweiten Ort; der echte Renderer setzt
    ihren mehrzeiligen Klartext (Fortsetzungszeilen ohne Einrueckung) VOR die Werte."""
    import dataclasses
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from services.official_alerts.models import OfficialAlert

    tz = ZoneInfo("Europe/Vienna")
    warnung = OfficialAlert(source="meteoalarm", hazard="thunderstorm", level=3, label="Gewitter",
                            region_label="Tirol", valid_from=datetime(2026, 10, 29, 10, 0, tzinfo=tz),
                            valid_to=datetime(2026, 10, 29, 20, 0, tzinfo=tz))
    orte = [dataclasses.replace(o, official_alerts=[warnung], official_alerts_unavailable=False)
            if i == 1 else o for i, o in enumerate(result.locations)]
    return dataclasses.replace(result, locations=orte)


@pytest.mark.parametrize("mit_namen", [True, False], ids=["mit_ortsnamen", "ohne_ortsnamen"])
def test_ac1_amtliche_warnung_im_ortsblock_stoert_die_pruefung_nicht(tmp_path, mit_namen):
    """AC-1: die Warnung steht mehrzeilig (auch Zeilen ohne Einrueckung) vor den Werten; der
    Ortsblock wird richtig erkannt, mit und ohne bekannte Ortsnamen; ein Wegfall wird
    trotzdem gefunden."""
    roh = preset(ZEHN)
    text = telegram(roh, result=_mit_warnung(voll_result()))
    assert "MeteoAlarm" in text and "\nMeteoAlarm\n" in text, text
    orte = ORTE if mit_namen else None
    _bestanden(_pruefe_orte(tmp_path / "a", roh, text, orte=orte), text)
    z2 = _werte(text, "Lienz")[1]
    _verstoss(_pruefe_orte(tmp_path / "b", roh, _ersetze(text, z2, None), orte=orte),
              nennt=("fehlen ohne Hinweis",))


# ═══════════ AC-2: Platz 8 / Wegfall / Kappungshinweis / Folge ═══════════


def test_ac2_platz_8_in_zeile_1_ist_verstoss(tmp_path):
    """AC-2: Platz 8 steht in Zeile 1 statt in Zeile 2 -> Exit 1, Meldung nennt Platz 8."""
    roh, text = _gueltig(ZEHN)
    z1, z2 = _werte(text, "Lienz")[:2]
    a, b = _zellen(text.split("\n")[z1]), _zellen(text.split("\n")[z2])
    kaputt = _ersetze(_ersetze(text, z1, _zeile(a + b[:1])), z2, _zeile(b[1:]))
    lauf = _pruefe_orte(tmp_path, roh, kaputt)
    _verstoss(lauf, nennt=("Platz 8",))
    assert "Lienz" in lauf.ausgabe


def test_ac2_platz_7_in_zeile_2_ist_verstoss(tmp_path):
    """AC-2: Platz 7 rutscht in Zeile 2 -> Verstoss, Meldung nennt Platz 7."""
    roh, text = _gueltig(ZEHN)
    z1, z2 = _werte(text, "Innsbruck")[:2]
    a, b = _zellen(text.split("\n")[z1]), _zellen(text.split("\n")[z2])
    kaputt = _ersetze(_ersetze(text, z1, _zeile(a[:-1])), z2, _zeile(a[-1:] + b))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Platz 7",))


def test_ac2_zeile_2_faellt_weg_ohne_hinweis(tmp_path):
    """AC-2: ab Platz 8 fehlt alles (Wegfall) und kein Hinweis -> Verstoss."""
    roh, text = _gueltig(ZEHN)
    z2 = _werte(text, "Kufstein")[1]
    lauf = _pruefe_orte(tmp_path, roh, _ersetze(text, z2, None))
    _verstoss(lauf, nennt=("fehlen ohne Hinweis",))
    assert "Kufstein" in lauf.ausgabe


def test_ac2_eine_zelle_faellt_weg(tmp_path):
    """AC-2: eine mittlere Zelle fehlt ohne Hinweis -> Verstoss, nennt den Zeilennamen."""
    roh, text = _gueltig(ZEHN)
    z1 = _werte(text, "Innsbruck")[0]
    zellen = _zellen(text.split("\n")[z1])
    kaputt = _ersetze(text, z1, _zeile(zellen[:2] + zellen[3:]))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Regen",))


@pytest.mark.parametrize("hinweis", [
    "   … +3 weitere Wettergrößen (vollständig per E-Mail)",
    "   … +3 weitere Wettergrößen",
    "   … +1 gewählte Wettergrößen ohne Wert an diesem Ort",
], ids=["alt_per_mail", "alt_kurz", "ohne_wert_obwohl_alles_steht"])
def test_ac2_hinweis_obwohl_alle_zeilen_stehen(tmp_path, hinweis):
    """AC-2: es steht ein Kappungs- oder Luecken-Hinweis, obwohl jede Zeile da ist -> Verstoss."""
    roh, text = _gueltig(ZEHN)
    z2 = _werte(text, "Lienz")[1]
    zeilen = text.split("\n")
    zeilen.insert(z2 + 1, hinweis)
    lauf = _pruefe_orte(tmp_path, roh, "\n".join(zeilen))
    _verstoss(lauf, nennt=("Hinweis",))


def test_ac2_zeile_2_ersetzt_durch_kappungshinweis(tmp_path):
    """AC-2: der frueherer Zustand (Kappung mit Hinweis statt Zeile 2) ist ein Verstoss."""
    roh, text = _gueltig(ZEHN)
    z2 = _werte(text, "Innsbruck")[1]
    kaputt = _ersetze(text, z2, "   … +3 weitere Wettergrößen (vollständig per E-Mail)")
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Hinweis", "fehlen"))


def test_ac2_falsche_folge(tmp_path):
    """AC-2: zwei Zellen in Zeile 1 vertauscht -> Verstoss 'Reihenfolge'."""
    roh, text = _gueltig(ZEHN)
    z1 = _werte(text, "Lienz")[0]
    z = _zellen(text.split("\n")[z1])
    z[0], z[1] = z[1], z[0]
    _verstoss(_pruefe_orte(tmp_path, roh, _ersetze(text, z1, _zeile(z))), nennt=("Reihenfolge",))


def test_ac2_folge_zwischen_zeile_1_und_2_vertauscht(tmp_path):
    """AC-2: die letzte Zelle von Zeile 2 steht vorn in Zeile 1 (Folge UND Platz falsch)."""
    roh, text = _gueltig(ZEHN)
    z1, z2 = _werte(text, "Innsbruck")[:2]
    a, b = _zellen(text.split("\n")[z1]), _zellen(text.split("\n")[z2])
    kaputt = _ersetze(_ersetze(text, z1, _zeile(b[-1:] + a[:-1])), z2, _zeile(a[-1:] + b[:-1]))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Reihenfolge", "Platz"))


def test_ac2_zusaetzliche_nicht_gewaehlte_zeile(tmp_path):
    """AC-2: eine nicht gewaehlte Zeile steht im Text -> Verstoss."""
    roh, text = _gueltig(FUENF)
    z1 = _werte(text, "Innsbruck")[0]
    kaputt = _ersetze(text, z1, text.split("\n")[z1] + " · Taupunkt Ø 1°C")
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("nicht gewaehlte", "Taupunkt"))


def test_ac2_zeile_doppelt(tmp_path):
    """AC-2: dieselbe Zeile zweimal im Ortsblock -> Verstoss."""
    roh, text = _gueltig(FUENF)
    z1 = _werte(text, "Innsbruck")[0]
    zellen = _zellen(text.split("\n")[z1])
    _verstoss(_pruefe_orte(tmp_path, roh, _ersetze(text, z1, _zeile(zellen + zellen[:1]))),
              nennt=("doppelt",))


def test_ac2_zeile_nicht_in_der_tabelle_gewaehlt_aber_im_text(tmp_path):
    """AC-2: die Zeile steht laut Tabelle auf 'Telegram aus' -> darf nicht im Text stehen."""
    mit = preset([("wind", None, True), ("gust", None, True)], aktiv=[("wind", "max"), ("gust", "max")])
    ohne = preset([("wind", None, True), ("gust", None, False)], aktiv=[("wind", "max"), ("gust", "max")])
    _verstoss(_pruefe_orte(tmp_path, ohne, telegram(mit)), nennt=("nicht gewaehlte", "Böen"))


# ═══════════ AC-3: Roh/Einfach je Zeile ═══════════

FORMEN = ["wind", "gust", "precipitation", "rain_probability", "cloud_total", "sunshine",
          "wind_direction"]


@pytest.mark.parametrize("mid", FORMEN)
@pytest.mark.parametrize("gerendert,gespeichert", [("raw", "simplified"), ("simplified", "raw")],
                         ids=["roh_statt_einfach", "einfach_statt_roh"])
def test_ac3_falsche_form_je_zeile(tmp_path, mid, gerendert, gespeichert):
    """AC-3: Given die Zeile ist in der Tabelle auf X gestellt, der Text zeigt die andere Form
    / Then Verstoss, der die Zeile und die Form nennt."""
    text = telegram(preset([(mid, gerendert)] + [("temperature", None)],
                           aktiv=[(m, a) for m, a in ALLE_PAARE if m in (mid, "temperature")]))
    roh = preset([(mid, gespeichert), ("temperature", None)],
                 aktiv=[(m, a) for m, a in ALLE_PAARE if m in (mid, "temperature")])
    lauf = _pruefe_orte(tmp_path, roh, text)
    _verstoss(lauf, nennt=("Einfach statt Roh", "Roh statt Einfach"))


@pytest.mark.parametrize("form", ["raw", "simplified", None])
def test_ac3_richtige_form_je_zeile_besteht(tmp_path, form):
    """AC-3: Zeilen mit gespeicherter Form (und ohne: Katalog-Standard) bestehen,
    auch in der Mischung Roh/Einfach je Zeile."""
    zeilen = [(m, form) for m in FORMEN]
    if form is None:
        zeilen = [(m, "raw" if i % 2 else "simplified") for i, m in enumerate(FORMEN)]
    roh = preset(zeilen + [("temperature", None)])
    text = telegram(roh)
    _bestanden(_pruefe_orte(tmp_path, roh, text), text)


def test_ac3_standard_ohne_gespeicherte_form(tmp_path):
    """AC-3: ohne gespeicherte Form gilt der Katalog-Standard (Wolken/Sonne/Windrichtung
    Einfach, Wind/Boeen/Regen/Regenwahrscheinlichkeit Roh); die Gegenform ist ein Verstoss."""
    roh = preset(["wind", "cloud_total", "sunshine", "wind_direction", "rain_probability"])
    text = telegram(roh)
    _bestanden(_pruefe_orte(tmp_path / "a", roh, text), text)
    alle_raw = preset([(m, "raw") for m in ("wind", "cloud_total", "sunshine", "wind_direction",
                                            "rain_probability")])
    _verstoss(_pruefe_orte(tmp_path / "b", roh, telegram(alle_raw)), nennt=("Roh statt Einfach",))


def test_ac3_einzelne_zelle_verfaelscht(tmp_path):
    """AC-3: nur die Wind-Zelle zeigt die Zahl, obwohl Einfach gespeichert ist."""
    roh = preset([("wind", "simplified"), ("temperature", None)],
                 aktiv=[("wind", "max"), ("temperature", "max")])
    text = telegram(roh)
    kaputt = re.sub(r"Wind \S+", "Wind 26 km/h", text, count=1)
    assert kaputt != text
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Roh statt Einfach",))


# ═══════════ AC-4: 3-Tages-Ausblick ═══════════


def _ohne_ausblick(text: str) -> str:
    """Text ohne Ausblick-Kopf und -Zeilen (alle Ortsbloecke)."""
    out, im_ausblick = [], False
    for z in text.split("\n"):
        if z.strip() in ("3-Tages-Ausblick", "3-day outlook"):
            im_ausblick = True
            continue
        if im_ausblick and z.startswith("   ") and not z.startswith("   … "):
            continue
        im_ausblick = False
        out.append(z)
    return "\n".join(out)


@pytest.mark.parametrize("lang,kopf", [("de", "3-Tages-Ausblick"), ("en", "3-day outlook")])
def test_ac4_ausblick_an_besteht_und_traegt_den_kopf(tmp_path, lang, kopf):
    """AC-4: Given Ausblick an / Then der Kopf steht je Ort in der Kontosprache, Exit 0."""
    roh, text = _gueltig(FUENF, lang=lang)
    assert text.count(kopf) == len(ORTE), text
    _bestanden(_pruefe_orte(tmp_path, roh, text, lang=lang), text)


def test_ac4_ausblick_fehlt(tmp_path):
    """AC-4: Ausblick an, aber der Text hat keinen -> Verstoss."""
    roh, text = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, _ohne_ausblick(text))
    _verstoss(lauf, nennt=("Ausblick fehlt",))


def test_ac4_ausblick_nur_bei_einem_ort_fehlt(tmp_path):
    """AC-4: der Ausblick fehlt nur bei einem Ort -> Verstoss, der den Ort nennt."""
    roh, text = _gueltig(FUENF)
    start, ende = _ort_zeilen(text, "Lienz")
    zeilen = text.split("\n")
    kopf = next(i for i in range(start, ende) if zeilen[i].strip() == "3-Tages-Ausblick")
    kaputt = "\n".join(zeilen[:kopf] + zeilen[ende:])
    lauf = _pruefe_orte(tmp_path, roh, kaputt)
    _verstoss(lauf, nennt=("Ausblick fehlt",))
    assert "Lienz" in lauf.ausgabe


def test_ac4_ausblick_aus_aber_im_text(tmp_path):
    """AC-4: Ausblick laut Tabelle aus (outlook_reports leer), der Text hat ihn -> Verstoss."""
    an, text = _gueltig(FUENF)
    aus = preset(FUENF, ausblick=[])
    _bestanden(_pruefe_orte(tmp_path / "a", aus, telegram(aus)), "aus")
    _verstoss(_pruefe_orte(tmp_path / "b", aus, text), nennt=("Ausblick steht im Text",))


def test_ac4_ausblick_kopf_in_falscher_sprache(tmp_path):
    """AC-4: der Ausblick-Kopf ist englisch im deutschen Konto -> Verstoss 'Sprache'."""
    roh, text = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, text.replace("3-Tages-Ausblick", "3-day outlook", 1))
    _verstoss(lauf, nennt=("Sprache",))


def test_ac4_ausblick_je_briefing(tmp_path):
    """AC-4: Ausblick nur im Morgen-Briefing: der Abend-Text ohne Ausblick besteht mit
    --briefing evening, mit --briefing morning fehlt der Ausblick."""
    roh = preset(FUENF, ausblick=["morning"])
    abend = telegram(roh, report_type="evening")
    morgen = telegram(roh, report_type="morning")
    assert "3-Tages-Ausblick" not in abend and "3-Tages-Ausblick" in morgen
    _bestanden(_pruefe_orte(tmp_path / "a", roh, abend, extra=["--briefing", "evening"]), abend)
    _bestanden(_pruefe_orte(tmp_path / "b", roh, morgen, extra=["--briefing", "morning"]), morgen)
    _verstoss(_pruefe_orte(tmp_path / "c", roh, abend, extra=["--briefing", "morning"]),
              nennt=("Ausblick fehlt",))
    _verstoss(_pruefe_orte(tmp_path / "d", roh, morgen, extra=["--briefing", "evening"]),
              nennt=("Ausblick steht im Text",))


# ═══════════ AC-5: Kopf und Sprache ═══════════


@pytest.mark.parametrize("lang,kopf", [("de", f"ORTE — {PRESET_NAME}"), ("en", f"LOCATIONS — {PRESET_NAME}")])
def test_ac5_kopf_je_sprache(lang, kopf):
    """Vorbedingung: der echte Renderer setzt den Kopf ``ORTE — Name`` / ``LOCATIONS — Name``."""
    assert telegram(preset(FUENF), lang=lang).split("\n")[0] == kopf


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_text_in_falscher_sprache(tmp_path, lang):
    """AC-5: Konto-Sprache X, Text in der anderen Sprache -> Verstoss 'Sprache' (Kopf)."""
    andere = "en" if lang == "de" else "de"
    roh = preset(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, telegram(roh, lang=andere), lang=lang)
    _verstoss(lauf, nennt=("Sprache",))


def test_ac5_kopf_ohne_oder_mit_falschem_namen(tmp_path):
    """AC-5: falscher Abo-Name im Kopf -> Verstoss; Kopf ohne Namen ebenfalls."""
    roh, text = _gueltig(FUENF)
    falsch = text.replace(f"ORTE — {PRESET_NAME}", "ORTE — Anderer Name", 1)
    _verstoss(_pruefe_orte(tmp_path / "a", roh, falsch), nennt=("Kopf",))
    ohne = text.replace(f"ORTE — {PRESET_NAME}", "ORTE", 1)
    _verstoss(_pruefe_orte(tmp_path / "b", roh, ohne), nennt=("Kopf",))


def test_ac5_zeilenname_in_falscher_sprache(tmp_path):
    """AC-5: ein Zeilenname ist englisch im deutschen Text -> Verstoss 'Sprache'."""
    roh, text = _gueltig(FUENF)
    kaputt = text.replace("Böen", "Gusts", 1)
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Sprache", "Gusts"))


def test_ac5_datumszeile_in_falscher_sprache(tmp_path):
    """AC-5: die Datumszeile ist englisch im deutschen Text -> Verstoss."""
    roh, text = _gueltig(FUENF)
    kaputt = text.replace("Datum: ", "Date: ", 1)
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Sprache", "Datumszeile"))


def test_ac5_en_text_en_konto_besteht_mit_vollen_zeilen(tmp_path):
    """AC-5: englische Zeilennamen ueber alle 25 Zeilen bestehen im englischen Konto."""
    roh, text = _gueltig([], lang="en")
    _bestanden(_pruefe_orte(tmp_path, roh, text, lang="en"), text)


# ═══════════ AC-6: Zeile ohne Wert an einem Ort ═══════════


def test_ac6_zeile_ohne_wert_mit_hinweis_besteht(tmp_path):
    """AC-6: eine Groesse hat an keinem Ort einen Wert; der Renderer laesst die Zelle weg
    und zaehlt sie im Hinweis -> Exit 0."""
    roh = preset(ZEHN + ["wind_direction"])
    text = telegram(roh, result=voll_result(ohne_werte=("wind_direction_avg",)))
    assert "gewählte Wettergrößen ohne Wert" in text
    _bestanden(_pruefe_orte(tmp_path, roh, text), text)


def test_ac6_hinweis_entfernt_ist_wegfall(tmp_path):
    """AC-6: derselbe Text ohne den Hinweis ist ein Wegfall ohne Hinweis -> Verstoss."""
    roh = preset(ZEHN + ["wind_direction"])
    text = telegram(roh, result=voll_result(ohne_werte=("wind_direction_avg",)))
    kaputt = "\n".join(z for z in text.split("\n") if "ohne Wert" not in z)
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("fehlen ohne Hinweis", "Windrichtung"))


def test_ac6_hinweis_mit_falscher_zahl(tmp_path):
    """AC-6: der Hinweis nennt eine andere Zahl als fehlende Zeilen -> Verstoss."""
    roh = preset(ZEHN + ["wind_direction"])
    text = telegram(roh, result=voll_result(ohne_werte=("wind_direction_avg",)))
    kaputt = text.replace("+1 gewählte", "+4 gewählte")
    assert kaputt != text
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Hinweis", "weicht ab"))


def test_ac6_ort_ohne_jeden_wert(tmp_path):
    """AC-6: ein Ort ohne Daten (Abruf-Fehler) traegt keinen Werteblock; die anderen Orte
    werden geprueft; ein Wegfall bei einem anderen Ort bleibt ein Verstoss."""
    ids = ["golden-0", "golden-1", "golden-2", "golden-x"]
    namen = {**ORTE, "golden-x": "Brenner"}
    roh = preset(FUENF)
    roh["location_ids"] = ids
    text = telegram(roh, result=voll_result(mit_fehlerort=True))
    assert "Fehler:" in text
    _bestanden(_pruefe_orte(tmp_path / "a", roh, text, orte=namen), text)
    z1 = _werte(text, "Innsbruck")[0]
    _verstoss(_pruefe_orte(tmp_path / "b", roh, _ersetze(text, z1, _zeile(_zellen(text.split("\n")[z1])[:3])),
                           orte=namen), nennt=("fehlen ohne Hinweis",))


def test_ac6_leere_telegram_spalte_zeigt_keine_werte(tmp_path):
    """AC-6: alle Zeilen auf 'Telegram aus': der Renderer schreibt 'keine Werte' je Ort."""
    roh = preset([(m, None, False) for m in FUENF], aktiv=[(m, a) for m, a in ALLE_PAARE if m in FUENF])
    text = telegram(roh)
    assert "keine Werte" in text
    _bestanden(_pruefe_orte(tmp_path / "a", roh, text), text)
    _verstoss(_pruefe_orte(tmp_path / "b", roh, text.replace("keine Werte", "")), nennt=("keine Werte",))


def test_ac6_keine_werte_neben_werten_ist_verstoss(tmp_path):
    """AC-6: 'keine Werte' steht in einem Ort, der Werte zeigt -> Verstoss."""
    roh, text = _gueltig(FUENF)
    z1 = _werte(text, "Kufstein")[0]
    zeilen = text.split("\n")
    zeilen.insert(z1 + 1, "   keine Werte")
    _verstoss(_pruefe_orte(tmp_path, roh, "\n".join(zeilen)), nennt=("keine Werte", "neben Werten"))


def test_ac6_nicht_abbildbarer_eintrag_der_grundauswahl_zaehlt_im_hinweis(tmp_path):
    """AC-6: ein gewaehlter Eintrag ohne Renderer-Zeile (unbekannte Groesse in
    ``active_metrics``) steht im Hinweis 'ohne Wert' (Zaehler des Renderers), obwohl jede
    abbildbare Zeile steht -> kein Verstoss."""
    roh = preset(FUENF)
    roh["display_config"]["active_metrics"].append({"metric_id": "unbekannt_xyz", "aggregation": "max"})
    text = telegram(roh)
    assert "+1 gewählte Wettergrößen ohne Wert" in text, text
    _bestanden(_pruefe_orte(tmp_path, roh, text), text)


def test_ac2_drei_wertzeilen_statt_zwei(tmp_path):
    """AC-2: Zeile 2 ist auf zwei Zeilen verteilt (insgesamt drei Wertzeilen) -> Verstoss."""
    roh, text = _gueltig(ZEHN)
    z2 = _werte(text, "Innsbruck")[1]
    zellen = _zellen(text.split("\n")[z2])
    kaputt = _ersetze(text, z2, _zeile(zellen[:1]) + "\n" + _zeile(zellen[1:]))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Wertzeilen",))


# ═══════════ AC-7: Ortsfolge ═══════════


def test_ac7_ortsfolge_aus_dem_abo(tmp_path):
    """AC-7: die Orte stehen in der Folge ``location_ids``; eine andere Folge -> Verstoss."""
    roh, text = _gueltig(FUENF)
    umgekehrt = {**roh, "location_ids": list(reversed(roh["location_ids"]))}
    _bestanden(_pruefe_orte(tmp_path / "a", roh, text), text)
    _verstoss(_pruefe_orte(tmp_path / "b", umgekehrt, text), nennt=("Ortsfolge",))


def test_ac7_ort_fehlt_ohne_hinweis(tmp_path):
    """AC-7: ein Ort fehlt ganz, ohne Ueberlauf-Hinweis -> Verstoss."""
    roh, text = _gueltig(FUENF)
    start, ende = _ort_zeilen(text, "Kufstein")
    zeilen = text.split("\n")
    kaputt = "\n".join(zeilen[:start] + zeilen[ende:])
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Ort(e) fehlen ohne Hinweis",))


def test_ac7_ortsnamen_unbekannt_ist_hinweis_kein_verstoss(tmp_path):
    """AC-7: ohne --orte steht im Preset nur die Kennung; die Ortsfolge bleibt ungeprueft
    (Hinweis), die uebrigen Pruefungen laufen."""
    roh, text = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, text, orte=None)
    _bestanden(lauf, text)
    assert "Ortsfolge nicht geprueft" in lauf.ausgabe


# ═══════════ AC-8: Kurzstil = Orte-SMS ═══════════


def test_ac8_kurzstil_text_ist_die_orte_sms(tmp_path):
    """AC-8: Given display_config.telegram_style = kurzform / Then der Telegram-Text ist
    der Orte-SMS-Text, besteht, in jeder Sprache."""
    roh = preset(KURZ_ZEILEN, stil="kurzform")
    for lang in ("de", "en"):
        sms, tg = rendere(roh, lang=lang)
        assert sms == tg
        _bestanden(_pruefe_orte(tmp_path / lang, roh, tg, lang=lang), tg)


KURZ_ZEILEN = ["wind", "precipitation", "rain_probability", "temperature", "gust", "cloud_total"]


@pytest.mark.parametrize("alt,neu", [(" R-", " Regen-"), (" PR70%@13", " Regenwahrscheinlichkeit70%@13"),
                                      (" W-", " Wind-"), (" D11", " Max11")],
                         ids=["regen", "pop", "wind", "temp"])
def test_ac8_uebersetztes_kuerzel_ist_verstoss(tmp_path, alt, neu):
    """AC-8: ein Kuerzel des Kurzstils ist ausgeschrieben/uebersetzt -> Verstoss."""
    roh = preset(KURZ_ZEILEN, stil="kurzform")
    tg = rendere(roh)[1]
    assert alt in tg, tg
    lauf = _pruefe_orte(tmp_path, roh, tg.replace(alt, neu, 1))
    _verstoss(lauf, nennt=("Register-Kuerzel",))


def test_ac8_normalstil_text_im_kurzstil(tmp_path):
    """AC-8: Kurzstil gespeichert, gesendet wurde der ausfuehrliche Text -> Verstoss."""
    kurz = preset(FUENF, stil="kurzform")
    lauf = _pruefe_orte(tmp_path, kurz, telegram(preset(FUENF)))
    _verstoss(lauf, nennt=("Normalstil statt Kurzstil",))


def test_ac8_kurzstil_text_im_normalstil(tmp_path):
    """AC-8: Normalstil gespeichert, gesendet wurde der Kurztext -> Verstoss (Kopf fehlt)."""
    kurz = preset(FUENF, stil="kurzform")
    lauf = _pruefe_orte(tmp_path, preset(FUENF), rendere(kurz)[1])
    assert lauf.code == 1, lauf.ausgabe


def test_ac8_kurzstil_zu_lang_und_ortsfolge(tmp_path):
    """AC-8: ueber 160 Zeichen und Ortsteile in falscher Folge sind Verstoesse."""
    roh = preset(FUENF, stil="kurzform")
    tg = rendere(roh)[1]
    _verstoss(_pruefe_orte(tmp_path / "a", roh, tg + " " + "O9 " * 40), nennt=("Laenge",))
    teile = re.split(r" (?=O\d+ )", tg)
    teile[0], teile[1] = teile[1], teile[0]
    _verstoss(_pruefe_orte(tmp_path / "b", roh, " ".join(teile)), nennt=("aufsteigender",))


# ═══════════ AC-9: Mitschrift, Mandant, Exit 2 ═══════════


def test_ac9_mitschrift_modus_liest_nur_eigenen_nutzer_ab_zeitpunkt(tmp_path):
    """AC-9: Mitschrift mit Eintraegen zweier Nutzer und aelteren Eintraegen: geprueft wird
    nur der juengste Telegram-Eintrag von --user-id ab --seit; der fremde (falsche) Eintrag
    stoert nicht, derselbe Eintrag mit der Kennung des fremden Nutzers faellt durch."""
    roh, text = _gueltig(ZEHN)
    falsch = text.replace("Böen", "Gusts", 1)
    m = _mitschrift(tmp_path / "m.jsonl", [
        {"zeit": "2026-11-29T09:00:00+00:00", "kanal": "telegram", "user_id": "u-eigen",
         "empfaenger": "*********123", "text": falsch},           # alt
        {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "telegram", "user_id": "u-eigen",
         "empfaenger": "*********123", "text": text},
        {"zeit": "2026-11-29T10:00:02+00:00", "kanal": "telegram", "user_id": "u-fremd",
         "empfaenger": "*********456", "text": falsch},           # fremd, juenger
    ])
    ab = ["--mitschrift", str(m), "--seit", "2026-11-29T10:00:00+00:00"]
    gut = _pruefe_orte(tmp_path / "a", roh, None, extra=ab + ["--user-id", "u-eigen"])
    _bestanden(gut, text)
    fremd = _pruefe_orte(tmp_path / "b", roh, None, extra=ab + ["--user-id", "u-fremd"])
    assert fremd.code == 1, fremd.ausgabe
    nur_alt = _pruefe_orte(tmp_path / "c", roh, None, extra=[
        "--mitschrift", str(m), "--seit", "2026-11-29T09:30:00+00:00", "--user-id", "u-eigen"])
    _bestanden(nur_alt, text)


def test_ac9_mitschrift_prueft_den_juengsten_eintrag_des_nutzers(tmp_path):
    """AC-9: zwei eigene Eintraege ab ``--seit`` (Telegram-Test zweimal geschickt): geprueft
    wird der juengste, in beiden Reihenfolgen der Richtigkeit."""
    roh, text = _gueltig(ZEHN)
    falsch = text.replace("Böen", "Gusts", 1)
    ab = ["--seit", "2026-11-29T10:00:00+00:00", "--user-id", "u-eigen"]

    def eintrag(zeit, inhalt):
        return {"zeit": zeit, "kanal": "telegram", "user_id": "u-eigen", "empfaenger": "x", "text": inhalt}

    neu_richtig = _mitschrift(tmp_path / "a.jsonl", [eintrag("2026-11-29T10:00:01+00:00", falsch),
                                                     eintrag("2026-11-29T10:00:05+00:00", text)])
    neu_falsch = _mitschrift(tmp_path / "b.jsonl", [eintrag("2026-11-29T10:00:01+00:00", text),
                                                    eintrag("2026-11-29T10:00:05+00:00", falsch)])
    _bestanden(_pruefe_orte(tmp_path / "x", roh, None, extra=["--mitschrift", str(neu_richtig)] + ab), text)
    lauf = _pruefe_orte(tmp_path / "y", roh, None, extra=["--mitschrift", str(neu_falsch)] + ab)
    assert lauf.code == 1, lauf.ausgabe


def test_ac9_mitschrift_ohne_eintrag_des_nutzers_ist_exit_2(tmp_path):
    """AC-9: kein Telegram-Eintrag des Nutzers ab --seit -> Exit 2, nie bestanden."""
    roh, text = _gueltig(FUENF)
    m = _mitschrift(tmp_path / "m.jsonl", [
        {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "telegram", "user_id": "u-fremd",
         "empfaenger": "x", "text": text},
        {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "sms", "user_id": "u-eigen",
         "empfaenger": "x", "text": "O1 W-"},
    ])
    lauf = _pruefe_orte(tmp_path / "a", roh, None, extra=[
        "--mitschrift", str(m), "--user-id", "u-eigen", "--seit", "2026-11-29T09:00:00+00:00"])
    assert lauf.code == 2 and "nichts zu pruefen" in lauf.ausgabe, lauf.ausgabe


def test_ac9_lang_fehlt_ist_exit_2(tmp_path):
    roh, text = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, text, lang=None)
    assert lauf.code == 2 and "--lang" in lauf.ausgabe, lauf.ausgabe


def test_ac9_trip_konfiguration_ist_exit_2(tmp_path):
    """AC-9: ein Trip-JSON als Konfiguration des Orts-Vergleichs -> Exit 2 mit klarer Meldung."""
    from tests.tdd.test_3099_sms_resolver import _liste, _trip_dict

    lauf = _pruefe_orte(tmp_path, _trip_dict(_liste(["wind"])), "ORTE — x", orte=None)
    assert lauf.code == 2 and "kein Orts-Vergleich" in lauf.ausgabe, lauf.ausgabe


def test_ac9_leerer_text_ist_exit_2(tmp_path):
    roh, _text = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, "  \n")
    assert lauf.code == 2 and "leerer Text" in lauf.ausgabe, lauf.ausgabe


def test_ac9_huelle_mit_ortsnamen(tmp_path):
    """AC-9: die Huelle ``{"preset": ..., "orte": {...}}`` liefert die Ortsnamen ohne --orte."""
    roh, text = _gueltig(FUENF)
    huelle = {"preset": roh, "orte": ORTE}
    _bestanden(_pruefe_orte(tmp_path, huelle, text, orte=None), text)
    umgekehrt = {"preset": {**roh, "location_ids": list(reversed(roh["location_ids"]))}, "orte": ORTE}
    _verstoss(_pruefe_orte(tmp_path / "b", umgekehrt, text, orte=None), nennt=("Ortsfolge",))


def test_ac9_orte_argument_gewinnt_gegen_die_huelle(tmp_path):
    """F003: Widersprechen sich die Ortsnamen der Huelle und ``--orte``, gilt ``--orte``
    (ausdrueckliche Angabe des Aufrufs; ``telegram_orte_soll``: ``{**huelle, **orte}``)."""
    roh, text = _gueltig(FUENF)
    falsch = {oid: f"Falsch {i}" for i, oid in enumerate(ORTE)}
    # Huelle falsch, --orte richtig -> bestanden (die Huelle ueberstimmt --orte nie)
    _bestanden(_pruefe_orte(tmp_path / "a", {"preset": roh, "orte": falsch}, text, orte=ORTE), text)
    # Huelle richtig, --orte falsch -> Verstoss (die falschen Namen aus --orte gelten)
    lauf = _pruefe_orte(tmp_path / "b", {"preset": roh, "orte": ORTE}, text, orte=falsch)
    assert lauf.code == 1, lauf.ausgabe


# ═══════════ AC-10: Register, Parser, Soll ═══════════


def test_ac10_register_gleich_produkt():
    """AC-10: Handregister (Paar -> Renderer-Zeile, Zeilen mit zwei Telegram-Formen, Standard
    Einfach) gegen das Produkt (Drift-Waechter; echte Objekte, ohne Mock)."""
    from app.metric_catalog import STELLEN_ZWEI_FORMEN, standard_form
    from output.renderers.email.compare_html import CV2_ZEILEN

    mod = _lade("_telegram_pruefung_orte_drift", MODUL)
    produkt = {(z["metric_id"], z["aggregation"]): z["key"] for z in CV2_ZEILEN if "metric_id" in z}
    assert mod.PAAR_ZU_KEY == produkt
    id_zu_key = {mid: key for (mid, _a), key in produkt.items()}
    zwei = {key for (mid, _a), key in produkt.items() if "telegram" in STELLEN_ZWEI_FORMEN.get(mid, ())}
    assert set(mod.ZWEI_FORMEN) == zwei, (set(mod.ZWEI_FORMEN) ^ zwei)
    einfach = {key for (mid, _a), key in produkt.items()
               if key in zwei and standard_form(mid) == "simplified"}
    assert set(mod.STANDARD_EINFACH) == einfach
    assert id_zu_key  # Beschriftungen je Zeile stehen im Katalog beider Sprachen
    from i18n import t

    for key in produkt.values():
        for lang in ("de", "en"):
            assert t(f"vergleich.zeile.{key}", lang) != f"vergleich.zeile.{key}"


def test_ac10_parser_zerlegt_bloecke_und_zellen():
    """AC-10: ``telegram_ortsbloecke``/``telegram_zellen`` am echten Text: Kopf, Ortsbloecke
    mit eingerueckten Zeilen, Gewitter-Zelle mit eigenem Trenner bleibt EINE Zelle, die
    laengste Beschriftung gewinnt (``Wolken tief`` vor ``Wolken``)."""
    mod = _lade("_kanal_parser_orte", HOOKS / "_kanal_parser.py")
    text = telegram(preset(["thunder", "cloud_total", "cloud_low", "wind"]))
    kopf, bloecke = mod.telegram_ortsbloecke(text)
    assert kopf[0].startswith("ORTE — ") and [n for n, _z in bloecke] == list(ORTE.values())
    assert mod.telegram_ortsbloecke(text, list(ORTE.values()))[1] == bloecke
    lienz = dict(bloecke)["Lienz"]
    zellen = mod.telegram_zellen(lienz[0], ["Gewitter", "Wolken", "Wolken tief", "Wind"])
    labels = [lbl for lbl, _w in zellen]
    assert labels == ["Gewitter", "Wolken", "Wolken tief", "Wind"], zellen
    gewitter = dict(zellen)["Gewitter"]
    assert gewitter.startswith("mittel") and "Hagel" in gewitter, zellen
    assert dict(zellen)["Wolken"] != dict(zellen)["Wolken tief"]
    assert mod.telegram_zellen("3-Tages-Ausblick", ["Wind"]) is None


def test_ac10_ortsbloecke_grenzfaelle():
    """AC-10: Leerzeile beendet den Block (Fussnote gehoert zu keinem Ort); Zeilen ohne
    Einrueckung nach dem ersten Block sind nie Kopf; ein Name hinter einer Zeile ohne
    Einrueckung ist keiner (Fortsetzung eines Warntextes)."""
    mod = _lade("_kanal_parser_grenzen", HOOKS / "_kanal_parser.py")
    text = "ORTE — X\nDatum: d\n\nA\n   w 1\n\n   Fussnote\nB\n   w 2\nFortsetzung\nC\n   w 3"
    kopf, bloecke = mod.telegram_ortsbloecke(text, ["A", "B", "C"])
    assert kopf == ["ORTE — X", "Datum: d"]
    assert bloecke == [("A", ["w 1"]), ("B", ["w 2"]), ("C", ["w 3"])]
    kopf2, bloecke2 = mod.telegram_ortsbloecke(text)
    assert kopf2 == ["ORTE — X", "Datum: d"]
    assert [n for n, _z in bloecke2] == ["A", "B"], bloecke2  # "C" folgt einer Fortsetzungszeile


def test_ac9_trenner_im_text_teilt_die_eine_nachricht_nicht(tmp_path):
    """AC-9: die Orts-Nachricht ist EINE (kein Bubble-Trenner wie beim Trip): eine Zeile
    ``---`` im Text laesst die uebrigen Ortsbloecke im Text."""
    roh, text = _gueltig(FUENF)
    zeilen = text.split("\n")
    zeilen.insert(zeilen.index("Lienz"), "---")
    _bestanden(_pruefe_orte(tmp_path, roh, "\n".join(zeilen)), "mit Trenner")


def test_ac10_orakel_parser_im_hook_liest_den_echten_text():
    """AC-10: ``parse_compare_telegram`` (aus dem Orakel in den Hook verlegt) liest je Ort die
    Zellenfolge ueber beide Wertzeilen; ein alter Ueberlauf-Hinweis liefert seine Zahl, die
    uebrigen Hinweise zaehlen nicht als Zelle."""
    parser = _lade("_kanal_parser_parse", HOOKS / "_kanal_parser.py")
    labels = sorted([("Temp max", "temp"), ("Wind", "wind"), ("Böen", "gust"), ("Regen", "regen"),
                     ("Wolken", "wolken"), ("Gewitter", "gewitter"), ("UV max", "uv"),
                     ("Regenwahrscheinlichkeit", "pop"), ("Luftfeuchte Ø", "feuchte"),
                     ("Sonne", "sonne")], key=lambda p: -len(p[0]))
    text = telegram(preset(ZEHN))
    ergebnis, hinweis = parser.parse_compare_telegram(text, list(ORTE.values()), labels)
    assert hinweis is None
    erwartet = ["pop", "gust", "regen", "temp", "wind", "gewitter", "wolken", "uv", "feuchte", "sonne"]
    assert ergebnis == {ort: erwartet for ort in ORTE.values()}
    alt = text.replace("   3-Tages-Ausblick", "   … +3 weitere Wettergrößen (vollständig per E-Mail)\n"
                                              "   3-Tages-Ausblick", 1)
    assert parser.parse_compare_telegram(alt, list(ORTE.values()), labels)[1] == 3
    assert parser.compare_telegram_erwartung(None) == ([], 0)
    assert parser.compare_telegram_erwartung(["a", "b"]) == (["a", "b"], 0)


def test_ac10_soll_aus_rohem_preset():
    """AC-10: das Soll kommt aus ``placements.rows``: Folge, Telegram aus, Rest hinten,
    Form je Zeile (gespeichert bzw. Katalog-Standard), Beschriftung in der Kontosprache."""
    mod = _lade("_telegram_pruefung_orte_soll", MODUL)
    roh = preset([("wind", "simplified"), ("gust", None, False), ("cloud_total", None), ("temperature", "raw")],
                 aktiv=[("temperature", "max"), ("temperature", "min"), ("wind", "max"), ("gust", "max"),
                        ("cloud_total", "avg"), ("uv_index", "max")], ausblick=["evening"])
    soll = mod.telegram_orte_soll(roh, "en", ORTE)
    assert [z["key"] for z in soll["zeilen"]] == ["wind_max", "cloud_avg", "temp_max", "temp_min", "uv_max"]
    assert [z["einfach"] for z in soll["zeilen"]] == [True, True, None, None, None]
    assert [z["label"] for z in soll["zeilen"]][:2] == ["Wind", "Clouds"]
    assert soll["orte"] == list(ORTE.values()) and soll["abo_name"] == PRESET_NAME
    assert soll["ausblick_briefings"] == ("evening",) and soll["stil"] == "rich"
    assert mod.telegram_orte_soll(preset(FUENF, stil="kurzform"))["stil"] == "kurzform"
    doppelt = preset([("wind", None, False), ("gust", None, True)],
                     aktiv=[("wind", "max"), ("gust", "max")],
                     extra_zeilen=[zeile("wind", telegram=True)])
    assert [z["key"] for z in mod.telegram_orte_soll(doppelt)["zeilen"]] == ["gust_max"]
    with pytest.raises(ValueError):
        mod.telegram_orte_soll({"id": "trip-1", "stages": []})


def test_ac10_soll_nicht_durch_produkt_resolver():
    """AC-10: der Validator liest das Soll ohne die Aufloesung des Produkts (Spiegel-Test-
    Verbot): kein ``resolve_*``/``placements_view`` und kein Renderer-Import im Pruef-Modul."""
    quelle = MODUL.read_text(encoding="utf-8")  # doc-compliance-test
    for verboten in ("resolve_compare_render_options", "resolve_channel_lists",
                     "orte_renderer_ids", "placements_view", "from output", "import output",
                     "from services", "import services"):
        assert verboten not in quelle, verboten


# ═══════════ AC-9 (Server-Abgleich mit #3572): ``orte`` und ``auto`` = ``vergleich`` ═══════════


@pytest.mark.parametrize("kontext", ["orte", "auto"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac9_kontext_orte_und_auto_bestehen_wie_vergleich(tmp_path, kontext, lang):
    """AC-9: Das Kontextschema von #3572 bleibt; Telegram gilt fuer JEDEN Orte-Kontext
    (``orte``, ``vergleich``, ``auto`` mit Orts-Konfiguration)."""
    roh, text = _gueltig(ZEHN, lang=lang)
    _bestanden(_pruefe_orte(tmp_path, roh, text, lang=lang, extra=["--kontext", kontext]), text)


@pytest.mark.parametrize("kontext", ["orte", "auto"])
def test_ac9_kontext_orte_und_auto_erkennen_verstoss_wie_vergleich(tmp_path, kontext):
    """AC-9 Gegenprobe: derselbe Verstoss (Folge/Platz) wird in ``orte``/``auto`` erkannt."""
    roh, text = _gueltig(ZEHN)
    z1, z2 = _werte(text, "Innsbruck")[:2]
    a, b = _zellen(text.split("\n")[z1]), _zellen(text.split("\n")[z2])
    kaputt = _ersetze(_ersetze(text, z1, _zeile(b[-1:] + a[:-1])), z2, _zeile(a[-1:] + b[:-1]))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt, extra=["--kontext", kontext]),
              nennt=("Reihenfolge", "Platz"))
