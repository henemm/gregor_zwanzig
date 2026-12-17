"""Issue #3892: Gewitterdaten auch dann, wenn Open-Meteo komplett ausfaellt.

Spec: docs/specs/modules/fix_3892_gewitter_openmeteo_ausfall.md (AC-1 bis AC-7)

Open-Meteo antwortet auf jedem Endpunkt 503, die Grundvorhersage kommt vom echten
Direktanbieter. Alle Dienste sind lokale HTTP-Server; geprueft werden Reihe, Journal,
Abrufzahlen und der fertige Text der Berichte.
"""
from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from freezegun import freeze_time

from _dwd_neue_ablage import Haenger, konstante_datei
from app.config import Location
from i18n import t
from providers import dwd, dwd_eu, geosphere, meteofrance
from providers.thunder_window_cache import ThunderWindowCache
from tests.helpers.gewitterquellen import (
    BERLIN, FEHLT, KORSIKA, alle_ausgaben, ausgaenge, fr_datei, gewitterdienste, journal,
    mit_text, ohne_text, vorhersage,
)
from tests.tdd.test_dwd_direct_fallback import (
    _registered_test_direct_provider, _total_outage_seam,
)

pytestmark = pytest.mark.timeout(120)

STRASSBURG = Location(latitude=48.58, longitude=7.75, name="Straßburg")
MUENCHEN = Location(latitude=48.14, longitude=11.58, name="München")

# Die Grundvorhersage stammt hier selbst von einem Ersatzanbieter; die Gewitterzeile
# nennt ihre Quelle dann bewusst nicht (fallback_notice R3).
ERSATZQUELLE = t("mail.fallback.gewitter_ohne_quelle", "de")
GRUND_AUSFALL = {
    "de_direct": t("mail.fallback.wetter_modell", "de", name="DWD Deutschland"),
    "fr_direct": t("mail.fallback.wetter_modell", "de", name="Météo-France"),
}
je_land = pytest.mark.parametrize(
    "ort,grundquelle", [(BERLIN, "de_direct"), (KORSIKA, "fr_direct")],
    ids=["berlin", "korsika"])


@pytest.fixture(autouse=True)
def _feste_uhr():
    """Lauf-Raster (3 h) und Stundenwechsel reden sonst bei den Stundenzahlen mit."""
    with freeze_time("2026-12-16T13:20:00+00:00", tick=True):
        yield


@contextmanager
def _dienste(monkeypatch, *, de=None, eu=None, fr=None, **gebiete):
    """Die drei Gewitterdienste; die Grundvorhersage von `de` und `fr` liefert immer."""
    with gewitterdienste(monkeypatch, de=de, eu=eu, fr=fr, **gebiete) as dienste:
        gewitter = dienste.de.daten
        dienste.de.daten = lambda a: (
            konstante_datei(dienste.de.gitter, 5.0) if a.param in dwd.PARAMS else gewitter(a))
        dienste.fr.grund = fr_datei(5.0, nord=50.0)
        yield dienste


def _abruf_im_totalausfall(monkeypatch, tmp_path, ort):
    with _total_outage_seam(monkeypatch, tmp_path) as (anbieter, _openmeteo, _diag):
        return anbieter.fetch_forecast(ort, enrich_ensemble=False, enrich_snow=False)


def _gewitterabrufe(server) -> list:
    return [a for a in server.datenabrufe if a.param not in dwd.PARAMS]


def _stunden_mit(reihe, feld: str) -> dict[int, float]:
    return {i: getattr(p, feld) for i, p in enumerate(reihe.data, start=1)
            if getattr(p, feld) is not None}


def _ab_jetzt(reihe, wert: float) -> dict[int, float]:
    """`wert` in jeder Stunde ab der laufenden; fuer vergangene fragt niemand."""
    jetzt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0, tzinfo=None)
    stunden = [i for i, p in enumerate(reihe.data, start=1)
               if p.ts.replace(tzinfo=None) >= jetzt]
    assert len(stunden) >= 20, "Aufbau: die Reihe reicht kaum in die Zukunft"
    return dict.fromkeys(stunden, wert)


def _assert_grundvorhersage(reihe, grundquelle: str) -> None:
    assert reihe.meta.fallback_reason == "cross_provider_total_outage"
    assert reihe.meta.fallback_model == grundquelle
    assert len(reihe.data) == 24
    luecken = [p.ts for p in reihe.data
               if None in (p.t2m_c, p.wind10m_kmh, p.precip_1h_mm)]
    assert luecken == []


def _assert_ersatzquelle(reihe, grundquelle: str) -> None:
    """Werte aus `eu_direct`, Journal `fallback`, Hinweis genau einmal je Ausgabe."""
    assert _stunden_mit(reihe, "lightning_potential_lpi_jkg") == _ab_jetzt(reihe, 42.0)
    zeilen = [(z["outcome"], z.get("detail")) for z in journal() if z["path"] == "thunder"]
    assert zeilen == [("fallback", "eu_direct")]
    assert "lightning_potential_lpi_jkg" in reihe.meta.fallback_metrics
    assert not reihe.meta.thunder_unavailable
    ausgaben = alle_ausgaben(reihe.meta)
    assert ohne_text(ausgaben, ERSATZQUELLE) == []
    assert ohne_text(ausgaben, GRUND_AUSFALL[grundquelle]) == []
    assert mit_text(ausgaben, FEHLT["de"]) == []


# ---------------------------------------------------------------------------
# Deutschland
# ---------------------------------------------------------------------------

def test_ac1_deutschland_bekommt_die_gewitterwerte_des_dwd(monkeypatch, tmp_path):
    """AC-1: der DWD liefert ⇒ Werte in der Reihe, Journal `ok`, kein Gewitterhinweis."""
    with _dienste(monkeypatch, de=42.0) as dienste:
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, BERLIN)
        assert _gewitterabrufe(dienste.de), "die Gewitterquelle wurde nie gefragt"
        assert dienste.eu.datenabrufe == []
    assert _stunden_mit(reihe, "lightning_potential_lpi_jkg") == _ab_jetzt(reihe, 42.0)
    assert ausgaenge("thunder") == ["ok"]
    _assert_grundvorhersage(reihe, "de_direct")
    assert mit_text(alle_ausgaben(reihe.meta), "Gewitterdaten") == []


def test_ac2_deutschland_weicht_auf_die_ersatzquelle_aus(monkeypatch, tmp_path):
    """AC-2: die DWD-Gewitterquelle ist tot, `eu_direct` liefert."""
    with _dienste(monkeypatch, eu=42.0):
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, BERLIN)
    _assert_grundvorhersage(reihe, "de_direct")
    _assert_ersatzquelle(reihe, "de_direct")


# ---------------------------------------------------------------------------
# Beide Gewitterquellen tot
# ---------------------------------------------------------------------------

@je_land
def test_ac3_beide_quellen_tot_steht_im_bericht(monkeypatch, tmp_path, ort, grundquelle):
    """AC-3: Hinweis auf fehlende Gewitterdaten; Grundvorhersage und deren eigener
    Hinweis bleiben."""
    with _dienste(monkeypatch):
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, ort)
    _assert_grundvorhersage(reihe, grundquelle)
    assert reihe.meta.thunder_unavailable
    assert ausgaenge("thunder") == ["unavailable"]
    ausgaben = alle_ausgaben(reihe.meta)
    assert ohne_text(ausgaben, FEHLT["de"]) == []
    assert ohne_text(ausgaben, GRUND_AUSFALL[grundquelle]) == []


# ---------------------------------------------------------------------------
# Frankreich
# ---------------------------------------------------------------------------

def test_ac4_frankreich_wird_nicht_doppelt_abgefragt(monkeypatch, tmp_path):
    """AC-4 (Bestand): `fr_direct` hat seine Reihe selbst angereichert: 24 Dateien
    Blitzdichte und 24 Dateien Hagel, keine weitere. Der gemeinsame Anschluss fragt
    nicht nochmals, also auch keine Journalzeile `thunder`."""
    # Je Abruf ein leerer Zwischenspeicher: der geteilte verschluckte einen Doppelabruf.
    monkeypatch.setattr(meteofrance, "get_shared_thunder_window_cache", ThunderWindowCache)
    with _dienste(monkeypatch, fr=0.25) as dienste:
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, KORSIKA)
        assert (len(dienste.fr.abrufe), ausgaenge("thunder")) == (48, [])
        assert dienste.eu.datenabrufe == []
    _assert_grundvorhersage(reihe, "fr_direct")
    for feld in ("lightning_density_per_km2_3h", "hail_potential_mf"):
        assert _stunden_mit(reihe, feld) == {h: 0.25 for h in range(1, 25)}, feld
    assert mit_text(alle_ausgaben(reihe.meta), "Gewitterdaten") == []


def test_ac5_frankreich_weicht_auf_die_ersatzquelle_aus(monkeypatch, tmp_path):
    """AC-5: Météo-France liefert die Grundvorhersage, aber keine Gewitterdaten."""
    with _dienste(monkeypatch, eu=42.0):
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, KORSIKA)
    _assert_grundvorhersage(reihe, "fr_direct")
    _assert_ersatzquelle(reihe, "fr_direct")


def test_ac6_haengende_gewitterquelle_haelt_die_vorhersage_nicht_auf(monkeypatch, tmp_path):
    """AC-6: Météo-France nimmt Gewitterabrufe an und schweigt. Zwei Versuche je
    Zeitbudget, dann die Vertretung; ohne Budget haenge EIN Abruf schon 60 s.

    Die ausgelieferten Fristen stehen hier als feste Zahlen (Spec, Known Limitations),
    denn der Abruf selbst laeuft mit verkuerzter Frist."""
    assert (meteofrance.THUNDER_FETCH_DEADLINE_SECONDS,
            dwd_eu.THUNDER_FETCH_DEADLINE_SECONDS) == (45.0, 25.0)
    monkeypatch.setattr(meteofrance, "THUNDER_FETCH_DEADLINE_SECONDS", 0.5)
    with _dienste(monkeypatch, eu=42.0, fr=lambda _l, _z: Haenger(60.0)) as dienste:
        beginn = time.monotonic()
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, KORSIKA)
        dauer = time.monotonic() - beginn
        assert len(dienste.fr.abrufe) == 2
    assert dauer < 26.0  # zwei Versuche je 0,5 s plus 25 s Vertretung
    _assert_grundvorhersage(reihe, "fr_direct")
    _assert_ersatzquelle(reihe, "fr_direct")


# ---------------------------------------------------------------------------
# AC-7: Bestand
# ---------------------------------------------------------------------------

def test_ac7_strassburg_bleibt_unveraendert(monkeypatch, tmp_path):
    """Grundvorhersage vom DWD, Gewitter von Météo-France: ein Abruf je Stunde."""
    inhalt = fr_datei(0.25, nord=50.0)
    with _dienste(monkeypatch, de=42.0, fr=lambda _l, _z: inhalt,
                  de_gebiet=(STRASSBURG,)) as dienste:
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, STRASSBURG)
        assert _gewitterabrufe(dienste.de) == []
        assert len(dienste.fr.abrufe) == len(_ab_jetzt(reihe, 0.25))
    _assert_grundvorhersage(reihe, "de_direct")
    assert _stunden_mit(reihe, "lightning_density_per_km2_3h") == _ab_jetzt(reihe, 0.25)
    assert ausgaenge("thunder") == ["ok"]


class _Geosphere:
    """Grundvorhersage fuer `at_direct`, ohne Gewittersignale (wie der echte Anbieter)."""

    name = "at_direct"

    def fetch_forecast(self, location, start=None, end=None, enrich_ensemble=True):
        return vorhersage()


def test_ac7_oesterreich_bleibt_unveraendert(monkeypatch, tmp_path):
    """Grundvorhersage von der GeoSphere, Gewitter vom DWD, jede Datei einmal."""
    monkeypatch.setattr(geosphere, "BASE_URL", "http://127.0.0.1:1")
    with _dienste(monkeypatch, de=42.0, de_gebiet=(MUENCHEN,)) as dienste, \
            _registered_test_direct_provider("at_direct", _Geosphere):
        reihe = _abruf_im_totalausfall(monkeypatch, tmp_path, MUENCHEN)
        abrufe = _gewitterabrufe(dienste.de)
    assert reihe.meta.fallback_model == "at_direct"
    assert _stunden_mit(reihe, "lightning_potential_lpi_jkg") == {1: 42.0, 2: 42.0, 3: 42.0}
    assert abrufe and len(abrufe) == len(set(abrufe)), "eine Datei wurde doppelt geholt"
    assert ausgaenge("thunder") == ["ok"]


class _OpenMeteoGesund(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        zeiten = [(start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in (3, 4, 5)]
        koerper = json.dumps({"hourly": {"time": zeiten, "temperature_2m": [12.0] * 3}}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(koerper)))
        self.end_headers()
        self.wfile.write(koerper)

    def log_message(self, *args):
        pass


def test_ac7_normalbetrieb_bleibt_unveraendert(monkeypatch, tmp_path):
    """Open-Meteo gesund, Korsika: Gewitterwerte von Météo-France, ein Abruf je Stunde,
    kein Hinweis."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _OpenMeteoGesund)
    faden = threading.Thread(target=server.serve_forever, daemon=True)
    faden.start()
    try:
        with _dienste(monkeypatch, fr=0.25) as dienste, \
                _total_outage_seam(monkeypatch, tmp_path) as (anbieter, _om, _diag):
            monkeypatch.setattr(
                "providers.openmeteo.BASE_HOST", "http://127.0.0.1:%d" % server.server_port)
            reihe = anbieter.fetch_forecast(KORSIKA, enrich_ensemble=False, enrich_snow=False)
            assert len(dienste.fr.abrufe) == 3
    finally:
        server.shutdown()
        server.server_close()
        faden.join(timeout=5)
    assert reihe.meta.fallback_model is None
    assert _stunden_mit(reihe, "lightning_density_per_km2_3h") == {1: 0.25, 2: 0.25, 3: 0.25}
    assert ausgaenge("thunder") == ["ok"]
    assert mit_text(alle_ausgaben(reihe.meta), "Gewitterdaten") == []
