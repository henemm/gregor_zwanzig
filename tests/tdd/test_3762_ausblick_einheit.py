"""TDD RED: #3762 -- 3-Tages-Ausblick schreibt °, °C und % ohne Leerzeichen.

SPEC: docs/specs/modules/fix_3762_ausblick_einheit_ohne_leerzeichen.md (AC-1 bis AC-7)

Kern-Schicht, deterministisch, ohne Netz, kein Mock. Es laufen die echten
Renderer:

* Trip (AC-1, AC-2): ``render_trip_mit_ausblick`` -- Loader, Kaskade,
  ``NotificationService`` und Renderer echt, einzige Naht ist der Transport
  (Mitschrift). Ausblick-Zeilen aus ``trip_report_scheduler.trend_zeile``.
* Orte (AC-3, AC-4): ``render_compare_telegram`` / ``render_compare_email``
  mit der deterministischen Vergleichs-Fixture (eingefrorene Uhr).

Das Soll steht von Hand (Wert + Einheit ohne Leerzeichen bei °, °C, %) bzw.
kommt aus ``format_value`` -- der Form, die die Orte-Uebersicht seit #3707
schon schreibt (Kanal-Paritaet, ADR-0095).

Ausblick-Spalten mit Einzelwert: Windrichtung (°), Taupunkt (°C),
Bewoelkung/Regenwahrscheinlichkeit (%), Wind (km/h), Niederschlag (mm).
Temperatur ist im Ausblick eine Spanne ohne Einheit ("15/15") und daher
hier nicht der Traeger fuer °C.
"""
from __future__ import annotations

import dataclasses
import re

import pytest

from app.metric_catalog import get_metric
from output.metric_format import format_value, round_text

LANGS = ["de", "en"]

#: Ausblick-Ueberschrift je Sprache (Mail und Telegram).
_AUSBLICK_KOPF = re.compile(r"3-Tages-Ausblick|3-day outlook")

#: Metriken, deren Ausblick-Zelle "Zahl + Einheit" ist, je Einheit.
EINHEIT_JE_METRIK = {
    "wind_direction": "°",
    "dewpoint": "°C",
    "cloud_total": "%",
    "rain_probability": "%",
    "wind": "km/h",
    "precipitation": "mm",
}
OHNE_LEERZEICHEN = {"°", "°C", "%"}


def _label(metric_id: str) -> str:
    return get_metric(metric_id).col_label


def _zellen(zeile: str, *, mit_doppelpunkt: bool) -> dict[str, str]:
    """``Kopf Wert  Kopf Wert`` (Mail) bzw. ``Kopf: Wert  Kopf: Wert``
    (Telegram) -> {Kopf: Wert}; nur Koepfe der Metriken oben."""
    trenner = ": " if mit_doppelpunkt else " "
    aus: dict[str, str] = {}
    for mid in EINHEIT_JE_METRIK:
        # Kopf steht am Zeilenanfang, nach dem Wochentag oder nach einer
        # Zellgrenze; der Wert reicht bis zur naechsten Zellgrenze (2+ Leerz.).
        m = re.search(
            rf"(?:^|[\s>]){re.escape(_label(mid))}{trenner}(.+?)(?= {{2,}}|$)", zeile)
        if m:
            aus[mid] = m.group(1).strip()
    return aus


def _ausblick_zeilen(text: str) -> list[str]:
    """Zeilen nach der Ausblick-Ueberschrift bis zur naechsten Leerzeile
    bzw. zum Ende des <pre>-Blocks."""
    m = _AUSBLICK_KOPF.search(text)
    assert m, f"Vorbedingung: Ausblick fehlt:\n{text}"
    rest = text[m.end():]
    for ende in ("</pre>", "\n\n"):
        if ende in rest:
            rest = rest[:rest.index(ende)]
    return [z for z in rest.splitlines() if z.strip()]


def _ausblick_werte(text: str, *, mit_doppelpunkt: bool) -> dict[str, str]:
    """{metric_id: Zellwert des ERSTEN Ausblick-Tages}."""
    aus: dict[str, str] = {}
    for zeile in _ausblick_zeilen(text):
        for mid, wert in _zellen(zeile, mit_doppelpunkt=mit_doppelpunkt).items():
            aus.setdefault(mid, wert)
    return aus


#: #3840 (gedrehter Telegram-Ausblick): Einheit im Zeilennamen, Wert ohne Einheit;
#: Windrichtung traegt keine Einheit im Namen und behaelt ``°`` am Wert.
TELEGRAM_EINHEIT = {"wind_direction": "", "dewpoint": "°", "cloud_total": "%",
                    "rain_probability": "%", "wind": "km/h", "precipitation": "mm"}
#: Einheit der Uebersichtsform (``format_value``), die im Telegram am Namen steht.
UEBERSICHT_EINHEIT = {"wind_direction": "", "dewpoint": "°C", "cloud_total": "%",
                      "rain_probability": "%"}


def _telegram_gedreht(text: str, lang: str) -> dict[str, str]:
    """#3840: {metric_id: Wert des ERSTEN Ausblick-Tages} aus der gedrehten
    Telegram-Tabelle; die Zeile muss ``Name Einheit`` heissen (Name aus dem
    Katalog, Einheit von Hand oben)."""
    from i18n import t
    from tests.helpers.ausblick_gedreht import ausblick_lesen

    ausblick = ausblick_lesen(text, t("telegram.kopf.ausblick", lang))
    aus: dict[str, str] = {}
    for mid, einheit in TELEGRAM_EINHEIT.items():
        name = t(f"telegram.ausblick_zeile.{mid}", lang)
        werte = ausblick.werte(f"{name} {einheit}" if einheit else name)
        if werte:
            aus[mid] = werte[0]
    return aus


def _soll_aus_zelle(metric_id: str, zelle: str) -> str:
    """Soll-Form (Orte-Uebersicht, ``format_value``) fuer die Zahl der Zelle."""
    zahl = re.match(r"-?\d+(?:\.\d+)?", zelle)
    assert zahl, f"Zelle {zelle!r} ({metric_id}) beginnt nicht mit einer Zahl"
    return format_value(metric_id, float(zahl.group(0)))


# ---------------------------------------------------------------------------
# Trip (AC-1, AC-2)
# ---------------------------------------------------------------------------

def _trip(monkeypatch, *, lang: str, email_format: str = "full") -> dict:
    from tests.tdd._einstellung_gleich_mail_trip_fixtures import (
        BASIS_KATALOG, mail_teile, render_trip_mit_ausblick, trip_json,
    )

    folge = list(BASIS_KATALOG) + ["rain_probability", "dewpoint"]
    data = trip_json(folge, report_config={
        "send_email": True, "send_telegram": True, "email_format": email_format,
    })
    mitschrift, _trip_obj, _uid = render_trip_mit_ausblick(monkeypatch, data, language=lang)
    html, plain = mail_teile(mitschrift)
    telegram = "\n".join(s["body"] for s in mitschrift.sendungen("telegram"))
    return {"html": html, "plain": plain, "telegram": telegram}


#: Hand-Soll des Trip-Ausblicks (Fixture: segment() -- WDir 250, Bewoelkung 70,
#: Regenwahrscheinlichkeit 60, Taupunkt 8, Wind 20 km/h, Regen 48.0 mm).
TRIP_SOLL = {
    "wind_direction": "250°", "cloud_total": "70%", "rain_probability": "60%",
    "dewpoint": "8°C", "wind": "20 km/h", "precipitation": "48.0 mm",
}


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_trip_nur_text_ausblick_grad_und_prozent_ohne_leerzeichen(monkeypatch, lang):
    """GIVEN Trip mit Ausblick (Windrichtung, Bewoelkung, Regenwahrsch., Taupunkt)
    WHEN die Trip-Mail (voll) gerendert wird THEN stehen im Nur-Text-Ausblick
    ``250°``, ``70%``, ``60%``, ``8°C`` -- ohne Leerzeichen vor der Einheit."""
    plain = _trip(monkeypatch, lang=lang)["plain"]
    werte = _ausblick_werte(plain, mit_doppelpunkt=False)
    for mid in ("wind_direction", "cloud_total", "rain_probability", "dewpoint"):
        assert werte.get(mid) == TRIP_SOLL[mid], (
            f"{lang}: Ausblick {_label(mid)} = {werte.get(mid)!r}, "
            f"Soll {TRIP_SOLL[mid]!r}\n" + "\n".join(_ausblick_zeilen(plain)))


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_trip_kompakt_ausblick_prozent_und_celsius_ohne_leerzeichen(monkeypatch, lang):
    """GIVEN derselbe Trip WHEN die Kompakt-Mail (ASCII, ° entfaellt) gerendert
    wird THEN ``70%``, ``60%``, ``8C`` und ``250`` -- kein Leerzeichen zwischen
    Zahl und Einheit (heute ``70 %``, ``8 C``)."""
    plain = _trip(monkeypatch, lang=lang, email_format="compact")["plain"]
    werte = _ausblick_werte(plain, mit_doppelpunkt=False)
    soll = {"wind_direction": "250", "cloud_total": "70%", "rain_probability": "60%",
            "dewpoint": "8C"}
    for mid, s in soll.items():
        assert werte.get(mid) == s, (
            f"{lang}: Kompakt-Ausblick {_label(mid)} = {werte.get(mid)!r}, Soll {s!r}\n"
            + "\n".join(_ausblick_zeilen(plain)))


def _html_ausblick_zellen(html: str) -> list[str]:
    """Zahl+Einheit-Zellen (°, °C, %) des HTML-Ausblicks (ab der Ueberschrift)."""
    m = _AUSBLICK_KOPF.search(html)
    assert m, "Vorbedingung: HTML-Ausblick fehlt"
    return re.findall(r">\s*(-?\d+(?:\.\d+)?\s?(?:°C|°|%))\s*<", html[m.end():])


@pytest.mark.parametrize("lang", LANGS)
def test_ac1_trip_html_ausblick_grad_und_prozent_ohne_leerzeichen(monkeypatch, lang):
    """GIVEN derselbe Trip WHEN die HTML-Trip-Mail gerendert wird THEN zeigen
    die Ausblick-Zellen ``250°``, ``70%``, ``60%``, ``8°C`` ohne Leerzeichen."""
    html = _trip(monkeypatch, lang=lang)["html"]
    zellen = _html_ausblick_zellen(html)
    for s in ("250°", "70%", "60%", "8°C"):
        assert s in zellen, f"{lang}: HTML-Ausblick ohne Zelle {s!r}: {zellen}"
    mit_leer = [z for z in zellen if " " in z]
    assert not mit_leer, f"{lang}: HTML-Ausblick mit Leerzeichen vor Einheit: {mit_leer}"


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_trip_telegram_ausblick_ohne_leerzeichen(monkeypatch, lang):
    """GIVEN derselbe Trip WHEN das Trip-Telegram mit Ausblick gerendert wird
    THEN (#3840, gedreht) ``Richtung 250°``, ``Wolken % 70``, ``Regen % 60``,
    ``Taupkt ° 8``: Einheit im Zeilennamen, Wert ohne Leerzeichen-Einheit."""
    tg = _trip(monkeypatch, lang=lang)["telegram"]
    werte = _telegram_gedreht(tg, lang)
    for mid in ("wind_direction", "cloud_total", "rain_probability", "dewpoint"):
        soll = TRIP_SOLL[mid].removesuffix(UEBERSICHT_EINHEIT[mid])
        assert werte.get(mid) == soll, (
            f"{lang}: Telegram-Ausblick {mid} = {werte.get(mid)!r}, Soll {soll!r}\n{tg}")


# ---------------------------------------------------------------------------
# Orte (AC-3, AC-4)
# ---------------------------------------------------------------------------

ORTE_AUSBLICK = list(EINHEIT_JE_METRIK)


def _orte_result(*, taupunkt: float | None = None):
    from tests.helpers.vergleichs_mail_fixture import build_result

    result = build_result(mit_fehlerort=False)
    if taupunkt is not None:
        for loc in result.locations:
            loc.outlook_hourly_data[:] = [
                dataclasses.replace(dp, dewpoint_c=taupunkt) for dp in loc.outlook_hourly_data
            ]
    return result


def _orte_telegram(lang: str, result=None) -> list[str]:
    from output.renderers.comparison import render_compare_telegram
    from tests.helpers.vergleichs_mail_fixture import (
        JETZT_UTC, KANAL_METRIKEN, PRESET_NAME, _preset, freeze_time,
    )

    with freeze_time(JETZT_UTC):
        nachrichten = render_compare_telegram(
            result or _orte_result(), enabled_metrics=KANAL_METRIKEN[:5],
            preset_name=PRESET_NAME, lang=lang, outlook_enabled=True, preset=_preset(),
            outlook_metrics=ORTE_AUSBLICK,
        )
    # Orte mit Ausblick-Daten (der dritte Ort der Fixture hat keine und zeigt
    # nur den Hinweis "nicht abrufbar").
    return [n for n in nachrichten
            if n.startswith("<b>📍 ") and _AUSBLICK_KOPF.search(n) and "<pre>" in n]


def _orte_mail(lang: str, result=None) -> tuple[str, str]:
    from app.profile import ActivityProfile
    from output.renderers.comparison import render_compare_email
    from tests.helpers.vergleichs_mail_fixture import (
        JETZT_UTC, PRESET_NAME, _hourly_keys, _preset, freeze_time,
    )

    with freeze_time(JETZT_UTC):
        return render_compare_email(
            result or _orte_result(), profile=ActivityProfile.WANDERN,
            enabled_metrics=None, hourly_metrics=_hourly_keys(), hourly_enabled=True,
            preset_name=PRESET_NAME, outlook_enabled=True, outlook_metrics=ORTE_AUSBLICK,
            preset=_preset(), lang=lang,
        )


@pytest.mark.parametrize("lang", LANGS)
def test_ac3_orte_telegram_ausblick_wie_uebersicht(lang):
    """GIVEN Ortsvergleich mit Ausblick (Windrichtung, Taupunkt, Bewoelkung,
    Regenwahrsch.) WHEN der Orte-Telegram-Steckbrief gerendert wird THEN hat
    jede Ausblick-Zelle die Form der Orte-Uebersicht (``format_value``): ``200°``,
    ``1°C``, ``69%`` -- heute ``200 °``, ``1 °C``, ``69 %``."""
    nachrichten = _orte_telegram(lang)
    assert len(nachrichten) == 2, "Vorbedingung: zwei Orte mit Ausblick"
    for n in nachrichten:
        # #3840: gedreht -- Wert + Einheit des Zeilennamens == Uebersichtsform.
        werte = _telegram_gedreht(n, lang)
        assert set(werte) == set(EINHEIT_JE_METRIK), (werte, n)
        for mid in ("wind_direction", "dewpoint", "cloud_total", "rain_probability"):
            ist = werte[mid] + UEBERSICHT_EINHEIT[mid]
            assert ist == _soll_aus_zelle(mid, ist), (
                f"{lang}: Telegram-Ausblick {mid} = {werte[mid]!r}, "
                f"Uebersichtsform {_soll_aus_zelle(mid, ist)!r}\n{n}")


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_orte_mail_html_ausblick_tabelle_ohne_leerzeichen(lang):
    """GIVEN derselbe Ortsvergleich WHEN die Orte-Mail gerendert wird THEN
    zeigt die Ausblick-Tabelle ``°``, ``°C``, ``%`` ohne Leerzeichen, wie die
    Vergleichstabelle (``format_value``-Form)."""
    from tests.helpers.einstellung_gleich_mail_orte import html_ausblick

    html, _plain = _orte_mail(lang)
    tabellen = html_ausblick(html, lang)
    assert len(tabellen) == 2, f"Vorbedingung: zwei Ausblick-Tabellen: {tabellen}"
    koepfe = {_label(m): m for m in EINHEIT_JE_METRIK}
    for ort, zellen in tabellen.items():
        gesehen = set()
        for kopf, zelle in zellen:
            mid = koepfe.get(kopf)
            if mid is None or EINHEIT_JE_METRIK[mid] not in OHNE_LEERZEICHEN:
                continue
            gesehen.add(mid)
            assert zelle == _soll_aus_zelle(mid, zelle), (
                f"{lang}/{ort}: HTML-Ausblick {kopf} = {zelle!r}, "
                f"Soll {_soll_aus_zelle(mid, zelle)!r}")
        assert gesehen == {"wind_direction", "dewpoint", "cloud_total", "rain_probability"}, (
            ort, zellen)


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_orte_mail_nur_text_ausblick_ohne_leerzeichen(lang):
    """GIVEN derselbe Ortsvergleich WHEN der Nur-Text-Teil der Orte-Mail
    gerendert wird THEN steht der Ausblick in der ``format_value``-Form."""
    _html, plain = _orte_mail(lang)
    werte = _ausblick_werte(plain, mit_doppelpunkt=False)
    for mid in ("wind_direction", "dewpoint", "cloud_total", "rain_probability"):
        assert mid in werte, (mid, _ausblick_zeilen(plain))
        assert werte[mid] == _soll_aus_zelle(mid, werte[mid]), (
            f"{lang}: Nur-Text-Ausblick {_label(mid)} = {werte[mid]!r}\n"
            + "\n".join(_ausblick_zeilen(plain)))


# ---------------------------------------------------------------------------
# AC-5: km/h, mm, km behalten ihr Leerzeichen
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", LANGS)
def test_ac5_orte_telegram_kmh_und_mm_mit_leerzeichen(lang):
    """GIVEN Ausblick mit Wind und Niederschlag WHEN Orte-Telegram THEN
    ``28 km/h`` und ``1.6 mm`` mit Leerzeichen -- #3840 gedreht: Zeilen
    ``Wind km/h``/``Regen mm`` (Einheit mit Leerzeichen im Namen), Werte 28/1.6."""
    werte = _telegram_gedreht(_orte_telegram(lang)[0], lang)
    assert werte["wind"] == "28", werte
    assert werte["precipitation"] == "1.6", werte


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_trip_nur_text_und_telegram_kmh_und_mm_mit_leerzeichen(monkeypatch, lang):
    """GIVEN Trip-Ausblick WHEN Nur-Text-Mail und Telegram THEN ``20 km/h``
    und ``48.0 mm`` mit Leerzeichen."""
    aus = _trip(monkeypatch, lang=lang)
    werte = _ausblick_werte(aus["plain"], mit_doppelpunkt=False)
    assert werte.get("wind") == "20 km/h", ("plain", werte)
    assert werte.get("precipitation") == "48.0 mm", ("plain", werte)
    # #3840: Telegram gedreht -- Einheit (mit Leerzeichen) im Zeilennamen.
    werte = _telegram_gedreht(aus["telegram"], lang)
    assert werte.get("wind") == "20", ("telegram", werte)
    assert werte.get("precipitation") == "48.0", ("telegram", werte)


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_orte_mail_html_kmh_und_mm_mit_leerzeichen(lang):
    from tests.helpers.einstellung_gleich_mail_orte import html_ausblick

    html, _plain = _orte_mail(lang)
    zellen = dict(html_ausblick(html, lang)["Innsbruck"])
    assert zellen[_label("wind")] == "28 km/h", zellen
    assert zellen[_label("precipitation")] == "1.6 mm", zellen


@pytest.mark.parametrize("lang", LANGS)
def test_ac5_ausblick_zelle_km_mit_leerzeichen(lang):
    """Keine Ausblick-Spalte traegt heute ``km`` (Sicht ist dort ``m``); die
    gemeinsame Ausblick-Zelle haelt die Einheit trotzdem mit Leerzeichen."""
    from output.renderers.compare_outlook_metric_ids import _outlook_text

    assert _outlook_text(12.0, {"decimals": 0, "unit": "km"}, lang=lang) == "12 km"
    assert _outlook_text(15.0, {"decimals": 0, "unit": "km/h"}, lang=lang) == "15 km/h"
    assert _outlook_text(2.0, {"decimals": 0, "unit": "mm"}, lang=lang) == "2 mm"


# ---------------------------------------------------------------------------
# AC-6: kein "-0" im Ausblick
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", LANGS)
def test_ac6_orte_telegram_taupunkt_knapp_unter_null(lang):
    """GIVEN Taupunkt -0.3 an allen Ausblick-Punkten WHEN Orte-Telegram THEN
    ``Dew: 0°C`` und nirgends ``-0`` (#3840 gedreht: ``Taupkt ° 0``)."""
    for n in _orte_telegram(lang, _orte_result(taupunkt=-0.3)):
        block = "\n".join(_ausblick_zeilen(n))
        assert "-0" not in block, block
        assert _telegram_gedreht(n, lang)["dewpoint"] == "0", block


@pytest.mark.parametrize("lang", LANGS)
def test_ac6_orte_mail_taupunkt_knapp_unter_null(lang):
    """GIVEN Taupunkt -0.3 WHEN Orte-Mail THEN HTML-Ausblick ``0°C``, kein ``-0``."""
    from tests.helpers.einstellung_gleich_mail_orte import html_ausblick

    html, plain = _orte_mail(lang, _orte_result(taupunkt=-0.3))
    assert "-0" not in "\n".join(_ausblick_zeilen(plain))
    for ort, zellen in html_ausblick(html, lang).items():
        zelle = dict(zellen)[_label("dewpoint")]
        assert "-0" not in zelle, (ort, zelle)
        assert zelle == "0°C", (ort, zelle)


# ---------------------------------------------------------------------------
# AC-7: eine Regel (mit_einheit), drei Stellen liefern denselben Text
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, einheit, soll", [
    ("250", "°", "250°"),
    ("4", "°C", "4°C"),
    ("60", "%", "60%"),
    ("15", "km/h", "15 km/h"),
    ("2.0", "mm", "2.0 mm"),
    ("12", "km", "12 km"),
    ("5", "", "5"),
])
def test_ac7_mit_einheit_regel(text, einheit, soll):
    """GIVEN der oeffentliche Helfer ``metric_format.mit_einheit`` WHEN Zahl und
    Einheit zusammengesetzt werden THEN ohne Leerzeichen genau bei °, °C, %."""
    from output.metric_format import mit_einheit

    assert mit_einheit(text, einheit) == soll


#: (metric_id, Rohwert) je Einheit; Sicht wird von format_value m -> km umgerechnet.
_AC7_FAELLE = [
    ("wind_direction", 250.0, "°"),
    ("dewpoint", 4.0, "°C"),
    ("cloud_total", 60.0, "%"),
    ("wind", 15.0, "km/h"),
    ("precipitation", 2.0, "mm"),
    ("visibility", 12000.0, "km"),
]


def _anzeige(metric_id: str, roh: float) -> tuple[float, int, str]:
    """(angezeigter Wert, Dezimalen, Anzeige-Einheit) laut Katalog."""
    m = get_metric(metric_id)
    einheit = m.display_unit or m.unit
    wert = roh / 1000.0 if (m.unit, einheit) == ("m", "km") else roh
    return wert, m.decimals or 0, einheit


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("metric_id, roh, einheit", _AC7_FAELLE)
def test_ac7_drei_stellen_gleicher_text(metric_id, roh, einheit, lang):
    """GIVEN ein Wert je Einheit (°, °C, %, km/h, mm, km) WHEN Uebersicht
    (``format_value``), Vergleichstabelle (``compare_html._fmt_metric``) und
    Ausblick-Zelle (``_outlook_text``) ihn schreiben THEN derselbe Text, und
    genau der, den ``mit_einheit`` liefert (Regel an einer Stelle)."""
    from output.renderers.compare_outlook_metric_ids import _outlook_text
    from output.renderers.email.compare_html import _fmt_metric

    wert, dez, anzeige_einheit = _anzeige(metric_id, roh)
    assert anzeige_einheit == einheit, "Vorbedingung: Katalog-Einheit"
    uebersicht = format_value(metric_id, roh)
    vergleich = _fmt_metric(wert, dez, einheit)
    ausblick = _outlook_text(wert, {"decimals": dez, "unit": einheit}, lang=lang)
    assert vergleich == uebersicht, (vergleich, uebersicht)
    assert ausblick == uebersicht, (
        f"Ausblick {ausblick!r} != Uebersicht {uebersicht!r} ({metric_id}, {einheit!r})")

    from output.metric_format import mit_einheit

    assert mit_einheit(round_text(wert, dez), einheit) == uebersicht
