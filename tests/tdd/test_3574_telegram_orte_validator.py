"""#3574 (S4 von Epic #3090): Kanal-Validator Telegram, Orte -- Format seit #3710 (ADR-0134),
Stand #3869 (Legende im Kopf, Ausblick sichtbar, Auffaelliges sichtbar; Tabellen, Legende
und "ohne Wert" im Einzelnen: ``test_3869_telegram_orte_validator.py``).

SPEC: docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md (AC-1 bis AC-10),
      docs/specs/modules/telegram_orte_steckbrief.md (AC-14: Kopf + je Ort eine Nachricht)

Pruefling: ``.claude/hooks/kanal_validator.py --kanal telegram --kontext vergleich``
als Unterprozess (wie im Betrieb). Ist-Nachrichten aus dem ECHTEN Versand-Einstieg
(``compare_kanaltexte_rendern``: ``[Kopf, Ort_1, ..., Ort_n]`` in Telegram-HTML),
Konfiguration = das rohe Preset, das der Renderer bekam. Das Soll leitet der Validator
selbst aus ``placements.rows`` und dem statischen Register ab. Verstoesse entstehen durch
gezielte Verfaelschung gueltiger Nachrichten oder durch eine andere Konfiguration als
die, mit der gerendert wurde. Kein Mock()/patch().

CLI-Vertrag, den diese Tests festschreiben
------------------------------------------
    kanal_validator.py --kanal telegram --kontext vergleich --konfig PFAD
                       (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO])
                       --lang de|en [--orte PFAD] [--briefing morning|evening] [--log-dir DIR]

* Normalstil: eine Zustellung = Kopf + je Ort eine Nachricht (``--text-datei``: getrennt
  durch eine Zeile ``---``; Mitschrift: alle Telegram-Eintraege des Nutzers ab ``--seit``).
* Exit 0 bestanden, 1 Verstoss (Meldung nennt Ort und Zeile), 2 Lade-/Argumentfehler.
* Kurzstil (``display_config.telegram_style == "kurzform"``): EINE Nachricht, die Orte-SMS.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from tests.helpers.kurzform_zeilen import kurzform_als_sms
from tests.tdd._telegram_orte_fixtures import (
    ACHT, ALLE_PAARE, FUENF, ORTE, PRESET_NAME, SIEBEN, ZEHN, preset, rendere, telegram,
    voll_result, zeile,
)
from tests.tdd.test_3571_kanal_validator import _bestanden, _mitschrift, _pruefe, _verstoss

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS = REPO_ROOT / ".claude" / "hooks"
MODUL = HOOKS / "_telegram_pruefung_orte.py"

KONTEXT = ["--kontext", "vergleich"]
#: Trenner der Nachrichten in ``--text-datei`` (wie die Trip-Bubbles, #3573).
TRENNER = "\n---\n"
AUSBLICK = ("3-Tages-Ausblick", "3-day outlook")
BLOCK_AUF = "<blockquote expandable>"
BLOCK_ZU = "</blockquote>"


def _lade(name: str, pfad: Path):
    if str(HOOKS) not in sys.path:
        sys.path.insert(0, str(HOOKS))
    spec = importlib.util.spec_from_file_location(name, pfad)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_PARSER = _lade("_kanal_parser_3574", HOOKS / "_kanal_parser.py")


def _labels() -> list[str]:
    from i18n import t

    keys = _lade("_telegram_pruefung_orte_labels", MODUL).PAAR_ZU_KEY.values()
    return [t(f"vergleich.zeile.{k}", sp) for k in keys for sp in ("de", "en")]


LABELS = _labels()


def _datei(text: "list[str] | str") -> str:
    return TRENNER.join(text) if isinstance(text, list) else text


def _pruefe_orte(tmp_path: Path, roh: dict, text: "list[str] | str | None", *,
                 lang: str | None = "de", extra: list[str] | None = None, orte: dict | None = ORTE):
    argv = list(KONTEXT) + list(extra or [])
    if orte is not None:
        opfad = tmp_path / "orte.json"
        tmp_path.mkdir(parents=True, exist_ok=True)
        opfad.write_text(json.dumps(orte, ensure_ascii=False), encoding="utf-8")
        argv += ["--orte", str(opfad)]
    return _pruefe(tmp_path, "telegram", roh, None if text is None else _datei(text),
                   lang=lang, extra=argv)


def _gueltig(zeilen: list, **kw) -> tuple[dict, list[str]]:
    roh = preset(zeilen, **{k: v for k, v in kw.items() if k in ("aktiv", "ausblick", "stil", "name")})
    return roh, telegram(roh, lang=kw.get("lang", "de"), report_type=kw.get("report_type"),
                         result=kw.get("result"))


def _klar(zeile: str) -> str:
    return _PARSER.telegram_klartext(zeile).strip()


def _ort(msgs: list[str], name: str) -> int:
    """Index der Nachricht des Ortes ``name``."""
    return next(i for i, m in enumerate(msgs) if _klar(m.split("\n")[0]) == f"📍 {name}")


def _werte(zeilen: list[str]) -> tuple[list[int], list[int]]:
    """(sichtbare, aufklappbare) Zeilen-Indizes der Werte einer Ortsnachricht; die Zeilen
    des Ausblicks (seit #3869 sichtbar VOR dem aufklappbaren Block) zaehlen nicht."""
    sicht: list[int] = []
    auf: list[int] = []
    im_block = im_ausblick = False
    for i, z in enumerate(zeilen[1:], start=1):
        im_block = im_block or z.startswith(BLOCK_AUF)
        k = _klar(z)
        im_ausblick = not im_block and (im_ausblick or k in AUSBLICK)
        if not im_ausblick and _PARSER.telegram_zellen(k, LABELS):
            (auf if im_block else sicht).append(i)
    return sicht, auf


def _block(zeilen: list[str]) -> int:
    return next(i for i, z in enumerate(zeilen) if z.startswith(BLOCK_AUF))


def _bearbeite(msgs: list[str], ort: str, f) -> list[str]:
    """Wendet ``f(zeilen) -> zeilen`` auf die Ortsnachricht an; das schliessende
    ``</blockquote>`` bleibt am Nachrichtenende."""
    msgs = list(msgs)
    i = _ort(msgs, ort)
    zu = msgs[i].endswith(BLOCK_ZU)
    zeilen = (msgs[i][:-len(BLOCK_ZU)] if zu else msgs[i]).split("\n")
    msgs[i] = "\n".join(f(list(zeilen))) + (BLOCK_ZU if zu else "")
    return msgs


def _ohne(idx: list[int]):
    return lambda z: [x for i, x in enumerate(z) if i not in idx]


def _einfuegen(nach: int, *neu: str):
    return lambda z: z[:nach + 1] + list(neu) + z[nach + 1:]


# ═══════════ AC-1: Richtige Zustellung besteht (Auswahl, Folge, sichtbar / aufklappbar) ═══════════


@pytest.mark.parametrize("zeilen", [FUENF, SIEBEN, ACHT, ZEHN, list(reversed(ZEHN)), []],
                         ids=["fuenf", "sieben", "acht", "zehn", "zehn_umgekehrt", "nie_eingestellt"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_richtiger_text_besteht(tmp_path, zeilen, lang):
    """AC-1: Given gespeicherte Telegram-Spalte (Folge ungleich Katalog) und die dazu
    echt gerenderten Nachrichten / When --kontext vergleich / Then Exit 0."""
    roh, msgs = _gueltig(zeilen, lang=lang)
    _bestanden(_pruefe_orte(tmp_path, roh, msgs, lang=lang), _datei(msgs))


def test_ac1_zehn_zeilen_stehen_acht_sichtbar_zwei_aufklappbar():
    """Vorbedingung des Nachweises: der echte Renderer zeigt bei zehn Zeilen je Ort sieben
    Werte und dazu "UV max" (Platz 8, gelb, #3869) sichtbar (je Zeile einer) und zwei im
    aufklappbaren Block, ohne Kappungshinweis.
    Die Gewitter-Zeile traegt ihre Herkunft mit demselben Trenner (``Gewitter mittel ·
    CAPE, Blitzdichte · Hagel: ja``) und bleibt EIN Wert."""
    _roh, msgs = _gueltig(ZEHN)
    assert len(msgs) == 1 + len(ORTE)
    for ort in ORTE.values():
        zeilen = msgs[_ort(msgs, ort)].split("\n")
        sicht, auf = _werte(zeilen)
        assert (len(sicht), len(auf)) == (8, 2), msgs
        assert "UV max" in zeilen[sicht[7]] and zeilen[sicht[7]].startswith("🟡"), zeilen[sicht[7]]
        assert all(len(_PARSER.telegram_zellen(_klar(zeilen[i]), LABELS)) == 1 for i in sicht + auf)
    # #3869: kein Kuerzungshinweis mehr, auch nicht beim Stundenverlauf.
    text = _datei(msgs)
    assert "weitere Wettergrößen" not in text and "vollständig" not in text


def test_ac1_telegram_aus_und_rest_hinten():
    """AC-1: ``places.telegram: false`` nimmt die Zeile heraus; eine Zeile der Grundauswahl
    ohne eigene Tabellenzeile steht hinten (ueberall an)."""
    roh = preset([("wind", None, True), ("gust", None, False), ("temperature", None, True)],
                 aktiv=[("temperature", "max"), ("wind", "max"), ("gust", "max"), ("uv_index", "max")])
    ort = _klar(telegram(roh)[1])
    # #3840: geprueft wird der Wertebereich vor dem Ausblick -- der gedrehte Ausblick
    # traegt eigene Zeilennamen ("Böen km/h") und folgt seiner eigenen Auswahl.
    from i18n import t

    ort = ort.split(t("telegram.kopf.ausblick", "de"))[0]
    assert "Böen" not in ort and ort.index("Wind") < ort.index("Temp max") < ort.index("UV max")


def test_ac1_aktive_auswahl_begrenzt_die_zeilen(tmp_path):
    """AC-1: die Tabelle zeigt mehr, als die Grundauswahl (``active_metrics``) erlaubt: es
    gilt der Schnitt; eine Zeile ausserhalb der Grundauswahl im Text ist ein Verstoss."""
    breit = preset(ZEHN)
    schmal = preset(ZEHN, aktiv=[("temperature", "max"), ("wind", "max"), ("gust", "max")])
    msgs_schmal = telegram(schmal)
    _bestanden(_pruefe_orte(tmp_path / "a", schmal, msgs_schmal), _datei(msgs_schmal))
    lauf = _pruefe_orte(tmp_path / "b", schmal, telegram(breit))
    _verstoss(lauf, nennt=("nicht gewaehlte",))


def test_ac1_slot_ohne_grundauswahl_kein_telegram_eintrag_ist_trotzdem_pruefbar(tmp_path):
    """AC-1: ein Preset OHNE ``placements`` (nie eingestellt) gilt wie die Grundauswahl-
    Tabelle: alle 25 Zeilen; sichtbar die Plaetze 1-7 und die drei auffaelligen dahinter
    (#3869), der Rest aufklappbar."""
    roh = preset([])
    del roh["display_config"]["placements"]
    msgs = telegram(roh)
    _bestanden(_pruefe_orte(tmp_path, roh, msgs), _datei(msgs))
    zeilen = msgs[_ort(msgs, "Innsbruck")].split("\n")
    sicht, auf = _werte(zeilen)
    assert (len(sicht), len(auf)) == (10, 15)
    assert all(zeilen[i].startswith(("🟡", "🟠", "🔴")) for i in sicht[7:]), zeilen
    assert not any(zeilen[i].startswith(("🟡", "🟠", "🔴")) for i in auf), zeilen


def _mit_warnung(result):
    """Result mit einer amtlichen Warnung (Orange) am zweiten Ort; der echte Renderer setzt
    ihre Warnzeile VOR die Werte und die Quelle in den aufklappbaren Block."""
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
    """AC-1: die Warnzeile steht vor den Werten, die Quelle im aufklappbaren Block; die
    Ortsnachricht wird richtig gelesen, mit und ohne bekannte Ortsnamen; ein Wegfall
    wird trotzdem gefunden."""
    roh, msgs = _gueltig(ZEHN, result=_mit_warnung(voll_result()))
    lienz = msgs[_ort(msgs, "Lienz")].split("\n")
    assert _klar(lienz[1]).startswith("🟠 Gewitter · ") and "\nWarnquelle: MeteoAlarm" in msgs[2], msgs[2]
    orte = ORTE if mit_namen else None
    _bestanden(_pruefe_orte(tmp_path / "a", roh, msgs, orte=orte), _datei(msgs))
    weg = _bearbeite(msgs, "Lienz", lambda z: _ohne(_werte(z)[1][:1])(z))
    _verstoss(_pruefe_orte(tmp_path / "b", roh, weg, orte=orte), nennt=("fehlen ohne Hinweis",))


def test_ac1_warnzeile_nach_den_werten_ist_verstoss(tmp_path):
    """AC-1 (ADR-0134): Warnzeilen stehen vor den Werten."""
    roh, msgs = _gueltig(ZEHN, result=_mit_warnung(voll_result()))

    def nach_hinten(z):
        warn = z.pop(1)
        return _einfuegen(_werte(z)[0][-1], warn)(z)

    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Lienz", nach_hinten)),
              nennt=("nach den Werten",))


# ═══════════ AC-2: Platz 8 / Wegfall / Hinweise / Folge / ein Wert je Zeile ═══════════


def test_ac2_platz_8_sichtbar_ist_verstoss(tmp_path):
    """AC-2: der unauffaellige Platz 8 (Luftfeuchte, ohne Ampelpunkt) steht sichtbar statt im
    aufklappbaren Block -> Exit 1, Meldung nennt Platz 8 und den Ort."""
    roh, msgs = _gueltig(SIEBEN + ["humidity", "uv_index", "sunshine"])

    def hoch(z):
        zeile8 = z.pop(_werte(z)[1][0])
        assert "Luftfeuchte" in zeile8, f"Vorbedingung: {zeile8}"
        return _einfuegen(_werte(z)[0][6], zeile8)(z)

    lauf = _pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Lienz", hoch))
    _verstoss(lauf, nennt=("Platz 8",))
    assert "Lienz" in lauf.ausgabe


def test_ac2_platz_7_aufklappbar_ist_verstoss(tmp_path):
    """AC-2: Platz 7 rutscht in den aufklappbaren Block -> Verstoss, Meldung nennt Platz 7."""
    roh, msgs = _gueltig(ZEHN)

    def runter(z):
        zeile7 = z.pop(_werte(z)[0][6])
        assert not zeile7.startswith(("🟡", "🟠", "🔴")), f"Vorbedingung: Platz 7 ohne Punkt: {zeile7}"
        return _einfuegen(_block(z), zeile7)(z)

    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Innsbruck", runter)), nennt=("Platz 7",))


def test_ac2_aufklappbare_werte_fallen_weg_ohne_hinweis(tmp_path):
    """AC-2: alle aufklappbaren Werte fehlen (Wegfall) und kein Hinweis -> Verstoss, nennt den Ort."""
    roh, msgs = _gueltig(ZEHN)
    lauf = _pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Kufstein", lambda z: _ohne(_werte(z)[1])(z)))
    _verstoss(lauf, nennt=("fehlen ohne Hinweis",))
    assert "Kufstein" in lauf.ausgabe


def test_ac2_ein_wert_faellt_weg(tmp_path):
    """AC-2: ein mittlerer Wert fehlt ohne Hinweis -> Verstoss, nennt den Zeilennamen."""
    roh, msgs = _gueltig(ZEHN)
    kaputt = _bearbeite(msgs, "Innsbruck", lambda z: _ohne(_werte(z)[0][2:3])(z))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Regen",))


@pytest.mark.parametrize("hinweis", [
    "… +3 weitere Wettergrößen (vollständig per E-Mail)",
    "… +3 weitere Wettergrößen",
    "… +1 gewählte Wettergrößen ohne Wert an diesem Ort",
    "ohne Wert: Windrichtung",
], ids=["alt_per_mail", "alt_kurz", "plus_ohne_unaufloesbares", "ohne_wert_obwohl_alles_steht"])
def test_ac2_hinweis_obwohl_alle_zeilen_stehen(tmp_path, hinweis):
    """AC-2: es steht ein Kappungs- oder Luecken-Hinweis, obwohl jede Zeile da ist -> Verstoss."""
    roh, msgs = _gueltig(ZEHN)
    kaputt = _bearbeite(msgs, "Lienz", lambda z: _einfuegen(_werte(z)[1][-1], hinweis)(z))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Hinweis",))


def test_ac2_kappungshinweis_statt_weiterer_werte(tmp_path):
    """AC-2: der fruehere Zustand (Kappung mit Hinweis "… +N" statt der weiteren Werte)
    ist ein Verstoss -- die "+N"-Zeile und der Wegfall."""
    roh, msgs = _gueltig(ZEHN)

    def kappen(z):
        auf = _werte(z)[1]
        return _einfuegen(auf[-1], "… +3 weitere Wettergrößen (vollständig per E-Mail)")(z)

    kaputt = _bearbeite(_bearbeite(msgs, "Innsbruck", kappen), "Innsbruck",
                        lambda z: _ohne(_werte(z)[1])(z))
    lauf = _pruefe_orte(tmp_path, roh, kaputt)
    _verstoss(lauf, nennt=("Hinweis",))
    assert "fehlen ohne Hinweis" in lauf.ausgabe, lauf.ausgabe


def test_ac2_falsche_folge(tmp_path):
    """AC-2: zwei sichtbare Werte vertauscht -> Verstoss 'Reihenfolge'."""
    roh, msgs = _gueltig(ZEHN)

    def tausch(z):
        a, b = _werte(z)[0][:2]
        z[a], z[b] = z[b], z[a]
        return z

    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Lienz", tausch)), nennt=("Reihenfolge",))


def test_ac2_folge_zwischen_sichtbar_und_aufklappbar_vertauscht(tmp_path):
    """AC-2: der letzte aufklappbare Wert steht vorn sichtbar, der letzte sichtbare vorn
    im Block (Folge UND Platz falsch)."""
    roh, msgs = _gueltig(ZEHN)
    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Innsbruck", _ueber_kreuz)),
              nennt=("Reihenfolge", "Platz"))


def _ueber_kreuz(z):
    sicht, auf = _werte(z)
    z[sicht[0]], z[auf[-1]] = z[auf[-1]], z[sicht[0]]
    return z


def test_ac2_zusaetzliche_nicht_gewaehlte_zeile(tmp_path):
    """AC-2: eine nicht gewaehlte Zeile steht in der Nachricht -> Verstoss."""
    roh, msgs = _gueltig(FUENF)
    kaputt = _bearbeite(msgs, "Innsbruck", lambda z: _einfuegen(_werte(z)[0][-1], "Taupunkt Ø 1°C")(z))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("nicht gewaehlte", "Taupunkt"))


def test_ac2_zeile_doppelt(tmp_path):
    """AC-2: dieselbe Zeile zweimal in der Ortsnachricht -> Verstoss."""
    roh, msgs = _gueltig(FUENF)
    kaputt = _bearbeite(msgs, "Innsbruck", lambda z: _einfuegen(_werte(z)[0][-1], z[_werte(z)[0][0]])(z))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("doppelt",))


def test_ac2_zeile_nicht_in_der_tabelle_gewaehlt_aber_im_text(tmp_path):
    """AC-2: die Zeile steht laut Tabelle auf 'Telegram aus' -> darf nicht im Text stehen."""
    mit = preset([("wind", None, True), ("gust", None, True)], aktiv=[("wind", "max"), ("gust", "max")])
    ohne = preset([("wind", None, True), ("gust", None, False)], aktiv=[("wind", "max"), ("gust", "max")])
    _verstoss(_pruefe_orte(tmp_path, ohne, telegram(mit)), nennt=("nicht gewaehlte", "Böen"))


def test_ac2_zwei_werte_in_einer_zeile(tmp_path):
    """AC-2 (ersetzt "drei Wertzeilen statt zwei"): je Zeile steht EIN Wert; zwei Werte
    in einer Zeile (altes Zeilenformat) -> Verstoss."""
    roh, msgs = _gueltig(ZEHN)

    def zusammen(z):
        a, b = _werte(z)[0][3:5]
        z[a] = f"{z[a]} · {z[b]}"
        return _ohne([b])(z)

    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Innsbruck", zusammen)),
              nennt=("Werte statt einem",))


@pytest.mark.parametrize("art", ["fett_ohne_punkt", "punkt_ohne_fett", "gruen", "stundenmarke_alt"])
def test_ac2_ampelpunkt_fett_und_stundenmarke(tmp_path, art):
    """AC-2 (ADR-0134, Spec AC-4): Ampelpunkt und Fett nur gemeinsam, nie 🟢, keine ``@14``."""
    roh, msgs = _gueltig(ZEHN)

    def faelschen(z):
        sicht = _werte(z)[0]
        gelb = next(i for i in sicht if z[i].startswith(("🟡", "🟠", "🔴")))
        schlicht = next(i for i in sicht if not z[i].startswith(("🟡", "🟠", "🔴")))
        if art == "fett_ohne_punkt":
            z[gelb] = z[gelb][2:]
        elif art == "punkt_ohne_fett":
            z[gelb] = z[gelb].replace("<b>", "").replace("</b>", "")
        elif art == "gruen":
            z[schlicht] = f"🟢 <b>{z[schlicht]}</b>"
        else:
            z[schlicht] = f"{z[schlicht]}@14"
        return z

    nennt = {"fett_ohne_punkt": ("Fett ohne Punkt",), "punkt_ohne_fett": ("Punkt ohne Fett",),
             "gruen": ("🟢",), "stundenmarke_alt": ("@14",)}[art]
    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Lienz", faelschen)), nennt=nennt)


@pytest.mark.parametrize("lang,stunde", [("de", " · 14:00"), ("en", " · 14 Uhr")])
def test_ac2_stundenform_in_falscher_sprache(tmp_path, lang, stunde):
    """AC-2 (Spec AC-4): die Stunde steht als ``· 14 Uhr`` (DE) bzw. ``· 14:00`` (EN)."""
    roh, msgs = _gueltig(ZEHN, lang=lang)

    def stunde_an(z):
        i = _werte(z)[0][0]
        z[i] = z[i] + stunde
        return z

    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Lienz", stunde_an), lang=lang),
              nennt=("Sprache",))


@pytest.mark.parametrize("art", ["zwei_bloecke", "text_hinter_block", "html_offen", "html_roh"])
def test_ac2_aufklappbarer_block_und_html(tmp_path, art):
    """AC-2 (Spec AC-5/AC-7): hoechstens EIN aufklappbarer Block am Nachrichtenende,
    gueltiges Telegram-HTML (Tags geschlossen, Nutzertext escaped)."""
    roh, msgs = _gueltig(ZEHN)
    i = _ort(msgs, "Kufstein")
    kaputt = list(msgs)
    if art == "zwei_bloecke":
        kaputt[i] += f"\n{BLOCK_AUF}Noch etwas{BLOCK_ZU}"
    elif art == "text_hinter_block":
        kaputt[i] += "\nNachsatz"
    elif art == "html_offen":
        kaputt[i] = kaputt[i].replace("<b>📍 Kufstein</b>", "<b>📍 Kufstein", 1)
    else:
        kaputt[i] = kaputt[i].replace("Wolken ⛅", "Wolken ⛅ & Sonne", 1)
    nennt = {"zwei_bloecke": ("aufklappbare Bloecke",), "text_hinter_block": ("hinter dem",),
             "html_offen": ("HTML",), "html_roh": ("HTML",)}[art]
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=nennt)


# ═══════════ AC-3: Roh/Einfach je Zeile ═══════════

FORMEN = ["wind", "gust", "precipitation", "rain_probability", "cloud_total", "sunshine",
          "wind_direction"]


@pytest.mark.parametrize("mid", FORMEN)
@pytest.mark.parametrize("gerendert,gespeichert", [("raw", "simplified"), ("simplified", "raw")],
                         ids=["roh_statt_einfach", "einfach_statt_roh"])
def test_ac3_falsche_form_je_zeile(tmp_path, mid, gerendert, gespeichert):
    """AC-3: Given die Zeile ist in der Tabelle auf X gestellt, die Nachricht zeigt die andere
    Form / Then Verstoss, der die Zeile und die Form nennt."""
    msgs = telegram(preset([(mid, gerendert)] + [("temperature", None)],
                           aktiv=[(m, a) for m, a in ALLE_PAARE if m in (mid, "temperature")]))
    roh = preset([(mid, gespeichert), ("temperature", None)],
                 aktiv=[(m, a) for m, a in ALLE_PAARE if m in (mid, "temperature")])
    lauf = _pruefe_orte(tmp_path, roh, msgs)
    _verstoss(lauf, nennt=("Einfach statt Roh", "Roh statt Einfach"))


@pytest.mark.parametrize("form", ["raw", "simplified", None])
def test_ac3_richtige_form_je_zeile_besteht(tmp_path, form):
    """AC-3: Zeilen mit gespeicherter Form (und ohne: Katalog-Standard) bestehen,
    auch in der Mischung Roh/Einfach je Zeile."""
    zeilen = [(m, form) for m in FORMEN]
    if form is None:
        zeilen = [(m, "raw" if i % 2 else "simplified") for i, m in enumerate(FORMEN)]
    roh = preset(zeilen + [("temperature", None)])
    msgs = telegram(roh)
    _bestanden(_pruefe_orte(tmp_path, roh, msgs), _datei(msgs))


def test_ac3_standard_ohne_gespeicherte_form(tmp_path):
    """AC-3: ohne gespeicherte Form gilt der Katalog-Standard (Wolken/Sonne/Windrichtung
    Einfach, Wind/Boeen/Regen/Regenwahrscheinlichkeit Roh); die Gegenform ist ein Verstoss."""
    roh = preset(["wind", "cloud_total", "sunshine", "wind_direction", "rain_probability"])
    msgs = telegram(roh)
    _bestanden(_pruefe_orte(tmp_path / "a", roh, msgs), _datei(msgs))
    alle_raw = preset([(m, "raw") for m in ("wind", "cloud_total", "sunshine", "wind_direction",
                                            "rain_probability")])
    _verstoss(_pruefe_orte(tmp_path / "b", roh, telegram(alle_raw)), nennt=("Roh statt Einfach",))


def test_ac3_einzelner_wert_verfaelscht(tmp_path):
    """AC-3: nur der Wind-Wert zeigt die Zahl, obwohl Einfach gespeichert ist."""
    roh = preset([("wind", "simplified"), ("temperature", None)],
                 aktiv=[("wind", "max"), ("temperature", "max")])
    msgs = telegram(roh)
    # #3710: Wertzeile "Symbol Label Wert" -- das Symbol bleibt, nur der Wert wird verfaelscht.
    kaputt = [re.sub(r"^((?:💨 )?)Wind \S+", r"\1Wind 26 km/h", m, count=1, flags=re.M) for m in msgs]
    assert kaputt != msgs
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Roh statt Einfach",))


# ═══════════ AC-4: 3-Tages-Ausblick ═══════════


def _ohne_ausblick_z(z: list[str]) -> list[str]:
    """Ortsnachricht ohne den sichtbaren Ausblick (Ueberschrift bis zum Block bzw. Ende)."""
    i = next(i for i, x in enumerate(z) if _klar(x) in AUSBLICK)
    ende = next((n for n, x in enumerate(z) if x.startswith(BLOCK_AUF)), len(z))
    return z[:i] + z[ende:]


def _ohne_ausblick(msgs: list[str], orte=None) -> list[str]:
    for ort in orte or ORTE.values():
        msgs = _bearbeite(msgs, ort, _ohne_ausblick_z)
    return msgs


@pytest.mark.parametrize("lang,kopf", [("de", "3-Tages-Ausblick"), ("en", "3-day outlook")])
def test_ac4_ausblick_an_besteht_und_traegt_den_kopf(tmp_path, lang, kopf):
    """AC-4: Given Ausblick an / Then der Kopf steht je Ort in der Kontosprache, Exit 0."""
    roh, msgs = _gueltig(FUENF, lang=lang)
    assert sum(_klar(m).count(kopf) for m in msgs) == len(ORTE), msgs
    _bestanden(_pruefe_orte(tmp_path, roh, msgs, lang=lang), _datei(msgs))


def test_ac4_ausblick_fehlt(tmp_path):
    """AC-4: Ausblick an, aber keine Ortsnachricht hat ihn -> Verstoss."""
    roh, msgs = _gueltig(FUENF)
    kaputt = _ohne_ausblick(msgs)
    assert not any("Ausblick" in m for m in kaputt), kaputt
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Ausblick fehlt",))


def test_ac4_ausblick_nur_bei_einem_ort_fehlt(tmp_path):
    """AC-4: der Ausblick fehlt nur bei einem Ort -> Verstoss, der den Ort nennt."""
    roh, msgs = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, _ohne_ausblick(msgs, ["Lienz"]))
    _verstoss(lauf, nennt=("Ausblick fehlt",))
    assert "Lienz" in lauf.ausgabe


def test_ac4_ausblick_aus_aber_im_text(tmp_path):
    """AC-4: Ausblick laut Tabelle aus (outlook_reports leer), die Nachricht hat ihn -> Verstoss."""
    _an, msgs = _gueltig(FUENF)
    aus = preset(FUENF, ausblick=[])
    _bestanden(_pruefe_orte(tmp_path / "a", aus, telegram(aus)), "aus")
    _verstoss(_pruefe_orte(tmp_path / "b", aus, msgs), nennt=("Ausblick steht im Text",))


def test_ac4_ausblick_kopf_in_falscher_sprache(tmp_path):
    """AC-4: der Ausblick-Kopf ist englisch im deutschen Konto -> Verstoss 'Sprache'."""
    roh, msgs = _gueltig(FUENF)
    kaputt = [msgs[0], msgs[1].replace("3-Tages-Ausblick", "3-day outlook", 1)] + msgs[2:]
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Sprache",))


def test_ac4_ausblick_je_briefing(tmp_path):
    """AC-4: Ausblick nur im Morgen-Briefing: der Abend-Text ohne Ausblick besteht mit
    --briefing evening, mit --briefing morning fehlt der Ausblick."""
    roh = preset(FUENF, ausblick=["morning"])
    abend = telegram(roh, report_type="evening")
    morgen = telegram(roh, report_type="morning")
    assert "3-Tages-Ausblick" not in _datei(abend) and "3-Tages-Ausblick" in _datei(morgen)
    _bestanden(_pruefe_orte(tmp_path / "a", roh, abend, extra=["--briefing", "evening"]), _datei(abend))
    _bestanden(_pruefe_orte(tmp_path / "b", roh, morgen, extra=["--briefing", "morning"]), _datei(morgen))
    lauf_c = _pruefe_orte(tmp_path / "c", roh, abend, extra=["--briefing", "morning"])
    _verstoss(lauf_c, nennt=("Ausblick fehlt",))
    _verstoss(_pruefe_orte(tmp_path / "d", roh, morgen, extra=["--briefing", "evening"]),
              nennt=("Ausblick steht im Text",))


# ═══════════ AC-5: Kopf-Nachricht und Sprache ═══════════


@pytest.mark.parametrize("lang,art,datum,ortszeile,legende", [
    ("de", "Morgen-Briefing", "29.10.2026", "3 Orte: Innsbruck, Lienz, Kufstein",
     ["Kürzel im Stundenverlauf", "🟢 unkritisch · 🟡 Achtung · 🟠 Warnung · 🔴 Gefahr"]),
    ("en", "Morning briefing", "29 Oct 2026", "3 locations: Innsbruck, Lienz, Kufstein",
     ["Abbreviations in the hourly view", "🟢 no concern · 🟡 caution · 🟠 warning · 🔴 danger"])],
    ids=["de", "en"])
def test_ac5_kopf_je_sprache(lang, art, datum, ortszeile, legende):
    """Vorbedingung (ersetzt ``ORTE — Name``): der echte Renderer setzt den Titel
    ``{Abo} · {Briefing-Art} · {Datum}`` und als letzte sichtbare Zeile die Ortszeile in
    Kontosprache, danach aufklappbar die Legende (#3869)."""
    nachricht = telegram(preset(FUENF), lang=lang, report_type="morning")[0]
    kopf = _klar(nachricht.split(BLOCK_AUF)[0]).split("\n")
    assert kopf[0] == f"{PRESET_NAME} · {art} · {datum}", kopf
    assert kopf[-1] == ortszeile, kopf
    auf = _klar(nachricht.split(BLOCK_AUF)[1]).split("\n")
    assert [auf[0], auf[-1]] == legende, auf


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_text_in_falscher_sprache(tmp_path, lang):
    """AC-5: Konto-Sprache X, Nachrichten in der anderen Sprache -> Verstoss 'Sprache'."""
    andere = "en" if lang == "de" else "de"
    roh = preset(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, telegram(roh, lang=andere), lang=lang)
    _verstoss(lauf, nennt=("Sprache",))


def test_ac5_titel_ohne_oder_mit_falschem_namen(tmp_path):
    """AC-5 (ersetzt ``ORTE — Name``): falscher Abo-Name im Titel -> Verstoss; Titel ohne
    Namen ebenfalls."""
    roh, msgs = _gueltig(FUENF)
    falsch = [msgs[0].replace(f"<b>{PRESET_NAME}</b>", "<b>Anderer Name</b>", 1)] + msgs[1:]
    _verstoss(_pruefe_orte(tmp_path / "a", roh, falsch), nennt=("Kopf",))
    ohne = [msgs[0].replace(f"<b>{PRESET_NAME}</b> · ", "", 1)] + msgs[1:]
    assert ohne != msgs
    _verstoss(_pruefe_orte(tmp_path / "b", roh, ohne), nennt=("Kopf",))


def test_ac5_zeilenname_in_falscher_sprache(tmp_path):
    """AC-5: ein Zeilenname ist englisch in der deutschen Nachricht -> Verstoss 'Sprache'."""
    roh, msgs = _gueltig(FUENF)
    kaputt = [msgs[0], msgs[1].replace("Böen", "Gusts", 1)] + msgs[2:]
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Sprache", "Gusts"))


@pytest.mark.parametrize("alt,neu", [("29.10.2026", "29 Oct 2026"),
                                      ("Morgen-Briefing", "Morning briefing")],
                         ids=["datum", "briefing_art"])
def test_ac5_titel_in_falscher_sprache(tmp_path, alt, neu):
    """AC-5 (ersetzt die Datumszeile): Datum bzw. Briefing-Art im Titel ist englisch in der
    deutschen Kopf-Nachricht -> Verstoss 'Sprache'."""
    roh, msgs = _gueltig(FUENF, report_type="morning")
    assert alt in msgs[0], msgs[0]
    kaputt = [msgs[0].replace(alt, neu, 1)] + msgs[1:]
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Sprache",))


def test_ac5_en_text_en_konto_besteht_mit_vollen_zeilen(tmp_path):
    """AC-5: englische Zeilennamen ueber alle 25 Zeilen bestehen im englischen Konto."""
    roh, msgs = _gueltig([], lang="en")
    _bestanden(_pruefe_orte(tmp_path, roh, msgs, lang="en"), _datei(msgs))


@pytest.mark.parametrize("art", ["ortszeile_fehlt", "ortszeile_folge", "fremde_zeile",
                                 "fremde_zeile_hinter_der_legende"])
def test_ac5_kopf_zeilen(tmp_path, art):
    """AC-5 (Spec AC-1): der Kopf traegt genau Titel, ggf. 'Warnungen nicht abrufbar', die
    Zeile ``N Orte: a, b, c`` in Abo-Folge und die Legende (#3869) -- nichts anderes."""
    roh, msgs = _gueltig(FUENF)
    kopf = msgs[0]
    if art == "ortszeile_fehlt":
        kopf = kopf.replace("\n3 Orte: Innsbruck, Lienz, Kufstein", "", 1)
    elif art == "ortszeile_folge":
        kopf = kopf.replace("Innsbruck, Lienz, Kufstein", "Lienz, Innsbruck, Kufstein")
    elif art == "fremde_zeile":
        kopf = kopf.replace("\n" + BLOCK_AUF, "\nIrgendein Zusatz\n" + BLOCK_AUF, 1)
    else:
        kopf += "\nIrgendein Zusatz"
    assert kopf != msgs[0]
    _verstoss(_pruefe_orte(tmp_path, roh, [kopf] + msgs[1:]),
              nennt=("Kopf: Ortszeile",) if art.startswith("ortszeile") else
              ("unerwartete Zeile 'Irgendein Zusatz'",))


def test_ac5_nachhol_absatz_im_kopf_ist_erlaubt(tmp_path):
    """AC-5 (Spec AC-11): ein Nachhol-Absatz vor dem Titel (Leerzeile dazwischen) besteht."""
    roh, msgs = _gueltig(FUENF)
    nachhol = ["Zustellung um 07:00 fehlgeschlagen, hier nachgeholt.\n\n" + msgs[0]] + msgs[1:]
    _bestanden(_pruefe_orte(tmp_path, roh, nachhol), _datei(nachhol))


def test_ac5_warnungen_nicht_abrufbar_in_der_ortsnachricht_ist_verstoss(tmp_path):
    """AC-5 (Spec AC-11): der Hinweis 'Warnungen nicht abrufbar' steht nur im Kopf."""
    roh, msgs = _gueltig(FUENF)
    hinweis = "⚠️ Amtliche Warnungen aktuell nicht abrufbar — bitte selbst prüfen."
    assert hinweis in msgs[0], msgs[0]
    kaputt = _bearbeite(msgs, "Lienz", _einfuegen(0, hinweis))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("Warnungen nicht abrufbar",))


def test_ac5_wort_vergleich_in_einer_ortsnachricht(tmp_path):
    """AC-5 (Spec AC-2): kein 'Vergleich' in den Orte-Nachrichten; in Abo- oder Ortsnamen
    ist das Wort erlaubt."""
    roh, msgs = _gueltig(ZEHN)
    kaputt = list(msgs)
    kaputt[-1] = kaputt[-1].replace(BLOCK_ZU, "\nOrtsvergleich" + BLOCK_ZU)
    assert kaputt != msgs
    _verstoss(_pruefe_orte(tmp_path / "a", roh, kaputt), nennt=("Wort 'vergleich'",))
    roh_v, msgs_v = _gueltig(FUENF, name="Vergleich Tirol")
    _bestanden(_pruefe_orte(tmp_path / "b", roh_v, msgs_v), _datei(msgs_v))


# ═══════════ AC-6: Zeile ohne Wert an einem Ort ═══════════


def _ohne_wd():
    roh = preset(ZEHN + ["wind_direction"])
    return roh, telegram(roh, result=voll_result(ohne_werte=("wind_direction_avg",)))


def test_ac6_zeile_ohne_wert_mit_hinweis_besteht(tmp_path):
    """AC-6: eine Groesse hat an keinem Ort einen Wert; der Renderer laesst sie weg und
    nennt sie im Hinweis "ohne Wert: ..." -> Exit 0."""
    roh, msgs = _ohne_wd()
    assert "ohne Wert: Windrichtung" in msgs[1], msgs[1]
    _bestanden(_pruefe_orte(tmp_path, roh, msgs), _datei(msgs))


def test_ac6_hinweis_entfernt_ist_wegfall(tmp_path):
    """AC-6: dieselbe Nachricht ohne den Hinweis ist ein Wegfall ohne Hinweis -> Verstoss."""
    roh, msgs = _ohne_wd()
    kaputt = ["\n".join(z for z in m.split("\n") if "ohne Wert" not in z) for m in msgs]
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("fehlen ohne Hinweis", "Windrichtung"))


def test_ac6_hinweis_mit_falscher_liste(tmp_path):
    """AC-6 (ersetzt "falsche Zahl"): der Hinweis nennt andere Zeilen als die fehlenden."""
    roh, msgs = _ohne_wd()
    kaputt = [m.replace("ohne Wert: Windrichtung", "ohne Wert: Windrichtung, Böen") for m in msgs]
    assert kaputt != msgs
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("weicht ab",))


def test_ac6_ort_ohne_jeden_wert(tmp_path):
    """AC-6: ein Ort ohne Daten (Abruf-Fehler) traegt keinen Werteblock; die anderen Orte
    werden geprueft; ein Wegfall bei einem anderen Ort bleibt ein Verstoss."""
    ids = ["golden-0", "golden-1", "golden-2", "golden-x"]
    namen = {**ORTE, "golden-x": "Brenner"}
    roh = preset(FUENF)
    roh["location_ids"] = ids
    msgs = telegram(roh, result=voll_result(mit_fehlerort=True))
    assert "Fehler:" in msgs[-1]
    _bestanden(_pruefe_orte(tmp_path / "a", roh, msgs, orte=namen), _datei(msgs))
    kaputt = _bearbeite(msgs, "Innsbruck", lambda z: _ohne(_werte(z)[0][3:])(z))
    _verstoss(_pruefe_orte(tmp_path / "b", roh, kaputt, orte=namen), nennt=("fehlen ohne Hinweis",))


def test_ac6_leere_telegram_spalte_zeigt_keine_werte(tmp_path):
    """AC-6: alle Zeilen auf 'Telegram aus': der Renderer schreibt 'keine Werte' je Ort."""
    roh = preset([(m, None, False) for m in FUENF], aktiv=[(m, a) for m, a in ALLE_PAARE if m in FUENF])
    msgs = telegram(roh)
    assert "keine Werte" in msgs[1]
    _bestanden(_pruefe_orte(tmp_path / "a", roh, msgs), _datei(msgs))
    kaputt = [m.replace("\nkeine Werte", "") for m in msgs]
    _verstoss(_pruefe_orte(tmp_path / "b", roh, kaputt), nennt=("keine Werte",))


def test_ac6_keine_werte_neben_werten_ist_verstoss(tmp_path):
    """AC-6: 'keine Werte' steht in einem Ort, der Werte zeigt -> Verstoss."""
    roh, msgs = _gueltig(FUENF)
    kaputt = _bearbeite(msgs, "Kufstein", lambda z: _einfuegen(_werte(z)[0][0], "keine Werte")(z))
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("neben Werten",))


def test_ac6_nicht_abbildbarer_eintrag_der_grundauswahl_zaehlt_im_hinweis(tmp_path):
    """AC-6: ein gewaehlter Eintrag ohne Renderer-Zeile (unbekannte Groesse in
    ``active_metrics``) steht im Hinweis "… +1 ... ohne Wert" (Zaehler des Renderers),
    obwohl jede abbildbare Zeile steht -> kein Verstoss; ohne den Hinweis -> Verstoss."""
    roh = preset(FUENF)
    roh["display_config"]["active_metrics"].append({"metric_id": "unbekannt_xyz", "aggregation": "max"})
    msgs = telegram(roh)
    assert "+1 gewählte Wettergrößen ohne Wert" in msgs[1], msgs[1]
    _bestanden(_pruefe_orte(tmp_path / "a", roh, msgs), _datei(msgs))
    ohne = [m.replace(f"\n{BLOCK_AUF}… +1 gewählte Wettergrößen ohne Wert an diesem Ort{BLOCK_ZU}", "")
            for m in msgs]
    assert ohne != msgs
    _verstoss(_pruefe_orte(tmp_path / "b", roh, ohne), nennt=("fehlt",))


# ═══════════ AC-7: Ortsmenge und Ortsfolge (je Ort eine Nachricht) ═══════════


def test_ac7_ortsfolge_aus_dem_abo(tmp_path):
    """AC-7: die Ortsnachrichten stehen in der Folge ``location_ids``; eine andere Folge
    -> Verstoss."""
    roh, msgs = _gueltig(FUENF)
    umgekehrt = {**roh, "location_ids": list(reversed(roh["location_ids"]))}
    _bestanden(_pruefe_orte(tmp_path / "a", roh, msgs), _datei(msgs))
    _verstoss(_pruefe_orte(tmp_path / "b", umgekehrt, msgs), nennt=("Ortsfolge",))
    vertauscht = [msgs[0], msgs[2], msgs[1], msgs[3]]
    _verstoss(_pruefe_orte(tmp_path / "c", roh, vertauscht), nennt=("Ortsfolge",))


def test_ac7_ort_fehlt(tmp_path):
    """AC-7 (ersetzt "Ort fehlt ohne Hinweis"): die Nachricht eines Ortes fehlt -> Verstoss."""
    roh, msgs = _gueltig(FUENF)
    kaputt = msgs[:_ort(msgs, "Kufstein")]
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=("fehlen",))


@pytest.mark.parametrize("art", ["doppelt", "fremder_ort", "ohne_pin", "kopf_fehlt"])
def test_ac7_ortsmenge_und_kopf(tmp_path, art):
    """AC-7 (ADR-0134): je Ort genau eine Nachricht; jede Nachricht nach dem Kopf beginnt
    mit ``📍 Name``; der Kopf ist die erste Nachricht."""
    roh, msgs = _gueltig(FUENF)
    kaputt = {
        "doppelt": msgs + [msgs[1]],
        "fremder_ort": msgs[:-1] + [msgs[-1].replace("📍 Kufstein", "📍 Salzburg")],
        "ohne_pin": msgs + ["Fussnote ohne Ort"],
        "kopf_fehlt": msgs[1:],
    }[art]
    nennt = {"doppelt": ("mehr als einer Nachricht",), "fremder_ort": ("nicht im Abo",),
             "ohne_pin": ("keine Ortsnachricht",), "kopf_fehlt": ("Kopf-Nachricht fehlt",)}[art]
    _verstoss(_pruefe_orte(tmp_path, roh, kaputt), nennt=nennt)


def test_ac7_ortsnamen_unbekannt_ist_hinweis_kein_verstoss(tmp_path):
    """AC-7: ohne --orte steht im Preset nur die Kennung; die Ortsfolge bleibt ungeprueft
    (Hinweis), die uebrigen Pruefungen laufen -- auch die Zahl der Ortsnachrichten."""
    roh, msgs = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path / "a", roh, msgs, orte=None)
    _bestanden(lauf, _datei(msgs))
    assert "Ortsfolge nicht geprueft" in lauf.ausgabe
    _verstoss(_pruefe_orte(tmp_path / "b", roh, msgs[:-1], orte=None), nennt=("Ortsnachrichten statt",))


# ═══════════ AC-8: Kurzstil = Orte-SMS ═══════════


def test_ac8_kurzstil_text_ist_die_orte_sms(tmp_path):
    """AC-8: Given display_config.telegram_style = kurzform / Then die Telegram-Nachricht
    ist EINE Nachricht mit dem Orte-SMS-Text, besteht, in jeder Sprache."""
    roh = preset(KURZ_ZEILEN, stil="kurzform")
    for lang in ("de", "en"):
        sms, tg = rendere(roh, lang=lang)
        # #3758: Kurzform mehrzeilig; der Validator bekommt sie normalisiert
        # (wie ``staging_kanal_pruefen``, #3706 A0) -- dann Zeichen fuer Zeichen die SMS.
        assert len(tg) == 1 and kurzform_als_sms(tg[0]) == sms, (tg, sms)
        _bestanden(_pruefe_orte(tmp_path / lang, roh, sms, lang=lang), sms)


KURZ_ZEILEN = ["wind", "precipitation", "rain_probability", "temperature", "gust", "cloud_total"]


@pytest.mark.parametrize("alt,neu", [(" R-", " Regen-"), (" PR70%@13", " Regenwahrscheinlichkeit70%@13"),
                                      (" W-", " Wind-"), (" D11", " Max11")],
                         ids=["regen", "pop", "wind", "temp"])
def test_ac8_uebersetztes_kuerzel_ist_verstoss(tmp_path, alt, neu):
    """AC-8: ein Kuerzel des Kurzstils ist ausgeschrieben/uebersetzt -> Verstoss."""
    roh = preset(KURZ_ZEILEN, stil="kurzform")
    tg = kurzform_als_sms(rendere(roh)[1][0])  # #3758: normalisiert wie A0
    assert alt in tg, tg
    lauf = _pruefe_orte(tmp_path, roh, tg.replace(alt, neu, 1))
    _verstoss(lauf, nennt=("Register-Kuerzel",))


def test_ac8_normalstil_text_im_kurzstil(tmp_path):
    """AC-8: Kurzstil gespeichert, gesendet wurden die Normalstil-Nachrichten -> Verstoss."""
    kurz = preset(FUENF, stil="kurzform")
    lauf = _pruefe_orte(tmp_path, kurz, telegram(preset(FUENF)))
    _verstoss(lauf, nennt=("Normalstil statt Kurzstil",))


def test_ac8_kurzstil_text_im_normalstil(tmp_path):
    """AC-8: Normalstil gespeichert, gesendet wurde der Kurztext -> Verstoss (Kopf und
    Ortsnachrichten fehlen)."""
    kurz = preset(FUENF, stil="kurzform")
    lauf = _pruefe_orte(tmp_path, preset(FUENF), rendere(kurz)[1])
    assert lauf.code == 1, lauf.ausgabe


def test_ac8_kurzstil_zu_lang_und_ortsfolge(tmp_path):
    """AC-8: ueber 160 Zeichen und Ortsteile in falscher Folge sind Verstoesse."""
    roh = preset(FUENF, stil="kurzform")
    tg = kurzform_als_sms(rendere(roh)[1][0])  # #3758: normalisiert wie A0
    _verstoss(_pruefe_orte(tmp_path / "a", roh, tg + " " + "O9 " * 40), nennt=("Laenge",))
    teile = re.split(r" (?=O\d+ )", tg)
    teile[0], teile[1] = teile[1], teile[0]
    _verstoss(_pruefe_orte(tmp_path / "b", roh, " ".join(teile)), nennt=("aufsteigender",))


# ═══════════ AC-9: Mitschrift, Mandant, Exit 2 ═══════════


def _eintraege(texte: list[str], *, user_id: str, minute: str = "10:00") -> list[dict]:
    return [{"zeit": f"2026-11-29T{minute}:{i + 1:02d}+00:00", "kanal": "telegram",
             "user_id": user_id, "empfaenger": "*********123", "text": x} for i, x in enumerate(texte)]


def test_ac9_mitschrift_modus_liest_nur_eigenen_nutzer_ab_zeitpunkt(tmp_path):
    """AC-9: Mitschrift mit Eintraegen zweier Nutzer und aelteren Eintraegen: geprueft
    werden die Telegram-Eintraege von --user-id ab --seit (eine Zustellung); die fremden
    (falschen) Eintraege stoeren nicht, dieselben unter der fremden Kennung fallen durch;
    ein aelterer eigener Eintrag ab einem frueheren --seit gehoert mit zur Zustellung."""
    roh, msgs = _gueltig(ZEHN)
    falsch = [m.replace("Böen", "Gusts", 1) for m in msgs]
    m = _mitschrift(tmp_path / "m.jsonl",
                    _eintraege(falsch[1:2], user_id="u-eigen", minute="09:00")       # alt
                    + _eintraege(msgs, user_id="u-eigen")
                    + _eintraege(falsch, user_id="u-fremd", minute="10:01"))         # fremd, juenger
    ab = ["--mitschrift", str(m), "--seit", "2026-11-29T10:00:00+00:00"]
    _bestanden(_pruefe_orte(tmp_path / "a", roh, None, extra=ab + ["--user-id", "u-eigen"]),
               _datei(msgs))
    fremd = _pruefe_orte(tmp_path / "b", roh, None, extra=ab + ["--user-id", "u-fremd"])
    assert fremd.code == 1, fremd.ausgabe
    mit_alt = _pruefe_orte(tmp_path / "c", roh, None, extra=[
        "--mitschrift", str(m), "--seit", "2026-11-29T08:30:00+00:00", "--user-id", "u-eigen"])
    assert mit_alt.code == 1, mit_alt.ausgabe


def test_ac9_mitschrift_alle_eintraege_ab_seit_sind_eine_zustellung(tmp_path):
    """AC-9 (ersetzt "juengster Eintrag"): ALLE eigenen Telegram-Eintraege ab ``--seit``
    sind eine Zustellung (Kopf + je Ort eine Nachricht). Zwei Zustellungen ab demselben
    ``--seit`` sind ein Verstoss (Orte doppelt); ein ``--seit`` zwischen beiden prueft
    nur die zweite."""
    roh, msgs = _gueltig(ZEHN)
    m = _mitschrift(tmp_path / "m.jsonl", _eintraege(msgs, user_id="u-eigen", minute="10:00")
                    + _eintraege(msgs, user_id="u-eigen", minute="10:05"))
    beide = _pruefe_orte(tmp_path / "a", roh, None, extra=[
        "--mitschrift", str(m), "--user-id", "u-eigen", "--seit", "2026-11-29T10:00:00+00:00"])
    _verstoss(beide, nennt=("mehr als einer Nachricht", "Kopf"))
    zweite = _pruefe_orte(tmp_path / "b", roh, None, extra=[
        "--mitschrift", str(m), "--user-id", "u-eigen", "--seit", "2026-11-29T10:05:00+00:00"])
    _bestanden(zweite, _datei(msgs))


def test_ac9_mitschrift_ohne_eintrag_des_nutzers_ist_exit_2(tmp_path):
    """AC-9: kein Telegram-Eintrag des Nutzers ab --seit -> Exit 2, nie bestanden."""
    roh, msgs = _gueltig(FUENF)
    m = _mitschrift(tmp_path / "m.jsonl", _eintraege(msgs, user_id="u-fremd") + [
        {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "sms", "user_id": "u-eigen",
         "empfaenger": "x", "text": "O1 W-"},
    ])
    lauf = _pruefe_orte(tmp_path / "a", roh, None, extra=[
        "--mitschrift", str(m), "--user-id", "u-eigen", "--seit", "2026-11-29T09:00:00+00:00"])
    assert lauf.code == 2 and "nichts zu pruefen" in lauf.ausgabe, lauf.ausgabe


def test_ac9_lang_fehlt_ist_exit_2(tmp_path):
    roh, msgs = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, msgs, lang=None)
    assert lauf.code == 2 and "--lang" in lauf.ausgabe, lauf.ausgabe


def test_ac9_trip_konfiguration_ist_exit_2(tmp_path):
    """AC-9: ein Trip-JSON als Konfiguration der Orte -> Exit 2 mit klarer Meldung."""
    from tests.tdd.test_3099_sms_resolver import _liste, _trip_dict

    lauf = _pruefe_orte(tmp_path, _trip_dict(_liste(["wind"])), "<b>📍 x</b>", orte=None)
    assert lauf.code == 2 and "kein Orts-Vergleich" in lauf.ausgabe, lauf.ausgabe


@pytest.mark.parametrize("text", ["  \n", "  \n---\n \n---\n  "], ids=["leer", "nur_trenner"])
def test_ac9_leerer_text_ist_exit_2(tmp_path, text):
    roh, _msgs = _gueltig(FUENF)
    lauf = _pruefe_orte(tmp_path, roh, text)
    assert lauf.code == 2 and "leerer Text" in lauf.ausgabe, lauf.ausgabe


def test_ac9_huelle_mit_ortsnamen(tmp_path):
    """AC-9: die Huelle ``{"preset": ..., "orte": {...}}`` liefert die Ortsnamen ohne --orte."""
    roh, msgs = _gueltig(FUENF)
    huelle = {"preset": roh, "orte": ORTE}
    _bestanden(_pruefe_orte(tmp_path, huelle, msgs, orte=None), _datei(msgs))
    umgekehrt = {"preset": {**roh, "location_ids": list(reversed(roh["location_ids"]))}, "orte": ORTE}
    _verstoss(_pruefe_orte(tmp_path / "b", umgekehrt, msgs, orte=None), nennt=("Ortsfolge",))


def test_ac9_orte_argument_gewinnt_gegen_die_huelle(tmp_path):
    """F003: Widersprechen sich die Ortsnamen der Huelle und ``--orte``, gilt ``--orte``
    (ausdrueckliche Angabe des Aufrufs; ``telegram_orte_soll``: ``{**huelle, **orte}``)."""
    roh, msgs = _gueltig(FUENF)
    falsch = {oid: f"Falsch {i}" for i, oid in enumerate(ORTE)}
    # Huelle falsch, --orte richtig -> bestanden (die Huelle ueberstimmt --orte nie)
    _bestanden(_pruefe_orte(tmp_path / "a", {"preset": roh, "orte": falsch}, msgs, orte=ORTE),
               _datei(msgs))
    # Huelle richtig, --orte falsch -> Verstoss (die falschen Namen aus --orte gelten)
    lauf = _pruefe_orte(tmp_path / "b", {"preset": roh, "orte": ORTE}, msgs, orte=falsch)
    assert lauf.code == 1, lauf.ausgabe


def test_ac9_trenner_im_text_trennt_die_nachrichten(tmp_path):
    """AC-9 (ersetzt "Trenner teilt die eine Nachricht nicht"): in ``--text-datei`` trennt
    eine Zeile ``---`` die Nachrichten; ohne Trenner ist alles EINE Nachricht (Kopf ohne
    Ortsnachrichten) -> Verstoss."""
    roh, msgs = _gueltig(FUENF)
    _bestanden(_pruefe_orte(tmp_path / "a", roh, TRENNER.join(msgs)), "mit Trenner")
    lauf = _pruefe_orte(tmp_path / "b", roh, "\n\n".join(msgs))
    _verstoss(lauf, nennt=("Keine Ortsnachricht", "Kopf"))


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


def test_ac10_parser_zerlegt_nachrichten_und_werte():
    """AC-10: ``telegram_ortsbloecke``/``telegram_zellen`` an den echten Nachrichten: Kopf,
    je Ort ``📍 Name`` mit Zeilen ohne Ampelpunkt, Gewitter-Wert mit eigenem Trenner bleibt
    EIN Wert, die laengste Beschriftung gewinnt (``Wolken tief`` vor ``Wolken``)."""
    mod = _lade("_kanal_parser_orte", HOOKS / "_kanal_parser.py")
    msgs = telegram(preset(["thunder", "cloud_total", "cloud_low", "wind"]))
    kopf, bloecke = mod.telegram_ortsbloecke(msgs)
    assert kopf[0].startswith(f"{PRESET_NAME} · ") and [n for n, _z in bloecke] == list(ORTE.values())
    assert mod.telegram_ortsbloecke("\n\n".join(msgs), list(ORTE.values()))[1] == bloecke
    assert [n for n, _z in mod.telegram_ortsbloecke(msgs, ["Lienz"])[1]] == ["Lienz"]
    lienz = dict(bloecke)["Lienz"]
    labels = ["Gewitter", "Wolken", "Wolken tief", "Wind"]
    zellen = [mod.telegram_zellen(z, labels) for z in lienz[:4]]
    assert all(z is not None and len(z) == 1 for z in zellen), lienz
    werte = dict(z[0] for z in zellen)
    assert list(werte) == labels, zellen
    assert werte["Gewitter"].startswith("mittel") and "Hagel" in werte["Gewitter"], zellen
    assert werte["Wolken"] != werte["Wolken tief"]
    assert mod.telegram_zellen("3-Tages-Ausblick", ["Wind"]) is None
    assert mod.telegram_wertzeile("Gewitter · Do 29.10. · 10:00–20:00", labels) is None


def test_ac10_ortsbloecke_grenzfaelle():
    """AC-10: Liste und Text mit Leerzeilen liefern dieselben Bloecke; Zeilen vor dem
    ersten ``📍`` sind Kopf; ``orte`` beschraenkt auf die genannten Orte; Ampelpunkte
    fallen weg; zerlegen trennt sichtbar/aufklappbar."""
    mod = _lade("_kanal_parser_grenzen", HOOKS / "_kanal_parser.py")
    msgs = ["<b>X</b> · Briefing · 1.1.2027\n2 Orte: A, B", "<b>📍 A</b>\nw 1",
            "<b>📍 B</b>\n🟡 <b>w 2</b>\n<blockquote expandable>Weitere Werte\nw 3</blockquote>"]
    kopf, bloecke = mod.telegram_ortsbloecke(msgs)
    assert kopf == ["X · Briefing · 1.1.2027", "2 Orte: A, B"]
    assert bloecke == [("A", ["w 1"]), ("B", ["w 2", "Weitere Werte", "w 3"])]
    assert mod.telegram_ortsbloecke("\n\n".join(msgs)) == (kopf, bloecke)
    assert mod.telegram_ortsbloecke(msgs, ["B"])[1] == bloecke[1:]
    teile = mod.orte_nachricht_zerlegen(msgs[2])
    assert teile["name"] == "B" and teile["sichtbar"] == ["🟡 <b>w 2</b>"]
    assert teile["aufklappbar"] == ["Weitere Werte", "w 3"] and teile["bloecke"] == 1
    assert not mod.ist_ortsnachricht(msgs[0]) and mod.ist_ortsnachricht(msgs[1])


def test_ac10_orakel_parser_im_hook_liest_die_echten_nachrichten():
    """AC-10: ``parse_compare_telegram`` (aus dem Orakel in den Hook verlegt) liest je Ort die
    Wertfolge ueber sichtbare und aufklappbare Werte, als Liste und als Text; ein alter
    Ueberlauf-Hinweis liefert seine Zahl, die uebrigen Hinweise zaehlen nicht als Wert."""
    parser = _lade("_kanal_parser_parse", HOOKS / "_kanal_parser.py")
    labels = sorted([("Temp max", "temp"), ("Wind", "wind"), ("Böen", "gust"), ("Regen", "regen"),
                     ("Wolken", "wolken"), ("Gewitter", "gewitter"), ("UV max", "uv"),
                     ("Regenwahrscheinlichkeit", "pop"), ("Luftfeuchte Ø", "feuchte"),
                     ("Sonne", "sonne")], key=lambda p: -len(p[0]))
    msgs = telegram(preset(ZEHN))
    ergebnis, hinweis = parser.parse_compare_telegram(msgs, list(ORTE.values()), labels)
    assert hinweis is None
    erwartet = ["pop", "gust", "regen", "temp", "wind", "gewitter", "wolken", "uv", "feuchte", "sonne"]
    assert ergebnis == {ort: erwartet for ort in ORTE.values()}
    from tests.helpers.orte_telegram_text import orte_telegram_text

    assert parser.parse_compare_telegram(orte_telegram_text(msgs), list(ORTE.values()), labels)[0] == ergebnis
    alt = [msgs[0], msgs[1].replace("\n<b>3-Tages-Ausblick", "\n… +3 weitere Wettergrößen (vollständig "
                                    "per E-Mail)\n<b>3-Tages-Ausblick", 1)] + msgs[2:]
    assert alt != msgs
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
    assert soll["ort_ids"] == list(ORTE) and soll["zaehlt_fehlende"] is True
    assert soll["ausblick_briefings"] == ("evening",) and soll["stil"] == "rich"
    assert mod.telegram_orte_soll(preset([]))["zaehlt_fehlende"] is False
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
    roh, msgs = _gueltig(ZEHN, lang=lang)
    _bestanden(_pruefe_orte(tmp_path, roh, msgs, lang=lang, extra=["--kontext", kontext]), _datei(msgs))


@pytest.mark.parametrize("kontext", ["orte", "auto"])
def test_ac9_kontext_orte_und_auto_erkennen_verstoss_wie_vergleich(tmp_path, kontext):
    """AC-9 Gegenprobe: derselbe Verstoss (Folge/Platz) wird in ``orte``/``auto`` erkannt."""
    roh, msgs = _gueltig(ZEHN)
    _verstoss(_pruefe_orte(tmp_path, roh, _bearbeite(msgs, "Innsbruck", _ueber_kreuz),
                           extra=["--kontext", kontext]),
              nennt=("Reihenfolge", "Platz"))
