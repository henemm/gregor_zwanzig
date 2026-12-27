"""Issue #4079: Zellen der Orte-Mail und Ausblick-Texte ueber ``metric_format``.

SPEC: docs/specs/fast/orte-mail-metric-format-4079.md

Gleichheit Alt/Neu: die Referenzwerte unten wurden VOR dem Umbau aus dem alten
Code ermittelt (``_friendly_outlook_text``, ``format_outlook_value``,
``outlook_zellen``, ``_hour_einfach_text``) und fest eingeschrieben. Die neuen
Funktionen ``metric_format.tageswort``/``ausblick_zahl_text``/``stunden_einfach``
und die umbenannten Zusammenbauer muessen sie zeichengleich liefern. Echte
Funktionen, keine Mocks.
"""
from __future__ import annotations

import pytest

from app.ampel import resolve_ampel


def _punkt(farbe: str, schatten: str) -> str:
    return ('<span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
            f'background:{farbe};box-shadow:0 0 0 3px {schatten};"></span>')


GRUEN = _punkt("#15803d", "rgba(21,128,61,0.18)")
GELB = _punkt("#d69500", "rgba(214,149,0,0.20)")
ORANGE = _punkt("#d4530a", "rgba(212,83,10,0.20)")
ROT = _punkt("#a8104a", "rgba(168,16,74,0.22)")

# --- AC-1: Tageswort an Grenzwerten -----------------------------------------

TAGESWORT_REFERENZ = {
    ("de", "wind"): ([0, 5, 19.9, 20, 39, 40, 61, 62, 88, 120],
                     ["schwach", "schwach", "mäßig", "mäßig", "stark", "sehr stark",
                      "sehr stark", "sehr stark", "sehr stark", "sehr stark"]),
    ("de", "gust"): ([0, 30, 50, 75, 100],
                     ["schwach", "stark", "sehr stark", "sehr stark", "sehr stark"]),
    ("de", "precipitation"): ([0, 0.1, 0.9, 1, 4.9, 5, 9.9, 10, 20, 30],
                              ["trocken", "leicht", "leicht", "leicht", "leicht", "leicht",
                               "mäßig", "mäßig", "mäßig", "stark"]),
    ("de", "cloud_total"): ([0, 10, 25, 50, 75, 87, 100],
                            ["☀️", "☀️", "🌤️", "⛅", "🌥️", "🌥️", "☁️"]),
    ("de", "sunshine"): ([0, 1, 3, 6, 9, 12],
                         ["trübe", "trübe", "wechselhaft", "freundlich", "sonnig", "sonnig"]),
    ("de", "rain_probability"): ([0, 30, 60, 90],
                                 ["unwahrscheinlich", "möglich", "wahrscheinlich",
                                  "sehr wahrscheinlich"]),
    ("de", "wind_direction"): ([0, 45, 180, 359], ["N", "NE", "S", "N"]),
    ("en", "wind"): ([0, 5, 19.9, 20, 39, 40, 61, 62, 88, 120],
                     ["weak", "weak", "moderate", "moderate", "strong", "very strong",
                      "very strong", "very strong", "very strong", "very strong"]),
    ("en", "precipitation"): ([0, 0.1, 0.9, 1, 4.9, 5, 9.9, 10, 20, 30],
                              ["dry", "light", "light", "light", "light", "light",
                               "moderate", "moderate", "moderate", "heavy"]),
    ("en", "sunshine"): ([0, 1, 3, 6, 9, 12],
                         ["overcast", "overcast", "changeable", "fair", "sunny", "sunny"]),
}


@pytest.mark.parametrize("schluessel", sorted(TAGESWORT_REFERENZ))
def test_ac1_tageswort_zeichengleich(schluessel):
    from output.metric_format import tageswort

    lang, metric_id = schluessel
    werte, soll = TAGESWORT_REFERENZ[schluessel]
    assert [tageswort(metric_id, float(v), lang) for v in werte] == soll


def test_ac1_tageswort_ohne_wortform_ist_none():
    from output.metric_format import tageswort

    assert tageswort("temperature", 12.3, "de") is None
    assert tageswort(None, 12.3, "de") is None


def test_ac1_alte_funktionen_entfallen():
    import output.renderers.compare_outlook_metric_ids as ausblick
    import output.renderers.comparison as vergleich
    import output.renderers.email.compare_html as mail

    for modul, name in [(ausblick, "_friendly_outlook_text"), (ausblick, "_einfach_zelle"),
                        (ausblick, "format_outlook_value"), (mail, "_hour_einfach_text"),
                        (mail, "_friendly_overview_html"), (vergleich, "_plain_metric_cell")]:
        assert not hasattr(modul, name), f"{modul.__name__}.{name} muss entfallen"


# --- AC-2: Ausblick-Zellen ---------------------------------------------------

def _spalte(mid: str, *, unit: str = "", decimals: int = 0, kind: str = "range",
            friendly: bool = False) -> dict:
    return {"metric_id": mid, "unit": unit, "decimals": decimals, "kind": kind,
            **({"friendly": True} if friendly else {})}


ZAHL_REFERENZ = [
    (12.34, _spalte("temperature", unit="°C", decimals=1), "12.3°C"),
    (-0.3, _spalte("temperature", unit="°C"), "0°C"),
    (0.0, _spalte("precipitation", unit="mm", decimals=1), "0.0 mm"),
    (55, _spalte("cloud_total", unit="%"), "55%"),
    (28, _spalte("wind", unit="km/h"), "28 km/h"),
    (1.25, _spalte("precipitation", unit="mm", decimals=1), "1.2 mm"),
    (0, _spalte("sunshine", unit="h"), "0 h"),
]


@pytest.mark.parametrize("wert,spalte,soll", ZAHL_REFERENZ)
def test_ac2_ausblick_zahl_text_zeichengleich(wert, spalte, soll):
    from output.metric_format import ausblick_zahl_text
    from output.renderers.compare_outlook_metric_ids import outlook_zellentext

    assert ausblick_zahl_text(float(wert), spalte) == soll
    assert outlook_zellentext(wert, spalte) == soll


def test_ac2_fehlender_wert_platzhalter():
    from output.metric_format import NO_VALUE
    from output.renderers.compare_outlook_metric_ids import outlook_zellentext

    assert outlook_zellentext(None, _spalte("wind", unit="km/h")) == NO_VALUE


ZELLEN_REFERENZ = [
    ("wind", 44, "de", {"text": "sehr stark", "html": GELB, "ascii": "sehr stark", "telegram": "🟡"}),
    ("gust", 80, "en", {"text": "very strong", "html": ROT, "ascii": "very strong", "telegram": "🔴"}),
    ("precipitation", 12, "de", {"text": "mäßig", "html": ROT, "ascii": "mäßig", "telegram": "🔴"}),
    ("precipitation", 0, "en", {"text": "dry", "html": GRUEN, "ascii": "dry", "telegram": "🟢"}),
    ("cloud_total", 50, "de", {"text": "⛅", "html": "⛅", "ascii": "wolkig", "telegram": "⛅"}),
    ("cloud_total", 50, "en", {"text": "⛅", "html": "⛅", "ascii": "partly cloudy", "telegram": "⛅"}),
    ("sunshine", 7, "de", {"text": "freundlich", "html": "freundlich", "ascii": "freundlich",
                           "telegram": "freundlich"}),
    ("rain_probability", 70, "de", {"text": "wahrscheinlich", "html": ORANGE,
                                    "ascii": "wahrscheinlich", "telegram": "🟠"}),
]


@pytest.mark.parametrize("mid,wert,lang,soll", ZELLEN_REFERENZ)
def test_ac2_outlook_zellen_zeichengleich(mid, wert, lang, soll):
    from output.metric_format import ausblick_zelle
    from output.renderers.compare_outlook_metric_ids import outlook_zellen, outlook_zellentext

    spalte = _spalte(mid, friendly=True)
    ampel = resolve_ampel(None)
    assert outlook_zellen(wert, spalte, lang=lang, ampel=ampel) == soll
    assert outlook_zellentext(wert, spalte, lang=lang) == soll["text"]
    assert ausblick_zelle(wert, spalte, lang=lang, ausgabeart="text", ampel=None).text == soll["text"]


def test_ac2_ausblick_zelle_roh_und_nicht_numerisch_none():
    from app.models import ThunderLevel
    from output.metric_format import ausblick_zelle

    ampel = resolve_ampel(None)
    assert ausblick_zelle(44, _spalte("wind"), lang="de", ausgabeart="html", ampel=ampel) is None
    assert ausblick_zelle(None, _spalte("wind", friendly=True), lang="de",
                          ausgabeart="html", ampel=ampel) is None
    assert ausblick_zelle(ThunderLevel.HIGH, _spalte("thunder", kind="ordinal", friendly=True),
                          lang="de", ausgabeart="text", ampel=None) is None
    # Einfach markiert, aber ohne Wortform: Rueckfall Zahl.
    assert ausblick_zelle(12.3, _spalte("temperature", friendly=True), lang="de",
                          ausgabeart="text", ampel=None) is None


# --- AC-3: Stundenzellen -----------------------------------------------------

STUNDEN_REFERENZ = [
    # (Kennung, Wert, [de html, de text, de telegram, en html, en text, en telegram])
    ("wind", 10, [GRUEN, "mäßig", "🟢", GRUEN, "moderate", "🟢"]),
    ("wind", 45, [GELB, "sehr stark", "🟡", GELB, "very strong", "🟡"]),
    ("gust", 80, [ROT, "sehr stark", "🔴", ROT, "very strong", "🔴"]),
    ("precipitation", 0.0, [GRUEN, "trocken", "🟢", GRUEN, "dry", "🟢"]),
    ("precipitation", 0.5, [GRUEN, "leicht", "🟢", GRUEN, "light", "🟢"]),
    ("precipitation", 3.0, [GELB, "mäßig", "🟡", GELB, "moderate", "🟡"]),
    ("cloud_total", 80, ["🌥️"] * 6),
    ("sunshine", 1.0, ["1.0 h"] * 6),
    ("rain_probability", 60, [ORANGE, "wahrscheinlich", "🟠", ORANGE, "likely", "🟠"]),
    ("wind_direction", 270, ["W"] * 6),
]


@pytest.mark.parametrize("mid,wert,soll", STUNDEN_REFERENZ)
def test_ac3_stunden_einfach_zeichengleich(mid, wert, soll):
    from output.metric_format import stunden_einfach

    ampel = resolve_ampel(None)
    ist = [stunden_einfach(mid, wert, {mid: True}, ausgabeart=art, ampel=ampel, lang=lang)
           for lang in ("de", "en") for art in ("html", "text", "telegram")]
    assert ist == soll


def test_ac3_stunden_einfach_roh_ist_none():
    from output.metric_format import stunden_einfach

    ampel = resolve_ampel(None)
    assert stunden_einfach("wind", 10, {"wind": False}, ausgabeart="html", ampel=ampel) is None
    assert stunden_einfach("wind", None, {"wind": True}, ausgabeart="html", ampel=ampel) is None
    assert stunden_einfach("wind", 10, None, ausgabeart="text", ampel=ampel) is None


def test_ac3_hour_cell_texts_nutzt_einfach_zelle():
    """Die Stundenkette der Orte-Mail (HTML/Klartext/Telegram) liefert dieselbe Zelle."""
    from types import SimpleNamespace

    from output.renderers.email.compare_html import hour_cell_texts

    ampel = resolve_ampel(None)
    spalte = {"key": "wind10m_kmh", "metric_id": "wind", "label": "Wind", "fmt": None}
    dp = SimpleNamespace(wind10m_kmh=45)
    formate = {"wind": True}
    for html, tg, soll in ((True, False, GELB), (False, False, "sehr stark"), (False, True, "🟡")):
        paare = hour_cell_texts(dp, [spalte], lang="de", hourly_metric_formats=formate,
                                ampel=ampel, html=html, telegram=tg)
        assert [text for _, text in paare] == [soll]


# --- Adversary F001: Sprache kommt an den Aufrufern an -----------------------

def test_f001_hour_cell_texts_englisch():
    from types import SimpleNamespace

    from output.renderers.email.compare_html import hour_cell_texts

    spalte = {"key": "wind10m_kmh", "metric_id": "wind", "label": "Wind", "fmt": None}
    paare = hour_cell_texts(SimpleNamespace(wind10m_kmh=45), [spalte], lang="en",
                            hourly_metric_formats={"wind": True},
                            ampel=resolve_ampel(None), html=False)
    assert [text for _, text in paare] == ["very strong"]


def test_f001_uebersicht_einfach_html_englisch():
    from output.renderers.email.compare_html import _uebersicht_einfach_html

    m = {"metric_id": "sunshine", "key": "sunny_hours"}
    ampel = resolve_ampel(None)
    assert _uebersicht_einfach_html(m, 7, None, None, "en", ampel=ampel) == "fair"
    assert _uebersicht_einfach_html(m, 7, None, None, "de", ampel=ampel) == "freundlich"


def test_f001_friendly_overview_text_englisch():
    from output.renderers.comparison import _friendly_overview_text

    assert _friendly_overview_text("sunny_hours", 7, lang="en") == "fair"
    assert _friendly_overview_text("precip_sum", 12, lang="en") == "moderate"
    assert _friendly_overview_text("precip_sum", 12, lang="de") == "mäßig"


def test_f001_ausblick_zahl_text_schneefallgrenze_kein_wert():
    from output.metric_format import NO_VALUE, ausblick_zahl_text

    spalte = {"metric_id": "snowfall_limit", "unit": "m", "decimals": 0}
    assert ausblick_zahl_text(0.0, spalte) == NO_VALUE
    assert ausblick_zahl_text(-5.0, spalte) == NO_VALUE
    assert ausblick_zahl_text(1200.0, spalte) == "1200 m"
