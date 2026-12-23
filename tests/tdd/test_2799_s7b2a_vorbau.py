"""#2799 S7b2a: Vorbau Aktivierung Nullgrad-/Schneefallgrenze (Marker und
Waechter).

SPEC: docs/specs/modules/feat_2799_s7b2a_vorbau.md (AC-1 bis AC-10; AC-11 sind
die unveraenderten Golden- und Bestandssuiten).

- AC-1/AC-2: ``ampel_mit_bezug`` setzt den Marker ``bezug_m`` (auch bei 0),
  ohne Bezug nicht; Eingabe bleibt unveraendert.
- AC-3/AC-4: ``schwellen_aus_ampel`` liefert fuer ``AMPEL_RELATIV`` nur mit
  Marker Grenzen.
- AC-5..AC-9 (relative Texte, SMS-Helfer) sind mit #3926 entfallen.
- AC-10: Mail ueber den Renderer-Rueckfall ``render_html`` (ohne ``ampel``,
  loest intern ``resolve_ampel(dc)`` auf, also OHNE Bezug). Vorlage
  Skitouren: Nullgradgrenze relativ oben gelb 300 / orange 800 / rot 1500;
  roh als absolute Grenzen gelesen waere 2300 m rot. Mit Waechter bleibt die
  Spalte ``0°Line`` ungetoent und die Pille neutral und ohne Uhrzeit.

Import je Testfunktion, damit jede Funktion einzeln rot ist. Kein
``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import copy

import pytest
from freezegun import freeze_time

from tests.tdd.test_2799_s7a1_ampel_ableitung import JETZT_UTC, TZ, _segment, _trip_daten
from tests.tdd.test_2799_s7a2_ampel_aktivierung import _spalte

RELATIV = ("freezing_level", "snowfall_limit")
FZ_SPALTE = "0°Line"


def _alpen() -> dict:
    from app.ampel import resolve_ampel

    ampel = resolve_ampel({"ampel": {"template": "alpen-trekking"}})
    assert ampel["metrics"]["freezing_level"]["lower"] == {"red": -300, "orange": 0, "yellow": 300}
    return ampel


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

def test_ac3_rohe_ampel_liefert_fuer_relative_metriken_keine_grenzen():
    from app.ampel import schwellen_aus_ampel

    ampel = _alpen()
    for mid in RELATIV:
        assert schwellen_aus_ampel(ampel, mid) == {}, (
            f"{mid}: unbereinigte Ampel darf keine Grenzen liefern "
            f"(relative Offsets sind keine absoluten Grenzen): {schwellen_aus_ampel(ampel, mid)}")
    assert schwellen_aus_ampel(ampel, "temperature"), "andere Metriken behalten ihre Grenzen"


def test_ac4_bereinigte_ampel_liefert_absolute_grenzen():
    from app.ampel import ampel_mit_bezug, schwellen_aus_ampel

    ampel = ampel_mit_bezug(_alpen(), 2400)
    assert schwellen_aus_ampel(ampel, "freezing_level") == {
        "yellow_lt": 2700, "orange_lt": 2400, "red_lt": 2100}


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


def test_ac10_rueckfall_ohne_bezug_faerbt_nullgradgrenze_nicht():
    from tests.tdd.test_2799_s7a2_ampel_aktivierung import PILLE_STUFE, _pillen

    html = _rueckfall_html()
    stufen = {stufe for _t, stufe in _spalte(html, FZ_SPALTE).values()}
    assert stufen == {"ungetoent"}, (
        "0°Line 2300 m ueber den Rueckfall ohne Bezug muss ungefaerbt bleiben "
        f"(roh gelesen waere Skitouren rot): {_spalte(html, FZ_SPALTE)}")
    pillen = {t: PILLE_STUFE.get(bg) for t, bg in _pillen(html).items() if t.startswith("0°-Linie")}
    assert pillen == {"0°-Linie 2.300 m": "neutral"}, pillen
    assert "keine Höhe bekannt" not in html, "kein Hinweistext ohne Bezug"
