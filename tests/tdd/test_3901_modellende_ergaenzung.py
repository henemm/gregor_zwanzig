"""TDD RED -- Issue #3901: Stunden hinter dem Modellende kommen aus dem nächsten Modell.

SPEC: docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md (AC-5 bis AC-10).

Der echte ``OpenMeteoProvider`` spricht mit einem lokalen Transport, der Antworten in
der Form von Open-Meteo liefert (Stunden hinter dem Modellende = ``null``, so gemessen
am 17.12.2026 für ``/v1/meteofrance`` und ``/v1/metno``). Kein Mock()/patch().

Vertrag der Markierung (eigene Felder, nie ``fallback_*``):
``ForecastMeta.extension_from`` = erste ergänzte Stunde, ``ForecastMeta.extension_model``
= Kennung des liefernden Modells; ohne Ergänzung beide ``None``.
"""
from __future__ import annotations

import dataclasses
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest
from freezegun import freeze_time
from tenacity import wait_none

from tests.tdd._ausblick_tagesfenster_helfer import (
    JETZT, anbieter_einhaengen, ausblick_telegram, darstellungen, vergleich, wetterlauf,
)

AROME, ICON, ECMWF, METNO = "/v1/meteofrance", "/v1/dwd-icon", "/v1/ecmwf", "/v1/metno"
ALPEN_FR = SimpleNamespace(latitude=45.0, longitude=6.5, elevation_m=1000, name="Ort")
MUENCHEN = SimpleNamespace(latitude=48.1, longitude=11.6, elevation_m=520, name="Ort")
START = datetime(2026, 12, 15, 5, tzinfo=timezone.utc)
ENDE = datetime(2026, 12, 18, 23, 59, 59, tzinfo=timezone.utc)
ENDE_FRUEH = datetime(2026, 12, 18, 6)  # letzter Wert des Erstmodells (UTC)

#: Grundwert je Größe; jedes Modell verschiebt die Zahlen um seinen Versatz.
BASIS = {
    "temperature_2m": 5.0, "apparent_temperature": 2.0, "relative_humidity_2m": 60,
    "dewpoint_2m": 1.0, "pressure_msl": 1010.0, "cloud_cover": 40, "cloud_cover_low": 10,
    "cloud_cover_mid": 20, "cloud_cover_high": 30, "wind_speed_10m": 12.0,
    "wind_direction_10m": 200, "wind_gusts_10m": 25.0, "precipitation": 0.4,
    "weather_code": 61, "visibility": 9000.0, "precipitation_probability": 35, "cape": 10.0,
    "freezing_level_height": 1500.0, "snowfall_height": 1200.0, "uv_index": 1.0, "direct_normal_irradiance": 300.0,
    "is_day": 1,
}
VERSATZ = {AROME: 0, METNO: 0, ICON: 3, ECMWF: 6}
FELDER = ("t2m_c", "wind_chill_c", "humidity_pct", "dewpoint_c", "pressure_msl_hpa",
          "wind10m_kmh", "wind_direction_deg", "gust_kmh", "precip_1h_mm", "visibility_m",
          "pop_pct", "freezing_level_m", "dni_wm2", "wmo_code", "thunder_level", "hail_flag",
          "precip_type", "is_day", "cloud_total_pct")


class OpenMeteo:
    """Lokaler Transport. ``ende``: letzter Wert je Endpunkt (UTC, fehlt = alles),
    ``status``: Fehlerantwort je Endpunkt, ``werte``: feste Größen je Endpunkt,
    ``je``: ``(endpunkt, groesse, stunde) -> Wert | ...`` (``...`` = Standard)."""

    def __init__(self, *, ende=None, status=None, werte=None, je=None, pause=None):
        self.ende, self.status = ende or {}, status or {}
        self.werte, self.je, self.pause = werte or {}, je, pause or {}
        self.abrufe: list[tuple[str, str, str]] = []

    def endpunkte(self) -> list[str]:
        return [e for e, _, _ in self.abrufe]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        pfad, q = request.url.path, request.url.params
        if request.url.host != "api.open-meteo.com":
            return httpx.Response(404, json={"reason": "im Test nicht bedient"})
        self.abrufe.append((pfad, q["start_date"], q["end_date"]))
        if pfad in self.pause:
            time.sleep(self.pause[pfad])
        if pfad in self.status:
            return httpx.Response(self.status[pfad], json={"reason": "gestört"})
        t, bis = (datetime.fromisoformat(q[k]) for k in ("start_date", "end_date"))
        zeiten = []
        while t < bis + timedelta(days=1):
            zeiten.append(t)
            t += timedelta(hours=1)
        hourly = {g: [self._wert(pfad, g, z) for z in zeiten] for g in q["hourly"].split(",")}
        hourly["time"] = [z.strftime("%Y-%m-%dT%H:%M") for z in zeiten]
        return httpx.Response(200, json={"elevation": 900.0, "hourly": hourly})

    def _wert(self, pfad, groesse, t):
        if groesse != "is_day" and t > self.ende.get(pfad, datetime.max):
            return None
        eigen = self.je(pfad, groesse, t) if self.je else ...
        if eigen is not ...:
            return eigen
        if groesse in self.werte.get(pfad, {}):
            return self.werte[pfad][groesse]
        wert = BASIS[groesse]
        return wert if groesse in ("weather_code", "is_day") else wert + VERSATZ[pfad]


@pytest.fixture
def anbieter(monkeypatch, tmp_path):
    """Baut den echten Anbieter am lokalen Transport: kein Nachfüllen einzelner Größen
    (leere Verfügbarkeitsliste), Wartezeit zwischen Wiederholungen null, Gewitter- und
    Schneequellen ausgefallen."""
    import providers.base as registry
    import providers.openmeteo as om

    liste = tmp_path / "model_availability.json"
    # #3927: sonst läuft die Liste nach 7 Tagen ab
    heute = datetime.now(timezone.utc).date().isoformat()
    liste.write_text(json.dumps({"probe_date": heute, "models": {}}))
    monkeypatch.setattr(om, "AVAILABILITY_CACHE_PATH", liste)
    monkeypatch.setattr(om.OpenMeteoProvider._request.retry, "wait", wait_none())
    registry._ensure_providers_loaded()

    def ausgefallen():
        raise registry.ProviderRequestError("test", "Quelle im Test ausgefallen")

    for name in ("fr_direct", "de_direct", "eu_direct", "geosphere"):
        monkeypatch.setitem(registry._PROVIDER_FACTORIES, name, ausgefallen)

    def bauen(netz: OpenMeteo):
        p = om.OpenMeteoProvider()
        p._client = httpx.Client(transport=httpx.MockTransport(netz))
        p.close = lambda: None  # die Engine schließt nach jedem Ort
        return p

    return bauen


def _abruf(anbieter, netz, ort=ALPEN_FR):
    with freeze_time(JETZT):
        return anbieter(netz).fetch_forecast(
            ort, START, ENDE, enrich_ensemble=False, enrich_snow=False)


def _teile(reihe, ende=ENDE_FRUEH):
    vor = [dp for dp in reihe.data if dp.ts.replace(tzinfo=None) <= ende]
    nach = [dp for dp in reihe.data if dp.ts.replace(tzinfo=None) > ende]
    assert len(vor) == 79 and len(nach) == 17, "Vorbedingung: 4 Tage, Ende am vierten um 6 UTC"
    return vor, nach


# --- AC-5 ------------------------------------------------------------------


def test_ac5_jede_leere_groesse_hinter_dem_modellende_kommt_aus_dem_naechsten_modell(anbieter):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH}, werte={ICON: {"weather_code": 96}})
    reihe = _abruf(anbieter, netz)
    ganz_icon = _abruf(anbieter, OpenMeteo(status={AROME: 503}, werte={ICON: {"weather_code": 96}}))

    _, nach = _teile(reihe)
    _, soll = _teile(ganz_icon)
    for dp, s in zip(nach, soll):
        for feld in FELDER:
            assert getattr(dp, feld) is not None, f"{feld} fehlt um {dp.ts}"
            assert getattr(dp, feld) == getattr(s, feld), f"{feld} um {dp.ts}"
    assert nach[0].t2m_c == BASIS["temperature_2m"] + VERSATZ[ICON]
    assert nach[0].hail_flag is True
    assert reihe.meta.model == "meteofrance_arome"
    assert reihe.meta.extension_from.replace(tzinfo=None) == ENDE_FRUEH + timedelta(hours=1)
    # Der Zusatzabruf beginnt erst am Tag des Modellendes.
    assert netz.abrufe == [(AROME, "2026-12-15", "2026-12-18"), (ICON, "2026-12-18", "2026-12-18")]


def test_ac5_werte_vor_dem_modellende_bleiben_unveraendert_auch_luecken(anbieter):
    """Lücken des Erstmodells VOR seinem Ende füllt die Ergänzung nicht."""
    def je(pfad, groesse, t):
        if pfad == AROME and groesse == "visibility" and t.hour == 3:
            return None
        return ...

    mit = _abruf(anbieter, OpenMeteo(ende={AROME: ENDE_FRUEH}, je=je))
    ohne = _abruf(anbieter, OpenMeteo(ende={AROME: ENDE_FRUEH}, je=je,
                                      status={ICON: 500, ECMWF: 500}))
    vor, nach = _teile(mit)
    vor_ohne, _ = _teile(ohne)
    assert [dataclasses.asdict(d) for d in vor] == [dataclasses.asdict(d) for d in vor_ohne]
    assert [d.visibility_m for d in vor if d.ts.hour == 3] == [None] * 4
    assert all(d.visibility_m is not None for d in nach), "Vorbedingung: ergänzt wurde"


def test_ac5_vorhandene_werte_hinter_dem_modellende_werden_nicht_ueberschrieben(anbieter):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH}, werte={ICON: {"is_day": 0}})
    _, nach = _teile(_abruf(anbieter, netz))
    assert nach[0].t2m_c is not None, "Vorbedingung: ergänzt wurde"
    assert {d.is_day for d in nach} == {1}


def test_ac5_erstmodell_ganz_ohne_temperatur_wird_vollstaendig_ergaenzt(anbieter):
    reihe = _abruf(anbieter, OpenMeteo(ende={AROME: datetime(2026, 12, 14)}))
    assert len(reihe.data) == 96
    assert {d.t2m_c for d in reihe.data} == {BASIS["temperature_2m"] + VERSATZ[ICON]}


# --- AC-6 ------------------------------------------------------------------


def test_ac6_dwd_endpunkt_liefert_als_icon_eu_nie_als_icon_d2(anbieter):
    reihe = _abruf(anbieter, OpenMeteo(ende={AROME: ENDE_FRUEH}))
    assert reihe.meta.extension_model == "icon_eu"


def test_ac6_erstmodell_am_dwd_endpunkt_fragt_ihn_nicht_doppelt(anbieter):
    netz = OpenMeteo(ende={ICON: ENDE_FRUEH})
    reihe = _abruf(anbieter, netz, MUENCHEN)
    assert reihe.meta.model == "icon_d2", "Vorbedingung"
    assert netz.endpunkte() == [ICON, ECMWF]
    assert reihe.meta.extension_model == "ecmwf_ifs04"


@pytest.mark.parametrize("code", [400, 429, 503])
def test_ac6_gescheiterter_kandidat_laesst_das_naechste_modell_folgen(anbieter, code):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH}, status={ICON: code})
    reihe = _abruf(anbieter, netz)
    assert netz.endpunkte() == [AROME, ICON, ECMWF], "je Modell genau ein Versuch"
    assert reihe.meta.extension_model == "ecmwf_ifs04"
    assert _teile(reihe)[1][0].t2m_c == BASIS["temperature_2m"] + VERSATZ[ECMWF]


def test_ac6_scheitern_alle_bleibt_die_vorhersage_erhalten(anbieter):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH}, status={ICON: 503, ECMWF: 503})
    reihe = _abruf(anbieter, netz)
    assert netz.endpunkte() == [AROME, ICON, ECMWF]
    vor, nach = _teile(reihe)
    assert all(d.t2m_c == BASIS["temperature_2m"] for d in vor)
    assert all(d.t2m_c is None for d in nach)
    assert (reihe.meta.extension_from, reihe.meta.extension_model) == (None, None)


def test_ac6_ausgefallener_endpunkt_wird_bei_der_ergaenzung_nicht_erneut_gefragt(anbieter):
    """Erstmodell fällt ganz aus, das Ersatzmodell endet früh: der schon gescheiterte
    Endpunkt bekommt keinen zweiten Anlauf."""
    netz = OpenMeteo(status={AROME: 503}, ende={ICON: ENDE_FRUEH})
    reihe = _abruf(anbieter, netz)
    assert netz.endpunkte()[-2:] == [ICON, ECMWF]
    assert netz.endpunkte().count(ICON) == 1
    assert reihe.meta.extension_model == "ecmwf_ifs04"


def test_ac6_ergaenzung_laeuft_unter_der_gemeinsamen_frist(anbieter, monkeypatch):
    """Verbraucht der erste Abruf die Frist, gibt es keinen Ergänzungsabruf mehr, und
    die Vorhersage bleibt erhalten. Echte Uhr: hier zählt die verstrichene Zeit."""
    import providers.openmeteo as om

    def lauf(pause):
        netz = OpenMeteo(ende={AROME: ENDE_FRUEH}, pause={AROME: pause})
        reihe = anbieter(netz).fetch_forecast(
            ALPEN_FR, START, ENDE, enrich_ensemble=False, enrich_snow=False)
        return netz.endpunkte(), reihe

    assert lauf(0)[0] == [AROME, ICON], "Vorbedingung: innerhalb der Frist wird ergänzt"
    monkeypatch.setattr(om, "FETCH_DEADLINE_SECONDS", 0.5)
    endpunkte, reihe = lauf(0.8)
    assert endpunkte == [AROME]
    assert _teile(reihe)[0][0].t2m_c == BASIS["temperature_2m"]


# --- AC-7 ------------------------------------------------------------------


def test_ac7_kein_zusaetzlicher_abruf_wenn_das_erstmodell_reicht(anbieter):
    netz = OpenMeteo()
    reihe = _abruf(anbieter, netz)
    assert netz.endpunkte() == [AROME]
    assert (reihe.meta.extension_from, reihe.meta.extension_model) == (None, None)


# --- AC-8 ------------------------------------------------------------------


def _fallback(meta):
    return meta.fallback_model, meta.fallback_reason, list(meta.fallback_metrics)


def test_ac8_ergaenzung_setzt_keine_ersatzquellen_markierung(anbieter):
    ergaenzt = _abruf(anbieter, OpenMeteo(ende={AROME: ENDE_FRUEH}))
    reicht = _abruf(anbieter, OpenMeteo())
    assert ergaenzt.meta.extension_model == "icon_eu", "Vorbedingung: ergänzt wurde"
    assert _fallback(ergaenzt.meta) == _fallback(reicht.meta)


def test_ac8_echter_ausfall_des_erstmodells_bleibt_markiert(anbieter):
    meta = _abruf(anbieter, OpenMeteo(status={AROME: 503}, ende={ICON: ENDE_FRUEH})).meta
    assert (meta.fallback_model, meta.fallback_reason) == ("icon_d2", "model_5xx")
    assert meta.extension_model == "ecmwf_ifs04"


# --- AC-9 ------------------------------------------------------------------


def test_ac9_cape_schwelle_folgt_je_stunde_dem_liefernden_modell(anbieter):
    """Frankreich: AROME ab 300 J/kg, ICON-EU ab 850. 500 J/kg sind vor dem Modellende
    „leicht“, dahinter keine Gewitterstufe."""
    from app.models import ThunderLevel

    ruhig = {"cape": 500.0, "weather_code": 1}
    vor, nach = _teile(_abruf(anbieter, OpenMeteo(
        ende={AROME: ENDE_FRUEH}, werte={AROME: ruhig, ICON: ruhig})))
    assert {d.cape_jkg for d in nach} == {500.0}, "Vorbedingung: CAPE ergänzt"
    assert {d.thunder_level for d in vor} == {ThunderLevel.LOW}
    assert {d.thunder_level for d in nach} == {ThunderLevel.NONE}


def test_ac9_eigenes_cape_hinter_dem_ende_behaelt_die_leiter_des_erstmodells(anbieter):
    """Liefert das Erstmodell CAPE weiter, gilt für diese Stunden seine Schwelle."""
    from app.models import ThunderLevel

    class CapeReichtWeiter(OpenMeteo):
        def _wert(self, pfad, groesse, t):
            return 500.0 if groesse == "cape" else super()._wert(pfad, groesse, t)

    ruhig = {"weather_code": 1}
    _, nach = _teile(_abruf(anbieter, CapeReichtWeiter(
        ende={AROME: ENDE_FRUEH}, werte={AROME: ruhig, ICON: ruhig})))
    assert nach[0].t2m_c is not None, "Vorbedingung: Temperatur ergänzt"
    assert {d.thunder_level for d in nach} == {ThunderLevel.LOW}


# --- Bis in den Bericht: AC-5, AC-8, AC-10 ---------------------------------
# Nordheim (51,99 N 7,7 O, MEZ): Erstmodell AROME, dritter Ausblickstag Fr 18.12.


def _bericht(anbieter, monkeypatch, netz, von=6, bis=23):
    anbieter_einhaengen(monkeypatch, anbieter(netz))
    return wetterlauf(vergleich(von, bis))


def test_ac5_dritter_tag_zeigt_sonnenstunden_und_volle_regensumme(anbieter, monkeypatch):
    reicht = _bericht(anbieter, monkeypatch, OpenMeteo())
    ergaenzt = _bericht(anbieter, monkeypatch, OpenMeteo(
        ende={AROME: ENDE_FRUEH}, werte={ICON: BASIS}))
    tage, werte = ausblick_telegram(ergaenzt)
    assert tage == ["Mi", "Do", "Fr"]
    assert float(werte["Sonne"][2].replace(",", ".")) > 0, werte
    # Beide Modelle liefern hier dieselben Zahlen: die Ergänzung ist nicht zu erkennen.
    assert (tage, werte) == ausblick_telegram(reicht)


def test_ac8_nachricht_ohne_ersatzquellen_hinweis(anbieter, monkeypatch):
    reicht = darstellungen(_bericht(anbieter, monkeypatch, OpenMeteo()))
    kontext = _bericht(anbieter, monkeypatch, OpenMeteo(
        ende={AROME: ENDE_FRUEH}, werte={ICON: BASIS}))
    meta = kontext["result"].locations[0].forecast_meta
    assert meta.extension_model == "icon_eu", "Vorbedingung: ergänzt wurde"
    assert darstellungen(kontext) == reicht


@pytest.mark.parametrize("letzte_stunde_utc, erwartet", [
    (21, ["Mi", "Do"]),         # letzter Wert 22 Uhr MEZ: Fensterstunde 23 fehlt
    (22, ["Mi", "Do", "Fr"]),   # letzter Wert 23 Uhr MEZ: Fenster vollständig
])
def test_ac10_angebrochener_tag_entfaellt_voller_bleibt(
        anbieter, monkeypatch, caplog, letzte_stunde_utc, erwartet):
    netz = OpenMeteo(ende={AROME: datetime(2026, 12, 18, letzte_stunde_utc)},
                     status={ICON: 503, ECMWF: 503})
    with caplog.at_level(logging.INFO, logger="services.comparison_engine"):
        kontext = _bericht(anbieter, monkeypatch, netz)
    assert ausblick_telegram(kontext)[0] == erwartet
    meldungen = [r.getMessage() for r in caplog.records
                 if r.name.endswith("comparison_engine") and "2026-12-18" in r.getMessage()]
    assert bool(meldungen) == (len(erwartet) == 2), meldungen
    assert all("Nordheim" in m for m in meldungen)


def test_ac10_tag_bleibt_wenn_nur_stunden_nach_dem_fenster_fehlen(anbieter, monkeypatch):
    """Fenster 9-16, letzter Wert 16 Uhr MEZ: alle drei Tage bleiben."""
    netz = OpenMeteo(ende={AROME: datetime(2026, 12, 18, 15)}, status={ICON: 503, ECMWF: 503})
    assert ausblick_telegram(_bericht(anbieter, monkeypatch, netz, 9, 16))[0] == ["Mi", "Do", "Fr"]


def test_ac10_fenster_ueber_mitternacht_braucht_den_folgemorgen(anbieter, monkeypatch):
    """Fenster 20-6, Ausblick Do, Fr, Sa: endet die Reihe So 3 Uhr MEZ, entfällt der Samstag."""
    netz = OpenMeteo(ende={AROME: datetime(2026, 12, 20, 2)}, status={ICON: 503, ECMWF: 503})
    assert ausblick_telegram(_bericht(anbieter, monkeypatch, netz, 20, 6))[0] == ["Do", "Fr"]


# --- AC-9: Herkunft des CAPE-Höchstwerts einer Etappe (ADR-0048, #1601) ----


def _etappe(anbieter, netz, von, bis, cache=None):
    """Etappe am 18.12. (UTC-Stunden) über den echten Etappen-Wetterdienst."""
    from app.models import GPXPoint, TripSegment
    from services.segment_weather import SegmentWeatherService
    from services.weather_cache import WeatherCacheService

    punkt = GPXPoint(lat=45.0, lon=6.5, elevation_m=1000, distance_from_start_km=0.0)
    beginn, schluss = (datetime(2026, 12, 18, h, tzinfo=timezone.utc) for h in (von, bis))
    with freeze_time(JETZT):
        return SegmentWeatherService(
            anbieter(netz), cache=cache or WeatherCacheService(),
        ).fetch_segment_weather(
            TripSegment(segment_id=1, start_point=punkt, end_point=punkt, start_time=beginn,
                        end_time=schluss, duration_hours=float(bis - von), distance_km=5.0,
                        ascent_m=400, descent_m=0),
            enrich_ensemble=False, enrich_snow=False)


def _cape_netz(ende, arome, icon):
    """Beide Modelle mit festem CAPE; ``ende`` ist die letzte AROME-Stunde am 18.12."""
    return OpenMeteo(ende={AROME: datetime(2026, 12, 18, ende)},
                     werte={AROME: {"cape": arome}, ICON: {"cape": icon}})


def _cape_alarme(alt, neu):
    from services.weather_change_detection import WeatherChangeDetectionService

    dienst = WeatherChangeDetectionService(thresholds={"cape_max_jkg": 600.0})
    return [c for c in dienst.detect_changes(alt, neu) if c.metric == "cape_max_jkg"]


def test_ac9_etappe_hinter_dem_modellende_nennt_das_liefernde_modell(anbieter):
    summe = _etappe(anbieter, _cape_netz(6, 100.0, 900.0), 10, 14).aggregated
    assert (summe.cape_max_jkg, summe.cape_model_id) == (900.0, "icon_eu")


@pytest.mark.parametrize("arome, icon, erwartet", [
    (100.0, 900.0, (900.0, "icon_eu")),            # Höchstwert hinter dem Modellende
    (900.0, 100.0, (900.0, "meteofrance_arome")),  # Höchstwert davor
    (500.0, 500.0, (500.0, "meteofrance_arome")),  # Gleichstand: Erstmodell
])
def test_ac9_etappe_ueber_der_naht_folgt_der_stunde_des_hoechstwerts(
        anbieter, arome, icon, erwartet):
    summe = _etappe(anbieter, _cape_netz(6, arome, icon), 4, 10).aggregated
    assert (summe.cape_max_jkg, summe.cape_model_id) == erwartet


@pytest.mark.parametrize("arome, icon", [(100.0, 900.0), (900.0, 100.0)])
def test_ac9_weitergeruecktes_modellende_meldet_keinen_cape_sprung(anbieter, arome, icon):
    """Beim zweiten Abruf reicht AROME bis hinter die Etappe. Das Wetter ist gleich, nur
    das liefernde Modell wechselt: kein Änderungsalarm."""
    alt = _etappe(anbieter, _cape_netz(6, arome, icon), 10, 14)
    neu = _etappe(anbieter, _cape_netz(18, arome, icon), 10, 14)
    assert (alt.aggregated.cape_max_jkg, neu.aggregated.cape_max_jkg) == (icon, arome), (
        "Vorbedingung: der Wert springt")
    assert _cape_alarme(alt, neu) == []


def test_ac9_echter_cape_sprung_desselben_modells_hinter_dem_ende_bleibt_ein_alarm(anbieter):
    """Gegenprobe. ICON-EU in Frankreich: wirksame Schwelle 600 * 850 / 1000 = 510 J/kg."""
    def lauf(icon):
        return _etappe(anbieter, _cape_netz(6, 100.0, icon), 10, 14)

    assert len(_cape_alarme(lauf(200.0), lauf(800.0))) == 1
    assert _cape_alarme(lauf(200.0), lauf(600.0)) == [], "400 J/kg liegen unter 510"


def test_ac9_ohne_ergaenzung_bleibt_die_herkunft_des_erstmodells(anbieter):
    netz = _cape_netz(23, 700.0, 900.0)
    summe = _etappe(anbieter, netz, 10, 14).aggregated
    assert netz.endpunkte() == [AROME], "Vorbedingung: nicht ergänzt"
    assert (summe.cape_max_jkg, summe.cape_model_id) == (700.0, "meteofrance_arome")


# --- Die neuen Meta-Felder überstehen Zwischenspeicher und Ausgabe ---------


def test_herkunft_bleibt_bei_treffer_im_zwischenspeicher_erhalten(anbieter):
    from services.weather_cache import WeatherCacheService

    cache, netz = WeatherCacheService(), _cape_netz(6, 100.0, 900.0)
    _etappe(anbieter, netz, 4, 14, cache)
    abrufe = len(netz.abrufe)
    zweite = _etappe(anbieter, netz, 10, 14, cache)
    assert len(netz.abrufe) == abrufe, "Vorbedingung: aus dem Zwischenspeicher"
    assert zweite.aggregated.cape_model_id == "icon_eu"
    assert zweite.timeseries.meta.extension_model == "icon_eu"


def test_vorhersage_endpunkt_gibt_ergaenzte_reihe_als_json_aus(anbieter):
    from api.routers.forecast import _clean_dict

    meta = json.loads(json.dumps(_clean_dict(dataclasses.asdict(
        _abruf(anbieter, _cape_netz(6, 100.0, 900.0))))))["meta"]
    assert meta["extension_from"] == "2026-12-18T07:00:00+00:00"
    assert meta["extension_cape_hours"][0] == "2026-12-18T07:00:00+00:00"


# --- AC-7: maßgeblich ist das angefragte Ende, nicht der Rest des UTC-Tags -


def _abruf_zeitraum(anbieter, netz, start, ende):
    with freeze_time(JETZT):
        return anbieter(netz).fetch_forecast(
            ALPEN_FR, start, ende, enrich_ensemble=False, enrich_snow=False)


@pytest.mark.parametrize("ende", [
    datetime(2026, 12, 18, 5, tzinfo=timezone.utc),
    datetime(2026, 12, 18, 6, 59, tzinfo=timezone.utc),
    datetime(2026, 12, 18, 7, 30, tzinfo=timezone(timedelta(hours=1))),  # 06:30 UTC
    datetime(2026, 12, 18, 6),  # ohne Zone = UTC
])
def test_ac7_kein_zusatzabruf_wenn_das_angefragte_ende_vor_dem_modellende_liegt(anbieter, ende):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH})
    reihe = _abruf_zeitraum(anbieter, netz, START.replace(tzinfo=ende.tzinfo), ende)
    assert netz.endpunkte() == [AROME]
    assert (reihe.meta.extension_from, reihe.meta.extension_model) == (None, None)


@pytest.mark.parametrize("ende", [
    datetime(2026, 12, 18, 7, tzinfo=timezone.utc),  # nur die Endstunde selbst fehlt
    datetime(2026, 12, 18, 9, tzinfo=timezone.utc),
    datetime(2026, 12, 18, 10, 30, tzinfo=timezone(timedelta(hours=1))),  # 09:30 UTC
])
def test_ac7_ende_hinter_dem_modellende_ergaenzt_den_rest_der_antwort(anbieter, ende):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH})
    reihe = _abruf_zeitraum(anbieter, netz, START, ende)
    assert netz.endpunkte() == [AROME, ICON]
    ergaenzt = [d.ts.hour for d in _teile(reihe)[1] if d.t2m_c is not None]
    assert ergaenzt == list(range(7, 24))


def test_ac7_gewitter_nach_dem_angefragten_ende_kommt_aus_demselben_zusatzabruf(anbieter):
    """Etappe bis 19 UTC, Gewitter um 22 UTC: der Nachtzusatz des Trip-Ausblicks liest
    diese Stunde. 500 J/kg tragen ICON-EU in Frankreich keine Gewitterstufe."""
    from app.models import ThunderLevel

    def je(pfad, groesse, t):
        if groesse == "cape":
            return 500.0
        if groesse == "weather_code":
            return 95 if pfad == ICON and t.hour == 22 else 1
        return ...

    netz = OpenMeteo(ende={AROME: ENDE_FRUEH}, je=je)
    reihe = _abruf_zeitraum(anbieter, netz, *(
        datetime(2026, 12, 18, h, tzinfo=timezone.utc) for h in (8, 19)))
    assert netz.abrufe == [(e, "2026-12-18", "2026-12-18") for e in (AROME, ICON)]
    stufen = {d.ts.hour: d.thunder_level for d in reihe.data}
    assert stufen[22] == ThunderLevel.HIGH
    assert stufen[21] == stufen[23] == ThunderLevel.NONE
    assert [t.hour for t in reihe.meta.extension_cape_hours] == list(range(7, 24))


def test_ac7_zusatzabruf_fragt_keinen_weiteren_tag(anbieter):
    """00:30 Uhr MEZ am 19. ist 23:30 UTC am 18.: gebraucht wird nur der 18."""
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH})
    _abruf_zeitraum(anbieter, netz, START,
                    datetime(2026, 12, 19, 0, 30, tzinfo=timezone(timedelta(hours=1))))
    assert netz.abrufe == [(AROME, "2026-12-15", "2026-12-19"), (ICON, "2026-12-18", "2026-12-18")]


def test_ac7_kandidat_muss_nur_bis_zum_angefragten_ende_reichen(anbieter):
    """ICON endet 9 UTC, angefragt ist bis 9 UTC: kein dritter Abruf."""
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH, ICON: datetime(2026, 12, 18, 9)})
    _abruf_zeitraum(anbieter, netz, START, datetime(2026, 12, 18, 9, tzinfo=timezone.utc))
    assert netz.endpunkte() == [AROME, ICON]


def test_ac7_stunden_vor_dem_start_kommen_aus_demselben_zusatzabruf(anbieter):
    """Etappe 10-14 UTC: das Tagesfenster des ersten Etappenteils beginnt vor dem Start,
    der Trip-Bericht liest diese Stunden aus derselben Reihe."""
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH})
    reihe = _abruf_zeitraum(anbieter, netz, *(
        datetime(2026, 12, 18, h, tzinfo=timezone.utc) for h in (10, 14)))
    assert netz.abrufe == [(e, "2026-12-18", "2026-12-18") for e in (AROME, ICON)]
    assert [d.ts.hour for d in reihe.data if d.t2m_c is not None] == list(range(24))


# --- AC-6: welche Reihe gewinnt --------------------------------------------


def test_ac6_modell_ohne_reichweite_hinter_dem_ende_gilt_nicht_als_quelle(anbieter):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH, ICON: datetime(2026, 12, 18, 4)},
                     status={ECMWF: 503})
    meta = _abruf(anbieter, netz).meta
    assert netz.endpunkte() == [AROME, ICON, ECMWF]
    assert (meta.extension_from, meta.extension_model) == (None, None)


@pytest.mark.parametrize("icon, ecmwf, quelle", [(8, 12, "ecmwf_ifs04"), (12, 8, "icon_eu")])
def test_ac6_deckt_keines_alles_ab_gewinnt_das_weitest_reichende(anbieter, icon, ecmwf, quelle):
    netz = OpenMeteo(ende={AROME: ENDE_FRUEH, ICON: datetime(2026, 12, 18, icon),
                           ECMWF: datetime(2026, 12, 18, ecmwf)})
    reihe = _abruf(anbieter, netz)
    assert reihe.meta.extension_model == quelle
    assert max(d.ts.hour for d in _teile(reihe)[1] if d.t2m_c is not None) == 12


# --- AC-10: Start = Ende ist kein Fenster über Mitternacht -----------------


def test_ac10_start_gleich_ende_braucht_keinen_folgemorgen(anbieter, monkeypatch):
    """Fenster 15-15 (nur über den Sofortvergleich möglich), letzter Wert Fr 15 Uhr MEZ:
    alle drei Tage bleiben."""
    from datetime import date

    from services.comparison_engine import ComparisonEngine
    from tests.tdd._ausblick_tagesfenster_helfer import ZIELTAG, ort

    netz = OpenMeteo(ende={AROME: datetime(2026, 12, 18, 14)}, status={ICON: 503, ECMWF: 503})
    anbieter_einhaengen(monkeypatch, anbieter(netz))
    with freeze_time(JETZT):
        ergebnis = ComparisonEngine.run([ort()], (15, 15), ZIELTAG, official_alerts_enabled=False)
    tage = {dp.ts.date() for dp in ergebnis.locations[0].outlook_hourly_data if dp.ts.hour == 14}
    assert tage == {date(2026, 12, n) for n in (16, 17, 18)}
