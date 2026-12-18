"""TDD RED -- #3908: Blitzpotenzial der Ausblickstage im Orte- und Trip-Bericht (alle Kanaele).

Spec: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md (AC-1, AC-2, AC-3, AC-13)

Weg wie im Betrieb:
- Orte: rohes Abo -> `compare_wetter_laden` (Fenster 96 h, Engine) -> Anbieter aus der
  echten Registry, der wie `OpenMeteoProvider._abschliessen` am Ende `enrich_thunder`
  ruft -> echte Gewitterquellen ICON-D2/ICON-EU an lokalen Diensten -> echte Renderer
  (HTML, Klartext, Kompakt, Telegram, SMS, Premium-SMS).
- Trip: Etappenreihe ab +60 h -> `enrich_thunder` -> echter Tagesverdichter ->
  `trend_zeile` (Zeilenbau des Zeitplaners) -> `TripReportFormatter`.
Kein Mock()/patch().

Vertrag fuer Phase 6: keiner ueber `test_3908_anschluss_verlaengerung.py` und
`test_3908_icon_eu_abruf.py` hinaus (gelesen wird nur `ForecastMeta.extension_lpi_hours`).
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from freezegun import freeze_time

from app.config import Location
from app.models import ThunderLevel
from tests.tdd._3908_helfer import (
    BERLIN, GARMISCH, anreichern, dienste, herkunft, je_zelle, naiv, nur_lpi, ziel,
)
from tests.tdd._ausblick_tagesfenster_helfer import (
    JETZT, Wetter, anbieter_einhaengen, ausblick_telegram, darstellungen, ort, vergleich,
    wetterlauf,
)

pytestmark = pytest.mark.timeout(120)

#: Ausblickstage zu JETZT (Di 15.12.2026): Mi, Do, Fr. Tagesfenster 9-16 Uhr Ortszeit
#: (8-15 Uhr UTC), damit kein 3-/6-h-Fenster von ICON-EU ueber eine Tagesgrenze reicht.
TAGE = (date(2026, 12, 16), date(2026, 12, 17), date(2026, 12, 18))
FENSTER_UTC = range(8, 16)
#: Blitzpotenzial je Ausblickstag laut ICON-EU (EU_REST 7,14/23,81/86,16):
#: leicht, mittel, hoch.
LPI_JE_TAG = {TAGE[0]: 10.0, TAGE[1]: 30.0, TAGE[2]: 100.0}
STUFE_JE_TAG = (ThunderLevel.LOW, ThunderLevel.MED, ThunderLevel.HIGH)
#: Texte, die auf eine ausgewichene Quelle oder eine Datenluecke hinweisen.
HINWEISE = ("Gewitterdaten", "Ersatzquelle", "Thunderstorm data", "backup source",
            "DWD", "ICON", "Einschätzung nur", "Einschaetzung nur")


class WetterMitGewitter(Wetter):
    """Feste Grundvorhersage wie Open-Meteo; danach der gemeinsame Gewitter-Anschluss,
    genau wie `OpenMeteoProvider._abschliessen` ihn ruft."""

    def fetch_forecast(self, location, start=None, end=None,
                       enrich_ensemble=True, enrich_snow=True):
        reihe = super().fetch_forecast(location, start, end, enrich_ensemble, enrich_snow)
        return anreichern(reihe, location)


def _ort(o) -> Location:
    return Location(latitude=o.lat, longitude=o.lon, name=o.name)


def _lpi_je_tag(abruf):
    return LPI_JE_TAG.get(ziel(abruf).date(), 0.0)


def _orte_lauf(monkeypatch, orte, *, eu, nutzer=None):
    """Render-Kontext eines Orts-Vergleichs; ICON-D2 meldet in den ersten 24 h kein
    Blitzpotenzial (0,0), ICON-EU antwortet nach `eu`."""
    locs = [_ort(o) for o in orte]
    anbieter_einhaengen(monkeypatch, WetterMitGewitter())
    with dienste(monkeypatch, de=0.0, eu=eu, de_orte=locs, eu_orte=locs):
        return wetterlauf(vergleich(9, 16), orte=orte, nutzer=nutzer)


def _stufen_je_tag(ort_ergebnis) -> list:
    """Hoechste Gewitterstufe je Ausblickstag im Tagesfenster (aus der Reihe)."""
    from output.metric_format import thunder_ordinal

    tage = []
    for tag in TAGE:
        stufen = [dp.thunder_level for dp in ort_ergebnis.outlook_hourly_data
                  if naiv(dp.ts).date() == tag and naiv(dp.ts).hour in FENSTER_UTC
                  and dp.thunder_level is not None]
        tage.append(max(stufen, key=thunder_ordinal) if stufen else None)
    return tage


def _kanaele_orte(kontext) -> dict[str, str]:
    from services.compare_briefing_aufbau import (
        compare_kanaltexte_rendern, compare_premium_sms_rendern,
    )

    texte = darstellungen(kontext)
    with freeze_time(JETZT):
        sms, _telegram = compare_kanaltexte_rendern(kontext)
        texte["sms"] = sms
        texte["premium_sms"] = compare_premium_sms_rendern(kontext, sms)
    return texte


# ---------------------------------------------------------------------------
# AC-1: Orte-Mail, alle drei Ausblickstage
# ---------------------------------------------------------------------------

def test_ac1_orte_ausblick_zeigt_blitzpotenzial_an_allen_drei_tagen(monkeypatch):
    """AC-1: GIVEN ein Orts-Vergleich mit Nordheim (Deutschland, ICON-D2 nur 24 h) und
    ICON-EU-Blitzpotenzial leicht/mittel/hoch an den drei Ausblickstagen / WHEN die
    Orte-Mail gebaut wird / THEN traegt jeder Ausblickstag die Stufe aus ICON-EU, und
    die Gewitterzeile des Ausblicks zeigt an allen drei Tagen eine Angabe, auch Tag 2 und 3.
    RED heute: alle drei Tage „–“ (kein Blitzpotenzial hinter +24 h)."""
    kontext = _orte_lauf(monkeypatch, [ort()], eu=nur_lpi(_lpi_je_tag))
    nordheim = kontext["result"].locations[0]
    tage, werte = ausblick_telegram(kontext)

    assert tage == ["Mi", "Do", "Fr"], "Vorbedingung: drei Ausblickstage"
    assert _stufen_je_tag(nordheim) == list(STUFE_JE_TAG)
    gewitter = werte["Gewitter"]
    assert "–" not in gewitter, f"Ausblickstag ohne Blitzpotenzial: {gewitter}"
    assert all(wort in zelle for wort, zelle in zip(("leicht", "mittel", "hoch"), gewitter)), (
        f"leicht/mittel/hoch nicht an den richtigen Tagen: {gewitter}")
    klartext = [z for z in darstellungen(kontext)["klartext"].splitlines()
                if z[:2] in ("Mi", "Do", "Fr") and "Thdr" in z]
    assert len(klartext) == 3 and not any("⚡–" in z for z in klartext), klartext


# ---------------------------------------------------------------------------
# AC-2: Trip-Etappe ab +60 h, Ausblick des Tages
# ---------------------------------------------------------------------------

TRIP_TAG = date(2026, 10, 29)


def _trip_etappe(monkeypatch, jetzt: str, *, de: float, eu: float):
    """Etappe 29.10.2026 6-16 Uhr UTC in Berlin, angereichert bei Uhr `jetzt`."""
    from tests.helpers.gewitterquellen import KEIN_AUSFALL, trip_reihe

    with freeze_time(jetzt, tick=True):
        reihe = trip_reihe({}, KEIN_AUSFALL, bis=16)
        with dienste(monkeypatch, de=de, eu=nur_lpi(lambda _a: eu),
                     de_orte=[BERLIN], eu_orte=[BERLIN]):
            anreichern(reihe, BERLIN)
    return reihe


def _trip_ausblick(reihe) -> tuple[dict, str]:
    """(Ausblickzeile, Klartext-Zeile des Tages) ueber den Zeilenbau des Zeitplaners."""
    from app.metric_catalog import build_default_display_config
    from app.models import GPXPoint, SegmentWeatherData, TripSegment
    from app.trip import Stage, Trip, Waypoint
    from output.renderers.trip_report import TripReportFormatter
    from services.report_config_resolver import resolve_report_render_options
    from services.trip_report_scheduler import trend_zeile
    from services.weather_metrics import WeatherMetricsService, aggregate_stage
    from tests.helpers.briefing_html_sprache_fixture import FESTE_RENDER_UHR, TZ, _segment

    punkt = GPXPoint(lat=BERLIN.latitude, lon=BERLIN.longitude, elevation_m=40.0)
    seg = TripSegment(
        segment_id=1, start_point=punkt, end_point=punkt,
        start_time=datetime(2026, 10, 29, 6, tzinfo=timezone.utc),
        end_time=datetime(2026, 10, 29, 16, tzinfo=timezone.utc),
        duration_hours=10.0, distance_km=20.0, ascent_m=100.0, descent_m=100.0)
    swd = SegmentWeatherData(
        segment=seg, timeseries=reihe,
        aggregated=WeatherMetricsService().compute_basis_metrics(reihe, tz=TZ),
        fetched_at=datetime(2026, 10, 26, 18, tzinfo=timezone.utc), provider="openmeteo")
    dc = build_default_display_config()
    trip = Trip(id="t3908", name="Testtrip", display_config=dc, stages=[Stage(
        id="S2", name="Etappe 2", date=TRIP_TAG, waypoints=[Waypoint(
            id="W1", name="P", lat=BERLIN.latitude, lon=BERLIN.longitude, elevation_m=40)])])
    zeile = trend_zeile(trip, aggregate_stage([swd]), [swd], "Do", TZ, report_type="evening")
    zeile.update(date=TRIP_TAG, name="Etappe 2")
    optionen = resolve_report_render_options(None, dc, "evening")
    with freeze_time(FESTE_RENDER_UHR):
        bericht = TripReportFormatter().format_email(
            [_segment()], "Testtrip", "evening", display_config=dc, stage_name="Etappe 1",
            tz=TZ, render_options=optionen, lang="de", multi_day_trend=[zeile])
    zeilen = [z for z in bericht.email_plain.splitlines()
              if z.startswith("Do ") and "Etappe 2" in z]
    assert len(zeilen) == 1, f"Vorbedingung: genau eine Ausblickzeile: {zeilen}"
    return zeile, zeilen[0]


def _gewitterzelle(zeile: str) -> str:
    return next(t for t in zeile.split("  ") if t.strip().startswith("Thdr"))


def test_ac2_trip_etappe_ab_plus_60h_im_ausblick(monkeypatch):
    """AC-2: GIVEN eine Trip-Etappe am 29.10., die 60 h nach dem Briefing (26.10. 18 UTC)
    beginnt; ICON-D2 reicht dort nicht hin, ICON-EU meldet 30 J/kg (EU_REST „mittel“) /
    WHEN das Briefing mit dem Ausblick gebaut wird / THEN traegt jede Stunde der Etappe
    Blitzpotenzial, die Ausblickzeile des Tages steht auf „mittel“ und zeigt dieselbe
    Gewitterangabe wie eine Etappe, deren „mittel“ die Primaerquelle liefert.
    RED heute: alle Stunden ohne Blitzpotenzial, Ausblick „–“."""
    from output.metric_format import thunder_label_value

    reihe = _trip_etappe(monkeypatch, "2026-10-26T18:00:00+00:00", de=60.0, eu=30.0)
    assert all(dp.lightning_potential_max_lpi_jkg is None for dp in reihe.data), (
        "Vorbedingung: ICON-D2 liefert fuer +60 h nichts")
    assert [dp.lightning_potential_lpi_jkg for dp in reihe.data] == [30.0] * len(reihe.data)
    assert herkunft(reihe) == {naiv(dp.ts) for dp in reihe.data}
    zeile, text = _trip_ausblick(reihe)
    assert zeile["thunder"] == "MED"
    assert {h.value for h in zeile["hourly_thunder"]} == {
        float(thunder_label_value(ThunderLevel.MED))}

    # Referenz: dieselbe Etappe, deren „mittel“ ICON-D2 selbst liefert (40 J/kg,
    # DE_ALPEN 1/30/50), Briefing am Morgen der Etappe.
    referenz = _trip_etappe(monkeypatch, "2026-10-29T03:20:00+00:00", de=40.0, eu=0.0)
    assert {dp.thunder_level for dp in referenz.data} == {ThunderLevel.MED}, "Referenz"
    assert _gewitterzelle(text) == _gewitterzelle(_trip_ausblick(referenz)[1])
    assert "⚡–" not in _gewitterzelle(text)


# ---------------------------------------------------------------------------
# AC-3: kein Hinweis in keinem Kanal
# ---------------------------------------------------------------------------

def test_ac3_orte_kein_hinweis_in_allen_kanaelen(monkeypatch):
    """AC-3: GIVEN eine Verlaengerung aus ICON-EU hat stattgefunden (Orte, Nordheim) /
    WHEN HTML-, Klartext-, Kompakt-Mail, Telegram, SMS und Premium-SMS gebaut werden /
    THEN steht in keinem ein Ersatzquellen- oder Lueckenhinweis und kein Modellname.
    RED heute: es findet keine Verlaengerung statt (`extension_lpi_hours` fehlt)."""
    kontext = _orte_lauf(monkeypatch, [ort()], eu=nur_lpi(lambda _a: 30.0))
    meta = kontext["result"].locations[0].forecast_meta
    assert meta.extension_lpi_hours, "Vorbedingung: verlaengert wurde"
    assert (meta.fallback_model, meta.fallback_reason, meta.thunder_unavailable) == (
        None, None, False)
    texte = _kanaele_orte(kontext)
    treffer = {name: [h for h in HINWEISE if h in text] for name, text in texte.items()}
    assert treffer == {name: [] for name in texte}, treffer
    assert all("?" not in z for z in ausblick_telegram(kontext)[1]["Gewitter"])


def test_ac3_trip_kein_hinweis_in_allen_kanaelen(monkeypatch):
    """AC-3: GIVEN eine Trip-Etappe, deren Blitzpotenzial ganz aus der Verlaengerung
    stammt / WHEN HTML-, Klartext-, Kompakt-Mail, Telegram, SMS, Premium-SMS und
    Telegram-Kurzform gebaut werden / THEN steht in keinem ein Ersatzquellen- oder
    Lueckenhinweis und kein Modellname.
    RED heute: es findet keine Verlaengerung statt (Vorbedingung)."""
    from tests.helpers.gewitterquellen import trip_formate

    reihe = _trip_etappe(monkeypatch, "2026-10-26T18:00:00+00:00", de=60.0, eu=30.0)
    assert herkunft(reihe), "Vorbedingung: verlaengert wurde"
    assert (reihe.meta.fallback_model, reihe.meta.thunder_unavailable) == (None, False)
    formate = trip_formate(reihe=reihe, ankunft_utc=16)
    texte = {name: ("\n".join(wert) if isinstance(wert, list) else wert or "")
             for name, wert in formate.items()}
    treffer = {name: [h for h in HINWEISE if h in text] for name, text in texte.items()}
    assert treffer == {name: [] for name in texte}, treffer


# ---------------------------------------------------------------------------
# AC-13: zwei Nutzer, keine Vermischung
# ---------------------------------------------------------------------------

def test_ac13_zwei_nutzer_je_eigenes_blitzpotenzial(monkeypatch):
    """AC-13: GIVEN Nutzer A mit einem Orts-Vergleich in Berlin und Nutzer B mit einem in
    Garmisch; ICON-EU meldet in Berlin 30 J/kg („mittel“), in Garmisch 100 J/kg („hoch“)
    / WHEN beide Berichte gebaut werden (je eigene `user_id`, nie "default") / THEN zeigt
    jeder Bericht nur das Blitzpotenzial seines eigenen Orts.
    RED heute: beide Berichte ohne Blitzpotenzial an den Ausblickstagen."""
    berlin = ort("ort-berlin", "Berlin", BERLIN.latitude, BERLIN.longitude)
    garmisch = ort("ort-garmisch", "Garmisch", GARMISCH.latitude, GARMISCH.longitude)

    def eu(abruf, gitter):
        if abruf.param != "lpi_con_max":
            from _dwd_neue_ablage import konstante_datei
            return konstante_datei(gitter, 0.0)
        return je_zelle(gitter, lambda lat, _lon: 30.0 if lat > 50.0 else 100.0)

    a = _orte_lauf(monkeypatch, [berlin], eu=eu, nutzer="nutzer-a-3908")
    b = _orte_lauf(monkeypatch, [garmisch], eu=eu, nutzer="nutzer-b-3908")

    assert [o.location.name for o in a["result"].locations] == ["Berlin"]
    assert [o.location.name for o in b["result"].locations] == ["Garmisch"]
    assert _stufen_je_tag(a["result"].locations[0]) == [ThunderLevel.MED] * 3
    assert _stufen_je_tag(b["result"].locations[0]) == [ThunderLevel.HIGH] * 3
    gew_a, gew_b = (ausblick_telegram(k)[1]["Gewitter"] for k in (a, b))
    assert len(set(gew_a)) == len(set(gew_b)) == 1 and gew_a != gew_b, (gew_a, gew_b)
    for kontext, fremd in ((a, "Garmisch"), (b, "Berlin")):
        texte = darstellungen(kontext)
        assert not any(fremd in t for t in texte.values()), f"{fremd} im fremden Bericht"
