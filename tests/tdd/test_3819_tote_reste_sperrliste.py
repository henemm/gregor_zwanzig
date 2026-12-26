"""Schritt 6c (#3819, Epic #3260): tote Reste entfernen, gesperrte Stellen aus dem Katalog.

SPEC: docs/specs/modules/feat_3260_s6c_tote_reste_sperrliste.md, Test Plan
Test 1 bis 7 (AC-1, AC-3 bis AC-7).

Kern-Schicht: deterministisch, ohne Netz, ohne Mock. Echte Katalog-Quelle,
echte Renderer-Funktionen, echte FastAPI-Route, echte Lade-/Speicherwege in
``tmp_path``. Einzige Dateiinhalt-Pruefung ist die ausdrueckliche
Importpruefung des Validator-Solls in Test 5 (``# doc-compliance-test``).
"""
from __future__ import annotations

import ast
import copy
import dataclasses
import importlib
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.models import (
    ExposedSection,
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    MetricConfig,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    TripSegment,
    UnifiedWeatherDisplayConfig,
)
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

WURZEL = Path(__file__).resolve().parents[2]
HOOKS = WURZEL / ".claude" / "hooks"

#: Echte Katalog-Metrik, die heute KEINE Fenstergroesse ist und heute an allen
#: drei Stellen (Trip-Stundentabelle, Orte-Stundenverlauf, Telegram-Spalten)
#: als Spalte erscheint (Positivkontrolle im Test).
ZUSATZ_FENSTER = "uv_index"

#: Die drei Verbraucher-Module der Sperre (H1, H3, H4).
_VERBRAUCHER = (
    "output.renderers.compare_hourly_metric_ids",
    "output.renderers.email.helpers",
    "output.renderers.channel_layout",
)


# ---------------------------------------------------------------------------
# Test 1 (AC-1): eine Quelle -- Fenstergroesse aus dem Katalog sperrt ueberall
# ---------------------------------------------------------------------------

def _frisch_importieren(name: str):
    """Laedt ``name`` als NEUES Modulobjekt (Modulkonstanten werden gegen den
    aktuellen Katalog neu gebildet) und stellt danach sofort das alte Objekt in
    ``sys.modules`` und am Elternpaket wieder her. Andere Module, die das
    Original bereits importiert haben, bleiben unberuehrt (kein ``reload``)."""
    alt = sys.modules.get(name)
    sys.modules.pop(name, None)
    try:
        return importlib.import_module(name)
    finally:
        eltern_name, _, kind = name.rpartition(".")
        if alt is not None:
            sys.modules[name] = alt
            if eltern_name and eltern_name in sys.modules:
                setattr(sys.modules[eltern_name], kind, alt)
        else:
            sys.modules.pop(name, None)


@pytest.fixture
def katalog_mit_zusatz_fenster(monkeypatch):
    """Katalog-Quelle ``FENSTER_METRIC_IDS`` um eine echte Metrik ergaenzt;
    danach die drei Verbraucher frisch gebaut. Rueckbau: ``monkeypatch``
    stellt den Katalog wieder her, die Originalmodule bleiben in
    ``sys.modules`` (``_frisch_importieren``)."""
    from app import metric_catalog

    assert ZUSATZ_FENSTER not in metric_catalog.FENSTER_METRIC_IDS, "Testaufbau"
    monkeypatch.setattr(
        metric_catalog, "FENSTER_METRIC_IDS",
        frozenset(metric_catalog.FENSTER_METRIC_IDS | {ZUSATZ_FENSTER}),
    )
    yield {name.rsplit(".", 1)[-1]: _frisch_importieren(name) for name in _VERBRAUCHER}


def _dc(metric_ids: list[str]) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="t3819",
        metrics=[MetricConfig(metric_id=m, enabled=True, bucket="primary", order=i)
                 for i, m in enumerate(metric_ids)],
    )


def _stellen_zeigen(hourly_mod, helpers_mod, layout_mod) -> dict[str, bool]:
    """Erscheint ``ZUSATZ_FENSTER`` an den drei Stellen als Spalte/Stundenwert?"""
    from app.metric_catalog import get_metric

    ids = ["temperature", "wind", ZUSATZ_FENSTER]
    dc = _dc(ids)
    dp = ForecastDataPoint(ts=datetime(2026, 7, 19, 10, tzinfo=timezone.utc),
                           t2m_c=12.0, wind10m_kmh=10.0, uv_index=6.0)
    row = helpers_mod.dp_to_row(dp, dc, tz=ZoneInfo("UTC"))
    spalten = helpers_mod.visible_cols(
        [{"metric_id": m, "enabled": True} for m in ids], horizon=None)
    trip = get_metric(ZUSATZ_FENSTER).col_key in row or ZUSATZ_FENSTER in spalten
    orte = (ZUSATZ_FENSTER in hourly_mod.resolve_hourly_metric_ids(ids)
            or ZUSATZ_FENSTER in hourly_mod.hourly_selectable_metric_ids())
    telegram = ZUSATZ_FENSTER in layout_mod.render_for_channel(
        "telegram", dc, "morning").table_columns
    return {"trip_stundentabelle": trip, "orte_stundenverlauf": orte, "telegram_gate": telegram}


def test_1_ac1_positivkontrolle_zusatzmetrik_erscheint_heute_ueberall():
    """GIVEN der unveraenderte Katalog / WHEN die drei Stellen gebaut werden /
    THEN erscheint ``uv_index`` an allen drei (sonst waere Test 1 leer)."""
    from output.renderers import channel_layout, compare_hourly_metric_ids
    from output.renderers.email import helpers

    zeigt = _stellen_zeigen(compare_hourly_metric_ids, helpers, channel_layout)
    assert all(zeigt.values()), zeigt


def test_1_ac1_fenstergroesse_aus_dem_katalog_ist_an_allen_drei_stellen_gesperrt(
        katalog_mit_zusatz_fenster):
    """AC-1. GIVEN eine im Katalog (``FENSTER_METRIC_IDS``) zusaetzlich als
    Fenstergroesse gefuehrte Metrik, ohne eine Renderer-Liste anzufassen /
    WHEN Trip-Stundentabelle (``dp_to_row``/``visible_cols``),
    Orte-Stundenverlauf (``resolve_hourly_metric_ids``) und die Tabellenspalten
    des Telegram-Gates (``render_for_channel``) gebaut werden / THEN erscheint
    sie in keiner der drei. Heute rot: drei Handlisten."""
    m = katalog_mit_zusatz_fenster
    zeigt = _stellen_zeigen(m["compare_hourly_metric_ids"], m["helpers"], m["channel_layout"])
    noch_offen = [stelle for stelle, sichtbar in zeigt.items() if sichtbar]
    assert not noch_offen, (
        f"{ZUSATZ_FENSTER!r} ist im Katalog Fenstergroesse, erscheint aber noch an: "
        f"{noch_offen} (Handliste statt Katalog)")


# ---------------------------------------------------------------------------
# Test 2 (AC-3): sms_threshold ohne Wirkung; seit #4023 beim Speichern verworfen
# ---------------------------------------------------------------------------

_SCHWELLEN = {"wind": 25.0, "precipitation": 0.5, "gust": 40.0, "uv_index": 3.0}


def _mit_sms_threshold(daten: dict) -> dict:
    daten = copy.deepcopy(daten)
    for eintrag in daten["display_config"]["metrics"]:
        if eintrag["metric_id"] in _SCHWELLEN:
            eintrag["sms_threshold"] = _SCHWELLEN[eintrag["metric_id"]]
    return daten


@pytest.mark.parametrize("report_type", ["morning", "evening"])
def test_2_ac3_trip_mail_mit_und_ohne_sms_threshold_gleich(monkeypatch, report_type):
    """AC-3. GIVEN dieselbe Trip-Konfiguration einmal mit, einmal ohne
    gespeichertes ``sms_threshold`` / WHEN die Trip-Mail (und die uebrigen
    drei Kanaele) gerendert werden / THEN sind die Texte identisch."""
    from freezegun import freeze_time

    from tests.tdd import test_3237_golden_vier_kanaele as golden

    ohne = golden._trip_daten(golden.TRIP_TABELLEN["trip_voll"], alt=False)
    mit = _mit_sms_threshold(ohne)
    assert any("sms_threshold" in e for e in mit["display_config"]["metrics"]), "Testaufbau"
    import pydantic.v1.types  # noqa: F401  (vor dem Einfrieren laden, s. conftest)

    with freeze_time(golden.GESTELLTE_UHR, tick=True):
        a = golden._trip_ausgabe(monkeypatch, ohne, report_type)
        b = golden._trip_ausgabe(monkeypatch, mit, report_type)
    for kanal in a:
        assert golden._normalisiert(b[kanal]) == golden._normalisiert(a[kanal]), kanal


def test_2_ac3_speichern_verwirft_sms_threshold_im_bestand(tmp_path):
    """AC-3/AC-8, seit #4023 (Spec fix-4023-sms-threshold AC-1) umgestellt:
    GIVEN eine Bestands-Tripdatei mit ``sms_threshold`` / WHEN sie ueber den
    Schreibweg (``load_trip``/``save_trip``, echte ``user_id``) gespeichert wird /
    THEN steht ``sms_threshold`` in keinem Metrik-Eintrag mehr, die uebrigen
    Felder der Eintraege bleiben."""
    from app.loader import load_trip, save_trip
    from tests.tdd import test_3237_golden_vier_kanaele as golden

    uid = "nutzer-a3819"
    daten = _mit_sms_threshold(golden._trip_daten(golden.TRIP_TABELLEN["trip_voll"], alt=False))
    trip_id = daten["id"]
    pfad = tmp_path / "users" / uid / "briefings" / f"{trip_id}.json"
    pfad.parent.mkdir(parents=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    assert any("sms_threshold" in e for e in daten["display_config"]["metrics"]), "Testaufbau"

    trip = load_trip(trip_id, data_dir=tmp_path, user_id=uid)
    assert trip is not None
    save_trip(trip, uid, data_dir=tmp_path)

    nachher = json.loads(pfad.read_text(encoding="utf-8"))
    noch = [e["metric_id"] for e in nachher["display_config"]["metrics"] if "sms_threshold" in e]
    assert noch == [], f"sms_threshold nach Speichern noch in: {noch}"
    vorher_ids = [e["metric_id"] for e in daten["display_config"]["metrics"]]
    assert [e["metric_id"] for e in nachher["display_config"]["metrics"]] == vorher_ids


# ---------------------------------------------------------------------------
# Test 3 (AC-4): GET /api/compare/metrics ohne H2-Felder, i18n-Schluessel weg
# ---------------------------------------------------------------------------

_H2_SCHLUESSEL = (
    "vergleich.stunden.ausschluss.sunshine",
    "vergleich.stunden.ausschluss.temperature_night",
    "vergleich.stunden.ausschluss.wind_chill_night",
    "vergleich.stunden.ausschluss.tagesrichtung_temperatur",
    "vergleich.stunden.ausschluss.tagesrichtung_gefuehlt",
)


@pytest.mark.parametrize("lang", [None, "de", "en"])
def test_3_ac4_compare_metrics_ohne_hourly_selectable_und_grund(lang):
    """AC-4. GIVEN ``GET /api/compare/metrics`` (echte FastAPI-Route) / WHEN
    die Antwort gelesen wird / THEN traegt kein Eintrag ``hourlySelectable``
    oder ``hourlyNotSelectableReason``."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.routers import compare

    app = FastAPI()
    app.include_router(compare.router)
    antwort = TestClient(app).get("/api/compare/metrics", params={"lang": lang} if lang else {})
    assert antwort.status_code == 200
    eintraege = antwort.json()["metrics"]
    assert eintraege, "Vorbedingung: Katalog nicht leer"
    mit_feld = sorted({e["metric_id"] for e in eintraege
                       if "hourlySelectable" in e or "hourlyNotSelectableReason" in e})
    assert not mit_feld, f"H2-Felder noch in der Antwort bei: {mit_feld}"


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("schluessel", _H2_SCHLUESSEL)
def test_3_ac4_ausschluss_schluessel_im_katalog_nicht_mehr_aufgeloest(schluessel, lang):
    """AC-4. GIVEN der i18n-Katalog / WHEN ``vergleich.stunden.ausschluss.*``
    nachgeschlagen wird (echte ``t``) / THEN ist der Schluessel nicht mehr
    aufgeloest (``t`` faellt auf den Schluessel selbst zurueck)."""
    from i18n import t

    assert t(schluessel, lang) == schluessel, f"{schluessel} ({lang}) noch im Katalog"


# ---------------------------------------------------------------------------
# Test 4 (AC-5): Ratschen gesenkt, Register ohne die vier Namen
# ---------------------------------------------------------------------------

#: Heutiger Stand ``ID_SAMMLUNG`` (Scanner, 2026-12-06) -> Obergrenze danach.
_ID_SAMMLUNG_OBERGRENZE = {
    "src/output/renderers/compare_hourly_metric_ids.py": 2,  # heute 4
    "src/output/renderers/email/helpers.py": 8,             # heute 9
    "src/output/renderers/channel_layout.py": 1,            # heute 2
}
_AUSGETRAGENE_NAMEN = ("VISIBILITY_GATE_IDS", "HOURLY_EXCLUDED_METRIC_IDS",
                       "NO_HOURLY_COLUMN_METRIC_IDS", "HOURLY_EXCLUSION_REASON")


def test_4_ac5_hoechststand_gesenkt():
    """AC-5. GIVEN die Ratsche „ein Katalog, eine Verarbeitung“ / WHEN sie
    laeuft / THEN liegt ``HOECHSTSTAND`` und der gescannte Bestand unter 380."""
    from tests.helpers.katalog_verarbeitung_scan import scanne_alles
    from tests.unit.test_ein_katalog_eine_verarbeitung_ratsche import HOECHSTSTAND

    assert HOECHSTSTAND < 380, HOECHSTSTAND
    assert len(scanne_alles()) < 380


@pytest.mark.parametrize("rel", sorted(_ID_SAMMLUNG_OBERGRENZE))
def test_4_ac5_id_sammlungen_der_drei_dateien_geschrumpft(rel):
    """AC-5. GIVEN der Scanner / WHEN die drei Verbraucher-Dateien gescannt
    werden / THEN haben sie weniger ``ID_SAMMLUNG``-Funde als heute, und die
    Ausnahmeliste fuehrt den neuen Stand (nicht mehr)."""
    from tests.helpers.katalog_verarbeitung_scan import (
        ID_SAMMLUNG, REPO_ROOT, lade_ausnahmen, scanne_python_datei,
    )

    grenze = _ID_SAMMLUNG_OBERGRENZE[rel]
    funde = [f for f in scanne_python_datei(REPO_ROOT / rel, rel) if f.art == ID_SAMMLUNG]
    assert len(funde) <= grenze, (rel, [str(f) for f in funde])
    gelistet = lade_ausnahmen()["eintraege"].get(rel, {}).get(ID_SAMMLUNG, 0)
    assert gelistet <= grenze, (rel, gelistet)


def test_4_ac5_register_fuehrt_die_vier_handlisten_nicht_mehr():
    """AC-5. GIVEN das Register der Metrik-Listen (#1856) / WHEN es geladen
    wird / THEN fuehrt es ``VISIBILITY_GATE_IDS``, ``HOURLY_EXCLUDED_METRIC_IDS``,
    ``NO_HOURLY_COLUMN_METRIC_IDS``, ``HOURLY_EXCLUSION_REASON`` nicht mehr."""
    from tests.helpers.metrik_listen_scan import REGISTERED_LISTS

    noch_da = sorted(k for k in REGISTERED_LISTS if k.rsplit(".", 1)[-1] in _AUSGETRAGENE_NAMEN)
    assert not noch_da, noch_da


# ---------------------------------------------------------------------------
# Test 5 (AC-6): Validator-Soll aus eigenen Handmengen
# ---------------------------------------------------------------------------

_UMGESTELLTE_NAMEN = frozenset({
    "HOURLY_EXCLUDED_METRIC_IDS", "HOURLY_EXCLUSION_REASON", "hourly_exclusion_reason",
    "NO_HOURLY_COLUMN_METRIC_IDS", "VISIBILITY_GATE_IDS",
})


def test_5_ac6_importpruefung_validator_soll_ohne_umgestellte_produktnamen():
    """AC-6, Importpruefung (kein Verhaltensnachweis). GIVEN
    ``_soll_aus_konfiguration.py`` / WHEN seine Importe per ``ast`` gelesen
    werden / THEN importiert er keinen der umgestellten Namen aus dem
    Produktcode."""
    # doc-compliance-test: reine Importpruefung des Validator-Solls (T6, ADR-0127 Nr. 5)
    baum = ast.parse((HOOKS / "_soll_aus_konfiguration.py").read_text(encoding="utf-8"))
    importiert = {
        (knoten.module, alias.name)
        for knoten in ast.walk(baum) if isinstance(knoten, ast.ImportFrom)
        for alias in knoten.names
    }
    verboten = sorted(f"{modul}.{name}" for modul, name in importiert
                      if name in _UMGESTELLTE_NAMEN)
    assert not verboten, f"Validator-Soll importiert noch Produktnamen: {verboten}"


def _lade_soll():
    spec = importlib.util.spec_from_file_location(
        "soll_3819", str(HOOKS / "_soll_aus_konfiguration.py"))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_5_ac6_soll_mengen_gleich_katalogmengen():
    """AC-6, Laufzeitvergleich. GIVEN das geladene Validator-Soll / WHEN
    Stundenverlauf-Waehlbarkeit und Trip-Stundenspalten fuer jede Metrik
    abgefragt werden / THEN folgen sie genau den Katalogmengen
    (``stellen_sperre(., "hourly", .)`` bzw. ``FENSTER_METRIC_IDS``)."""
    from app.metric_catalog import FENSTER_METRIC_IDS, get_all_metrics, stellen_sperre

    soll = _lade_soll()
    alle = [m for m in get_all_metrics()]
    for m in alle:
        erwartet = stellen_sperre(m.id, "hourly", "compare") is None
        assert soll._stuendlich(m.id) is erwartet, m.id
        spalten = soll._trip_stundenspalten([{"metric_id": m.id}])
        assert (spalten == []) is (m.id in FENSTER_METRIC_IDS), (m.id, spalten)


# ---------------------------------------------------------------------------
# Test 6 (AC-7): Windexposition auf dem lebenden SMS-Pfad
# ---------------------------------------------------------------------------

def _segment(elev_m: float, wind_max: float, gust_max: float,
             start_km: float = 0.0, end_km: float = 2.0) -> SegmentWeatherData:
    """Wie ``_make_segment`` aus ``test_wind_exposition_pipeline.py``."""
    base = datetime(2026, 3, 1, tzinfo=timezone.utc)
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=47.0, lon=11.0, elevation_m=elev_m,
                             distance_from_start_km=start_km),
        end_point=GPXPoint(lat=47.1, lon=11.1, elevation_m=elev_m,
                           distance_from_start_km=end_km),
        start_time=base.replace(hour=8), end_time=base.replace(hour=10),
        duration_hours=2.0, distance_km=round(end_km - start_km, 1),
        ascent_m=0.0, descent_m=0.0,
    )
    daten = [ForecastDataPoint(ts=base.replace(hour=h), t2m_c=10.0, wind10m_kmh=wind_max,
                               gust_kmh=gust_max) for h in range(8, 11)]
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="test", run=base,
                        grid_res_km=0.1, interp="point_grid")
    agg = SegmentWeatherSummary(temp_min_c=8.0, temp_max_c=12.0, wind_max_kmh=wind_max,
                                gust_max_kmh=gust_max, precip_sum_mm=0.0)
    return SegmentWeatherData(segment=seg, timeseries=NormalizedTimeseries(meta=meta, data=daten),
                              aggregated=agg, fetched_at=base, provider="openmeteo")


def _grat(elev_m: float = 2400.0, end_km: float = 2.0) -> list[ExposedSection]:
    return [ExposedSection(start_km=0.0, end_km=end_km, max_elevation_m=elev_m,
                           exposition_type="GRAT")]


#: Faelle aus ``test_wind_exposition_pipeline.py`` (``_determine_risk``,
#: Zeilen 210-298, 396): (Hoehe, Wind, Boe, exponiert?, erwartete Stufe der
#: Windexposition oder None). Labels damals: "Exposed Ridge/Wind" = MODERATE,
#: "Exposed Ridge/Storm" = HIGH, "kein Exposed Ridge" = None.
_FAELLE = {
    "exponiert_35_40_moderate": (2400.0, 35.0, 40.0, True, "moderate"),
    "unter_2000_ohne_exposition": (1500.0, 35.0, 40.0, False, None),
    "wind_25_unter_schwelle": (2400.0, 25.0, 28.0, True, None),
    "exponiert_35_38_moderate": (2400.0, 35.0, 38.0, True, "moderate"),
    "exponiert_55_65_high": (2400.0, 55.0, 65.0, True, "high"),
}
_SMS_LABEL = {"moderate": "GratWind", "high": "GratSturm", None: None}


@pytest.mark.parametrize("fall", sorted(_FAELLE))
def test_6_ac7_windexposition_faelle_auf_dem_lebenden_sms_pfad(fall):
    """AC-7. GIVEN die Windexpositions-Faelle der frueheren
    ``_determine_risk``-Tests / WHEN der lebende Pfad rechnet
    (``RiskEngine.assess_segment`` und ``SMSTripFormatter.format_sms``) /
    THEN ergeben sie dieselben Stufen wie zuvor erwartet (MODERATE ->
    ``GratWind``, HIGH -> ``GratSturm``, sonst keines)."""
    from app.models import RiskType
    from output.renderers.sms_trip import SMSTripFormatter
    from services.risk_engine import RiskEngine

    elev, wind, boe, exponiert, stufe = _FAELLE[fall]
    seg = _segment(elev, wind, boe)
    exposed = _grat(elev) if exponiert else []

    bewertung = RiskEngine().assess_segment(seg, exposed_sections=exposed)
    we = [r for r in bewertung.risks if r.type == RiskType.WIND_EXPOSITION]
    assert [r.level.value for r in we] == ([stufe] if stufe else []), (fall, bewertung.risks)
    if stufe:
        assert bewertung.risks[0].type == RiskType.WIND_EXPOSITION, (fall, bewertung.risks)

    sms = SMSTripFormatter().format_sms(segments=[seg], exposed_sections=exposed,
                                        ampel=AMPEL_ALLGEMEIN)
    label = _SMS_LABEL[stufe]
    if label:
        assert label in sms, (fall, sms)
    else:
        assert "GratWind" not in sms and "GratSturm" not in sms, (fall, sms)


def test_6_ac7_exposition_ab_1500m_ueber_service_auf_dem_sms_pfad():
    """AC-7 (frueher Zeile 396). GIVEN ein 1600-m-Segment, als exponiert
    erkannt von ``WindExpositionService`` (min 1500 m), Wind 35 / Boe 40 /
    WHEN die Trip-SMS gerechnet wird / THEN traegt sie die Windexposition."""
    from output.renderers.sms_trip import SMSTripFormatter
    from services.wind_exposition import WindExpositionService

    seg = _segment(1600.0, 35.0, 40.0, end_km=3.0)
    exposed = WindExpositionService().detect_exposed_from_segments(
        [seg.segment], min_elevation_m=1500.0)
    assert exposed, "Vorbedingung: 1600 m bei min 1500 m exponiert"
    sms = SMSTripFormatter().format_sms(segments=[seg], exposed_sections=exposed,
                                        ampel=AMPEL_ALLGEMEIN)
    assert "GratWind" in sms or "GratSturm" in sms, sms


def test_6_ac7_toter_risikopfad_im_trip_renderer_entfernt():
    """AC-7. GIVEN der Trip-Renderer / WHEN seine Klasse betrachtet wird /
    THEN gibt es ``_determine_risk`` und ``_RISK_LABELS`` nicht mehr."""
    from output.renderers.trip_report import TripReportFormatter

    assert not hasattr(TripReportFormatter, "_determine_risk")
    assert not hasattr(TripReportFormatter, "_RISK_LABELS")


# ---------------------------------------------------------------------------
# Test 7 (AC-7): format_trend_tokens ohne tote Highlight-Schluessel
# ---------------------------------------------------------------------------

#: Heutige Schluessel (2026-12-06) ohne die drei toten.
_TREND_SCHLUESSEL = frozenset({
    "temp_str", "precip_str", "precip_plain", "wind_str", "wind_plain", "thunder_word",
    "thunder_plain", "precip_token", "wind_token", "gust_token", "thunder_token",
    "thunder_day_token", "thunder_night_token", "thunder_day_origin",
    "thunder_day_level", "thunder_day_carriers",
})


def test_7_ac7_format_trend_tokens_ohne_highlight_schluessel():
    """AC-7. GIVEN ``format_trend_tokens`` mit Niederschlag > 1 mm und Wind
    >= 50 km/h / WHEN aufgerufen / THEN fehlen ``precip_highlight``,
    ``wind_highlight``, ``wind_risk``; alle uebrigen Schluessel bleiben."""
    from output.renderers.email.helpers import format_trend_tokens

    stage = {"weekday": "Mo", "name": "Etappe", "temp_lo": 5, "temp_hi": 10,
             "precip_mm": 3.0, "wind_dir": "W", "wind_kmh": 55, "thunder": "NONE",
             "note": None}
    tokens = format_trend_tokens(stage, ampel=AMPEL_ALLGEMEIN)
    assert set(tokens) == _TREND_SCHLUESSEL, (
        sorted(set(tokens) - _TREND_SCHLUESSEL), sorted(_TREND_SCHLUESSEL - set(tokens)))


# ---------------------------------------------------------------------------
# AC-7 Rest: Felder und Modul ohne Leser entfernt
# ---------------------------------------------------------------------------

def test_ac7_metric_definition_ohne_highlight_threshold():
    """AC-7. GIVEN der Katalog / THEN hat ``MetricDefinition`` kein Feld
    ``highlight_threshold`` mehr."""
    from app.metric_catalog import MetricDefinition

    assert "highlight_threshold" not in {f.name for f in dataclasses.fields(MetricDefinition)}


def test_ac7_cape_ohne_display_thresholds_uebrige_bleiben():
    """AC-7. GIVEN der Katalog / THEN traegt CAPE keine
    ``display_thresholds``; die lebenden der uebrigen bleiben (Wind)."""
    from app.metric_catalog import get_metric

    assert not get_metric("cape").display_thresholds
    assert get_metric("wind").display_thresholds


def test_ac7_metric_spec_ohne_threshold():
    """AC-7. GIVEN das Token-DTO / THEN hat ``MetricSpec`` kein Feld
    ``threshold`` mehr."""
    from output.tokens.dto import MetricSpec

    assert "threshold" not in {f.name for f in dataclasses.fields(MetricSpec)}


def test_ac7_corridor_match_nicht_mehr_importierbar():
    """AC-7. GIVEN der Produktcode / THEN gibt es ``services.corridor_match``
    nicht mehr."""
    assert importlib.util.find_spec("services.corridor_match") is None
