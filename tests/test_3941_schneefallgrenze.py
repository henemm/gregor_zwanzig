"""TDD RED -- Issue #3941: die Schneefallgrenze bekommt im Normalbetrieb einen Wert.

SPEC: docs/specs/fast/fix-3941-schneefallgrenze.md (AC-1 bis AC-5; AC-6 nachgelagert
per /e2e-verify).

Der echte ``OpenMeteoProvider`` spricht mit einem lokalen Transport
(``httpx.MockTransport``, Vorbild ``tests/tdd/test_3901_modellende_ergaenzung.py``),
der Antworten in der Struktur von Open-Meteo liefert, und zwar nur fuer die
angefragten Groessen. Gemessen am 25.12.2026 (Spec): ``snowfall_height`` liefert nur
``/v1/dwd-icon`` (ICON-D2/ICON-EU), ``/v1/meteofrance``, ``/v1/metno`` und
``/v1/ecmwf`` liefern ``null`` -- wie bei ``freezing_level_height``. Die
Verfuegbarkeits-Probe laeuft ueber denselben Transport, ihre Aussage entsteht also
aus den Antworten, nicht aus einer Annahme des Tests.

Alles andere ist Produktivcode: Parser, Verfuegbarkeits-Cache (tmp_path),
Metrik-Rueckgriff (``_find_fallback_model`` + ``merge_missing_fields``),
``SegmentWeatherService`` und ``TripReportFormatter``. Kein Mock()/patch()/MagicMock.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from freezegun import freeze_time
from tenacity import wait_none

JETZT = "2026-12-15T05:00:00+00:00"
HEUTE = "2026-12-15"
START = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
ENDE = datetime(2026, 12, 15, 23, tzinfo=timezone.utc)

ICON, AROME, ECMWF, METNO = "/v1/dwd-icon", "/v1/meteofrance", "/v1/ecmwf", "/v1/metno"

#: Orte der Spec (Koordinaten, keine Namen).
ALPEN = SimpleNamespace(latitude=47.26, longitude=11.39, elevation_m=1500, name="Ort")
KORSIKA = SimpleNamespace(latitude=42.2, longitude=9.1, elevation_m=800, name="Ort")
#: Suedlich von ICON-EU (min_lat 29.0): nur ECMWF deckt ab.
OHNE_ICON = SimpleNamespace(latitude=28.3, longitude=-16.5, elevation_m=600, name="Ort")

#: Grundwert je Groesse (Open-Meteo-Namen).
BASIS = {
    "temperature_2m": 1.0, "apparent_temperature": -2.0, "relative_humidity_2m": 70,
    "dewpoint_2m": -3.0, "pressure_msl": 1015.0, "cloud_cover": 50, "cloud_cover_low": 10,
    "cloud_cover_mid": 20, "cloud_cover_high": 30, "wind_speed_10m": 10.0,
    "wind_direction_10m": 200, "wind_gusts_10m": 20.0, "precipitation": 0.0,
    "weather_code": 3, "visibility": 20000.0, "precipitation_probability": 10, "cape": 0.0,
    "freezing_level_height": 2100.0, "uv_index": 1.0, "direct_normal_irradiance": 200.0,
    "is_day": 1,
}

#: Groessen, die je Endpunkt ``null`` sind (gemessen, Spec).
NULL_JE_ENDPUNKT = {
    ICON: set(),
    AROME: {"snowfall_height", "freezing_level_height"},
    METNO: {"snowfall_height", "freezing_level_height"},
    ECMWF: {"snowfall_height", "freezing_level_height"},
}


def icon_schneefall(t: datetime) -> float:
    """Schneefallgrenze aus ICON je Stunde: 1800.4 m + 10 m je Stunde."""
    return 1800.4 + 10 * t.hour


class OpenMeteo:
    """Lokaler Open-Meteo-Transport. ``je``: ``(pfad, groesse, stunde) -> Wert | ...``
    (``...`` = Standard). ``abrufe``: ``(pfad, angefragte Groessen)`` je Anfrage."""

    def __init__(self, je=None):
        self.je = je
        self.abrufe: list[tuple[str, list[str]]] = []

    def proben(self) -> list[str]:
        """Endpunkte, an die eine Verfuegbarkeits-Probe ging (alle PROBE_PARAMS)."""
        import providers.openmeteo as om
        return [p for p, g in self.abrufe if g == list(om.PROBE_PARAMS)]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != "api.open-meteo.com":
            return httpx.Response(404, json={"reason": "im Test nicht bedient"})
        pfad, q = request.url.path, request.url.params
        groessen = q["hourly"].split(",")
        self.abrufe.append((pfad, groessen))
        t = datetime.fromisoformat(q["start_date"])
        bis = datetime.fromisoformat(q["end_date"]) + timedelta(days=1)
        zeiten = []
        while t < bis:
            zeiten.append(t)
            t += timedelta(hours=1)
        hourly = {g: [self._wert(pfad, g, z) for z in zeiten] for g in groessen}
        hourly["time"] = [z.strftime("%Y-%m-%dT%H:%M") for z in zeiten]
        return httpx.Response(200, json={
            "latitude": float(q["latitude"]), "longitude": float(q["longitude"]),
            "generationtime_ms": 0.2, "utc_offset_seconds": 0, "timezone": "GMT",
            "timezone_abbreviation": "GMT", "elevation": 900.0,
            "hourly_units": {g: "" for g in groessen}, "hourly": hourly,
        })

    def _wert(self, pfad, groesse, t):
        eigen = self.je(pfad, groesse, t) if self.je else ...
        if eigen is not ...:
            return eigen
        if groesse in NULL_JE_ENDPUNKT.get(pfad, set()):
            return None
        if groesse == "snowfall_height":
            return icon_schneefall(t)
        return BASIS[groesse]


def _cache_eintraege(mit_schneefall: bool) -> dict:
    """Verfuegbarkeitsliste wie aus der Probe gegen ``OpenMeteo``. Ohne
    ``mit_schneefall`` fehlt ``snowfall_height`` bei JEDEM Modell (Stand vor #3941)."""
    import providers.openmeteo as om

    params = [p for p in om.PROBE_PARAMS if p != "snowfall_height"]
    if mit_schneefall:
        params.append("snowfall_height")
    modelle = {"meteofrance_arome": AROME, "icon_d2": ICON, "metno_nordic": METNO,
               "icon_eu": ICON, "ecmwf_ifs04": ECMWF}
    return {
        mid: {"available": [p for p in params if p not in NULL_JE_ENDPUNKT[pfad]],
              "unavailable": [p for p in params if p in NULL_JE_ENDPUNKT[pfad]]}
        for mid, pfad in modelle.items()
    }


@pytest.fixture
def anbieter(monkeypatch, tmp_path):
    """Echter Anbieter am lokalen Transport; Gewitter- und Schneequellen
    ausgefallen (fremde Netzgrenzen, fuer die Schneefallgrenze ohne Belang)."""
    import providers.base as registry
    import providers.openmeteo as om

    liste = tmp_path / "model_availability.json"
    monkeypatch.setattr(om, "AVAILABILITY_CACHE_PATH", liste)
    monkeypatch.setattr(om.OpenMeteoProvider._request.retry, "wait", wait_none())
    registry._ensure_providers_loaded()

    def ausgefallen():
        raise registry.ProviderRequestError("test", "Quelle im Test ausgefallen")

    for name in ("fr_direct", "de_direct", "eu_direct", "geosphere"):
        monkeypatch.setitem(registry._PROVIDER_FACTORIES, name, ausgefallen)

    def bauen(netz: OpenMeteo, *, cache: dict | None):
        if cache is not None:
            liste.write_text(json.dumps({"probe_date": HEUTE, "models": cache}))
        p = om.OpenMeteoProvider()
        p._client = httpx.Client(transport=httpx.MockTransport(netz))
        p.close = lambda: None
        return p

    bauen.liste = liste
    return bauen


def _abruf(anbieter, netz, ort, *, cache):
    with freeze_time(JETZT):
        return anbieter(netz, cache=cache).fetch_forecast(
            ort, START, ENDE, enrich_ensemble=False, enrich_snow=False)


# --- AC-1 ------------------------------------------------------------------


def test_ac1_parser_liest_snowfall_height_als_schneefallgrenze():
    """AC-1 (Parser): eine Open-Meteo-Antwort mit ``snowfall_height`` ergibt
    ``snowfall_limit_m`` mit genau diesen Werten. ROT heute: fest ``None``."""
    from providers.openmeteo import OpenMeteoProvider

    antwort = {
        "latitude": 47.26, "longitude": 11.39, "elevation": 600.0,
        "hourly": {
            "time": ["2026-12-15T08:00", "2026-12-15T09:00", "2026-12-15T10:00"],
            "temperature_2m": [1.0, 2.0, 3.0],
            "freezing_level_height": [2100.0, 2150.0, 2200.0],
            "snowfall_height": [1830.0, 1870.0, None],
        },
    }
    reihe = OpenMeteoProvider()._parse_response(antwort, "icon_d2", 2.0)

    assert [dp.snowfall_limit_m for dp in reihe.data] == [1830.0, 1870.0, None]
    assert [dp.freezing_level_m for dp in reihe.data] == [2100.0, 2150.0, 2200.0]


def test_ac1_alpenort_im_icon_d2_gebiet_traegt_schneefallgrenze_je_stunde(anbieter):
    """AC-1 (Abruf): Hauptmodell ICON-D2 liefert ``snowfall_height`` -> jeder
    Stundenpunkt traegt den Wert. ROT heute: die Hauptabfrage fragt die Groesse
    nicht an, der Parser setzt ``None``."""
    netz = OpenMeteo()
    reihe = _abruf(anbieter, netz, ALPEN, cache=_cache_eintraege(mit_schneefall=True))

    assert reihe.meta.model == "icon_d2", "Vorbedingung: Hauptmodell ICON-D2"
    assert len(reihe.data) == 24
    for dp in reihe.data:
        assert dp.snowfall_limit_m == icon_schneefall(dp.ts.replace(tzinfo=None)), (
            f"Schneefallgrenze um {dp.ts}: {dp.snowfall_limit_m!r}")
    haupt = [g for p, g in netz.abrufe if p == ICON][0]
    assert "snowfall_height" in haupt, f"Hauptabfrage ohne snowfall_height: {haupt}"


# --- AC-2 ------------------------------------------------------------------


def test_ac2_rueckgriff_fuellt_schneefallgrenze_aus_icon(anbieter):
    """AC-2: AROME liefert ``snowfall_height`` nicht; der Metrik-Rueckgriff holt
    sie aus ICON-EU nach und vermerkt sie in ``fallback_metrics``. Die
    Nullgradgrenze wird wie bisher mitergaenzt. ROT heute: ``snowfall_height``
    fehlt in ``_PARAM_TO_FIELD`` und der Parser setzt ``None``."""
    netz = OpenMeteo()
    reihe = _abruf(anbieter, netz, KORSIKA, cache=_cache_eintraege(mit_schneefall=True))

    assert reihe.meta.model == "meteofrance_arome", "Vorbedingung: Hauptmodell AROME"
    assert reihe.meta.fallback_model == "icon_eu"
    assert "snowfall_height" in reihe.meta.fallback_metrics, reihe.meta.fallback_metrics
    assert "freezing_level_height" in reihe.meta.fallback_metrics
    for dp in reihe.data:
        assert dp.snowfall_limit_m == icon_schneefall(dp.ts.replace(tzinfo=None)), (
            f"Schneefallgrenze um {dp.ts}: {dp.snowfall_limit_m!r}")
        assert dp.freezing_level_m == BASIS["freezing_level_height"]


def test_ac2_werte_des_hauptmodells_werden_nie_ueberschrieben(anbieter):
    """AC-2 (Ueberschreib-Schutz): liefert AROME fuer die ersten sechs Stunden
    eine Schneefallgrenze, bleiben genau diese stehen; nur die Luecken kommen
    aus ICON. ROT heute: es kommt gar kein Wert an."""
    def je(pfad, groesse, t):
        if pfad == AROME and groesse == "snowfall_height":
            return 2222.0 if t.hour < 6 else None
        return ...

    reihe = _abruf(anbieter, OpenMeteo(je=je), KORSIKA,
                   cache=_cache_eintraege(mit_schneefall=True))

    for dp in reihe.data:
        soll = 2222.0 if dp.ts.hour < 6 else icon_schneefall(dp.ts.replace(tzinfo=None))
        assert dp.snowfall_limit_m == soll, f"um {dp.ts}: {dp.snowfall_limit_m!r} statt {soll}"
        assert dp.t2m_c == BASIS["temperature_2m"]


# --- AC-3 ------------------------------------------------------------------


def test_ac3_cache_ohne_snowfall_height_wird_neu_geprobt_und_rueckgriff_greift(anbieter):
    """AC-3: ein Cache von heute, in dem ``snowfall_height`` bei keinem Modell
    vorkommt, gilt als veraltet: im selben Abruf wird neu geprobt, der neue
    Cache fuehrt ``snowfall_height`` und der Rueckgriff fuellt die Werte.
    ROT heute: der alte Cache gilt sieben Tage, es wird nicht geprobt."""
    netz = OpenMeteo()
    reihe = _abruf(anbieter, netz, KORSIKA, cache=_cache_eintraege(mit_schneefall=False))

    assert netz.proben(), f"keine Verfuegbarkeits-Probe, Abrufe: {[p for p, _ in netz.abrufe]}"
    neu = json.loads(anbieter.liste.read_text())
    assert "snowfall_height" in neu["models"]["icon_eu"]["available"]
    assert "snowfall_height" in neu["models"]["meteofrance_arome"]["unavailable"]
    assert "snowfall_height" in reihe.meta.fallback_metrics, reihe.meta.fallback_metrics
    assert all(dp.snowfall_limit_m == icon_schneefall(dp.ts.replace(tzinfo=None))
               for dp in reihe.data), [dp.snowfall_limit_m for dp in reihe.data]


def test_ac3_scheitert_die_neue_probe_greift_der_rueckgriff_mit_dem_alten_cache(anbieter):
    """AC-3 / Adversary F001: der alte Cache ist veraltet, die neue Probe scheitert
    aber ganz (Probe-Anfragen 500, Cache-Ordner nicht beschreibbar -> weder Sperre
    noch Speichern gelingt, ``_auto_probe_single`` gibt ``None``). Dann arbeitet der
    Abruf mit dem alten Cache weiter: kein Fehler, die Nullgradgrenze kommt wie
    bisher aus ICON. Schutz gegen ``cache = self._auto_probe_single()`` ohne
    ``or cache`` (dann fiele der Rueckgriff still ganz aus).

    Nur 500 allein reicht NICHT: die Probe faengt Fehler je Modell ab und speichert
    dann eine leere Liste, der Rueckgriff faende so auch mit ``or cache`` nichts."""
    import providers.openmeteo as om

    probe = ",".join(om.PROBE_PARAMS)

    class ProbeGestoert(OpenMeteo):
        def __call__(self, request):
            if request.url.params.get("hourly") == probe:
                self.abrufe.append((request.url.path, list(om.PROBE_PARAMS)))
                return httpx.Response(500, json={"reason": "Probe gestört"})
            return super().__call__(request)

    netz = ProbeGestoert()
    provider = anbieter(netz, cache=_cache_eintraege(mit_schneefall=False))
    ordner = anbieter.liste.parent
    ordner.chmod(0o500)
    try:
        with freeze_time(JETZT):
            reihe = provider.fetch_forecast(
                KORSIKA, START, ENDE, enrich_ensemble=False, enrich_snow=False)
    finally:
        ordner.chmod(0o700)

    assert reihe.meta.model == "meteofrance_arome", "Vorbedingung: Hauptmodell AROME"
    assert "freezing_level_height" in reihe.meta.fallback_metrics, reihe.meta.fallback_metrics
    assert all(dp.freezing_level_m == BASIS["freezing_level_height"] for dp in reihe.data), (
        [dp.freezing_level_m for dp in reihe.data])
    alt = json.loads(anbieter.liste.read_text())
    assert "snowfall_height" not in alt["models"]["icon_eu"]["available"], (
        "Vorbedingung: die neue Probe hat den Cache nicht ersetzt")


def test_ac3_vollstaendiger_cache_wird_nicht_neu_geprobt(anbieter):
    """AC-3 Gegenprobe (Regressionsschutz, heute schon gruen): ein Cache von
    heute, der jede Probe-Groesse fuehrt, wird NICHT erneut geprobt -- die
    Veraltung trifft nur unvollstaendige Caches."""
    import providers.openmeteo as om

    eintraege = _cache_eintraege(mit_schneefall=True)
    # Vollstaendig gegen die PROBE_PARAMS des Produktivcodes, wie sie gerade sind.
    for info in eintraege.values():
        bekannt = set(info["available"]) | set(info["unavailable"])
        info["available"] += [p for p in om.PROBE_PARAMS if p not in bekannt]
    netz = OpenMeteo()
    _abruf(anbieter, netz, KORSIKA, cache=eintraege)

    assert netz.proben() == [], "vollstaendiger Cache darf nicht neu geprobt werden"


# --- AC-4 ------------------------------------------------------------------


def _segment(ort) -> "object":
    from app.models import GPXPoint, TripSegment

    punkt = GPXPoint(lat=ort.latitude, lon=ort.longitude, elevation_m=ort.elevation_m)
    return TripSegment(
        segment_id=1, start_point=punkt, end_point=punkt,
        start_time=datetime(2026, 12, 15, 8, tzinfo=timezone.utc),
        end_time=datetime(2026, 12, 15, 11, tzinfo=timezone.utc),
        duration_hours=3.0, distance_km=5.0, ascent_m=300, descent_m=0,
    )


def _briefing(anbieter, netz, ort, *, cache) -> str:
    """Trip-Briefing (Klartext) aus dem echten Abruf ueber SegmentWeatherService."""
    from app.metric_catalog import build_default_display_config
    from output.renderers.trip_report import TripReportFormatter
    from services.segment_weather import SegmentWeatherService

    with freeze_time(JETZT):
        provider = anbieter(netz, cache=cache)
        seg = SegmentWeatherService(provider).fetch_segment_weather(
            _segment(ort), enrich_ensemble=False, enrich_snow=False)
        assert not seg.has_error, f"Vorbedingung: Abruf ohne Fehler: {seg.error_message}"
        cfg = build_default_display_config()
        for mc in cfg.metrics:
            if mc.metric_id == "snowfall_limit":
                mc.enabled = True
        bericht = TripReportFormatter().format_email(
            [seg], "Testtour", "morning", display_config=cfg)
    return bericht.email_plain


def _schneefall_spalte(klartext: str) -> list[str]:
    """Zellen der Spalte ``SnowL`` aus der Stundentabelle des Klartexts."""
    zeilen = klartext.splitlines()
    kopf = next(i for i, z in enumerate(zeilen) if "SnowL" in z.split())
    spalte = zeilen[kopf].split().index("SnowL")
    zellen = []
    for z in zeilen[kopf + 2:]:
        teile = z.split()
        if not teile or not teile[0].isdigit():
            break
        zellen.append(teile[spalte])
    assert zellen, f"Vorbedingung: Stundentabelle gefunden:\n{klartext}"
    return zellen


def test_ac4_ohne_icon_abdeckung_bleibt_schneefallgrenze_leer_ohne_fehler(anbieter):
    """AC-4 (Regressionsschutz, darf heute schon gruen sein): nur ECMWF deckt ab,
    ``snowfall_height`` ist ueberall ``null`` -> ``snowfall_limit_m`` bleibt leer,
    die Nachricht zeigt "–", kein Fehler."""
    netz = OpenMeteo()
    cache = _cache_eintraege(mit_schneefall=True)
    reihe = _abruf(anbieter, netz, OHNE_ICON, cache=cache)

    assert reihe.meta.model == "ecmwf_ifs04", "Vorbedingung: nur ECMWF deckt ab"
    assert all(dp.snowfall_limit_m is None for dp in reihe.data)
    assert "snowfall_height" not in reihe.meta.fallback_metrics

    zellen = _schneefall_spalte(_briefing(anbieter, OpenMeteo(), OHNE_ICON, cache=cache))
    assert set(zellen) == {"–"}, zellen


# --- AC-5 ------------------------------------------------------------------


def test_ac5_katalog_meldet_open_meteo_als_quelle():
    """AC-5 (Katalog). ROT heute: ``providers["openmeteo"]`` ist ``False``."""
    from app.metric_catalog import get_metric

    eintrag = get_metric("snowfall_limit")
    assert eintrag.providers["openmeteo"] is True
    assert eintrag.providers["geosphere"] is True


def test_ac5_trip_briefing_aus_open_meteo_zeigt_die_zahl_statt_strich(anbieter):
    """AC-5 (Briefing): ein Trip-Briefing aus Open-Meteo-Daten (Alpenort,
    ICON-D2) zeigt die Schneefallgrenze gerundet in m statt "–".
    ROT heute: jede Zelle zeigt "–", die Ueberblickszeile fehlt."""
    klartext = _briefing(anbieter, OpenMeteo(), ALPEN,
                         cache=_cache_eintraege(mit_schneefall=True))

    zellen = _schneefall_spalte(klartext)
    assert "–" not in zellen, zellen
    # 1800.4 m + 10 m je Stunde, gerundet auf ganze Meter.
    erlaubt = {str(round(icon_schneefall(datetime(2026, 12, 15, h)))) for h in range(24)}
    assert set(zellen) <= erlaubt, zellen
    assert any(z.startswith("  Schneefallgrenze ") and z.endswith(" m")
               for z in klartext.splitlines()), klartext
