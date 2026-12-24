"""#2799 S7a3a: Ampel-Aktivierung Schneehoehe (``snow_depth``).

SPEC: docs/specs/modules/feat_2799_s7a3a_schneehoehe.md (AC-1 bis AC-13).
Kontext: docs/context/feat-2799-s7a3-nacht-schnee.md.

Alle Tests laufen ueber die echten Renderer bzw. den echten Versandweg
(``NotificationService``; einzige Naht ist der Transport-Aufzeichner
``tests/helpers/transport_mitschrift``) und pruefen die Ausgabe aus Nutzersicht:
Zelltoenung der Stundentabelle (Trip und Orte), Toenung der Orte-Uebersicht,
``@h``-Marke der Telegram-Kurzuebersicht, Token ``SD`` in SMS/Premium-SMS.
Kein ``Mock()``/``patch()``/``MagicMock``; keine Aktivierung per
``monkeypatch``.

Grenzen aus ``src/app/ampel_templates.py`` (nur gelesen), Schneehoehe unten
(``Wert < Grenze``):
  skitouren   rot <15, orange <30, gelb <50
  wintersport rot <10, orange <20, gelb <40
  uebrige     keine Grenze (allgemein, wandern, ...)

SMS-Regel C (Spec Implementation Details 3): ``SD`` zeigt den Wert, wenn die
Vorlage fuer Schneehoehe keine Grenze hat ODER die Stufe gelb oder schlechter
ist; sonst Null-Form ``SD-``. Kein ``@h`` (Tageswert = Tagesmaximum).

Der Tageswert der Trip-SMS kommt aus ``segment.aggregated.snow_depth_cm``
(``sms_trip.py``); die Fixture setzt ihn wie die Produktions-Aggregation als
Maximum der Etappenstunden.
"""
from __future__ import annotations

import copy
import dataclasses
import re
from datetime import timezone

import pytest
from freezegun import freeze_time

from tests.tdd.test_2799_s7a1_ampel_ableitung import (
    DAY,
    JETZT_UTC,
    ORTE_KANAL_ZEILEN,
    ORTE_ZEILEN,
    TZ,
    ZELLE_BG,
    _nacht,
    _orte_ergebnis,
    _orte_uebersicht,
    _pillen,
    _punkt,
    _segment,
    _sms_token,
)
from tests.tdd.test_2799_s7a2_ampel_aktivierung import (
    SOLL_AUSNAHMEN_S7A2,
    _akzeptiert_ampel_werte,
    _alarm_lauf,
    _alle_metrik_ids,
    _daten,
    _orte_stunden,
    _orte_zeile,
    _spalte,
    _tg_zeile,
    _validator_drift,
    _validator_frisch,
)

GELB_ODER_SCHLECHTER = {"yellow", "orange", "red"}

#: Kurze Trip-Auswahl: die SMS bleibt weit unter 160 Zeichen, damit das
#: Wintersport-Token ``SD`` nicht dem Zeichenbudget zum Opfer faellt.
FOLGE_SD = ["temperature", "wind", "snow_depth"]


# ---------------------------------------------------------------------------
# Trip: echter Versandweg
# ---------------------------------------------------------------------------

def _naiv_utc(ts):
    return ts if ts.tzinfo is None else ts.astimezone(timezone.utc).replace(tzinfo=None)


def _segment_mit_tageswert(stunden, **wetter):
    """Segment wie S7a1, dazu ``aggregated.snow_depth_cm`` = Maximum der
    Etappenstunden (wie ``services/aggregation.py``; ``None`` wenn keine)."""
    seg = _segment(stunden, **wetter)
    start, ende = _naiv_utc(seg.segment.start_time), _naiv_utc(seg.segment.end_time)
    werte = [dp.snow_depth_cm for dp in seg.timeseries.data
             if start <= _naiv_utc(dp.ts) <= ende and dp.snow_depth_cm is not None]
    seg.aggregated = dataclasses.replace(seg.aggregated,
                                         snow_depth_cm=max(werte) if werte else None)
    return seg


def _senden(monkeypatch, daten: dict, *, stunden=None, lang: str | None = None, **wetter):
    """Ein Abend-Briefing ueber ``NotificationService`` fuer einen FRISCHEN
    Nutzer (optional mit Sprache ``lang``). Rueckgabe ``(ausgaben, uid,
    mitschrift)``; ``ausgaben`` je Kanal der Text."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil
    from tests.tdd.test_einstellung_gleich_mail_validatoren import _sprache_setzen

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    with freeze_time(JETZT_UTC):
        uid = frisches_profil()
        if lang:
            _sprache_setzen(uid, lang)
        trip = load_trip(copy.deepcopy(daten), user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        rc = trip.report_config
        anfrage = TripReportRequest(
            trip=trip, report_type="evening",
            segment_weather=[_segment_mit_tageswert(stunden, **wetter)],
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


def _trip(monkeypatch, vorlage: str, *, folge=FOLGE_SD, stunden=None, lang=None,
          trip_id: str = "s7a3a-schnee", **wetter) -> dict[str, str]:
    return _senden(monkeypatch, _daten(vorlage, folge, trip_id=trip_id), stunden=stunden,
                   lang=lang, **wetter)[0]


# ---------------------------------------------------------------------------
# Leser (Nutzersicht)
# ---------------------------------------------------------------------------

def _sd_zellen(html: str) -> dict[str, tuple[str, str]]:
    """Trip-Stundentabelle: {Stunde: (Text, Stufe)} der Spalte Schneehoehe."""
    return _spalte(html, "SnowH")


def _sd_stufen(html: str) -> set[str]:
    return {s for _t, s in _sd_zellen(html).values()}


def _sd_sms(aus: dict) -> str:
    """Wertteil von ``SD`` in SMS; Premium-SMS muss byte-gleich sein."""
    assert aus["sms"] == aus["premium_sms"], (
        f"Premium-SMS weicht von der SMS ab: {aus['sms']!r} / {aus['premium_sms']!r}")
    return _sms_token(aus["sms"], "SD")


def _hat_sd_token(sms: str) -> bool:
    return any(re.match(r"^SD(?=[-:\d])", tok) for tok in sms.split("\n")[0].split())


# ---------------------------------------------------------------------------
# Orte: echte Renderer
# ---------------------------------------------------------------------------

ORTE_KANAL_SD = [*ORTE_KANAL_ZEILEN, "snow_depth_cm"]


def _orte_preset(profil: str) -> dict:
    return {"id": "s7a3a-preset", "name": "S7a3a-Vergleich", "weekday": None,
            "schedule": "daily", "location_ids": ["s7a1-0", "s7a1-1"], "profil": profil}


def _orte(profil: str, *, sd_tag, sd_stunde) -> dict[str, str]:
    """Orts-Briefing (zwei Orte) mit Uebersicht (inkl. Schneehoehe) und
    Stundenansicht (Temperatur, Schneehoehe); Tageswert ``sd_tag``, jede Stunde
    ``sd_stunde``."""
    from app.metric_catalog import get_metric
    from output.renderers.comparison import (
        render_compare_email, render_compare_sms, render_compare_telegram,
    )
    from tests.helpers.orte_telegram_text import orte_telegram_text

    def ergebnis():
        e = _orte_ergebnis()
        e.locations = [dataclasses.replace(
            lr, snow_depth_cm=sd_tag,
            # wie ``_orte_ergebnis``: Ortsstunden 8..16 des Fixture-Tags
            hourly_data=[_punkt(DAY, h, snow_depth_cm=sd_stunde) for h in range(8, 17)])
            for lr in e.locations]
        return e

    stunden = [get_metric(m).dp_field for m in ("temperature", "snow_depth")]
    preset = _orte_preset(profil)
    with freeze_time(JETZT_UTC):
        html, plain = render_compare_email(
            ergebnis(), enabled_metrics=ORTE_ZEILEN, hourly_metrics=stunden,
            hourly_enabled=True, preset_name="S7a3a-Vergleich", preset=preset)
        # ADR-0134 (#3710): Nachrichtenliste, gelesen wie der Nutzer (Klartext).
        telegram = orte_telegram_text(render_compare_telegram(
            ergebnis(), enabled_metrics=ORTE_KANAL_SD,
            preset_name="S7a3a-Vergleich", preset=preset))
        sms = render_compare_sms(ergebnis(), enabled_metrics=ORTE_KANAL_SD, preset=preset)
    return {"html": html, "plain": plain, "telegram": telegram, "sms": sms}


def _orte_sd_uebersicht(aus: dict) -> list[str]:
    return _orte_zeile(_orte_uebersicht(aus["html"]), "Schneehöhe")


def _orte_sd_stunden(aus: dict) -> set[str]:
    zeilen = _orte_stunden(aus["html"])
    assert "SnowH" in zeilen[0], f"Vorbedingung: Orte-Stundenspalte Schneehöhe: {sorted(zeilen[0])}"
    return {z["SnowH"][1] for z in zeilen}


def _orte_sd_sms(sms: str) -> list[str]:
    """Wertteile aller ``SD``-Token der Orte-SMS (ein Token je Ort)."""
    return [m.group(1) for tok in sms.split() if (m := re.match(r"^SD(?=[-:\d])(.*)$", tok))]


# ---------------------------------------------------------------------------
# AC-1 Trip-Mail: 25 cm unter Skitouren orange, keine Pille
# ---------------------------------------------------------------------------

def test_ac1_trip_mail_schneehoehe_25_orange_ohne_pille(monkeypatch):
    """AC-1: Schneehoehe 25 cm (Skitouren orange <30) -> jede Stundenzelle der
    Spalte Schneehoehe orange; keine Schneehoehen-Pille im Kopf.
    RED heute: Zellen ungetoent."""
    aus = _trip(monkeypatch, "skitouren", snow_depth_cm=25)
    zellen = _sd_zellen(aus["html"])
    assert {h: s for h, (_t, s) in zellen.items()} == {h: "orange" for h in zellen}, (
        f"Stundentabelle Schneehöhe 25 cm unter Skitouren nicht orange: {zellen}")
    assert {t for t, _s in zellen.values()} == {"25"}, zellen
    pillen = [t for t in _pillen(aus["html"]) if "Schneeh" in t or "Snow" in t]
    assert not pillen, f"Es darf keine Schneehöhen-Pille geben: {pillen}"


# ---------------------------------------------------------------------------
# AC-2 Orte-Mail: Uebersicht und Stunden orange
# ---------------------------------------------------------------------------

def test_ac2_orte_mail_uebersicht_und_stunden_orange():
    """AC-2: 25 cm unter Skitouren -> Orte-Uebersicht (Tageswert) und
    Orte-Stundenansicht orange. RED heute: ungetoent. (``email_spec_validator``
    gegen die Staging-Mail laeuft in ``/e2e-verify``.)"""
    aus = _orte("skitouren", sd_tag=25, sd_stunde=25)
    fehler = []
    if _orte_sd_uebersicht(aus) != ["orange", "orange"]:
        fehler.append(f"Übersicht Schneehöhe: {_orte_sd_uebersicht(aus)} statt orange/orange")
    if _orte_sd_stunden(aus) != {"orange"}:
        fehler.append(f"Orte-Stunden Schneehöhe: {_orte_sd_stunden(aus)} statt orange")
    assert not fehler, "AC-2 Orte-Mail:\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-3 Telegram: Marke an der Stunde des Minimums; Orte-Telegram unveraendert
# ---------------------------------------------------------------------------

def test_ac3_telegram_trip_marke_an_stunde_des_minimums(monkeypatch):
    """AC-3: Schneehoehe 60 cm (gruen), um 10 Uhr 25 cm (orange) -> die
    Telegram-Zeile ``SD`` markiert die untere Haelfte mit der Stunde des
    Minimums (``SD 25@10-60``, seit #3712 ``25 – 60 · 10 Uhr``); die gruene
    obere Haelfte bleibt ohne Marke.
    RED heute: ``SD 25-60@08`` (Spitze, keine Ampel)."""
    aus = _trip(monkeypatch, "skitouren", snow_depth_cm=60, stunden={10: {"snow_depth_cm": 25}})
    zeile = _tg_zeile(aus["telegram"], "SD")
    # #3712 (Tech-Lead-Vorgabe): Spanne "25 – 60 · 10 Uhr" -- die Stunde steht genau
    # einmal und ist die des massgeblichen (orangen) Minimums.
    assert zeile == "SD 25-60@10", f"Telegram-Zeile Schneehöhe: {zeile!r} statt 'SD 25-60@10'"


def test_ac3_telegram_trip_gleichbleibend_25_traegt_marke(monkeypatch):
    """AC-3: ganztags 25 cm (orange) -> die Zeile ``SD 25`` traegt eine Marke.
    RED heute: ``SD 25`` ohne Marke."""
    aus = _trip(monkeypatch, "skitouren", snow_depth_cm=25)
    zeile = _tg_zeile(aus["telegram"], "SD")
    assert re.fullmatch(r"SD 25@\d\d", zeile), f"Telegram: 25 cm orange ohne Marke: {zeile!r}"


def test_ac3_orte_telegram_bleibt_ohne_marke():
    """AC-3 (Abgrenzung): Orte-Telegram faerbt die Schneehoehe nicht (nur
    ``STUNDEN_MARKE``, wie S7a2). Heute GRUEN, muss gruen bleiben."""
    aus = _orte("skitouren", sd_tag=25, sd_stunde=25)
    zeilen = [z for z in aus["telegram"].splitlines() if "Schneehöhe" in z]
    assert zeilen, f"Vorbedingung: Schneehöhe im Orte-Telegram: {aus['telegram']!r}"
    assert all("@" not in z for z in zeilen), zeilen


# ---------------------------------------------------------------------------
# AC-4 SMS/Premium-SMS: SD25 unter Skitouren
# ---------------------------------------------------------------------------

def test_ac4_sms_und_premium_sd25_unter_skitouren(monkeypatch):
    """AC-4: 25 cm unter Skitouren (orange) -> ``SD25`` in SMS und Premium-SMS
    (byte-gleich), kein ``@h``. RED heute: kein ``SD``-Token in der Trip-SMS
    bzw. ohne Ampelbezug."""
    aus = _trip(monkeypatch, "skitouren", snow_depth_cm=25)
    assert _sd_sms(aus) == "25", f"SMS: SD{_sms_token(aus['sms'], 'SD')} statt SD25: {aus['sms']!r}"


# ---------------------------------------------------------------------------
# AC-5 Wintersport: 15 cm orange, 60 cm gruen
# ---------------------------------------------------------------------------

def test_ac5_wintersport_15_orange_alle_kanaele(monkeypatch):
    """AC-5: 15 cm unter Wintersport (orange <20) -> Zellen orange, Telegram
    mit Marke, SMS/Premium-SMS ``SD15``. RED heute: ungetoent, ohne Marke."""
    aus = _trip(monkeypatch, "wintersport", snow_depth_cm=15)
    fehler = []
    if _sd_stufen(aus["html"]) != {"orange"}:
        fehler.append(f"E-Mail Stundentabelle: {_sd_zellen(aus['html'])} statt orange")
    zeile = _tg_zeile(aus["telegram"], "SD")
    if not re.fullmatch(r"SD 15@\d\d", zeile):
        fehler.append(f"Telegram: {zeile!r} ohne Marke")
    if _sd_sms(aus) != "15":
        fehler.append(f"SMS: SD{_sms_token(aus['sms'], 'SD')} statt SD15")
    assert not fehler, "AC-5 Wintersport 15 cm:\n" + "\n".join(fehler)


def test_ac5_wintersport_60_gruen_null_form(monkeypatch):
    """AC-5: 60 cm unter Wintersport (gruen, >= 40) -> Zellen ungetoent,
    Telegram ohne Marke, SMS/Premium-SMS ``SD-``. RED heute: ``SD60``."""
    aus = _trip(monkeypatch, "wintersport", snow_depth_cm=60)
    fehler = []
    if _sd_stufen(aus["html"]) != {"ungetoent"}:
        fehler.append(f"E-Mail Stundentabelle: {_sd_zellen(aus['html'])} statt ungetönt")
    if "@" in _tg_zeile(aus["telegram"], "SD"):
        fehler.append(f"Telegram: {_tg_zeile(aus['telegram'], 'SD')!r} mit Marke trotz grün")
    if _sd_sms(aus) != "-":
        fehler.append(f"SMS: SD{_sms_token(aus['sms'], 'SD')} statt SD-")
    assert not fehler, "AC-5 Wintersport 60 cm:\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-6 Skitouren 60 cm: Null-Form, ungefaerbt
# ---------------------------------------------------------------------------

def test_ac6_skitouren_60_gruen_null_form_alle_kanaele(monkeypatch):
    """AC-6: 60 cm unter Skitouren (gruen) -> ``SD-`` in SMS und Premium-SMS
    (kein Wert, kein ``@``), Mail ungetoent, Telegram ohne Marke.
    RED heute: ``SD60``."""
    aus = _trip(monkeypatch, "skitouren", snow_depth_cm=60)
    fehler = []
    if _sd_sms(aus) != "-":
        fehler.append(f"SMS: SD{_sms_token(aus['sms'], 'SD')} statt SD-")
    if _sd_stufen(aus["html"]) != {"ungetoent"}:
        fehler.append(f"E-Mail: {_sd_zellen(aus['html'])} statt ungetönt")
    if "@" in _tg_zeile(aus["telegram"], "SD"):
        fehler.append(f"Telegram: {_tg_zeile(aus['telegram'], 'SD')!r} mit Marke")
    assert not fehler, "AC-6 Skitouren 60 cm:\n" + "\n".join(fehler)


def test_ac6_orte_sms_skitouren_60_null_form():
    """AC-6 (Orte-SMS, gleicher Token-Baukasten): 60 cm unter Skitouren ->
    ``SD-`` je Ort; Orte-Uebersicht nicht gelb oder schlechter.
    RED heute: ``SD60``."""
    aus = _orte("skitouren", sd_tag=60, sd_stunde=60)
    assert _orte_sd_sms(aus["sms"]) == ["-", "-"], aus["sms"]
    assert not set(_orte_sd_uebersicht(aus)) & GELB_ODER_SCHLECHTER, _orte_sd_uebersicht(aus)


# ---------------------------------------------------------------------------
# AC-7 Allgemein (ohne Grenze): neutral, SD80, kein Alarm
# ---------------------------------------------------------------------------

def test_ac7_allgemein_80_neutral_und_sd80(monkeypatch):
    """AC-7: Vorlage Allgemein (keine Grenze), 80 cm -> Mail ungetoent,
    Telegram ohne Marke, SMS/Premium-SMS weiter ``SD80`` (Regel C).
    Heute GRUEN (Absicherung gegen eine reine SU-Regel)."""
    aus = _trip(monkeypatch, "allgemein", snow_depth_cm=80)
    fehler = []
    if _sd_stufen(aus["html"]) != {"ungetoent"}:
        fehler.append(f"E-Mail: {_sd_zellen(aus['html'])}")
    if "@" in _tg_zeile(aus["telegram"], "SD"):
        fehler.append(f"Telegram: {_tg_zeile(aus['telegram'], 'SD')!r}")
    if _sd_sms(aus) != "80":
        fehler.append(f"SMS: SD{_sms_token(aus['sms'], 'SD')} statt SD80")
    assert not fehler, "AC-7 Allgemein 80 cm:\n" + "\n".join(fehler)


def test_ac7_orte_allgemein_neutral_und_sd80():
    """AC-7 (Orte): Allgemein 80 cm -> Uebersicht und Stunden ungetoent,
    Orte-SMS ``SD80``. Heute GRUEN (Absicherung)."""
    aus = _orte("allgemein", sd_tag=80, sd_stunde=80)
    assert _orte_sd_uebersicht(aus) == ["ungetoent", "ungetoent"], _orte_sd_uebersicht(aus)
    assert _orte_sd_stunden(aus) == {"ungetoent"}, _orte_sd_stunden(aus)
    assert _orte_sd_sms(aus["sms"]) == ["80", "80"], aus["sms"]


@pytest.mark.parametrize("vorlage,alarm", [("allgemein", False), ("skitouren", True)])
def test_ac7_schneehoehe_alarmiert_nur_mit_grenze(monkeypatch, vorlage, alarm):
    """AC-7 / Implementation Details 6: Schneehoehe faellt von 80 auf 0 cm.
    Allgemein (keine Grenze) -> kein Versand. Skitouren (gruen -> rot) meldet
    seit #3945 (S7c2, Alarm nach Farbwechsel) auf allen vier Kanaelen."""
    alt = dict(gust_max_kmh=20.0, snow_depth_cm=80.0)
    neu = dict(alt, snow_depth_cm=0.0)
    mit = _alarm_lauf(monkeypatch, vorlage, ("snow_depth", "gust"), alt, neu)
    erwartet = {"email", "telegram", "sms", "premium_sms"} if alarm else set()
    assert set(mit.kanaele) == erwartet, f"AC-7 ({vorlage}): {mit!r}"


# ---------------------------------------------------------------------------
# AC-8 0 cm getoent mit Text "–"; None neutral
# ---------------------------------------------------------------------------

def test_ac8_null_cm_trip_zelle_strich_aber_rot(monkeypatch):
    """AC-8: 0 cm unter Skitouren -> Zellentext "–", Zelle rot (0 < 15), die
    Stufe wird nicht von einem Null-Guard verschluckt. RED heute: ungetoent."""
    aus = _trip(monkeypatch, "skitouren", snow_depth_cm=0)
    zellen = _sd_zellen(aus["html"])
    assert {t for t, _s in zellen.values()} == {"–"}, f"Zellentext bei 0 cm: {zellen}"
    assert {s for _t, s in zellen.values()} == {"red"}, f"0 cm unter Skitouren nicht rot: {zellen}"


def test_ac8_null_cm_orte_rot():
    """AC-8 (Orte-Mail): 0 cm unter Skitouren -> Uebersicht und Orte-Stunden
    rot. RED heute: ungetoent."""
    aus = _orte("skitouren", sd_tag=0, sd_stunde=0)
    fehler = []
    if _orte_sd_uebersicht(aus) != ["red", "red"]:
        fehler.append(f"Übersicht: {_orte_sd_uebersicht(aus)} statt rot")
    if _orte_sd_stunden(aus) != {"red"}:
        fehler.append(f"Orte-Stunden: {_orte_sd_stunden(aus)} statt rot")
    assert not fehler, "AC-8 Orte 0 cm:\n" + "\n".join(fehler)


def test_ac8_fehlende_schneehoehe_neutral_ohne_sd_token(monkeypatch):
    """AC-8: Schneehoehe ``None`` -> Zellen ungetoent, kein ``SD``-Token in
    SMS und Premium-SMS (unveraendert). Heute GRUEN (Absicherung)."""
    aus = _trip(monkeypatch, "skitouren", snow_depth_cm=None)
    assert _sd_stufen(aus["html"]) == {"ungetoent"}, _sd_zellen(aus["html"])
    assert not _hat_sd_token(aus["sms"]) and not _hat_sd_token(aus["premium_sms"]), (
        aus["sms"], aus["premium_sms"])


def test_ac8_fehlende_schneehoehe_orte_neutral():
    """AC-8 (Orte): Schneehoehe ``None`` -> Uebersicht ungetoent, kein
    ``SD``-Token. Heute GRUEN (Absicherung)."""
    aus = _orte("skitouren", sd_tag=None, sd_stunde=None)
    assert _orte_sd_uebersicht(aus) == ["ungetoent", "ungetoent"], _orte_sd_uebersicht(aus)
    assert _orte_sd_sms(aus["sms"]) == [], aus["sms"]


# ---------------------------------------------------------------------------
# AC-9 Validator prueft die Schneehoehen-Spalte
# ---------------------------------------------------------------------------

def test_ac9_validator_nimmt_schneehoehe_als_ampel_groesse():
    """AC-9: ``briefing_mail_validator`` prueft die Schneehoehe als
    Ampel-Spalte (``--ampel-werte`` akzeptiert ``snow_depth``), und seine Menge
    ist gleich ``faerbt_an("stundentabelle", …)`` (Gleichheitsratsche, s. a.
    ``test_ac10_validator_prueft_genau_die_stundentabellen_menge``).
    RED heute: ``snow_depth`` fehlt in ``_AMPEL_SPALTEN``."""
    mod = _validator_frisch()
    assert _akzeptiert_ampel_werte(mod, "snow_depth"), "Validator prüft die Schneehöhe nicht"
    assert not _validator_drift(mod), sorted(_validator_drift(mod))


def _sd_rot_getoent(html: str) -> str:
    """Setzt in jeder Schneehoehen-Zelle eine rote Toenung (Werte gruen)."""
    rot = ZELLE_BG["red"]
    neu = re.sub(r'(<td\b[^>]*?style=")([^"]*"[^>]*data-label="SnowH")',
                 rf"\1background:{rot};\2", html)
    assert neu != html, "Testaufbau: Schneehöhen-Zellen getroffen"
    return neu


def test_ac9_validator_besteht_echte_mail_und_erkennt_falsche_toenung(monkeypatch):
    """AC-9: die echt gerenderte Trip-Mail (Skitouren, Schneehoehe 25 cm
    orange) besteht die Ampel-Pruefung des Validators ohne Befund an der
    Schneehoehe; eine rot verfaelschte Schneehoehen-Zelle bei 60 cm (gruen)
    meldet er mit Spaltennamen. RED heute: der Validator prueft die Spalte
    ``SnowH`` nicht."""
    mod = _validator_frisch()
    grenzen = mod._soll_modul().ampel_grenzen({"ampel": {"template": "skitouren"}})
    soll = {"ampel": grenzen, "etappen": ()}

    orange = _trip(monkeypatch, "skitouren", snow_depth_cm=25)
    assert _sd_stufen(orange["html"]) == {"orange"}, (
        f"Vorbedingung: Schneehöhe 25 cm in der Mail orange: {_sd_zellen(orange['html'])}")
    sauber = mod._soll_ampel(orange["html"], orange["plain"], soll, "de")
    assert not any("'SnowH'" in f for f in sauber), f"Fehlalarm an der Schneehöhe: {sauber}"

    gruen = _trip(monkeypatch, "skitouren", snow_depth_cm=60)
    falsch = mod._soll_ampel(_sd_rot_getoent(gruen["html"]), gruen["plain"], soll, "de")
    assert any("'SnowH'" in f for f in falsch), (
        f"Validator erkennt die falsch getönte Schneehöhen-Zelle nicht: {falsch}")


# ---------------------------------------------------------------------------
# AC-10 Zwei Nutzer, verschiedene Vorlagen
# ---------------------------------------------------------------------------

def test_ac10_zwei_nutzer_skitouren_und_allgemein(monkeypatch):
    """AC-10: Nutzer A (Skitouren) und B (Allgemein), beide 25 cm -> A orange,
    B ungetoent; SMS bei beiden ``SD25``; je an die eigenen Empfaenger, keine
    Kennung ``default``. RED heute: A ungetoent."""
    aus_a, uid_a, mit_a = _senden(monkeypatch, _daten("skitouren", FOLGE_SD, trip_id="s7a3a-a"),
                                  snow_depth_cm=25)
    aus_b, uid_b, mit_b = _senden(monkeypatch, _daten("allgemein", FOLGE_SD, trip_id="s7a3a-b"),
                                  snow_depth_cm=25)
    assert uid_a != uid_b and "default" not in (uid_a, uid_b), (uid_a, uid_b)
    assert mit_a.empfaenger("email") == [f"{uid_a}@example.invalid"], mit_a
    assert mit_b.empfaenger("email") == [f"{uid_b}@example.invalid"], mit_b
    fehler = []
    if _sd_stufen(aus_a["html"]) != {"orange"}:
        fehler.append(f"A (Skitouren): {_sd_zellen(aus_a['html'])} statt orange")
    if _sd_stufen(aus_b["html"]) != {"ungetoent"}:
        fehler.append(f"B (Allgemein): {_sd_zellen(aus_b['html'])} statt ungetönt")
    if "@" not in _tg_zeile(aus_a["telegram"], "SD"):
        fehler.append(f"A Telegram ohne Marke: {_tg_zeile(aus_a['telegram'], 'SD')!r}")
    if "@" in _tg_zeile(aus_b["telegram"], "SD"):
        fehler.append(f"B Telegram mit Marke: {_tg_zeile(aus_b['telegram'], 'SD')!r}")
    if _sd_sms(aus_a) != "25" or _sd_sms(aus_b) != "25":
        fehler.append(f"SMS A {aus_a['sms']!r} / B {aus_b['sms']!r}: beide SD25 erwartet")
    assert not fehler, "AC-10 zwei Nutzer:\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-11 Kanal-Paritaet und Zeichenbudget
# ---------------------------------------------------------------------------

#: Groessere Auswahl mit Spitzenwerten (Budget-Test), Schneehoehe dabei.
_FOLGE_BUDGET = ["temperature", "wind", "gust", "precipitation", "rain_probability",
                 "snow_depth", "fresh_snow"]


def test_ac11_paritaet_trip_und_orte_orange(monkeypatch):
    """AC-11: Skitouren, 25 cm -> Trip-Mail orange, Telegram mit Marke,
    SMS = Premium-SMS ``SD25``, Orte-Uebersicht orange, Orte-SMS ``SD25``.
    RED heute: Mail und Orte-Uebersicht ungetoent, Telegram ohne Marke."""
    trip = _trip(monkeypatch, "skitouren", snow_depth_cm=25)
    orte = _orte("skitouren", sd_tag=25, sd_stunde=25)
    ist = {
        "E-Mail Trip": "orange" if _sd_stufen(trip["html"]) == {"orange"} else str(_sd_zellen(trip["html"])),
        "Telegram Trip": "Marke" if "@" in _tg_zeile(trip["telegram"], "SD") else "ohne Marke",
        "SMS/Premium-SMS": _sd_sms(trip),
        "E-Mail Orte": _orte_sd_uebersicht(orte),
        "Orte-SMS": _orte_sd_sms(orte["sms"]),
    }
    soll = {"E-Mail Trip": "orange", "Telegram Trip": "Marke", "SMS/Premium-SMS": "25",
            "E-Mail Orte": ["orange", "orange"], "Orte-SMS": ["25", "25"]}
    assert ist == soll, f"AC-11 Kanal-Parität: {ist} statt {soll}"


def test_ac11_sms_zeichenbudget_mit_sd_und_spitzen(monkeypatch):
    """AC-11: SMS mit ``SD25`` und Spitzenwerten der uebrigen Metriken bleibt
    <= 160 Zeichen und byte-gleich zur Premium-SMS; das ``SD``-Token steht
    vollstaendig darin. RED heute: Token ohne Ampelbezug bzw. fehlend."""
    aus = _trip(monkeypatch, "skitouren", folge=_FOLGE_BUDGET, snow_depth_cm=25,
                stunden={14: {"wind10m_kmh": 80.0, "gust_kmh": 110.0, "precip_1h_mm": 25.0}})
    assert len(aus["sms"]) <= 160, f"SMS {len(aus['sms'])} Zeichen: {aus['sms']!r}"
    assert _sd_sms(aus) == "25", aus["sms"]


# ---------------------------------------------------------------------------
# AC-12 de/en: Kuerzel SD unuebersetzt
# ---------------------------------------------------------------------------

def test_ac12_sd_token_de_und_en_identisch(monkeypatch):
    """AC-12: Skitouren, 25 cm, Sprache de und en -> in beiden ``SD25``
    (Protokoll-Token, ADR-0104), Premium-SMS jeweils byte-gleich.
    RED heute: kein ``SD``-Token mit Ampelbezug."""
    de = _trip(monkeypatch, "skitouren", lang="de", snow_depth_cm=25, trip_id="s7a3a-de")
    en = _trip(monkeypatch, "skitouren", lang="en", snow_depth_cm=25, trip_id="s7a3a-en")
    assert (_sd_sms(de), _sd_sms(en)) == ("25", "25"), (de["sms"], en["sms"])


# ---------------------------------------------------------------------------
# AC-13 Ratsche je Stelle
# ---------------------------------------------------------------------------

def test_ac13_schneehoehe_in_ampel_leser_ohne_bestandsausnahme():
    """AC-13: ``snow_depth`` ist in ``AMPEL_LESER``, die Bestandsausnahmen
    bleiben die von S7a2 (keine neue Ausnahme). RED heute: fehlt."""
    from app.ampel import AMPEL_BESTANDSAUSNAHMEN, AMPEL_LESER

    assert "snow_depth" in AMPEL_LESER, sorted(AMPEL_LESER)
    assert dict(AMPEL_BESTANDSAUSNAHMEN) == SOLL_AUSNAHMEN_S7A2, sorted(AMPEL_BESTANDSAUSNAHMEN.items())


@pytest.mark.parametrize("stelle", ["stundentabelle", "orte_uebersicht", "sms", "telegram_stunde"])
def test_ac13_schneehoehe_gefaerbt_je_stelle(stelle):
    """AC-13: Schneehoehe an Stundentabelle, Orte-Uebersicht, SMS und
    Telegram-Stunde gefaerbt; die gefaerbte Menge je Stelle bleibt
    ``AMPEL_LESER`` minus Bestandsausnahme. RED heute: nicht gefaerbt."""
    from app.ampel import AMPEL_LESER, faerbt_an

    assert faerbt_an(stelle, "snow_depth"), f"Stelle {stelle} färbt die Schneehöhe nicht"
    gefaerbt = {m for m in _alle_metrik_ids() if faerbt_an(stelle, m)}
    assert gefaerbt == set(AMPEL_LESER - SOLL_AUSNAHMEN_S7A2[stelle]), sorted(gefaerbt)
