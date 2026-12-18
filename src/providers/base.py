"""
Weather provider protocol and factory.

Defines the interface that all weather providers must implement,
enabling easy extension with new data sources.
"""
from __future__ import annotations

import os
from datetime import datetime
from threading import Lock
from typing import TYPE_CHECKING, Optional, Protocol, runtime_checkable

if TYPE_CHECKING:
    from app.config import Location
    from app.models import NormalizedTimeseries


@runtime_checkable
class WeatherProvider(Protocol):
    """
    Protocol for weather data providers.

    All providers must implement this interface to be usable
    by the ForecastService. Uses structural subtyping (PEP 544).

    Example:
        >>> provider = get_provider("geosphere")
        >>> forecast = provider.fetch_forecast(location)
    """

    @property
    def name(self) -> str:
        """
        Provider identifier.

        Returns:
            Short name like "geosphere", "met", "slf"
        """
        ...

    def fetch_forecast(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        enrich_ensemble: bool = True,
        enrich_snow: bool = True,
    ) -> "NormalizedTimeseries":
        """
        Fetch weather forecast for a location.

        Args:
            location: Geographic location to query
            start: Forecast start time (default: now)
            end: Forecast end time (default: provider-specific)
            enrich_ensemble: If True (default), enrich data points with
                ensemble-spread confidence; if False, skip ensemble-API call.
            enrich_snow: If True (default), enrich Alpen-Orte with SNOWGRID
                snow depth (Epic #1301 A3); if False, skip the SNOWGRID call.

        Returns:
            Normalized timeseries with forecast data

        Raises:
            ProviderError: If the request fails
        """
        ...


class ThunderSignale(dict):
    """Rueckgabe von ``fetch_thunder_signals*`` (#3909): das gewohnte dict
    ``{Offset: Wert|None}`` plus ``luecken`` = Offsets, deren Wert wegen eines
    Abruffehlers oder eines leeren Zeitbudgets fehlt. Maske/NaN (ausserhalb
    des Gitters, ADR-0140) und Reichweitenende (ADR-0141) gehoeren NIE dazu.
    Altaufrufer, die nur das dict lesen, merken keinen Unterschied."""

    def __init__(self, werte=(), luecken=()):
        super().__init__(werte)
        self.luecken = frozenset(luecken)

    @classmethod
    def aus_abruf(cls, werte, offsets, fehl, abbruch_ab=None) -> "ThunderSignale":
        """Luecke = Offset ohne Wert, dessen Abruf scheiterte (``fehl``) oder der
        an/nach dem Budget-Ende (``abbruch_ab``) liegt."""
        return cls(werte, luecken={
            o for o in offsets if werte.get(o) is None
            and (o in fehl or (abbruch_ab is not None and o >= abbruch_ab))})


@runtime_checkable
class ThunderSignalProvider(Protocol):
    """Optionales Zusatz-Protokoll: Gewittersignale je Stunde (#1457 S2a).

    BEWUSST getrennt von `WeatherProvider`: Wer diese Methode nicht hat,
    liefert eben keine Gewittersignale — das ist KEIN Fehler, sondern der
    Normalfall fuer die meisten Quellen. Nur so kann ein neuer Dienst allein
    dadurch wirksam werden, dass er (a) diese Methode erfuellt und (b) in
    `providers.thunder_routing` als zustaendig eingetragen wird; der
    Anreicherungsweg (`providers.thunder_enrichment`) wird dabei NIE
    angefasst (Spec AC-8, PO-Vorgabe "keine Einzelloesungen").
    """

    def fetch_thunder_signals(
        self,
        location: "Location",
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> dict[int, Optional[float]]:
        """Erwartete Blitzdichte je Stunden-Offset.

        Args:
            location: Ort
            start: Bezugszeitpunkt der Offsets. None -> quelleneigener Bezug
                (z. B. der juengste Modell-Lauf).
            end: Ende des gewuenschten Zeitraums (Quellen duerfen es ignorieren).

        Returns:
            `{Stunden-Offset ab `start`: Blitzdichte oder None}`. Ein fehlender
            Wert ist `None` und NIEMALS 0 — "keine Aussage" ist nicht "keine
            Gefahr" (#1419 Abschnitt 5). Quellen duerfen ein ``ThunderSignale``
            liefern (#3909): ``luecken`` nennt die Offsets, deren Wert wegen
            Abruffehler oder Budget-Ende fehlt (nie Maske oder Reichweite).

        Vertrag: best effort, fail-soft — wirft NIE. Ein Ausfall der
        Gewitterquelle darf die Grundvorhersage nicht kippen.

        FREIWILLIGE ERWEITERUNG `fetch_thunder_signals_multi(locations, start,
        end) -> dict[str, dict[int, Optional[float]]]` (#1457 S2a, Spec AC-9):
        Quellen, die mehrere Orte aus EINEM Abfragefenster bedienen koennen,
        bieten sie zusaetzlich an; Schluessel ist der Ortsname. Der
        Anreicherungsweg nutzt sie, wenn es sie gibt. BEWUSST kein Pflichtteil
        dieses Protokolls: eine Quelle, die nur einzeln kann, bleibt damit
        vollwertig — sonst waere die Huerde fuer eine neue Quelle hoeher als
        noetig (Spec AC-8).

        FREIWILLIGE ERWEITERUNG `fetch_thunder_signals_named(location, start,
        end) -> dict[str, dict[int, Optional[float]]]` (#1457 S2b, Spec AC-9):
        Quellen, die MEHRERE benannte Gewittersignale liefern (z. B.
        Blitzpotenzial und Hagel getrennt), bieten sie zusaetzlich an;
        Schluessel der aeusseren Ebene ist der Signalname, den die Quelle
        vergibt. Der Anreicherungsweg nutzt sie, wenn es sie gibt, und schlaegt
        Signalname -> Modellfeld in seiner eigenen kleinen Tabelle nach — die
        Quelle kennt kein Modellfeld, der Anreicherungsweg keine Quelle.
        BEWUSST kein Pflichtteil dieses Protokolls: die bestehende
        Einzelwert-Signatur zu aendern braeche jede heutige Quelle ohne
        fachlichen Gewinn.
        """
        ...


class ProviderError(Exception):
    """Base exception for provider errors."""

    def __init__(self, provider: str, message: str) -> None:
        self.provider = provider
        super().__init__(f"[{provider}] {message}")


class ProviderNotFoundError(ProviderError):
    """Raised when an unknown provider is requested."""

    def __init__(self, name: str) -> None:
        super().__init__(name, f"Provider not found: {name}")


class ProviderNotImplementedError(ProviderError):
    """Raised by stub direct providers (Issue #1141) that are registered but
    not yet technically wired up. NOT a `ProviderRequestError` — this lets
    callers distinguish "stub not implemented" from "direct provider failed".
    """

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(provider, message)


class ThunderSourceUnavailableError(Exception):
    """Optionales Signal fuer ThunderSignalProvider-Implementierungen (#1492
    S2a): wird geworfen, wenn ein Aufruf mindestens einen endgueltigen Fehlschlag
    hatte (Netz-/Zeitfehler, HTTP-Fehler, 404 auch beim aeltesten Lauf,
    unlesbare DWD-Datei) und NICHTS geliefert wurde (#3879, ADR-0140). Der
    Rueckfall auf einen aelteren Lauf ist kein endgueltiger Fehlschlag. NICHT
    bei einer erfolgreichen, aber leeren/ausserhalb-des-Gitters-Antwort,
    NICHT bei nur TEILWEISE gescheiterten Abrufen und NICHT fuer Stunden
    jenseits des Modellhorizonts (kein Abruf). Kein Provider MUSS ihn
    werfen; ohne ihn gilt weiterhin das alte Fail-soft-Verhalten (leeres
    Ergebnis). Der Vertrag von ThunderSignalProvider ("wirft NIE") bleibt
    fuer den AEUSSEREN Aufrufer (enrich_thunder) unveraendert -- dieser Typ
    wird ausschliesslich INNERHALB von thunder_enrichment abgefangen."""

    def __init__(self, provider: str, attempted: int) -> None:
        self.provider = provider
        self.attempted = attempted
        super().__init__(
            f"[{provider}] Gewitterquelle nicht erreichbar "
            f"({attempted} Punkt(e) versucht, alle gescheitert)"
        )


class ProviderRequestError(ProviderError):
    """Raised when a provider request fails.

    Carries an optional HTTP ``status_code`` so callers can distinguish
    transient server errors (5xx) from content errors (4xx) — the basis for
    the intra-Open-Meteo model fallback decision (Issue #1115).
    """

    def __init__(
        self, provider: str, message: str, status_code: Optional[int] = None
    ) -> None:
        self.status_code = status_code
        super().__init__(provider, message)


# Provider registry - lazy loading to avoid circular imports
_PROVIDER_FACTORIES: dict[str, type] = {}

#: Sperre + SEPARATES Fertig-Flag fuer das einmalige, threadsichere Fuellen der
#: Registry. Die frueher hier stehende Pruefung ``if not _PROVIDER_FACTORIES``
#: genuegt NICHT: sie meldet "schon geladen", sobald der ERSTE Anbieter
#: eingetragen ist -- waehrend ``_load_providers()`` die uebrigen noch
#: importiert. Seriell war die Luecke nie erreichbar; seit die
#: Vergleichs-Vorschau ihre Orte gleichzeitig verarbeitet (#1765 B1), schlug sie
#: auf Staging bei JEDEM ersten Aufruf nach einem Dienst-Neustart zu: Ort 1
#: laedt, Ort 2 sieht "nicht leer", ueberspringt das Laden und findet
#: ``openmeteo`` nicht -> "Unknown provider: openmeteo. Available: geosphere".
#: Muster 1:1 wie services/weather_cache.py:294-305 und utils/timezone.py:25-34.
_registry_lock = Lock()
_providers_loaded = False


def _ensure_providers_loaded() -> None:
    """Fuellt die Registry genau einmal prozessweit (doppelt gepruefte Sperre).

    Die zweite Bedingung (``not _PROVIDER_FACTORIES``) haelt das bisherige
    Verhalten fuer den Fall aufrecht, dass die Registry nachtraeglich geleert
    wurde (Test-Isolation): eine geleerte Registry gilt NICHT auf ewig als
    "geladen", sondern wird neu gefuellt.
    """
    if _providers_loaded and _PROVIDER_FACTORIES:
        return
    with _registry_lock:
        if _providers_loaded and _PROVIDER_FACTORIES:
            return
        _load_providers()


def register_provider(name: str, factory: type) -> None:
    """
    Register a provider factory.

    Called by provider modules to register themselves.
    """
    _PROVIDER_FACTORIES[name] = factory


def get_provider(name: str) -> WeatherProvider:
    """
    Factory function to create provider instances.

    Args:
        name: Provider identifier (e.g., "geosphere", "met")

    Returns:
        Provider instance implementing WeatherProvider protocol

    Raises:
        ProviderNotFoundError: If provider is not registered

    Example:
        >>> provider = get_provider("geosphere")
        >>> print(provider.name)
        geosphere
    """
    # Offline test mode (Issue #346): when GZ_TEST_FIXTURE_DIR is set, serve
    # openmeteo requests from static fixtures instead of hitting the live API.
    # Lazy import keeps fixture.py out of the production import graph.
    fixture_dir = os.environ.get("GZ_TEST_FIXTURE_DIR", "").strip()
    if fixture_dir and name == "openmeteo":
        from providers.fixture import FixtureProvider
        return FixtureProvider(fixture_dir)

    # Lazy import providers to populate registry (threadsicher, s. o.)
    _ensure_providers_loaded()

    if name not in _PROVIDER_FACTORIES:
        available = ", ".join(_PROVIDER_FACTORIES.keys()) or "none"
        raise ProviderNotFoundError(
            f"Unknown provider: {name}. Available: {available}"
        )

    return _PROVIDER_FACTORIES[name]()


def _load_providers() -> None:
    """Load all available providers.

    Setzt das Fertig-Flag am ENDE selbst -- also erst, wenn ALLE Anbieter
    eingetragen sind. Bewusst hier und nicht beim Aufrufer: so wirkt es auch
    fuer die Bestands-Tests, die diese Funktion direkt aufrufen, um danach
    einen eigenen Anbieter in die Registry zu haengen (z.B.
    tests/tdd/test_compare_alert_day_window.py:209). Wuerde das Flag dort
    ungesetzt bleiben, wuerde der naechste ``get_provider()``-Aufruf erneut
    laden und die eingehaengten Test-Anbieter ueberschreiben.
    """
    global _providers_loaded
    # Import providers to trigger registration
    try:
        from providers.geosphere import GeoSphereProvider
        register_provider("geosphere", GeoSphereProvider)
    except ImportError:
        pass

    try:
        from providers.openmeteo import OpenMeteoProvider
        register_provider("openmeteo", OpenMeteoProvider)
    except ImportError:
        pass

    try:
        from providers.brightsky import BrightSkyProvider
        register_provider("brightsky", BrightSkyProvider)
    except ImportError:
        pass

    try:
        from providers.regional_stubs import GeoSphereDirectProvider
        register_provider("at_direct", GeoSphereDirectProvider)
    except ImportError:
        pass

    try:
        from providers.meteofrance import MeteoFranceDirectProvider
        register_provider("fr_direct", MeteoFranceDirectProvider)
    except ImportError:
        pass

    try:
        from providers.dwd import DwdDirectProvider
        register_provider("de_direct", DwdDirectProvider)
    except ImportError:
        pass

    try:
        from providers.dwd_eu import DwdEuDirectProvider
        register_provider("eu_direct", DwdEuDirectProvider)
    except ImportError:
        pass

    # Future providers:
    # from providers.met import METProvider
    # register_provider("met", METProvider)

    _providers_loaded = True


def available_providers() -> list[str]:
    """Return list of available provider names."""
    # Dieselbe doppelt gepruefte Sperre wie in get_provider(): sonst koennte
    # ein gleichzeitiger Aufruf waehrend des Erstladens eine UNVOLLSTAENDIGE
    # Liste zurueckgeben (z.B. nur ["geosphere"]).
    _ensure_providers_loaded()
    return list(_PROVIDER_FACTORIES.keys())
