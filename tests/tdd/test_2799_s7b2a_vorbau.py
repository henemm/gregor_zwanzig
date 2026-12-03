"""#2799 S7b2a: Vorbau Aktivierung Nullgrad-/Schneefallgrenze (Marker, Waechter,
Formatierer, SMS-Helfer).

SPEC: docs/specs/modules/feat_2799_s7b2a_vorbau.md (AC-1 bis AC-10; AC-11 sind
die unveraenderten Golden- und Bestandssuiten).

- AC-1/AC-2: ``ampel_mit_bezug`` setzt den Marker ``bezug_m`` (auch bei 0),
  ohne Bezug nicht; Eingabe bleibt unveraendert.
- AC-3/AC-4: ``schwellen_aus_ampel`` liefert fuer ``AMPEL_RELATIV`` nur mit
  Marker Grenzen. ``AMPEL_LESER`` wird zur Laufzeit um beide Metriken
  erweitert (Simulation der Aktivierung S7b2f, ``monkeypatch.setattr`` auf die
  echte Konstante in ``app.ampel``, der einzigen Lesestelle).
- AC-5..AC-8: Formatierer ``fmt_bezug_wert``/``fmt_bezug_hinweis`` aus
  ``output.renderers.email.helpers`` gegen den echten i18n-Katalog (DE/EN),
  exakte Texte nach E2 der Gesamt-Spec.
- AC-9: SMS-Helfer ``bezug_rel_sms(wert_m, bezug_m)`` in ``app.ampel``:
  vorzeichenbehaftete ganze Meter relativ zum Bezug, ASCII-Minus, ``+0``.
- AC-10: Mail ueber den Renderer-Rueckfall ``render_html`` (ohne ``ampel``,
  loest intern ``resolve_ampel(dc)`` auf, also OHNE Bezug). Vorlage
  Skitouren: Nullgradgrenze relativ oben gelb 300 / orange 800 / rot 1500;
  roh als absolute Grenzen gelesen waere 2300 m rot. Mit Waechter bleibt die
  Spalte ``0°Line`` ungetoent und die Mail byte-gleich zum Lauf ohne Patch.

Import je Testfunktion, damit jede Funktion einzeln rot ist. Kein
``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import copy

import pytest
from freezegun import freeze_time

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import JETZT_UTC, TZ, _segment, _trip_daten
from tests.tdd.test_2799_s7a2_ampel_aktivierung import _spalte

RELATIV = ("freezing_level", "snowfall_limit")
FZ_SPALTE = "0°Line"
MINUS = "−"


def _alpen() -> dict:
    from app.ampel import resolve_ampel

    ampel = resolve_ampel({"ampel": {"template": "alpen-trekking"}})
    assert ampel["metrics"]["freezing_level"]["lower"] == {"red": -300, "orange": 0, "yellow": 300}
    return ampel


def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


# ---------------------------------------------------------------------------
# AC-1 / AC-2: Marker
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bezug", [2400, 0])
def test_ac1_marker_bezug_m_auch_bei_null_eingabe_unveraendert(bezug):
    from app.ampel import ampel_mit_bezug

    ampel = _alpen()
    vorher = copy.deepcopy(ampel)
    res = ampel_mit_bezug(ampel, bezug)

    assert "bezug_m" in res, f"Marker bezug_m fehlt bei Bezug {bezug}: {sorted(res)}"
    assert res["bezug_m"] == bezug and res["bezug_m"] is not None
    assert ampel == vorher, "Eingabe-Ampel wurde veraendert"
    assert "bezug_m" not in ampel, "Marker darf nicht in der Eingabe landen"


def test_ac2_ohne_bezug_kein_marker_relative_metriken_entfernt():
    from app.ampel import ampel_mit_bezug

    res = ampel_mit_bezug(_alpen(), None)
    assert "bezug_m" not in res, f"ohne Bezug kein Marker: {sorted(res)}"
    for mid in RELATIV:
        assert mid not in res["metrics"], mid


# ---------------------------------------------------------------------------
# AC-3 / AC-4: Waechter in schwellen_aus_ampel
# ---------------------------------------------------------------------------

def test_ac3_rohe_ampel_liefert_fuer_relative_metriken_keine_grenzen(monkeypatch):
    from app.ampel import schwellen_aus_ampel

    _aktiviert(monkeypatch)
    ampel = _alpen()
    for mid in RELATIV:
        assert schwellen_aus_ampel(ampel, mid) == {}, (
            f"{mid}: unbereinigte Ampel darf keine Grenzen liefern "
            f"(relative Offsets sind keine absoluten Grenzen): {schwellen_aus_ampel(ampel, mid)}")
    assert schwellen_aus_ampel(ampel, "temperature"), "andere Metriken behalten ihre Grenzen"


def test_ac4_bereinigte_ampel_liefert_absolute_grenzen(monkeypatch):
    from app.ampel import ampel_mit_bezug, schwellen_aus_ampel

    _aktiviert(monkeypatch)
    ampel = ampel_mit_bezug(_alpen(), 2400)
    assert schwellen_aus_ampel(ampel, "freezing_level") == {
        "yellow_lt": 2700, "orange_lt": 2400, "red_lt": 2100}


# ---------------------------------------------------------------------------
# AC-5 .. AC-8: Formatierer und Hinweis
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("wert, kontext, soll", [
    (2650, "etappe", "+250 m über höchster Stelle (2650 m)"),
    (2650, "ort", "+250 m über Ortshöhe (2650 m)"),
    (2280, "etappe", f"{MINUS}120 m unter höchster Stelle (2280 m)"),
    (2280, "ort", f"{MINUS}120 m unter Ortshöhe (2280 m)"),
])
def test_ac5_formatierer_deutsch(wert, kontext, soll):
    from output.renderers.email.helpers import fmt_bezug_wert

    ist = fmt_bezug_wert(wert, 2400, kontext=kontext, lang="de")
    assert ist == soll, f"{ist!r} statt {soll!r}"
    if wert < 2400:
        assert ist[0] == MINUS and "-" not in ist, f"Minus muss U+2212 sein: {ist!r}"


@pytest.mark.parametrize("wert, kontext, soll", [
    (2650, "etappe", "+250 m above highest point (2650 m)"),
    (2650, "ort", "+250 m above location elevation (2650 m)"),
    (2280, "etappe", f"{MINUS}120 m below highest point (2280 m)"),
    (2280, "ort", f"{MINUS}120 m below location elevation (2280 m)"),
])
def test_ac6_formatierer_englisch(wert, kontext, soll):
    from output.renderers.email.helpers import fmt_bezug_wert

    assert fmt_bezug_wert(wert, 2400, kontext=kontext, lang="en") == soll


def test_ac7_gleichstand_plus_null_und_rundung():
    from output.renderers.email.helpers import fmt_bezug_wert

    assert fmt_bezug_wert(2400, 2400, kontext="etappe", lang="de") == (
        "+0 m über höchster Stelle (2400 m)")
    assert fmt_bezug_wert(2649.6, 2400, kontext="etappe", lang="de") == (
        "+250 m über höchster Stelle (2650 m)")


@pytest.mark.parametrize("lang, soll", [
    ("de", "keine Höhe bekannt, nicht bewertet"),
    ("en", "no elevation known, not rated"),
])
def test_ac8_hinweis_ohne_hoehe(lang, soll):
    from output.renderers.email.helpers import fmt_bezug_hinweis

    assert fmt_bezug_hinweis(lang) == soll


# ---------------------------------------------------------------------------
# AC-9: SMS-Helfer
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("wert, soll", [(2650, "+250"), (2280, "-120"), (2400, "+0")])
def test_ac9_sms_helfer_ascii_vorzeichen(wert, soll):
    from app.ampel import bezug_rel_sms

    ist = bezug_rel_sms(wert, 2400)
    assert ist == soll, f"{ist!r} statt {soll!r}"
    assert MINUS not in ist


# ---------------------------------------------------------------------------
# AC-10: Renderer-Rueckfall mit unbereinigter Ampel bleibt neutral
# ---------------------------------------------------------------------------

def _rueckfall_html() -> str:
    """Mail ueber ``render_html`` (Rueckfall ohne ``ampel``: ``resolve_ampel(dc)``),
    Vorlage Skitouren, Nullgradgrenze 2300 m in jeder Stunde."""
    from app.ampel import resolve_ampel
    from app.loader import load_trip
    from output.renderers.email.html import render_html
    from output.renderers.trip_report import TripReportFormatter
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    trip = load_trip(copy.deepcopy(_trip_daten("skitouren")), user_id=frisches_profil())
    dc = trip.display_config
    fz = resolve_ampel(dc)["metrics"]["freezing_level"]
    assert fz["upper"] == {"yellow": 300, "orange": 800, "red": 1500}, f"Vorbedingung: {fz}"
    seg = _segment()
    tabellen = [TripReportFormatter()._extract_hourly_rows(seg, dc, ampel=resolve_ampel(dc))]
    with freeze_time(JETZT_UTC):
        return render_html(
            segments=[seg], seg_tables=tabellen, trip_name="S7b2a", report_type="evening",
            dc=dc, night_rows=[], changes=None, stage_name="E1", stage_stats=None,
            multi_day_trend=None, compact_summary=None, tz=TZ, friendly_keys=set(),
        )


def test_ac10_rueckfall_ohne_bezug_faerbt_nullgradgrenze_nicht(monkeypatch):
    ohne_patch = _rueckfall_html()
    _aktiviert(monkeypatch)
    mit_patch = _rueckfall_html()

    stufen = {stufe for _t, stufe in _spalte(mit_patch, FZ_SPALTE).values()}
    assert stufen == {"ungetoent"}, (
        "0°Line 2300 m ueber den Rueckfall ohne Bezug muss ungefaerbt bleiben "
        f"(roh gelesen waere Skitouren rot): {_spalte(mit_patch, FZ_SPALTE)}")
    # Byte-Gleichheit im gepatchten Fall abgeloest durch S7b2b Known Limitations
    # (#2799): ohne Bezug traegt die Pille den Hinweis (neutral), der Rest der
    # Mail bleibt byte-gleich.
    from tests.tdd.test_2799_s7a2_ampel_aktivierung import PILLE_STUFE, _pillen

    hinweis = "0°-Linie keine Höhe bekannt, nicht bewertet"
    original = [t for t in _pillen(ohne_patch) if t.startswith("0°-Linie")]
    assert len(original) == 1 and original[0] != hinweis, f"Vorbedingung: {_pillen(ohne_patch)}"
    pillen = _pillen(mit_patch)
    assert PILLE_STUFE.get(pillen.get(hinweis)) == "neutral", f"Hinweis-Pille neutral: {pillen}"
    assert mit_patch.count(hinweis) == 1 and original[0] not in mit_patch, pillen
    assert mit_patch.replace(hinweis, original[0]) == ohne_patch, (
        "Rueckfall-Mail muss ausser der Hinweis-Pille byte-gleich sein")
