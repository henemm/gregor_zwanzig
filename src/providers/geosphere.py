"""
GeoSphere Austria Weather Provider.

Provides access to Austrian weather data via the GeoSphere Data Hub API:
- AROME (NWP): High-resolution forecast (2.5km, 60h)
- SNOWGRID: Daily snow depth analysis (1km)
- NOWCAST: Short-term forecast (1km, 3h)

API Documentation: https://dataset.api.hub.geosphere.at/v1/docs/

SPEC: docs/specs/modules/api_retry.md v1.0
- Retry-Logik mit exponential backoff bei transienten Fehlern
- 5 Versuche, 2-60 Sekunden Wartezeit
"""
from __future__ import annotations

import logging
import math
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
    before_sleep_log,
)

from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    NormalizedTimeseries,
    PrecipType,
    Provider,
)
from output.metric_format import ist_positiv, windchill_gueltig
from providers.base import ProviderRequestError
from providers.http import (
    capped_timeout_or_raise,
    make_deadline_before_hook,
    stop_at_deadline,
)

if TYPE_CHECKING:
    from app.config import Location

# Logger for retry warnings
logger = logging.getLogger("geosphere")

# API Configuration
BASE_URL = "https://dataset.api.hub.geosphere.at/v1"
TIMEOUT = 30.0

# Retry Configuration (SPEC: docs/specs/modules/api_retry.md)
RETRY_ATTEMPTS = 5
RETRY_WAIT_MIN = 2   # seconds
RETRY_WAIT_MAX = 60  # seconds
RETRY_STATUS_CODES = {502, 503, 504}

# Gesamt-Zeitbudget je _request-Kette (#2302 Scheibe C, analog dwd.py):
# GeoSphere hatte bisher KEIN Zeitbudget -- eine haengende Gegenstelle
# konnte die Retry-Kette rechnerisch ueber alle 5 Versuche offenhalten.
FETCH_DEADLINE_SECONDS = 180.0

# #3874: Schneehoehen-Zusatzabruf (`fetch_snowgrid_zusatz`) -- eigenes kurzes
# Budget je Ort und Pause nach einem Dienstausfall. Beide Werte werden erst
# zur Aufrufzeit gelesen.
SNOWGRID_ZUSATZ_FRIST_SECONDS = 5.0
SNOWGRID_PAUSE_SECONDS = 60.0

# Ablaufzeitpunkt der Pause (time.monotonic()), None = keine Pause. Je Prozess.
_snowgrid_pause_bis: Optional[float] = None
_snowgrid_pause_lock = threading.Lock()


def reset_snowgrid_pause() -> None:
    """Loescht die Pause (nach Erfolg und in Tests)."""
    global _snowgrid_pause_bis
    with _snowgrid_pause_lock:
        _snowgrid_pause_bis = None


def _starte_snowgrid_pause() -> None:
    global _snowgrid_pause_bis
    with _snowgrid_pause_lock:
        _snowgrid_pause_bis = time.monotonic() + SNOWGRID_PAUSE_SECONDS


def _snowgrid_pausiert() -> bool:
    with _snowgrid_pause_lock:
        return _snowgrid_pause_bis is not None and time.monotonic() < _snowgrid_pause_bis


def _ist_dienstausfall(fehler: Exception) -> bool:
    """5xx, Zeitueberschreitung, Verbindungsfehler oder erschoepftes Zeitbudget;
    4xx (auch 429) ist eine Antwort des Dienstes, kein Ausfall."""
    if isinstance(fehler, httpx.HTTPStatusError):
        return fehler.response.status_code >= 500
    return True


def _is_retryable_error(exception: BaseException) -> bool:
    """Check if exception is a retryable HTTP error (502, 503, 504) or connection error."""
    if isinstance(exception, httpx.HTTPStatusError):
        return exception.response.status_code in RETRY_STATUS_CODES
    if isinstance(exception, (httpx.ConnectError, httpx.ReadTimeout)):
        return True
    return False

# Endpoints - using timeseries for point queries (grid requires bbox)
ENDPOINTS = {
    "nwp": "/timeseries/forecast/nwp-v1-1h-2500m",
    "snowgrid": "/timeseries/historical/snowgrid_cl-v2-1d-1km",
    "nowcast": "/timeseries/forecast/nowcast-v1-15min-1km",
}

# Parameter mappings for NWP (AROME)
NWP_PARAMS = [
    "t2m",       # Temperature 2m
    "u10m",      # Wind U component
    "v10m",      # Wind V component
    "ugust",     # Gust U component
    "vgust",     # Gust V component
    "rr_acc",    # Precipitation accumulated
    "snow_acc",  # Snow accumulated
    "snowlmt",   # Snowfall limit
    "tcc",       # Total cloud cover
    "rh2m",      # Relative humidity
    "sp",        # Surface pressure
]

# Gewittersignale cape/cin (#1758): EIGENER, gekapselter Abruf -- NICHT Teil
# von NWP_PARAMS/fetch_nwp_forecast (Spec Invariante 1). Ein unbekannter
# Parametername laesst bei GeoSphere den GESAMTEN Abruf mit HTTP 400
# scheitern (live gemessen) -- ein Namenswechsel bei cape/cin darf die
# Grundvorhersage (Temperatur/Wind/Schnee) deshalb nie mitreissen.
CAPE_CIN_PARAMS = ["cape", "cin"]

# AROME-Gitter (GeoSphere `nwp-v1-1h-2500m`), gemessen 2026-08-18 gegen
# GET /nwp-v1-1h-2500m/metadata: bbox = [42.981, 5.498, 51.819, 22.102]
# (lat_min, lon_min, lat_max, lon_max). Eigene, KLEINERE Grenze als das
# `thunder_routing._REGIONS`-Rechteck `DE_ALPEN` (das Grundvorhersage-/
# DWD-Gebiet reicht bis 58.09 N) -- Hamburg/Berlin liegen in DE_ALPEN, aber
# ausserhalb des AROME-Gitters. Eine additive Zusatzquelle gilt NUR
# innerhalb ihres EIGENEN Modellgitters (Team-Lead-Korrektur nach initialem
# GREEN, #1758 AC-12) -- sonst feuert das System dort garantierte
# HTTP-400-Abrufe ("outside of dataset bounds").
AROME_BOUNDS = {"min_lat": 42.981, "max_lat": 51.819, "min_lon": 5.498, "max_lon": 22.102}


def arome_grid_covers(lat: float, lon: float) -> bool:
    """True wenn (lat, lon) im AROME-Abdeckungsgebiet liegt, inklusive Grenzen.
    Muster: `snowgrid_covers()` oben."""
    b = AROME_BOUNDS
    return b["min_lat"] <= lat <= b["max_lat"] and b["min_lon"] <= lon <= b["max_lon"]


# Eigenes, knappes Zeitbudget des additiven Gewittersignal-Abrufs (#1758 AC-13)
# -- BEWUSST kuerzer als TIMEOUT (30s) der Grundvorhersage und BEWUSST ohne
# `_request()`/`@retry` (s. `fetch_thunder_signals_named`): ein Retry mit
# exponentiellem Backoff (2-60s je Versuch, bis zu 5 Versuche) wuerde dieses
# knappe Budget sofort sprengen. Das Projekt hat bereits #1839 (Trip-Vorschau
# bricht nach 30s ab) und #1539 (sequenzielle Verarbeitung, Alarm-Ticks
# fallen aus) -- bei bis zu acht Etappen je Tour duerfte ein haengender
# Zusatzabruf je Ort niemals mit vollen 10s zu Buche schlagen (80s waeren
# das Vielfache des 30s-Budgets).
#
# ECHTE Messung gegen den Produktiv-Endpunkt (2026-08-18, Team-Lead):
#   Karnischer Hoehenweg (46.66/12.74): total 0.291s (connect 0.038s)
#   Innsbruck             (47.26/11.39): total 0.254s (connect 0.021s)
# GeoSphere antwortet im Normalfall in ~0,25-0,29s. Eine frueher hier
# eingetragene Zahl von 7s war eine VERWECHSLUNG (Testlaufzeit statt
# Antwortzeit, s. ADR-0057 "Nachbesserung") -- diese Konstante beruht jetzt
# auf der echten Messung, nicht auf dem vorherigen Fehlschluss. 3s laesst den
# gemessenen Normalfall rund zehnfach durch und begrenzt den Schaden im
# Haenger-Fall spuerbar staerker als die vorherigen 10s.
THUNDER_FETCH_TIMEOUT_SECONDS = 3.0

# Snowgrid parameters
SNOWGRID_PARAMS = ["snow_depth", "swe_tot"]

# SNOWGRID-Abdeckungsgebiet (Alpen), inklusive Grenzen
SNOWGRID_BOUNDS = {"min_lat": 45.0, "max_lat": 50.0, "min_lon": 8.0, "max_lon": 18.0}


def snowgrid_covers(lat: float, lon: float) -> bool:
    """True wenn (lat, lon) im SNOWGRID-Abdeckungsgebiet (Alpen) liegt, inklusive Grenzen."""
    b = SNOWGRID_BOUNDS
    return b["min_lat"] <= lat <= b["max_lat"] and b["min_lon"] <= lon <= b["max_lon"]


# Nowcast parameters
NOWCAST_PARAMS = ["t2m", "ff", "fx", "rr", "pt", "rh2m"]


def _vector_to_speed_kmh(u: float, v: float) -> float:
    """Convert U/V wind components (m/s) to speed (km/h)."""
    speed_ms = math.sqrt(u**2 + v**2)
    return round(speed_ms * 3.6, 1)


def _vector_to_direction(u: float, v: float) -> int:
    """
    Convert U/V wind components to meteorological direction (degrees).

    Returns direction wind is coming FROM:
    - 0° = North (wind from north)
    - 90° = East (wind from east)
    - 180° = South (wind from south)
    - 270° = West (wind from west)
    """
    if u == 0 and v == 0:
        return 0
    # Meteorological convention: direction wind comes FROM
    direction = (270 - math.atan2(v, u) * 180 / math.pi) % 360
    return int(round(direction))


def _calculate_wind_chill(temp_c: float, wind_kmh: float) -> float:
    """
    Calculate wind chill temperature using the North American formula.
    Valid for temperatures <= 10C and wind >= 4.8 km/h (Grenzen im Katalog,
    ``metric_format.windchill_gueltig``, #4046).
    """
    if not windchill_gueltig(temp_c, wind_kmh):
        return temp_c
    wc = (
        13.12
        + 0.6215 * temp_c
        - 11.37 * (wind_kmh**0.16)
        + 0.3965 * temp_c * (wind_kmh**0.16)
    )
    return round(wc, 1)


def _precip_type_from_code(code: Optional[int]) -> Optional[PrecipType]:
    """Convert GeoSphere precipitation type code to enum."""
    if code is None:
        return None
    # GeoSphere pt codes (approximate mapping)
    if code == 0:
        return None  # No precipitation
    elif code == 1:
        return PrecipType.RAIN
    elif code == 2:
        return PrecipType.SNOW
    elif code == 3:
        return PrecipType.MIXED
    elif code == 4:
        return PrecipType.FREEZING_RAIN
    return None


class GeoSphereProvider:
    """
    Provider for GeoSphere Austria weather data.

    Supports:
    - AROME (NWP) forecast: 60h ahead, 2.5km resolution
    - SNOWGRID: Current snow depth, 1km resolution
    - NOWCAST: 3h ahead, 1km resolution (optional)

    Implements WeatherProvider protocol for use with ForecastService.
    """

    def __init__(self, client: Optional[httpx.Client] = None):
        self._client = client or httpx.Client(timeout=TIMEOUT)

    @property
    def name(self) -> str:
        """Provider identifier."""
        return "geosphere"

    def fetch_forecast(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        enrich_ensemble: bool = True,  # ignored, GeoSphere has no ensemble support
        enrich_snow: bool = True,  # ignored, GeoSphere IS the SNOWGRID source
    ) -> NormalizedTimeseries:
        """
        Fetch weather forecast for a location.

        Implements WeatherProvider protocol. Delegates to fetch_combined()
        which merges AROME forecast with SNOWGRID snow data.

        Args:
            location: Geographic location to query
            start: Forecast start time (default: now)
            end: Forecast end time (default: +60h)
            enrich_ensemble: Accepted for protocol compliance but ignored
                (Bug #288); GeoSphere has no ensemble-spread API.
            enrich_snow: Accepted for protocol compliance but ignored
                (Epic #1301 A3); GeoSphere already includes SNOWGRID via
                fetch_combined(include_snow=True), no separate enrichment.

        Returns:
            NormalizedTimeseries with forecast data

        Raises:
            ProviderRequestError: If the request fails
        """
        try:
            return self.fetch_combined(
                lat=location.latitude,
                lon=location.longitude,
                start=start,
                end=end,
                include_snow=True,
                elevation_m=location.elevation_m,
            )
        except httpx.HTTPStatusError as e:
            raise ProviderRequestError(
                self.name, f"HTTP {e.response.status_code}: {e.response.text}"
            )
        except httpx.RequestError as e:
            raise ProviderRequestError(self.name, f"Request failed: {e}")

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def __enter__(self) -> "GeoSphereProvider":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def _fetch_deadline_seconds(self) -> float:
        """Accessor fuer den geteilten `before`-Hook (#2302 Scheibe C):
        loest `FETCH_DEADLINE_SECONDS` erst ZUR AUFRUFZEIT auf, damit ein
        Laufzeit-Patch (Test-Monkeypatch) wirkt."""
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
        self,
        endpoint: str,
        lat: float,
        lon: float,
        parameters: List[str],
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        *,
        deadline_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Make a request to the GeoSphere timeseries API with retry logic.

        SPEC: docs/specs/modules/api_retry.md
        - Retries on 502, 503, 504 and connection errors
        - 5 attempts with exponential backoff (2-60 seconds)

        #2302 Scheibe C: `deadline_at` deckelt die GESAMTE Kette (Versuche
        UND Wartepausen) auf `FETCH_DEADLINE_SECONDS`; ohne uebergebenen
        Wert bildet der `before`-Hook selbst eine Default-Frist.
        """
        request_timeout = capped_timeout_or_raise(
            provider_name=self.name,
            base_timeout=TIMEOUT,
            deadline_at=deadline_at,
            budget_label="FETCH_DEADLINE_SECONDS",
            budget_seconds=FETCH_DEADLINE_SECONDS,
        )

        params: Dict[str, Any] = {
            "lat_lon": f"{lat},{lon}",
            "parameters": ",".join(parameters),
            "output_format": "geojson",
        }
        if start:
            params["start"] = start.strftime("%Y-%m-%dT%H:%M")
        if end:
            params["end"] = end.strftime("%Y-%m-%dT%H:%M")

        url = f"{BASE_URL}{endpoint}?{urlencode(params)}"
        response = self._client.get(url, timeout=request_timeout)

        # Check for retryable status codes before raise_for_status
        if response.status_code in RETRY_STATUS_CODES:
            response.raise_for_status()  # Triggers retry via HTTPStatusError

        response.raise_for_status()  # Non-retryable errors (4xx)
        return response.json()

    def fetch_nwp_forecast(
        self,
        lat: float,
        lon: float,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        *,
        deadline_at: Optional[float] = None,
    ) -> NormalizedTimeseries:
        """
        Fetch AROME (NWP) forecast data.

        Args:
            lat: Latitude
            lon: Longitude
            start: Start time (default: now)
            end: End time (default: +60h)
            deadline_at: #2302 Scheibe C -- reicht eine von `fetch_combined`
                gebildete Serienfrist durch. Bleibt es `None` (Direktaufruf),
                bildet der `before`-Hook in `_request` selbst eine
                Default-Frist.

        Returns:
            NormalizedTimeseries with forecast data
        """
        data = self._request(
            ENDPOINTS["nwp"], lat, lon, NWP_PARAMS, start, end, deadline_at=deadline_at
        )
        return self._parse_nwp_response(data)

    def fetch_snowgrid(
        self,
        lat: float,
        lon: float,
        *,
        deadline_at: Optional[float] = None,
    ) -> Tuple[Optional[float], Optional[float]]:
        """
        Fetch current snow depth from SNOWGRID.

        Args:
            lat: Latitude
            lon: Longitude
            deadline_at: #2302 Scheibe C -- reicht eine von `fetch_combined`
                gebildete Serienfrist durch. Bleibt es `None` (Direktaufruf),
                bildet der `before`-Hook in `_request` selbst eine
                Default-Frist.

        Returns:
            Tuple of (snow_depth_cm, swe_kgm2) or (None, None) if unavailable
        """
        werte, _ = self._snowgrid_abruf(lat, lon, deadline_at)
        return werte

    def fetch_snowgrid_zusatz(
        self, lat: float, lon: float,
    ) -> Tuple[Optional[float], Optional[float]]:
        """#3874: Schneehoehe als Zusatz zu einer fremden Grundvorhersage
        (`openmeteo._enrich_snow`): kurze Frist, Pause nach Dienstausfall.

        Nur dieser Weg liest und setzt die Pause: in `fetch_combined` kann die
        Grundvorhersage die Serienfrist verbrauchen, ohne dass der
        Schneedienst ueberhaupt gefragt wurde."""
        from providers.enrichment_health import (
            OUTCOME_UNAVAILABLE, PATH_SNOWGRID, log_enrichment_call,
        )
        if _snowgrid_pausiert():
            log_enrichment_call(
                PATH_SNOWGRID, OUTCOME_UNAVAILABLE, detail="pause_nach_ausfall",
            )
            return None, None
        deadline_at = time.monotonic() + SNOWGRID_ZUSATZ_FRIST_SECONDS
        werte, fehler = self._snowgrid_abruf(lat, lon, deadline_at)
        if fehler is None:
            reset_snowgrid_pause()
        elif _ist_dienstausfall(fehler):
            _starte_snowgrid_pause()
        return werte

    def _snowgrid_abruf(
        self, lat: float, lon: float, deadline_at: Optional[float],
    ) -> Tuple[Tuple[Optional[float], Optional[float]], Optional[Exception]]:
        """Gemeinsamer Abruf: ((snow_depth_cm, swe_kgm2), gefangener Fehler)."""
        from providers.enrichment_health import (
            OUTCOME_OK, OUTCOME_UNAVAILABLE, PATH_SNOWGRID, log_enrichment_call,
        )
        try:
            # SNOWGRID requires start/end dates - fetch last 7 days
            end = datetime.now(timezone.utc)
            start = end - timedelta(days=7)
            data = self._request(
                ENDPOINTS["snowgrid"], lat, lon, SNOWGRID_PARAMS,
                start=start, end=end, deadline_at=deadline_at,
            )
            result = self._parse_snowgrid_response(data)
            log_enrichment_call(PATH_SNOWGRID, OUTCOME_OK)
            return result, None
        except (
            httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError,
            ProviderRequestError,
        ) as e:
            # #2302 Scheibe C: ProviderRequestError ergaenzt (Zeitbudget
            # erschoepft, `capped_timeout_or_raise`) -- bleibt fail-soft
            # (#1992 AC-3), aber sichtbar im enrichment_health-Journal.
            log_enrichment_call(PATH_SNOWGRID, OUTCOME_UNAVAILABLE, detail=str(e)[:200])
            return (None, None), e

    def fetch_thunder_signals(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> Dict[int, Optional[float]]:
        """Pflichtteil des Protokolls `providers.base.ThunderSignalProvider`
        (isinstance-Check in `thunder_enrichment._hole_eintraege`) -- der
        eigentliche Datenweg ist der BENANNTE (`fetch_thunder_signals_named`),
        der bei GeoSphere Vorrang hat (#1758, AC-5). Ein Einzelwert-
        Aequivalent zu cape/cin gibt es fachlich nicht, deshalb liefert diese
        Methode bewusst immer nichts."""
        return {}

    def fetch_thunder_signals_named(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> Dict[str, Dict[int, Optional[float]]]:
        """#1758: cape/cin als benannte Gewittersignale, additiv zu DWD.

        Eigener, gekapselter Abruf (Vorbild `fetch_snowgrid`) -- faellt er
        aus (z.B. Punkt ausserhalb des AROME-Gitters, HTTP 400, oder das
        eigene Zeitbudget `THUNDER_FETCH_TIMEOUT_SECONDS` laeuft ab, AC-13),
        bleiben beide Signale leer; die Grundvorhersage ist davon unberuehrt
        (Spec AC-2).

        BEWUSST ohne `self._request()` (kein `@retry`): ein additives,
        best-effort-Signal soll bei einem Fehlschlag SOFORT leer bleiben,
        nicht bis zu 5x mit wachsendem Backoff erneut versuchen -- das
        wuerde das knappe Zeitbudget zunichtemachen (s. Konstante oben).
        """
        params: Dict[str, Any] = {
            "lat_lon": f"{location.latitude},{location.longitude}",
            "parameters": ",".join(CAPE_CIN_PARAMS),
            "output_format": "geojson",
        }
        if start:
            params["start"] = start.strftime("%Y-%m-%dT%H:%M")
        if end:
            params["end"] = end.strftime("%Y-%m-%dT%H:%M")
        url = f"{BASE_URL}{ENDPOINTS['nwp']}?{urlencode(params)}"

        try:
            response = self._client.get(url, timeout=THUNDER_FETCH_TIMEOUT_SECONDS)
            response.raise_for_status()
        except (httpx.HTTPStatusError, httpx.TimeoutException, httpx.RequestError):
            return {"cape": {}, "cin": {}}
        return self._parse_cape_cin_response(response.json(), start)

    def _parse_cape_cin_response(
        self, data: Dict[str, Any], start: Optional[datetime] = None,
    ) -> Dict[str, Dict[int, Optional[float]]]:
        """Ordnet cape/cin-Rohwerte Stunden-Offsets zu -- DIESELBE Konvention
        wie `thunder_enrichment._hole_eintraege` erwartet: Offsets zaehlen ab
        `start` (dem Bezugszeitpunkt, den die aufrufende Reihe vorgibt), NICHT
        ab Index 0 der Antwort (Spec Implementation Details Punkt 4, AC-11).
        Ein `enumerate()`-ab-0-Parser wuerde jeden Wert um genau eine Stunde
        verschieben, ohne dass ein reiner Wertevergleich das zeigt.

        Fehlt `start` (z.B. Direktaufruf ohne Bezugszeitpunkt), gilt der
        erste Zeitstempel der Antwort minus eine Stunde als Ersatzbasis --
        dieselbe "Nullpunkt eine Stunde vor dem ersten Zeitpunkt"-Regel wie
        `thunder_enrichment._bezugszeitpunkt`.
        """
        timestamps = data.get("timestamps", [])
        features = data.get("features", [])
        cape_ergebnis: Dict[int, Optional[float]] = {}
        cin_ergebnis: Dict[int, Optional[float]] = {}
        if not features or not timestamps:
            return {"cape": cape_ergebnis, "cin": cin_ergebnis}

        params = features[0].get("properties", {}).get("parameters", {})
        cape_data = params.get("cape", {}).get("data", [])
        cin_data = params.get("cin", {}).get("data", [])

        if start is not None:
            basis = start
        else:
            erste_ts = datetime.fromisoformat(timestamps[0].replace("Z", "+00:00"))
            basis = erste_ts - timedelta(hours=1)

        for i, ts_str in enumerate(timestamps):
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            offset = int(round((ts - basis).total_seconds() / 3600))
            if i < len(cape_data) and cape_data[i] is not None:
                cape_ergebnis[offset] = cape_data[i]
            if i < len(cin_data) and cin_data[i] is not None:
                cin_ergebnis[offset] = cin_data[i]

        return {"cape": cape_ergebnis, "cin": cin_ergebnis}

    def fetch_nowcast(
        self,
        lat: float,
        lon: float,
    ) -> Optional[NormalizedTimeseries]:
        """
        Fetch NOWCAST short-term forecast (3h ahead).

        Args:
            lat: Latitude
            lon: Longitude

        Returns:
            NormalizedTimeseries

        Raises:
            ProviderRequestError: If the request fails with an HTTP error
                status. The status code is included in the message so
                callers logging ``str(e)`` see it without extra access
                (Issue #1658 Scheibe S2).
        """
        try:
            data = self._request(ENDPOINTS["nowcast"], lat, lon, NOWCAST_PARAMS)
            return self._parse_nowcast_response(data)
        except httpx.HTTPStatusError as e:
            raise ProviderRequestError(
                self.name,
                f"NOWCAST request failed with status {e.response.status_code}",
                status_code=e.response.status_code,
            ) from e

    def _fetch_openmeteo_clouds(
        self, lat: float, lon: float, hours: int = 48,
        elevation_m: Optional[int] = None,
    ) -> Dict[datetime, Tuple[Optional[int], Optional[int], Optional[int]]]:
        """
        Fetch cloud layer data from Open-Meteo API.

        ONLY approved parameters: cloud_cover_low, cloud_cover_mid, cloud_cover_high
        See docs/specs/data_sources.md for governance.

        Args:
            lat: Latitude
            lon: Longitude
            hours: Hours to fetch (default 48)
            elevation_m: Issue #1991 (AC-3) — Wegpunkt-Hoehe, NUR gesetzt wenn
                bekannt (kein Platzhalter-Wert).

        Returns:
            Dict mapping datetime -> (cloud_low, cloud_mid, cloud_high) percentages
        """
        base_url = "https://api.open-meteo.com/v1/forecast"
        # Issue #1991 (N1-Nachbesserung): Koordinaten/Hoehe ueber den
        # EINZIGEN produktiven Erbauer aus openmeteo.py -- kein eigener
        # Dict-/Zuweisungs-Aufbau mehr an dieser Stelle (AST-Waechter
        # tests/test_openmeteo_callsite_elevation_guard.py).
        from providers.openmeteo import _koordinaten_params

        params = _koordinaten_params(lat, lon, elevation_m)
        params["hourly"] = "cloud_cover_low,cloud_cover_mid,cloud_cover_high"
        params["timezone"] = "Europe/Vienna"
        params["forecast_hours"] = hours

        # Issue #338: jeden ausgehenden Open-Meteo-Clouds-Abruf zählen
        # (source="geosphere_clouds"). Fail-soft, kein Verhaltenswandel.
        from providers.call_log import log_api_call

        responded = False
        try:
            response = self._client.get(base_url, params=params, timeout=10.0)
            responded = True
            log_api_call(base_url, response.status_code)
            response.raise_for_status()
            data = response.json()

            hourly = data.get("hourly", {})
            times = hourly.get("time", [])
            cloud_low = hourly.get("cloud_cover_low", [])
            cloud_mid = hourly.get("cloud_cover_mid", [])
            cloud_high = hourly.get("cloud_cover_high", [])

            result: Dict[datetime, Tuple[Optional[int], Optional[int], Optional[int]]] = {}
            for i, time_str in enumerate(times):
                # Parse time (format: "2025-12-28T09:00")
                dt = datetime.fromisoformat(time_str)
                # Issue #1345: Open-Meteo liefert lokale Wiener Zeit (Request
                # fragt `timezone=Europe/Vienna` ab, Zeile 371). Die frühere
                # Hartkodierung `timezone(timedelta(hours=1))` war im Sommer
                # (CEST = UTC+2) eine Stunde falsch. ZoneInfo kennt die
                # tatsächliche DST-Regel für Wien.
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=ZoneInfo("Europe/Vienna")).astimezone(
                        timezone.utc
                    )

                low = int(cloud_low[i]) if i < len(cloud_low) and cloud_low[i] is not None else None
                mid = int(cloud_mid[i]) if i < len(cloud_mid) and cloud_mid[i] is not None else None
                high = int(cloud_high[i]) if i < len(cloud_high) and cloud_high[i] is not None else None

                result[dt] = (low, mid, high)

            return result

        except Exception as e:
            # Issue #338: Request-Fehler vor Response (kein Status) eigens
            # protokollieren; nach erfolgreichem get() ist bereits geloggt.
            if not responded:
                log_api_call(base_url, None, error=str(e))
            # Silently fail - cloud layers are optional
            return {}

    def fetch_combined(
        self,
        lat: float,
        lon: float,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        include_snow: bool = True,
        include_cloud_layers: bool = True,
        elevation_m: Optional[float] = None,
    ) -> NormalizedTimeseries:
        """
        Fetch combined forecast with optional snow and cloud layer data.

        Combines AROME forecast with SNOWGRID snow depth and Open-Meteo cloud layers.

        Args:
            lat: Latitude
            lon: Longitude
            start: Start time
            end: End time
            include_snow: Whether to include SNOWGRID data
            include_cloud_layers: Whether to include Open-Meteo cloud layers
            elevation_m: Issue #1991 (F003) — Wegpunkt-Hoehe, wird an den
                Open-Meteo-Wolken-Abruf (`_fetch_openmeteo_clouds`)
                durchgereicht, NUR wenn bekannt.

        Returns:
            NormalizedTimeseries with all available data
        """
        # #2302 Scheibe C: EINE gemeinsame Serienfrist fuer NWP + SNOWGRID --
        # sonst bekaeme SNOWGRID ueber den `before`-Hook-Vorgabewert ein
        # frisches 180s-Fenster statt der verbleibenden Restzeit.
        deadline_at = time.monotonic() + self._fetch_deadline_seconds()

        # Get main forecast
        ts = self.fetch_nwp_forecast(lat, lon, start, end, deadline_at=deadline_at)

        # Enrich with snow data if requested
        if include_snow and ts.data:
            try:
                snow_depth_cm, swe_kgm2 = self.fetch_snowgrid(lat, lon, deadline_at=deadline_at)
            except Exception as e:
                from providers.enrichment_health import (
                    OUTCOME_UNAVAILABLE, PATH_SNOWGRID, log_enrichment_call,
                )
                log_enrichment_call(
                    PATH_SNOWGRID, OUTCOME_UNAVAILABLE, detail=f"combined:{e}"[:200],
                )
                snow_depth_cm, swe_kgm2 = None, None
            if snow_depth_cm is not None:
                # Add snow depth to all data points (it's a snapshot)
                for dp in ts.data:
                    dp.snow_depth_cm = snow_depth_cm
                    dp.swe_kgm2 = swe_kgm2

        # Enrich with cloud layer data from Open-Meteo (ONLY approved parameters)
        if include_cloud_layers and ts.data:
            hours = len(ts.data)
            cloud_data = self._fetch_openmeteo_clouds(
                lat, lon, hours, elevation_m=elevation_m
            )
            if cloud_data:
                for dp in ts.data:
                    # Find matching hour (ignore minutes/seconds)
                    dp_hour = dp.ts.replace(minute=0, second=0, microsecond=0)
                    # Try both with and without timezone for matching
                    clouds = cloud_data.get(dp_hour)
                    if clouds is None:
                        # Try naive datetime match
                        dp_naive = dp_hour.replace(tzinfo=None)
                        for cloud_ts, cloud_vals in cloud_data.items():
                            if cloud_ts.replace(tzinfo=None) == dp_naive:
                                clouds = cloud_vals
                                break
                    if clouds:
                        dp.cloud_low_pct, dp.cloud_mid_pct, dp.cloud_high_pct = clouds

        return ts

    def _parse_nwp_response(self, data: Dict[str, Any]) -> NormalizedTimeseries:
        """Parse NWP (AROME) API response into NormalizedTimeseries."""
        timestamps = data.get("timestamps", [])
        features = data.get("features", [])

        if not features:
            raise ValueError("No data in GeoSphere NWP response")

        feature = features[0]
        props = feature.get("properties", {})
        params = props.get("parameters", {})

        # Build metadata
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="AROME",
            run=datetime.now(timezone.utc),  # API doesn't provide run time directly
            grid_res_km=2.5,
            interp="bilinear",
        )

        # Extract parameter data arrays
        t2m = params.get("t2m", {}).get("data", [])
        u10m = params.get("u10m", {}).get("data", [])
        v10m = params.get("v10m", {}).get("data", [])
        ugust = params.get("ugust", {}).get("data", [])
        vgust = params.get("vgust", {}).get("data", [])
        rr_acc = params.get("rr_acc", {}).get("data", [])
        snow_acc = params.get("snow_acc", {}).get("data", [])
        snowlmt = params.get("snowlmt", {}).get("data", [])
        tcc = params.get("tcc", {}).get("data", [])
        rh2m = params.get("rh2m", {}).get("data", [])
        sp = params.get("sp", {}).get("data", [])

        # Build data points
        data_points: List[ForecastDataPoint] = []
        prev_rr = 0.0

        for i, ts_str in enumerate(timestamps):
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))

            # Get values with safe indexing
            temp = t2m[i] if i < len(t2m) else None
            u = u10m[i] if i < len(u10m) else 0
            v = v10m[i] if i < len(v10m) else 0
            ug = ugust[i] if i < len(ugust) else 0
            vg = vgust[i] if i < len(vgust) else 0
            rr = rr_acc[i] if i < len(rr_acc) else 0
            snow = snow_acc[i] if i < len(snow_acc) else 0
            slmt = snowlmt[i] if i < len(snowlmt) else None
            cloud = tcc[i] if i < len(tcc) else None
            rh = rh2m[i] if i < len(rh2m) else None
            pressure = sp[i] if i < len(sp) else None

            # Calculate derived values
            wind_kmh = _vector_to_speed_kmh(u or 0, v or 0)
            wind_dir = _vector_to_direction(u or 0, v or 0) if (u or v) else None
            gust_kmh = _vector_to_speed_kmh(ug or 0, vg or 0)

            # Precipitation rate (difference from previous accumulated)
            precip_1h = (rr or 0) - prev_rr
            prev_rr = rr or 0

            # Wind chill: AC-8 (Fix #1887 E6 Scheibe A) -- Geosphere liefert
            # hier einen BERECHNETEN Wert nach der nordamerikanischen
            # Windchill-Formel, gueltig nur fuer T <= 10 °C (s. Docstring
            # _calculate_wind_chill) -- fachlich etwas anderes als
            # Open-Meteos 'apparent_temperature'.
            wind_chill = None
            if temp is not None and ist_positiv(wind_kmh):
                wind_chill = _calculate_wind_chill(temp, wind_kmh)

            # Pressure conversion Pa -> hPa
            pressure_hpa = round(pressure / 100, 1) if pressure is not None else None

            # Cloud cover: API returns 0-1, convert to 0-100
            cloud_pct = int(cloud * 100) if cloud is not None else None

            dp = ForecastDataPoint(
                ts=ts,
                t2m_c=round(temp, 1) if temp is not None else None,
                wind10m_kmh=wind_kmh,
                wind_direction_deg=wind_dir,
                gust_kmh=gust_kmh,
                precip_1h_mm=round(precip_1h, 1) if ist_positiv(precip_1h) else 0,
                precip_rate_mmph=round(precip_1h, 1) if ist_positiv(precip_1h) else 0,
                cloud_total_pct=cloud_pct,
                humidity_pct=int(rh) if rh is not None else None,
                pressure_msl_hpa=pressure_hpa,
                snow_new_acc_cm=round((snow or 0) / 10, 1),
                snowfall_limit_m=int(slmt) if slmt is not None else None,
                wind_chill_c=wind_chill,
            )
            data_points.append(dp)

        return NormalizedTimeseries(meta=meta, data=data_points)

    def _parse_snowgrid_response(
        self, data: Dict[str, Any]
    ) -> Tuple[Optional[float], Optional[float]]:
        """Parse SNOWGRID response for snow depth and SWE."""
        features = data.get("features", [])
        if not features:
            return None, None

        props = features[0].get("properties", {})
        params = props.get("parameters", {})

        # Get latest values
        snow_depth_data = params.get("snow_depth", {}).get("data", [])
        swe_data = params.get("swe_tot", {}).get("data", [])

        snow_depth_m = snow_depth_data[-1] if snow_depth_data else None
        swe = swe_data[-1] if swe_data else None

        # Convert m to cm
        snow_depth_cm = round(snow_depth_m * 100, 1) if snow_depth_m is not None else None

        return snow_depth_cm, swe

    def _parse_nowcast_response(self, data: Dict[str, Any]) -> NormalizedTimeseries:
        """Parse NOWCAST API response."""
        timestamps = data.get("timestamps", [])
        features = data.get("features", [])

        if not features:
            raise ValueError("No data in GeoSphere NOWCAST response")

        feature = features[0]
        props = feature.get("properties", {})
        params = props.get("parameters", {})

        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="NOWCAST",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="bilinear",
        )

        t2m = params.get("t2m", {}).get("data", [])
        ff = params.get("ff", {}).get("data", [])
        fx = params.get("fx", {}).get("data", [])
        rr = params.get("rr", {}).get("data", [])
        pt = params.get("pt", {}).get("data", [])
        rh = params.get("rh2m", {}).get("data", [])

        data_points: List[ForecastDataPoint] = []

        for i, ts_str in enumerate(timestamps):
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))

            temp = t2m[i] if i < len(t2m) else None
            wind = ff[i] if i < len(ff) else None
            gust = fx[i] if i < len(fx) else None
            precip = rr[i] if i < len(rr) else None
            ptype = pt[i] if i < len(pt) else None
            humidity = rh[i] if i < len(rh) else None

            wind_kmh = round(wind * 3.6, 1) if wind is not None else None
            gust_kmh = round(gust * 3.6, 1) if gust is not None else None

            dp = ForecastDataPoint(
                ts=ts,
                t2m_c=round(temp, 1) if temp is not None else None,
                wind10m_kmh=wind_kmh,
                gust_kmh=gust_kmh,
                precip_1h_mm=round(precip, 1) if precip is not None else None,
                humidity_pct=int(humidity) if humidity is not None else None,
                precip_type=_precip_type_from_code(ptype),
            )
            data_points.append(dp)

        return NormalizedTimeseries(meta=meta, data=data_points)
