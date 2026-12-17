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
    "freezing_level_height": 1500.0, "uv_index": 1.0, "direct_normal_irradiance": 300.0,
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
    liste.write_text(json.dumps({"probe_date": "2026-12-15", "models": {}}))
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
