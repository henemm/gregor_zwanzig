"""Gemeinsamer Lesebaustein fuer ICON-D2 und ICON-EU aus `weather/nwp/v1/m/` (#3878).

Der DWD liefert nur noch das native Dreiecksgitter: je Datei eine Werteliste ohne
Koordinaten (GRIB2, Template 3.101, CCSDS). Die Zellmitten stehen in `CLAT`/`CLON`
desselben Laufs; zusammen gehoeren Dateien mit gleicher Gitterkennung.
SPEC: docs/specs/modules/fix_3878_dwd_neue_ablage.md
"""
from __future__ import annotations

import struct
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Callable, Dict, Optional

import numpy as np
from rasterio.io import MemoryFile

MAX_GITTER = 4   # im Prozess gehaltene Gitter (LRU), je ~5 MB
MAX_ORTE = 4096  # gemerkte naechste Zellen (LRU)
_KM_JE_GRAD = 111.195


class KoordinatenFehler(Exception):
    """CLAT/CLON fehlen, sind gestoert oder passen nicht zu den Daten. Bewusst kein
    `httpx.HTTPStatusError`: ein 404 hier heisst nicht "Lauf fehlt"."""


@dataclass(frozen=True, eq=False)
class Datei:
    werte: "np.ndarray"         # float64, Zellreihenfolge der Datei
    fehlwert: Optional[float]   # None, wenn die Datei keinen markiert
    kennung: bytes              # Gitternummer + UUID


@dataclass(frozen=True, eq=False)
class Gitter:
    kennung: bytes
    lat: "np.ndarray"
    lon: "np.ndarray"


GitterLaden = Callable[[bytes, int], Gitter]  # (Kennung, Zellzahl) -> Gitter

_SPERRE = threading.Lock()  # schuetzt die beiden folgenden Tabellen
_GITTER: "OrderedDict[bytes, Gitter]" = OrderedDict()
# Nie geleert (wenige Gitter): nach einem Fehlschlag laedt ein Wartender unter der alten
# Sperre weiter; waere sie entfernt, luede ein Neuer unter einer zweiten gleichzeitig.
_LADESPERREN: Dict[bytes, threading.Lock] = {}


def baue_url(basis: str, lauf: datetime, offset: int, param: str) -> str:
    return (f"{basis}{param.upper()}/r/{lauf:%Y-%m-%dT%H}%3A00"
            f"/s/PT{offset:03d}H00M.grib2")


def _formales_gitter(zellzahl: int) -> bytes:
    """Abschnitt 3 (72 Byte, Template 3.0) als Raster 1 x `zellzahl`. GDAL lehnt
    Template 3.101 ab, liest den unveraenderten Datenteil aber, sobald irgendein
    regulaeres Gitter davorsteht. Dessen Koordinaten wertet niemand aus."""
    return struct.pack(
        ">IBBIBBHBBIBIBIIIIIIIBIIIIB", 72, 3, 0, zellzahl, 0, 0, 0,
        6, 0, 0, 0, 0, 0, 0,  # Erdform
        zellzahl, 1, 0, 0,    # Spalten, Zeilen
        0, 0, 0x30, 0, (zellzahl - 1) * 100, 100, 100, 0x40)  # Ecken, Schritte, Abtastung


def lies_datei(roh: bytes) -> Datei:
    """Liest alle Zellwerte; wirft bei kaputter Datei oder anderem Gitter-Template."""
    if roh[:4] != b"GRIB":
        raise ValueError("keine GRIB2-Datei")
    teile, pos, kennung = [], 16, None
    while roh[pos:pos + 4] != b"7777":
        laenge = struct.unpack(">I", roh[pos:pos + 4])[0]
        abschnitt = roh[pos:pos + laenge]
        if laenge < 5 or len(abschnitt) != laenge:
            raise ValueError("GRIB2-Datei abgeschnitten")
        if abschnitt[4] == 3:
            if struct.unpack(">H", abschnitt[12:14])[0] != 101:  # Dreiecksgitter 3.101
                raise ValueError("unerwartetes Gitter-Template")
            kennung = abschnitt[14:35]
            abschnitt = _formales_gitter(struct.unpack(">I", abschnitt[6:10])[0])
        teile.append(abschnitt)
        pos += laenge
    if kennung is None:
        raise ValueError("ohne Gitterbeschreibung")
    rumpf = b"".join(teile) + b"7777"
    formal = roh[:8] + struct.pack(">Q", 16 + len(rumpf)) + rumpf
    with MemoryFile(formal, ext="grib2") as mem, mem.open() as ds:
        return Datei(ds.read(1).astype("float64").ravel(), ds.nodata, kennung)


def lade_gitter(kennung: bytes, zellzahl: int, hole: Callable[[str], bytes],
                deadline_at: Optional[float] = None) -> Gitter:
    """Gitter zur Kennung, ueber `hole("clat"|"clon")` hoechstens einmal geladen.
    Fehlschlaege (`KoordinatenFehler`) werden nicht gemerkt."""
    with _SPERRE:
        sperre = _LADESPERREN.setdefault(kennung, threading.Lock())
    warten = -1 if deadline_at is None else max(deadline_at - time.monotonic(), 0)
    if not sperre.acquire(timeout=warten):
        raise KoordinatenFehler("Frist beim Warten auf die Koordinaten abgelaufen")
    try:
        with _SPERRE:
            gitter = _GITTER.get(kennung)
        if gitter is None:
            felder = [lies_datei(hole(param)) for param in ("clat", "clon")]
            if any(f.kennung != kennung or len(f.werte) != zellzahl for f in felder):
                raise ValueError("gehoeren nicht zum Gitter der Daten")
            gitter = Gitter(kennung, *(f.werte.astype("float32") for f in felder))
        with _SPERRE:
            _GITTER[kennung] = gitter
            _GITTER.move_to_end(kennung)
            if len(_GITTER) > MAX_GITTER:
                _GITTER.popitem(last=False)
    except Exception as e:
        raise KoordinatenFehler(f"CLAT/CLON nicht nutzbar: {e}") from e
    finally:
        sperre.release()
    if len(gitter.lat) != zellzahl:
        raise KoordinatenFehler("Zellzahl passt nicht zum Gitter")
    return gitter


def gitter_lader(basis: str, lauf: datetime, abruf: Callable[..., bytes],
                 deadline_at: Optional[float]) -> GitterLaden:
    """CLAT/CLON desselben Laufs (Schritt 0), Abrufweg und Frist des Providers."""
    return lambda kennung, zellzahl: lade_gitter(
        kennung, zellzahl,
        lambda param: abruf(baue_url(basis, lauf, 0, param), deadline_at=deadline_at),
        deadline_at)


@lru_cache(maxsize=MAX_ORTE)
def naechste_zelle(gitter: Gitter, lat: float, lon: float, max_km: float) -> Optional[int]:
    """Zelle mit dem kleinsten Abstand; `None`, wenn sie weiter als `max_km` weg ist
    (Ort ausserhalb des Gebiets, kein Klemmen auf den Rand)."""
    dy = gitter.lat - lat
    dx = ((gitter.lon - lon + 180.0) % 360.0 - 180.0) * np.cos(np.radians(lat))
    abstand2 = dx * dx + dy * dy
    zelle = int(np.argmin(abstand2))
    return zelle if np.sqrt(abstand2[zelle]) * _KM_JE_GRAD <= max_km else None
