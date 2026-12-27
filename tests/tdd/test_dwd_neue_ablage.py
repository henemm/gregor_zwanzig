"""TDD RED -- #3878: DWD-Direktabruf aus der neuen Ablage (Dreiecksgitter).

Spec: docs/specs/modules/fix_3878_dwd_neue_ablage.md (AC-1 .. AC-9; AC-10 in den
beiden `*_parameter_names_live.py`, AC-11 nach der Auslieferung).

Testart: Kern-Schicht, kein Netz ausser localhost, keine Mocks. Ein echter lokaler
HTTP-Dienst (`tests/_dwd_neue_ablage.py`) beantwortet genau das neue Adressschema
und 404 fuer alles andere. Geprueft wird ueber die oeffentlichen Abrufwege
`fetch_thunder_signals_named` und `fetch_forecast`; nur die Zellsuche hat zusaetzlich
einen Reihenvergleich gegen eine eigene Grosskreis-Rechnung.

ROT vor der Umsetzung: die Provider fragen die abgeschaltete Adresse ab (404 beim
lokalen Dienst wie beim DWD), und `providers.dwd_icon_gitter` gibt es nicht.

Der Koordinatenspeicher lebt im Prozess. Tests, die CLAT/CLON-Abrufe zaehlen oder
scheitern lassen, nutzen deshalb je ein Gitter mit frischer Kennung.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
import tenacity

from app.config import Location
from providers import dwd, dwd_eu
from providers.base import ProviderRequestError, ThunderSourceUnavailableError
from _dwd_neue_ablage import (
    Gitter, Haenger, ablage_server, alte_aufzeichnung, alter_wert, altes_gitter,
    gitter_lader, koordinaten_antwort, konstante_datei, kunst_gitter, lauf_text,
    lies_unabhaengig, naechste_zelle_unabhaengig, neue_aufzeichnung,
    neue_kennung, neues_gitter, werte_datei,
)

pytestmark = pytest.mark.timeout(60)


@dataclass(frozen=True)
class Modell:
    """Ein Gewitterweg: Modul, Klasse, Gitterart, ein Ort mitten im Kunstgitter."""

    kuerzel: str
    modul: object
    klasse: type
    max_km: float
    ort: Location
    param: str       # Abrufname des Signals, an dem Werte geprueft werden
    signal: str      # Name im Ergebnis
    versuche: int    # Anlaeufe bei 503

    def lauf(self) -> datetime:
        return self.modul._latest_run(_Festuhr.now(timezone.utc))

    def kandidaten(self) -> list[datetime]:
        return self.modul._thunder_run_candidates(_Festuhr.now(timezone.utc))

    def abruf(self, ort=None, stunden: int = 2, ab_h: int = 0):
        """Fenster beginnt am Lauf: kein Anker-Abruf, Offsets = Zeitschritte."""
        start = self.lauf() + timedelta(hours=ab_h)
        return self.klasse().fetch_thunder_signals_named(
            ort or self.ort, start, start + timedelta(hours=stunden))

    def gitter(self, **kw) -> Gitter:
        return kunst_gitter(self.kuerzel, [(self.ort.latitude, self.ort.longitude)], **kw)


D2 = Modell("d2", dwd, dwd.DwdDirectProvider, 3.0,
            Location(latitude=46.40, longitude=12.52, name="Karnischer Hoehenweg"),
            "lpi", "lpi", dwd.THUNDER_RETRY_ATTEMPTS)
EU = Modell("eu", dwd_eu, dwd_eu.DwdEuDirectProvider, 9.0,
            Location(latitude=41.8125, longitude=13.375, name="Abruzzen"),
            "lpi_con_max", "lpi", dwd_eu.RETRY_ATTEMPTS)
BEIDE = [pytest.param(D2, id="de_direct"), pytest.param(EU, id="eu_direct")]


class _Festuhr(datetime):
    """Feste Uhr (#3894): Test und Abrufweg sehen denselben Augenblick. Mit der echten
    Uhr fiel `Modell.lauf()` im Test und `_latest_run(now)` im Abruf zu jeder vollen
    dritten Stunde UTC auf verschiedene Laeufe, und das Fenster lag vor dem neuen Lauf."""

    jetzt: datetime = datetime.now(timezone.utc)

    @classmethod
    def now(cls, tz=None):
        return cls.jetzt if tz is None else cls.jetzt.astimezone(tz)


def _uhr_festsetzen(monkeypatch, jetzt: datetime) -> None:
    monkeypatch.setattr(_Festuhr, "jetzt", jetzt)
    monkeypatch.setattr(dwd, "datetime", _Festuhr)
    monkeypatch.setattr(dwd_eu, "datetime", _Festuhr)


@pytest.fixture(autouse=True)
def _ausgangslage(monkeypatch):
    _uhr_festsetzen(monkeypatch, datetime.now(timezone.utc))
    dwd._RASTER_CACHE.clear()
    for methode in (dwd.DwdDirectProvider._request, dwd.DwdDirectProvider._thunder_request,
                    dwd_eu.DwdEuDirectProvider._request):
        monkeypatch.setattr(methode.retry, "wait", tenacity.wait_none())
    yield
    dwd._RASTER_CACHE.clear()


def _werte(ergebnis: dict) -> list:
    return [w for reihe in ergebnis.values() for w in reihe.values()]


# ---------------------------------------------------------------------------
# Adresse
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("modul,param,erwartet", [
    (dwd, "uh_max_med", "https://opendata.dwd.de/weather/nwp/v1/m/icon-d2/p/"
                        "UH_MAX_MED/r/2026-12-16T03%3A00/s/PT007H00M.grib2"),
    (dwd_eu, "lpi_con_max", "https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/"
                            "LPI_CON_MAX/r/2026-12-16T03%3A00/s/PT007H00M.grib2"),
])
def test_adresse_folgt_der_neuen_ablage(modul, param, erwartet):
    """Wortgleich zur am 16.12.2026 beim Dienst gemessenen Adresse."""
    lauf = datetime(2026, 12, 16, 3, tzinfo=timezone.utc)
    assert modul._build_url(lauf, 7, param) == erwartet


# ---------------------------------------------------------------------------
# AC-1 / AC-2: dieselben Werte wie vor dem Umstieg
# ---------------------------------------------------------------------------

D2_AUFZEICHNUNGEN = {
    "lpi": "icon_d2_alpen_lpi_2026080315_024.grib2.bz2",
    "grau_gsp": "icon_d2_alpen_grau_gsp_2026080315_024.grib2.bz2",
    "cin_ml": "icon_d2_alpen_cin_ml_2026081103_012.grib2.bz2",
    "sdi_2": "icon_d2_alpen_sdi2_2026081103_012.grib2.bz2",
    "cape_ml": "icon_d2_alpen_cape_ml_2026081103_012.grib2.bz2",
    "lpi_max": "icon_d2_alpen_lpi_max_2026081103_012.grib2.bz2",
    "uh_max_med": "icon_d2_alpen_uh_max_med_2026081103_012.grib2.bz2",
    "uh_max": "icon_d2_alpen_uh_max_2026081103_012.grib2.bz2",
    "uh_max_low": "icon_d2_alpen_uh_max_low_2026081103_012.grib2.bz2",
}
EU_AUFZEICHNUNGEN = {
    "lpi_con_max": "icon_eu_abruzzen_lpi_con_max_2026080400_015.grib2.bz2",
    "cape_ml": "icon_eu_abruzzen_cape_ml_2026081100_000.grib2.bz2",
    "cape_con": "icon_eu_abruzzen_cape_con_2026081100_000.grib2.bz2",
    "cin_ml": "icon_eu_abruzzen_cin_ml_2026081100_000.grib2.bz2",
}
_STURM = Location(latitude=44.34, longitude=7.56, name="Ligurische Alpen")
_MONTBLANC = Location(latitude=45.84, longitude=6.84, name="Mont-Blanc-Gebiet")


def _aus_aufzeichnungen(namen: dict):
    return lambda a: alte_aufzeichnung(namen[a.param]) if a.param in namen else None


def test_ac1_de_direct_liefert_alle_neun_groessen_mit_den_werten_vor_dem_umstieg(
    monkeypatch,
):
    """AC-1: Given die Gewitterlage der Alpen-Aufzeichnungen in der neuen Ablage, When
    `de_direct` sie fuer drei Alpen-Orte abruft, Then tragen alle neun Groessen exakt
    den Wert, den die unveraenderte alte Datei an diesem Ort traegt. `grau_gsp` ist
    kumuliert: erste Stunde = Rohwert, danach 0 (jeder Schritt dieselbe Datei)."""
    assert set(D2_AUFZEICHNUNGEN) == set(dwd.THUNDER_PARAMS)
    orte = (_STURM, D2.ort, _MONTBLANC)
    with ablage_server(monkeypatch, dwd, gitter=altes_gitter("d2"),
                       daten=_aus_aufzeichnungen(D2_AUFZEICHNUNGEN)) as srv:
        ergebnisse = [D2.abruf(ort) for ort in orte]
    assert srv.fremde_pfade == []

    belegt = set()
    for ort, ergebnis in zip(orte, ergebnisse):
        for param, datei in D2_AUFZEICHNUNGEN.items():
            roh = alter_wert(datei, ort.latitude, ort.longitude)
            soll = {1: roh, 2: roh}
            if roh >= 9999.0 or (param == "cin_ml" and roh <= -999.9):
                soll = {1: None, 2: None}
            elif param == "grau_gsp":
                soll = {1: round(roh, 4), 2: 0.0}
            assert ergebnis[param] == soll, f"{ort.name}, {param}"
            if roh != 0.0 and soll[1] is not None:
                belegt.add(param)
    assert belegt == set(D2_AUFZEICHNUNGEN), (
        f"ohne aussagekraeftigen Wert: {set(D2_AUFZEICHNUNGEN) - belegt}")


def test_ac2_eu_direct_liefert_die_vier_groessen_mit_den_werten_vor_dem_umstieg(
    monkeypatch,
):
    """AC-2: wie AC-1 fuer ICON-EU; Signalname `lpi` fuer `lpi_con_max`."""
    orte = (EU.ort, Location(latitude=43.5, longitude=12.25, name="Umbrien"))
    with ablage_server(monkeypatch, dwd_eu, gitter=altes_gitter("eu"),
                       daten=_aus_aufzeichnungen(EU_AUFZEICHNUNGEN)) as srv:
        ergebnisse = [EU.abruf(ort) for ort in orte]
    assert srv.fremde_pfade == []

    for param, datei in EU_AUFZEICHNUNGEN.items():
        assert alter_wert(datei, EU.ort.latitude, EU.ort.longitude) > 0, param
        signal = "lpi" if param == "lpi_con_max" else param
        for ort, ergebnis in zip(orte, ergebnisse):
            roh = alter_wert(datei, ort.latitude, ort.longitude)
            soll = None if param == "cin_ml" and roh <= -999.9 else roh
            assert ergebnis[signal] == {1: soll, 2: soll}, f"{ort.name}, {param}"


# ---------------------------------------------------------------------------
# AC-3: Grundvorhersage im Open-Meteo-Totalausfall
# ---------------------------------------------------------------------------

_BERLIN = Location(latitude=52.52, longitude=13.40, name="Berlin")


def _grunddatei(gitter: Gitter, abruf):
    """Temperatur steigt, Wind (3h, 4h)/10 m/s, Regen kumuliert 0,1*h(h+1)/2."""
    h = abruf.stunde
    werte = {"t_2m": -3.0 + 0.5 * h, "u_10m": 0.3 * h, "v_10m": -0.4 * h,
             "tot_prec": 0.1 * h * (h + 1) / 2}
    return konstante_datei(gitter, werte[abruf.param]) if abruf.param in werte else None


def test_ac3_totalausfall_liefert_24_stunden_temperatur_wind_und_regen(
    monkeypatch, tmp_path,
):
    """AC-3: Given jeder Open-Meteo-Endpunkt antwortet 503, When die Vorhersage fuer
    Berlin angefordert wird, Then kommen 24 Stundenwerte je Groesse vom DWD: jeder
    Wert an seiner Stunde, Regen als Differenz der Kumulation. Jede Datei wird einmal
    geladen, die Koordinaten einmal fuer alle 96 Dateien."""
    from tests.tdd.test_dwd_direct_fallback import (
        _registered_test_direct_provider, _total_outage_seam,
    )

    gitter = kunst_gitter("d2", [(52.52, 13.40)], halbe_weite=0.1)
    lauf = D2.lauf()
    with ablage_server(
        monkeypatch, dwd, gitter=gitter,
        daten=lambda a: _grunddatei(gitter, a),
    ) as srv, _registered_test_direct_provider("de_direct", dwd.DwdDirectProvider), \
            _total_outage_seam(monkeypatch, tmp_path) as (provider, _om, _diag):
        reihe = provider.fetch_forecast(_BERLIN, enrich_ensemble=False)

    assert reihe.meta.fallback_model == "de_direct"
    assert len(reihe.data) == 24
    for h, punkt in enumerate(reihe.data, start=1):
        ts = punkt.ts if punkt.ts.tzinfo else punkt.ts.replace(tzinfo=timezone.utc)
        assert ts == lauf + timedelta(hours=h)
        assert punkt.t2m_c == round(-3.0 + 0.5 * h, 1), h
        assert punkt.wind10m_kmh == pytest.approx(0.5 * h * 3.6, abs=0.06), h
        assert punkt.precip_1h_mm == round(0.1 * h, 1), h

    grund = [a for a in srv.datenabrufe if a.param in dwd.PARAMS]
    assert sorted(grund) == sorted(
        (p, lauf_text(lauf), h) for p in dwd.PARAMS for h in range(1, 25))
    assert sorted(srv.koordinatenabrufe) == [
        ("clat", lauf_text(lauf), 0), ("clon", lauf_text(lauf), 0)]


# ---------------------------------------------------------------------------
# AC-4: die naechste Zelle
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("modell,param,datei,tabelle", [
    pytest.param(D2, "lpi", "neu_icon_d2_t_2m_2026121600_012.grib2", {
        (47.27, 11.39): 477378, (47.421, 10.985): 405121, (51.8, 10.617): 180327,
    }, id="icon_d2"),
    pytest.param(EU, "cape_ml", "neu_icon_eu_cape_ml_2026121600_012.grib2", {
        (39.7, 2.9): 502983, (40.6, 13.9): 542744, (35.2, 24.9): 637069,
    }, id="icon_eu"),
])
def test_ac4_echte_neue_dateien_liefern_den_wert_der_naechsten_zelle(
    monkeypatch, modell, param, datei, tabelle,
):
    """AC-4: Given echte CLAT-, CLON- und Datendateien der neuen Ablage, When je drei
    Orte abgerufen werden, Then kommt exakt der Wert der Zelle, die eine eigene
    Grosskreis-Rechnung ueber alle Zellen findet. Alle umliegenden Zellen tragen dort
    andere Werte: ein Versatz um eine Zelle oder vertauschte Achsen fallen auf.

    Die D2-Aufzeichnung ist T_2M; sie laeuft hier unter `lpi`, weil der Gewitterweg
    ungerundet liefert (gerundet waeren Innsbruck und seine Nachbarzelle gleich)."""
    gitter, inhalt = neues_gitter(modell.kuerzel), neue_aufzeichnung(datei)
    werte, _fehlwert, kennung = lies_unabhaengig(inhalt)
    assert kennung == gitter.kennung and len(werte) == len(gitter)
    with ablage_server(monkeypatch, modell.modul, gitter=gitter,
                       daten=lambda a: inhalt if a.param == param else None):
        for (lat, lon), zelle in tabelle.items():
            assert naechste_zelle_unabhaengig(gitter, lat, lon)[0] == zelle
            umkreis = np.hypot(gitter.lat - lat, (gitter.lon - lon) * 0.7) < 0.1
            nachbarn = np.flatnonzero(umkreis & (np.arange(len(gitter)) != zelle))
            assert len(nachbarn) >= 3 and werte[zelle] not in werte[nachbarn]
            ergebnis = modell.abruf(Location(latitude=lat, longitude=lon))
            assert ergebnis[param] == {1: werte[zelle], 2: werte[zelle]}, (lat, lon)


def _inselgitter(modell: Modell, zellen: list[tuple[float, float]]) -> Gitter:
    lat, lon = np.array(zellen, dtype="float64").T
    return Gitter(neue_kennung(modell.kuerzel), lat, lon)


@pytest.mark.parametrize("modell,ort,zellen,erwartet", [
    # 55 Grad Nord: 0,030 Grad Laenge sind 1,9 km, 0,020 Grad Breite 2,2 km. Ohne
    # Gewichtung mit cos(Breite) gewaenne die zweite Zelle.
    pytest.param(D2, (55.0, 10.0), [(55.0, 10.03), (55.02, 10.0)], 0, id="cos_breite"),
    # Gegenprobe: 0,036 Grad Laenge sind 2,3 km, jetzt ist die Breite naeher.
    pytest.param(D2, (55.0, 10.0), [(55.0, 10.036), (55.02, 10.0)], 1, id="cos_breite_gegenprobe"),
    # Ueber den 180. Laengengrad: 0,02 Grad nach Osten gegen 0,04 Grad nach Westen.
    pytest.param(EU, (60.0, 179.99), [(60.0, -179.99), (60.0, 179.95)], 0, id="umlauf_180"),
    # Laengen der Datei als 0..360, Ort westlich von Greenwich.
    pytest.param(EU, (50.0, -0.01), [(50.0, 0.04), (50.0, 359.98)], 1, id="umlauf_360"),
])
def test_ac4_abstand_gewichtet_die_laenge_und_beachtet_den_umlauf(
    monkeypatch, modell, ort, zellen, erwartet,
):
    gitter = _inselgitter(modell, zellen)
    assert naechste_zelle_unabhaengig(gitter, *ort)[0] == erwartet
    inhalt = werte_datei(gitter, [11.0 + i for i in range(len(zellen))])
    with ablage_server(monkeypatch, modell.modul, gitter=gitter, daten=lambda a: inhalt):
        ergebnis = modell.abruf(Location(latitude=ort[0], longitude=ort[1]))
    assert ergebnis[modell.signal] == {1: 11.0 + erwartet, 2: 11.0 + erwartet}


@pytest.mark.parametrize("modell", BEIDE)
def test_ac4_zellsuche_trifft_an_100_orten_die_naechste_zelle(modell):
    """Reihenvergleich auf dem echten Gitter gegen die Grosskreis-Rechnung. Zwei fast
    gleich weite Zellen duerfen tauschen: verglichen wird der Abstand auf 10 m."""
    from providers import dwd_icon_gitter

    gitter = neues_gitter(modell.kuerzel)
    produktiv = gitter_lader(gitter)(gitter.kennung, len(gitter))
    zufall = np.random.default_rng(3878)
    for mitte in zufall.choice(len(gitter), 100, replace=False):
        lat, lon = (float(x[mitte]) + zufall.uniform(-0.03, 0.03)
                    for x in (gitter.lat, gitter.lon))
        soll, soll_km = naechste_zelle_unabhaengig(gitter, lat, lon)
        if abs(soll_km - modell.max_km) < 0.1:
            continue
        ist = dwd_icon_gitter.naechste_zelle(produktiv, lat, lon, modell.max_km)
        if soll_km > modell.max_km:
            assert ist is None, (lat, lon, soll_km)
        elif ist != soll:
            nah = Gitter(b"", gitter.lat[[ist]], gitter.lon[[ist]])
            assert naechste_zelle_unabhaengig(nah, lat, lon)[1] < soll_km + 0.01, (lat, lon)


# ---------------------------------------------------------------------------
# AC-5: keine Angabe ausserhalb des Gebiets und bei Fehlwert
# ---------------------------------------------------------------------------

_KM_JE_GRAD = 111.195


@pytest.mark.parametrize("modell", BEIDE)
def test_ac5_hoechstabstand_gilt_knapp_darunter_und_knapp_darueber(monkeypatch, modell):
    """AC-5: 3 km (D2) bzw. 9 km (EU) ab der Randzelle, nach Norden und nach Osten.
    Knapp darunter kommt der Wert, knapp darueber keine Angabe (nicht 0, nicht der
    Randwert). Nach Osten zaehlt die gewichtete Laenge."""
    gitter = modell.gitter()
    nord, ost = gitter.lat.max(), gitter.lon.max()
    lat, lon = modell.ort.latitude, modell.ort.longitude
    inhalt = konstante_datei(gitter, 7.0)
    with ablage_server(monkeypatch, modell.modul, gitter=gitter, daten=lambda a: inhalt):
        for km, erwartet in ((modell.max_km - 0.1, 7.0), (modell.max_km + 0.1, None)):
            for ort in (
                (nord + km / _KM_JE_GRAD, lon),
                (lat, ost + km / _KM_JE_GRAD / np.cos(np.radians(lat))),
            ):
                assert naechste_zelle_unabhaengig(gitter, *ort)[1] == pytest.approx(km, abs=0.02)
                ergebnis = modell.abruf(Location(latitude=ort[0], longitude=ort[1]))
                assert ergebnis[modell.signal] == {1: erwartet, 2: erwartet}, (km, ort)


def test_ac5_ort_ausserhalb_laedt_in_de_direct_nicht_jedes_mal_neu(monkeypatch):
    """AC-5: Masuren liegt ausserhalb von ICON-D2. Alle neun Groessen bleiben leer, der
    zweite Abruf kommt ohne eine einzige weitere Datei aus."""
    gitter = D2.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    masuren = Location(latitude=54.0, longitude=20.0)
    with ablage_server(monkeypatch, dwd, gitter=gitter, daten=lambda a: inhalt) as srv:
        erster = D2.abruf(masuren)
        geladen = len(srv.datenabrufe), len(srv.koordinatenabrufe)
        zweiter = D2.abruf(masuren)
        assert (len(srv.datenabrufe), len(srv.koordinatenabrufe)) == geladen == (18, 2)
        innen = D2.abruf()
    assert len(_werte(erster)) == 18 and set(_werte(erster)) == {None}
    assert zweiter == erster
    assert innen["lpi"] == {1: 7.0, 2: 7.0}, "der leere Eintrag verdeckt Orte im Gebiet"


def test_ac5_ort_ausserhalb_von_icon_eu_bleibt_leer(monkeypatch):
    gitter = EU.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    with ablage_server(monkeypatch, dwd_eu, gitter=gitter, daten=lambda a: inhalt) as srv:
        ergebnis = EU.abruf(Location(latitude=40.7, longitude=-74.0, name="New York"))
    assert len(srv.datenabrufe) == 8
    assert len(_werte(ergebnis)) == 8 and set(_werte(ergebnis)) == {None}


@pytest.mark.parametrize("modell", BEIDE)
def test_ac5_als_fehlwert_markierte_zelle_bleibt_leer(monkeypatch, modell):
    """AC-5: die naechste Zelle ist in der Datei als Fehlwert markiert, alle Nachbarn
    tragen 7,0. Erwartet: keine Angabe, weder 9999 noch der Wert eines Nachbarn."""
    gitter = modell.gitter()
    zelle, _km = naechste_zelle_unabhaengig(gitter, modell.ort.latitude, modell.ort.longitude)
    fehlt = np.arange(len(gitter)) == zelle
    inhalt = werte_datei(gitter, np.full(len(gitter), 7.0), fehlt=fehlt)
    nachbar = Location(latitude=float(gitter.lat[zelle + 1]), longitude=float(gitter.lon[zelle + 1]))
    with ablage_server(monkeypatch, modell.modul, gitter=gitter, daten=lambda a: inhalt) as srv:
        ergebnis = modell.abruf()
        geladen = len(srv.datenabrufe)
        if modell is D2:
            assert modell.abruf() == ergebnis and len(srv.datenabrufe) == geladen
        assert modell.abruf(nachbar)[modell.signal] == {1: 7.0, 2: 7.0}
    assert _werte(ergebnis) and set(_werte(ergebnis)) == {None}


def test_ac5_unmarkierte_9999_gilt_nur_bei_icon_d2_als_fehlwert(monkeypatch):
    """ICON-D2 kennt 9999 als Fehlwert auch ohne Markierung (#1354). ICON-EU hat keinen
    festen Fehlwert: dort zaehlt nur die Markierung der Datei."""
    for modell, erwartet in ((D2, None), (EU, 9999.0)):
        gitter = modell.gitter()
        inhalt = konstante_datei(gitter, 9999.0)
        with ablage_server(monkeypatch, modell.modul, gitter=gitter, daten=lambda a: inhalt):
            assert modell.abruf()[modell.signal] == {1: erwartet, 2: erwartet}


@pytest.mark.parametrize("modell", BEIDE)
def test_ac5_cin_marker_bleibt_leer_nur_fuer_cin(monkeypatch, modell):
    """-999,9 heisst bei `cin_ml` "keine Aussage", bei jeder anderen Groesse nicht."""
    gitter = modell.gitter()
    inhalt = konstante_datei(gitter, -999.9)
    with ablage_server(monkeypatch, modell.modul, gitter=gitter, daten=lambda a: inhalt):
        ergebnis = modell.abruf()
    assert ergebnis["cin_ml"] == {1: None, 2: None}
    assert ergebnis["cape_ml"] == pytest.approx({1: -999.9, 2: -999.9}, abs=1e-3)


def test_ac5_nan_ohne_markierung_ist_in_eu_keine_angabe(monkeypatch):
    """Die Zelle am Ort traegt NaN, die Datei markiert keinen Fehlwert: keine Angabe.
    Eine Zelle weiter noerdlich steht ein echter Wert."""
    gitter = EU.gitter()
    zelle, _km = naechste_zelle_unabhaengig(gitter, EU.ort.latitude, EU.ort.longitude)
    werte = np.full(len(gitter), 7.0)
    werte[zelle] = np.nan
    inhalt = werte_datei(gitter, werte)
    gelesen, fehlwert, _kennung = lies_unabhaengig(inhalt)
    assert np.isnan(gelesen[zelle]) and fehlwert is None
    nachbar = Location(latitude=EU.ort.latitude + 0.0625, longitude=EU.ort.longitude)
    with ablage_server(monkeypatch, dwd_eu, gitter=gitter, daten=lambda a: inhalt):
        assert set(_werte(EU.abruf())) == {None}
        assert set(_werte(EU.abruf(nachbar))) == {7.0}


def test_ac5_zwei_orte_ausserhalb_werden_beide_gemerkt(monkeypatch):
    """Zwei verschiedene Orte ausserhalb des Gebiets nutzen dieselben Dateien. Beide
    bleiben ohne Angabe, und keiner von beiden laedt beim zweiten Mal erneut."""
    gitter = D2.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    orte = [Location(latitude=39.0, longitude=3.0), Location(latitude=60.0, longitude=25.0)]
    with ablage_server(monkeypatch, dwd, gitter=gitter, daten=lambda a: inhalt) as srv:
        for ort in orte:
            assert set(_werte(D2.abruf(ort))) == {None}
        assert srv.datenabrufe
        srv.leeren()
        for ort in orte:
            assert set(_werte(D2.abruf(ort))) == {None}
        assert srv.datenabrufe == []


# ---------------------------------------------------------------------------
# AC-6: Koordinaten fehlen, sind gestoert oder passen nicht
# ---------------------------------------------------------------------------

def _gestoerte_koordinaten(gitter: Gitter, art: str, betroffen: tuple[str, ...]):
    fremd = gitter.mit_kennung(neue_kennung("d2"))
    kuerzer = Gitter(gitter.kennung, gitter.lat[:-1], gitter.lon[:-1])
    ersatz = {
        "404": lambda p: 404, "503": lambda p: 503, "unlesbar": lambda p: b"kein GRIB",
        "falsche_kennung": fremd.datei, "falsche_zellzahl": kuerzer.datei,
    }[art]
    return lambda a: (ersatz(a.param) if a.param in betroffen
                      else koordinaten_antwort(a, gitter))


_STOERUNGEN = [
    pytest.param(art, betroffen, id=f"{art}-{'+'.join(betroffen)}")
    for art in ("404", "503", "unlesbar", "falsche_kennung", "falsche_zellzahl")
    for betroffen in (("clat",), ("clon",), ("clat", "clon"))
]


@pytest.mark.parametrize("art,betroffen", _STOERUNGEN)
def test_ac6_de_direct_meldet_ausfall_ohne_laufrueckfall_und_erholt_sich(
    monkeypatch, art, betroffen,
):
    """AC-6: Given Koordinaten fehlen, sind gestoert oder passen nicht zu den Daten,
    When Gewittersignale abgerufen werden, Then zaehlt jeder Abruf als gescheitert
    (Totalausfall-Ausnahme, nie "kein Gewitter"), nur der neueste Lauf wird angefragt
    (ein 404 auf CLAT heisst nicht "Lauf fehlt"), und sobald die Koordinaten da sind,
    liefert derselbe Provider Werte."""
    gitter = D2.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    with ablage_server(monkeypatch, dwd, daten=lambda a: inhalt,
                       koordinaten=_gestoerte_koordinaten(gitter, art, betroffen)) as srv:
        with pytest.raises(ThunderSourceUnavailableError):
            D2.abruf()
        assert srv.koordinatenabrufe, "Koordinaten wurden nie angefragt"
        laeufe = {a.lauf for a in srv.datenabrufe + srv.koordinatenabrufe}
        assert laeufe == {lauf_text(D2.lauf())}

        srv.koordinaten = lambda a: koordinaten_antwort(a, gitter)
        ergebnis = D2.abruf()
    assert all(ergebnis[p] == {1: 7.0, 2: 7.0}
               for p in dwd.THUNDER_PARAMS if p != "grau_gsp")
    assert ergebnis["grau_gsp"] == {1: 7.0, 2: 0.0}


@pytest.mark.parametrize("art,betroffen", _STOERUNGEN)
def test_ac6_eu_direct_meldet_ausfall_ohne_laufrueckfall_und_erholt_sich(
    monkeypatch, caplog, art, betroffen,
):
    """AC-6 fuer ICON-EU: kein aelterer Lauf, eine Warnung, und seit #3879 (ADR-0140)
    wie bei ICON-D2 die Totalausfall-Ausnahme statt "kein Gewitter"."""
    gitter = EU.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    with ablage_server(monkeypatch, dwd_eu, daten=lambda a: inhalt,
                       koordinaten=_gestoerte_koordinaten(gitter, art, betroffen)) as srv:
        with pytest.raises(ThunderSourceUnavailableError):
            EU.abruf()
        assert srv.koordinatenabrufe, "Koordinaten wurden nie angefragt"
        laeufe = {a.lauf for a in srv.datenabrufe + srv.koordinatenabrufe}
        assert laeufe == {lauf_text(EU.lauf())}
        assert [r for r in caplog.records
                if r.name == "dwd_eu" and r.levelname == "WARNING"]

        srv.koordinaten = lambda a: koordinaten_antwort(a, gitter)
        assert set(_werte(EU.abruf())) == {7.0}


@pytest.mark.parametrize("art,betroffen", _STOERUNGEN)
def test_ac6_grundvorhersage_wirft_provider_request_error_und_erholt_sich(
    monkeypatch, art, betroffen,
):
    """AC-6 fuer die Grundvorhersage: die Fallback-Kette kennt nur
    `ProviderRequestError`; nach dem ersten Koordinatenfehler folgt keine weitere Datei."""
    gitter = D2.gitter(halbe_weite=0.1)
    inhalt = konstante_datei(gitter, 7.0)
    with ablage_server(monkeypatch, dwd, daten=lambda a: inhalt,
                       koordinaten=_gestoerte_koordinaten(gitter, art, betroffen)) as srv:
        with pytest.raises(ProviderRequestError):
            dwd.DwdDirectProvider().fetch_forecast(D2.ort)
        assert srv.koordinatenabrufe, "Koordinaten wurden nie angefragt"
        assert srv.datenabrufe == [("t_2m", lauf_text(D2.lauf()), 1)]

        srv.koordinaten = lambda a: koordinaten_antwort(a, gitter)
        reihe = dwd.DwdDirectProvider().fetch_forecast(D2.ort)
    assert [p.t2m_c for p in reihe.data] == [7.0] * 24


def test_ac6_koordinaten_folgen_der_wiederholregel_des_abrufwegs(monkeypatch):
    """503 auf CLAT wird so oft versucht wie eine Datendatei desselben Wegs, 404 nie
    wiederholt. Gezaehlt wird je Datendatei, deren Koordinaten gebraucht wurden."""
    faelle = [
        (dwd, lambda: D2.abruf(stunden=1), dwd.THUNDER_RETRY_ATTEMPTS, D2),
        (dwd, lambda: dwd.DwdDirectProvider().fetch_forecast(D2.ort), dwd.RETRY_ATTEMPTS, D2),
        (dwd_eu, lambda: EU.abruf(stunden=1), dwd_eu.RETRY_ATTEMPTS, EU),
    ]
    for modul, abruf, versuche, modell in faelle:
        for status, erwartet in ((503, versuche), (404, 1)):
            gitter = modell.gitter(halbe_weite=0.1)
            inhalt = konstante_datei(gitter, 7.0)
            with ablage_server(monkeypatch, modul, daten=lambda a: inhalt,
                               koordinaten=lambda a: status) as srv:
                try:
                    abruf()
                except (ProviderRequestError, ThunderSourceUnavailableError):
                    pass
                assert srv.datenabrufe
                je_datei = len(srv.koordinatenabrufe) / len(srv.datenabrufe)
            assert je_datei == erwartet, (modul.__name__, status)


def test_ac6_kurze_stoerung_kostet_nur_die_betroffenen_werte(monkeypatch):
    """Nur der erste Koordinatenabruf scheitert (404): der zweite Wert desselben Abrufs
    versucht es neu. Die Luecke bleibt leer, der Rest kommt aus dem neuesten Lauf, und
    ein Teilausfall ist kein Totalausfall."""
    gitter = D2.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    with ablage_server(monkeypatch, dwd, daten=lambda a: inhalt) as srv:
        srv.koordinaten = lambda a: (
            404 if len(srv.koordinatenabrufe) == 1 else koordinaten_antwort(a, gitter))
        ergebnis = D2.abruf()
        laeufe = {a.lauf for a in srv.datenabrufe + srv.koordinatenabrufe}
    assert laeufe == {lauf_text(D2.lauf())}
    assert ergebnis["lpi"] == {1: None, 2: 7.0}
    assert ergebnis["cape_ml"] == {1: 7.0, 2: 7.0}


@pytest.mark.parametrize("modell,fehlt", [
    pytest.param(D2, "grau_gsp", id="de_direct"), pytest.param(EU, "cape_ml", id="eu_direct")])
def test_ac6_lauf_gilt_nach_der_ersten_geladenen_datei_als_vorhanden(
    monkeypatch, modell, fehlt,
):
    """Die erste Groesse des neuesten Laufs laedt, nur ihre Koordinaten scheitern (404).
    Danach fehlt die zweite Groesse desselben Laufs (404): das ist eine einzelne Luecke,
    kein fehlender Lauf. Kein aelterer Lauf wird angefragt, der Rest kommt vom neuesten."""
    laeufe = [lauf_text(k) for k in modell.kandidaten()]
    gitter = modell.gitter()

    def daten(abruf):
        if abruf == (fehlt, laeufe[0], 1):
            return None
        return konstante_datei(gitter, 1000.0 * laeufe.index(abruf.lauf) + 1)

    with ablage_server(monkeypatch, modell.modul, daten=daten) as srv:
        srv.koordinaten = lambda a: (
            404 if len(srv.koordinatenabrufe) == 1 else koordinaten_antwort(a, gitter))
        ergebnis = modell.abruf(stunden=1)
        angefragt = {a.lauf for a in srv.datenabrufe + srv.koordinatenabrufe}
    assert angefragt == {laeufe[0]}
    ohne_wert = {modell.signal, fehlt}
    assert ergebnis == {s: {1: None if s in ohne_wert else 1.0} for s in ergebnis}


@pytest.mark.parametrize("stufen", [0, 1], ids=["neuester_lauf", "nach_laufrueckfall"])
def test_ac6_vorwaermen_ohne_koordinaten_gilt_als_fehlgeschlagen(monkeypatch, caplog, stufen):
    """Geladene Dateien ohne Koordinaten sind kein vorgewaermtes Fenster, auch wenn vorher
    auf den aelteren Lauf zurueckgefallen wurde. Gegenprobe: mit Koordinaten keine Warnung."""
    laeufe = [lauf_text(k) for k in D2.kandidaten()]
    gitter = D2.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    fenster = [(D2.lauf(), D2.lauf() + timedelta(hours=1))]

    def warnungen():
        caplog.clear()
        dwd.DwdDirectProvider().prewarm_windows(D2.ort, fenster)
        return [r for r in caplog.records if "Vorwärmen fehlgeschlagen" in r.getMessage()]

    with ablage_server(monkeypatch, dwd, koordinaten=lambda a: 404,
                       daten=lambda a: inhalt if a.lauf in laeufe[stufen:] else None) as srv:
        assert len(warnungen()) == 1
        assert srv.koordinatenabrufe, "Koordinaten wurden nie angefragt"
        srv.koordinaten = lambda a: koordinaten_antwort(a, gitter)
        assert warnungen() == []


@pytest.mark.parametrize("modell", BEIDE)
def test_ac6_andere_zellzahl_bei_bekanntem_gitter_ist_ein_koordinatenfehler(monkeypatch, modell):
    """Das Gitter liegt schon im Speicher, eine Datendatei traegt dieselbe Kennung, aber
    eine Zelle weniger: die Zuordnung waere geraten, also kein Wert."""
    gitter = modell.gitter()
    kuerzer = Gitter(gitter.kennung, gitter.lat[:-1], gitter.lon[:-1])
    stand = {"inhalt": konstante_datei(gitter, 7.0)}
    with ablage_server(monkeypatch, modell.modul, gitter=gitter,
                       daten=lambda a: stand["inhalt"]) as srv:
        assert modell.abruf()[modell.signal] == {1: 7.0, 2: 7.0}
        stand["inhalt"] = konstante_datei(kuerzer, 7.0)
        dwd._RASTER_CACHE.clear()
        srv.leeren()
        with pytest.raises(ThunderSourceUnavailableError):  # beide Quellen seit #3879
            modell.abruf()
        assert srv.datenabrufe and srv.koordinatenabrufe == []


# --- Gesamtfrist ------------------------------------------------------------

@pytest.mark.parametrize("fall", ["de_direct", "eu_direct", "grundvorhersage"])
def test_haengende_koordinaten_dehnen_den_abruf_nicht_ueber_die_frist(monkeypatch, fall):
    """CLAT/CLON haengen 30 s, das Budget ist 2 s, der Einzel-Timeout 10 bzw. 30 s:
    der Abruf endet trotzdem kurz nach dem Budget. Die Datendatei braucht davon schon
    1,5 s: bekaeme der Koordinatenabruf eine eigene, frische Frist, waeren es 3,5 s."""
    modell = EU if fall == "eu_direct" else D2
    gitter = modell.gitter(halbe_weite=0.1)
    inhalt = konstante_datei(gitter, 7.0)
    name = "FETCH_DEADLINE_SECONDS" if fall == "grundvorhersage" else "THUNDER_FETCH_DEADLINE_SECONDS"
    monkeypatch.setattr(modell.modul, name, 2.0)
    with ablage_server(monkeypatch, modell.modul, daten=lambda a: inhalt, verzoegerung_s=1.5,
                       koordinaten=lambda a: Haenger(30.0)) as srv:
        t0 = time.monotonic()
        if fall == "grundvorhersage":
            with pytest.raises(ProviderRequestError):
                dwd.DwdDirectProvider().fetch_forecast(modell.ort)
        else:
            with pytest.raises(ThunderSourceUnavailableError):  # beide seit #3879
                modell.abruf()
        dauer = time.monotonic() - t0
        assert srv.koordinatenabrufe, "Koordinaten wurden nie angefragt"
    assert 1.7 < dauer < 3.0, f"{dauer:.1f} s bei 2 s Budget"


def test_wartender_abruf_haelt_seine_eigene_frist(monkeypatch):
    """Abruf A (Budget 8 s) haengt beim Laden der Koordinaten und haelt die Sperre des
    Gitters. Abruf B (Budget 1 s) wartet darauf und endet trotzdem nach seinem Budget."""
    gitter = D2.gitter(halbe_weite=0.1)
    inhalt = konstante_datei(gitter, 7.0)

    def abruf(ab_h):
        try:
            D2.abruf(ab_h=ab_h, stunden=1)
        except ThunderSourceUnavailableError:
            pass

    with ablage_server(monkeypatch, dwd, daten=lambda a: inhalt,
                       koordinaten=lambda a: Haenger(30.0)) as srv:
        monkeypatch.setattr(dwd, "THUNDER_FETCH_DEADLINE_SECONDS", 8.0)
        a = threading.Thread(target=abruf, args=(0,))
        a.start()
        ende = time.monotonic() + 5
        while not srv.koordinatenabrufe and time.monotonic() < ende:
            time.sleep(0.02)
        assert srv.koordinatenabrufe, "Abruf A hat die Koordinaten nie angefragt"
        monkeypatch.setattr(dwd, "THUNDER_FETCH_DEADLINE_SECONDS", 1.0)
        t0 = time.monotonic()
        abruf(6)  # andere Stunden: B wartet nicht schon an der Datendatei von A
        dauer = time.monotonic() - t0
        srv.freigabe.set()
        a.join(timeout=15)
    assert dauer < 3.0, f"{dauer:.1f} s bei 1 s Budget"


# ---------------------------------------------------------------------------
# AC-7: Koordinaten je Gitter nur einmal
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("modell", BEIDE)
def test_ac7_gleichzeitige_abrufe_laden_die_koordinaten_einmal(monkeypatch, modell):
    """AC-7: acht gleichzeitige Abrufe an acht Orten, alle im selben neuen Gitter:
    genau ein CLAT und ein CLON. CLAT antwortet verzoegert, damit sich die Abrufe
    beim Laden treffen."""
    gitter = modell.gitter()
    inhalt = konstante_datei(gitter, 7.0)
    tor = threading.Barrier(8)
    ergebnisse: list = []

    def koordinaten(abruf):
        time.sleep(0.4)
        return koordinaten_antwort(abruf, gitter)

    def arbeit(nr):
        ort = Location(latitude=modell.ort.latitude + 0.05 * nr, longitude=modell.ort.longitude)
        tor.wait(timeout=10)
        # Eigene Stunden je Faden: sonst reihte schon die Sperre je Datei sie auf.
        ergebnisse.append(modell.abruf(ort, stunden=1, ab_h=nr)[modell.signal])

    with ablage_server(monkeypatch, modell.modul, daten=lambda a: inhalt,
                       koordinaten=koordinaten) as srv:
        faeden = [threading.Thread(target=arbeit, args=(nr,)) for nr in range(8)]
        for faden in faeden:
            faden.start()
        for faden in faeden:
            faden.join(timeout=30)
        geladen = sorted(a.param for a in srv.koordinatenabrufe)
    assert geladen == ["clat", "clon"]
    assert ergebnisse == [{1: 7.0}] * 8


@pytest.mark.parametrize("modell", BEIDE)
def test_ac7_neuer_lauf_nutzt_das_gitter_weiter_neue_kennung_laedt_neu(monkeypatch, modell):
    """AC-7: zuerst ist nur der vorletzte Lauf da, dann erscheint der neueste mit
    demselben Gitter: kein weiterer Koordinatenabruf. Danach traegt er ein neues Gitter
    mit verschobenen Zellen: CLAT/CLON je einmal neu, aus demselben Lauf, und die
    Zuordnung folgt dem neuen Gitter."""
    neuester, vorletzter = (lauf_text(k) for k in modell.kandidaten()[:2])
    altes = modell.gitter()
    # Zellen in umgekehrter Reihenfolge: wer die alten Koordinaten weiter nutzt,
    # liest einen falschen Wert (der Ort liegt dafuer nicht in der Gittermitte).
    neues = Gitter(neue_kennung(modell.kuerzel), altes.lat[::-1], altes.lon[::-1])
    stand = {"neuester_da": False, "gitter": altes}

    def daten(abruf):
        if abruf.lauf == neuester and not stand["neuester_da"]:
            return None
        g = stand["gitter"]
        return werte_datei(g, np.arange(len(g)) * 0.5)

    ort = Location(latitude=modell.ort.latitude + 0.125, longitude=modell.ort.longitude)

    def wert(g):
        return naechste_zelle_unabhaengig(g, ort.latitude, ort.longitude)[0] * 0.5

    with ablage_server(monkeypatch, modell.modul, daten=daten,
                       koordinaten=lambda a: koordinaten_antwort(a, stand["gitter"])) as srv:
        assert modell.abruf(ort)[modell.signal][1] == wert(altes)
        assert sorted(srv.koordinatenabrufe) == [("clat", vorletzter, 0), ("clon", vorletzter, 0)]

        stand["neuester_da"] = True
        srv.leeren()
        assert modell.abruf(ort)[modell.signal][1] == wert(altes)
        assert {a.lauf for a in srv.datenabrufe} == {neuester}
        assert srv.koordinatenabrufe == []

        stand["gitter"] = neues
        dwd._RASTER_CACHE.clear()  # dieselbe Adresse, im Betrieb waere es ein neuer Lauf
        assert modell.abruf(ort)[modell.signal][1] == wert(neues) != wert(altes)
        assert sorted(srv.koordinatenabrufe) == [("clat", neuester, 0), ("clon", neuester, 0)]


def test_ac7_nach_einem_fehlschlag_laedt_weiter_nur_einer():
    """A laedt und scheitert, B hat darauf gewartet und laedt jetzt, C kommt neu dazu:
    C wartet auf B, statt gleichzeitig ein zweites Mal zu laden."""
    from providers import dwd_icon_gitter

    gitter = D2.gitter(halbe_weite=0.1)
    drin = {name: threading.Event() for name in "ABC"}
    weiter = {name: threading.Event() for name in "ABC"}
    ergebnis: dict = {}

    def lade(name):
        def hole(param):
            drin[name].set()
            assert weiter[name].wait(timeout=20)
            if name == "A":
                raise RuntimeError("503")
            return gitter.datei(param)
        try:
            ergebnis[name] = dwd_icon_gitter.lade_gitter(gitter.kennung, len(gitter), hole)
        except dwd_icon_gitter.KoordinatenFehler as e:
            ergebnis[name] = e

    faeden = {name: threading.Thread(target=lade, args=(name,), daemon=True) for name in "ABC"}
    try:
        faeden["A"].start()
        assert drin["A"].wait(timeout=10)
        faeden["B"].start()
        assert not drin["B"].wait(timeout=0.3), "B laedt gleichzeitig mit A"
        weiter["A"].set()
        assert drin["B"].wait(timeout=10)
        faeden["A"].join(timeout=10)
        faeden["C"].start()
        assert not drin["C"].wait(timeout=0.5), "C laedt gleichzeitig mit B"
    finally:
        for ereignis in weiter.values():
            ereignis.set()
    for faden in faeden.values():
        faden.join(timeout=10)
    assert isinstance(ergebnis["A"], dwd_icon_gitter.KoordinatenFehler)
    assert ergebnis["B"] is ergebnis["C"]
    assert not drin["C"].is_set(), "C hat das von B geladene Gitter nicht genutzt"


def test_ac7_hoechstens_vier_gitter_bleiben_im_speicher(monkeypatch):
    """Vier Gitter passen, das fuenfte verdraengt das am laengsten unbenutzte (B, weil A
    zwischendurch benutzt wurde) -- und nur dieses."""
    basis = D2.gitter(halbe_weite=0.1)
    gitter = {name: basis.mit_kennung(neue_kennung("d2")) for name in "ABCDE"}
    aktiv = {}

    with ablage_server(monkeypatch, dwd,
                       daten=lambda a: konstante_datei(aktiv["g"], 7.0),
                       koordinaten=lambda a: koordinaten_antwort(a, aktiv["g"])) as srv:
        def neu_geladen(name) -> int:
            aktiv["g"] = gitter[name]
            dwd._RASTER_CACHE.clear()
            srv.leeren()
            assert D2.abruf(stunden=1)["lpi"] == {1: 7.0}
            return len(srv.koordinatenabrufe)

        assert [neu_geladen(n) for n in "ABCD"] == [2, 2, 2, 2]
        assert neu_geladen("A") == 0
        assert neu_geladen("E") == 2
        assert [neu_geladen(n) for n in "ACDE"] == [0, 0, 0, 0]
        assert neu_geladen("B") == 2


# ---------------------------------------------------------------------------
# AC-8: Rueckfall auf aeltere Laeufe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("stufen", [0, 1, 2])
@pytest.mark.parametrize("modell", BEIDE)
def test_ac8_fehlender_lauf_faellt_auf_den_naechstaelteren_zurueck(monkeypatch, modell, stufen):
    """AC-8: die neuesten `stufen` Laeufe liefern 404. Werte stammen aus dem ersten
    vorhandenen Lauf und stehen an der richtigen Stunde (der aeltere Lauf traegt fuer
    dieselbe Uhrzeit einen um 3 h groesseren Zeitschritt)."""
    laeufe = [lauf_text(k) for k in modell.kandidaten()]
    gitter = modell.gitter()

    def daten(abruf):
        if abruf.lauf not in laeufe[stufen:]:
            return None
        return konstante_datei(gitter, 1000.0 * laeufe.index(abruf.lauf) + abruf.stunde)

    with ablage_server(monkeypatch, modell.modul, daten=daten, gitter=gitter) as srv:
        ergebnis = modell.abruf(stunden=3)
    assert ergebnis[modell.signal] == {
        o: 1000.0 * stufen + o + 3 * stufen for o in (1, 2, 3)}
    assert {a.lauf for a in srv.datenabrufe} == set(laeufe[:stufen + 1])
    assert sorted(srv.koordinatenabrufe) == [("clat", laeufe[stufen], 0), ("clon", laeufe[stufen], 0)]


@pytest.mark.parametrize("modell", BEIDE)
def test_ac8_nach_zwei_stufen_ist_schluss(monkeypatch, modell):
    """Fehlen alle drei Laeufe, wird kein vierter angefragt und nichts erfunden: die
    Quelle meldet ihren Ausfall (#3879)."""
    with ablage_server(monkeypatch, modell.modul, daten=lambda a: None,
                       gitter=modell.gitter()) as srv:
        with pytest.raises(ThunderSourceUnavailableError):
            modell.abruf()
    laeufe = [lauf_text(k) for k in modell.kandidaten()]
    assert len(laeufe) == 3 and {a.lauf for a in srv.datenabrufe} == set(laeufe)
    assert srv.koordinatenabrufe == []


# ---------------------------------------------------------------------------
# AC-9: jede Datei einmal, begrenzter Zwischenspeicher
# ---------------------------------------------------------------------------

def test_ac9_segmente_und_orte_laden_jede_datei_einmal(monkeypatch):
    """AC-9: drei Orte im selben Gebiet, zwei ueberlappende Zeitfenster: jede Datei geht
    genau einmal ueber die Leitung, und jeder Ort bekommt den Wert SEINER Zelle."""
    gitter = D2.gitter()
    werte = np.arange(len(gitter)) * 0.5
    inhalt = werte_datei(gitter, werte)
    orte = [(46.40, 12.52), (46.47, 12.61), (46.55, 12.30)]
    with ablage_server(monkeypatch, dwd, gitter=gitter, daten=lambda a: inhalt) as srv:
        for ab_h in (0, 2):
            for lat, lon in orte:
                soll = werte[naechste_zelle_unabhaengig(gitter, lat, lon)[0]]
                ergebnis = D2.abruf(Location(latitude=lat, longitude=lon), stunden=4, ab_h=ab_h)
                assert ergebnis["cape_ml"] == dict.fromkeys((1, 2, 3, 4), soll), (lat, lon)
        abrufe = srv.datenabrufe
        assert len(srv.koordinatenabrufe) == 2
    assert len(abrufe) == len(set(abrufe)) == 9 * 6


def test_ac9_zwischenspeicher_bleibt_auf_dem_echten_gitter_unter_40_mb():
    """AC-9: Grenzen 2048 Adressen, 8 Ausschnitte je Adresse, 2800 insgesamt. Gefuellt
    mit Ausschnitten des echten D2-Gitters bleibt der Speicher unter 40 MB, samt der
    Zellnummern-Listen, die sich Ausschnitte derselben Mittelzelle teilen."""
    gitter = neues_gitter("d2")
    inhalt = neue_aufzeichnung("neu_icon_d2_t_2m_2026121600_012.grib2")
    laden = gitter_lader(gitter)
    orte = [(45.5 + i, 8.0 + i) for i in range(10)]
    vorlagen = [dwd._decode_window(inhalt, lat, lon, laden) for lat, lon in orte]
    noch_einmal = dwd._decode_window(inhalt, *orte[0], laden)
    assert noch_einmal.zellen is vorlagen[0].zellen, "Zellnummern-Liste wird nicht geteilt"

    cache = dwd._PointWindowCache()
    for nr in range(2500):
        cache.put(f"https://x/{nr}", vorlagen[0])
    assert len(cache) == 2048
    for nr in range(2500):
        for vorlage in vorlagen:
            cache.put(f"https://y/{nr}", vorlage)
    fenster = [w for liste in cache._data.values() for w in liste]
    assert max(len(liste) for liste in cache._data.values()) == 8
    assert 2700 < len(fenster) <= 2800
    listen = {id(w.zellen): w.zellen.nbytes for w in fenster}
    belegt = sum(w.array.nbytes for w in fenster) + sum(listen.values())
    assert belegt < 40 * 1024 * 1024, f"{belegt / 1e6:.1f} MB"


def test_ac9_koordinaten_beider_echten_gitter_belegen_hoechstens_11_mb():
    from providers import dwd_icon_gitter

    belegt = 0
    for modell in ("d2", "eu"):
        echt = neues_gitter(modell)
        geladen = dwd_icon_gitter.lade_gitter(echt.kennung, len(echt), echt.datei)
        belegt += geladen.lat.nbytes + geladen.lon.nbytes
    assert 0 < belegt <= 11_000_000, f"{belegt / 1e6:.1f} MB"


def test_ac9_merker_fuer_zellen_und_fensterlisten_sind_begrenzt():
    """Mehr Orte bzw. Mittelzellen als Plaetze: die Merker wachsen nicht weiter."""
    from providers import dwd_icon_gitter

    klein = D2.gitter(halbe_weite=0.2)
    gitter = dwd_icon_gitter.lade_gitter(klein.kennung, len(klein), klein.datei)
    for nr in range(4096 + 50):
        dwd_icon_gitter.naechste_zelle(gitter, 46.4 + nr * 1e-5, 12.52, 3.0)
    assert dwd_icon_gitter.naechste_zelle.cache_info().currsize == 4096
    assert len(klein) > 256 + 50
    for zelle in range(256 + 50):
        dwd._zellen_um(gitter, zelle)
    assert dwd._zellen_um.cache_info().currsize == 256


# ---------------------------------------------------------------------------
# Unlesbare Datendateien
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("art", ["muell", "abgeschnitten", "fremdes_gittertemplate"])
def test_unlesbare_datendateien_gelten_als_ausfall_und_werden_nicht_gemerkt(monkeypatch, art):
    """Unbrauchbare 200er-Antworten sind ein Lesefehler: nichts gemerkt, und wenn JEDE
    Datei unlesbar ist, ein Ausfall (#3879) statt "kein Gewitter". Sobald die Datei
    stimmt, kommt der Wert. `fremdes_gittertemplate` ist eine Datei mit
    Laengen-Breiten-Gitter (3.0), wie sie die alte Ablage trug."""
    from _dwd_neue_ablage import _alte_nachricht

    gitter = D2.gitter()
    gut = konstante_datei(gitter, 7.0)
    kaputt = {"muell": b"kein GRIB", "abgeschnitten": gut[:60],
              "fremdes_gittertemplate": _alte_nachricht(D2_AUFZEICHNUNGEN["lpi"])}[art]
    stand = {"inhalt": kaputt}
    with ablage_server(monkeypatch, dwd, gitter=gitter, daten=lambda a: stand["inhalt"]) as srv:
        with pytest.raises(ThunderSourceUnavailableError):
            D2.abruf()
        assert len(srv.datenabrufe) == 18
        stand["inhalt"] = gut
        assert D2.abruf()["lpi"] == {1: 7.0, 2: 7.0}


# ---------------------------------------------------------------------------
# Gegenprobe #3894: Abruf ist unabhaengig von der Uhrzeit, auch an der Laufgrenze
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("jetzt", [
    datetime(2026, 12, 16, 20, 59, 59, 999000, tzinfo=timezone.utc),
    datetime(2026, 12, 16, 21, 0, 0, tzinfo=timezone.utc),
    datetime(2026, 12, 16, 21, 0, 0, 1000, tzinfo=timezone.utc),
])
@pytest.mark.parametrize("modell", BEIDE)
def test_abruf_liefert_an_der_laufgrenze_denselben_wert(monkeypatch, modell, jetzt):
    _uhr_festsetzen(monkeypatch, jetzt)
    g = modell.gitter(halbe_weite=0.1)
    with ablage_server(monkeypatch, modell.modul,
                       daten=lambda a: konstante_datei(g, 7.0),
                       koordinaten=lambda a: koordinaten_antwort(a, g)):
        assert modell.abruf(stunden=1)["lpi"] == {1: 7.0}
