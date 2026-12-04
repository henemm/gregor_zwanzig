"""#2799 S7a2: Ampel-Aktivierung Bewoelkung, tiefe Wolken, Taupunkt, Sonnenstunden.

SPEC: docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md (AC-1 bis AC-12).
Kontext: docs/context/feat-2799-s7a2-aktivierung.md.

Alle Tests laufen ueber die echten Renderer bzw. den echten Versandweg
(``NotificationService``/``TripAlertService``, einzige Naht ist der
Transport-Aufzeichner ``tests/helpers/transport_mitschrift``) und pruefen die
Ausgabe aus Nutzersicht: Zelltoenung und Pillen-Hintergrund der Mail, ``@h``-
Marke der Telegram-Kurzuebersicht, Token der SMS/Premium-SMS. Kein
``Mock()``/``patch()``/``MagicMock``; keine Aktivierung per ``monkeypatch``
(ausser im Drift-Test AC-10, der genau das Nachruesten einer Metrik simuliert).

Grenzen aus ``src/app/ampel_templates.py`` (nur gelesen):
  allgemein  cloud_total oben 60/85, cloud_low oben 50/80
  wandern    cloud_total oben 70/90
  skitouren  cloud_low oben 40/70/90, Boeen 40/55/70 (Alarm ab orange)
  alle       dewpoint oben 16/18/21, sunshine unten orange <1, gelb <3

Lesart Telegram (Spec AC-1/AC-4/AC-5, ``telegram_format.md``): die Faerbung
eines Werts ist im Telegram die Marke ``@hh`` an einer Haelfte der
Kurzuebersichts-Zeile, die nach der Ampel gelb oder schlechter ist. Gruen
bleibt ohne Marke. Sonnenstunden: nur der Tageswert zaehlt -- an einem gruenen
Tag traegt die SU-Zeile keine Marke, an einem orangen Tag schon, und nie haengt
eine Marke an einem stuendlichen Nullwert (DNI-Falle).

Lesart SMS (Spec Implementation Details 4): CT/CL bleiben Einfach-Form
(``CT:SCT@10``), Zeitpunkt = erste gelbe Stunde; DP/SU folgen der SMS-Ampel-Form
(unter Gelb Null-Form ``-``). Die Spec schreibt ``DP:-``/``SU:0``; das reale
Token-Format dieser Kuerzel hat keinen Doppelpunkt (``sms_format.md`` §3.2a,
``DP-``, ``SU5``), daher prueft dieser Test ``DP-``, ``SU0``, ``SU-``.
"""
from __future__ import annotations

import copy
import email
import email.policy
import importlib.util
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from freezegun import freeze_time

from tests.tdd.test_2799_s7a1_ampel_ableitung import (
    FOLGE,
    JETZT_UTC,
    ORTE_KANAL_ZEILEN,
    ORTE_ZEILEN,
    PILLE_BG,
    TZ,
    ZELLE_BG,
    _etappen_zellen,
    _getoente_stundenspalten,
    _nacht,
    _orte_ergebnis,
    _orte_preset,
    _orte_uebersicht,
    _pillen,
    _segment,
    _sms_token,
    _text,
)

UTC = timezone.utc
S7A2 = ("cloud_total", "cloud_low", "dewpoint", "sunshine")

#: Hintergrund -> Stufe (von Hand aus ``design_tokens._TONE_CSS`` bzw. der
#: Pillen-Palette, dieselben Werte wie im S7a1-Test).
ZELLE_STUFE = {bg: stufe for stufe, bg in ZELLE_BG.items()}
PILLE_STUFE = {bg: ton for ton, bg in PILLE_BG.items()}
GELB_ODER_SCHLECHTER = {"yellow", "orange", "red"}


# ---------------------------------------------------------------------------
# Trip: echter Versandweg
# ---------------------------------------------------------------------------

def _daten(vorlage: str, folge=FOLGE, *, formate: dict | None = None,
           trip_id: str = "s7a2-ampel") -> dict:
    """Trip-JSON mit Tabelle "Was steht wo": alle Metriken ueberall, Mail und
    Telegram Roh (``formate`` ueberschreibt je Metrik), Ampel-Vorlage ``vorlage``."""
    from tests.tdd._einstellung_gleich_mail_trip_fixtures import trip_json

    rows = [{"metric_id": m, "formats": {"email": "raw", "telegram": "raw",
                                          **((formate or {}).get(m, {}))}} for m in folge]
    return trip_json(
        list(folge),
        display={"placements": {"version": 1, "rows": rows, "outlook_reports": []},
                 "ampel": {"template": vorlage}},
        report_config={"send_email": True, "send_sms": True, "send_telegram": True,
                       "send_premium_sms": True},
        trip_id=trip_id,
    )


def _senden(monkeypatch, daten: dict, *, stunden=None, **wetter):
    """Ein Abend-Briefing ueber ``NotificationService`` fuer einen FRISCHEN
    Nutzer. Rueckgabe ``(ausgaben, uid, mitschrift)``; ``ausgaben`` je Kanal der
    Text (``html``/``plain``/``telegram``/``sms``/``premium_sms``).
    ``stunden``: {Ortsstunde: Werte} ueberschreibt ``wetter`` je Stunde."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    with freeze_time(JETZT_UTC):
        uid = frisches_profil()
        trip = load_trip(copy.deepcopy(daten), user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        rc = trip.report_config
        anfrage = TripReportRequest(
            trip=trip, report_type="evening", segment_weather=[_segment(stunden, **wetter)],
            trip_tz=TZ, night_weather=_nacht(stunden, **wetter), stage_name="E1",
            stage_stats={"distance_km": 12.0, "ascent_m": 900.0, "descent_m": 100.0,
                         "max_elevation_m": 1400},
            report_config=rc, display_config=trip.display_config,
            send_email=rc.send_email, send_sms=rc.send_sms,
            send_telegram=rc.send_telegram, send_premium_sms=rc.send_premium_sms,
        )
        ergebnis = NotificationService(user_id=uid).send_trip_report(anfrage)
    assert ergebnis.sent, f"Vorbedingung: Briefing versendet: {ergebnis}"
    mail = mit.sendungen("email")
    assert len(mail) == 1, f"Vorbedingung: genau eine Mail: {mit!r}"
    aus = {"html": mail[0]["body"], "plain": mail[0]["plain_text_body"]}
    for kanal in ("telegram", "sms", "premium_sms"):
        sendungen = mit.sendungen(kanal)
        assert sendungen, f"Vorbedingung: Kanal {kanal} versendet: {mit!r} / {ergebnis}"
        aus[kanal] = "\n=====\n".join(s["body"] for s in sendungen)
    return aus, uid, mit


def _trip(monkeypatch, vorlage: str, *, folge=FOLGE, stunden=None, **wetter) -> dict[str, str]:
    return _senden(monkeypatch, _daten(vorlage, folge), stunden=stunden, **wetter)[0]


# ---------------------------------------------------------------------------
# Leser (Nutzersicht)
# ---------------------------------------------------------------------------

def _pille_stufe(html: str, stichwort: str) -> tuple[str, str]:
    """(Pillentext, Ton) der einen Pille, deren Text ``stichwort`` enthaelt."""
    treffer = [(t, bg) for t, bg in _pillen(html).items() if stichwort in t]
    assert len(treffer) == 1, f"Vorbedingung: genau eine Pille mit '{stichwort}': {_pillen(html)}"
    text, bg = treffer[0]
    return text, PILLE_STUFE.get(bg, f"? {bg}")


def _zelle_stufe(bg: str | None) -> str:
    return "ungetoent" if bg is None else ZELLE_STUFE.get(bg, f"? {bg}")


def _spalte(html: str, label: str) -> dict[str, tuple[str, str]]:
    """Etappen-Stundentabelle: {Stunde: (Text, Stufe)} der Spalte ``label``."""
    zeilen = _etappen_zellen(html)
    assert label in zeilen[0], f"Vorbedingung: Spalte {label}: {sorted(zeilen[0])}"
    return {z["Time"][0]: (z[label][0], _zelle_stufe(z[label][1])) for z in zeilen}


_TD_SUN = re.compile(r'<td\b([^>]*)data-label="Sun"[^>]*>(.*?)</td>', re.DOTALL)


def _alle_sonnenzellen(html: str) -> list[tuple[str, str]]:
    """Alle Zellen der Spalte Sonne in ALLEN Stundentabellen der Mail
    (Etappe UND Nacht am Ziel): (Text, Stufe)."""
    zellen = []
    for attrs, inhalt in _TD_SUN.findall(html):
        bg = re.search(r"background:(#[0-9a-fA-F]{6})", attrs)
        zellen.append((_text(inhalt), _zelle_stufe(bg.group(1).lower() if bg else None)))
    assert zellen, "Vorbedingung: Spalte Sonne in den Stundentabellen"
    return zellen


def _tg_zeile(tg: str, kuerzel: str) -> str:
    """Zeile ``{kuerzel} …`` der Telegram-Kurzuebersicht (#3712: Block "Auf
    einen Blick" der ersten Nachricht, in Kuerzelform gelesen)."""
    from tests.helpers.telegram_uebersicht import alte_sicht

    z = [l for l in alte_sicht(tg).splitlines() if l.startswith(f"{kuerzel} ")]
    assert z, f"Vorbedingung: Telegram-Zeile {kuerzel}: {tg!r}"
    return z[0]


def _tg_stundenzeilen(tg: str) -> list[str]:
    """Stundenzeilen der Segment-Tabellen (``<pre>``-Bloecke) ohne Kopf."""
    zeilen = []
    for block in re.findall(r"<pre>\n(.*?)</pre>", tg, re.DOTALL):
        zeilen += block.strip("\n").splitlines()[1:]
    return zeilen


def _orte_stunden(html: str) -> list[dict[str, tuple[str, str]]]:
    """Erste Orte-Stundentabelle: je Stunde {Spaltenkopf: (Text, Stufe)}."""
    for tab in re.findall(r"<table\b[^>]*>(.*?)</table>", html, re.DOTALL):
        koepfe = [_text(k) for k in re.findall(r"<th\b[^>]*>(.*?)</th>", tab, re.DOTALL)]
        if not koepfe or koepfe[0] != "Zeit":
            continue
        zeilen = []
        for tr in re.findall(r"<tbody>(.*?)</tbody>", tab, re.DOTALL)[0].split("</tr>"):
            tds = re.findall(r"<td\b([^>]*)>(.*?)</td>", tr, re.DOTALL)
            if not tds:
                continue
            zeile = {}
            for kopf, (attrs, inhalt) in zip(koepfe, tds):
                bg = re.search(r"background:\s*([^;\"]+)", attrs)
                wert = bg.group(1).strip().lower() if bg else "transparent"
                zeile[kopf] = (_text(inhalt), _zelle_stufe(None if wert == "transparent" else wert))
            zeilen.append(zeile)
        return zeilen
    raise AssertionError("Vorbedingung: Orte-Stundentabelle (Kopf 'Zeit') im HTML")


def _orte_zeile(uebersicht: dict, anfang: str) -> list[str]:
    treffer = [v for k, v in uebersicht.items() if k.startswith(anfang)]
    assert len(treffer) == 1, f"Vorbedingung: Orte-Zeile {anfang}: {sorted(uebersicht)}"
    return [_zelle_stufe(bg) for bg in treffer[0]]


def _orte(**ersetzen) -> dict[str, str]:
    """Orte-Briefing (Vorlage allgemein) ueber die echten Renderer: Mail mit
    Uebersicht und Stundenansicht (Temperatur, Bewoelkung, tiefe Wolken,
    Taupunkt, Sonnenstunden, Sicht), Telegram und SMS. Wetter wie S7a1:
    Bewoelkung 50/65/70 %, tiefe Wolken 40/55/60 %, Taupunkt 19 °C,
    Sonnenstunden 0.5 h; ``ersetzen`` ueberschreibt Felder je Ort."""
    import dataclasses

    from app.metric_catalog import get_metric
    from output.renderers.comparison import (
        render_compare_email, render_compare_sms, render_compare_telegram,
    )

    def ergebnis():
        e = _orte_ergebnis()
        e.locations = [dataclasses.replace(lr, **ersetzen) for lr in e.locations]
        return e

    stunden = [get_metric(m).dp_field for m in
               ("temperature", "cloud_total", "cloud_low", "dewpoint", "sunshine", "visibility")]
    with freeze_time(JETZT_UTC):
        html, plain = render_compare_email(
            ergebnis(), enabled_metrics=ORTE_ZEILEN, hourly_metrics=stunden,
            hourly_enabled=True, preset_name="S7a2-Vergleich", preset=_orte_preset())
        telegram = render_compare_telegram(ergebnis(), enabled_metrics=ORTE_KANAL_ZEILEN,
                                           preset_name="S7a2-Vergleich", preset=_orte_preset())
        sms = render_compare_sms(ergebnis(), enabled_metrics=ORTE_KANAL_ZEILEN,
                                 preset=_orte_preset())
    return {"html": html, "plain": plain, "telegram": telegram, "sms": sms}


def _sms_beide(aus: dict, kuerzel: str) -> str:
    """Wertteil des Tokens in SMS; Premium-SMS muss denselben tragen."""
    sms, premium = _sms_token(aus["sms"], kuerzel), _sms_token(aus["premium_sms"], kuerzel)
    assert sms == premium, (
        f"Kanal Premium-SMS weicht von SMS ab ({kuerzel}{premium} statt {kuerzel}{sms}): "
        f"Premium-SMS folgt der SMS-Form (premium_sms_format.md)")
    return sms


# ---------------------------------------------------------------------------
# AC-1 Bewoelkung, Vorlage Allgemein (gelb ab 60)
# ---------------------------------------------------------------------------

#: Bewoelkung 50 %, ab 10 Uhr 65/70/65 % -> erste gelbe Stunde 10, Spitze 70 % um 11.
_AC1 = dict(cloud_total_pct=50, cloud_low_pct=10,
            stunden={10: {"cloud_total_pct": 65}, 11: {"cloud_total_pct": 70},
                     12: {"cloud_total_pct": 65}})


def test_ac1_bewoelkung_gelb_in_allen_vier_kanaelen(monkeypatch):
    """AC-1: Bewoelkung 70 % (allgemein gelb ab 60) ist gelb in Stundentabelle,
    Pille, Telegram (Marke) und SMS/Premium-SMS (``CT:SCT@10``, erste gelbe
    Stunde 10). RED heute: Zelle und Pille ungefaerbt, SMS nennt die Spitze
    (``CT:SCT@11``)."""
    aus = _trip(monkeypatch, "allgemein", **_AC1)
    fehler = []
    wolken = _spalte(aus["html"], "Cloud")
    # #3091: die Etappentabelle folgt dem Tagesfenster (Standard 04-19), die erste
    # Zeile ist 04 statt der Gehzeit-Startzeit 08; die Faerbung je Stunde bleibt.
    soll = {"04": "ungetoent", "05": "ungetoent", "06": "ungetoent", "07": "ungetoent",
            "08": "ungetoent", "09": "ungetoent", "10": "yellow", "11": "yellow",
            "12": "yellow"}
    if {h: s for h, (_t, s) in wolken.items()} != soll:
        fehler.append(f"E-Mail Stundentabelle Cloud: {wolken} statt {soll}")
    text, ton = _pille_stufe(aus["html"], "bewölkt")
    if ton != "ampel_yellow":
        fehler.append(f"E-Mail Pille '{text}': {ton} statt ampel_yellow")
    ct = _tg_zeile(aus["telegram"], "CT")
    if not re.search(r"70@11$", ct):
        fehler.append(f"Telegram: Spitze 70 % (gelb) muss die Marke @11 tragen: {ct!r}")
    wert = _sms_beide(aus, "CT")
    if wert != ":SCT@10":
        fehler.append(f"SMS/Premium-SMS: CT{wert} statt CT:SCT@10 (Einfach-Form, erste gelbe Stunde)")
    assert not fehler, "AC-1 Bewölkung gelb (allgemein):\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-2 tiefe Wolken, Vorlage Skitouren (gelb 40, orange 70, rot 90)
# ---------------------------------------------------------------------------

#: tiefe Wolken 45 % (gelb) den ganzen Tag, um 10 Uhr 75 % (orange).
_AC2 = dict(cloud_total_pct=30, cloud_low_pct=45, stunden={10: {"cloud_low_pct": 75}})


def test_ac2_tiefe_wolken_orange_einfach_form(monkeypatch):
    """AC-2: tiefe Wolken 75 % (Skitouren orange ab 70) sind orange in
    Stundentabelle und Pille, Telegram markiert gelbe und orange Haelfte, das
    SMS-Token ``CL`` bleibt Einfach-Form mit der ersten gelben Stunde (4 Uhr,
    Fensterbeginn) und der Spitze. RED heute: ungefaerbt, ``CL:BKN@10``."""
    from output.tokens.metrics import cloud_stufe

    aus = _trip(monkeypatch, "skitouren", **_AC2)
    fehler = []
    cl = _spalte(aus["html"], "CldLow")
    if cl["10"][1] != "orange" or cl["08"][1] != "yellow":
        fehler.append(f"E-Mail Stundentabelle CldLow: 10 Uhr orange, 08 Uhr gelb erwartet: {cl}")
    text, ton = _pille_stufe(aus["html"], "Tiefe Wolken")
    if ton != "ampel_orange":
        fehler.append(f"E-Mail Pille '{text}': {ton} statt ampel_orange (schärfster Wert 75 %)")
    zeile = _tg_zeile(aus["telegram"], "CL")
    # #3712 (Tech-Lead-Vorgabe): Spanne "45 – 75 · 10 Uhr" -- die Stunde steht genau
    # einmal, am massgeblichen (schaerferen) Ende; die gelbe Unterhaelfte zeigt der
    # Ampelpunkt der Zeile, ihre Stunde Tabelle und SMS.
    if not re.fullmatch(r"CL 45-75@10", zeile):
        fehler.append(f"Telegram: Spanne mit der Stunde des orangen Endes: {zeile!r}")
    wert = _sms_beide(aus, "CL")
    erst, spitze = cloud_stufe(45), cloud_stufe(75)
    soll = f":{erst}@4" if erst == spitze else f":{erst}@4({spitze}@10)"
    if wert != soll:
        fehler.append(f"SMS/Premium-SMS: CL{wert} statt CL{soll} (Einfach-Form, erste gelbe Stunde)")
    if not re.fullmatch(r":[A-Z]{3}@\d+(\([A-Z]{3}@\d+\))?", wert):
        fehler.append(f"SMS: CL{wert} ist nicht die Einfach-Form (nie Zahlform)")
    assert not fehler, "AC-2 tiefe Wolken orange (skitouren):\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-3 Taupunkt, Vorlage Alpen-Trekking (16/18/21)
# ---------------------------------------------------------------------------

def test_ac3_taupunkt_orange_trip_alle_kanaele(monkeypatch):
    """AC-3 (Tag 19 °C): Taupunkt 17 °C ganztags, um 10 Uhr 19 °C -> orange.
    DP-Token mit erster gelber Stunde und Spitze (``DP17@4(19@10)``).
    RED heute: ungefaerbt, ``DP19@10``."""
    aus = _trip(monkeypatch, "alpen-trekking", dewpoint_c=17.0, stunden={10: {"dewpoint_c": 19.0}})
    fehler = []
    dew = _spalte(aus["html"], "Dew")
    if dew["10"][1] != "orange" or dew["08"][1] != "yellow":
        fehler.append(f"E-Mail Stundentabelle Dew: 10 Uhr orange, 08 Uhr gelb erwartet: {dew}")
    text, ton = _pille_stufe(aus["html"], "Taupunkt")
    if ton != "ampel_orange":
        fehler.append(f"E-Mail Pille '{text}': {ton} statt ampel_orange (schärfster Wert 19 °C)")
    zeile = _tg_zeile(aus["telegram"], "DP")
    # #3712: Stunde genau einmal, am orangen Ende (19 °C um 10 Uhr).
    if not re.fullmatch(r"DP 17\.0-19\.0@10", zeile):
        fehler.append(f"Telegram: Spanne mit der Stunde des orangen Endes: {zeile!r}")
    wert = _sms_beide(aus, "DP")
    if wert != "17@4(19@10)":
        fehler.append(f"SMS/Premium-SMS: DP{wert} statt DP17@4(19@10)")
    assert not fehler, "AC-3 Taupunkt orange (alpen-trekking):\n" + "\n".join(fehler)


def test_ac3_taupunkt_unter_gelb_null_form(monkeypatch):
    """AC-3 (Tag 12 °C): unter Gelb steht ``DP-`` in SMS und Premium-SMS,
    Mail und Telegram ungefaerbt. RED heute: ``DP12@4``."""
    aus = _trip(monkeypatch, "alpen-trekking", dewpoint_c=12.0)
    assert _sms_beide(aus, "DP") == "-", f"SMS: DP{_sms_token(aus['sms'], 'DP')} statt DP-"
    assert "@" not in _tg_zeile(aus["telegram"], "DP"), _tg_zeile(aus["telegram"], "DP")
    assert {s for _t, s in _spalte(aus["html"], "Dew").values()} == {"ungetoent"}


def test_ac3_taupunkt_orange_orte_mail():
    """AC-3 (E-Mail Orte): Taupunkt 19 °C ist in Uebersicht und Orte-Stunden
    orange. RED heute: ungefaerbt."""
    aus = _orte()
    assert _orte_zeile(_orte_uebersicht(aus["html"]), "Taupunkt") == ["orange", "orange"]
    assert {z["Dew"][1] for z in _orte_stunden(aus["html"])} == {"orange"}


# ---------------------------------------------------------------------------
# AC-4 Sonnenstunden-Tageswert, Vorlage Wandern (orange <1, gelb <3)
# ---------------------------------------------------------------------------

#: 8 Sonnenstunden im Tagesfenster (DNI 300 von 8 bis 15 Uhr, sonst 0).
_SONNIG = dict(dni_wm2=0, stunden={h: {"dni_wm2": 300} for h in range(8, 16)})


def test_ac4_sonnenstunden_tageswert_orange(monkeypatch):
    """AC-4: Tageswert 0.5 h (DNI 120 nur um 10 Uhr) ist orange in Pille,
    Telegram-Ueberblickszeile (Marke) und SMS/Premium-SMS (``SU0``).
    RED heute: Pille neutral."""
    aus = _trip(monkeypatch, "wandern")
    fehler = []
    text, ton = _pille_stufe(aus["html"], "Sonne")
    if ton != "ampel_orange" or "0.5" not in text:
        fehler.append(f"E-Mail Pille '{text}': {ton} statt ampel_orange (0.5 h < 1)")
    su = _tg_zeile(aus["telegram"], "SU")
    if "@" not in su or "0.5" not in su:
        fehler.append(f"Telegram-Überblickszeile: Tageswert 0.5 h orange -> mit Marke: {su!r}")
    if _sms_beide(aus, "SU") != "0":
        fehler.append(f"SMS/Premium-SMS: SU{_sms_token(aus['sms'], 'SU')} statt SU0")
    assert not fehler, "AC-4 Sonnenstunden orange (wandern):\n" + "\n".join(fehler)


def test_ac4_sonnenstunden_ab_3h_ungefaerbt(monkeypatch):
    """AC-4 Gegenstueck: Tageswert 8 h (gruen) -> ``SU-`` in SMS und
    Premium-SMS, Telegram-Ueberblickszeile ohne Marke. RED heute: ``SU8`` und
    ``SU 0.0 h-1.0 h@08``."""
    aus = _trip(monkeypatch, "wandern", **_SONNIG)
    fehler = []
    if _sms_beide(aus, "SU") != "-":
        fehler.append(f"SMS/Premium-SMS: SU{_sms_token(aus['sms'], 'SU')} statt SU- (8 h ≥ 3, grün)")
    su = _tg_zeile(aus["telegram"], "SU")
    if "@" in su:
        fehler.append(f"Telegram-Überblickszeile: grüner Tageswert ohne Marke erwartet: {su!r}")
    text, ton = _pille_stufe(aus["html"], "Sonne")
    if ton in {"ampel_yellow", "ampel_orange", "ampel_red"}:
        fehler.append(f"E-Mail Pille '{text}': {ton}, grüner Tageswert darf nicht gelb+ sein")
    assert not fehler, "AC-4 Sonnenstunden grün (wandern):\n" + "\n".join(fehler)


def test_ac4_sonnenstunden_orte_uebersicht_und_orte_sms():
    """AC-4 (Orte): Sonnenstunden 0.5 h in der Orte-Uebersicht orange, Orte-SMS
    ``SU0``. RED heute: Uebersicht ungefaerbt."""
    aus = _orte()
    assert _orte_zeile(_orte_uebersicht(aus["html"]), "Sonnenstunden") == ["orange", "orange"]
    assert _sms_token(aus["sms"], "SU") == "0", aus["sms"]


def test_ac4_sonnenstunden_orte_ab_3h_null_form():
    """AC-4 (Orte) Gegenstueck: 8 h -> Orte-SMS ``SU-``, Uebersicht nicht gelb+.
    RED heute: ``SU8``."""
    aus = _orte(sunny_hours=8.0)
    assert _sms_token(aus["sms"], "SU") == "-", aus["sms"]
    assert not set(_orte_zeile(_orte_uebersicht(aus["html"]), "Sonnenstunden")) & GELB_ODER_SCHLECHTER


# ---------------------------------------------------------------------------
# AC-5 Sonnenstunden nie als Stundenwert (DNI-Falle)
# ---------------------------------------------------------------------------

#: Sonnenstunden an Platz 1, damit sie in den sieben Telegram-Stundenspalten stehen.
_FOLGE_SONNE_VORN = ["sunshine"] + [m for m in FOLGE if m != "sunshine"]


def test_ac5_sonnenstunden_stundenzellen_und_stundenzeilen_nie_gefaerbt(monkeypatch):
    """AC-5: Nacht- und truebe Stunden (DNI 0) faerben keine Sonnen-Zelle der
    Trip-Mail (Etappe und Nacht am Ziel) orange/rot, keine Telegram-
    Stundenzeile traegt eine Marke, die Ueberblickszeile markiert keinen
    stuendlichen Nullwert -- der Tageswert (0.5 h) bleibt orange.
    RED heute: Tageswert-Pille neutral (die Stunden-Zusicherungen sind heute
    schon erfuellt und sichern die DNI-Falle nach der Aktivierung ab)."""
    aus = _trip(monkeypatch, "wandern", folge=_FOLGE_SONNE_VORN)
    fehler = []
    falsch = [(t, s) for t, s in _alle_sonnenzellen(aus["html"]) if s in GELB_ODER_SCHLECHTER]
    if falsch:
        fehler.append(f"E-Mail: Sonnen-Stundenzellen gefärbt (Stundenwert, DNI-Falle): {falsch}")
    stunden = _tg_stundenzeilen(aus["telegram"])
    if not stunden or not _tg_zeile(aus["telegram"], "Zt SU").startswith("Zt SU"):
        fehler.append(f"Vorbedingung Telegram: Stundentabelle mit Spalte SU: {aus['telegram']!r}")
    if any("@" in z for z in stunden):
        fehler.append(f"Telegram-Stundenzeilen mit Marke: {stunden}")
    su = _tg_zeile(aus["telegram"], "SU")
    if re.search(r"(?<![\d.])0\.0(?: h)?@", su):
        fehler.append(f"Telegram-Überblickszeile markiert einen stündlichen Nullwert: {su!r}")
    text, ton = _pille_stufe(aus["html"], "Sonne")
    if ton != "ampel_orange":
        fehler.append(f"E-Mail Pille '{text}': Tageswert 0.5 h muss orange bleiben, ist {ton}")
    assert not fehler, "AC-5 Sonnenstunden nur als Tageswert:\n" + "\n".join(fehler)


def test_ac5_sonnenstunden_gruener_tag_ohne_stundenfaerbung(monkeypatch):
    """AC-5 an einem sonnigen Tag (8 h, gruen): auch die Nachtstunden (DNI 0)
    der Nacht-am-Ziel-Tabelle bleiben ungefaerbt, die Ueberblickszeile ohne
    Marke. RED heute: Ueberblickszeile ``SU 0.0 h-1.0 h@08``."""
    aus = _trip(monkeypatch, "wandern", folge=_FOLGE_SONNE_VORN, **_SONNIG)
    falsch = [(t, s) for t, s in _alle_sonnenzellen(aus["html"]) if s in GELB_ODER_SCHLECHTER]
    assert not falsch, f"E-Mail: Sonnen-Stundenzellen gefärbt: {falsch}"
    su = _tg_zeile(aus["telegram"], "SU")
    assert "@" not in su, f"Telegram-Überblickszeile: grüner Tageswert, keine Stundenmarke: {su!r}"


def test_ac5_sonnenstunden_null_ohne_beliebige_stundenmarke(monkeypatch):
    """AC-5 / Adversary F001: an einem Tag ganz ohne Sonne (DNI 0, Tageswert
    0.0 h, orange) gibt es keine sonnigste Stunde -- die Telegram-
    Ueberblickszeile zeigt den Tageswert ohne Marke statt ``SU 0.0 h@04``
    (Marke auf einer beliebigen Stunde). SMS/Premium-SMS bleiben ``SU0``."""
    aus = _trip(monkeypatch, "wandern", dni_wm2=0)
    su = _tg_zeile(aus["telegram"], "SU")
    assert "0.0" in su and "@" not in su, (
        f"Telegram-Überblickszeile: Tageswert 0 h ohne Stundenmarke erwartet: {su!r}")
    assert _sms_beide(aus, "SU") == "0", aus["sms"]


# ---------------------------------------------------------------------------
# AC-6 / AC-7 Alarm bleibt stumm (Verhaltenstest ueber die echte Alarm-Pipeline)
# ---------------------------------------------------------------------------

def _alarm_settings():
    from app.config import Settings

    return Settings().model_copy(update={
        "is_test_mode": False,
        "smtp_host": "smtp.s7a2.test", "smtp_port": 2525,
        "smtp_user": "s7a2", "smtp_pass": "s7a2",
        "mail_to": "gregor-test@henemm.com", "mail_from": "gregor_zwanzig@henemm.com",
        "telegram_bot_token": "s7a2-token", "telegram_chat_id": "4405",
        "telegram_test_bot_token": "s7a2-token", "telegram_test_chat_id": "4405",
        "sms_gateway_url": "http://127.0.0.1:9/api/sms", "seven_api_key": "s7a2",
        "seven_sandbox_key": "s7a2", "sms_to": "+41790001405", "sms_from": None,
        "premium_sms_reply_to": "+41790002405",
        "premium_sms_reply_at": datetime.now(UTC) - timedelta(minutes=5),
    })


def _alarm_lauf(monkeypatch, vorlage: str, metriken: tuple[str, ...], alt: dict, neu: dict):
    """Ein Alarm-Lauf ``TripAlertService.check_and_send_alerts`` fuer einen
    frischen Premium-Nutzer mit allen vier Kanaelen (Briefing-Kanaele erben
    in den Alarm). Rueckgabe: Transport-Mitschrift."""
    from app.models import MetricConfig, TripReportConfig, UnifiedWeatherDisplayConfig
    from app.trip import Stage, Trip, Waypoint
    from services.trip_alert import TripAlertService
    from tests.helpers.alert_log_fixtures import LAT, LON, weather
    from tests.helpers.briefing_zeiten import briefing_zeiten_fuer_trip
    from tests.helpers.kanal_fake_transporte import premium_profil_schreiben
    from tests.helpers.nutzer_tier import nutzer_mit_tier
    from tests.helpers.ortstag import ortstag
    from tests.helpers.sms_empfaenger import mit_profil_kanaele
    from tests.helpers.transport_mitschrift import aufzeichner_installieren

    mit = aufzeichner_installieren(monkeypatch)
    settings = _alarm_settings()
    uid = nutzer_mit_tier(f"s7a2-alarm-{uuid.uuid4().hex[:8]}", "premium")
    premium_profil_schreiben(uid, reply_at=datetime.now(UTC) - timedelta(minutes=5))
    mit_profil_kanaele(uid, settings)
    tid = f"trip-s7a2-{uuid.uuid4().hex[:6]}"
    stage = Stage(id="T1", name="Tag 1", date=ortstag(LAT, LON),
                  waypoints=[Waypoint(id="G1", name="Start", lat=LAT, lon=LON, elevation_m=1000.0)])
    trip = Trip(id=tid, name="Ampel-Trip", stages=[stage], official_warnings=None, corridors=[],
                display_config=UnifiedWeatherDisplayConfig(
                    trip_id=tid, metrics=[MetricConfig(metric_id=m, enabled=True) for m in metriken],
                    ampel={"template": vorlage}))
    morgen, abend = briefing_zeiten_fuer_trip(trip)
    trip.report_config = TripReportConfig(
        trip_id=tid, send_email=True, send_telegram=True, send_sms=True, send_premium_sms=True,
        alert_on_changes=True, morning_time=morgen, evening_time=abend)
    trip.alert_cooldown_minutes = 0
    trip.official_alert_triggers_enabled = False
    TripAlertService(settings=settings, user_id=uid, throttle_hours=0).check_and_send_alerts(
        trip, [weather(1, **alt)], fresh_weather=[weather(1, **neu)])
    return mit


_AC6_METRIKEN = ("gust", "cloud_total", "cloud_low", "dewpoint", "sunshine")
_AC6_GRUEN = dict(gust_max_kmh=20.0, cloud_avg_pct=20, cloud_low_avg_pct=10, dewpoint_avg_c=5.0,
                  sunny_hours=8.0)
#: Skitouren: Bewoelkung 100 % orange, tiefe Wolken 95 % rot, Taupunkt 24 °C rot,
#: Sonnenstunden 0 h orange -- jeweils von gruen auf die schaerfste Stufe.
_AC6_SCHAERFSTE = dict(_AC6_GRUEN, cloud_avg_pct=100, cloud_low_avg_pct=95, dewpoint_avg_c=24.0,
                       sunny_hours=0.0)


def test_ac6_vier_metriken_alarmieren_in_keinem_kanal(monkeypatch):
    """AC-6: Stufenwechsel gruen -> schaerfste Stufe fuer Bewoelkung, tiefe
    Wolken, Taupunkt, Sonnenstunden (Skitouren) -> kein Versand in E-Mail,
    Telegram, SMS, Premium-SMS. Darf heute schon GRUEN sein (Absicherung des
    bestehenden Verhaltens: ``AMPEL_FELDER`` ohne die vier, ``alarm_ab`` = nie,
    ADR-0010); muss nach der Aktivierung gruen bleiben."""
    mit = _alarm_lauf(monkeypatch, "skitouren", _AC6_METRIKEN, _AC6_GRUEN, _AC6_SCHAERFSTE)
    assert mit.kanaele == [], f"AC-6: kein Alarm für die vier Metriken erwartet, versendet: {mit!r}"


def test_ac6_gegenprobe_boeen_stufenwechsel_alarmiert_alle_kanaele(monkeypatch):
    """AC-6 Gegenprobe: gleichzeitig Boeen 20 -> 75 km/h (Skitouren gruen ->
    rot, Alarm ab orange) -> Versand in allen vier Kanaelen, und zwar nur
    wegen der Boeen. Heute GRUEN (Absicherung)."""
    from tests.helpers.transport_mitschrift import ALLE_KANAELE

    mit = _alarm_lauf(monkeypatch, "skitouren", _AC6_METRIKEN, _AC6_GRUEN,
                      dict(_AC6_SCHAERFSTE, gust_max_kmh=75.0))
    assert set(mit.kanaele) == set(ALLE_KANAELE), f"Böen-Alarm muss alle vier Kanäle erreichen: {mit!r}"
    mail = mit.sendungen("email")[0]
    text = f"{mail['subject']}\n{mail['plain_text_body']}"
    assert "Böen" in text, text
    for wort in ("Bewölkung", "Wolken", "Taupunkt", "Sonne"):
        assert wort not in text, f"Alarmtext nennt '{wort}' (darf nicht alarmieren): {text!r}"


#: AC-7: Extremwerte der ungefaerbten Nachbarn (mittlere/hohe Wolken, Feuchte,
#: Luftdruck, Niederschlagsart).
_AC7_METRIKEN = ("cloud_mid", "cloud_high", "humidity", "pressure", "precip_type", "gust")


def test_ac7_nachbarn_alarmieren_nicht(monkeypatch):
    """AC-7 (Alarm): mittlere/hohe Wolken 100 %, Feuchte 100 %, Luftdruck
    940 hPa, Niederschlagsart Schnee -> kein Versand. Heute GRUEN (Absicherung)."""
    from app.models import PrecipType

    alt = dict(gust_max_kmh=20.0, cloud_mid_avg_pct=10, cloud_high_avg_pct=10, humidity_avg_pct=50,
               pressure_avg_hpa=1015.0, precip_type_dominant=PrecipType.RAIN)
    neu = dict(alt, cloud_mid_avg_pct=100, cloud_high_avg_pct=100, humidity_avg_pct=100,
               pressure_avg_hpa=940.0, precip_type_dominant=PrecipType.SNOW)
    mit = _alarm_lauf(monkeypatch, "skitouren", _AC7_METRIKEN, alt, neu)
    assert mit.kanaele == [], f"AC-7: kein Alarm für die Nachbar-Metriken erwartet: {mit!r}"


_AC7_FOLGE = ["cloud_mid", "cloud_high", "humidity", "pressure", "precip_type", "gust", "cloud_total"]


def test_ac7_nachbarn_bleiben_in_allen_kanaelen_ungefaerbt(monkeypatch):
    """AC-7 (Renderer): dieselben Extremwerte bleiben in Stundentabelle und
    Telegram ungefaerbt; SMS und Premium-SMS gleich. Heute GRUEN (Abgrenzung
    zu den vier neu gefaerbten Metriken, muss gruen bleiben)."""
    aus = _trip(monkeypatch, "allgemein", folge=_AC7_FOLGE, cloud_mid_pct=100,
                cloud_high_pct=100, humidity_pct=100, pressure_msl_hpa=940.0, precip_type="snow")
    fehler = []
    for label in ("CldMid", "CldHi", "Humid", "Press", "PType"):
        stufen = {s for _t, s in _spalte(aus["html"], label).values()}
        if stufen != {"ungetoent"}:
            fehler.append(f"E-Mail Stundentabelle {label}: {stufen}")
    for kuerzel in ("CM", "CH", "HU", "HP", "PT"):
        zeile = _tg_zeile(aus["telegram"], kuerzel)
        if "@" in zeile:
            fehler.append(f"Telegram {zeile!r}: Marke an ungefärbter Metrik")
    if aus["sms"] != aus["premium_sms"]:
        fehler.append(f"SMS {aus['sms']!r} != Premium-SMS {aus['premium_sms']!r}")
    assert not fehler, "AC-7 Nachbarn ungefärbt:\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-8 Kanal-Paritaet und SMS-Zeichenbudget
# ---------------------------------------------------------------------------

#: Dieselben Werte wie die Orte-Fixture: Bewoelkung Spitze 70 %, tiefe Wolken
#: 60 %, Taupunkt 19 °C, Sonnenstunden 0.5 h (DNI 120 um 10 Uhr).
_PARITAET_AUFFAELLIG = dict(cloud_total_pct=50, cloud_low_pct=30, dewpoint_c=12.0,
                            stunden={10: {"cloud_total_pct": 70, "cloud_low_pct": 60,
                                          "dewpoint_c": 19.0}})
_PARITAET_GRUEN = dict(cloud_total_pct=40, cloud_low_pct=20, dewpoint_c=10.0, **_SONNIG)
_SOLL_AUFFAELLIG = {"cloud_total": "yellow", "cloud_low": "yellow", "dewpoint": "orange",
                    "sunshine": "orange"}
_PILLE_STICHWORT = {"cloud_total": "bewölkt", "cloud_low": "Tiefe Wolken", "dewpoint": "Taupunkt",
                    "sunshine": "Sonne"}
_LABEL = {"cloud_total": "Cloud", "cloud_low": "CldLow", "dewpoint": "Dew"}
_KUERZEL = {"cloud_total": "CT", "cloud_low": "CL", "dewpoint": "DP", "sunshine": "SU"}
_ORTE_KOPF = {"cloud_total": "Bewölkung", "cloud_low": "Tiefe Wolken", "dewpoint": "Taupunkt",
              "sunshine": "Sonnenstunden"}


def _ist_auffaellig(stufe: str) -> bool:
    return stufe.removeprefix("ampel_") in GELB_ODER_SCHLECHTER


def _paritaet(aus: dict) -> dict[str, dict[str, object]]:
    """Je Metrik: Stufe der Pille, schaerfste Stufe der Stundenzellen,
    Telegram-Marke, SMS hervorgehoben (Wert statt Null-Form)."""
    out: dict[str, dict[str, object]] = {}
    for m in S7A2:
        eintrag: dict[str, object] = {}
        pillen = [t for t in _pillen(aus["html"]) if _PILLE_STICHWORT[m] in t]
        eintrag["pille"] = (_pille_stufe(aus["html"], _PILLE_STICHWORT[m])[1].removeprefix("ampel_")
                            if pillen else "keine Pille")
        if m in _LABEL:
            rang = ["ungetoent", "yellow", "orange", "red"]
            stufen = [s for _t, s in _spalte(aus["html"], _LABEL[m]).values()]
            eintrag["stunde"] = max(stufen, key=lambda s: rang.index(s) if s in rang else -1)
        eintrag["telegram"] = "@" in _tg_zeile(aus["telegram"], _KUERZEL[m])
        eintrag["sms"] = _sms_beide(aus, _KUERZEL[m]) != "-"
        out[m] = eintrag
    return out


def test_ac8_paritaet_auffaellige_werte_trip_und_orte(monkeypatch):
    """AC-8: dieselben auffaelligen Werte -> in Trip-Mail (Pille, Stunden),
    Telegram (Marke), SMS = Premium-SMS (Wert statt ``-``) und Orte-Uebersicht
    dieselbe Stufe je Metrik. RED heute: Mail ungefaerbt."""
    trip = _paritaet(_trip(monkeypatch, "allgemein", **_PARITAET_AUFFAELLIG))
    orte_aus = _orte()
    orte = {m: _orte_zeile(_orte_uebersicht(orte_aus["html"]), _ORTE_KOPF[m]) for m in S7A2}
    fehler = []
    for m, soll in _SOLL_AUFFAELLIG.items():
        ist = trip[m]
        if ist["pille"] != soll:
            fehler.append(f"{m}: E-Mail-Pille {ist['pille']} statt {soll}")
        if m in _LABEL and ist["stunde"] != soll:
            fehler.append(f"{m}: Stundentabelle {ist['stunde']} statt {soll}")
        if ist["telegram"] is not True:
            fehler.append(f"{m}: Telegram ohne Marke, Mail {soll}")
        if ist["sms"] is not True:
            fehler.append(f"{m}: SMS/Premium-SMS Null-Form, Mail {soll}")
        if orte[m] != [soll, soll]:
            fehler.append(f"{m}: Orte-Übersicht {orte[m]} statt {soll} (Trip {ist['pille']})")
        if _sms_token(orte_aus["sms"], _KUERZEL[m]) == "-":
            fehler.append(f"{m}: Orte-SMS Null-Form trotz {soll}")
    assert not fehler, "AC-8 Kanal-Parität (auffällig):\n" + "\n".join(fehler)


def test_ac8_paritaet_gruene_werte_nirgends_hervorgehoben(monkeypatch):
    """AC-8 Gegenstueck: gruene Werte (Bewoelkung 40 %, tiefe Wolken 20 %,
    Taupunkt 10 °C, Sonnenstunden 8 h) -> in keinem Kanal hervorgehoben:
    Pille/Zellen nicht gelb+, keine Telegram-Marke, SMS/Premium-SMS ``-``.
    RED heute: SMS zeigt immer die Spitze, Telegram-SU mit ``@``."""
    trip = _paritaet(_trip(monkeypatch, "allgemein", **_PARITAET_GRUEN))
    fehler = []
    for m, ist in trip.items():
        if _ist_auffaellig(str(ist["pille"])) or _ist_auffaellig(str(ist.get("stunde", ""))):
            fehler.append(f"{m}: Mail gefärbt {ist}")
        if ist["telegram"]:
            fehler.append(f"{m}: Telegram mit Marke trotz grün")
        if ist["sms"]:
            fehler.append(f"{m}: SMS/Premium-SMS hervorgehoben trotz grün")
    assert not fehler, "AC-8 Kanal-Parität (grün):\n" + "\n".join(fehler)


def test_ac8_sms_zeichenbudget_mit_allen_vier_spitzen(monkeypatch):
    """AC-8: alle vier Tokens mit Spitzenwerten (Bewoelkung und tiefe Wolken
    gelb ab 4 Uhr, OVC um 14; Taupunkt 17 -> 24 °C; 0 Sonnenstunden) stehen
    vollstaendig in SMS und Premium-SMS (byte-gleich), Gesamtlaenge <= 160.
    RED heute: Tokens zeigen nur die Spitze."""
    aus = _trip(monkeypatch, "allgemein", cloud_total_pct=65, cloud_low_pct=55, dewpoint_c=17.0,
                dni_wm2=0, stunden={14: {"cloud_total_pct": 95, "cloud_low_pct": 95,
                                         "dewpoint_c": 24.0}})
    assert aus["sms"] == aus["premium_sms"], (aus["sms"], aus["premium_sms"])
    assert len(aus["sms"]) <= 160, f"SMS {len(aus['sms'])} Zeichen: {aus['sms']!r}"
    soll = {"CT": ":SCT@4(OVC@14)", "CL": ":SCT@4(OVC@14)", "DP": "17@4(24@14)", "SU": "0"}
    ist = {k: _sms_token(aus["sms"], k) for k in soll}
    assert ist == soll, f"SMS-Tokens {ist} statt {soll}: {aus['sms']!r}"


# ---------------------------------------------------------------------------
# AC-9 Ratsche je Stelle
# ---------------------------------------------------------------------------

#: Bestandsausnahmen nach S7a2 (Spec AC-9): Stundentabelle und Telegram-Stunde
#: ohne Sonnenstunden, Pille und SMS ohne Ausnahme, Orte-Uebersicht wie S7a1.
#: #3260 S3c: gefuehlte Temperatur, UV, Neuschnee ohne Ausnahme; neue Stelle
#: ``orte_stunden`` (Orte-Stundenverlauf) ohne Ausnahme.
SOLL_AUSNAHMEN_S7A2 = {
    "stundentabelle": frozenset({"sunshine"}),
    "orte_uebersicht": frozenset(),
    "orte_stunden": frozenset(),
    "pille": frozenset(),
    "sms": frozenset(),
    "telegram_stunde": frozenset({"sunshine"}),
    # #2799 S7b2e: Stelle Mehrtages-Ausblick, ohne Ausnahmemetrik.
    "ausblick": frozenset(),
}


def _alle_metrik_ids() -> list[str]:
    from app.metric_catalog import get_all_metrics

    return [m.id for m in get_all_metrics()]


def test_ac9_vier_metriken_in_ampel_leser():
    from app.ampel import AMPEL_LESER

    assert set(S7A2) <= AMPEL_LESER, f"fehlen in AMPEL_LESER: {sorted(set(S7A2) - AMPEL_LESER)}"


def test_ac9_ausnahmen_je_stelle_benannt():
    from app.ampel import AMPEL_BESTANDSAUSNAHMEN

    assert dict(AMPEL_BESTANDSAUSNAHMEN) == SOLL_AUSNAHMEN_S7A2, sorted(AMPEL_BESTANDSAUSNAHMEN.items())


@pytest.mark.parametrize("stelle", sorted(SOLL_AUSNAHMEN_S7A2))
def test_ac9_gefaerbt_je_stelle_gleich_leser_minus_ausnahme(stelle):
    from app.ampel import AMPEL_LESER, faerbt_an

    gefaerbt = {m for m in _alle_metrik_ids() if faerbt_an(stelle, m)}
    soll = set(AMPEL_LESER - SOLL_AUSNAHMEN_S7A2[stelle])
    assert gefaerbt == soll, f"Stelle {stelle}: {sorted(gefaerbt)} statt {sorted(soll)}"
    for m in S7A2:
        assert faerbt_an(stelle, m) == (m not in SOLL_AUSNAHMEN_S7A2[stelle]), (stelle, m)


def test_ac9_stundentabelle_toenung_gerendert_gleich_faerbt_an(monkeypatch):
    """AC-9 an der Wirkstelle: bei Extremwerten getoent sind in der
    Trip-Stundentabelle genau die Spalten mit ``faerbt_an("stundentabelle")``
    -- inklusive Bewoelkung, tiefe Wolken, Taupunkt, ohne Sonnenstunden.
    Die Schneehoehe (S7a3a) hat in "allgemein" keine Grenze und bleibt dort
    ungetoent; ihre Toenung pruefen ``test_2799_s7a3a_schneehoehe``."""
    from app.ampel import faerbt_an
    from tests.tdd.test_2799_s7a1_ampel_ableitung import OHNE_GRENZE_IN_ALLGEMEIN

    getoent = _getoente_stundenspalten(monkeypatch)
    # Ausnahme benannt (Schneehoehe ohne Grenze in "allgemein", Toenung in
    # test_2799_s7a3a geprueft) -- eine neue Metrik faellt nicht still heraus.
    soll = {m for m in FOLGE if faerbt_an("stundentabelle", m)} - OHNE_GRENZE_IN_ALLGEMEIN
    assert {"cloud_total", "cloud_low", "dewpoint"} <= getoent, sorted(getoent)
    assert "sunshine" not in getoent, sorted(getoent)
    assert getoent == soll, (sorted(getoent), sorted(soll))


# ---------------------------------------------------------------------------
# AC-10 Validator leitet seine Ampel-Spalten aus faerbt_an ab
# ---------------------------------------------------------------------------

_VALIDATOR = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "briefing_mail_validator.py"


def _validator_frisch():
    """Frisch geladener ``briefing_mail_validator`` (eigene Modul-Instanz)."""
    spec = importlib.util.spec_from_file_location(f"bmv_s7a2_{uuid.uuid4().hex[:6]}",
                                                  str(_VALIDATOR))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _akzeptiert_ampel_werte(mod, metrik: str) -> bool:
    """Verhalten des Validators: ``--ampel-werte`` nimmt genau die Groessen an,
    deren Stundentabellen-Farbe er prueft."""
    try:
        mod.ampel_werte_parsen(json.dumps({metrik: {"1": [1.0]}}))
    except ValueError:
        return False
    return True


def _validator_drift(mod) -> set[str]:
    """Abweichung der vom Validator geprueften Ampel-Groessen von
    ``faerbt_an("stundentabelle", …)`` (symmetrische Differenz).

    #2799 S7a3b: Groessen ohne Stundenspalte (``NO_HOURLY_COLUMN_METRIC_IDS``,
    z. B. ``temperature_night``) erscheinen nie in der Stundentabelle; sie
    zaehlen nicht zur Soll-Menge des Validators."""
    from app.ampel import faerbt_an
    from output.renderers.email.helpers import NO_HOURLY_COLUMN_METRIC_IDS

    geprueft = {m for m in _alle_metrik_ids() if _akzeptiert_ampel_werte(mod, m)}
    return geprueft ^ {m for m in _alle_metrik_ids() if faerbt_an("stundentabelle", m)
                       and m not in NO_HOURLY_COLUMN_METRIC_IDS}


def test_ac10_validator_prueft_genau_die_stundentabellen_menge():
    """AC-10: die vom Validator geprueften Ampel-Groessen sind genau
    ``faerbt_an("stundentabelle", …)`` -- Bewoelkung, tiefe Wolken, Taupunkt,
    Temperatur, Sicht ja, Sonnenstunden nein; seit #3260 S3c auch gefuehlte
    Temperatur, UV und Neuschnee ja.
    Seit dem Rebase auf #3260 S1d fuehrt der Validator die Liste von Hand
    (kein Produktimport); diese Gleichheit ist die Drift-Ratsche."""
    mod = _validator_frisch()
    geprueft = {m for m in _alle_metrik_ids() if _akzeptiert_ampel_werte(mod, m)}
    assert {"cloud_total", "cloud_low", "dewpoint", "temperature", "visibility"} <= geprueft, \
        sorted(geprueft)
    assert "sunshine" not in geprueft, sorted(geprueft)
    assert {"wind_chill", "uv_index", "fresh_snow"} <= geprueft, sorted(geprueft)  # #3260 S3c
    assert not _validator_drift(mod), sorted(_validator_drift(mod))


def test_ac10_drift_ratsche_meldet_nachgeruestete_metrik(monkeypatch):
    """AC-10 (keine Drift, pytest-Schicht nach #3260 S1d): wird eine Metrik
    (hier Luftfeuchte) nur in ``AMPEL_LESER`` aufgenommen und nicht in die
    handgeschriebene Validator-Liste, meldet die Gleichheitsratsche genau
    diese Metrik -- die Drift bleibt nicht unbemerkt."""
    import app.ampel

    mod = _validator_frisch()
    assert not _validator_drift(mod), "Vorbedingung: keine Drift"
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | {"humidity"})
    assert _validator_drift(_validator_frisch()) == {"humidity"}, (
        "Gleichheitsratsche erkennt eine nur im Produkt nachgeruestete Ampel-Metrik nicht")


_VALIDATOR_FOLGE = ["temperature", "wind", "gust", "precipitation", "cloud_total", "cloud_low",
                    "dewpoint", "sunshine", "visibility"]


@pytest.fixture
def validator_mail(monkeypatch, tmp_path):
    """Echt gerenderte Trip-Mail (Kette wie ``test_einstellung_gleich_mail_
    validatoren``; Wetter: Bewoelkung 70 % = gelb, tiefe Wolken 40 %,
    Taupunkt 8 °C, Temperatur 15 °C, Sicht 8 km = gruen) samt Konfiguration."""
    from tests.tdd.test_einstellung_gleich_mail_validatoren import _konfig, _trip_eml

    def bauen(formate=None):
        daten = _daten("allgemein", _VALIDATOR_FOLGE, formate=formate, trip_id="s7a2-validator")
        return _trip_eml(monkeypatch, daten), _konfig(tmp_path, f"trip-{uuid.uuid4().hex[:6]}", daten)
    return bauen


@pytest.mark.parametrize("formate", [None, {"cloud_total": {"email": "simplified"},
                                            "cloud_low": {"email": "simplified"}}],
                         ids=["roh", "wolken-einfach"])
def test_ac10_validator_besteht_gefaerbte_mail_ohne_fehlalarm(tmp_path, validator_mail, formate):
    """AC-10: die echt gerenderte Mail mit gefaerbten Spalten Bewoelkung, tiefe
    Wolken, Taupunkt, Temperatur, Sicht besteht den Validator (kein Fehlalarm
    durch Sicht-Einheit km/m oder Wolken-Symbolform). Heute GRUEN, muss nach
    der Validator-Ausweitung gruen bleiben."""
    from tests.tdd.test_einstellung_gleich_mail_validatoren import TRIP, _lauf

    eml, konfig = validator_mail(formate)
    if formate:
        html = email.message_from_bytes(eml, policy=email.policy.compat32).get_payload()
        teile = [t.get_payload(decode=True).decode() for t in html
                 if t.get_content_type() == "text/html"] if isinstance(html, list) else []
        zellen = re.findall(r'data-label="Cloud"[^>]*>(.*?)</td>', "".join(teile), re.DOTALL)
        assert zellen and not any(re.search(r"\d", _text(z)) for z in zellen), (
            f"Vorbedingung: Bewölkung auf Einfach zeigt das Symbol, keine Zahl: {zellen[:2]}")
    code, aus = _lauf(tmp_path, TRIP, eml, "--konfig", konfig)
    assert code == 0, aus


def _falsch_getoent(label: str):
    """Setzt in jeder Zelle der Spalte ``label`` eine rote Toenung (die Werte
    der Fixture sind dort gruen)."""
    rot = ZELLE_BG["red"]

    def aendern(html: str) -> str:
        return re.sub(rf'(<td\b[^>]*?style=")([^"]*"[^>]*data-label="{re.escape(label)}")',
                      rf"\1background:{rot};\2", html)
    return aendern


def test_ac10_kontrolle_verfaelschung_wirkt_an_bestandsspalte(tmp_path, validator_mail):
    """Kontrolle der Testmechanik (heute GRUEN): dieselbe Verfaelschung an der
    schon heute gepruefen Wind-Spalte (20 km/h, gruen) meldet der Validator --
    ein Exit 0 in den Faellen unten liegt also an der Spaltenmenge, nicht an
    der Verfaelschung."""
    from tests.tdd.test_einstellung_gleich_mail_validatoren import TRIP, _aendere, _lauf

    eml, konfig = validator_mail()
    code, aus = _lauf(tmp_path, TRIP, _aendere(eml, html=_falsch_getoent("Wind")), "--konfig", konfig)
    assert code == 1 and "'Wind'" in aus, aus[-2000:]


@pytest.mark.parametrize("label", ["Dew", "CldLow", "Visib", "Temp"])
def test_ac10_validator_erkennt_falsch_getoente_zelle(tmp_path, validator_mail, label):
    """AC-10: eine rot getoente Zelle mit gruenem Wert in Taupunkt, tiefe
    Wolken, Sicht oder Temperatur meldet der Validator mit Spaltennamen.
    RED heute: der Validator prueft nur Wind/Boeen/Regen/Regenwahrscheinlichkeit."""
    from tests.tdd.test_einstellung_gleich_mail_validatoren import TRIP, _aendere, _lauf

    eml, konfig = validator_mail()
    falsch = _aendere(eml, html=_falsch_getoent(label))
    code, aus = _lauf(tmp_path, TRIP, falsch, "--konfig", konfig)
    assert code == 1 and "Ampelfarbe" in aus and f"'{label}'" in aus, (
        f"Validator erkennt die falsch getönte Spalte {label} nicht (Exit {code}):\n{aus[-2000:]}")


def test_ac10_validator_wortzelle_ohne_vergleichswert_ist_befund(tmp_path, validator_mail):
    """AC-10 / Adversary F002: nur Groessen mit Symbolform (Wolken, Einfach)
    duerfen ohne Vergleichswert uebersprungen werden. Eine Wortzelle einer
    anderen Ampel-Groesse (Temperatur) ohne Zahl in HTML und Klartext ist ein
    Befund "kein Vergleichswert", nie stilles Bestehen."""
    import email as em

    from tests.tdd.test_einstellung_gleich_mail_validatoren import TRIP

    eml, _konfig = validator_mail()
    html = next(t.get_payload(decode=True).decode() for t in em.message_from_bytes(eml).walk()
                if t.get_content_type() == "text/html")
    wort = re.sub(r'(<td\b[^>]*data-label="Temp"[^>]*>)(.*?)(</td>)', r"\1warm\3", html,
                  flags=re.DOTALL)
    assert wort != html, "Testaufbau: Temperatur-Zellen ersetzt"
    mod = _validator_frisch()
    grenzen = mod._soll_modul().ampel_grenzen({"ampel": {"template": "allgemein"}})
    fehler = mod._soll_ampel(wort, "", {"ampel": grenzen, "etappen": ()}, "de")
    assert any("'Temp'" in f and "kein Vergleichswert" in f for f in fehler), (TRIP, fehler)
    # Gegenprobe: dieselbe Mail ohne Aenderung meldet an der Temperatur nichts.
    sauber = mod._soll_ampel(html, "", {"ampel": grenzen, "etappen": ()}, "de")
    assert not any("'Temp'" in f for f in sauber), sauber


# ---------------------------------------------------------------------------
# AC-11 Orte-Briefing
# ---------------------------------------------------------------------------

def test_ac11_orte_uebersicht_und_stunden(monkeypatch):
    """AC-11: Orte-Uebersicht faerbt die Tageswerte der vier Metriken
    (Bewoelkung 70 % gelb, tiefe Wolken 60 % gelb, Taupunkt 19 °C orange,
    Sonnenstunden 0.5 h orange); die Orte-Stunden faerben Bewoelkung, tiefe
    Wolken, Taupunkt, eine Sonnen-Spalte gibt es dort nicht.
    RED heute: alles ungefaerbt. (``email_spec_validator.py`` gegen die
    Staging-Mail laeuft in ``/e2e-verify``.)"""
    aus = _orte()
    uebersicht = _orte_uebersicht(aus["html"])
    fehler = []
    for m, soll in _SOLL_AUFFAELLIG.items():
        ist = _orte_zeile(uebersicht, _ORTE_KOPF[m])
        if ist != [soll, soll]:
            fehler.append(f"Übersicht {_ORTE_KOPF[m]}: {ist} statt {soll}")
    stunden = _orte_stunden(aus["html"])
    if "Sun" in stunden[0]:
        fehler.append(f"Orte-Stunden mit Sonnen-Spalte: {sorted(stunden[0])}")
    je_stunde = {z["Zeit"][0]: z for z in stunden}
    for label, stunde, soll in [("Cloud", "08", "ungetoent"), ("Cloud", "10", "yellow"),
                                ("CldLow", "08", "ungetoent"), ("CldLow", "10", "yellow"),
                                ("Dew", "08", "orange")]:
        ist = je_stunde[stunde][label]
        if ist[1] != soll:
            fehler.append(f"Orte-Stunden {label} {stunde} Uhr ({ist[0]}): {ist[1]} statt {soll}")
    assert not fehler, "AC-11 Orte-Briefing:\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-12 Zwei Nutzer, verschiedene Vorlagen
# ---------------------------------------------------------------------------

def test_ac12_zwei_nutzer_eigene_vorlage_ohne_vermischung(monkeypatch):
    """AC-12: Nutzer A (Wandern, Bewoelkung gelb ab 70) und Nutzer B
    (Allgemein, gelb ab 60) bekommen bei derselben Bewoelkung 65 % ihr eigenes
    Ergebnis: A ungefaerbt, B gelb -- je an die eigenen Empfaenger, keine
    Kennung ``default``. RED heute: B ungefaerbt."""
    wetter = dict(cloud_total_pct=65, cloud_low_pct=10)
    aus_a, uid_a, mit_a = _senden(monkeypatch, _daten("wandern", trip_id="s7a2-nutzer-a"), **wetter)
    aus_b, uid_b, mit_b = _senden(monkeypatch, _daten("allgemein", trip_id="s7a2-nutzer-b"), **wetter)
    assert uid_a != uid_b and "default" not in (uid_a, uid_b), (uid_a, uid_b)
    assert mit_a.empfaenger("email") == [f"{uid_a}@example.invalid"], mit_a
    assert mit_b.empfaenger("email") == [f"{uid_b}@example.invalid"], mit_b
    fehler = []
    a_zellen = {s for _t, s in _spalte(aus_a["html"], "Cloud").values()}
    b_zellen = {s for _t, s in _spalte(aus_b["html"], "Cloud").values()}
    if a_zellen != {"ungetoent"}:
        fehler.append(f"A (Wandern, gelb ab 70): Bewölkung 65 % getönt {a_zellen}")
    if b_zellen != {"yellow"}:
        fehler.append(f"B (Allgemein, gelb ab 60): Bewölkung 65 % nicht gelb {b_zellen}")
    if _ist_auffaellig(_pille_stufe(aus_a["html"], "bewölkt")[1]):
        fehler.append(f"A: Pille {_pille_stufe(aus_a['html'], 'bewölkt')}")
    if _pille_stufe(aus_b["html"], "bewölkt")[1] != "ampel_yellow":
        fehler.append(f"B: Pille {_pille_stufe(aus_b['html'], 'bewölkt')}")
    if _sms_beide(aus_a, "CT") != "-":
        fehler.append(f"A: SMS CT{_sms_token(aus_a['sms'], 'CT')} statt CT-")
    if _sms_beide(aus_b, "CT") == "-":
        fehler.append("B: SMS CT- trotz gelb")
    if "@" in _tg_zeile(aus_a["telegram"], "CT") or "@" not in _tg_zeile(aus_b["telegram"], "CT"):
        fehler.append(f"Telegram A {_tg_zeile(aus_a['telegram'], 'CT')!r} / "
                      f"B {_tg_zeile(aus_b['telegram'], 'CT')!r}")
    assert not fehler, "AC-12 zwei Nutzer:\n" + "\n".join(fehler)
