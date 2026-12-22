"""#2465: Der de_direct-Gewitterabruf laedt jede ICON-D2-Rasterdatei je Lauf nur EINMAL.

Vorfall 2026-09-29: `alert_checks` lief ueber Stunden unvollstaendig
(`Zeitobergrenze`), weil jedes Segment eines Trips dieselben ~217 Rasterdateien
erneut lud und entpackte (gemessen: 1302 GETs / 866 MB je Trip-Lauf bei nur 217
eindeutigen URLs). Jede Datei deckt das ganze Modellgebiet ab — die Segmente
unterscheiden sich nur in der Zelle.

Kern-Schicht: kein Netz. `httpx.MockTransport` ist hier ein Fake-DWD-Server, der
ECHTE GRIB2-Dateien der neuen Ablage ausliefert (#3878, `tests/_dwd_neue_ablage.py`;
kein Mock der eigenen Annahme): die Erwartungswerte kommen aus dem Direktweg
`_read_point_value` und einer eigenen Suche der naechsten Zelle.
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np
import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from app.config import Location
from providers import dwd
from providers.dwd import DwdDirectProvider, _read_point_value
from _dwd_neue_ablage import (
    gitter_lader, konstante_datei, koordinaten_antwort, kunst_gitter, lies_unabhaengig,
    markierte_datei, naechste_zelle_unabhaengig, neue_aufzeichnung, neues_gitter,
    werte_datei, zerlege_pfad,
)

# Gitterinseln um alle Orte dieser Datei, an der Suedwest- und der Nordostecke bis
# genau zur aeussersten Zelle des ICON-D2-Rechtecks.
_SUED_NORD = [(lat, 11.58) for lat in (43.64, 44.50, 45.40, 46.30, 47.20, 48.10, 49.00,
                                       50.60, 52.00, 54.00, 56.00, 57.00, 58.00)]
_GITTER = kunst_gitter("d2", _SUED_NORD + [(55.00, 15.00), (43.64, -3.48), (57.62, 19.88)])
_LADEN = gitter_lader(_GITTER)

# Jede Zelle traegt einen eigenen Wert — ein falsch indizierter Cache-Treffer faellt
# so sofort auf. Bewusst UNTER dem Fuellwert THUNDER_FILL_VALUE (9999), sonst wuerde
# jeder Wert zu None.
_WERTE = np.arange(len(_GITTER)) * 0.125
assert _WERTE.max() < 9000
_RASTER = werte_datei(_GITTER, _WERTE)


def _fenster_um(lat, lon, raster=_RASTER):
    return dwd._decode_window(raster, lat, lon, _LADEN)


def _konstantes_raster(wert: float) -> bytes:
    """Ueberall derselbe Wert, OHNE Fehlwert-Markierung."""
    return konstante_datei(_GITTER, wert)


@pytest.fixture(autouse=True)
def _cache_leeren():
    """Prozessweiter Cache: jeder Test startet leer."""
    if hasattr(dwd, "_RASTER_CACHE"):
        dwd._RASTER_CACHE.clear()
    yield
    if hasattr(dwd, "_RASTER_CACHE"):
        dwd._RASTER_CACHE.clear()


def _abruf_zu(url: str):
    assert url.startswith(dwd.BASE_URL), url
    abruf = zerlege_pfad(url[len(dwd.BASE_URL) - 1:])
    assert abruf is not None, f"Adresse folgt nicht dem Schema der Ablage: {url}"
    return abruf


def _antwort(request: httpx.Request, raster: bytes) -> httpx.Response:
    abruf = _abruf_zu(str(request.url))
    return httpx.Response(200, content=(
        koordinaten_antwort(abruf, _GITTER) if abruf.ist_koordinate else raster))


def _provider(status: int = 200, raster: bytes = _RASTER, fehlt: str = ""):
    """Fake-DWD: liefert `raster` (oder `status`) und zaehlt GETs je URL.
    `fehlt`: URL, die als 404 (einzelne fehlende Datei) antwortet. CLAT/CLON gibt es
    immer, ausser der ganze Dienst antwortet mit `status`."""
    aufrufe: Counter = Counter()

    def handler(request: httpx.Request) -> httpx.Response:
        aufrufe[str(request.url)] += 1
        if status != 200 or str(request.url) == fehlt:
            return httpx.Response(404 if status == 200 else status)
        return _antwort(request, raster)

    client = httpx.Client(transport=httpx.MockTransport(handler), timeout=5.0)
    return DwdDirectProvider(client=client), aufrufe


def _fenster():
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return start, start + timedelta(hours=6)


def _abruf(prov, lat, lon):
    start, ende = _fenster()
    return prov.fetch_thunder_signals_named(
        Location(latitude=lat, longitude=lon), start, ende
    )


def test_mehrere_standorte_laden_jede_datei_genau_einmal():
    prov, aufrufe = _provider()
    # Drei Segmente eines Trips: verschiedene Zellen, alle innerhalb der rund
    # 0,4 Grad, die ein Ausschnitt in echtem Zellabstand um seine Mitte abdeckt.
    for lat, lon in [(48.14, 11.57), (48.30, 11.70), (48.44, 11.40)]:
        _abruf(prov, lat, lon)
    assert aufrufe, "es wurde nichts abgerufen"
    mehrfach = {u: n for u, n in aufrufe.items() if n > 1}
    assert not mehrfach, f"Dateien mehrfach geladen: {list(mehrfach.items())[:3]}"


def test_werte_sind_identisch_zum_direkten_lesen_auch_weit_auseinander():
    """Punkte weit auseinander (zweites Fenster) und an den aeussersten Zellen liefern
    exakt den Wert des Direktwegs und der unabhaengig bestimmten naechsten Zelle.
    Ausserhalb des Gitters gibt es seit #3878 keine Angabe (vorher den Randwert)."""
    punkte = [
        (48.14, 11.57), (55.00, 15.00),   # weit auseinander -> zweites Fenster
        (43.18, -3.94), (58.08, 20.34),   # Ecken des Gitters
        (60.00, 30.00),                   # ausserhalb des Gitters -> keine Angabe
    ]
    prov, _ = _provider()
    for lat, lon in punkte:  # warm: zweiter Durchlauf bedient sich aus dem Cache
        _abruf(prov, lat, lon)
    for lat, lon in punkte:
        zelle, km = naechste_zelle_unabhaengig(_GITTER, lat, lon)
        erwartet = _read_point_value(_RASTER, lat, lon, "lpi", _LADEN)
        assert erwartet == (_WERTE[zelle] if km < 3.0 else None), (lat, lon)
        erg = _abruf(prov, lat, lon)
        assert erg["lpi"], f"kein lpi-Eintrag fuer {(lat, lon)}"
        assert all(v == erwartet for v in erg["lpi"].values()), (lat, lon, erwartet, erg["lpi"])
    assert erwartet is None, "Vorbedingung: der letzte Punkt liegt ausserhalb"


def test_fehlschlag_wird_nicht_gecacht():
    """404 (Lauf noch nicht veroeffentlicht) darf nicht haengenbleiben: sobald
    der Dienst liefert, muss der naechste Abruf Werte bekommen."""
    from providers.base import ThunderSourceUnavailableError

    prov, _ = _provider(status=404)
    try:
        erg = _abruf(prov, 48.14, 11.57)
        assert not any(v is not None for d in erg.values() for v in d.values())
    except ThunderSourceUnavailableError:
        pass  # alle Abrufe gescheitert: vertragsgemaess sichtbar, nichts gecacht
    prov_ok, aufrufe = _provider(status=200)
    erg = _abruf(prov_ok, 48.14, 11.57)
    assert any(v is not None for v in erg["lpi"].values())
    assert aufrufe, "nach dem 404 wurde nicht erneut abgerufen (Fehlschlag gecacht?)"


def test_fuellwert_wird_aus_dem_cache_nie_als_messwert_durchgereicht():
    """AC-2 (#1354/#1531): 9999 (ausserhalb des Modells) bzw. -999,9 (cin_ml)
    ist "keine Aussage", nie ein Messwert — auch nicht aus dem Cache."""
    prov, _ = _provider(raster=_konstantes_raster(9999.0))
    kalt = _abruf(prov, 48.14, 11.57)   # decodiert + legt Fenster an
    warm = _abruf(prov, 48.14, 11.57)   # bedient sich aus dem Cache
    for erg in (kalt, warm):
        assert all(v is None for d in erg.values() for v in d.values())

    dwd._RASTER_CACHE.clear()
    prov, _ = _provider(raster=_konstantes_raster(-999.9))
    for erg in (_abruf(prov, 48.14, 11.57), _abruf(prov, 48.14, 11.57)):
        assert all(v is None for v in erg["cin_ml"].values())


def test_cache_treffer_bestaetigt_den_lauf_kein_falscher_rueckfall():
    """Ist der Lauf durch (auch gecachte) Treffer bestaetigt, ist ein 404 nur
    eine einzelne fehlende Stunde: kein Rueckfall auf einen aelteren Lauf, der
    die Reihe verschieben wuerde (Spec AC-2/AC-7)."""
    prov, _ = _provider()
    _abruf(prov, 48.14, 11.57)                      # Cache warm
    # Die ZULETZT abgerufene Datei "verschwindet": alle davor sind Treffer und
    # bestaetigen den Lauf. (Die ERSTE zu nehmen waere ein legitimer Rueckfall —
    # ein 404 vor jeder Bestaetigung heisst "Lauf noch nicht veroeffentlicht".)
    fehl_url = list(dwd._RASTER_CACHE._data)[-1]
    dwd._RASTER_CACHE._data.pop(fehl_url)
    prov2, aufrufe = _provider(fehlt=fehl_url)
    _abruf(prov2, 48.14, 11.57)
    assert fehl_url in aufrufe, "Vorbedingung: die fehlende Datei wurde angefragt"
    laeufe = {_abruf_zu(u).lauf for u in aufrufe}
    assert len(laeufe) == 1, f"Rueckfall auf aelteren Lauf: {laeufe}"


def test_parsing_fehler_wird_nicht_gecacht():
    """Kaputte Bytes (kein GRIB) duerfen weder Werte liefern noch einen
    Cache-Eintrag hinterlassen — sonst bliebe der Fehler bis zum Neustart. Ist
    JEDE Datei unlesbar, meldet die Quelle seit #3879 ihren Ausfall."""
    from providers.base import ThunderSourceUnavailableError

    kaputt, _ = _provider(raster=b"das ist kein GRIB")
    with pytest.raises(ThunderSourceUnavailableError):
        _abruf(kaputt, 48.14, 11.57)
    assert len(dwd._RASTER_CACHE) == 0, "Parsing-Fehler wurde gecacht"

    gut, aufrufe = _provider()
    erg = _abruf(gut, 48.14, 11.57)
    assert aufrufe, "nach dem Parsing-Fehler wurde nicht erneut abgerufen"
    assert any(v is not None for v in erg["lpi"].values())


def test_gleicher_ausschnitt_wird_nicht_doppelt_abgelegt():
    cache = dwd._PointWindowCache(max_urls=5, max_windows_per_url=4)
    f1 = _fenster_um(48.14, 11.57)
    f2 = _fenster_um(48.14, 11.57)  # zweiter Lauf, gleicher Punkt
    cache.put("https://x/a", f1)
    cache.put("https://x/a", f2)
    assert len(cache._data["https://x/a"]) == 1


def test_verdraengung_je_url_ist_lru_nicht_fifo():
    """Ein Treffer haelt seinen Ausschnitt am Leben: zuletzt BENUTZT fliegt
    zuletzt raus, nicht zuletzt angelegt."""
    cache = dwd._PointWindowCache(max_urls=5, max_windows_per_url=2)
    url = "https://x/a"
    a, b, c = (58.0, 11.57), (43.3, 11.57), (50.6, 11.57)  # nur je 1 Fenster enthaelt seinen Punkt
    for lat, lon in (a, b):
        cache.put(url, _fenster_um(lat, lon))
    assert cache.find(url, *a) is not None      # a wird benutzt -> ans Ende
    cache.put(url, _fenster_um(*c))   # verdraengt b, nicht a
    assert cache.find(url, *a) is not None, "a wurde trotz Benutzung verdraengt (FIFO)"
    assert cache.find(url, *b) is None


def test_fehlerzaehlung_bei_warmem_cache_kein_falscher_totalausfall():
    """Treffer zaehlen als Versuch: scheitern nur die wenigen NICHT gecachten
    Dateien, ist das kein Totalausfall (`fehlgeschlagen == versucht`)."""
    from providers.base import ThunderSourceUnavailableError

    prov, _ = _provider()
    _abruf(prov, 48.14, 11.57)
    fehlen = list(dwd._RASTER_CACHE._data)[-2:]   # die letzten zwei "verschwinden"
    for url in fehlen:
        dwd._RASTER_CACHE._data.pop(url)
    # beide fehlenden Dateien antworten mit 404 (eigener Fake mit zwei Adressen)
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) in fehlen:
            return httpx.Response(404)
        return _antwort(request, _RASTER)

    prov3 = DwdDirectProvider(
        client=httpx.Client(transport=httpx.MockTransport(handler), timeout=5.0)
    )
    try:
        erg = _abruf(prov3, 48.14, 11.57)
    except ThunderSourceUnavailableError:
        pytest.fail("Cache-Treffer wurden nicht als Versuch gezaehlt: falscher Totalausfall")
    assert any(v is not None for v in erg["lpi"].values())


def test_fenster_deckt_rund_0_4_grad_und_werte_bleiben_float64_bit_identisch():
    """Fenstergroesse fest (kleinere Fenster = mehr Fehltreffer, groessere sprengen das
    Speicherbudget): alle Zellen bis rund 0,4 Grad um die Mittelzelle, nicht mehr als
    die bisherigen 41x41 samt Rand. Die Werte der echten T_2M-Datei (GDAL rechnet
    Kelvin in float64 um) kommen bit-identisch wie beim Direktlesen heraus."""
    fenster = _fenster_um(48.10, 11.58)
    assert 39 * 39 <= fenster.array.size == fenster.zellen.size <= 43 * 43
    for dlat, dlon in [(0.37, 0.0), (-0.37, 0.0), (0.0, 0.37), (0.0, -0.37), (0.37, 0.37)]:
        assert fenster.contains(48.10 + dlat, 11.58 + dlon), (dlat, dlon)
    assert not fenster.contains(48.10 - 0.45, 11.58)
    assert not fenster.contains(50.60, 11.58)

    echt = neues_gitter("d2")
    roh = neue_aufzeichnung("neu_icon_d2_t_2m_2026121600_012.grib2")
    werte, _fehlwert, _kennung = lies_unabhaengig(roh)
    laden = gitter_lader(echt)
    fenster = dwd._decode_window(roh, 47.27, 11.39, laden)
    assert fenster.array.dtype == np.float64
    for lat, lon in [(47.27, 11.39), (47.421, 11.3), (47.0, 11.6)]:
        wert = werte[naechste_zelle_unabhaengig(echt, lat, lon)[0]]
        assert wert != float(np.float32(wert)), "Vorbedingung: Wert braucht float64"
        assert fenster.value_at(lat, lon, "t_2m") == wert
        assert _read_point_value(roh, lat, lon, "t_2m", laden) == wert


def test_sentinel_kommt_aus_dem_nodata_tag_des_rasters():
    """Erklaert die Datei selbst einen Fehlwert (hier 500), gilt DIESER als Fuellwert-
    Grenze, nicht die feste 9999 — beim Direktlesen wie aus dem Fenster."""
    werte = np.arange(len(_GITTER), dtype="float64") % 1000
    werte[0] = np.nan
    roh = markierte_datei(_GITTER, 500.0, werte)
    assert lies_unabhaengig(roh)[1] == 500.0
    gesehen = set()
    for lat in np.arange(48.0, 48.2, 0.02):
        soll = werte[naechste_zelle_unabhaengig(_GITTER, lat, 11.58)[0]]
        erwartet = None if soll >= 500.0 else soll
        gesehen.add(erwartet is None)
        assert _read_point_value(roh, lat, 11.58, "lpi", _LADEN) == erwartet
        assert _fenster_um(lat, 11.58, roh).value_at(lat, 11.58, "lpi") == erwartet
    assert gesehen == {True, False}, "Vorbedingung: Werte beiderseits der Grenze"


def test_produktivgrenzen_des_prozessweiten_cache():
    assert dwd._RASTER_CACHE._max_urls == dwd._RASTER_CACHE_MAX_URLS == 2048
    assert dwd._RASTER_CACHE._max_windows == dwd._RASTER_CACHE_MAX_WINDOWS_PER_URL == 8
    f = _fenster_um(48.14, 11.57)
    for i in range(2100):
        dwd._RASTER_CACHE.put(f"https://x/{i}", f)
    assert len(dwd._RASTER_CACHE) == 2048
    # bis zu 8 verschiedene Ausschnitte je URL, danach wird verdraengt
    for lat in [58.0, 56.0, 54.0, 52.0, 50.0, 48.0, 46.0, 44.0, 43.3, 57.0, 55.0]:
        dwd._RASTER_CACHE.put("https://x/viele", _fenster_um(lat, 11.57))
    assert len(dwd._RASTER_CACHE._data["https://x/viele"]) == 8


def test_url_ebene_lru_neuester_bleibt_und_benutzter_ueberlebt():
    cache = dwd._PointWindowCache(max_urls=3, max_windows_per_url=2)
    f = _fenster_um(48.14, 11.57)
    for i in range(3):
        cache.put(f"https://x/{i}", f)
    assert cache.find("https://x/0", 48.14, 11.57) is not None   # 0 wird benutzt
    cache.put("https://x/3", f)                                   # verdraengt 1 (aeltester unbenutzter)
    assert len(cache) == 3
    assert cache.find("https://x/1", 48.14, 11.57) is None
    assert cache.find("https://x/0", 48.14, 11.57) is not None
    assert cache.find("https://x/3", 48.14, 11.57) is not None    # der NEUESTE bleibt


def test_cache_ist_begrenzt():
    cache_cls = getattr(dwd, "_PointWindowCache", None)
    assert cache_cls is not None, "_PointWindowCache fehlt"
    cache = cache_cls(max_urls=3, max_windows_per_url=2)
    fenster = _fenster_um(48.14, 11.57)
    assert fenster is not None
    for i in range(10):
        cache.put(f"https://x/{i}", fenster)
    assert len(cache) <= 3
