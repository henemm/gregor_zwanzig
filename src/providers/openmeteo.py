"""
Open-Meteo Weather Provider with Regional Model Selection.

Provides access to global weather data via Open-Meteo API with automatic
selection of best-resolution model based on geographic location:
- AROME France (1.3km): Mallorca, Corsica, Western Alps
- ICON-D2 (2km): Germany, Austria, Switzerland, Alps
- MetNo Nordic (1km): Scandinavia, Baltic
- ICON-EU (7km): Rest of Europe
- ECMWF IFS (40km): Global fallback (MANDATORY for all regions)

API Documentation: https://open-meteo.com/en/docs

SPEC: docs/specs/modules/provider_openmeteo.md v1.0
- Regional model selection based on lat/lon bounds
- MANDATORY: ECMWF global fallback ensures 100% coverage
- Approval condition: Exception if no model found (failsafe)
"""
from __future__ import annotations

import json
import logging
import statistics
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, NamedTuple, Optional, Tuple

import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    wait_none,
    retry_if_exception,
    before_sleep_log,
)

from app.cloud_cover import normalisiere_bewoelkung
from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    NormalizedTimeseries,
    PrecipType,
    Provider,
    ThunderLevel,
)
from app.precip_consistency import gleiche_niederschlagsart_an
from providers import call_log
from providers.base import ProviderError, ProviderRequestError
from providers.http import (
    capped_timeout_or_raise,
    make_deadline_before_hook,
    stop_at_deadline,
)
from providers.merge import merge_missing_fields
from providers.modellende import (
    abdeckende_reihe,
    ergaenzungs_kandidaten,
    punkte_hinter_modellende,
)
from services.file_lock import LockTimeout, atomic_write_json, exclusive_lock
from utils.timezone import to_utc

if TYPE_CHECKING:
    from app.config import Location

# Logger
logger = logging.getLogger("openmeteo")

# API Configuration
# BUGFIX: Dedicated endpoints per model family (not generic /v1/forecast)
# See: docs/specs/bugfix/openmeteo_endpoint_routing.md
BASE_HOST = "https://api.open-meteo.com"
AIR_QUALITY_HOST = "https://air-quality-api.open-meteo.com"
ENSEMBLE_BASE_HOST = "https://ensemble-api.open-meteo.com"
TIMEOUT = 30.0
ENSEMBLE_TIMEOUT = 15.0  # Issue #121: shorter timeout for ensemble (best-effort)

# Fix #1448 S3: Gesamt-Zeitbudget je _request()-Aufruf (analog dwd.py:69 /
# meteofrance.py:85), aber bewusst NICHT 180s: open-meteo ist die Hauptquelle
# und wird JE SEGMENT aufgerufen (nicht selten wie ein Fallback); der
# Normalfall liegt unter 1s (#1447-Analyse: hunderte Laeufe, Ausreisser
# 27s/49s), 60s sind ~60-fache Reserve und bleiben unter den 90s des
# Alarm-Laufs (ALERT_RUN_DEADLINE_SECONDS, trip_alert.py:40). Greift bereits
# INNERHALB der tenacity-Wiederholkette eines einzelnen _request-Aufrufs,
# nicht erst zwischen Modell-Kandidaten (PO-Vorgabe #1448, s. die geteilten
# Bausteine in providers/http.py, seit #2302 Scheibe A).
FETCH_DEADLINE_SECONDS = 60.0

# Issue #338: Diagnose-Zähler — append-only JSONL für jeden ausgehenden Abruf.
# Reine Observability, fail-soft. Issue #1633: Test-Override oder None; ohne
# Override gilt der über `call_log.diagnostics_path()` aufgelöste Pfad.
DIAGNOSTICS_PATH: Optional[Path] = None


def compute_confidence_pct(
    spread_t2m_k: float, spread_precip_mm: float, lead_time_hours: float
) -> int:
    """
    Compute confidence percentage from ensemble spread with lead-time cap.

    Returns int in [0, 100]. See docs/specs/modules/forecast_confidence.md AC-4, AC-5.

    Formula:
        raw = clamp(100 - spread_t2m_k * 15 - spread_precip_mm * 10, 0, 100)
        cap = 95 (T+0-24h), 80 (T+24-48h), 60 (T+48-72h), 40 (T+72h+)
        result = min(raw, cap)

    Lead-Time-Cap is enforced even at zero spread (critical case AC-4).
    """
    raw = 100.0 - (spread_t2m_k * 15.0) - (spread_precip_mm * 10.0)
    raw = max(0.0, min(100.0, raw))
    if lead_time_hours <= 24:
        cap = 95
    elif lead_time_hours <= 48:
        cap = 80
    elif lead_time_hours <= 72:
        cap = 60
    else:
        cap = 40
    return int(round(min(raw, cap)))

# Retry Configuration (per docs/specs/modules/api_retry.md)
RETRY_ATTEMPTS = 5
RETRY_WAIT_MIN = 2  # seconds
RETRY_WAIT_MAX = 60  # seconds
RETRY_STATUS_CODES = {502, 503, 504}
# Issue #1155: follow-up model-fallback candidates get a single, no-backoff
# attempt so total failover time doesn't cascade (~30s x N candidates).
FALLBACK_RETRY_ATTEMPTS = 1


# Regional Models Configuration
# CRITICAL: ECMWF global model MUST be last (priority 5) to guarantee coverage
REGIONAL_MODELS = [
    {
        "id": "meteofrance_arome",
        "name": "AROME France & Balearen (1.3 km)",
        "endpoint": "/v1/meteofrance",
        "bounds": {"min_lat": 38.0, "max_lat": 53.0, "min_lon": -8.0, "max_lon": 10.0},
        "grid_res_km": 1.3,
        "priority": 1,  # Highest resolution first
    },
    {
        "id": "icon_d2",
        "name": "ICON-D2 (2 km)",
        "endpoint": "/v1/dwd-icon",
        "bounds": {"min_lat": 43.0, "max_lat": 56.0, "min_lon": 2.0, "max_lon": 18.0},
        "grid_res_km": 2.0,
        "priority": 2,
    },
    {
        "id": "metno_nordic",
        "name": "MetNo Nordic (1 km)",
        "endpoint": "/v1/metno",
        "bounds": {"min_lat": 53.0, "max_lat": 72.0, "min_lon": 3.0, "max_lon": 35.0},
        "grid_res_km": 1.0,
        "priority": 3,
    },
    {
        "id": "icon_eu",
        "name": "ICON-EU (7 km)",
        "endpoint": "/v1/dwd-icon",
        "bounds": {"min_lat": 29.0, "max_lat": 71.0, "min_lon": -24.0, "max_lon": 45.0},
        "grid_res_km": 7.0,
        "priority": 4,
    },
    {
        "id": "ecmwf_ifs04",
        "name": "ECMWF IFS (40 km)",
        "endpoint": "/v1/ecmwf",
        "bounds": {"min_lat": -90.0, "max_lat": 90.0, "min_lon": -180.0, "max_lon": 180.0},
        "grid_res_km": 40.0,
        "priority": 5,  # Global fallback - MANDATORY
    },
]

# Bug #353: Open-Meteo Vorhersagehorizont.
# Empirisch (2026-05-25, echte Diagnose-Calls): /v1/meteofrance, /v1/dwd-icon,
# /v1/ecmwf, /v1/gfs erlauben start_date nur bis today+15; +16 → HTTP 400
# ("start_date out of allowed range"). Die Grenze ist modell-/endpoint-
# übergreifend identisch (Open-Meteo validiert vor dem Modell-Processing).
OPENMETEO_MAX_FORECAST_DAYS = 15


def is_within_forecast_horizon(stage_date: date, reference_date: date) -> bool:
    """True, wenn stage_date <= reference_date + OPENMETEO_MAX_FORECAST_DAYS.

    Jenseits davon liefert KEIN Open-Meteo-Modell Daten (Bug #353).
    Reine Funktion, deterministisch testbar (keine API, keine Mocks).
    """
    return (stage_date - reference_date).days <= OPENMETEO_MAX_FORECAST_DAYS


# Issue #1994 (Audit B-04): Einheiten explizit senden, statt sich auf API-
# Defaults zu verlassen. Die Normalisierung nimmt km/h, Celsius und mm an.
OPENMETEO_EINHEITEN: Dict[str, str] = {
    "wind_speed_unit": "kmh",
    "temperature_unit": "celsius",
    "precipitation_unit": "mm",
}


def _koordinaten_params(
    lat: float, lon: float, elevation_m: Optional[float] = None
) -> Dict[str, Any]:
    """Issue #1991 (N1-Nachbesserung): EINZIGER produktiver Ort, der ein
    Open-Meteo-Params-Dict mit dem Schluessel ``latitude`` aufbaut --
    registriert als BEWUSSTE_AUSNAHME in
    tests/test_openmeteo_callsite_elevation_guard.py. ``elevation`` NUR wenn
    ``elevation_m`` gesetzt ist (int, gerundet) -- fehlt die Hoehe, taucht der
    Schluessel gar nicht im Dict auf (kein ``elevation=None``, das httpx sonst
    zu einem leeren ``elevation=`` kodieren wuerde, AC-2). ``_punkt_params()``
    (Location-Aufrufer) UND die primitiven lat/lon-Aufrufer in geosphere.py /
    radar_service.py rufen ausschliesslich diese Funktion -- kein zweiter,
    unregistrierter Aufbau-Ort mehr im Code."""
    params: Dict[str, Any] = {"latitude": lat, "longitude": lon}
    params.update(OPENMETEO_EINHEITEN)
    if elevation_m is not None:
        params["elevation"] = int(round(elevation_m))
    return params


def _punkt_params(location: "Location", **rest: Any) -> Dict[str, Any]:
    """Gemeinsamer Params-Erbauer (Issue #1991, Spec S1): latitude/longitude/
    elevation aus ``location`` ueber ``_koordinaten_params()``. ``rest`` wird
    darueber gelegt."""
    params = _koordinaten_params(
        location.latitude, location.longitude, location.elevation_m
    )
    params.update(rest)
    return params


def _ende_mitziehen(params: Dict[str, Any], ergaenzen_bis: Optional[datetime]) -> Optional[str]:
    """#3904: liegt ``ergaenzen_bis`` in einem späteren UTC-Tag als ``end_date``
    (Ortszeit westlich von UTC), reicht der Abruf bis dorthin, sonst sähe die
    Modellende-Prüfung die Lücke nicht. Rückgabe: bisheriger Endtag oder ``None``."""
    ende_tag = params.get("end_date")
    if ergaenzen_bis is None or ende_tag is None:
        return None
    bis_tag = to_utc(ergaenzen_bis).strftime("%Y-%m-%d")
    if bis_tag <= ende_tag:
        return None
    params["end_date"] = bis_tag
    return ende_tag


def _kappe_mitgezogenes_ende(
    reihe: NormalizedTimeseries, ende_tag: Optional[str], ergaenzen_bis: Optional[datetime],
) -> None:
    """#3904: verwirft, was nur der mitgezogene Abruf brachte und hinter
    ``ergaenzen_bis`` liegt; der Ausblick kennt nur Stunden, kein Datum. Die Grenze
    selbst (Ortsmitternacht = 00:00 des Folgetags) gehoert nicht mehr dazu."""
    if ende_tag is None or ergaenzen_bis is None:
        return
    grenze = to_utc(ergaenzen_bis).replace(tzinfo=None)
    reihe.data = [dp for dp in reihe.data if dp.ts.strftime("%Y-%m-%d") <= ende_tag
                  or dp.ts.replace(tzinfo=None) < grenze]


def _should_enrich_snow(enrich_snow: bool, lat: float, lon: float) -> bool:
    """A3 (Epic #1301): True nur wenn enrich_snow=True UND (lat, lon) im
    SNOWGRID-Abdeckungsgebiet (Alpen) liegt. Reine, netzfreie Gating-Funktion."""
    from providers.geosphere import snowgrid_covers

    return bool(enrich_snow) and snowgrid_covers(lat, lon)


def _stamp_snow(timeseries: NormalizedTimeseries, snow_depth_cm, swe_kgm2) -> List[str]:
    """A3 (Epic #1301): Fill-only-Stamp — setzt dp.snow_depth_cm/dp.swe_kgm2 nur
    dort, wo bislang None. Gibt die tatsaechlich gefuellten Param-Namen zurueck
    (["snow_depth", "swe_tot"])."""
    filled = set()
    for dp in timeseries.data:
        if snow_depth_cm is not None and getattr(dp, "snow_depth_cm", None) is None:
            dp.snow_depth_cm = snow_depth_cm
            filled.add("snow_depth")
        if swe_kgm2 is not None and getattr(dp, "swe_kgm2", None) is None:
            dp.swe_kgm2 = swe_kgm2
            filled.add("swe_tot")
    return sorted(filled)


# Metric Availability Probe (WEATHER-05a)
# Issue #1633: Test-Override oder None — Auflösung bei jedem Zugriff, siehe
# `availability_cache_path()`.
AVAILABILITY_CACHE_PATH: Optional[Path] = None
AVAILABILITY_CACHE_TTL_DAYS = 7


def availability_cache_path() -> Path:
    """Zielpfad des Modell-Verfügbarkeits-Caches, bei jedem Zugriff aufgelöst."""
    if AVAILABILITY_CACHE_PATH is not None:
        return Path(AVAILABILITY_CACHE_PATH)
    from app.loader import get_data_root

    return Path(get_data_root()) / "cache" / "model_availability.json"

PROBE_PARAMS = [
    "temperature_2m", "apparent_temperature", "relative_humidity_2m",
    "dewpoint_2m", "pressure_msl", "cloud_cover", "cloud_cover_low",
    "cloud_cover_mid", "cloud_cover_high", "wind_speed_10m",
    "wind_direction_10m", "wind_gusts_10m", "precipitation",
    "weather_code", "visibility", "precipitation_probability",
    "cape", "freezing_level_height", "uv_index",
    # #3941: nur ICON liefert sie, sonst fuellt der Metrik-Rueckgriff nach.
    "snowfall_height",
]


def _cache_veraltet(cache: dict) -> bool:
    """#3941: ein Cache, der eine Probe-Groesse bei keinem Modell fuehrt, stammt
    von vor ihrer Aufnahme und wird neu geprobt (ganz leere Listen: nichts bekannt)."""
    bekannt = {p for info in (cache.get("models") or {}).values()
               for p in info.get("available", []) + info.get("unavailable", [])}
    return bool(bekannt) and not set(PROBE_PARAMS) <= bekannt

# Reference coordinates per model (center of bounding box)
_PROBE_COORDS = {
    "meteofrance_arome": (45.5, 1.0),
    "icon_d2": (49.5, 10.0),
    "metno_nordic": (62.5, 19.0),
    "icon_eu": (50.0, 10.5),
    "ecmwf_ifs04": (0.0, 0.0),
}

# WMO Weather Code to Thunder Level mapping
# https://open-meteo.com/en/docs#weathervariables
THUNDER_CODES = {95, 96, 99}  # Thunderstorm codes

# Issue #3245: Niederschlagsart je Stunde aus dem WMO-Wettercode.
# Open-Meteo kennt keinen Mischcode -> aus dieser Quelle nie MIXED.
RAIN_CODES = {51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99}
FREEZING_RAIN_CODES = {56, 57, 66, 67}
SNOW_CODES = {71, 73, 75, 77, 85, 86}

# Issue #1983 (Gewitter S6): Mindestzahl gueltiger Ensemble-Member je Stunde,
# damit ein Gewittercode-Anteil ueberhaupt gebildet wird -- bewusst ein
# ANDERER (hoeherer) Mindestwert als die Spread-Mindestzahl (5, s.u.
# `_fetch_ensemble_spread`): Streuung und Mehrheits-Prozentsatz sind zwei
# verschiedene Aussagen mit verschiedenen Stichproben-Anforderungen (Spec
# "Schwellen-Herkunft").
ENSEMBLE_THUNDER_MIN_MEMBERS = 20


class EnsembleHourStats(NamedTuple):
    """Je-Stunde-Statistik aus `_fetch_ensemble_spread` (Issue #1983).

    Benannte Struktur statt 2-Tupel: ein drittes Feld haette als Tupel-
    Position 2/3 Vertauschungs-Risiko getragen (Adversary-Risiko, Spec
    "Rueckgabetyp"). `thunder_member_share_pct` ist `None`, wenn weniger als
    `ENSEMBLE_THUNDER_MIN_MEMBERS` gueltige Wettercodes vorlagen.
    """
    spread_t2m_k: Optional[float]
    spread_precip_mm: Optional[float]
    thunder_member_share_pct: Optional[int]


def _is_retryable_error(exception: Exception) -> bool:
    """Check if exception is retryable."""
    if isinstance(exception, httpx.HTTPStatusError):
        return exception.response.status_code in RETRY_STATUS_CODES
    if isinstance(exception, (httpx.ConnectError, httpx.ReadTimeout)):
        return True
    if isinstance(exception, ProviderRequestError):
        if exception.status_code in RETRY_STATUS_CODES:
            return True
        if isinstance(exception.__cause__, (httpx.ConnectError, httpx.ReadTimeout)):
            return True
    return False


class OpenMeteoProvider:
    """
    Open-Meteo weather provider with regional model selection.

    Automatically selects the best-resolution weather model based on
    location coordinates, with mandatory ECMWF global fallback.
    """

    def __init__(self, ensemble_base_host: Optional[str] = None):
        """Initialize provider with HTTP client.

        Args:
            ensemble_base_host: Override for ensemble API host (Issue #121).
                Default: production ENSEMBLE_BASE_HOST. Tests inject a
                closed local port for fault-injection (AC-6).
        """
        self._client = httpx.Client(timeout=TIMEOUT)
        self._ensemble_host = ensemble_base_host or ENSEMBLE_BASE_HOST

    @property
    def name(self) -> str:
        """Provider identifier."""
        return "openmeteo"

    # --- Metric Availability Probe (WEATHER-05a) ---

    def _load_availability_cache(self) -> Optional[dict]:
        """Load availability cache, return None if expired or missing."""
        pfad = availability_cache_path()
        if not pfad.exists():
            return None
        try:
            data = json.loads(pfad.read_text())
            probe_date = date.fromisoformat(data["probe_date"])
            if (datetime.now(timezone.utc).date() - probe_date).days >= AVAILABILITY_CACHE_TTL_DAYS:
                return None
            return data
        except (json.JSONDecodeError, KeyError, ValueError):
            return None

    def _save_availability_cache(self, result: dict) -> None:
        """Save probe result as JSON cache."""
        pfad = availability_cache_path()
        pfad.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(pfad, result)

    def _auto_probe_single(self) -> Optional[dict]:
        """Auto-Probe genau einmal (#1539 S1a, AC-10): unter Sperre den Cache
        erneut laden (Double-Checked-Locking) und nur proben, wenn er immer
        noch fehlt/abgelaufen ist."""
        try:
            # Wartende bleiben bis zum Ende der Probe stehen: Probe-HTTP-Timeout
            # (TIMEOUT) + 30 s Puffer fuer mehrere Modelle/Retries.
            with exclusive_lock(availability_cache_path(), timeout_s=TIMEOUT + 30.0):
                cache = self._load_availability_cache()
                if cache is not None and not _cache_veraltet(cache):
                    return cache
                logger.info("Availability cache missing/expired — auto-probing...")
                return self.probe_model_availability()
        except LockTimeout as e:
            logger.warning("Auto-probe lock not acquired: %s", e)
        except Exception as e:
            logger.warning("Auto-probe failed: %s", e)
        return None

    def probe_model_availability(self) -> dict:
        """
        Probe all REGIONAL_MODELS for actual metric availability.

        Makes one API call per model with reference coordinates (center of
        bounding box), requesting all PROBE_PARAMS. Checks which hourly
        arrays contain at least one non-null value.

        Returns:
            Dict with probe_date and per-model available/unavailable lists.
        """
        logger.info("Probing %d OpenMeteo models for metric availability...", len(REGIONAL_MODELS))
        result: dict = {"probe_date": datetime.now(timezone.utc).date().isoformat(), "models": {}}

        tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")

        for model in sorted(REGIONAL_MODELS, key=lambda m: m["priority"]):
            model_id = model["id"]
            coords = _PROBE_COORDS.get(model_id)
            if not coords:
                continue

            params = {
                "latitude": coords[0],
                "longitude": coords[1],
                "hourly": ",".join(PROBE_PARAMS),
                "timezone": "UTC",
                "start_date": tomorrow,
                "end_date": tomorrow,
                **OPENMETEO_EINHEITEN,
            }

            try:
                data = self._request(model["endpoint"], params)
                hourly = data.get("hourly", {})

                available = []
                unavailable = []
                for param in PROBE_PARAMS:
                    values = hourly.get(param, [])
                    if any(v is not None for v in values):
                        available.append(param)
                    else:
                        unavailable.append(param)

                result["models"][model_id] = {
                    "available": available,
                    "unavailable": unavailable,
                }
                logger.info("  %s: %d available, %d unavailable", model_id, len(available), len(unavailable))

            except Exception as e:
                logger.warning("  %s: probe failed (%s), skipping", model_id, e)

        self._save_availability_cache(result)
        logger.info("Probe complete. Cache saved to %s", availability_cache_path())
        return result

    # --- Model-Metric-Fallback (WEATHER-05b) ---

    # Mapping: OpenMeteo API param → ForecastDataPoint field
    _PARAM_TO_FIELD = {
        "temperature_2m": "t2m_c",
        # AC-8 (Fix #1887 E6 Scheibe A): Open-Meteo liefert hier tatsaechlich
        # 'apparent_temperature' (gefuehlte Temperatur, herstellereigene
        # Formel) -- keine berechnete Windchill-Groesse wie bei Geosphere.
        "apparent_temperature": "wind_chill_c",
        "relative_humidity_2m": "humidity_pct",
        "dewpoint_2m": "dewpoint_c",
        "pressure_msl": "pressure_msl_hpa",
        "cloud_cover": "cloud_total_pct",
        "cloud_cover_low": "cloud_low_pct",
        "cloud_cover_mid": "cloud_mid_pct",
        "cloud_cover_high": "cloud_high_pct",
        "wind_speed_10m": "wind10m_kmh",
        "wind_direction_10m": "wind_direction_deg",
        "wind_gusts_10m": "gust_kmh",
        "precipitation": "precip_1h_mm",
        "visibility": "visibility_m",
        "precipitation_probability": "pop_pct",
        "cape": "cape_jkg",
        "freezing_level_height": "freezing_level_m",
        "uv_index": "uv_index",
        "snowfall_height": "snowfall_limit_m",
        "weather_code": "wmo_code",
        # #3901: sonst bliebe die Sonnenstundenzahl hinter dem Modellende 0.
        "direct_normal_irradiance": "dni_wm2",
    }

    def _find_fallback_model(
        self, primary_id: str, lat: float, lon: float, missing_params: List[str]
    ) -> Optional[Tuple[str, float, str]]:
        """Find best fallback model that covers the coordinates and has missing metrics."""
        cache = self._load_availability_cache()
        if cache is None:
            return None

        for model in sorted(REGIONAL_MODELS, key=lambda m: m["priority"]):
            if model["id"] == primary_id:
                continue
            bounds = model["bounds"]
            if not (bounds["min_lat"] <= lat <= bounds["max_lat"]
                    and bounds["min_lon"] <= lon <= bounds["max_lon"]):
                continue
            model_info = cache["models"].get(model["id"])
            if model_info is None:
                continue
            available = set(model_info.get("available", []))
            if available & set(missing_params):
                return model["id"], model["grid_res_km"], model["endpoint"]

        return None

    def _derive_thunder_fields(self, ts: "NormalizedTimeseries") -> None:
        """Leitet thunder_level/hail_flag aus dem gemergten wmo_code nach.

        Ueberschreib-Invariante: nur echte Luecken (Feld is None) werden
        befuellt. ThunderLevel.NONE ist die geprueft Entwarnung, NICHT
        Python None (Issue #1474 AC-4) -- bleibt unangetastet.
        """
        for dp in ts.data:
            if dp.wmo_code is None:
                continue
            if dp.thunder_level is None:
                dp.thunder_level = self._parse_thunder_level(dp.wmo_code)
            if dp.hail_flag is None:
                dp.hail_flag = self._parse_hail_flag(dp.wmo_code)
            if dp.precip_type is None:
                dp.precip_type = self._parse_precip_type(dp.wmo_code, dp.precip_1h_mm)

    def _merge_fallback(
        self, primary: "NormalizedTimeseries", fallback: "NormalizedTimeseries",
        missing_params: List[str]
    ) -> List[str]:
        """Thin-Wrapper. Vertrag lebt in providers/merge.py (Issue #1302, Epic #1301)."""
        filled = merge_missing_fields(primary, fallback, missing_params, self._PARAM_TO_FIELD)
        if "weather_code" in filled:
            self._derive_thunder_fields(primary)
        return filled

    def _ergaenze_hinter_modellende(
        self, timeseries: "NormalizedTimeseries", location: "Location",
        params: Dict[str, Any], befragte_endpunkte: set, deadline_at: float,
        end: Optional[datetime],
    ) -> None:
        """Fuellt die Stunden hinter dem Modellende aus dem naechsten Modell
        (#3901, ADR-0141), in-place und fail-soft: scheitert jede Ergaenzung,
        bleibt die Vorhersage, wie sie ist. Nur wenn bis zum angefragten ``end``
        etwas fehlt; je Modell ein Versuch, alle unter der gemeinsamen Frist."""
        fehlend = punkte_hinter_modellende(timeseries, end)
        if not fehlend:
            return
        params = {**params, "start_date": fehlend[0].ts.strftime("%Y-%m-%d"),
                  "end_date": fehlend[-1].ts.strftime("%Y-%m-%d")}

        def abrufen(kandidat: Tuple[str, float, str]) -> Optional[NormalizedTimeseries]:
            modell, aufloesung, endpunkt = kandidat
            try:
                daten = self._request.retry_with(
                    stop=stop_after_attempt(FALLBACK_RETRY_ATTEMPTS), wait=wait_none(),
                )(self, endpunkt, params, deadline_at=deadline_at)
                return self._parse_response(daten, modell, aufloesung)
            except Exception as e:
                logger.warning("Modellende: Ergaenzung aus '%s' gescheitert: %s", modell, e)
                return None

        kandidaten = ergaenzungs_kandidaten(
            self._candidate_models(location.latitude, location.longitude), befragte_endpunkte)
        quelle = abdeckende_reihe(kandidaten, fehlend, abrufen)
        if quelle is None:
            return
        # Derselbe Abruf traegt auch die Reststunden des letzten Tags: der Trip
        # liest sie fuer den Nachtzusatz.
        fehlend = punkte_hinter_modellende(timeseries)
        ohne_cape = [dp for dp in fehlend if dp.cape_jkg is None]
        self._merge_fallback(
            NormalizedTimeseries(meta=timeseries.meta, data=fehlend), quelle,
            list(self._PARAM_TO_FIELD))
        meta = timeseries.meta
        meta.extension_from, meta.extension_model = fehlend[0].ts, quelle.meta.model
        meta.extension_cape_hours = [dp.ts for dp in ohne_cape if dp.cape_jkg is not None]
        logger.info("Modellende: %d Stunden ab %s aus '%s' ergaenzt",
                    len(fehlend), meta.extension_from, meta.extension_model)

    def _enrich_snow(
        self, timeseries: "NormalizedTimeseries", lat: float, lon: float, enrich_snow: bool
    ) -> None:
        """A3 (Epic #1301): Best-effort SNOWGRID-Anreicherung (fill-only) fuer
        Alpen-Orte. Mutiert timeseries in-place; kein Fehler propagiert
        (fail-soft), damit ein SNOWGRID-Ausfall nie das Briefing bricht."""
        if not _should_enrich_snow(enrich_snow, lat, lon):
            return
        try:
            from providers.geosphere import GeoSphereProvider

            sd, swe = GeoSphereProvider().fetch_snowgrid_zusatz(lat, lon)
            if sd is not None or swe is not None:
                filled = _stamp_snow(timeseries, sd, swe)
                if filled:
                    timeseries.meta.fallback_metrics = sorted(
                        set(timeseries.meta.fallback_metrics or []) | set(filled)
                    )
                    if timeseries.meta.fallback_reason is None:
                        timeseries.meta.fallback_reason = "snow_geosphere"
        except Exception:
            pass

    def select_model(self, lat: float, lon: float) -> Tuple[str, float, str]:
        """
        Select best weather model based on coordinates.

        Iterates models by priority (highest resolution first) and returns
        first match with dedicated API endpoint. ECMWF global model guarantees coverage.

        CRITICAL (APPROVAL CONDITION):
        - MUST always return a valid model
        - Raises ProviderError if no model found (should NEVER happen)

        Args:
            lat: Latitude (-90 to 90)
            lon: Longitude (-180 to 180)

        Returns:
            Tuple of (model_id, grid_res_km, endpoint_path)

        Raises:
            ProviderError: If no model found (critical config error)
        """
        for model in sorted(REGIONAL_MODELS, key=lambda m: m["priority"]):
            bounds = model["bounds"]
            if (
                bounds["min_lat"] <= lat <= bounds["max_lat"]
                and bounds["min_lon"] <= lon <= bounds["max_lon"]
            ):
                logger.debug(
                    f"Selected model '{model['id']}' ({model['grid_res_km']}km) "
                    f"endpoint='{model['endpoint']}' for lat={lat}, lon={lon}"
                )
                return model["id"], model["grid_res_km"], model["endpoint"]

        # FAILSAFE: Should NEVER be reached (ECMWF is global)
        raise ProviderError(
            "openmeteo",
            f"CRITICAL: No model found for lat={lat}, lon={lon}. "
            f"ECMWF global fallback failed - check REGIONAL_MODELS configuration!"
        )

    def _candidate_models(
        self, lat: float, lon: float
    ) -> List[Tuple[str, float, str]]:
        """All models covering (lat, lon), sorted by priority (finest first).

        Issue #1115: candidate chain for the intra-Open-Meteo model fallback.
        The first entry is exactly what ``select_model`` would return (same
        bounds-filter logic, Z.393-398); further entries are the next-best
        covering models down to the mandatory global ECMWF fallback.

        Returns:
            List of (model_id, grid_res_km, endpoint_path) ordered by priority.
        """
        candidates: List[Tuple[str, float, str]] = []
        for model in sorted(REGIONAL_MODELS, key=lambda m: m["priority"]):
            bounds = model["bounds"]
            if (
                bounds["min_lat"] <= lat <= bounds["max_lat"]
                and bounds["min_lon"] <= lon <= bounds["max_lon"]
            ):
                candidates.append(
                    (model["id"], model["grid_res_km"], model["endpoint"])
                )
        return candidates

    # Issue #338: Mapping Aufrufer-Funktionsname (im Stack) -> Diagnose-Quelle.
    # Konsolidiert nach providers.call_log (DRY). Klassen-Attribut bleibt als
    # Alias für Rückwärtskompatibilität bestehender Referenzen.
    _CALL_SOURCE_MARKERS = call_log._CALL_SOURCE_MARKERS

    def _resolve_call_source(self) -> str:
        """Issue #338: Thin-Wrapper auf call_log.resolve_call_source()."""
        return call_log.resolve_call_source()

    def _log_api_call(
        self, endpoint: str, status: Optional[int], error: Optional[str] = None
    ) -> None:
        """
        Issue #338: Thin-Wrapper auf call_log.log_api_call() (fail-soft).

        Die bestehenden Tests konfigurieren providers.openmeteo.DIAGNOSTICS_PATH
        um; ein hier gesetzter Override wird als ``path`` an call_log
        durchgereicht.

        Issue #1633: ohne Override (Normalfall, ``None``) löst `call_log`
        selbst über die Datenwurzel auf; ein call_log-eigener Test-Override
        bleibt dann wirksam.

        Issue #3834: kein Umschalten des Modul-Globals
        ``call_log.DIAGNOSTICS_PATH`` mehr — paralleles Loggen aus mehreren
        Threads liess ihn sonst auf einem fremden Pfad haengen.
        """
        import providers.openmeteo as _om

        call_log.log_api_call(endpoint, status, error, path=_om.DIAGNOSTICS_PATH)

    def _fetch_deadline_seconds(self) -> float:
        """Fristdauer je ``_request``-Aufruf, gelesen zur AUFRUFZEIT.

        #2302: der geteilte ``before``-Hook (``providers/http.py``) loest
        ueber den NAMEN dieser Methode auf, nie ueber ihren Wert — so wirkt
        ein Laufzeit-Patch des Modul-Globals unveraendert.
        """
        return FETCH_DEADLINE_SECONDS

    @retry(
        stop=stop_after_attempt(RETRY_ATTEMPTS) | stop_at_deadline,
        wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
        retry=retry_if_exception(_is_retryable_error),
        before=make_deadline_before_hook("_fetch_deadline_seconds"),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _request(
        self, endpoint: str, params: Dict[str, Any], base_host: Optional[str] = None,
        deadline_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Make HTTP request to Open-Meteo API with retry logic.

        Retries on:
        - HTTP 502, 503, 504 (transient server errors)
        - Connection errors
        - Read timeouts

        Fix #1448 S3: begrenzt durch ``FETCH_DEADLINE_SECONDS`` — sowohl der
        HTTP-Timeout jedes einzelnen Versuchs als auch die gesamte
        Wiederholkette dieses Aufrufs sind auf die Restzeit bis
        ``deadline_at`` gedeckelt (kombinierte tenacity-``stop``-Bedingung,
        ``http.stop_at_deadline``; #2302: geteilter Baustein statt lokaler
        Kopie, reiner Mechanik-Tausch).

        Args:
            endpoint: API endpoint path (e.g., "/v1/meteofrance")
            params: Query parameters
            base_host: Override BASE_HOST (e.g., AIR_QUALITY_HOST)
            deadline_at: Absolute monotone Frist. Fehlt sie, bildet der
                geteilte ``before``-Hook (``http.make_deadline_before_hook``)
                intern ``time.monotonic() + FETCH_DEADLINE_SECONDS`` — dient dazu,
                EINE gemeinsame Frist ueber mehrere Kandidaten hinweg
                durchzureichen (s. ``fetch_forecast``), ist aber NICHT der
                Schalter, der die Absicherung ueberhaupt erst einschaltet
                (PO-Vorgabe #1448): sie greift auch bei Aufrufen ohne
                explizites ``deadline_at``.

        Returns:
            JSON response as dict

        Raises:
            ProviderRequestError: On non-retryable errors, after max retries,
                or after FETCH_DEADLINE_SECONDS is exceeded
        """
        request_timeout = capped_timeout_or_raise(
            provider_name="openmeteo",
            base_timeout=TIMEOUT,
            deadline_at=deadline_at,
            budget_label="FETCH_DEADLINE_SECONDS",
            budget_seconds=FETCH_DEADLINE_SECONDS,
        )
        host = base_host or BASE_HOST
        url = f"{host}{endpoint}"  # host+path ohne Query (params separat)
        try:
            response = self._client.get(url, params=params, timeout=request_timeout)
            # Issue #338: Genau eine Zeile pro get() — der echte Status (inkl.
            # 429) ist hier bekannt; im HTTPStatusError-Zweig NICHT erneut loggen.
            self._log_api_call(url, response.status_code)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise ProviderRequestError(
                "openmeteo",
                f"API error: {e.response.status_code} - {e.response.text}",
                status_code=e.response.status_code,
            ) from e
        except httpx.RequestError as e:
            # Issue #338: kein Response → eigener Log-Eintrag mit Fehlertext.
            self._log_api_call(url, None, error=str(e))
            raise ProviderRequestError("openmeteo", f"Request failed: {e}") from e

    def _parse_thunder_level(self, weather_code: Optional[int]) -> Optional[ThunderLevel]:
        """
        Parse WMO weather code to thunder level.

        WMO Codes:
        - 95: Thunderstorm
        - 96: Thunderstorm with slight hail
        - 99: Thunderstorm with heavy hail

        Args:
            weather_code: WMO weather code (0-99)

        Returns:
            ThunderLevel.HIGH if thunderstorm, ThunderLevel.NONE if a
            non-thunder code is present (geprueft, unauffaellig). Issue #1474
            AC-4: fehlt der Wettercode (``None``) ist das "keine Aussage",
            NICHT die gepruefte Entwarnung -- liefert ``None``.
        """
        if weather_code is None:
            return None
        if weather_code in THUNDER_CODES:
            return ThunderLevel.HIGH
        return ThunderLevel.NONE

    def _parse_hail_flag(self, weather_code: Optional[int]) -> Optional[bool]:
        """
        Hagel-Kennzeichen aus dem WMO-Wettercode (#1475 S5a, Epic #1419).

        BEWUSST getrennt von ``_parse_thunder_level`` — gleicher Rohwert,
        andere Uebersetzung, anderer Rueckgabetyp und andere Aussagekraft.

        WMO Codes:
        - 96: Gewitter mit leichtem Hagel  -> True ("ja")
        - 99: Gewitter mit starkem Hagel   -> True ("ja")
        - 95: Gewitter ohne Hagel-Zusatzcode, jeder andere Code UND ein
          fehlender Code -> ``None`` ("unbekannt")

        Der WMO-Code kann Hagel nur BEJAHEN, nie VERNEINEN — deshalb wird hier
        niemals ``False`` geliefert (Spec Known Limitation 1).
        """
        if weather_code in (96, 99):
            return True
        return None

    def _parse_precip_type(
        self, weather_code: Optional[int], precip_mm: Optional[float]
    ) -> Optional[PrecipType]:
        """Niederschlagsart aus dem WMO-Wettercode (#3245).

        Bekannte Menge 0,0 mm -> ``None`` (nie "Regen" bei trockener Stunde);
        unbekannte Menge -> nur der Code entscheidet. Nie ``MIXED``.
        """
        if precip_mm is not None and precip_mm == 0.0:
            return None
        if weather_code in RAIN_CODES:
            return PrecipType.RAIN
        if weather_code in FREEZING_RAIN_CODES:
            return PrecipType.FREEZING_RAIN
        if weather_code in SNOW_CODES:
            return PrecipType.SNOW
        return None

    def _fetch_ensemble_spread(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> Dict[datetime, "EnsembleHourStats"]:
        """Issue #3834: Kontingentschutz (Cache, Single-Flight, 429-Pause)
        vor dem Netzabruf; Ergebnisformat unveraendert, bei Pause ``{}``."""
        from providers import ensemble_cache

        key = ensemble_cache.schluessel(self._ensemble_host, location, start, end)
        return ensemble_cache.abrufen(
            key, lambda: self._ensemble_netzabruf(location, start, end)
        )

    def _ensemble_netzabruf(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> Dict[datetime, "EnsembleHourStats"]:
        """
        Fetch ensemble spread from OpenMeteo Ensemble API. Best-effort.

        Issue #121 / AC-3, AC-6: Returns dict mapping timestamp -> EnsembleHourStats
        (spread_t2m_k, spread_precip_mm, thunder_member_share_pct). On ANY failure
        (HTTP error, timeout, connection error, malformed response) returns {} -
        never raises to caller (AC-6).

        Spread is computed as stdev across ensemble members. Requires >=5 valid
        members per hour; otherwise that hour's spread is None.

        Issue #1983 (Gewitter S6): zusaetzlich `weather_code` je Stunde ueber
        alle Member-/Kontrolllauf-Spalten von ICON-EPS und GEFS (OHNE
        `weather_code_ecmwf_ifs04`, liefert keine Member) ausgewertet --
        Anteil der Gewittercodes (95/96/99) an den gueltigen Werten, `None`
        bei weniger als `ENSEMBLE_THUNDER_MIN_MEMBERS` gueltigen Werten.
        """
        params = _punkt_params(
            location,
            hourly="temperature_2m,precipitation,weather_code",
            models="ecmwf_ifs04,icon_seamless,gfs_seamless",
            timezone="UTC",
        )
        if start and end:
            params["start_date"] = start.strftime("%Y-%m-%d")
            params["end_date"] = end.strftime("%Y-%m-%d")

        url = f"{self._ensemble_host}/v1/ensemble"  # host+path ohne Query
        try:
            response = self._client.get(url, params=params, timeout=ENSEMBLE_TIMEOUT)
            self._log_api_call(url, response.status_code)  # Issue #338
            if response.status_code == 429:
                # Issue #3834: Kontingent erschoepft -> Pause statt Neuanfrage.
                from providers import ensemble_cache

                ensemble_cache.melde_429(response.text)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError as e:
            # Issue #338: bereits nach get() protokolliert (kein Doppel-Eintrag).
            logger.warning("Ensemble fetch failed: %s", e)
            return {}
        except Exception as e:
            self._log_api_call(url, None, error=str(e))  # Issue #338
            logger.warning("Ensemble fetch failed: %s", e)
            return {}

        try:
            hourly = data.get("hourly", {})
            times = hourly.get("time", [])
            if not times:
                return {}

            # Collect all member keys for temperature_2m and precipitation.
            temp_keys = [k for k in hourly.keys() if k.startswith("temperature_2m")]
            precip_keys = [k for k in hourly.keys() if k.startswith("precipitation")]
            # Issue #1983: alle Member-/Kontrolllauf-Spalten fuer weather_code,
            # OHNE weather_code_ecmwf_ifs04 (liefert keine Member, Spec Punkt 1).
            wcode_keys = [
                k for k in hourly.keys()
                if k.startswith("weather_code") and "ecmwf" not in k
            ]

            result: Dict[datetime, "EnsembleHourStats"] = {}
            for i, time_str in enumerate(times):
                try:
                    ts = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
                    if ts.tzinfo is None:
                        ts = ts.replace(tzinfo=timezone.utc)
                except Exception:
                    continue

                temp_vals: List[float] = []
                for k in temp_keys:
                    arr = hourly.get(k, [])
                    if i < len(arr) and arr[i] is not None:
                        try:
                            temp_vals.append(float(arr[i]))
                        except (ValueError, TypeError):
                            pass

                precip_vals: List[float] = []
                for k in precip_keys:
                    arr = hourly.get(k, [])
                    if i < len(arr) and arr[i] is not None:
                        try:
                            precip_vals.append(float(arr[i]))
                        except (ValueError, TypeError):
                            pass

                spread_t = statistics.stdev(temp_vals) if len(temp_vals) >= 5 else None
                spread_p = statistics.stdev(precip_vals) if len(precip_vals) >= 5 else None

                # Issue #1983: Gewittercode-Anteil ueber alle gueltigen
                # weather_code-Werte dieser Stunde.
                n_valid = 0
                n_thunder = 0
                for k in wcode_keys:
                    arr = hourly.get(k, [])
                    if i >= len(arr) or arr[i] is None:
                        continue
                    n_valid += 1
                    if arr[i] in THUNDER_CODES:
                        n_thunder += 1
                thunder_share: Optional[int] = None
                if n_valid >= ENSEMBLE_THUNDER_MIN_MEMBERS:
                    thunder_share = int(round(100 * n_thunder / n_valid))

                result[ts] = EnsembleHourStats(
                    spread_t2m_k=spread_t,
                    spread_precip_mm=spread_p,
                    thunder_member_share_pct=thunder_share,
                )

            return result
        except Exception as e:
            logger.warning("Ensemble parse failed: %s", e)
            return {}

    def _fetch_uv_data(
        self, location: "Location", start: datetime, end: datetime
    ) -> Optional[Dict[str, Any]]:
        """
        Fetch UV-Index from Air Quality API (CAMS).

        UV is unavailable from all weather models; CAMS provides global hourly data.

        Issue #1991 AC-13 (Spec S1, bewusste Ausnahme): dieser Endpunkt kennt
        KEINEN Hoehenparameter -- baut sein Params-Dict deshalb bewusst OHNE
        ``_punkt_params()`` (siehe Ausnahmeliste in
        tests/test_openmeteo_callsite_elevation_guard.py).

        Returns:
            AQ API response dict with hourly.uv_index, or None on failure.
        """
        params = {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "hourly": "uv_index",
            "timezone": "UTC",
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": end.strftime("%Y-%m-%d"),
            **OPENMETEO_EINHEITEN,
        }
        try:
            logger.debug("Fetching UV from Air Quality API (CAMS)")
            return self._request("/v1/air-quality", params, base_host=AIR_QUALITY_HOST)
        except Exception as e:
            logger.warning("UV fetch from AQ API failed: %s", e)
            return None

    def _parse_response(
        self, data: Dict[str, Any], model_id: str, grid_res_km: float
    ) -> NormalizedTimeseries:
        """
        Parse Open-Meteo JSON response to NormalizedTimeseries.

        Args:
            data: JSON response from API
            model_id: Selected model ID (e.g., "meteofrance_arome")
            grid_res_km: Grid resolution in km

        Returns:
            NormalizedTimeseries with parsed data

        Raises:
            ProviderError: If response format is invalid
        """
        try:
            hourly = data["hourly"]
            times = hourly["time"]

            # Extract model run time (from current_weather or use current time)
            run_time = datetime.now(timezone.utc)

            # Build metadata
            # Issue #1991 AC-5: Open-Meteo meldet die tatsaechlich verwendete
            # Hoehe im Response-Feld "elevation" zurueck.
            raw_elevation = data.get("elevation")
            meta = ForecastMeta(
                provider=Provider.OPENMETEO,
                model=model_id,
                run=run_time,
                grid_res_km=grid_res_km,
                interp="grid_point",
                stations_used=[],
                model_elevation_m=(
                    float(raw_elevation) if raw_elevation is not None else None
                ),
            )

            # Parse data points
            data_points: List[ForecastDataPoint] = []
            for i, time_str in enumerate(times):
                # Parse timestamp (ISO 8601 format)
                ts = datetime.fromisoformat(time_str.replace("Z", "+00:00"))

                # Extract values (handle None for missing data)
                def get_val(key: str, idx: int) -> Optional[float]:
                    arr = hourly.get(key, [])
                    if idx < len(arr):
                        val = arr[idx]
                        return float(val) if val is not None else None
                    return None

                def get_int(key: str, idx: int) -> Optional[int]:
                    arr = hourly.get(key, [])
                    if idx < len(arr):
                        val = arr[idx]
                        return int(val) if val is not None else None
                    return None

                # Build data point (parameter mapping per spec)
                point = ForecastDataPoint(
                    ts=ts,
                    # Base fields
                    t2m_c=get_val("temperature_2m", i),
                    wind10m_kmh=get_val("wind_speed_10m", i),
                    wind_direction_deg=get_int("wind_direction_10m", i),
                    gust_kmh=get_val("wind_gusts_10m", i),
                    precip_rate_mmph=None,  # Not available (Open-Meteo provides hourly totals, not rates)
                    precip_1h_mm=get_val("precipitation", i),
                    cloud_total_pct=get_int("cloud_cover", i),
                    symbol=None,
                    thunder_level=self._parse_thunder_level(get_int("weather_code", i)),
                    wmo_code=get_int("weather_code", i),
                    hail_flag=self._parse_hail_flag(get_int("weather_code", i)),
                    is_day=get_int("is_day", i),
                    dni_wm2=get_val("direct_normal_irradiance", i),
                    cape_jkg=get_val("cape", i),
                    pop_pct=get_val("precipitation_probability", i),
                    pressure_msl_hpa=get_val("pressure_msl", i),
                    humidity_pct=get_int("relative_humidity_2m", i),
                    dewpoint_c=get_val("dewpoint_2m", i),
                    # Cloud layers
                    cloud_low_pct=get_int("cloud_cover_low", i),
                    cloud_mid_pct=get_int("cloud_cover_mid", i),
                    cloud_high_pct=get_int("cloud_cover_high", i),
                    # UV Index (Open-Meteo hourly)
                    uv_index=get_val("uv_index", i),
                    # Wintersport fields (not available in Open-Meteo)
                    snow_depth_cm=None,
                    snow_new_24h_cm=None,
                    snow_new_acc_cm=None,
                    snowfall_limit_m=get_val("snowfall_height", i),
                    swe_kgm2=None,
                    precip_type=self._parse_precip_type(
                        get_int("weather_code", i), get_val("precipitation", i)),
                    freezing_level_m=get_val("freezing_level_height", i),
                    # AC-8 (Fix #1887 E6 Scheibe A): 'apparent_temperature',
                    # nicht berechneter Windchill (s. Kommentar _PARAM_TO_FIELD).
                    wind_chill_c=get_val("apparent_temperature", i),
                    visibility_m=get_val("visibility", i),
                )
                data_points.append(point)

            return NormalizedTimeseries(meta=meta, data=data_points)

        except (KeyError, IndexError, ValueError) as e:
            raise ProviderError("openmeteo", f"Failed to parse response: {e}") from e

    def fetch_forecast(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        enrich_ensemble: bool = True,
        enrich_snow: bool = True,
        ergaenzen_bis: Optional[datetime] = None,
    ) -> NormalizedTimeseries:
        """
        Fetch weather forecast for a location.

        Automatically selects best regional model based on coordinates.

        Args:
            location: Location with latitude/longitude
            start: Start time (default: now)
            end: End time (default: now + 48h)
            enrich_ensemble: If True (default), enrich data points with
                ensemble-spread confidence (Issue #121); if False, skip the
                ensemble-API call entirely. Bug #288 reduces calls to 1/report.
            enrich_snow: If True (default), fill-only-enrich Alpen-Orte
                (SNOWGRID-Bounds) with snow_depth_cm/swe_kgm2 via GeoSphere
                SNOWGRID (Epic #1301 A3); if False, skip the SNOWGRID call
                (used by the 15-min alert path, Bug #288-Klasse).
            ergaenzen_bis: Issue #3904 (nur Trip-Ausblick): Auslöser der
                Modellende-Ergänzung statt ``end`` (Ortsmitternacht der
                Ankunft). Liegt er in einem späteren UTC-Tag, reicht der Abruf
                bis dorthin, Stunden danach werden verworfen. ``None`` = wie bisher.

        Returns:
            NormalizedTimeseries with hourly forecast

        Raises:
            ProviderError: If model selection fails or response invalid
            ProviderRequestError: If API request fails
        """
        # Issue #1115: candidate chain (finest resolution first, down to global
        # ECMWF) for the intra-Open-Meteo model fallback on 5xx/timeout of a
        # single model endpoint. candidates[0] is exactly what select_model
        # would have returned (the primary model).
        candidates = self._candidate_models(location.latitude, location.longitude)
        if not candidates:
            # Failsafe: should never happen (ECMWF is global). Preserve the
            # original select_model semantics (raises ProviderError).
            candidates = [self.select_model(location.latitude, location.longitude)]
        primary_id = candidates[0][0]
        # Fix #1448 S3: EINE gemeinsame Frist ueber die gesamte
        # Kandidaten-Schleife (PO-Vorgabe), statt dass jeder Kandidat seine
        # eigene volle FETCH_DEADLINE_SECONDS-Frist neu beginnt.
        deadline_at = time.monotonic() + FETCH_DEADLINE_SECONDS

        # Build request parameters (no "model" param needed — endpoint determines model)
        params = _punkt_params(
            location,
            hourly=",".join([
                "temperature_2m",
                "apparent_temperature",
                "relative_humidity_2m",
                "dewpoint_2m",
                "pressure_msl",
                "cloud_cover",
                "cloud_cover_low",
                "cloud_cover_mid",
                "cloud_cover_high",
                "wind_speed_10m",
                "wind_direction_10m",
                "wind_gusts_10m",
                "precipitation",
                "weather_code",
                "visibility",
                "precipitation_probability",
                "cape",
                "freezing_level_height",
                "snowfall_height",
                "uv_index",
                "direct_normal_irradiance",
                "is_day",
            ]),
            timezone="UTC",
        )

        # Add time range if specified (both start and end required together)
        if start and end:
            params["start_date"] = start.strftime("%Y-%m-%d")
            params["end_date"] = end.strftime("%Y-%m-%d")
        elif end:
            # If only end specified, use today as start — UTC-Tag, denn die
            # Anfrage stellt timezone="UTC" (#2015).
            params["start_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            params["end_date"] = end.strftime("%Y-%m-%d")
        elif start:
            # If only start specified, fetch from start onwards (API default range)
            params["start_date"] = start.strftime("%Y-%m-%d")
        ende_tag = _ende_mitziehen(params, ergaenzen_bis)

        # Issue #1115: try each covering model in priority order. params are
        # model-independent and identical across all attempts. On a 5xx/timeout
        # we advance to the next endpoint; on a 4xx content error we re-raise
        # immediately (no source roulette, AC-2).
        response_data: Optional[Dict[str, Any]] = None
        model_id = grid_res_km = None
        seen_endpoints: set = set()
        last_error: Optional[ProviderRequestError] = None
        # Issue #1155: only the first *actually attempted* candidate keeps the
        # full retry; every follow-up candidate uses FALLBACK_RETRY_ATTEMPTS
        # (no backoff). The dedup-`continue` above must not consume this flag.
        first_request = True
        for cand_id, cand_res, cand_endpoint in candidates:
            if cand_endpoint in seen_endpoints:
                continue  # icon_d2 & icon_eu share /v1/dwd-icon → dedup
            seen_endpoints.add(cand_endpoint)
            logger.info(
                f"Fetching Open-Meteo forecast for {location.name or 'location'} "
                f"({location.latitude}, {location.longitude}) "
                f"using model '{cand_id}' via endpoint '{cand_endpoint}'"
            )
            try:
                if first_request:
                    first_request = False
                    response_data = self._request(
                        cand_endpoint, params, deadline_at=deadline_at
                    )
                else:
                    # `retry_with()` on a bound method proxies to the
                    # underlying (unbound) decorated function, so `self`
                    # must be passed explicitly here.
                    response_data = self._request.retry_with(
                        stop=stop_after_attempt(FALLBACK_RETRY_ATTEMPTS),
                        wait=wait_none(),
                    )(self, cand_endpoint, params, deadline_at=deadline_at)
            except ProviderRequestError as e:
                status = e.status_code
                if status is not None and 400 <= status < 500:
                    raise  # 4xx content error → no fallback (AC-2)
                # 5xx server error OR transient request error (timeout/connect,
                # status_code None) → advance to next covering model (AC-1).
                logger.warning(
                    "Model fallback: '%s' (%s) unavailable → next endpoint",
                    cand_id, status if status is not None else "transient",
                )
                last_error = e
                continue
            # Success: this candidate's model_id/grid_res are authoritative and
            # must be used by _parse_response AND the WEATHER-05b block below.
            model_id, grid_res_km = cand_id, cand_res
            break

        if response_data is None:
            # Issue #1141: Open-Meteo als Verteiler komplett ausgefallen (alle
            # Modelle inkl. ECMWF mit 5xx/Timeout). Cross-Provider-Weiche
            # NACH dem #1115-Fallback (kein frueherer Eingriff moeglich).
            from providers.region_routing import direct_provider_for
            from providers.base import (
                ProviderNotFoundError, ProviderNotImplementedError, get_provider,
            )
            direct_name = direct_provider_for(location.latitude, location.longitude)
            if direct_name is not None:
                try:
                    ts = get_provider(direct_name).fetch_forecast(
                        location, start, end, enrich_ensemble
                    )
                    ts.meta.fallback_reason = "cross_provider_total_outage"
                    ts.meta.fallback_model = direct_name
                    # #1457 S2a: auch im Totalausfall gilt der GEMEINSAME Weg —
                    # die Gewitter-Zustaendigkeit kann eine andere sein als die
                    # fuer die Grundvorhersage (Beispiel Alpen: Schnee von der
                    # einen, Gewitter von der anderen Quelle). #3892: auch bei
                    # gleicher Quelle wird gefragt, denn der Direktanbieter
                    # liefert Gewittersignale nicht zwingend mit. Hat er sie
                    # geliefert, verhindert `_primaerquelle_bereits_gefuellt`
                    # im Anschluss den doppelten Abruf.
                    return self._abschliessen(ts, location, enrich_snow)
                except (ProviderNotImplementedError, ProviderRequestError, ProviderNotFoundError):
                    pass  # Stub noch nicht angebunden ODER Direktprovider
                          # selbst fehlgeschlagen -> Original-Fehler (#1142 AC-4/F001)
            # All covering models failed with 5xx/timeout → surface the last
            # error so the segment is marked has_error (unchanged behavior).
            raise last_error

        # Parse result from the model that actually succeeded.
        timeseries = self._parse_response(response_data, model_id, grid_res_km)

        # Non-concealment (AC-3): record the model that stepped in on 5xx.
        if model_id != primary_id:
            timeseries.meta.fallback_model = model_id
            timeseries.meta.fallback_reason = "model_5xx"

        # WEATHER-06: Fetch UV from Air Quality API (no weather model provides UV)
        if start and end:
            uv_data = self._fetch_uv_data(location, start, end)
            if uv_data:
                uv_times = uv_data.get("hourly", {}).get("time", [])
                uv_values = uv_data.get("hourly", {}).get("uv_index", [])
                uv_by_ts = {}
                for t, v in zip(uv_times, uv_values):
                    if v is not None:
                        uv_by_ts[datetime.fromisoformat(t)] = v
                filled_count = 0
                for dp in timeseries.data:
                    ts_naive = dp.ts.replace(tzinfo=None) if dp.ts.tzinfo else dp.ts
                    if ts_naive in uv_by_ts:
                        dp.uv_index = uv_by_ts[ts_naive]
                        filled_count += 1
                if filled_count:
                    logger.info("UV merged from AQ API: %d values", filled_count)

        # Issue #121: Enrich with ensemble spread + lead-time-capped confidence.
        # Best-effort: any failure leaves the three new fields at None (AC-6).
        # Bug #288: enrich_ensemble=False skips the ensemble call (alert-checks).
        if enrich_ensemble:
            try:
                spreads = self._fetch_ensemble_spread(location, start, end)
            except Exception as e:  # pragma: no cover - defensive
                logger.warning("Ensemble spread enrichment crashed: %s", e)
                spreads = {}

            if spreads:
                now_utc = datetime.now(timezone.utc)
                # Build a lookup with naive UTC ts to match primary timeseries.
                spreads_naive: Dict[datetime, "EnsembleHourStats"] = {}
                for k, v in spreads.items():
                    k_naive = k.replace(tzinfo=None) if k.tzinfo is not None else k
                    spreads_naive[k_naive] = v

                for dp in timeseries.data:
                    dp_ts_naive = dp.ts.replace(tzinfo=None) if dp.ts.tzinfo else dp.ts
                    spread = spreads_naive.get(dp_ts_naive)
                    if spread is None:
                        continue
                    # Nur Typanpassung (EnsembleHourStats statt 2-Tupel) --
                    # KEINE modelllauf-Semantik in diesem Pfad (Spec
                    # "Abgrenzung: fetch_forecast(enrich_ensemble=True)").
                    s_t = spread.spread_t2m_k
                    s_p = spread.spread_precip_mm
                    dp.spread_t2m_k = s_t
                    dp.spread_precip_mm = s_p
                    if s_t is not None and s_p is not None:
                        # Lead-time = hours from now to forecast ts.
                        dp_ts_utc = dp.ts if dp.ts.tzinfo else dp.ts.replace(tzinfo=timezone.utc)
                        lead_h = max(0.0, (dp_ts_utc - now_utc).total_seconds() / 3600.0)
                        dp.confidence_pct = compute_confidence_pct(s_t, s_p, lead_h)

        # WEATHER-05b: Check for missing metrics and fetch fallback
        cache = self._load_availability_cache()
        if cache is None or _cache_veraltet(cache):
            cache = self._auto_probe_single() or cache
        if cache is not None:
            primary_info = cache["models"].get(model_id)
            if primary_info:
                missing = primary_info.get("unavailable", [])
                if missing:
                    fallback = self._find_fallback_model(
                        model_id, location.latitude, location.longitude, missing
                    )
                    if fallback:
                        fb_id, fb_res, fb_endpoint = fallback
                        fb_params = _punkt_params(
                            location,
                            hourly=",".join(missing),
                            timezone="UTC",
                        )
                        if start and end:
                            fb_params["start_date"] = start.strftime("%Y-%m-%d")
                            fb_params["end_date"] = end.strftime("%Y-%m-%d")
                        try:
                            fb_data = self._request(fb_endpoint, fb_params)
                            fb_ts = self._parse_response(fb_data, fb_id, fb_res)
                            filled = self._merge_fallback(timeseries, fb_ts, missing)
                            if filled:
                                # Issue #1115: don't clobber an endpoint-level
                                # 5xx fallback marker — keep that model_id, only
                                # record which metrics this gap-fill supplied.
                                if timeseries.meta.fallback_reason != "model_5xx":
                                    timeseries.meta.fallback_model = fb_id
                                    timeseries.meta.fallback_reason = "metric_gap"
                                timeseries.meta.fallback_metrics = filled
                                logger.info("Fallback %s filled: %s", fb_id, ", ".join(filled))
                        except Exception as e:
                            logger.warning("Fallback %s failed: %s", fb_id, e)

        self._ergaenze_hinter_modellende(
            timeseries, location, params, seen_endpoints, deadline_at, ergaenzen_bis or end)
        _kappe_mitgezogenes_ende(timeseries, ende_tag, ergaenzen_bis)
        return self._abschliessen(timeseries, location, enrich_snow)

    def _abschliessen(
        self, timeseries: NormalizedTimeseries, location: "Location",
        enrich_snow: bool,
    ) -> NormalizedTimeseries:
        """EIN Ausgang von ``fetch_forecast`` fuer jeden Rueckgabeweg (regulaer,
        Modell-Rueckfall, Anbieter-Totalausfall)."""
        # Epic #1301 A3: SNOWGRID fill-only enrichment for Alpen-Orte.
        self._enrich_snow(timeseries, location.latitude, location.longitude, enrich_snow)

        # #1457 S2a AC-7: Gewittersignale auf JEDEM Rueckgabeweg — also auch
        # bei funktionierender Hauptquelle, dem Weg jedes echten Briefing-Laufs.
        # BEWUSST ohne eigenen Schalter (#1448-Lehre: ein Schutz, der am
        # Durchreichen eines Parameters haengt, ist keiner) und BEWUSST nicht an
        # `enrich_ensemble` gekoppelt — Alarm-Laeufe schalten das Ensemble ab
        # (Bug #288) und brauchen das Gewittersignal trotzdem.
        self._enrich_thunder(timeseries, location)

        # Issue #3877 / ADR-0139: Art und Wettercode folgen der ENDGUELTIGEN
        # Temperatur (nach dem Lueckenfuellen, nach der Gewitter-Ableitung).
        gleiche_niederschlagsart_an(timeseries)

        # Issue #3106 / ADR-0122: wirksame Bewoelkung, genau einmal je Abruf.
        return normalisiere_bewoelkung(timeseries, location.elevation_m)

    def _enrich_thunder(
        self, timeseries: "NormalizedTimeseries", location: "Location",
    ) -> None:
        """Duenner Aufruf des gemeinsamen Anschlusses (#1457 S2a).

        Der Vertrag lebt in `providers/thunder_enrichment.py`; diese Klasse
        kennt weder eine Gewitterquelle noch deren Groessen-Kennungen."""
        from providers.thunder_enrichment import enrich_thunder

        enrich_thunder(timeseries, location)
