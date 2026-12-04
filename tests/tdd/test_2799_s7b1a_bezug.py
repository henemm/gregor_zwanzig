"""#2799 S7b1a: Bezugshoehe und Durchreichung der Ampel im Trip-Briefing.

SPEC: docs/specs/modules/feat_2799_s7b1a_bezug.md (AC-1 bis AC-7; AC-8 sind
die unveraenderten Golden-Suiten ``test_2799_s7a1_ampel_ableitung.py`` und
``test_3237_golden_vier_kanaele.py``).

- AC-1..AC-5: reine Funktionen ``ampel_mit_bezug`` und ``bezug_fuer`` aus
  ``app.ampel`` mit echter Vorlagen-Ampel (``resolve_ampel``, Alpen-Trekking
  aus ``app/ampel_templates.py``), echten ``Stage``/``Waypoint``/
  ``SavedLocation`` und echten Mappings aus
  ``TripReportSchedulerService._compute_stage_stats``. Import je Testfunktion,
  damit jede Funktion einzeln rot ist.
- AC-6: Trip-Briefing ueber den echten Versandweg (``NotificationService`` ->
  ``TripReportFormatter.format_email``; einzige Naht der Transport-
  Aufzeichner). Nullgrad- und Schneefallgrenze werden zur Laufzeit in
  ``app.ampel.AMPEL_LESER`` aufgenommen (Simulation der Aktivierung S7b2,
  ``monkeypatch.setattr`` auf die echte Konstante, Wiederherstellung durch
  pytest). ``AMPEL_LESER`` wird nur in ``app.ampel`` gelesen
  (``schwellen_aus_ampel``/``hat_ampel``/``faerbt_an`` lesen das Modul-Global
  beim Aufruf), daher genuegt diese eine Stelle.
- AC-7: bisheriger Einstieg ``render_html``/``render_telegram_bubbles`` (ohne
  ``ampel``) gegen neuen Einstieg ``*_mit_ampel(ampel=resolve_ampel(dc))``
  byte-gleich, und das an den neuen Einstieg uebergebene ``ampel`` wirkt
  (``render_html_mit_ampel`` schluckt unbekannte Argumente per ``**_ignored``;
  daher wird die Wirkung beobachtet, nicht nur die Annahme des Arguments).

Beobachtung aus Nutzersicht:
  Mail-HTML  Spalte ``0°Line`` der Etappen-Stundentabelle, Zell-Toenung je
             Stufe (``ZELLE_BG``: orange ``#fbe3cc``).
  Telegram   Zeile ``FZ`` der Kurzuebersicht: ``FZ 2300@hh`` = gelb oder
             schlechter (Stundenmarke), ``FZ 2300`` = unauffaellig. Telegram
             traegt keine Stufenfarbe, nur diese Marke.

Fixture-Wetter (``test_2799_s7a1_ampel_ableitung._punkt``): Nullgradgrenze
2300 m in jeder Stunde. Alpen-Trekking Nullgradgrenze relativ unten rot -300,
orange 0, gelb 300 -> mit Bezug 2400: rot <2100, orange <2400, gelb <2700,
also 2300 = orange; relativ (ohne Bezug) waere 2300 gruen.

Kein ``Mock()``/``patch()``/``MagicMock``. Feste Uhr wie S7a1.
"""
from __future__ import annotations

import copy
import re
from datetime import date

import pytest
from freezegun import freeze_time

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import (
    JETZT_UTC,
    TZ,
    _nacht,
    _segment,
    _trip_daten,
)
from tests.tdd.test_2799_s7a2_ampel_aktivierung import _spalte

RELATIV = ("freezing_level", "snowfall_limit")
FZ_SPALTE = "0°Line"


def _alpen() -> dict:
    """Aufgeloeste Ampel der Vorlage Alpen-Trekking (echte Vorlagen-Zahlen)."""
    from app.ampel import resolve_ampel

    ampel = resolve_ampel({"ampel": {"template": "alpen-trekking"}})
    # Vorbedingung: die Vorlage traegt die relativen Grenzen der Spec.
    assert ampel["metrics"]["freezing_level"]["lower"] == {"red": -300, "orange": 0, "yellow": 300}
    assert ampel["metrics"]["snowfall_limit"]["lower"] == {"red": -500, "orange": 0, "yellow": 300}
    return ampel


def _offen(seite) -> bool:
    """Eine Seite ist offen, wenn keine Grenze gesetzt ist."""
    return not seite or all(v is None for v in seite.values())


def _gesetzt(seite) -> dict:
    return {k: v for k, v in (seite or {}).items() if v is not None}


# ---------------------------------------------------------------------------
# AC-1: Umrechnung mit Bezug 2400 m
# ---------------------------------------------------------------------------

def test_ac1_bezug_2400_macht_relative_grenzen_absolut():
    from app.ampel import ampel_mit_bezug

    ampel = _alpen()
    res = ampel_mit_bezug(ampel, 2400)

    fz = res["metrics"]["freezing_level"]
    sl = res["metrics"]["snowfall_limit"]
    assert _gesetzt(fz["lower"]) == {"red": 2100, "orange": 2400, "yellow": 2700}, fz
    assert _gesetzt(sl["lower"]) == {"red": 1900, "orange": 2400, "yellow": 2700}, sl
    assert _offen(fz.get("upper")), f"obere Seite Nullgradgrenze muss offen bleiben: {fz}"
    assert _offen(sl.get("upper")), f"obere Seite Schneefallgrenze muss offen bleiben: {sl}"
    # Uebrige Felder der Zeile (Schalter, Alarmstufe) unveraendert.
    for mid in RELATIV:
        for k in ("enabled", "alarm_ab"):
            assert res["metrics"][mid].get(k) == ampel["metrics"][mid].get(k), (mid, k)


def test_ac1_offene_grenze_einer_seite_bleibt_offen():
    """Gesetzte Grenzen werden verschoben, offene (``None``) bleiben offen."""
    from app.ampel import ampel_mit_bezug

    ampel = _alpen()
    ampel["metrics"]["freezing_level"]["lower"]["red"] = None
    ampel["metrics"]["snowfall_limit"]["upper"] = {"yellow": 800, "orange": None, "red": None}
    res = ampel_mit_bezug(ampel, 2400)

    fz_unten = res["metrics"]["freezing_level"]["lower"]
    assert fz_unten.get("red") is None, f"offene Grenze rot muss offen bleiben: {fz_unten}"
    assert _gesetzt(fz_unten) == {"orange": 2400, "yellow": 2700}, fz_unten
    assert _gesetzt(res["metrics"]["snowfall_limit"]["upper"]) == {"yellow": 3200}


# ---------------------------------------------------------------------------
# AC-2: ohne Bezug fallen beide Metriken weg
# ---------------------------------------------------------------------------

def test_ac2_ohne_bezug_fehlen_beide_metriken_rest_gleich():
    from app.ampel import ampel_mit_bezug

    ampel = _alpen()
    res = ampel_mit_bezug(ampel, None)

    for mid in RELATIV:
        assert mid not in res["metrics"], f"{mid} muss ohne Bezug fehlen: {sorted(res['metrics'])}"
    assert set(res["metrics"]) == set(ampel["metrics"]) - set(RELATIV)
    for mid, e in res["metrics"].items():
        assert e == ampel["metrics"][mid], mid
    assert res["template"] == ampel["template"]
    assert res["thunder"] == ampel["thunder"]
    assert set(res) == set(ampel), f"Schluessel der Ampel: {sorted(res)} / {sorted(ampel)}"


# ---------------------------------------------------------------------------
# AC-3: Bezug 0 (Meereshoehe) ist ein gueltiger Bezug
# ---------------------------------------------------------------------------

def test_ac3_bezug_null_behaelt_metriken_grenzen_gleich_offset():
    from app.ampel import ampel_mit_bezug

    ampel = _alpen()
    res = ampel_mit_bezug(ampel, 0)
    for mid in RELATIV:
        assert mid in res["metrics"], f"{mid} fehlt bei Bezug 0 (0 ist nicht 'ohne Hoehe')"
    assert _gesetzt(res["metrics"]["freezing_level"]["lower"]) == {
        "red": -300, "orange": 0, "yellow": 300}
    assert _gesetzt(res["metrics"]["snowfall_limit"]["lower"]) == {
        "red": -500, "orange": 0, "yellow": 300}
    # Gegenprobe None: dann fehlen sie.
    ohne = ampel_mit_bezug(ampel, None)
    assert not set(RELATIV) & set(ohne["metrics"])


def test_ac3_bezug_fuer_null_hoehe_ist_null_nicht_none():
    from app.ampel import bezug_fuer
    from app.user import SavedLocation

    assert bezug_fuer({"max_elevation_m": 0}) == 0
    assert bezug_fuer({"max_elevation_m": 0}) is not None
    ort = SavedLocation(id="meer", name="Hafen", lat=43.0, lon=7.0, elevation_m=0)
    assert bezug_fuer(ort) == 0
    assert bezug_fuer(ort) is not None


# ---------------------------------------------------------------------------
# AC-4: keine Mutation der Eingabe, tiefe Kopie
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bezug", [2400, None])
def test_ac4_eingabe_bleibt_unveraendert_rueckgabe_teilt_nichts(bezug):
    from app.ampel import ampel_mit_bezug

    ampel = _alpen()
    vorher = copy.deepcopy(ampel)
    res = ampel_mit_bezug(ampel, bezug)
    assert ampel == vorher, "Eingabe-Ampel wurde veraendert"

    # Aenderungen an der Rueckgabe wirken nicht auf die Eingabe.
    res["metrics"]["temperature"]["lower"]["red"] = 999
    res["metrics"]["temperature"]["enabled"] = "x"
    res["thunder"]["mittel"] = "x"
    res["metrics"]["neu"] = {}
    if bezug is not None:
        res["metrics"]["freezing_level"]["lower"]["red"] = 1
        res["metrics"]["snowfall_limit"]["upper"]["yellow"] = 1
    assert ampel == vorher, "Rueckgabe teilt veraenderliche Teile mit der Eingabe"


# ---------------------------------------------------------------------------
# AC-5: bezug_fuer je Quelle
# ---------------------------------------------------------------------------

def _wp(i: int, hoehe: int):
    from app.trip import Waypoint

    return Waypoint(id=f"G{i}", name=f"P{i}", lat=46.0 + 0.01 * i, lon=11.0 + 0.01 * i,
                    elevation_m=hoehe)


def _etappe(*hoehen: int):
    from app.trip import Stage

    return Stage(id="T1", name="Etappe", date=date(2026, 7, 20),
                 waypoints=[_wp(i, h) for i, h in enumerate(hoehen)])


def _stage_stats(stage) -> dict:
    """Echte Etappen-Kennzahlen aus dem Scheduler (frischer Nutzer)."""
    from services.trip_report_scheduler import TripReportSchedulerService
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    return TripReportSchedulerService(user_id=frisches_profil())._compute_stage_stats(stage)


def test_ac5_bezug_fuer_je_quelle():
    from app.ampel import bezug_fuer
    from app.user import SavedLocation

    etappe = _etappe(1800, 2400, 2100)
    stats = _stage_stats(etappe)
    assert stats["max_elevation_m"] == 2400, f"Vorbedingung Kennzahlen: {stats}"
    pause = _etappe()
    assert pause.highest_waypoint is None, "Vorbedingung: Pausen-Etappe ohne Wegpunkte"
    kurz = _stage_stats(_etappe(2400))
    assert kurz == {}, f"Vorbedingung: <2 Wegpunkte -> leere Kennzahlen: {kurz}"
    ort = SavedLocation(id="o1", name="Huette", lat=46.5, lon=11.5, elevation_m=1800)

    assert bezug_fuer(stats) == 2400
    assert bezug_fuer(etappe) == 2400
    assert bezug_fuer(ort) == 1800
    assert bezug_fuer(pause) is None
    assert bezug_fuer(kurz) is None
    assert bezug_fuer(None) is None


@pytest.mark.parametrize("quelle", [
    {"max_elevation_m": None}, {"max_elevation_m": "hoch"}, {"distance_km": 3.0}, object(),
], ids=["wert-none", "nicht-numerisch", "schluessel-fehlt", "unbekannter-typ"])
def test_ac5_bezug_fuer_unbrauchbare_quelle_ist_none(quelle):
    from app.ampel import bezug_fuer

    assert bezug_fuer(quelle) is None


# ---------------------------------------------------------------------------
# AC-6: Durchreichung im Trip-Briefing (Telegram und Mail-HTML)
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch) -> None:
    """Simulation S7b2: beide relativen Metriken in ``AMPEL_LESER`` (echte
    Konstante, einzige Lesestelle ``app.ampel``)."""
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _briefing(monkeypatch, stage_stats: dict) -> dict[str, str]:
    """Abend-Briefing Alpen-Trekking ueber ``NotificationService`` mit den
    gegebenen Etappen-Kennzahlen; je Kanal der Text (Mail-HTML, Telegram)."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    with freeze_time(JETZT_UTC):
        uid = frisches_profil()
        trip = load_trip(copy.deepcopy(_trip_daten("alpen-trekking")), user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        rc = trip.report_config
        anfrage = TripReportRequest(
            trip=trip, report_type="evening", segment_weather=[_segment()],
            trip_tz=TZ, night_weather=_nacht(), stage_name="E1",
            stage_stats=stage_stats, report_config=rc, display_config=trip.display_config,
            send_email=rc.send_email, send_sms=rc.send_sms,
            send_telegram=rc.send_telegram, send_premium_sms=rc.send_premium_sms,
        )
        ergebnis = NotificationService(user_id=uid).send_trip_report(anfrage)
    assert ergebnis.sent, f"Vorbedingung: Briefing versendet: {ergebnis}"
    mail = mit.sendungen("email")
    assert len(mail) == 1, f"Vorbedingung: genau eine Mail: {mit!r}"
    tg = mit.sendungen("telegram")
    assert tg, f"Vorbedingung: Telegram versendet: {mit!r}"
    return {"html": mail[0]["body"], "telegram": "\n=====\n".join(s["body"] for s in tg)}


def _fz_tg(tg: str) -> str:
    from tests.helpers.telegram_uebersicht import alte_sicht

    # #3712: Block "Auf einen Blick" der ersten Nachricht in Kuerzelform.
    z = [l for l in alte_sicht(tg).splitlines() if l.startswith("FZ ")]
    assert len(z) == 1, f"Vorbedingung: genau eine Telegram-Zeile FZ: {tg!r}"
    return z[0]


def _fz_stufen(html: str) -> set[str]:
    return {stufe for _t, stufe in _spalte(html, FZ_SPALTE).values()}


def test_ac6_briefing_faerbt_nullgradgrenze_nach_bezug_in_telegram_und_mail(monkeypatch):
    _aktiviert(monkeypatch)
    stats = _stage_stats(_etappe(1800, 2400))
    assert stats["max_elevation_m"] == 2400, f"Vorbedingung Kennzahlen: {stats}"

    aus = _briefing(monkeypatch, stats)
    assert _fz_stufen(aus["html"]) == {"orange"}, (
        "Mail-HTML: 0°Line 2300 m bei Bezug 2400 m muss orange sein (Grenze 2400 statt "
        f"relativ 0): {_spalte(aus['html'], FZ_SPALTE)}")
    assert re.fullmatch(r"FZ 2300@\d\d", _fz_tg(aus["telegram"])), (
        f"Telegram: FZ muss hervorgehoben sein (Stundenmarke): {_fz_tg(aus['telegram'])!r}")

    # Gegenprobe: ohne Hoehenangabe in stage_stats bleibt die Metrik ungefaerbt.
    ohne = _briefing(monkeypatch, {})
    assert _fz_stufen(ohne["html"]) == {"ungetoent"}, _spalte(ohne["html"], FZ_SPALTE)
    assert _fz_tg(ohne["telegram"]) == "FZ 2300", _fz_tg(ohne["telegram"])


# ---------------------------------------------------------------------------
# AC-7: Rueckwaertskompatibilitaet der Direktaufrufer
# ---------------------------------------------------------------------------

def _direkt_eingaben():
    """dc, Segmente und Stundenzeilen fuer Direktaufrufe (echter Trip,
    echte Zeilen-Extraktion des Formatters)."""
    from app.ampel import resolve_ampel
    from app.loader import load_trip
    from output.renderers.trip_report import TripReportFormatter
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    trip = load_trip(copy.deepcopy(_trip_daten("alpen-trekking")), user_id=frisches_profil())
    dc = trip.display_config
    seg = _segment()
    tabellen = [TripReportFormatter()._extract_hourly_rows(seg, dc, ampel=resolve_ampel(dc))]
    return dc, [seg], tabellen


def _absolute_ampel(dc) -> dict:
    """Aufgeloeste Abo-Ampel mit von Hand absolut gesetzter Nullgradgrenze
    (Bezug 2400: rot <2100, orange <2400, gelb <2700) -- unabhaengig von den
    neuen Funktionen."""
    from app.ampel import resolve_ampel

    ampel = resolve_ampel(dc)
    ampel["metrics"]["freezing_level"]["lower"] = {"red": 2100, "orange": 2400, "yellow": 2700}
    # #2799 S7b2a: bezugsbereinigte Ampeln tragen den Marker ``bezug_m``; ohne
    # ihn liefert ``schwellen_aus_ampel`` fuer relative Metriken keine Grenzen.
    ampel["bezug_m"] = 2400
    return ampel


def _html(dc, segs, tabellen, **extra) -> str:
    """Ohne ``ampel`` der bisherige Einstieg, mit ``ampel`` der neue."""
    from output.renderers.email.html import render_html, render_html_mit_ampel

    einstieg = render_html_mit_ampel if "ampel" in extra else render_html
    with freeze_time(JETZT_UTC):
        return einstieg(
            segments=segs, seg_tables=tabellen, trip_name="S7b1a", report_type="evening",
            dc=dc, night_rows=[], changes=None, stage_name="E1", stage_stats=None,
            multi_day_trend=None, compact_summary=None, tz=TZ, friendly_keys=set(),
            **extra,
        )


def _telegram(dc, segs, tabellen, **extra) -> str:
    """Ohne ``ampel`` der bisherige Einstieg, mit ``ampel`` der neue."""
    from output.renderers.narrow import (
        render_telegram_bubbles,
        render_telegram_bubbles_mit_ampel,
    )

    einstieg = render_telegram_bubbles_mit_ampel if "ampel" in extra else render_telegram_bubbles
    with freeze_time(JETZT_UTC):
        bubbles = einstieg(
            segments=segs, seg_tables=tabellen, dc=dc, report_type="evening", tz=TZ,
            trip_name="S7b1a", **extra,
        )
    return "\n=====\n".join(b.text for b in bubbles)


def test_ac7_render_html_ohne_ampel_wie_bisher_und_ampel_wirkt(monkeypatch):
    from app.ampel import resolve_ampel

    _aktiviert(monkeypatch)
    dc, segs, tabellen = _direkt_eingaben()
    ohne = _html(dc, segs, tabellen)
    assert _fz_stufen(ohne) == {"ungetoent"}, "Vorbedingung: relativ ist 2300 m gruen"
    assert _html(dc, segs, tabellen, ampel=resolve_ampel(dc)) == ohne, (
        "render_html_mit_ampel(ampel=resolve_ampel(dc)) muss byte-gleich zu render_html sein")
    # ``render_html_mit_ampel`` schluckt Unbekanntes (``**_ignored``): Wirkung pruefen.
    mit = _html(dc, segs, tabellen, ampel=_absolute_ampel(dc))
    assert _fz_stufen(mit) == {"orange"}, (
        "render_html_mit_ampel muss das uebergebene ampel verwenden: "
        f"{_spalte(mit, FZ_SPALTE)}")


def test_ac7_render_telegram_ohne_ampel_wie_bisher_und_ampel_wirkt(monkeypatch):
    from app.ampel import resolve_ampel

    _aktiviert(monkeypatch)
    dc, segs, tabellen = _direkt_eingaben()
    ohne = _telegram(dc, segs, tabellen)
    assert _fz_tg(ohne) == "FZ 2300", "Vorbedingung: relativ ist 2300 m unauffaellig"
    assert _telegram(dc, segs, tabellen, ampel=resolve_ampel(dc)) == ohne, (
        "render_telegram_bubbles_mit_ampel(ampel=resolve_ampel(dc)) muss byte-gleich sein")
    mit = _telegram(dc, segs, tabellen, ampel=_absolute_ampel(dc))
    assert re.fullmatch(r"FZ 2300@\d\d", _fz_tg(mit)), (
        f"render_telegram_bubbles_mit_ampel muss das uebergebene ampel verwenden: {_fz_tg(mit)!r}")
