"""Test-Naht fuer die neue DWD-Ablage `weather/nwp/v1/m/...` (#3878).

Spec: docs/specs/modules/fix_3878_dwd_neue_ablage.md

Was hier gebaut wird, an den echten Aufzeichnungen `tests/fixtures/dwd/neu_*`
(Lauf 2026-12-16T00Z) abgeglichen:

- ADRESSE: `<BASIS><PARAM GROSS>/r/<JJJJ-MM-TT>T<HH>%3A00/s/PT<HHH>H00M.grib2`.
  `zerlege_pfad` nimmt genau dieses Schema an, alles andere ist ein 404 -- wie
  beim echten Dienst.
- RAHMEN: GRIB2 ohne bz2, Gitterbeschreibung (Abschnitt 3) nach Template 3.101:
  35 Byte, ab Byte 14 Form der Erde (1), Gitternummer (3), Bezug (1), UUID (16).
  Daten, CLAT und CLON desselben Gitters tragen dieselben Bytes 14:35.
- KOORDINATEN: `CLAT`/`CLON`, Schritt `PT000H00M`, Grad, float32.

Drei Quellen fuer Dateiinhalte:
1. `alte_aufzeichnung(name)`: echte Gewitterlagen vom Sommer 2026 im neuen Rahmen.
   Nur Abschnitt 3 wird ersetzt, alle anderen Abschnitte bleiben bytegleich.
   Alte D2-Dateien tragen teils vier Nachrichten (viertelstuendlich); genommen
   wird die erste, die der alte Leseweg (Band 1) las. Die neue Ablage hat je
   Datei genau eine Nachricht.
2. `neue_aufzeichnung(name)`: echte Dateien der neuen Ablage, unveraendert.
3. `konstante_datei`/`werte_datei`/`markierte_datei`: kuenstliche Felder auf einem
   kleinen Gitter (`kunst_gitter`) in echtem Zellabstand (D2 0,02 Grad, EU 0,0625
   Grad), damit der Hoechstabstand (3 km/9 km) so greift wie beim Dienst.

`lies_unabhaengig` und `naechste_zelle_unabhaengig` sind die Referenz der Tests;
sie rufen keinen Produktivcode auf.

Import ueberall als `from _dwd_neue_ablage import ...` (tests/conftest.py legt
`tests/` auf den Suchpfad) -- EIN Modulname, also ein Zwischenspeicher.
"""
from __future__ import annotations

import bz2
import functools
import re
import struct
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from typing import Callable, Iterable, NamedTuple, Optional, Union

import httpx
import numpy as np
from rasterio.io import MemoryFile

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "dwd"
ERDRADIUS_KM = 6371.0

# Modell -> (Gitternummer, Zellabstand, Breite/Laenge der ersten Zelle) -- die
# Nummern aus den neuen Aufzeichnungen, Abstand und Ursprung aus den alten.
_MODELLE = {
    "d2": (47, 0.02, 43.18, -3.94),
    "eu": (62, 0.0625, 29.5, -23.5),
}


# ---------------------------------------------------------------------------
# Adressschema
# ---------------------------------------------------------------------------

class Abruf(NamedTuple):
    param: str    # klein, wie die Namen in THUNDER_PARAMS/PARAMS; "clat"/"clon"
    lauf: str     # JJJJMMTTHH
    stunde: int

    @property
    def ist_koordinate(self) -> bool:
        return self.param in ("clat", "clon")


_PFAD = re.compile(
    r"/(?P<param>[A-Z0-9_]+)/r/(?P<j>\d{4})-(?P<m>\d\d)-(?P<t>\d\d)T(?P<h>\d\d)"
    r"(?:%3A|:)00/s/PT(?P<s>\d{3})H00M\.grib2"
)


def zerlege_pfad(pfad: str) -> Optional[Abruf]:
    """`/<PARAM>/r/<Lauf>/s/<Schritt>.grib2` -> Abruf, sonst None (= 404)."""
    treffer = _PFAD.fullmatch(pfad)
    if treffer is None:
        return None
    g = treffer.groupdict()
    return Abruf(g["param"].lower(), g["j"] + g["m"] + g["t"] + g["h"], int(g["s"]))


# ---------------------------------------------------------------------------
# GRIB2-Rahmen
# ---------------------------------------------------------------------------

def abschnitte(nachricht: bytes) -> list[tuple[int, bytes]]:
    """(Nummer, Bytes) je Abschnitt der ERSTEN Nachricht, ohne Abschnitt 0 und 8."""
    teile, pos = [], 16
    while nachricht[pos:pos + 4] != b"7777":
        laenge = struct.unpack(">I", nachricht[pos:pos + 4])[0]
        teile.append((nachricht[pos + 4], nachricht[pos:pos + laenge]))
        pos += laenge
    return teile


def _nachricht(kopf: bytes, teile: Iterable[bytes]) -> bytes:
    rumpf = b"".join(teile) + b"7777"
    return kopf[:8] + struct.pack(">Q", 16 + len(rumpf)) + rumpf


def neue_kennung(modell: str = "d2") -> bytes:
    """Frische Gitterkennung (Bytes 14:35 von Abschnitt 3). Der Koordinaten-
    speicher lebt im Prozess: Zaehltests brauchen ein nie geladenes Gitter."""
    return _kennung(modell, uuid.uuid4().bytes)


def _kennung(modell: str, uuid_bytes: bytes) -> bytes:
    return b"\x06" + _MODELLE[modell][0].to_bytes(3, "big") + b"\x01" + uuid_bytes


def _abschnitt3(zellzahl: int, kennung: bytes) -> bytes:
    return struct.pack(">IBBIBBH", 35, 3, 0, zellzahl, 0, 0, 101) + kennung


def _abschnitt3_formal(zellzahl: int) -> bytes:
    """Formales 1xN-Gitter (Template 3.0), mit dem GDAL die Werte liest."""
    return struct.pack(
        ">IBBIBBHBBIBIBIIIIIIIBIIIIB", 72, 3, 0, zellzahl, 0, 0, 0,
        6, 0, 0, 0, 0, 0, 0, zellzahl, 1, 0, 0,
        0, 0, 0x30, 0, (zellzahl - 1) * 100, 100, 100, 0x40,
    )


def _mit_abschnitt3(nachricht: bytes, neu: bytes) -> bytes:
    return _nachricht(
        nachricht, (neu if nr == 3 else s for nr, s in abschnitte(nachricht)))


def lies_unabhaengig(datei: bytes) -> tuple[np.ndarray, Optional[float], bytes]:
    """(Werte in Dateireihenfolge, Fehlwert, Kennung) einer Datei im NEUEN Rahmen,
    ohne Produktivcode."""
    s3 = next(s for nr, s in abschnitte(datei) if nr == 3)
    assert struct.unpack(">H", s3[12:14])[0] == 101, "kein unstrukturiertes Gitter"
    zellzahl = struct.unpack(">I", s3[6:10])[0]
    formal = _mit_abschnitt3(datei, _abschnitt3_formal(zellzahl))
    with MemoryFile(formal, ext="grib2") as mem, mem.open() as ds:
        return ds.read(1).astype("float64").ravel(), ds.nodata, s3[14:35]


# ---------------------------------------------------------------------------
# Gitter
# ---------------------------------------------------------------------------

@dataclass(frozen=True, eq=False)
class Gitter:
    """Zellmitten in Dateireihenfolge plus die zugehoerigen CLAT/CLON-Dateien."""

    kennung: bytes
    lat: np.ndarray
    lon: np.ndarray
    _dateien: dict = field(default_factory=dict, repr=False)

    def __len__(self) -> int:
        return len(self.lat)

    def datei(self, param: str) -> bytes:
        """CLAT- bzw. CLON-Datei (float32, wie beim Dienst verrechnet)."""
        param = param.lower()
        if param not in self._dateien:
            werte = {"clat": self.lat, "clon": self.lon}[param]
            self._dateien[param] = _datei(self, *_ieee32(werte), groesse=param)
        return self._dateien[param]

    def mit_kennung(self, kennung: bytes) -> "Gitter":
        return Gitter(kennung, self.lat, self.lon)


def naechste_zelle_unabhaengig(gitter: Gitter, lat: float, lon: float) -> tuple[int, float]:
    """(Zelle, Abstand km) per Grosskreis (Haversine) ueber ALLE Zellen."""
    a, b = np.radians(gitter.lat.astype("float64")), np.radians(gitter.lon.astype("float64"))
    p, q = np.radians(lat), np.radians(lon)
    h = np.sin((a - p) / 2) ** 2 + np.cos(a) * np.cos(p) * np.sin((b - q) / 2) ** 2
    km = 2 * ERDRADIUS_KM * np.arcsin(np.sqrt(h))
    zelle = int(np.argmin(km))
    return zelle, float(km[zelle])


def kunst_gitter(
    modell: str, orte: Iterable[tuple[float, float]], *,
    halbe_weite: float = 0.46, kennung: Optional[bytes] = None,
) -> Gitter:
    """Kleine Gitterinseln um die Orte, Zellen auf dem Raster der alten Ablage,
    Reihenfolge Sued nach Nord, darin West nach Ost. Ueberlappende Inseln
    ergeben keine doppelten Zellen."""
    _nr, schritt, lat0, lon0 = _MODELLE[modell]
    weite = round(halbe_weite / schritt)
    zellen = set()
    for lat, lon in orte:
        i0, j0 = round((lat - lat0) / schritt), round((lon - lon0) / schritt)
        zellen |= {(i, j) for i in range(i0 - weite, i0 + weite + 1)
                   for j in range(j0 - weite, j0 + weite + 1)}
    ij = np.array(sorted(zellen), dtype="float64")
    return Gitter(kennung or neue_kennung(modell),
                  lat0 + ij[:, 0] * schritt, lon0 + ij[:, 1] * schritt)


# ---------------------------------------------------------------------------
# Kuenstliche Dateien
# ---------------------------------------------------------------------------

_KOPF = b"GRIB\xff\xff\x00\x02" + bytes(8)
_S1 = struct.pack(">IBHHBBBHBBBBBBB", 21, 1, 78, 255, 19, 1, 1, 2026, 12, 16, 0, 0, 0, 0, 1)
# Groesse bewusst einheitenlos bzw. CAPE: eine Temperatur rechnete GDAL von
# Kelvin in Grad Celsius um, die Testwerte sollen aber unveraendert ankommen.
_GROESSEN = {"clat": (191, 1), "clon": (191, 2), "wert": (7, 6)}
_OHNE_BITMAP = struct.pack(">IBB", 6, 6, 255)


def _datei(gitter: Gitter, s5: bytes, s6: bytes, daten: bytes,
           groesse: str = "wert") -> bytes:
    s4 = struct.pack(">IBHHBB", 34, 4, 0, 0, *_GROESSEN[groesse]) + bytes.fromhex(
        "02000b0000000000000000010000000000ffffffffffff")
    return _nachricht(_KOPF, (
        _S1, _abschnitt3(len(gitter), gitter.kennung), s4, s5, s6,
        struct.pack(">IB", 5 + len(daten), 7) + daten,
    ))


def _ieee32(werte: np.ndarray) -> tuple[bytes, bytes, bytes]:
    """Daten-Template 5.4, float32. Mehr Stellen traegt kein Template durch GDAL:
    dessen GRIB-Leser rechnet in float32 (auch 64-Bit-Daten kommen so heraus)."""
    s5 = struct.pack(">IBIHB", 12, 5, len(werte), 4, 1)
    return s5, _OHNE_BITMAP, np.asarray(werte, dtype=">f4").tobytes()


def werte_datei(gitter: Gitter, werte, *, fehlt=None) -> bytes:
    """Freie Werte je Zelle (float32). `fehlt` (bool je Zelle) markiert Zellen ueber
    die Bitmap als "keine Aussage", so wie ICON-D2 es an seinen Randzellen tut."""
    werte = np.asarray(werte, dtype="float64")
    assert werte.shape == (len(gitter),)
    if fehlt is None:
        return _datei(gitter, *_ieee32(werte))
    fehlt = np.asarray(fehlt, dtype=bool)
    bits = np.packbits(~fehlt).tobytes()
    s5, _ohne, daten = _ieee32(werte[~fehlt])
    return _datei(gitter, s5, struct.pack(">IBB", 6 + len(bits), 6, 0) + bits, daten)


def konstante_datei(gitter: Gitter, wert: float) -> bytes:
    """Ueberall derselbe Wert (float32), ohne Fehlwert-Markierung; 0 Bit je Zelle,
    also gut 100 Byte gross: billig fuer Hunderte Abrufe."""
    s5 = struct.pack(">IBIHfHHBB", 21, 5, len(gitter), 0, wert, 0, 0, 0, 0)
    return _datei(gitter, s5, _OHNE_BITMAP, b"")


def markierte_datei(gitter: Gitter, marke: float, werte=None) -> bytes:
    """Datei, die einen BELIEBIGEN Zahlenwert als Fehlwert erklaert (Template 5.2
    mit Fehlwertverwaltung). `werte`: ganze Zahlen 0..65534 je Zelle, NaN =
    fehlt; ohne `werte` fehlt jede Zelle. Deckt auf, wer statt der Markierung
    der Datei eine feste Zahl prueft."""
    n = len(gitter)
    werte = np.full(n, np.nan) if werte is None else np.asarray(werte, dtype="float64")
    s5 = struct.pack(">IBIHfHHBBBBffIBBIBIB", 47, 5, n, 2, 0.0, 0, 0, 16, 0, 1, 1,
                     marke, 0.0, 1, 16, 0, n, 1, n, 0)
    gepackt = np.where(np.isnan(werte), 65535, werte).astype(">u2").tobytes()
    return _datei(gitter, s5, _OHNE_BITMAP, b"\x00\x00" + gepackt)


# ---------------------------------------------------------------------------
# Echte Aufzeichnungen
# ---------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def _alte_nachricht(name: str) -> bytes:
    """Erste GRIB-Nachricht der alten `.grib2.bz2`-Datei (Band 1 des alten Wegs)."""
    entpacker = bz2.BZ2Decompressor()
    roh = entpacker.decompress((FIXTURES / name).read_bytes(), 4_000_000)
    laenge = struct.unpack(">Q", roh[8:16])[0]
    assert roh[laenge - 4:laenge] == b"7777", f"{name}: erste Nachricht unvollstaendig"
    return roh[:laenge]


@functools.lru_cache(maxsize=None)
def altes_gitter(modell: str) -> Gitter:
    """Pixelmitten des alten Laengen-Breiten-Gitters in DATEIREIHENFOLGE
    (Abtastung 0x40: Sued nach Nord; GDAL dreht die Zeilen beim Lesen)."""
    name = {"d2": "icon_d2_alpen_lpi_2026080315_024.grib2.bz2",
            "eu": "icon_eu_abruzzen_lpi_con_max_2026080400_015.grib2.bz2"}[modell]
    s3 = next(s for nr, s in abschnitte(_alte_nachricht(name)) if nr == 3)
    ni, nj = struct.unpack(">II", s3[30:38])
    la1, lo1 = struct.unpack(">II", s3[46:54])
    di, dj, abtastung = struct.unpack(">IIB", s3[63:72])
    assert abtastung == 0x40, "Abtastung ist nicht Sued nach Nord"
    lat = la1 / 1e6 + np.arange(nj) * dj / 1e6
    lon = (lo1 / 1e6 + np.arange(ni) * di / 1e6 + 180.0) % 360.0 - 180.0
    kennung = _kennung(modell, uuid.uuid5(uuid.NAMESPACE_URL, f"alt-{modell}").bytes)
    return Gitter(kennung, np.repeat(lat, ni), np.tile(lon, nj))


def _modell_von(name: str) -> str:
    return "eu" if "icon_eu" in name else "d2"


@functools.lru_cache(maxsize=None)
def alte_aufzeichnung(name: str) -> bytes:
    """Alte echte Aufzeichnung im neuen Rahmen; Gitter: `altes_gitter(modell)`."""
    nachricht = _alte_nachricht(name)
    gitter = altes_gitter(_modell_von(name))
    s3 = next(s for nr, s in abschnitte(nachricht) if nr == 3)
    assert struct.unpack(">I", s3[6:10])[0] == len(gitter)
    return _mit_abschnitt3(nachricht, _abschnitt3(len(gitter), gitter.kennung))


def alter_wert(name: str, lat: float, lon: float) -> float:
    """Rohwert der alten Datei auf dem ALTEN Weg (Pixel des Laengen-Breiten-
    Gitters, unveraenderte Datei) -- die Erwartung "wie vor dem Umstieg"."""
    raster, transform = _altes_raster(name)
    spalte, zeile = ~transform * (lon, lat)
    return float(raster[int(np.floor(zeile)), int(np.floor(spalte))])


@functools.lru_cache(maxsize=None)
def _altes_raster(name: str):
    with MemoryFile(_alte_nachricht(name), ext="grib2") as mem, mem.open() as ds:
        return ds.read(1), ds.transform


def neue_aufzeichnung(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


@functools.lru_cache(maxsize=None)
def neues_gitter(modell: str) -> Gitter:
    """Echtes Dreiecksgitter aus den aufgezeichneten CLAT/CLON-Dateien."""
    dateien = {p: neue_aufzeichnung(f"neu_icon_{modell}_{p}_2026121600.grib2")
               for p in ("clat", "clon")}
    (lat, _, kennung), (lon, _, kennung_lon) = (
        lies_unabhaengig(dateien[p]) for p in ("clat", "clon"))
    assert kennung == kennung_lon
    return Gitter(kennung, lat, lon, dateien)


# ---------------------------------------------------------------------------
# Lokaler Dienst
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Haenger:
    """Antwort, die `sekunden` lang ausbleibt; endet beim Abbau des Servers."""

    sekunden: float


# bytes = 200, int = HTTP-Status, None = 404 (Datei gibt es nicht)
Antwort = Union[bytes, int, Haenger, None]


class AblageServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # #3862: macOS verwirft Verbindungen bei vollem Backlog

    def __init__(self, daten, gitter, koordinaten, verzoegerung_s):
        super().__init__(("127.0.0.1", 0), _AblageHandler)
        self.daten = daten
        self.gitter = gitter
        self.koordinaten = koordinaten
        self.verzoegerung_s = verzoegerung_s
        self.freigabe = threading.Event()
        self.fremde_pfade: list[str] = []
        self._abrufe: list[Abruf] = []
        self._sperre = threading.Lock()

    def server_bind(self):
        # Ohne HTTPServer.server_bind: dessen socket.getfqdn kostete lokal 35 s (#3317).
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def protokolliere(self, pfad: str) -> Optional[Abruf]:
        abruf = zerlege_pfad(pfad)
        with self._sperre:
            if abruf is None:
                self.fremde_pfade.append(pfad)
            else:
                self._abrufe.append(abruf)
        return abruf

    @property
    def datenabrufe(self) -> list[Abruf]:
        with self._sperre:
            return [a for a in self._abrufe if not a.ist_koordinate]

    @property
    def koordinatenabrufe(self) -> list[Abruf]:
        with self._sperre:
            return [a for a in self._abrufe if a.ist_koordinate]

    def leeren(self) -> None:
        with self._sperre:
            self._abrufe.clear()

    def antwort(self, abruf: Abruf) -> Antwort:
        if not abruf.ist_koordinate:
            if self.verzoegerung_s:
                time.sleep(self.verzoegerung_s)
            return self.daten(abruf)
        if self.koordinaten is not None:
            return self.koordinaten(abruf)
        return koordinaten_antwort(abruf, self.gitter)


def koordinaten_antwort(abruf: Abruf, gitter: Gitter) -> Optional[bytes]:
    """CLAT/CLON gibt es nur zum Schritt 0 (`PT000H00M`)."""
    return gitter.datei(abruf.param) if abruf.stunde == 0 else None


def sende(handler: BaseHTTPRequestHandler, antwort: Antwort) -> None:
    koerper = antwort if isinstance(antwort, bytes) else b""
    status = 200 if isinstance(antwort, bytes) else 404 if antwort is None else antwort
    handler.send_response(status)
    handler.send_header("Content-Type", "application/octet-stream")
    handler.send_header("Content-Length", str(len(koerper)))
    handler.end_headers()
    handler.wfile.write(koerper)


class _AblageHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        abruf = self.server.protokolliere(self.path)
        antwort = None if abruf is None else self.server.antwort(abruf)
        if isinstance(antwort, Haenger):
            self.server.freigabe.wait(antwort.sekunden)
            self.close_connection = True
            return
        try:
            sende(self, antwort)
        except (BrokenPipeError, ConnectionResetError):
            pass  # der Abrufer hat die Verbindung nach seiner Frist geschlossen

    def log_message(self, *args):
        pass


@contextmanager
def ablage_server(
    monkeypatch, modul, *, daten: Callable[[Abruf], Antwort],
    gitter: Optional[Gitter] = None,
    koordinaten: Optional[Callable[[Abruf], Antwort]] = None,
    verzoegerung_s: float = 0.0,
):
    """Lokaler Dienst unter `modul.BASE_URL` im neuen Adressschema.

    `daten(abruf)` beantwortet Datendateien, `koordinaten(abruf)` CLAT/CLON; ohne
    `koordinaten` liefert `gitter` sie. `verzoegerung_s` gilt nur fuer Datendateien."""
    srv = AblageServer(daten, gitter, koordinaten, verzoegerung_s)
    faden = threading.Thread(target=srv.serve_forever, daemon=True)
    faden.start()
    monkeypatch.setattr(modul, "BASE_URL", "http://%s:%d/" % srv.server_address[:2])
    try:
        yield srv
    finally:
        srv.freigabe.set()
        srv.shutdown()
        srv.server_close()
        faden.join(timeout=5)


# ---------------------------------------------------------------------------
# Anschluss an den Pruefling (spaet importiert)
# ---------------------------------------------------------------------------

def gitter_lader(gitter: Gitter):
    """`gitter_laden(kennung, zellzahl)` fuer `_decode_window`/`_read_point_value`:
    der echte Koordinatenweg des Bausteins, nur ohne HTTP."""
    def laden(kennung, zellzahl):
        from providers import dwd_icon_gitter

        return dwd_icon_gitter.lade_gitter(kennung, zellzahl, gitter.datei)
    return laden


# ---------------------------------------------------------------------------
# Echter Dienst -- NUR fuer Tests mit Marker `live`
# ---------------------------------------------------------------------------

def dienst_gitter_lader(client: httpx.Client, modul, lauf: datetime):
    """`gitter_laden` gegen den echten DWD: CLAT/CLON des Laufs ueber die Adresse,
    die der Produktivcode baut."""
    def hole(param: str) -> bytes:
        antwort = client.get(modul._build_url(lauf, 0, param))
        antwort.raise_for_status()
        return antwort.content

    def laden(kennung, zellzahl):
        from providers import dwd_icon_gitter

        return dwd_icon_gitter.lade_gitter(kennung, zellzahl, hole)
    return laden


def openmeteo_t2m(
    client: httpx.Client, modell: str, lat: float, lon: float, zeitpunkt: datetime,
) -> float:
    """Temperatur desselben Modells bei Open-Meteo: naechste Modellzelle, ohne deren
    Hoehenkorrektur (`elevation=nan`), zum selben Gueltigkeitszeitpunkt (UTC)."""
    stunde = zeitpunkt.strftime("%Y-%m-%dT%H:00")
    antwort = client.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "hourly": "temperature_2m", "models": modell,
        "timezone": "GMT", "elevation": "nan", "cell_selection": "nearest",
        "start_hour": stunde, "end_hour": stunde,
    })
    antwort.raise_for_status()
    stuendlich = antwort.json()["hourly"]
    assert stuendlich["time"] == [stunde]
    return float(stuendlich["temperature_2m"][0])


def lauf_text(lauf: datetime) -> str:
    return lauf.strftime("%Y%m%d%H")
