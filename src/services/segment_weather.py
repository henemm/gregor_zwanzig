"""
Segment weather service - fetches weather for GPX trip segments.

Wraps ForecastService to provide weather data for TripSegment objects
from Story 1 (GPX Upload & Segment-Planung).

SPEC: docs/specs/modules/segment_weather.md v1.0
"""
from __future__ import annotations

import copy
import inspect
from datetime import datetime, time, timedelta, timezone
from typing import TYPE_CHECKING, Optional

import logging

from app.config import Location
from app.day_window import display_end_time
from app.debug import DebugBuffer
from app.models import SegmentWeatherData, SegmentWeatherSummary, TripSegment

from dataclasses import dataclass, replace

from services.single_flight import SingleFlight

logger = logging.getLogger(__name__)

# Issue #1539 S2: Single-flight je (Cache, Bucket+Fenster). Wartezeit der
# Mitflieger = Providerfrist (60 s Open-Meteo, 180 s Geosphere) + Puffer;
# danach holen sie selbst ab (fail-open). Zur Aufrufzeit gelesen.
SEGMENT_FLIGHT_WAIT_TIMEOUT_S = 200.0
_FLIGHTS = SingleFlight()


@dataclass
class _Raw:
    """Ergebnis eines Flugs: NUR Rohdaten, nie Aggregat/Identitaet/Nutzer."""

    kind: str  # "ok" | "hit" | "throttled"
    timeseries: "Optional[NormalizedTimeseries]" = None
    fetched_at: Optional[datetime] = None

if TYPE_CHECKING:
    from app.models import NormalizedTimeseries
    from providers.base import WeatherProvider
    from services.weather_cache import WeatherCacheService


def nimmt_ergaenzen_bis(abruf) -> bool:
    """Issue #3904: kennt ``abruf`` (``fetch_forecast`` eines Anbieters bzw.
    ``_fetch_weather`` eines Zeitplaners) den Parameter ``ergaenzen_bis``? Nur
    Open-Meteo ergaenzt hinter dem Modellende (ADR-0141); andere Anbieter und
    Stellvertreter mit fester Signatur bekommen ihn nicht."""
    try:
        return "ergaenzen_bis" in inspect.signature(abruf).parameters
    except (TypeError, ValueError):
        return False


class SegmentWeatherService:
    """
    Service for fetching weather forecasts for trip segments.

    Wraps existing provider infrastructure to fetch weather data
    for segment coordinates and time windows.

    Example:
        >>> from providers.base import get_provider
        >>> provider = get_provider("geosphere")
        >>> service = SegmentWeatherService(provider)
        >>> segment = TripSegment(...)  # From Story 1
        >>> weather = service.fetch_segment_weather(segment)
        >>> print(f"Provider: {weather.provider}")
    """

    def __init__(
        self,
        provider: "WeatherProvider",
        cache: Optional["WeatherCacheService"] = None,
        debug: Optional[DebugBuffer] = None,
    ) -> None:
        """
        Initialize with a weather provider.

        Args:
            provider: Weather data provider
            cache: Optional weather cache (default: create new)
            debug: Optional debug buffer for logging
        """
        self._provider = provider
        self._debug = debug if debug is not None else DebugBuffer()

        # Initialize cache (Feature 2.4). Issue #1329: default is now the
        # PROCESS-WIDE shared singleton (10min TTL) instead of a fresh
        # per-instance cache -- every caller used to build its own
        # SegmentWeatherService with cache=None, so nothing was ever
        # actually shared. Explicit injection still overrides it (tests).
        if cache is None:
            from services.weather_cache import get_shared_weather_cache
            cache = get_shared_weather_cache()
        self._cache = cache

    @property
    def provider_name(self) -> str:
        """Name of the underlying weather provider."""
        return self._provider.name

    def fetch_segment_weather(
        self,
        segment: TripSegment,
        enrich_ensemble: bool = True,
        enrich_snow: bool = True,
        priority: str = "user_briefing",
        user_id: Optional[str] = None,
        ergaenzen_bis: Optional[datetime] = None,
    ) -> SegmentWeatherData:
        """
        Fetch weather forecast for a trip segment.

        Algorithm (updated for Issue #1329, Adversary-Fund F001):
        -1. Resolve model_id (part of the cache bucket)
        0. Check shared cache for a RAW timeseries whose window COVERS this
           segment's window (Feature 2.4 + Issue #1329 Teil 1). The cache
           never stores a derived SegmentWeatherData -- identity and
           aggregate are ALWAYS computed here, from THIS segment, never
           taken from another caller's cached result (F001 fix).
        0b. Check forecast budget gate on cache miss (Issue #1329 Teil 2)
        1. Validate segment time window (start < end)
        2. Extract coordinates from segment.start_point
        3. Create Location object
        4. Call provider.fetch_forecast(location, start, end)
        5. Store raw timeseries in cache (Feature 2.4)
        6. Aggregate metrics over THIS segment's own window (2.2a + 2.2b)
        7. Return SegmentWeatherData

        Args:
            segment: Trip segment with coordinates and time window
            enrich_ensemble: If True (default), let provider enrich with
                ensemble-spread confidence; if False, skip ensemble-API call
                (Bug #288 — alert-checks must not consume daily quota).
            enrich_snow: If True (default), let provider fill-only-enrich
                Alpen-Orte with SNOWGRID-Schnee (Epic #1301 A3); if False,
                skip the SNOWGRID call (alert-checks).
            user_id: Nutzerkennung fuer den Budget-Topf je Nutzer (Issue
                #2387). `None` = unattributiert: der Aufruf zaehlt nur in
                den globalen Topf und wird ab der Schwelle seiner
                Prioritaet gedrosselt wie vor #2387.
            priority: Verbrauchsbudget-Prioritaet (Issue #1329):
                "user_briefing" (default, NIE gedrosselt), "alert_check"
                (gedrosselt ab 95% Tagesbudget) oder "polling" (ab 80%).
                Rueckwaertskompatibler Default schuetzt alle bestehenden
                Aufrufer, die priority nicht kennen.
            ergaenzen_bis: Issue #3904 (nur Trip-Ausblick): die Modellende-
                Ergaenzung greift bis hierhin statt bis ``segment.end_time``
                (an den Anbieter, sofern er den Parameter kennt). Gecacht wird
                das Fenster bis dorthin; aggregiert wird weiter nur ueber das
                Segment. ``None`` = wie bisher.

        Returns:
            SegmentWeatherData with populated metrics, ALWAYS carrying
            THIS segment's own identity and an aggregate computed ONLY over
            THIS segment's own window (Adversary-Fund F001 fix -- even on a
            cache hit against a wider cached window). Bei Budget-Drosselung
            (Issue #1329): has_error=True, error_message="budget_throttled".

        Raises:
            ProviderRequestError: If the provider request fails
            ValueError: If segment time window is invalid
        """
        from services.forecast_budget import ForecastBudgetGate, wirksame_prioritaet
        from providers.base import ProviderRequestError

        # Issue #2961 (ADR-0117): innerhalb einer interaktiven Anfrage
        # (Vergleich, Etappenwetter, Vorschau) bucht jeder Abruf interaktiv.
        priority = wirksame_prioritaet(priority)

        # Issue #2387: die Kennung entscheidet, WEN eine erreichte Schwelle
        # trifft. `None` heisst ausdruecklich "unattributiert" -- dann gilt
        # das Bestandsverhalten (drosseln ab Schwelle), nie eine Befreiung.
        budget_gate = ForecastBudgetGate(user_id)
        # Issue #3904: nur ein Anbieter, der die Grenze kennt, bekommt sie; der
        # Cache-Eintrag behauptet sie nur dann (sonst bediente er den Ausblick).
        if ergaenzen_bis is not None and not nimmt_ergaenzen_bis(self._provider.fetch_forecast):
            ergaenzen_bis = None
        bis = {"bis": ergaenzen_bis} if ergaenzen_bis is not None else {}

        # Step -1: Modellkennung VOR dem Cache-Zugriff bestimmen (Issue
        # #1329): der Cache-Schluessel muss das Modell einschliessen, sonst
        # koennten zwei Orte mit unterschiedlichem Modell denselben
        # Schluessel treffen und Daten des falschen Modells liefern.
        model_id = self._resolve_model_id(
            segment.start_point.lat, segment.start_point.lon
        )

        # Step 0: Check shared cache for a covering RAW timeseries (Feature
        # 2.4 + Issue #1329 Teil 1). NEVER returns a cached SegmentWeatherData
        # (Adversary-Fund F001) -- aggregation always happens below, for
        # THIS segment.
        cached = self._cache.get(segment, enrich_ensemble, enrich_snow, model_id, **bis)
        if cached is not None:
            self._debug.add("weather.cache: HIT (raw timeseries)")
            budget_gate.record_cache_hit()
            return self._aggregate_for_segment(
                segment, cached.timeseries, fetched_at=cached.cached_at,
                cache_hit=True,
            )

        # Issue #1539 S2: Single-flight um Miss -> Fetch -> Put. Nur der Leader
        # ruft den Provider; Wartende bekommen die ROHE Zeitreihe aus dem Flug
        # (nie Aggregat/Identitaet des Leaders) und aggregieren selbst.
        args = (segment, enrich_ensemble, enrich_snow, priority, budget_gate, model_id,
                ergaenzen_bis)

        def leader_fn() -> "_Raw":
            current = self._cache.get(segment, enrich_ensemble, enrich_snow, model_id, **bis)
            if current is not None:  # ein Vorgaenger-Flug hat gerade geschrieben
                return _Raw("hit", current.timeseries, current.cached_at)
            return self._load_raw(*args)

        key = (id(self._cache), self._cache.flight_key(
            segment, enrich_ensemble, enrich_snow, model_id, **bis))
        res = _FLIGHTS.run(key, leader_fn, wait_timeout_s=SEGMENT_FLIGHT_WAIT_TIMEOUT_S)

        if res.error is not None:
            if isinstance(res.error, ProviderRequestError):
                # Derselbe Fehler fuer Leader UND Wartende, kein zweiter Retry-Zyklus.
                return self._provider_error_result(segment, res.error)
            if res.is_leader:
                raise res.error  # z.B. ValueError aus _validate_segment
        if res.is_leader:
            return self._result_from_raw(segment, res.value, budget_gate, shared=False)
        if res.error is None and not res.timed_out and res.value.kind != "throttled":
            return self._result_from_raw(segment, res.value, budget_gate, shared=True)
        # Fail-open: Flug gescheitert/zu lang, oder Leader gedrosselt (andere
        # Prioritaet moeglich) -- selbst versuchen, ohne Flug.
        try:
            raw = self._load_raw(*args)
        except ProviderRequestError as e:
            return self._provider_error_result(segment, e)
        return self._result_from_raw(segment, raw, budget_gate, shared=False)

    def _load_raw(
        self, segment: TripSegment, enrich_ensemble: bool, enrich_snow: bool,
        priority: str, budget_gate, model_id: str,
        ergaenzen_bis: Optional[datetime] = None,
    ) -> "_Raw":
        """Miss -> validate -> reserve -> fetch -> put (RAW). Raises
        ValueError (Validierung) / ProviderRequestError."""
        self._debug.add("weather.cache: MISS - fetching from provider")
        budget_gate.record_cache_miss()

        # Step 1: Validierung VOR der Buchung (Issue #1539): ein Validierungs-
        # fehler darf keinen Call buchen.
        self._validate_segment(segment)

        # Step 0b: Verbrauchsbudget atomar pruefen+buchen (Issue #1329 Teil 2
        # + #1539 S1b) -- NUR bei Cache-Miss, ein Hit verbraucht kein Kontingent.
        if not budget_gate.reserve(priority):
            self._debug.add(f"budget.throttled: priority={priority}")
            # ADR-0117: die markierte Anfrage erfaehrt davon (Vorschau -> 429,
            # Handversand/Befehl -> Abbruch vor jeder Zustellung).
            from services.forecast_budget import melde_drosselung
            melde_drosselung()
            return _Raw("throttled")

        # Step 2 & 3: Log segment info and create Location
        self._debug.add(f"segment: {segment.segment_id}")
        self._debug.add(
            f"coords: {segment.start_point.lat:.4f}N, {segment.start_point.lon:.4f}E"
        )
        self._debug.add(
            f"time: {segment.start_time.isoformat()} - {segment.end_time.isoformat()}"
        )
        self._debug.add(f"duration: {segment.duration_hours:.1f}h")
        location = Location(
            latitude=segment.start_point.lat,
            longitude=segment.start_point.lon,
            name=f"Segment {segment.segment_id}",
            elevation_m=round(segment.start_point.elevation_m)
            if segment.start_point.elevation_m is not None
            else None,
        )

        # Step 4: Fetch weather data (WEATHER-04: ProviderRequestError propagates)
        timeseries = self._provider.fetch_forecast(
            location,
            start=segment.start_time,
            end=segment.end_time,
            enrich_ensemble=enrich_ensemble,
            enrich_snow=enrich_snow,
            **({"ergaenzen_bis": ergaenzen_bis} if ergaenzen_bis is not None else {}),
        )

        # Step 5: Log provider response, store RAW timeseries in cache
        # (Feature 2.4 + Issue #1329 Teil 1, F001 fix: never the derived
        # SegmentWeatherData).
        self._debug.add(f"forecast.points: {len(timeseries.data)}")
        self._debug.add(f"forecast.model: {timeseries.meta.model}")
        # Issue #1991: angeforderte vs. vom Provider gemeldete Hoehe.
        self._debug.add(
            f"elevation: angefordert={location.elevation_m} "
            f"gemeldet={timeseries.meta.model_elevation_m}"
        )
        fetched_at = datetime.now(timezone.utc)
        # Issue #2234: eine erfolgreiche, aber LEERE Reihe wird nicht gecacht --
        # sonst bediente sie 10 Minuten lang jeden Folgeaufruf ohne Daten.
        if timeseries.data:
            self._cache.put(segment, timeseries, enrich_ensemble, enrich_snow, model_id,
                            **({"bis": ergaenzen_bis} if ergaenzen_bis is not None else {}))
        return _Raw("ok", timeseries, fetched_at)

    def _result_from_raw(
        self, segment: TripSegment, raw: "_Raw", budget_gate, shared: bool
    ) -> SegmentWeatherData:
        """Step 6+7: aggregiert ueber das EIGENE Fenster dieses Segments.
        ``shared`` (Wartender) oder ``raw.kind == "hit"`` bucht einen Cache-Hit
        auf dem EIGENEN Gate; der Fetch-Leader hat Miss und Call bereits gebucht."""
        if raw.kind == "throttled":
            return SegmentWeatherData(
                segment=segment,
                timeseries=None,
                aggregated=SegmentWeatherSummary(),
                fetched_at=datetime.now(timezone.utc),
                provider=self._provider.name,
                has_error=True,
                error_message="budget_throttled",
            )
        hit = shared or raw.kind == "hit"
        if hit:
            budget_gate.record_cache_hit()
        return self._aggregate_for_segment(
            segment, raw.timeseries, fetched_at=raw.fetched_at, cache_hit=hit
        )

    def _provider_error_result(self, segment: TripSegment, e: Exception) -> SegmentWeatherData:
        logger.error(f"Provider failed for segment {segment.segment_id}: {e}")
        self._debug.add(f"provider.error: {e}")
        return SegmentWeatherData(
            segment=segment,
            timeseries=None,
            aggregated=SegmentWeatherSummary(),
            fetched_at=datetime.now(timezone.utc),
            provider=self._provider.name,
            has_error=True,
            error_message=str(e),
        )

    def _aggregate_for_segment(
        self,
        segment: TripSegment,
        timeseries: "NormalizedTimeseries",
        fetched_at: datetime,
        cache_hit: bool = False,
    ) -> SegmentWeatherData:
        """Filtert eine (moeglicherweise breitere, gecachte) Zeitreihe auf
        GENAU dieses Segment-Fenster und aggregiert NUR darueber (Issue
        #1329, Adversary-Fund F001-Fix): Identitaet (`segment`) und Aggregat
        entstehen bei JEDEM Aufruf hier, beim aufrufenden Segment -- nie aus
        einem fremden Cache-Kontext (weder Trip- noch Compare-Identitaet
        sickert je in einen anderen Aufrufer)."""
        # Issue #3891: der Cache haelt Rohwerte (ADR-0018). Jeder Abruf, auch
        # Mitwartende des Single-Flight, bekommt eine eigene Kopie, weil
        # `_apply_ensemble_spreads` die Punkte in-place aendert.
        timeseries = copy.deepcopy(timeseries)

        # OpenMeteo returns full-day (24h) data; aggregation must use only
        # segment hours. Unfiltered timeseries is kept for table display.
        # Issue #1334: Vergleich ueber volle Zeitstempel (geflooret auf die
        # Stunde) statt nur die Stundenzahl -- der fruehere reine
        # Stunden-Wraparound-Vergleich zog faelschlich gleiche Uhrzeiten von
        # JEDEM Tag der Zeitreihe (falsche Min/Max bei Segmenten ueber
        # Mitternacht). Issue #1345: `dp.ts` ist seit
        # `ForecastDataPoint.__post_init__` immer naive UTC;
        # `start_floor`/`end_floor` werden hier zusaetzlich auf naive UTC
        # gebracht, damit der Vergleich funktioniert, unabhaengig davon ob
        # der liefernde Provider aware oder naive Zeitstempel produziert.
        # Adversary-Fund F001: ein aware Segment-Zeitstempel mit tzinfo !=
        # UTC (z.B. +02:00) muss ERST nach UTC konvertiert werden, bevor
        # tzinfo gestrippt wird -- ein reines .replace(tzinfo=None) wuerde
        # die lokale Uhrzeit als UTC missdeuten und falsche Stunden
        # zuordnen (analog zu app/models.py:155).
        # Issue #2020 Scheibe 2: die Filterung wohnt seither in
        # `app.day_window.segment_window_points()` -- verhaltensgleich zum
        # bisherigen Inline-Filter (Bug #806 Exklusiv-Ende, Bug #856
        # Punkttreffer bei Segmenten unter einer Stunde), aber GETEILT mit
        # `weather_change_detection._precip_remaining()`. Grund: der
        # Abweichungsalarm zieht seine Restmenge von der hier gebildeten
        # Fenster-Gesamtmenge ab; zwei getrennte Filter liessen die Differenz
        # driften (Befunde F001/F005, s. Docstring dort).
        from app.day_window import segment_window_points
        filtered_data = segment_window_points(
            segment.start_time, segment.end_time, timeseries.data,
        )
        from app.models import NormalizedTimeseries as NTS
        filtered_ts = NTS(meta=timeseries.meta, data=filtered_data)
        self._debug.add(f"filtered.points: {len(filtered_data)} (of {len(timeseries.data)})")

        # Compute basis + extended metrics from FILTERED timeseries
        from services.weather_metrics import WeatherMetricsService

        metrics_service = WeatherMetricsService(debug=self._debug)
        # Issue #1468 (E2): die Beginn-Felder sind ORTSZEIT-Groessen im
        # TAGESFENSTER DIESES TRIPS -- sonst nennt der Alarm eine andere
        # Stunde als das Briefing. Die Zone kommt aus den Segment-Koordinaten
        # ueber denselben einen Aufloeser wie ueberall sonst
        # (`resolve_location_tz`, #1378 E3), die Fenstergrenzen VOM SEGMENT
        # (`trip_segments.convert_trip_to_segments()` setzt sie aus
        # `trip.report_config`) ueber die EINE Aufloesungsstelle
        # `resolve_configured_window()` (ADR-0035): fehlende oder ungueltige
        # Werte fallen dort auf den Default 4-19 zurueck, `start > end` bleibt
        # ein gueltiges Fenster ueber Mitternacht (#1361/#1372 S1b).
        #
        # Warum am SEGMENT und nicht als Parameter dieser Methode: Briefing-/
        # Anker-Pfad und Alarm-Pfad benutzen dieselben Segmente. Traegt das
        # Segment das Fenster, koennen die beiden Vergleichsseiten gar nicht
        # mit verschiedenen Fenstern rechnen -- ein Alarm, der allein aus der
        # Fensterwahl entsteht, ist damit strukturell ausgeschlossen statt an
        # jeder Aufrufstelle per Disziplin.
        #
        # Der Segment-Vorschnitt oben ersetzt den Fensterschnitt NICHT -- die
        # Etappengrenzen folgen den Gehzeiten, nicht dem Fenster.
        #
        # Issue #2015 (C5-14): Rechenpfad, keine Anzeige -- ein UTC-Rueckfall
        # bliebe hier unsichtbar (kein ``local_stamp()``). Deshalb
        # ``first_resolvable_tz`` mit Label: der Rueckfall wird entprellt
        # protokolliert statt still hingenommen.
        from app.day_window import resolve_configured_window
        from utils.timezone import first_resolvable_tz
        window_start, window_end = resolve_configured_window(
            segment.day_window_start_hour, segment.day_window_end_hour,
        )
        basis_summary = metrics_service.compute_basis_metrics(
            filtered_ts,
            tz=first_resolvable_tz([segment.start_point], context_label="segment_weather"),
            day_window_start_hour=window_start, day_window_end_hour=window_end,
        )
        extended_summary = metrics_service.compute_extended_metrics(filtered_ts, basis_summary)

        # Issue #2030: Vorhersage-Mitschnitt. Diese Stelle ist die EINZIGE, die
        # Cache-Treffer und frischen Abruf gleichermassen durchlaeuft und alle
        # alarm-/briefingrelevanten Konsumenten sieht. Eigenes try/except
        # ZUSAETZLICH zum fail-soft im Writer -- es faengt auch einen
        # Importfehler ab (Muster radar_service.py:727).
        # Issue #2581: Provider mit Cache-Namensraum (FixtureProvider, Demo)
        # liefern Beispielwerte -- die gehoeren NICHT ins Prognose-Archiv.
        if not getattr(self._provider, "cache_namespace", None):
            try:
                from services.forecast_capture import capture_segment_forecast
                capture_segment_forecast(
                    segment=segment, aggregated=extended_summary,
                    fetched_at=fetched_at, cache_hit=cache_hit,
                    provider=self._provider.name,
                    model=self._resolve_model_id(
                        segment.start_point.lat, segment.start_point.lon
                    ),
                )
            except Exception:
                pass  # Diagnose darf Briefing und Alarm NIE beeintraechtigen

        return SegmentWeatherData(
            segment=segment,
            timeseries=timeseries,
            aggregated=extended_summary,
            fetched_at=fetched_at,
            provider=self._provider.name,
        )

    def _resolve_model_id(self, lat: float, lon: float) -> str:
        """Modellkennung fuer den Cache-Schluessel (Issue #1329 Teil 1.2).

        Nutzt, falls vorhanden, `select_model()` des BEREITS injizierten
        Providers (`self._provider`) -- KEINE Wegwerf-Instanz. Bislang
        implementiert nur `OpenMeteoProvider.select_model()`
        (`providers/openmeteo.py:411`), eine reine Funktion der Koordinate
        ohne Netzzugriff. Provider ohne diese Methode (z.B. GeoSphereProvider,
        Test-Fakes) fallen auf den Provider-Namen zurueck:
        unterscheidet ausreichend zwischen Anbietern, auch wenn er innerhalb
        eines Anbieters keine Modellvarianten kennt (Tech-Lead-Entscheidung
        2026-07-20, ersetzt die urspruengliche Spec-Vorgabe eines direkten
        Modul-Imports von `select_model`, das tatsaechlich eine
        Instanzmethode ist).

        Issue #2581: Traegt der Provider ein nicht leeres Merkmal
        `cache_namespace`, wird es vorangestellt (`"<ns>:<model_id>"`). Der
        FixtureProvider meldet sich bewusst als `"openmeteo"` und kollidierte
        ohne Namensraum mit dem Open-Meteo-Rueckfall -- Demo-Beispielwerte
        und echte Werte haetten sich Cache-Eintrag und Single-Flight geteilt.
        Der Cache-Schluessel traegt keinen Provider, daher steht der
        Namensraum im `model_id`-Teil. Die `user_id` steht weiterhin NICHT im
        Schluessel: Wetter ist nutzerneutral, getrennt wird nach Datenquelle.
        Ohne Namensraum ist die Rueckgabe unveraendert.
        """
        select_model = getattr(self._provider, "select_model", None)
        if callable(select_model):
            model_id, _, _ = select_model(lat, lon)
        else:
            model_id = self._provider.name
        namespace = getattr(self._provider, "cache_namespace", None)
        if namespace:
            return f"{namespace}:{model_id}"
        return model_id

    def _validate_segment(self, segment: TripSegment) -> None:
        """
        Validate segment data.

        Checks:
        - start_time and end_time are timezone-aware UTC (ERROR if not)
        - start_time < end_time (ERROR if not)
        - coordinates in valid ranges (ERROR if not)
        - elevation in valid ranges (ERROR if not)
        - end_time in future (WARNING if past, but allow)

        Raises:
            ValueError: If segment data is invalid
        """
        # Validate timezone-aware UTC datetimes
        if segment.start_time.tzinfo is None:
            raise ValueError(
                f"start_time must be timezone-aware, got naive datetime: "
                f"{segment.start_time}"
            )
        if segment.start_time.tzinfo != timezone.utc:
            raise ValueError(
                f"start_time must be UTC, got: {segment.start_time.tzinfo}"
            )
        if segment.end_time.tzinfo is None:
            raise ValueError(
                f"end_time must be timezone-aware, got naive datetime: "
                f"{segment.end_time}"
            )
        if segment.end_time.tzinfo != timezone.utc:
            raise ValueError(
                f"end_time must be UTC, got: {segment.end_time.tzinfo}"
            )

        # Validate time window order
        if segment.start_time >= segment.end_time:
            raise ValueError(
                f"Invalid segment time window: "
                f"start ({segment.start_time}) >= end ({segment.end_time})"
            )

        # Validate coordinates (geographic ranges)
        for point_name, point in [
            ("start_point", segment.start_point),
            ("end_point", segment.end_point),
        ]:
            if not (-90.0 <= point.lat <= 90.0):
                raise ValueError(
                    f"Invalid {point_name} latitude: {point.lat} "
                    f"(must be -90.0 to 90.0)"
                )
            if not (-180.0 <= point.lon <= 180.0):
                raise ValueError(
                    f"Invalid {point_name} longitude: {point.lon} "
                    f"(must be -180.0 to 180.0)"
                )

        # Validate elevation (if provided)
        for point_name, point in [
            ("start_point", segment.start_point),
            ("end_point", segment.end_point),
        ]:
            if point.elevation_m is not None:
                if point.elevation_m < -500.0:
                    raise ValueError(
                        f"Invalid {point_name} elevation: {point.elevation_m}m "
                        f"(must be >= -500m, Dead Sea is lowest at -430m)"
                    )
                if point.elevation_m > 9000.0:
                    raise ValueError(
                        f"Invalid {point_name} elevation: {point.elevation_m}m "
                        f"(exceeds Mt. Everest at 8848m)"
                    )

        # Optional: Warn if time window is in the past
        now = datetime.now(timezone.utc)
        if segment.end_time < now:
            self._debug.add(
                f"WARNING: Segment time window is in the past "
                f"(end: {segment.end_time}, now: {now})"
            )


def night_weather_needed(dc) -> bool:
    """Braucht dieser Trip Nachtdaten? (#1484 AC-8)

    Ja bei aktiver Nacht-Stundentabelle (``show_night_block``, bisheriges
    Kriterium) ODER gewaehlter Nacht-Tiefsttemperatur (gemessen ODER
    gefuehlt, #1660 Scheibe A) — sonst zeigt die Vorschau ein ``N``/``FN``,
    das still auf den Tageswert zurueckfaellt, waehrend der Versand den
    echten Nachtwert traegt. Geteilte Entscheidung fuer preview_service; der
    Versand-Scheduler beschafft ohnehin immer.

    Issue #1651: ODER aktive Gewitter-Metrik — ab dieser Scheibe speisen die
    Nachtdaten zusaetzlich den Nacht-Zusatz des Vorschau-Satzes („nachts
    starkes Gewitter ab HH:MM"). Ohne diese Bedingung haette ein Trip OHNE
    Nacht-Tabelle im Versand die Nacht-Reihe und in der Vorschau nicht —
    beide bildeten den Satz aus verschiedenen Quellen (AC-11). Die eine
    geteilte Entscheidung waechst mit, statt dass der Vorschau-Pfad eine
    eigene Sonderregel bekommt.
    """
    if getattr(dc, "show_night_block", False):
        return True
    if dc is None:
        return False
    return bool(
        dc.is_metric_enabled("temperature_night")
        or dc.is_metric_enabled("wind_chill_night")
        or dc.is_metric_enabled("thunder")
    )


#: Nachtabruf des Alarms (Issue #3945): Vorrang des Alarmabrufs, kein Schneeabruf.
NACHT_IM_ALARM = {"priority": "alert_check", "enrich_snow": False}


def mit_nachtwert(wetter: list, nachtreihe, tz) -> list:
    """Abschnitte eines Tages, der letzte mit ``temp_night_min_c`` (Issue #3945)
    -- derselbe Wert wie im Briefing. Kopie, der Wetter-Cache ist geteilt; ohne
    Nachtwert unveraendert."""
    from output.renderers.day_window import night_temp_min_c

    wert = night_temp_min_c(nachtreihe, wetter, tz)
    if wert is None:
        return wetter
    aggregat = replace(wetter[-1].aggregated, temp_night_min_c=wert)
    return [*wetter[:-1], replace(wetter[-1], aggregated=aggregat)]


def fetch_night_weather(
    last_segment: SegmentWeatherData,
    provider: "Optional[WeatherProvider]" = None,
    *,
    user_id: Optional[str],
    **abruf,
) -> "Optional[NormalizedTimeseries]":
    """
    Fetch night weather from arrival until 06:00 next morning.

    Extracted from ``TripReportSchedulerService._fetch_night_weather``
    (Issue #1315) so both the scheduler (Versand) and the preview
    pipeline (Vorschau) use ONE fetch path — behaviour is unchanged.

    Creates a temporary segment at the arrival point spanning two days
    so the provider returns data for both evening and next morning.

    Args:
        last_segment: Weather data for the last segment of the day
        user_id: Nutzerkennung fuer den Budget-Topf je Nutzer (Issue #2387).
            Schluesselwort-PFLICHT ohne Default -- ein vergessenes Argument
            bricht laut, statt still auf ein fremdes Konto zu buchen
            (ADR-0003). `None` ist ausdruecklich erlaubt, wo der Aufrufer
            selbst keine Kennung fuehrt (Vorschau ohne Nutzer, #2151).
        provider: Optionaler Provider (Adversary-Fix #1315 F001, Issue #483).
            Wenn gesetzt (Demo-Vorschau -> FixtureProvider), wird DIESER
            genutzt statt live open-meteo -- die Vorschau bleibt so
            quota-/API-unabhaengig verfuegbar. Default ``None`` erhaelt das
            Scheduler-/Versandverhalten 1:1 (immer live openmeteo).
        abruf: weitere Argumente fuer ``fetch_segment_weather``
            (Alarm: ``NACHT_IM_ALARM``, Issue #3945).

    Returns:
        NormalizedTimeseries covering arrival hour through 06:00 next day
    """
    from providers.base import get_provider

    seg = last_segment.segment
    # Issue #1599: das ANZEIGE-Ende des Ziel-Segments, nicht dessen (seit
    # #1599 eine Stunde spaetere) Alarm-Obergrenze — sonst begaenne die
    # Tabelle „Nacht am Ziel“ eine Stunde spaeter als bisher, und ihre erste
    # Stunde fehlte in den Daten. Der halboffene Filter dieses Moduls
    # (`start_floor <= ts < end_floor`, Bug #806/#856) bleibt unberuehrt.
    arrival = display_end_time(seg)
    # Issue #2223: das Fensterende ist 06:00 ORTSZEIT des auf die Ankunft
    # folgenden Ortstags, nicht 06:00 UTC am UTC-Datum+1 — sonst ist das
    # Fenster westlich von UTC einen Tag zu lang und in Mitteleuropa ein bis
    # zwei Stunden zu lang. Unaufloesbare Zone => location_tz() faellt auf
    # UTC zurueck, das ist exakt das bisherige Verhalten.
    from utils.timezone import local_dt, location_tz, to_utc
    tz = location_tz(seg.end_point)
    local_arrival = local_dt(arrival, tz)
    next_morning = to_utc(datetime.combine(
        local_arrival.date() + timedelta(days=1),
        time(6, 0),
        tzinfo=tz,
    ))

    # Create a temporary segment spanning arrival → 06:00 next day
    night_segment = TripSegment(
        segment_id=999,
        start_point=seg.end_point,
        end_point=seg.end_point,
        start_time=arrival,
        end_time=next_morning,
        duration_hours=(next_morning - arrival).total_seconds() / 3600,
        distance_km=0.0,
        ascent_m=0.0,
        descent_m=0.0,
    )

    try:
        active_provider = provider or get_provider("openmeteo")
        service = SegmentWeatherService(active_provider)
        # Bug #288: night fetch is part of the per-stage data; ensemble
        # is added once per trip via _enrich_ensemble_for_trip().
        night_data = service.fetch_segment_weather(
            night_segment, enrich_ensemble=False, user_id=user_id, **abruf,
        )
        return night_data.timeseries
    except Exception as e:
        logger.warning(f"Failed to fetch night weather: {e}")
        return None
