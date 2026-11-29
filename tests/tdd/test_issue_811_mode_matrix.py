"""Issue #811 AC-1 — Modus-Matrix-Vertragstest gegen die ECHT gerenderte Briefing-Mail.

Erzwingungs-Infrastruktur (kein Inhalts-Fix). Parametrisiert ueber
  format ∈ {full, compact} × modus ∈ {Einfach, Roh} × variante ∈ {briefing, alert}.
Pro Fall wird die Mail ECHT ueber render_email(...) gerendert (mock-frei).

Issue #814 (v2.0): Metrik-spezifische RED-Tests fuer den vollstaendigen Vertrag.
  - AC-1 RED: Einfach+full → wind/gust/precip/pop-Zellen sind Ampel-Emoji (heute: Zahl)
  - AC-4 RED: CAPE Plain-Einfach = Zahl (heute: Emoji). CAPE Roh-HTML = nackte Zahl ohne Span.
  - AC-5 RED: Sicht = km-Zahl (heute: englisches Wort good/fair/poor/fog)
  - AC-6 RED: Gewitter Roh = deutsches Wort ohne Blitzsymbol (heute: Blitzsymbol)
  - AC-8 RED: Roh-HTML hat KEIN inline background:/color:-Style (heute: CAPE Span)
  - AC-2/AC-3/AC-10: GREEN-Sicherungen

KEINE Mocks/patch/MagicMock — echte render_email-Aufrufe.

Test-Manifest: docs/specs/tests/issue_814_ampel_einfach_roh_tests.md
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

# Issue #1222: Kreis-Emojis wurden durch gestylte CSS-Dots ersetzt. Der
# Emoji-Satz bleibt als Regress-Set fuer Abwesenheits-Checks erhalten.
_AMPEL_EMOJIS = ("🟢", "🟡", "🟠", "🔴")

# Volle aktivierte Metrik-Liste, damit jede fmt_val-Verzweigung greift.
_ENABLED = {
    "temperature", "wind", "gust", "precipitation",
    # Issue #1585: "cape" entfaellt -- zentral nicht mehr waehlbar, erzeugt
    # keine Spalte mehr (s. test_cape_has_no_column_in_any_mode).
    "rain_probability", "cloud_total", "sunshine",
    "visibility",
}


def _make_dp():
    """Werte oberhalb der Gelb-Schwellen, damit Ampel-Verzweigungen greifen."""
    from app.models import ForecastDataPoint, ThunderLevel
    return ForecastDataPoint(
        ts=datetime(2026, 7, 11, 10, 0, tzinfo=timezone.utc),
        t2m_c=22.0, wind10m_kmh=55.0, gust_kmh=85.0, precip_1h_mm=8.0,
        pop_pct=80, cloud_total_pct=85, thunder_level=ThunderLevel.MED,
        wind_chill_c=20.0, cape_jkg=1500.0,
        visibility_m=15000.0,
    )


def _make_dc(*, raw: bool, enabled: set[str] | None = None):
    """Roh (raw) vs. Einfach (friendly default je Metrik)."""
    from app.metric_catalog import build_default_display_config
    dc = build_default_display_config()
    active = enabled if enabled is not None else _ENABLED
    for mc in dc.metrics:
        mc.enabled = mc.metric_id in active
        if raw:
            mc.format_mode = "raw"
            mc.use_friendly_format = False
        else:
            mc.format_mode = None
            mc.use_friendly_format = True
    return dc


def _make_seg_data(dp=None):
    from app.models import (
        ForecastMeta, GPXPoint, NormalizedTimeseries, Provider,
        SegmentWeatherData, SegmentWeatherSummary, ThunderLevel, TripSegment,
    )
    if dp is None:
        dp = _make_dp()
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=42.20, lon=9.05, elevation_m=400.0),
        end_point=GPXPoint(lat=42.25, lon=9.09, elevation_m=1200.0),
        start_time=datetime(2026, 7, 11, 8, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc),
        duration_hours=4.0, distance_km=8.0, ascent_m=800.0, descent_m=0.0,
    )
    meta = ForecastMeta(
        provider=Provider.OPENMETEO, model="arome_france",
        run=datetime(2026, 7, 11, 0, 0, tzinfo=timezone.utc),
        grid_res_km=1.3, interp="point_grid",
    )
    ts = NormalizedTimeseries(meta=meta, data=[dp])
    agg = SegmentWeatherSummary(
        temp_min_c=14.0, temp_max_c=24.0, temp_avg_c=19.0,
        wind_max_kmh=55.0, gust_max_kmh=85.0, precip_sum_mm=8.0,
        cloud_avg_pct=85, humidity_avg_pct=55,
        thunder_level_max=ThunderLevel.MED, wind_chill_min_c=20.0,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=ts, aggregated=agg,
        fetched_at=datetime.now(timezone.utc), provider="openmeteo",
    )


def _make_changes():
    """Alert-Variante: echte WeatherChange-Objekte (Wetteraenderung)."""
    from app.models import ChangeSeverity, WeatherChange
    return [
        WeatherChange(
            metric="wind_max_kmh", old_value=20.0, new_value=55.0, delta=35.0,
            threshold=10.0, severity=ChangeSeverity.MAJOR, direction="increase",
        ),
    ]


def _render(*, email_format: str, raw: bool, alert: bool,
            enabled: set[str] | None = None, dp=None):
    """ECHTER render_email-Aufruf → (html, plain)."""
    from src.output.renderers.email import render_email
    from src.output.renderers.email.helpers import dp_to_row
    from src.output.tokens.dto import TokenLine

    if dp is None:
        dp = _make_dp()
    dc = _make_dc(raw=raw, enabled=enabled)
    row = dp_to_row(dp, dc, tz=ZoneInfo("Europe/Berlin"))
    tl = TokenLine(
        trip_name="Matrix-Test", report_type="evening", stage_name="Etappe 1",
    )
    return render_email(
        tl, segments=[_make_seg_data(dp=dp)], seg_tables=[[row]],
        display_config=dc, tz=ZoneInfo("Europe/Berlin"), friendly_keys=set(),
        email_format=email_format, changes=(_make_changes() if alert else None),
    )


def _render_one_metric(metric_id: str, *, raw: bool, alert: bool = False, dp=None):
    """Rendert GENAU eine Zielmetrik + temperature als Anker. Gibt (html, plain) zurueck."""
    return _render(
        email_format="full", raw=raw, alert=alert,
        enabled={"temperature", metric_id},
        dp=dp,
    )


def _data_cells(html: str) -> list[str]:
    """Daten-Zellen der Stundentabelle (class="resp")."""
    m = re.search(r'<table[^>]*data-table="resp"[^>]*>.*?</table>', html, re.S)
    if not m:
        return []
    return re.findall(r'<td[^>]*data-label="[^"]*"[^>]*>(.*?)</td>', m.group(0), re.S)


def _has_ampel(text: str) -> bool:
    """Issue #1222: 'hat Ampel' heisst jetzt CSS-Dot (border-radius:50%),
    kein Kreis-Emoji mehr. Emoji-Check bleibt als Regress-Absicherung."""
    return "border-radius:50%" in text or any(e in text for e in _AMPEL_EMOJIS)


# ---------------------------------------------------------------------------
# AC-2 GREEN-Sicherung: Roh+full → Metrik-Zelle ist KEINE Ampel
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("alert", [False, True], ids=["briefing", "alert"])
@pytest.mark.parametrize("metric_id", [
    "wind", "gust", "precipitation", "rain_probability",
], ids=["wind", "gust", "precip", "pop"])
def test_raw_full_html_metric_no_ampel(metric_id, alert):
    """AC-2 GREEN-Sicherung: Roh+full → keine Ampel in der Metrik-Zelle.

    Sichert den korrekten Roh-Pfad ab. Muss sowohl heute als auch nach
    dem Fix gruen sein.
    """
    html, _plain = _render_one_metric(metric_id, raw=True, alert=alert)
    cells = _data_cells(html)
    assert cells, f"Stundentabelle muss Zellen haben fuer {metric_id}"
    ampel_cells = [c for c in cells if _has_ampel(c)]
    assert not ampel_cells, (
        f"AC-2: Roh+full darf KEINE Ampel-Emoji zeigen fuer {metric_id}. "
        f"Gefunden: {ampel_cells!r}"
    )


# ---------------------------------------------------------------------------
# AC-3 GREEN-Sicherung: Plain numerisch in beiden Modi
# ---------------------------------------------------------------------------

def _plain_table_rows(plain: str) -> list[str]:
    """Extrahiert die Daten-Zeilen der Stundentabelle aus dem Plain-Text.

    Die Tabelle beginnt nach der '-----'-Trennzeile. Wir suchen die Zeilen
    die mit einer Uhrzeit (Zahl) beginnen (z.B. '  12     22.0   55   ').
    """
    lines = plain.splitlines()
    in_table = False
    data_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("-----"):
            in_table = True
            continue
        if in_table:
            if not stripped:
                in_table = False
                continue
            # Nur echte Stundentabellen-Zeilen (beginnen mit einer Uhrzeit/Zahl,
            # s. Docstring). Footer-/Meta-Zeilen (Generated:/Data:/Herkunfts-
            # Fußzeile #1241) beginnen nie mit einer Ziffer und bleiben außen vor.
            if stripped[0].isdigit():
                data_lines.append(stripped)
    return data_lines


@pytest.mark.parametrize("raw", [False, True], ids=["einfach", "roh"])
@pytest.mark.parametrize("metric_id", [
    "wind", "gust", "precipitation", "rain_probability",
], ids=["wind", "gust", "precip", "pop"])
def test_plain_numeric_in_both_modes(metric_id, raw):
    """AC-3 GREEN-Sicherung: Stundentabelle im Plain-Teil ist in beiden Modi ASCII ohne Ampel-Emoji.

    Prueft nur die Daten-Zeilen der Stundentabelle, nicht den gesamten Plain-Text
    (Header/Summary-Abschnitt kann legitim non-ASCII enthalten, z.B. Metriken-Ueberblick).
    """
    _html, plain = _render_one_metric(metric_id, raw=raw)
    table_rows = _plain_table_rows(plain)
    assert table_rows, (
        f"AC-3: Plain muss Stundentabellen-Zeilen haben fuer {metric_id}: {plain[:300]!r}"
    )
    for row in table_rows:
        assert row.isascii(), (
            f"AC-3: Plain Stundentabellen-Zeile muss ASCII sein fuer {metric_id}: {row!r}"
        )
        assert not _has_ampel(row), (
            f"AC-3: Plain Stundentabellen-Zeile darf kein Ampel-Emoji enthalten "
            f"fuer {metric_id}: {row!r}"
        )


# ---------------------------------------------------------------------------
# AC-1 RED: Einfach+full → Metrik-Zelle ist Ampel-Emoji (heute: Zahl → FAIL)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("alert", [False, True], ids=["briefing", "alert"])
@pytest.mark.parametrize("metric_id", [
    "wind", "gust", "precipitation", "rain_probability",
], ids=["wind", "gust", "precip", "pop"])
def test_einfach_full_html_metric_has_ampel(metric_id, alert):
    """AC-1 RED: Einfach+full → Metrik-Zelle zeigt Ampel-Emoji in HTML.

    Schlaegt HEUTE fehl: build_format_modes() gibt 'raw' fuer wind/gust/precip/pop
    auch wenn use_friendly_format=True gesetzt ist (catalog.default_format_mode='raw').
    """
    html, _plain = _render_one_metric(metric_id, raw=False, alert=alert)
    cells = _data_cells(html)
    assert cells, f"AC-1: Stundentabelle muss Zellen haben fuer {metric_id}"
    ampel_cells = [c for c in cells if _has_ampel(c)]
    assert ampel_cells, (
        f"AC-1 RED: Einfach+full muss Ampel-Emoji zeigen fuer {metric_id}. "
        f"Daten-Zellen: {cells!r}. "
        f"(Bug: use_friendly_format=True → build_format_modes gibt 'raw' → keine Ampel)"
    )


# ---------------------------------------------------------------------------
# AC-4: CAPE harmonisiert
# ---------------------------------------------------------------------------

def test_cape_has_no_column_in_any_mode():
    """Issue #1585 (ersetzt die drei frueheren AC-4-CAPE-Tests): CAPE ist
    zentral nicht mehr waehlbar und bekommt in der Trip-Stundentabelle in
    KEINEM Modus eine Spalte -- weder Einfach noch Roh.

    Die drei Vorgaenger (`..._plain_einfach_is_number_not_emoji`,
    `..._roh_html_no_yellow_span`, `..._einfach_html_has_ampel`) bewachten die
    Darstellungsform dieser Spalte. Zwei davon waeren nach #1585 mangels
    CAPE-Zelle GRUEN geblieben, ohne noch irgendetwas zu pruefen -- deshalb
    ersetzt EIN Test, der die Abwesenheit direkt zusichert, alle drei."""
    for raw in (False, True):
        html, plain = _render_one_metric("cape", raw=raw)
        assert "CAPE" not in html, (
            f"CAPE-Spalte erscheint weiterhin im HTML (raw={raw})"
        )
        assert "CAPE" not in plain, (
            f"CAPE-Spalte erscheint weiterhin im Klartext (raw={raw})"
        )


# ---------------------------------------------------------------------------
# AC-5 RED: Sicht = km-Zahl, KEIN englisches Wort
# ---------------------------------------------------------------------------

_VISIBILITY_ENGLISH_WORDS = ("good", "fair", "poor", "fog")


def _contains_visibility_english(text: str) -> bool:
    return any(w in text.lower() for w in _VISIBILITY_ENGLISH_WORDS)


@pytest.mark.parametrize("raw", [False, True], ids=["einfach", "roh"])
def test_visibility_numeric_km_no_english_word(raw):
    """AC-5 RED: Sicht zeigt km-Zahl, kein englisches Wort good/fair/poor/fog.

    Heute (Einfach): fmt_val gibt 'good'/'fair'/'poor'/'fog' (FAIL).
    """
    html, plain = _render_one_metric("visibility", raw=raw)
    cells = _data_cells(html)
    for cell in cells:
        assert not _contains_visibility_english(cell), (
            f"AC-5 RED: Sicht-Zelle darf kein englisches Wort enthalten "
            f"({'Einfach' if not raw else 'Roh'}). Zelle: {cell!r}"
        )
    assert not _contains_visibility_english(plain), (
        f"AC-5 RED: Sicht Plain-Teil darf kein englisches Wort enthalten "
        f"({'Einfach' if not raw else 'Roh'}). plain={plain[:300]!r}"
    )


def test_visibility_roh_html_no_inline_style():
    """AC-5/AC-8: Sicht Roh-HTML trägt keine ALTE fmt_val-Ampel (#fff3e0) und keinen
    Text-Farb-Span.

    fix-911-visual-table AC-2 (PO-Entscheidung): Die #911-Severity-Zell-Tönung
    (`<span style="display:block;background:#fbeeb8|#fad6b8|#f6c5bf;...">`) ist erlaubt
    — Schweregrad-Hintergrund gilt in BEIDEN Modi (visibility_m=200 → 0.2 km → danger).
    Verboten bleibt jeder Text-`color:`-Span und jedes andere `background:`.
    """
    from app.models import ForecastDataPoint, ThunderLevel

    dp_low_vis = ForecastDataPoint(
        ts=datetime(2026, 7, 11, 10, 0, tzinfo=timezone.utc),
        t2m_c=15.0, wind10m_kmh=5.0, gust_kmh=10.0, precip_1h_mm=0.0,
        pop_pct=10, cloud_total_pct=30, thunder_level=ThunderLevel.NONE,
        wind_chill_c=13.0, visibility_m=200.0,
    )
    html, _plain = _render_one_metric("visibility", raw=True, dp=dp_low_vis)
    cells = _data_cells(html)

    def _strip_severity_wrapper(cell: str) -> str:
        return re.sub(
            r'<span style="display:block;background:#[0-9a-fA-F]{6};'
            r'margin:-6px -6px;padding:6px 6px;">|</span>',
            "", cell,
        )

    for cell in cells:
        stripped = _strip_severity_wrapper(cell)
        assert "color:" not in stripped, (
            f"Sicht Roh-HTML darf KEINEN Text-Farb-Span haben. Zelle: {cell!r}"
        )
        assert "background" not in stripped, (
            f"Sicht Roh-HTML darf ausser der #911-Severity-Tönung KEIN background: "
            f"haben (alte fmt_val-Ampel #fff3e0). Zelle: {cell!r}"
        )


# ---------------------------------------------------------------------------
# AC-6: Gewitter ist seit Issue #1491 eine reguläre Ampel-Spalte —
# Einfach = Ampel-Kreis (CSS-Dot), Roh = deutsches Wort. Blitzsymbole (⚡)
# und 'mögl.' sind vollständig entfallen (Spec fix_1491_gewitter_ampelkreis).
# ---------------------------------------------------------------------------

def _render_thunder_full(*, raw: bool, thunder_level):
    """Rendert thunder+temperature, gibt (html, plain) zurueck."""
    from app.models import ForecastDataPoint

    dp = ForecastDataPoint(
        ts=datetime(2026, 7, 11, 10, 0, tzinfo=timezone.utc),
        t2m_c=20.0, wind10m_kmh=10.0, gust_kmh=20.0, precip_1h_mm=0.5,
        pop_pct=20, cloud_total_pct=50, thunder_level=thunder_level,
        wind_chill_c=18.0,
    )
    return _render_one_metric("thunder", raw=raw, dp=dp)


def test_thunder_einfach_med_has_orange_ampel_dot():
    """Issue #1491: Gewitter Einfach MED zeigt den orangen Ampel-Kreis, kein Blitzsymbol.

    Fix #1801 S2: Punktfarbe orange #c2410c -> #d4530a (groesserer Abstand
    zu rot).
    """
    from app.models import ThunderLevel
    html, _plain = _render_thunder_full(raw=False, thunder_level=ThunderLevel.MED)
    cells = _data_cells(html)
    ampel_cells = [c for c in cells if "border-radius:50%" in c and "#d4530a" in c]
    assert ampel_cells, (
        f"Issue #1491: Einfach MED muss den orangen Ampel-Kreis zeigen. "
        f"Daten-Zellen: {cells!r}"
    )
    assert "⚡" not in html and "mögl" not in html, (
        f"Issue #1491: kein Blitzsymbol/'mögl.' mehr erlaubt. HTML: {html!r}"
    )


def test_thunder_einfach_high_has_red_ampel_dot():
    """Issue #1491: Gewitter Einfach HIGH zeigt den roten Ampel-Kreis, kein Blitzsymbol.

    Fix #1801 S2: Punktfarbe rot #b91c1c -> #a8104a (Karminrot, groesserer
    Abstand zu orange).
    """
    from app.models import ThunderLevel
    html, _plain = _render_thunder_full(raw=False, thunder_level=ThunderLevel.HIGH)
    cells = _data_cells(html)
    ampel_cells = [c for c in cells if "border-radius:50%" in c and "#a8104a" in c]
    assert ampel_cells, (
        f"Issue #1491: Einfach HIGH muss den roten Ampel-Kreis zeigen. "
        f"Daten-Zellen: {cells!r}"
    )
    assert "⚡⚡" not in html and "mögl" not in html, (
        f"Issue #1491: kein doppeltes Blitzsymbol/'mögl.' mehr erlaubt. HTML: {html!r}"
    )


def test_thunder_roh_med_german_word_no_lightning():
    """Issue #1491: Gewitter Roh MED zeigt das deutsche Wort 'mittel', kein Blitzsymbol."""
    from app.models import ThunderLevel
    html, plain = _render_thunder_full(raw=True, thunder_level=ThunderLevel.MED)
    cells = _data_cells(html)
    lightning_cells = [c for c in cells if "⚡" in c]
    assert not lightning_cells, (
        f"Gewitter Roh MED darf kein Blitzsymbol zeigen. Gefunden: {lightning_cells!r}"
    )
    full_text = html + plain
    assert "mittel" in full_text, (
        f"Issue #1491: Gewitter Roh MED muss das Wort 'mittel' enthalten. "
        f"HTML-Zellen: {cells!r}"
    )


def test_thunder_roh_high_german_word_no_lightning():
    """Issue #1491: Gewitter Roh HIGH zeigt das deutsche Wort 'hoch', kein Blitzsymbol."""
    from app.models import ThunderLevel
    html, plain = _render_thunder_full(raw=True, thunder_level=ThunderLevel.HIGH)
    cells = _data_cells(html)
    lightning_cells = [c for c in cells if "⚡" in c]
    assert not lightning_cells, (
        f"Gewitter Roh HIGH darf kein Blitzsymbol zeigen. Gefunden: {lightning_cells!r}"
    )
    full_text = html + plain
    assert "hoch" in full_text, (
        f"Issue #1491: Gewitter Roh HIGH muss das Wort 'hoch' enthalten. "
        f"HTML-Zellen: {cells!r}"
    )


def test_thunder_roh_none_german_word_kein():
    """AC-6 F001: Gewitter Roh NONE = 'kein' (deutsches Wort), nicht '–'.

    Adversary-Finding F001: NONE fiel auf den abschliessenden 'return "-"' und
    lieferte '–' statt 'kein' — Roh-Wort-Vertrag fuer NONE war unvollstaendig.
    Einfach-NONE bleibt '–' (kein Symbol, kein Wort in Datenzellen).
    """
    from app.models import ThunderLevel
    html_roh, plain_roh = _render_thunder_full(raw=True, thunder_level=ThunderLevel.NONE)
    # Prüfe Datenzellen + Plain (Pills "kein Gewitter" sind OK, kommen nicht aus fmt_val).
    cells_roh = _data_cells(html_roh)
    thunder_cells_roh = [c for c in cells_roh if "kein" in c or "mögl" in c or "hoch" in c or "–" in c]
    assert any("kein" in c for c in thunder_cells_roh), (
        f"AC-6 F001: Thunder-Datenzelle Roh NONE muss 'kein' enthalten. "
        f"Thunder-Zellen: {thunder_cells_roh!r}, alle Zellen: {cells_roh!r}"
    )
    assert "kein" in plain_roh, (
        f"AC-6 F001: Plain Roh NONE muss 'kein' enthalten, war: {plain_roh!r}"
    )

    # Einfach-NONE: Datenzellen zeigen '–', kein Blitzsymbol.
    html_ein, plain_ein = _render_thunder_full(raw=False, thunder_level=ThunderLevel.NONE)
    cells_ein = _data_cells(html_ein)
    assert "⚡" not in html_ein, (
        "AC-6: Einfach NONE darf kein Blitzsymbol zeigen"
    )
    assert not any("kein" in c for c in cells_ein), (
        f"AC-6: Einfach NONE Datenzellen duerfen 'kein' nicht enthalten "
        f"(nur Pills duerfen 'kein Gewitter' zeigen). Zellen: {cells_ein!r}"
    )


# ---------------------------------------------------------------------------
# AC-8 RED: Roh-HTML hat in keiner Daten-Zelle inline background:/color:-Style
# ---------------------------------------------------------------------------

def test_raw_full_html_no_inline_style_any_metric():
    """AC-8: Roh-HTML enthaelt in keiner Daten-Zelle einen inline Text-Farb-Span (color:).

    Der Wert selbst (aus fmt_val) darf im Roh-Modus keine Farb-/Ampel-Markierung
    tragen (z.B. CAPE-Gelb-Span).

    fix-911-table-jsx AC-2 (PO-Entscheidung): Die SEVERITY-Zell-Tönung des #911-
    Renderers (`<span style="display:block;background:#fbeeb8|#fad6b8|#f6c5bf;...">`)
    ist erlaubt — sie ist ein Schweregrad-Hintergrund, KEINE Ampel/Text-Farbe und
    gilt in beiden Modi. Verboten bleibt jeder Text-`color:`-Span sowie ein
    `background:` das NICHT der #911-Severity-Wrapper ist.
    """
    html, _plain = _render(email_format="full", raw=True, alert=False)
    cells = _data_cells(html)
    assert cells, "Roh+full muss Daten-Zellen haben"

    def _strip_severity_wrapper(cell: str) -> str:
        # #911-Severity-Tönung herausfiltern: nur den display:block-background-Wrapper.
        return re.sub(
            r'<span style="display:block;background:#[0-9a-fA-F]{6};'
            r'margin:-6px -6px;padding:6px 6px;">|</span>',
            "", cell,
        )

    color_cells = [c for c in cells if "color:" in c]
    other_bg_cells = [
        c for c in cells
        if "background" in _strip_severity_wrapper(c)
    ]
    assert not color_cells, (
        f"AC-8: Roh-HTML darf KEINEN Text-Farb-Span (color:) haben. "
        f"Gefunden: {color_cells!r}"
    )
    assert not other_bg_cells, (
        f"AC-8: Roh-HTML darf ausser der #911-Severity-Toenung KEIN background: haben. "
        f"Gefunden: {other_bg_cells!r}"
    )


# ---------------------------------------------------------------------------
# AC-10: compact (beide Modi) — reines ASCII, kein Emoji, keine Stundentabelle
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw", [True, False], ids=["roh", "einfach"])
@pytest.mark.parametrize("alert", [False, True], ids=["briefing", "alert"])
def test_compact_ascii_no_emoji_no_hourly_table(raw, alert):
    """compact: nur Text, reines ASCII, kein Emoji, keine Stundentabelle."""
    html, plain = _render(email_format="compact", raw=raw, alert=alert)
    assert html == "", "compact darf keinen HTML-Body erzeugen"
    assert plain.isascii(), f"compact muss reines ASCII sein: {plain!r}"
    assert not _has_ampel(plain), "compact darf KEIN Ampel-Emoji enthalten"
    assert "<table" not in plain, "compact darf KEINE Stundentabelle enthalten"
    hour_rows = re.findall(r"^\s*\d{2}:00\b", plain, re.M)
    assert len(hour_rows) < 2, f"compact darf keine Stundentabelle sein: {hour_rows!r}"


# ---------------------------------------------------------------------------
# Issue #833 AC-2 — Roh/Einfach-Vertrag im Mobile-Viewport (.mobile-compact)
# ---------------------------------------------------------------------------
# `_data_cells` prueft nur die Desktop-Tabelle (class="resp"). Der Mobile-Block
# (.mobile-compact: <pre> im Roh, resp-Tabelle im Einfach) blieb ungeprueft —
# genau die Luecke, durch die #831 (Einfach mobil folgenlos) rutschte. Diese
# Tests erzwingen die Vertragspruefung in BEIDEN Aufloesungen.
# In der RED-Phase fehlt `_data_cells_mobile()` noch → klarer Fehlschlag.


def _data_cells_mobile(html: str) -> list[str]:
    """Datenzellen des `.mobile-compact`-Blocks (Roh: <pre>-Raster, Einfach: resp-Tabelle).

    Roh: Tokens der Datenzeilen im <pre> (Header-Zeile 'Zeit ...' wird verworfen).
    Einfach: <td data-label>-Zellen der eingebetteten <table class="resp">.
    """
    m = re.search(r'<div class="mobile-compact".*?(?=<div class="mobile-compact"|$)', html, re.S)
    if not m:
        return []
    block = m.group(0)
    # Einfach-Modus: eingebettete resp-Tabelle.
    t = re.search(r'<table[^>]*data-table="resp"[^>]*>.*?</table>', block, re.S)
    if t:
        return re.findall(r'<td[^>]*data-label="[^"]*"[^>]*>(.*?)</td>', t.group(0), re.S)
    # Roh-Modus: Monospace-<pre>. Header-Zeile (beginnt mit 'Zeit') verwerfen.
    pre = re.search(r'<pre[^>]*>(.*?)</pre>', block, re.S)
    if not pre:
        return []
    cells: list[str] = []
    for line in pre.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("Zeit"):
            continue
        cells.extend(line.split())
    return cells


def _mobile_cells_fn():
    fn = globals().get("_data_cells_mobile")
    assert fn is not None, (
        "_data_cells_mobile() ist noch nicht definiert — Issue #833 AC-2 "
        "(RED erwartet, wird in der Implement-Phase ergaenzt)."
    )
    return fn


@pytest.mark.parametrize("alert", [False, True], ids=["briefing", "alert"])
def test_mobile_block_data_cells_roh(alert):
    """AC-2: Roh+full → der .mobile-compact-Block liefert Datenzellen ohne Ampel."""
    fn = _mobile_cells_fn()
    html, _plain = _render(email_format="full", raw=True, alert=alert)
    cells = fn(html)
    assert cells, "Mobile-Block muss Stunden-Datenzellen liefern (Roh)"
    ampel_cells = [c for c in cells if _has_ampel(c)]
    assert not ampel_cells, (
        f"AC-2: Roh-Mobile darf KEINE Ampel zeigen, fand: {ampel_cells!r}"
    )


def test_mobile_block_data_cells_einfach():
    """AC-2: Einfach+full → der .mobile-compact-Block zeigt Symbole/Ampel mobil.

    'Desktop gruen, Mobile leer/nur-Zahlen' ist KEIN Bestehen — sonst rutscht
    die #831-Klasse (Einfach mobil folgenlos) wieder durch.
    """
    fn = _mobile_cells_fn()
    html, _plain = _render_one_metric("gust", raw=False)
    cells = fn(html)
    assert cells, "Mobile-Block muss im Einfach-Modus Datenzellen liefern"
    assert any(_has_ampel(c) for c in cells), (
        "AC-2: Einfach-Modus muss mobil Ampel/Symbole zeigen (#831-Regressionsschutz). "
        f"Mobile-Zellen: {cells!r}"
    )


# ---------------------------------------------------------------------------
# Issue #3260 S1e2 — Orte-Matrix (Spec feat_3260_s1e2_orte_modus_matrix.md):
# echter render_compare_email, Roh x Einfach, DE/EN; Soll von Hand (ADR-0127 Nr. 5).
# ---------------------------------------------------------------------------

_ORTE_METRIKEN = ("wind", "gust", "precipitation", "rain_probability")
_ORTE_AGG = {"wind": "max", "gust": "max", "precipitation": "sum", "rain_probability": "max"}
_ORTE_FLAECHEN = ("uebersicht", "stunden", "ausblick")
_ORTE_KOPF = {"uebersicht": "vergleich.uebersicht.spalte_metrik",
              "stunden": "vergleich.stunden.zeit", "ausblick": "mail.ausblick.spalte_tag"}
_ORTE_MINDEST = {"uebersicht": 3, "stunden": 24, "ausblick": 9}  # 3 Orte x 8 h / 3 Tage
_PUNKT_RE = re.compile(r"border-radius:\s*50%;\s*background:\s*#[0-9a-fA-F]{6}")
_ORTE_MARKUP_RE = re.compile(r"border-radius|:[a-z_]+:|" + "|".join(_AMPEL_EMOJIS))
_ORTE_ZAHL_RE = re.compile(r"(?:[NESWO]{1,3}\s?)?-?\d+(?:[.,]\d+)?\s?(?:km/h|mm|%)?(?:\s[NESWO]{1,3})?")
_W_DE, _W_EN = {"schwach", "mäßig", "stark", "sehr stark"}, {"weak", "moderate", "strong", "very strong"}
_ORTE_STUFEN = {  # Einfach-Klartext: erlaubte Wortstufen, von Hand abgeschrieben (ADR-0127 Nr. 5)
    "de": {"wind": _W_DE, "gust": _W_DE, "precipitation": {"trocken", "leicht", "mäßig", "stark"},
           "rain_probability": {"unwahrscheinlich", "möglich", "wahrscheinlich", "sehr wahrscheinlich"}},
    "en": {"wind": _W_EN, "gust": _W_EN, "precipitation": {"dry", "light", "moderate", "heavy"},
           "rain_probability": {"unlikely", "possible", "likely", "very likely"}}}
_ORTE_CACHE: dict = {}


def _orte_dp(ts):
    """Werte oberhalb der Gelb-Schwelle (Vorlage allgemein)."""
    from app.models import ForecastDataPoint, ThunderLevel
    return ForecastDataPoint(
        ts=ts, t2m_c=20.0, wind10m_kmh=55.0, gust_kmh=85.0, precip_1h_mm=8.0, pop_pct=80,
        wind_direction_deg=200.0, cloud_total_pct=50, thunder_level=ThunderLevel.NONE)


def _orte_ergebnis(*, ausblick: bool):
    from datetime import date, timedelta
    from app.user import ComparisonResult, LocationResult, SavedLocation
    orte, morgen = [], datetime(2026, 7, 14, tzinfo=timezone.utc)
    for i, name in enumerate(("Matrixdorf", "Matrixberg", "Matrixtal")):
        loc = SavedLocation(id=f"matrix-{i}", name=name, lat=47.0 + 0.1 * i, lon=11.0,
                            elevation_m=1000, timezone="Europe/Vienna")
        stunden = [_orte_dp(datetime(2026, 7, 13, h - 2, tzinfo=timezone.utc)) for h in range(9, 17)]
        tage = [_orte_dp(morgen + timedelta(days=d, hours=s)) for d in range(3) for s in range(0, 24, 3)]
        orte.append(LocationResult(
            location=loc, temp_max=22.0, wind_max=55.0, gust_max=85.0, sunny_hours=4,
            cloud_avg=50, hourly_data=stunden, outlook_hourly_data=tage if ausblick else []))
    return ComparisonResult(locations=orte, time_window=(9, 16), target_date=date(2026, 7, 13))


def _orte_preset(fmt: str) -> dict:
    an = {"email": True, "telegram": False, "sms": False, "hourly": True, "outlook": True}
    rows = [{"metric_id": m, "places": an, "formats": {"email": fmt, "hourly": fmt, "outlook": fmt}}
            for m in _ORTE_METRIKEN]
    return {"id": "matrix-orte", "name": "Matrix-Orte", "schedule": "manual", "location_ids": [],
            "morning_enabled": True, "evening_enabled": True, "display_config": {
                "ampel": {"template": "allgemein"},
                "active_metrics": [{"metric_id": m, "aggregation": _ORTE_AGG[m]} for m in _ORTE_METRIKEN],
                "placements": {"version": 1, "rows": rows, "outlook_reports": ["evening"]}}}


def _orte_mail(modus: str, lang: str, *, ausblick: bool = True) -> tuple[str, str]:
    """(HTML, Klartext): echter Resolver + echter ``render_compare_email``, je Fall einmal."""
    schluessel = (modus, lang, ausblick)
    if schluessel not in _ORTE_CACHE:
        from app.profile import ActivityProfile
        from output.renderers.comparison import render_compare_email
        from services.report_config_resolver import resolve_compare_render_options
        p = _orte_preset("simplified" if modus == "einfach" else "raw")
        o = resolve_compare_render_options(p, report_type="evening")
        _ORTE_CACHE[schluessel] = render_compare_email(
            _orte_ergebnis(ausblick=ausblick), profile=ActivityProfile.ALLGEMEIN,
            preset_name="Matrix-Orte", lang=lang, preset=p,
            enabled_metrics=o.enabled_metrics_by_channel["email"],
            hourly_metrics=o.hourly_metrics, hourly_enabled=o.hourly_enabled,
            outlook_enabled=o.outlook_enabled, outlook_metrics=o.outlook_metrics,
            outlook_metric_formats=o.outlook_metric_formats,
            metric_formats=o.metric_formats("email"),
            hourly_metric_formats=o.hourly_metric_formats)
    return _ORTE_CACHE[schluessel]


def _orte_text(fragment: str) -> str:
    import html as html_mod
    return html_mod.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def _orte_html_zellen(html: str, flaeche: str, lang: str) -> dict[str, list[tuple[str, str]]]:
    from tests.helpers.einstellung_gleich_mail_orte import _id_aus, katalogtext
    kopf, aus = katalogtext(_ORTE_KOPF[flaeche], lang), {}
    for tab in re.findall(r"<table\b[^>]*>(.*?)</table>", html, re.DOTALL):
        zeilen = [re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", tr, re.DOTALL)
                  for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tab, re.DOTALL)]
        if not (zeilen and zeilen[0] and _orte_text(zeilen[0][0]) == kopf):
            continue
        if flaeche == "uebersicht":
            for z in zeilen[1:]:
                mid = _id_aus(_orte_text(z[0]), f"label_{lang}")
                aus.setdefault(mid, []).extend((_orte_text(f), f) for f in z[1:])
            continue
        ids = [_id_aus(_orte_text(k), "col_label") for k in zeilen[0][1:]]
        for z in zeilen[1:]:
            for mid, f in zip(ids, z[1:]):
                aus.setdefault(mid, []).append((_orte_text(f), f))
    return aus


def _orte_klartext_zellen(plain: str, flaeche: str, lang: str) -> dict[str, list[tuple[str, str]]]:
    from tests.helpers.einstellung_gleich_mail_orte import (
        _abschnitte, _id_aus, _zelltoken, katalogtext)
    uebersicht, abschnitte = _abschnitte(plain, lang)
    aus: dict[str, list[tuple[str, str]]] = {}
    if flaeche == "uebersicht":
        for z in uebersicht:
            m = re.match(r"^   ([^:]+): (.*)$", z)
            if m and "⚠️" not in z:
                aus.setdefault(_id_aus(m.group(1), f"label_{lang}"), []).append((m.group(2).strip(), ""))
        return aus
    titel = katalogtext("vergleich.ausblick.titel", lang)
    for zeilen in abschnitte.values():
        ende = zeilen.index(titel) if titel in zeilen else len(zeilen)
        teil = zeilen[:ende] if flaeche == "stunden" else zeilen[ende + 1:]
        muster = r"^\s+\d\d:\d\d\s+\S" if flaeche == "stunden" else r"^\S{2,3}\s"
        for z in (z for z in teil if re.match(muster, z)):
            for kopf, wert in _zelltoken(z.split(None, 1)[1]):
                aus.setdefault(_id_aus(kopf, "col_label"), []).append((wert, ""))
    return aus


def _orte_lesen(teil: str, flaeche: str, lang: str, *, html: bool) -> dict[str, list[tuple[str, str]]]:
    """AC-4: liest die vier Metriken einer Flaeche; zu wenige Zellen = rot."""
    zellen = (_orte_html_zellen if html else _orte_klartext_zellen)(teil, flaeche, lang)
    for mid in _ORTE_METRIKEN:
        n = len(zellen.get(mid, []))
        assert n >= _ORTE_MINDEST[flaeche], (
            f"Orte-Matrix: Flaeche {flaeche} ({lang}, {'HTML' if html else 'Klartext'}) "
            f"liefert fuer {mid} nur {n} Zellen (mind. {_ORTE_MINDEST[flaeche]})")
    return zellen


@pytest.mark.parametrize("flaeche", _ORTE_FLAECHEN)
@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("modus", ["einfach", "roh"])
def test_orte_matrix_html_ampelpunkt_bzw_zahl(modus, lang, flaeche):
    """AC-1/AC-2: Einfach-HTML Ampelpunkt ohne Ziffer; Roh-HTML Zahl ohne Punkt."""
    html, _ = _orte_mail(modus, lang)
    zellen = _orte_lesen(html, flaeche, lang, html=True)
    falsch = [(mid, t) for mid in _ORTE_METRIKEN for t, f in zellen[mid] if (
        (not _PUNKT_RE.search(f) or re.search(r"\d", t)) if modus == "einfach"
        else (_PUNKT_RE.search(f) or not _ORTE_ZAHL_RE.fullmatch(t)))]
    assert not falsch, f"AC-1/2 {modus} {flaeche} ({lang}): falsche Form {falsch[:6]!r}"


@pytest.mark.parametrize("flaeche", _ORTE_FLAECHEN)
@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("modus", ["einfach", "roh"])
def test_orte_matrix_klartext_wortstufe_bzw_zahl(modus, lang, flaeche):
    """AC-3: Klartext ohne Punkt-Markup/Emoji; Einfach Wortstufe, Roh Zahl."""
    _, plain = _orte_mail(modus, lang)
    for nr, zeile in enumerate(plain.splitlines(), 1):
        t = _ORTE_MARKUP_RE.search(zeile)
        assert not t, f"AC-3 {modus} ({lang}): Markup/Emoji {t.group(0)!r} im Klartext, Zeile {nr}: {zeile!r}"
    zellen = _orte_lesen(plain, flaeche, lang, html=False)
    falsch = [(mid, w) for mid in _ORTE_METRIKEN for w, _f in zellen[mid]
              if (w not in _ORTE_STUFEN[lang][mid] if modus == "einfach" else not _ORTE_ZAHL_RE.fullmatch(w))]
    assert not falsch, f"AC-3 {modus} {flaeche} ({lang}): falsche Form {falsch[:6]!r}"


@pytest.mark.parametrize("html", [True, False])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_orte_matrix_fehlender_ausblick_ist_rot(lang, html):
    """AC-4: Fehlt der Ausblick, schlaegt der Leser mit Flaechenname fehl."""
    teile = _orte_mail("einfach", lang, ausblick=False)
    with pytest.raises(AssertionError, match=rf"Flaeche ausblick \({lang}"):
        _orte_lesen(teile[0] if html else teile[1], "ausblick", lang, html=html)


def test_orte_matrix_fehler_sperrt_matrix_nachweis(tmp_path):
    """AC-5: roter Test im Modul (hier als Plugin geladen) sperrt den Nachweis;
    ohne Workflow-Variable schreibt der Recorder nichts."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    probe = tmp_path / "test_orte_rot.py"
    probe.write_text(
        "import atexit\n"
        "import tests.tdd.test_issue_811_mode_matrix as M\n"
        "atexit.register(lambda: print('MODUL_ROT=%s' % M._module_failed))\n"
        "def test_orte_rot():\n    assert False\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items()
           if k not in ("OPENSPEC_ACTIVE_WORKFLOW", "GZ_ACTIVE_WORKFLOW")}
    env["PYTHONPATH"] = os.pathsep.join([str(root), str(root / "src")])
    lauf = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-c", os.devnull,
         "--rootdir", str(tmp_path), "-p", "tests.tdd.test_issue_811_mode_matrix", str(probe)],
        cwd=root, env=env, capture_output=True, text=True, timeout=120)
    assert "1 failed" in lauf.stdout, lauf.stdout + lauf.stderr
    assert "MODUL_ROT=True" in lauf.stdout, (
        "AC-5: roter Test setzt _module_failed nicht -- der Matrix-Nachweis wuerde "
        f"trotzdem geschrieben.\n{lauf.stdout[-800:]}")


# ---------------------------------------------------------------------------
# Issue #811 — Matrix-Nachweis-Recording (Komponente A → Gate-Nachweis)
# ---------------------------------------------------------------------------

_module_failed = False


def pytest_runtest_makereport(item, call):  # noqa: D401 — pytest hook
    """Merkt echte Fehler dieses Moduls (xfail/xpass zaehlen nicht)."""
    global _module_failed
    if item.module.__name__ != __name__:
        return
    if call.when == "call" and call.excinfo is not None:
        from _pytest.outcomes import XFailed
        if not isinstance(call.excinfo.value, XFailed):
            _module_failed = True


@pytest.fixture(scope="module", autouse=True)
def _record_matrix_on_success():
    yield
    if _module_failed:
        return
    import os
    import subprocess
    import sys
    from pathlib import Path

    if not (os.environ.get("OPENSPEC_ACTIVE_WORKFLOW", "").strip()
            or os.environ.get("GZ_ACTIVE_WORKFLOW", "").strip()):
        return
    gate = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "renderer_mail_gate.py"
    if not gate.exists():
        return
    subprocess.run(
        [sys.executable, str(gate), "record-matrix"],
        capture_output=True, text=True,
    )


@pytest.fixture(scope="module", autouse=True)
def _merke_modulfehler(request, _record_matrix_on_success):
    """Setzt _module_failed bei gestiegener Fehlerzahl der Sitzung.

    Haengt vom Recorder ab und raeumt deshalb VOR ihm ab (AC-5); xfail zaehlt
    nicht in ``testsfailed``.
    """
    global _module_failed
    vorher = request.session.testsfailed
    yield
    if request.session.testsfailed > vorher:
        _module_failed = True
