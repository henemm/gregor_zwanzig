"""#2799 S7b2e: Mehrtages-Ausblick je Etappe -- Nullgrad- und Schneefallgrenze
relativ zur hoechsten Stelle der jeweiligen Etappe (Orte: zur Ortshoehe).

SPEC: docs/specs/modules/feat_2799_s7b2e_ausblick.md (AC-1 bis AC-7).
Kontext: docs/context/feat-2799-s7b2e-ausblick.md.

Bis zur Aktivierung (S7b2f) stehen beide Metriken nicht in ``AMPEL_LESER``;
die Wirkungstests simulieren sie zur Laufzeit (``monkeypatch.setattr`` auf
``app.ampel.AMPEL_LESER``, wie S7b2a bis S7b2d2).

Wirkort: Der Trip-Ausblick entsteht ueber den ECHTEN Zeitplaner-Pfad
``TripReportSchedulerService._build_stage_trend`` (dort berechnet der Aufrufer
den Bezug je Etappe aus ``_compute_stage_stats(stage)``) auf einer echten
Unterklasse, die nur die Netz-Schritte ersetzt (Vorbild
``test_outlook_scheduler_wires_hiking_window.py``). Die Zeilen laufen danach
durch den echten ``TripReportFormatter.format_email`` -- HTML, Klartext,
Telegram-Bubble und (mit ``email_format="compact"``) die Kompakt-Mail. Der
Orts-Ausblick entsteht ueber den echten ``render_compare_email`` bzw.
``_build_location_outlook_rows`` (Kontext "vergleich").

Vorlage "allgemein" (Trip ohne eigene Ampel): Nullgrad- und Schneefallgrenze
unten gelb +300 / orange 0 / rot -300 relativ zum Bezug. Bei 1800 m also gelb
<2100, orange <1800, rot <1500; bei 2400 m gelb <2700, orange <2400, rot <2100.
Rohwert Nullgradgrenze 2100 m, Schneefallgrenze 1500 m in beiden Etappen:
- 1800 m: Nullgrad +300 (gruen, ungetoent), Schneefall -300 (orange)
- 2400 m: Nullgrad -300 (orange),         Schneefall -900 (rot)
Erwartete Texte stehen von Hand im Test (Katalogform, Minus U+2212).

Kein ``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import html as _html
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import ZELLE_BG

ROOT = Path(__file__).resolve().parents[2]
#: Vorher-Stand (vor S7b2e, ohne Patch) der Ausblick-Bloecke aller Kanaele.
VORHER = ROOT / "tests" / "fixtures" / "s7b2e_ausblick_vorher.json"

RELATIV = ("freezing_level", "snowfall_limit")
AUSBLICK = ["freezing_level", "snowfall_limit"]
MINUS = "−"
UTC = ZoneInfo("UTC")
HEUTE = date(2026, 7, 10)
JETZT = datetime(2026, 7, 10, 4, 0, tzinfo=timezone.utc)
FZ, SL = 2100, 1500
STUFE_AUS_BG = {bg: stufe for stufe, bg in ZELLE_BG.items()}

#: (lang, kontext) -> (ueber-Form, unter-Form) des Katalogs (``geteilt.bezug.*``).
FORM = {
    ("de", "etappe"): ("{r} m über höchster Stelle ({a} m)", "{r} m unter höchster Stelle ({a} m)"),
    ("en", "etappe"): ("{r} m above highest point ({a} m)", "{r} m below highest point ({a} m)"),
    ("de", "ort"): ("{r} m über Ortshöhe ({a} m)", "{r} m unter Ortshöhe ({a} m)"),
    ("en", "ort"): ("{r} m above location elevation ({a} m)", "{r} m below location elevation ({a} m)"),
}


def _rel(lang: str, rel: int, wert: int, kontext: str = "etappe") -> str:
    ueber, unter = FORM[(lang, kontext)]
    return (ueber if rel >= 0 else unter).format(
        r=f"+{rel}" if rel >= 0 else f"{MINUS}{abs(rel)}", a=wert)


def _ascii_form(text: str) -> str:
    """Kompakt-Mail (7bit): U+2212 -> '-', Umlaute als Digraph (von Hand)."""
    return (text.replace(MINUS, "-").replace("ü", "ue").replace("ö", "oe")
            .replace("ä", "ae").replace("°", ""))


#: Soll je Etappe (hoechste Stelle) und Sprache: [(Nullgrad, Stufe), (Schneefall, Stufe)].
def _soll(lang: str, hoehe: int) -> list[tuple[str, str | None]]:
    stufe_fz = {1800: None, 2400: "orange"}[hoehe]
    stufe_sl = {1800: "orange", 2400: "red"}[hoehe]
    return [(_rel(lang, FZ - hoehe, FZ), stufe_fz), (_rel(lang, SL - hoehe, SL), stufe_sl)]


# ---------------------------------------------------------------------------
# Helfer: Trip, Zeitplaner, Kanaele
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _dc():
    """Anzeige-Konfiguration: Ausblick-Spalten Nullgrad- und Schneefallgrenze."""
    from app.metric_catalog import build_default_display_config
    from tests.helpers.tabelle_aus_wunsch import trip_modell_als_tabelle
    from tests.helpers.trip_outlook_selection import mit_outlook_metrics

    dc = build_default_display_config()
    for mc in dc.metrics:
        if mc.metric_id in RELATIV:
            mc.enabled = True
    return trip_modell_als_tabelle(mit_outlook_metrics(dc, list(AUSBLICK)))


def _trip(*hoehen_je_etappe: tuple, email_format: str = "full"):
    """Trip mit je Etappe den Wegpunkt-Hoehen; Etappe i am Tag HEUTE+i."""
    from app.models import TripReportConfig
    from app.trip import Stage, Trip, Waypoint

    stages = [
        Stage(id=f"S{i}", name=f"Etappe {i}", date=HEUTE + timedelta(days=i),
              waypoints=[Waypoint(id=f"W{i}{j}", name=f"P{j}", lat=46.6 + 0.01 * j,
                                  lon=12.8 + 0.01 * j, elevation_m=h)
                         for j, h in enumerate(hoehen)])
        for i, hoehen in enumerate(hoehen_je_etappe, start=1)
    ]
    t = Trip(id="s7b2e-trip", name="S7b2e", stages=stages, display_config=_dc())
    t.report_config = TripReportConfig(trip_id=t.id, email_format=email_format)
    return t


def _swd(tag: date, fz, sl):
    """Echte ``SegmentWeatherData`` eines Tages mit Etappenaggregat."""
    from app.models import (
        ForecastMeta, GPXPoint, NormalizedTimeseries, Provider, SegmentWeatherData,
        SegmentWeatherSummary, TripSegment,
    )

    seg = TripSegment(
        segment_id=1, start_point=GPXPoint(lat=46.6, lon=12.8, elevation_m=1200.0),
        end_point=GPXPoint(lat=46.7, lon=12.9, elevation_m=1800.0),
        start_time=datetime(tag.year, tag.month, tag.day, 8, tzinfo=timezone.utc),
        end_time=datetime(tag.year, tag.month, tag.day, 12, tzinfo=timezone.utc),
        duration_hours=4.0, distance_km=10.0, ascent_m=600.0, descent_m=0.0)
    summary = SegmentWeatherSummary(
        temp_min_c=5.0, temp_max_c=12.0, freezing_level_m=fz, snowfall_limit_m=sl,
        # Regeln wie der Erzeuger (weather_metrics.py), nur fuer die gesetzten Felder;
        # ohne sie liefert ``aggregate_stage`` lauter ``None``.
        aggregation_config={"temp_min_c": "min", "temp_max_c": "max",
                            "freezing_level_m": "min", "snowfall_limit_m": "min"})
    return SegmentWeatherData(
        segment=seg,
        timeseries=NormalizedTimeseries(
            meta=ForecastMeta(provider=Provider.OPENMETEO, model="fixture", grid_res_km=1.0),
            data=[]),
        aggregated=summary, fetched_at=seg.start_time, provider="openmeteo")


def _ausblick(trip, lang: str = "de", werte: dict | None = None) -> list[dict]:
    """Ausblick-Zeilen ueber den ECHTEN ``_build_stage_trend`` (nur die Netz-
    Schritte ersetzt); ``werte``: {Etappen-Datum: (Nullgrad, Schneefall)}."""
    from app.models import OutlookState
    from services.trip_report_scheduler import TripReportSchedulerService

    werte = werte or {}

    class _FesteWerte(TripReportSchedulerService):
        def _convert_trip_to_segments(self, trip, target_date):
            return [target_date]  # nur der Tag; _fetch_weather liefert die Daten

        def _fetch_weather(self, segments, provider=None):
            tag = segments[0]
            return [_swd(tag, *werte.get(tag, (FZ, SL)))]

        def _enrich_ensemble_for_trip(self, trip, weather_data):
            return None

    ergebnis = _FesteWerte.nur_ableitung(lang)._build_stage_trend(
        trip, HEUTE, now_utc=JETZT, tz=UTC, report_type="evening")
    assert ergebnis.state == OutlookState.FOUND, f"Vorbedingung: Ausblick gebaut ({ergebnis.state})"
    assert len(ergebnis.rows) == len(trip.stages), ergebnis.rows
    return ergebnis.rows


def _bericht(trip, rows: list[dict], lang: str):
    from output.renderers.trip_report import TripReportFormatter

    return TripReportFormatter().format_email(
        [_swd(HEUTE, FZ, SL)], trip_name="S7b2e", report_type="evening",
        display_config=trip.display_config, multi_day_trend=rows, tz=UTC, trip=trip,
        stage_name="Etappe 0", report_config=trip.report_config, lang=lang)


def _bg(style: str) -> str | None:
    m = re.search(r"background:([^;\"]+)", style)
    return m.group(1).strip().lower() if m else None


def _stufe(bg: str | None) -> str | None:
    return None if bg is None else STUFE_AUS_BG.get(bg, bg)


def _html_tabelle(html: str) -> str:
    """Die eine Ausblick-``<table>`` mit der Spalte ``0°Line``."""
    assert html.count(">0°Line</th>") == 1, "Vorbedingung: genau ein Ausblick mit 0°Line"
    idx = html.index(">0°Line</th>")
    return html[html.rindex("<table", 0, idx):html.index("</table>", idx) + len("</table>")]


def _html_zeilen(html: str, spalten: int = 2) -> list[list[tuple[str, str | None]]]:
    """Je Ausblick-Zeile [(Zelltext, Stufe der Toenung)] der Metrikspalten."""
    tabelle = _html_tabelle(html)
    body = tabelle[tabelle.index("<tbody>"):]
    out = []
    for tr in re.findall(r"<tr>(.*?)</tr>", body, re.DOTALL):
        tds = re.findall(r'<td style="([^"]*)">(.*?)</td>', tr, re.DOTALL)
        out.append([(_html.unescape(re.sub(r"<[^>]+>", "", inhalt)).strip(), _stufe(_bg(style)))
                    for style, inhalt in tds[1:1 + spalten]])
    return out


def _klartext_zeilen(plain: str, label_fz: str = "0°Line", label_sl: str = "SnowL") -> list[list[str]]:
    """Je Ausblick-Zeile [Nullgrad-Text, Schneefall-Text] im Klartext/Kompakt."""
    out = []
    for zeile in plain.splitlines():
        m = re.search(rf"{re.escape(label_fz)} (.+?)  {re.escape(label_sl)} (.+?)(?:  ACC\b.*)?$", zeile)
        if m:
            out.append([m.group(1), m.group(2)])
    return out


def _telegram_bubble(rep) -> str:
    """#3840: die Ausblick-Bubble (gedrehte <pre>-Tabelle, darunter Zeilen
    ``Name: Tag Wert · ...`` fuer Werte, die nicht in die Tagesspalten passen)."""
    koepfe = ("3-Tages-Ausblick", "3-day outlook")
    treffer = [b for b in rep.telegram_bubbles if b.split("\n", 1)[0] in koepfe]
    assert len(treffer) == 1, f"Vorbedingung: genau eine Ausblick-Bubble: {rep.telegram_bubbles!r}"
    # #3869: ohne Tabellenzeile (nur breite Relativtexte) entfaellt die leere Tageszeile.
    assert treffer[0].count("<pre>") == (0 if "Stelle" in treffer[0] or "point" in treffer[0] else 1)
    return treffer[0]


def _telegram_zeilen(bubble: str, tage: list[date]) -> list[list[str]]:
    """Je Etappe [Nullgrad-Text, Schneefall-Text] aus dem gedrehten Ausblick
    (#3840): Tabellenzelle oder -- bei breitem Relativtext -- die Zeile darunter."""
    from tests.helpers.ausblick_gedreht import ausblick_lesen

    lang = "de" if bubble.startswith("3-Tages") else "en"
    wt = {"de": "Mo Di Mi Do Fr Sa So", "en": "Mon Tue Wed Thu Fri Sat Sun"}[lang].split()
    a = ausblick_lesen(bubble, bubble.split("\n", 1)[0], [wt[d.weekday()] for d in tage])
    assert len(a.tage) == len(tage), f"Vorbedingung: {len(tage)} Tage: {a.tabelle}"
    spalten = []
    for name in {"de": ("0°-Grenze", "SF-Grenze"), "en": ("0° level", "Snow line")}[lang]:
        werte = a.werte(f"{name} m") or a.klartext.get(name)
        assert werte and len(werte) == len(tage), f"{name}: {a.tabelle} / {a.darunter}"
        spalten.append(werte)
    return [list(z) for z in zip(*spalten)]


# ---------------------------------------------------------------------------
# AC-1 HTML: zwei Etappen, derselbe Rohwert, verschiedener Text und Farbe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ausblick_html_zwei_etappen_verschiedene_farbe_und_relativer_text(monkeypatch, lang):
    """AC-1: Etappe 1 hoechste Stelle 1800 m, Etappe 2 2400 m, beide
    Nullgradgrenze 2100 m. HTML: "+300 m über höchster Stelle (2100 m)"
    ungetoent bzw. "−300 m unter höchster Stelle (2100 m)" orange (Katalogform,
    U+2212); Schneefall 1500 m -300 orange bzw. -900 rot. Der Bezug kommt je
    Etappe aus dem echten ``_build_stage_trend``.
    RED heute: beide Zeilen "2100 m", ungetoent."""
    _aktiviert(monkeypatch)
    trip = _trip((1200, 1800), (1500, 2400))
    rep = _bericht(trip, _ausblick(trip, lang), lang)
    zeilen = _html_zeilen(rep.email_html)
    assert zeilen == [_soll(lang, 1800), _soll(lang, 2400)], zeilen
    assert zeilen[0][0][1] != zeilen[1][0][1], "Nullgrad-Zellen beider Etappen gleich getoent"
    assert MINUS in _html_tabelle(rep.email_html), "Minus nicht als U+2212 im HTML"


# ---------------------------------------------------------------------------
# AC-2 Klartext, Kompakt, Telegram: dieselbe Aussage je Etappe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ausblick_klartext_kompakt_telegram_de_en_gleiche_aussage(monkeypatch, lang):
    """AC-2: Klartext und Telegram zeigen je Etappe denselben relativen Text
    wie das HTML; die Kompakt-Zelle (``cells_ascii``) traegt dieselbe Form mit
    U+2212, die Kompakt-Mail ihre 7bit-Faltung; Telegram ohne Toenung.
    RED heute: absolute Werte in allen Kanaelen."""
    _aktiviert(monkeypatch)
    trip = _trip((1200, 1800), (1500, 2400))
    rows = _ausblick(trip, lang)
    soll = [[t for t, _s in _soll(lang, h)] for h in (1800, 2400)]

    voll = _bericht(trip, rows, lang)
    html_texte = [[t for t, _s in z] for z in _html_zeilen(voll.email_html)]
    klartext = _klartext_zeilen(voll.email_plain)
    tage = [s.date for s in trip.stages]
    bubble = _telegram_bubble(voll)
    telegram = _telegram_zeilen(bubble, tage)
    assert klartext == soll, klartext
    assert telegram == soll, telegram
    assert html_texte == klartext == telegram, "Aussage je Etappe nicht kanalgleich"
    assert "background" not in bubble and "<td" not in bubble, "Telegram-Zelle getoent"

    assert [r["cells_ascii"] for r in rows] == soll, [r.get("cells_ascii") for r in rows]
    assert MINUS in rows[1]["cells_ascii"][0], "Kompakt-Zelle ohne U+2212"

    kompakt_trip = _trip((1200, 1800), (1500, 2400), email_format="compact")
    kompakt = _bericht(kompakt_trip, _ausblick(kompakt_trip, lang), lang).email_plain
    assert kompakt.isascii(), "Kompakt-Mail nicht 7bit"
    assert _klartext_zeilen(kompakt, "0Line", "SnowL") == [
        [_ascii_form(t) for t in z] for z in soll], kompakt


# ---------------------------------------------------------------------------
# AC-3 Etappe ohne hoechste Stelle; Schneefallgrenze ohne Wert
# ---------------------------------------------------------------------------

def test_ausblick_etappe_ohne_hoehe_absolut_neutral_kein_fehler(monkeypatch):
    """AC-3: Etappe 1 hat nur EINEN Wegpunkt (``_compute_stage_stats`` -> {},
    keine hoechste Stelle; ``bezug_fuer(stage)`` saehe dagegen 1800 m) -> Zelle
    absolut und ungetoent wie heute. Etappe 2 (2400 m) im selben Ausblick
    bleibt relativ. RED heute: Etappe 2 absolut."""
    _aktiviert(monkeypatch)
    trip = _trip((1800,), (1500, 2400))
    rep = _bericht(trip, _ausblick(trip, "de"), "de")
    zeilen = _html_zeilen(rep.email_html)
    assert zeilen[0] == [("2100 m", None), ("1500 m", None)], zeilen[0]
    assert zeilen[1] == _soll("de", 2400), zeilen[1]
    assert _klartext_zeilen(rep.email_plain)[0] == ["2100 m", "1500 m"]


def test_ausblick_schneefallgrenze_null_bleibt_strich(monkeypatch):
    """AC-3 (Sonderfall Schneefallgrenze): ohne Wert bleibt "–", der Wert 0
    bleibt wie ohne Aktivierung (absolut, nie "… unter höchster Stelle (0 m)");
    die Nullgradgrenze derselben Zeilen ist relativ.
    RED heute: Nullgrad-Zellen absolut."""
    trip = _trip((1200, 1800), (1500, 2400))
    werte = {trip.stages[0].date: (FZ, None), trip.stages[1].date: (FZ, 0)}
    vorher = _ausblick(trip, "de", werte)
    _aktiviert(monkeypatch)
    nachher = _ausblick(trip, "de", werte)
    assert nachher[0]["cells"][1] == "–", nachher[0]["cells"]
    assert nachher[0]["cell_bg"][1] == "", nachher[0]["cell_bg"]
    assert nachher[1]["cells"][1] == vorher[1]["cells"][1], nachher[1]["cells"]
    assert nachher[1]["cells_ascii"][1] == vorher[1]["cells_ascii"][1]
    assert nachher[1]["cells_html"][1] == vorher[1]["cells_html"][1]
    assert "Stelle" not in nachher[1]["cells"][1]
    assert [r["cells"][0] for r in nachher] == [_rel("de", 300, FZ), _rel("de", -300, FZ)]


def test_ausblick_schneefallgrenze_null_ungetoent_bei_aktivem_gate(monkeypatch):
    """AC-3 (Adversary F001): Schneefallgrenze 0 heisst "kein Wert"
    (``NULL_KEIN_WERT``, Regel aus ``messwerte``). Bei aktivem Gate und
    bekannter hoechster Stelle (2400 m) zeigt die Zelle "0 m" und bleibt
    ungetoent -- nie rot nach dem Rohwert 0.
    RED vor dem Fix: ``cell_bg`` "background:#f7d3e2;" (rot)."""
    _aktiviert(monkeypatch)
    trip = _trip((1500, 2400))
    zeilen = _ausblick(trip, "de", {trip.stages[0].date: (FZ, 0)})
    assert zeilen[0]["cells"][1] == "0 m", zeilen[0]["cells"]
    assert zeilen[0]["cell_bg"][1] == "", zeilen[0]["cell_bg"]


# ---------------------------------------------------------------------------
# AC-4 Orte: derselbe Baustein, Kontext Ortshoehe
# ---------------------------------------------------------------------------

def _ort(hoehe: float | None, fz: float = FZ):
    from app.user import LocationResult, SavedLocation
    from tests.helpers.vergleichs_mail_fixture import _dp

    punkte = [_dp(datetime(2026, 10, 30, h - 1, 0), 0, h, freezing_level_m=fz, snowfall_limit_m=SL)
              for h in range(8, 17)]
    heute = [_dp(datetime(2026, 10, 29, h - 1, 0), 0, h) for h in range(8, 17)]
    return LocationResult(
        location=SavedLocation(id="s7b2e-ort", name="Innsbruck", lat=47.27, lon=11.39,
                               elevation_m=hoehe, timezone="Europe/Vienna"),
        temp_max=11.0, temp_min=2.0, wind_max=26.0, gust_max=38.0, sunny_hours=4,
        cloud_avg=45, official_alerts=[], hourly_data=heute, outlook_hourly_data=punkte)


def _orte_mail(ort, lang: str) -> tuple[str, str]:
    from freezegun import freeze_time

    from app.profile import ActivityProfile
    from app.user import ComparisonResult
    from output.renderers.comparison import render_compare_email
    from tests.helpers.vergleichs_mail_fixture import JETZT_UTC, _preset

    ergebnis = ComparisonResult(locations=[ort], time_window=(9, 16), target_date=date(2026, 10, 29),
                                created_at=datetime(2026, 10, 29, 4, 0))
    with freeze_time(JETZT_UTC):
        return render_compare_email(
            ergebnis, profile=ActivityProfile.WANDERN, enabled_metrics=["temp_max"],
            hourly_metrics=None, hourly_enabled=False, outlook_enabled=True,
            outlook_metrics=list(AUSBLICK), preset_name="S7b2e-Vergleich",
            preset=_preset(), lang=lang)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ausblick_orte_gleiche_zellform_kontext_ortshoehe(monkeypatch, lang):
    """AC-4: Ort 1800 m, Nullgradgrenze 2100 m -> "+300 m über Ortshöhe
    (2100 m)" in HTML und Klartext des echten Orts-Vergleichs. Gegenprobe:
    derselbe Baustein ``build_outlook_row`` mit demselben Rohwert und Bezug im
    Kontext "route" ergibt die Etappenform -- nur der Kontext wechselt den Text.
    RED heute: "2100 m"."""
    from output.renderers.email.compare_html import _build_location_outlook_rows
    from output.renderers.email.outlook import build_outlook_row
    from services.weather_metrics import summarize_points
    from tests.helpers.vergleichs_mail_fixture import _preset

    _aktiviert(monkeypatch)
    ort = _ort(1800.0)
    soll = [_rel(lang, 300, FZ, "ort"), _rel(lang, -300, SL, "ort")]
    html, plain = _orte_mail(ort, lang)
    assert [[t for t, _s in z] for z in _html_zeilen(html)] == [soll], _html_zeilen(html)
    assert _klartext_zeilen(plain) == [soll], plain

    ampel = app.ampel.ampel_mit_bezug(app.ampel.resolve_ampel(_preset()), 1800.0)
    orte = _build_location_outlook_rows(ort, list(AUSBLICK), None, lang, ampel=ampel,
                                        time_window=(9, 16))
    assert [r["cells"] for r in orte] == [soll]
    punkte = ort.outlook_hourly_data
    route = build_outlook_row(summarize_points(punkte), punkte, "Fr", ZoneInfo("Europe/Vienna"),
                              metrics=list(AUSBLICK), lang=lang, context="route", ampel=ampel)
    assert route["cells"] == [_rel(lang, 300, FZ), _rel(lang, -300, SL)], route["cells"]
    assert route["cell_bg"] == orte[0]["cell_bg"], "Farbe haengt am Kontext statt am Bezug"


def test_ausblick_orte_bezug_gerundet_nicht_ganzzahlige_ortshoehe(monkeypatch):
    """AC-4 (Adversary F003): nicht ganzzahlige Ortshoehe wird als Bezug
    gerundet, BEVOR die Differenz gebildet wird. Die Aggregation liefert den
    Rohwert schon ganzzahlig (2101 m); bei ganzzahligem Rohwert unterscheiden
    sich beide Wege nur bei einem .5-Bezug und ungeradem Rohwert (Python
    rundet .5 zur geraden Zahl): Ortshoehe 1800.5 -> Bezug 1800,
    2101 - 1800 = +301; ohne Rundung des Bezugs round(300.5) = +300."""
    _aktiviert(monkeypatch)
    html, plain = _orte_mail(_ort(1800.5, fz=2101), "de")
    soll_fz = "+301 m über Ortshöhe (2101 m)"
    assert _html_zeilen(html)[0][0][0] == soll_fz, _html_zeilen(html)
    assert _klartext_zeilen(plain)[0][0] == soll_fz, plain


# ---------------------------------------------------------------------------
# AC-5 trend_zeile ohne bezug_m (Bestandsaufrufer)
# ---------------------------------------------------------------------------

def test_trend_zeile_ohne_bezug_m_bleibt_neutral_absolut(monkeypatch):
    """AC-5: ``trend_zeile`` ohne ``bezug_m`` (Pruefkatalog, #3091-Tests) bleibt
    auch bei aktivem ``AMPEL_LESER`` absolut und ungetoent, ohne Fehler.
    Gegenprobe: mit ``bezug_m`` die relative Form und Toenung.
    RED heute: ``trend_zeile`` kennt ``bezug_m`` nicht (TypeError)."""
    from services.trip_report_scheduler import trend_zeile
    from services.weather_metrics import aggregate_stage

    _aktiviert(monkeypatch)
    trip = _trip((1200, 1800))
    segs = [_swd(trip.stages[0].date, FZ, SL)]
    ohne = trend_zeile(trip, aggregate_stage(segs), segs, "Sa", UTC, report_type="evening")
    assert ohne["cells"] == ["2100 m", "1500 m"], ohne["cells"]
    assert ohne["cell_bg"] == ["", ""], ohne["cell_bg"]

    mit = trend_zeile(trip, aggregate_stage(segs), segs, "Sa", UTC, report_type="evening",
                      bezug_m=2400.0)
    assert mit["cells"] == [t for t, _s in _soll("de", 2400)], mit["cells"]
    assert [_stufe(_bg(bg)) for bg in mit["cell_bg"]] == ["orange", "red"], mit["cell_bg"]


# ---------------------------------------------------------------------------
# AC-6 ohne Aktivierung byte-gleich zum Vorher-Stand
# ---------------------------------------------------------------------------

def _ausblick_bloecke(lang: str) -> dict:
    """Ausblick-Bloecke aller Kanaele (Trip 1800/2400 m und Ort 1800 m) ohne Patch."""
    trip = _trip((1200, 1800), (1500, 2400))
    voll = _bericht(trip, _ausblick(trip, lang), lang)
    kompakt_trip = _trip((1200, 1800), (1500, 2400), email_format="compact")
    kompakt = _bericht(kompakt_trip, _ausblick(kompakt_trip, lang), lang).email_plain
    orte_html, orte_plain = _orte_mail(_ort(1800.0), lang)
    return {
        "trip_html": _html_tabelle(voll.email_html),
        "trip_klartext": [z for z in voll.email_plain.splitlines() if "0°Line " in z],
        "trip_kompakt": [z for z in kompakt.splitlines() if "0Line " in z],
        "trip_telegram": _telegram_bubble(voll),
        "orte_html": _html_tabelle(orte_html),
        "orte_klartext": [z for z in orte_plain.splitlines() if "0°Line " in z],
    }


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ausblick_ohne_patch_byte_gleich_vorher_nachher(lang):
    """AC-6: ohne Nullgrad-/Schneefallgrenze in ``AMPEL_LESER`` (Stand bis
    S7b2f) sind die Ausblick-Bloecke aller vier Kanaele (Trip zwei Etappen
    1800/2400 m, Ort 1800 m) byte-gleich zum gespeicherten Vorher-Stand vor
    S7b2e: absolut, ungetoent."""
    assert not (set(RELATIV) & app.ampel.AMPEL_LESER), "Vorbedingung: noch nicht aktiviert"
    vorher = json.loads(VORHER.read_text(encoding="utf-8"))[lang]
    nachher = _ausblick_bloecke(lang)
    assert set(nachher) == set(vorher)
    for teil, inhalt in vorher.items():
        assert nachher[teil] == inhalt, f"{teil} ({lang}) weicht vom Vorher-Stand ab"
    assert all(s is None for z in _html_zeilen(nachher["trip_html"]) for _t, s in z)
    assert all("Stelle" not in z and "point" not in z for z in nachher["trip_klartext"])


# ---------------------------------------------------------------------------
# AC-7 Stelle "ausblick"
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("metrik", RELATIV)
def test_stelle_ausblick_gate_ohne_und_mit_patch(monkeypatch, metrik):
    """AC-7: Stelle ``"ausblick"`` ohne Ausnahmemetrik; ``faerbt_an`` ist bis
    zur Aktivierung falsch, nach dem Laufzeit-Patch wahr.
    RED heute: unbekannte Stelle -> KeyError."""
    from app.ampel import AMPEL_BESTANDSAUSNAHMEN, faerbt_an

    assert AMPEL_BESTANDSAUSNAHMEN["ausblick"] == frozenset()
    assert faerbt_an("ausblick", metrik) is False
    _aktiviert(monkeypatch)
    assert faerbt_an("ausblick", metrik) is True
