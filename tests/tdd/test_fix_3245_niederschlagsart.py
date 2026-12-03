"""TDD RED — Bugfix #3245: Niederschlagsart aus dem Wettercode der Vorhersage.

SPEC: docs/specs/modules/fix_3245_niederschlagsart.md (AC-1 bis AC-8)

RED-Ursache (heute): ``OpenMeteoProvider._parse_response`` setzt
``precip_type=None`` fest fuer jeden Datenpunkt -- jede Stunde traegt "keine
Art", in jedem Kanal steht "–" (Mail) bzw. fehlt ``PT:R`` (SMS), auch bei
Regen. ``_derive_thunder_fields`` (Fallback-Pfad) kennt die Art ebenfalls
nicht, und die Etappen-Aggregation ``aggregate_stage`` rangiert
``FREEZING_RAIN`` nicht (faellt per ``.get(v, 0)`` auf Rang von RAIN).

Kern-Schicht, deterministisch: kein Netz (lokaler HTTP-Server liefert eine
Open-Meteo-foermige Antwort an den ECHTEN Provider-Pfad ``fetch_forecast``),
keine Mocks/patch()/MagicMock. Muster: ``tests/tdd/test_hail_flag_wmo_signal.py``.
"""
from __future__ import annotations

import json
import re
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from app.config import Location  # noqa: E402
from app.models import (  # noqa: E402
    ForecastDataPoint, ForecastMeta, GPXPoint, MetricConfig, NormalizedTimeseries,
    PrecipType, Provider, SegmentWeatherData, SegmentWeatherSummary, ThunderLevel,
    TripSegment, UnifiedWeatherDisplayConfig,
)
from providers import openmeteo as om  # noqa: E402

_ORT = Location(latitude=42.22, longitude=9.07, name="GR20 Petra Piana")
UTC = ZoneInfo("UTC")
NO_VALUE = "–"
WORDS = {
    "de": {PrecipType.RAIN: "Regen", PrecipType.SNOW: "Schnee",
           PrecipType.FREEZING_RAIN: "Eisregen"},
    "en": {PrecipType.RAIN: "Rain", PrecipType.SNOW: "Snow",
           PrecipType.FREEZING_RAIN: "Freezing rain"},
}
SMS_CODE = {PrecipType.RAIN: "R", PrecipType.SNOW: "S", PrecipType.FREEZING_RAIN: "G"}


# ---------------------------------------------------------------------------
# Lokaler Wetter-Server: je Test eine eigene Stundenreihe (Code, Menge)
# ---------------------------------------------------------------------------

def _basis() -> datetime:
    return (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None)


def _antwort(stunden: list[tuple[object, object]], *, mit_code: bool = True) -> dict:
    """Open-Meteo-Antwort; ``stunden`` = Liste (weather_code, precipitation)."""
    base = _basis()
    n = len(stunden)
    hourly = {
        "time": [(base + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(n)],
        "temperature_2m": [4.0] * n,
        "wind_speed_10m": [5.0] * n,
        "wind_direction_10m": [180] * n,
        "wind_gusts_10m": [12.0] * n,
        "precipitation": [mm for _c, mm in stunden],
        "cape": [0.0] * n,
        "is_day": [1] * n,
        "precipitation_probability": [80] * n,
    }
    if mit_code:
        hourly["weather_code"] = [c for c, _mm in stunden]
    return {
        "latitude": 42.22, "longitude": 9.07, "generationtime_ms": 0.1,
        "utc_offset_seconds": 0, "timezone": "GMT",
        "hourly_units": {"temperature_2m": "°C"}, "hourly": hourly,
    }


@pytest.fixture
def wetter_server(monkeypatch):
    """Liefert eine Funktion ``serve(antwort) -> NormalizedTimeseries`` --
    startet den lokalen Server mit genau dieser Antwort und ruft den echten
    ``fetch_forecast``-Weg auf."""
    server = []

    def serve(antwort: dict):
        body = json.dumps(antwort).encode("utf-8")

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        server.append(srv)
        host, port = srv.server_address
        monkeypatch.setattr(om, "BASE_HOST", f"http://{host}:{port}", raising=True)
        monkeypatch.setattr(om, "ENSEMBLE_BASE_HOST", f"http://{host}:{port}", raising=True)
        reihe = om.OpenMeteoProvider().fetch_forecast(_ORT, enrich_ensemble=False)
        assert reihe.data, "Vorhersage ist leer"
        return reihe

    yield serve
    for srv in server:
        srv.shutdown()


def _nach_code(reihe) -> dict:
    """wmo_code -> Liste der precip_type-Werte der Stunden mit diesem Code."""
    out: dict = {}
    for dp in reihe.data:
        out.setdefault(dp.wmo_code, []).append(dp.precip_type)
    return out


# ---------------------------------------------------------------------------
# AC-1 — Regen, Schnee, gefrierender Regen je Stunde
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("code,erwartet", [
    (51, PrecipType.RAIN), (55, PrecipType.RAIN), (61, PrecipType.RAIN),
    (65, PrecipType.RAIN), (80, PrecipType.RAIN), (82, PrecipType.RAIN),
    (53, PrecipType.RAIN), (63, PrecipType.RAIN), (81, PrecipType.RAIN),
    (56, PrecipType.FREEZING_RAIN), (57, PrecipType.FREEZING_RAIN),
    (66, PrecipType.FREEZING_RAIN), (67, PrecipType.FREEZING_RAIN),
    (71, PrecipType.SNOW), (73, PrecipType.SNOW), (75, PrecipType.SNOW),
    (77, PrecipType.SNOW), (85, PrecipType.SNOW), (86, PrecipType.SNOW),
])
def test_ac1_wettercode_ergibt_niederschlagsart(wetter_server, code, erwartet):
    """AC-1: ueber den regulaeren ``fetch_forecast``-Weg traegt jede nasse
    Stunde die Art aus dem Wettercode; die trockene Vergleichsstunde (Code 1)
    bleibt leer (Gegenprobe: nicht jede Stunde wird pauschal befuellt)."""
    reihe = wetter_server(_antwort([(1, 0.0), (code, 1.2), (1, 0.0)]))
    je_code = _nach_code(reihe)
    assert je_code.get(code), f"Vorbedingung: keine Stunde mit Code {code}"
    assert all(v == erwartet for v in je_code[code]), (
        f"Code {code} muss {erwartet!r} ergeben, bekam {je_code[code]!r}")
    assert all(v is None for v in je_code[1]), je_code[1]


def test_ac1_drei_arten_in_einer_reihe(wetter_server):
    """AC-1 (Beispiel der Spec): Codes 61, 73, 66 in einer Antwort."""
    reihe = wetter_server(_antwort([(61, 0.8), (73, 1.5), (66, 0.4)]))
    assert [dp.precip_type for dp in reihe.data] == [
        PrecipType.RAIN, PrecipType.SNOW, PrecipType.FREEZING_RAIN]


# ---------------------------------------------------------------------------
# AC-2 — trockene Stunden bleiben leer, nie "Regen" bei 0 mm
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("code", [0, 1, 2, 3, 45, 48])
def test_ac2_trockener_code_ist_leer(wetter_server, code):
    reihe = wetter_server(_antwort([(code, 0.0), (61, 1.0)]))
    assert reihe.data[0].precip_type is None, reihe.data[0].precip_type
    # Gegenprobe: die nasse Stunde derselben Reihe ist befuellt.
    assert reihe.data[1].precip_type == PrecipType.RAIN


def test_ac2_nasser_code_bei_null_mm_ist_leer(wetter_server):
    reihe = wetter_server(_antwort([(61, 0.0), (71, 0.0), (61, 0.5)]))
    assert reihe.data[0].precip_type is None, "Regen bei 0,0 mm"
    assert reihe.data[1].precip_type is None, "Schnee bei 0,0 mm"
    assert reihe.data[2].precip_type == PrecipType.RAIN


def test_ac2_unbekannte_menge_entscheidet_der_code(wetter_server):
    reihe = wetter_server(_antwort([(61, None), (1, None)]))
    assert reihe.data[0].precip_1h_mm is None, "Vorbedingung: Menge unbekannt"
    assert reihe.data[0].precip_type == PrecipType.RAIN
    assert reihe.data[1].precip_type is None


# ---------------------------------------------------------------------------
# AC-3 — Gewitter mit Niederschlag ist Regen
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("code", [95, 96, 99])
def test_ac3_gewitter_ist_regen(wetter_server, code):
    reihe = wetter_server(_antwort([(code, 2.0)]))
    assert reihe.data[0].precip_type == PrecipType.RAIN, reihe.data[0].precip_type


# ---------------------------------------------------------------------------
# AC-4 — fehlender Wettercode: leer, kein Fehler
# ---------------------------------------------------------------------------

def test_ac4_fehlender_code_je_stunde_ist_leer(wetter_server):
    reihe = wetter_server(_antwort([(None, 1.0), (61, 1.0)]))
    assert reihe.data[0].wmo_code is None
    assert reihe.data[0].precip_type is None
    assert reihe.data[1].precip_type == PrecipType.RAIN


def test_ac4_antwort_ganz_ohne_wettercode_bricht_nicht_ab(wetter_server):
    reihe = wetter_server(_antwort([(None, 1.0), (None, 0.0)], mit_code=False))
    assert all(dp.precip_type is None for dp in reihe.data)


# ---------------------------------------------------------------------------
# AC-5 — Ersatzmodell fuellt die Luecke (Fill-only)
# ---------------------------------------------------------------------------

def _meta(model: str) -> ForecastMeta:
    return ForecastMeta(provider=Provider.OPENMETEO, model=model,
                        run=datetime(2026, 2, 16, tzinfo=timezone.utc),
                        grid_res_km=1.3, interp="grid_point")


def _fdp(hour: int, *, wmo_code=None, precip_type=None, mm=1.0) -> ForecastDataPoint:
    return ForecastDataPoint(
        ts=datetime(2026, 2, 17, hour, tzinfo=timezone.utc), t2m_c=-2.0,
        precip_1h_mm=mm, wmo_code=wmo_code, precip_type=precip_type)


def test_ac5_ersatzmodell_fuellt_art_ohne_vorhandenes_zu_ueberschreiben():
    """AC-5: derselbe Merge-Aufruf, den ``fetch_forecast`` bei einer
    Metrik-Luecke produktiv ausfuehrt (``_merge_fallback``). Hauptmodell ohne
    Wettercode, Ersatzmodell liefert 71 -> SNOW. Ein bereits gesetzter Wert
    (RAIN, z. B. aus anderer Quelle) bleibt trotz abweichendem Code."""
    primary = NormalizedTimeseries(meta=_meta("meteofrance_arome"), data=[
        _fdp(8), _fdp(9, precip_type=PrecipType.RAIN)])
    fallback = NormalizedTimeseries(meta=_meta("icon_eu"), data=[
        _fdp(8, wmo_code=71), _fdp(9, wmo_code=71)])

    filled = om.OpenMeteoProvider()._merge_fallback(primary, fallback, ["weather_code"])

    assert "weather_code" in filled
    assert primary.data[0].wmo_code == 71
    assert primary.data[0].precip_type == PrecipType.SNOW, primary.data[0].precip_type
    assert primary.data[1].precip_type == PrecipType.RAIN, "vorhandener Wert ueberschrieben"


def test_ac5_ersatzmodell_trockene_stunde_bleibt_leer():
    primary = NormalizedTimeseries(meta=_meta("meteofrance_arome"),
                                   data=[_fdp(8, mm=0.0), _fdp(9, mm=0.6)])
    fallback = NormalizedTimeseries(meta=_meta("icon_eu"),
                                    data=[_fdp(8, wmo_code=61), _fdp(9, wmo_code=61)])
    om.OpenMeteoProvider()._merge_fallback(primary, fallback, ["weather_code"])
    assert primary.data[0].precip_type is None
    assert primary.data[1].precip_type == PrecipType.RAIN


# ---------------------------------------------------------------------------
# AC-7 — Tageswert: Gleichstand Regen/gefrierender Regen -> gefrierender Regen
# ---------------------------------------------------------------------------

def test_ac7_tageswert_gleichstand_gewinnt_eisregen(wetter_server):
    from services.weather_metrics import WeatherMetricsService

    reihe = wetter_server(_antwort([(61, 1.0), (61, 1.0), (66, 0.5), (66, 0.5)]))
    # Tageswert entsteht im Produktivpfad compute_extended_metrics (Trip), nicht in compute_basis_metrics
    svc = WeatherMetricsService()
    summary = svc.compute_extended_metrics(reihe, svc.compute_basis_metrics(reihe, tz=None))
    assert summary.precip_type_dominant == PrecipType.FREEZING_RAIN, (
        summary.precip_type_dominant)


def test_ac7_tageswert_klare_mehrheit_regen_bleibt_regen(wetter_server):
    from services.weather_metrics import WeatherMetricsService

    reihe = wetter_server(_antwort([(61, 1.0), (61, 1.0), (61, 1.0), (66, 0.5)]))
    # Tageswert entsteht im Produktivpfad compute_extended_metrics (Trip), nicht in compute_basis_metrics
    svc = WeatherMetricsService()
    summary = svc.compute_extended_metrics(reihe, svc.compute_basis_metrics(reihe, tz=None))
    assert summary.precip_type_dominant == PrecipType.RAIN, summary.precip_type_dominant


@pytest.mark.parametrize("reihenfolge", [
    (PrecipType.RAIN, PrecipType.FREEZING_RAIN),
    (PrecipType.FREEZING_RAIN, PrecipType.RAIN),
], ids=["regen-zuerst", "eisregen-zuerst"])
def test_ac7_etappenwert_ueber_segmente_eisregen_schlaegt_regen(reihenfolge):
    """AC-7 (Etappe): ``aggregate_stage`` fasst die Segment-Tageswerte per
    Rangtabelle zusammen. Gefrierender Regen muss dort als schlimmste Art
    gelten -- heute fehlt er in der Tabelle und verliert gegen ein
    vorangehendes Regen-Segment."""
    from services.weather_metrics import aggregate_stage

    segs = []
    for i, art in enumerate(reihenfolge):
        s = _seg_mit([_fdp(8 + i)], seg_id=i + 1)
        s.aggregated = SegmentWeatherSummary(
            temp_min_c=1.0, temp_max_c=3.0, precip_type_dominant=art,
            aggregation_config={"precip_type_dominant": "max"})
        segs.append(s)
    assert aggregate_stage(segs).precip_type_dominant == PrecipType.FREEZING_RAIN


# ---------------------------------------------------------------------------
# AC-8 — aus der Vorhersagequelle entsteht nie Schneeregen
# ---------------------------------------------------------------------------

def test_ac8_regen_und_schnee_ergeben_nie_mixed(wetter_server):
    reihe = wetter_server(_antwort([(61, 1.0), (71, 1.0), (63, 1.0), (73, 1.0),
                                    (56, 0.4), (85, 0.6)]))
    arten = [dp.precip_type for dp in reihe.data]
    assert PrecipType.MIXED not in arten, arten
    assert arten == [PrecipType.RAIN, PrecipType.SNOW, PrecipType.RAIN,
                     PrecipType.SNOW, PrecipType.FREEZING_RAIN, PrecipType.SNOW]


# ---------------------------------------------------------------------------
# AC-6 — alle vier Kanaele, Trip und Orte, Werte aus dem Provider-Abruf
# ---------------------------------------------------------------------------

def _seg_mit(data: list[ForecastDataPoint], *, seg_id=1) -> SegmentWeatherData:
    start = data[0].ts
    seg = TripSegment(
        segment_id=seg_id,
        start_point=GPXPoint(lat=42.20, lon=9.05, elevation_m=400.0),
        end_point=GPXPoint(lat=42.25, lon=9.09, elevation_m=1200.0),
        start_time=start, end_time=data[-1].ts + timedelta(hours=1),
        duration_hours=float(len(data)), distance_km=8.0, ascent_m=800.0, descent_m=0.0,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=NormalizedTimeseries(meta=_meta("arome_france"), data=data),
        aggregated=SegmentWeatherSummary(temp_min_c=1.0, temp_max_c=3.0,
                                         precip_sum_mm=1.5,
                                         thunder_level_max=ThunderLevel.NONE),
        fetched_at=start, provider="openmeteo",
    )


def _tag_mit(wetter_server, code: int):
    """Abgerufener Tag 08-15 Uhr UTC: Nacht trocken, Tagesstunden ``code``."""
    stunden = [(1, 0.0)] * 8 + [(code, 1.2)] * 8 + [(1, 0.0)] * 8
    return wetter_server(_antwort(stunden))


def _stunde(dp: ForecastDataPoint) -> int:
    """UTC-Stunde; der Provider liefert bei ``timezone=GMT`` naive UTC-Zeiten."""
    ts = dp.ts if dp.ts.tzinfo is None else dp.ts.astimezone(timezone.utc)
    return ts.hour


def _tagesfenster(reihe) -> list[ForecastDataPoint]:
    """Stunden 08-15 UTC, als zeitzonenbewusste Datenpunkte (Renderer-Vertrag)."""
    out = []
    for dp in reihe.data:
        if 8 <= _stunde(dp) < 16:
            if dp.ts.tzinfo is None:
                dp.ts = dp.ts.replace(tzinfo=timezone.utc)
            out.append(dp)
    return out


ARTEN = [(61, PrecipType.RAIN), (73, PrecipType.SNOW), (66, PrecipType.FREEZING_RAIN)]


@pytest.mark.parametrize("code,art", ARTEN)
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_trip_mail_zeigt_wort(wetter_server, code, art, lang):
    from app.metric_catalog import build_default_display_config
    from output.renderers.email import render_email
    from output.renderers.email.helpers import dp_to_row
    from output.tokens.dto import TokenLine

    punkte = _tagesfenster(_tag_mit(wetter_server, code))
    dc = build_default_display_config()
    for mc in dc.metrics:
        mc.enabled = mc.metric_id in {"temperature", "precip_type"}
    rows = [dp_to_row(dp, dc, tz=UTC) for dp in punkte]
    tl = TokenLine(trip_name="Fix 3245", report_type="evening", stage_name="Etappe 1")
    html, plain = render_email(
        tl, segments=[_seg_mit(punkte)], seg_tables=[rows], display_config=dc,
        tz=UTC, friendly_keys=set(), email_format="full", lang=lang,
    )
    # Stundentabelle: jede Zeile traegt das Wort, keine Zeile den Platzhalter.
    m = re.search(r'<table[^>]*data-table="resp"[^>]*>.*?</table>', html, re.S)
    assert m, "Stundentabelle fehlt in der Trip-Mail"
    zellen = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(
        r'<td[^>]*data-label="[^"]*"[^>]*>(.*?)</td>', m.group(0), re.S)]
    assert zellen.count(WORDS[lang][art]) == len(punkte), zellen
    zeilen = [z for z in plain.splitlines() if re.match(r"\s+\d\d\s", z)]
    assert zeilen, plain
    for z in zeilen:
        assert z.rstrip().endswith(WORDS[lang][art]), (z, plain)


@pytest.mark.parametrize("code,art", ARTEN)
def test_ac6_trip_sms_und_premium_zeigen_kuerzel(wetter_server, code, art):
    """SMS und Premium-SMS teilen denselben ``sms_text`` (ADR-0095,
    ``output/channels/premium_sms.py``) -- ein Renderer, beide Kanaele."""
    from output.renderers.sms_trip import SMSTripFormatter
    from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

    punkte = _tagesfenster(_tag_mit(wetter_server, code))
    text = SMSTripFormatter().format_sms(
        [_seg_mit(punkte)], stage_name="E1", report_type="evening",
        tz=UTC, ampel=AMPEL_ALLGEMEIN,
    )
    assert f"PT:{SMS_CODE[art]}" in text.split(), text


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_trip_telegram_zeigt_wort(wetter_server, lang):
    from output.renderers.narrow import render_telegram_bubbles
    from tests.helpers import telegram_briefing_fixture as fx

    reihe = _tag_mit(wetter_server, 61)
    art_je_stunde = {_stunde(dp): dp.precip_type for dp in reihe.data}
    metric_ids = [*fx.METRIC_IDS, "precip_type"]
    dc = UnifiedWeatherDisplayConfig(
        trip_id="fix-3245",
        metrics=[MetricConfig(metric_id=m, enabled=True, bucket="primary", order=i)
                 for i, m in enumerate(metric_ids)],
        updated_at=fx.START,
    )
    segments = [fx._segment(1, (0.0, 8.4), (8, 12), []),
                fx._segment("Ziel", (8.4, 14.2), (12, 16), [])]
    # Golden-Zeitreihe des Fixtures, Niederschlagsart je Stunde aus dem
    # echten Provider-Abruf (Stunde fuer Stunde uebertragen).
    for seg in segments:
        for dp in seg.timeseries.data:
            dp.precip_type = art_je_stunde.get(dp.ts.astimezone(fx.TZ).hour)
    tables = [fx._rows(range(8, 13)), fx._rows(range(12, 17))]
    for table in tables:
        for row in table:
            row["precip_type"] = art_je_stunde.get(int(row["time"]))
    bubbles = render_telegram_bubbles(
        segments=segments, seg_tables=tables, dc=dc, report_type="morning",
        tz=fx.TZ, trip_name=fx.TRIP_NAME, lang=lang,
    )
    text = "\n".join(b.text for b in bubbles)
    assert WORDS[lang][PrecipType.RAIN] in text, text
    assert f"PT {NO_VALUE}" not in text.splitlines(), text


def _orte_kontext(reihe, lang_metrics: list[str]):
    from app.ampel import profile_for_template, template_id_for
    from app.user import ComparisonResult, LocationResult, SavedLocation
    from services.report_config_resolver import resolve_compare_render_options

    ort = SavedLocation(id="o1", name="Petra Piana", lat=42.22, lon=9.07,
                        elevation_m=1800, timezone="UTC")
    temps = [dp.t2m_c for dp in reihe.data]
    loc = LocationResult(location=ort, hourly_data=list(reihe.data),
                         temp_max=max(temps), temp_min=min(temps))
    result = ComparisonResult(locations=[loc], time_window=(8, 16),
                              target_date=reihe.data[0].ts.date(),
                              created_at=datetime.now())
    preset = {"id": "p3245", "name": "Test", "location_ids": ["o1"],
              "display_config": {"active_metrics": lang_metrics}}
    return {"preset": preset, "result": result,
            "profile": profile_for_template(template_id_for(preset)),
            "opts": resolve_compare_render_options(preset),
            "name": "Test", "target_date": result.target_date}, loc


@pytest.mark.parametrize("code,art", ARTEN)
def test_ac6_orte_sms_zeigt_kuerzel(wetter_server, code, art):
    from services import compare_briefing_aufbau as aufbau

    kontext, _loc = _orte_kontext(_tag_mit(wetter_server, code),
                                  ["temp_max_c", "precip_type_dominant"])
    sms, telegram = aufbau.compare_kanaltexte_rendern(kontext, lang="de")
    assert f"PT:{SMS_CODE[art]}" in sms.split(), sms
    # Orte-Telegram (Stil Standard): Wort statt "ohne Wert".
    from tests.helpers.orte_telegram_text import orte_telegram_text

    # ADR-0134 (#3710): Nachrichtenliste, gelesen als Klartext.
    assert f"Niederschlagsart {WORDS['de'][art]}" in orte_telegram_text(telegram), telegram


@pytest.mark.parametrize("code,art", ARTEN)
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_orte_mail_zelle_zeigt_wort(wetter_server, code, art, lang):
    """Orte-Mail: Tageswert ueber die Live-Ableitung des Renderers
    (``_daily_summary`` -> ``_metric_value``) und die Zellformatierung."""
    from output.renderers.email.compare_html import (
        _daily_summary, _fmt_precip_type, _metric_value,
    )

    _kontext, loc = _orte_kontext(_tag_mit(wetter_server, code), ["precip_type_dominant"])
    wert = _metric_value(loc, "precip_type", _daily_summary(loc))
    assert _fmt_precip_type(wert, lang=lang) == WORDS[lang][art], wert


def test_katalog_nennt_openmeteo_als_quelle():
    from app.metric_catalog import get_metric

    assert get_metric("precip_type").providers.get("openmeteo") is True
