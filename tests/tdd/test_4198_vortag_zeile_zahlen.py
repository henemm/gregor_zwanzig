"""#4198 — Telegram-Zeile „Ggü. Vortag“ zeigt gerundete, lesbare Zahlen."""
import pytest

from output.renderers.narrow import _tg_vortag_line
from services.day_comparison import DayComparison


@pytest.mark.parametrize("lang,erwartet", [
    ("de", "Ggü. Vortag: Regen +18 mm, Böen +8 km/h, Wind -3 km/h"),
    ("en", "vs. yesterday: Rain +18 mm, Gusts +8 km/h, Wind -3 km/h"),
])
def test_ganze_zahlen_regen_ohne_glatte_nachkommastelle(lang, erwartet):
    comp = DayComparison(
        precip_delta_mm=18.0, gust_delta_kmh=7.599999999999994, wind_delta_kmh=-2.7,
    )
    assert _tg_vortag_line(comp, lang=lang) == erwartet


@pytest.mark.parametrize("lang,erwartet", [
    ("de", "Ggü. Vortag: Regen +3,5 mm, Gewitter +1"),
    ("en", "vs. yesterday: Rain +3.5 mm, Thunderstorm +1"),
])
def test_dezimalzeichen_je_sprache_und_stufe_ohne_einheit(lang, erwartet):
    comp = DayComparison(precip_delta_mm=3.46, thunder_delta=1.0)
    assert _tg_vortag_line(comp, lang=lang) == erwartet


def test_temperatur_ganz_und_einheit_wie_in_der_uebrigen_nachricht():
    from services.day_comparison import _scalar_delta

    comp = DayComparison(wind_delta_kmh=0.0)
    comp.entries[0].temp_max = _scalar_delta(-4.2999999)
    assert _tg_vortag_line(comp) == "Ggü. Vortag: Temp max -4°C"


def test_gerundet_null_entfaellt_und_verdraengt_keinen_echten_wert():
    comp = DayComparison(
        precip_delta_mm=0.04, gust_delta_kmh=0.4, wind_delta_kmh=-0.45,
    )
    assert _tg_vortag_line(comp) is None
    comp = DayComparison(gust_delta_kmh=0.4, precip_delta_mm=0.06)
    assert _tg_vortag_line(comp) == "Ggü. Vortag: Regen +0,1 mm"
