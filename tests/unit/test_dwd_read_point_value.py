"""#1354: `_read_point_value` darf den nodata-Fuellwert (9999.0) ausserhalb
des ICON-D2-Modellgebiets nie als Messwert durchreichen.

Kern-Schicht: kein Netz, kein HTTP, kein Mock — echtes GRIB2-Lesen gegen die
bereits im Repo liegende, echt aufgezeichnete Fixture. Seit #3878 steckt sie im
Rahmen der neuen Ablage (`tests/_dwd_neue_ablage.py`), Werte und Bitmap der
Aufzeichnung sind unveraendert.
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SRC = _REPO / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from providers.dwd import THUNDER_FILL_VALUE, _read_point_value  # noqa: E402
from _dwd_neue_ablage import (  # noqa: E402
    alte_aufzeichnung, alter_wert, altes_gitter, gitter_lader, konstante_datei,
)

_NAME = "icon_d2_muenchen_t_2m_2026072221_001.grib2.bz2"


def _lies(datei: bytes, lat: float, lon: float):
    return _read_point_value(datei, lat, lon, "t_2m", gitter_lader(altes_gitter("d2")))


def test_nodata_pixel_ausserhalb_modellgebiet_liefert_none():
    # Nordwest-Ecke des gelieferten Rechtecks — liegt ausserhalb des
    # Modellgebiets und traegt dort den Fuellwert 9999.0.
    assert alter_wert(_NAME, 58.08, -3.94) == 9999.0
    assert _lies(alte_aufzeichnung(_NAME), 58.08, -3.94) is None


def test_echter_messwert_im_modellgebiet_bleibt_erhalten():
    wert = _lies(alte_aufzeichnung(_NAME), 48.14, 11.58)
    assert wert == alter_wert(_NAME, 48.14, 11.58)
    assert -40.0 <= wert <= 50.0


def test_ort_neben_dem_gitter_liefert_none_statt_des_randwerts():
    # Bis #3878 wurde auf den Randpixel geklemmt. Seither: weiter als 3 km von der
    # naechsten Zelle heisst keine Angabe. Suedrand 43,18 N / 0,10 O: dort reicht
    # das Modellgebiet bis an die Gitterkante, die Randzelle traegt einen Messwert.
    datei = alte_aufzeichnung(_NAME)
    assert _lies(datei, 43.18, 0.10) == alter_wert(_NAME, 43.18, 0.10) < 50.0
    assert _lies(datei, 43.10, 0.10) is None


def test_sentinel_ohne_nodata_tag_liefert_none():
    # Traegt die Datei keine Fehlwert-Markierung, steht der Fuellwert als blosser
    # Datenwert darin — dann muss der Rueckfall auf THUNDER_FILL_VALUE greifen.
    datei = konstante_datei(altes_gitter("d2"), THUNDER_FILL_VALUE)
    assert _lies(datei, 48.14, 11.57) is None
