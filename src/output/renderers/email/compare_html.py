"""Compare-Email HTML-Renderer v2 (Issue #1110).

Pure Function ``render_compare_html()`` — analog zu ``html.py`` (Trip-Mail).

v2-Layout (loest Score/Winner-Vertrag aus #253 ab, s. #1108):
- Kein Score/Ranking/Winner-Card mehr — Orte in der vom Nutzer konfigurierten
  Preset-Reihenfolge (Issue #1359 Scheibe 2, `location_render_order`; loest die
  alphabetische Sortierung des PO-Updates 2026-07-08 ab).
- Uebersichtstabelle: Metriken als Zeilen x Orte als Spalten, inkl. Warn-Zeile
  mit Kuerzel-Chips je Ort (``CV2_METRICS``). KEIN Best-Wert-Highlight (Adversary
  F001, PO-Entscheidung) -- Zellfaerbung ausschliesslich ueber die Risk-Skala.
- Warn-Lead-Block (Akzent-Bar) nur wenn mindestens ein Ort eine amtliche
  Warnung hat.
- Stundentabellen fuer ALLE Orte (nicht nur Top-N), mit Langform-Warn-Streifen
  (wiederverwendet ``render_official_alerts_html``, ADR-0011).
- Inline-CSS only (Outlook-kompatibel), kein CSS-Grid/Flexbox.
- ``@media (max-width: 480px)`` Block fuer Mobile-Layout (Header-Stats).

SPEC: docs/specs/modules/issue_1110_compare_mail_v2.md
"""
from __future__ import annotations

import html as _html
from datetime import date, datetime, timezone
from functools import partial
from typing import Optional
from zoneinfo import ZoneInfo

from app.ampel import (
    ampel_mit_bezug, bezug_fuer, faerbt_an, resolve_ampel, vorlage_label_schluessel,
)
from app.metric_catalog import AMPEL_METRIC_IDS, aggregation_label, get_metric
from app.metric_catalog import form as katalog_form
from app.models import Corridor, ThunderLevel
from app.profile import ActivityProfile
from app.thunder_scale import mit_luecke, thunder_label
from app.user import ComparisonResult, LocationResult
from i18n import Lang, t, tn
from i18n.format import fmt_date_numeric, fmt_weekday
from output.renderers.compare_hourly_metric_ids import (
    HOURLY_MERGE_ONLY_METRIC_IDS, hourly_selectable_metric_ids,
    resolve_hourly_metrics,
)
from output.renderers.email.design_tokens import (
    FONT_DATA, FONT_UI, G_ACCENT, G_ALERT_L2, G_ALERT_L3, G_ALERT_L4,
    G_BOX_WARNING_BG, G_INK, G_INK_FAINT, G_INK_MUTED, G_PAPER, G_SUCCESS,
    G_WARNING, WEB_FONT_LINK, tone_css,
)
from output.renderers.email.outlook import (
    _outlook_row, _thunder_band, render_outlook_table,
)
from output.metric_format import (
    NO_VALUE, darstellung, format_value, hat_luecke, mit_einheit, precip_type_label, round_text,
    severity_for,
)
from output.renderers.email.helpers import mit_windrichtung
from output.renderers.telegram_blocks import mit_richtung, tabellen_zelle
from services.windrichtung import zeilen_wert_kmh
from utils.geo import degrees_to_compass
from utils.timezone import (
    UTC, first_resolvable_tz, local_dt, local_hour, local_stamp, location_tz, tz_abbrev,
)
from output.renderers.alert.official_alerts import (
    OfficialAlertNotice, _alert_text, _level_word, official_alert_source_label,
    render_official_alerts_html, render_warn_block,
)
from services.official_alerts.models import comparable_level


# ---------------------------------------------------------------------------
# Risk-Skala + Metrik-Katalog (1:1 aus docs/design-requests/compare_mail_v2/
# screen-compare-email-v2.jsx uebernommen)
# ---------------------------------------------------------------------------

# Issue #1377 Scheibe B2: Compare-lokales Ampel-Vokabular (ok/caution/warn/danger)
# ist 1:1 kompatibel zum kanonischen (green/yellow/orange/red), das
# `severity_for()` liefert. Die Uebersetzung geschieht direkt in jeder
# `_sev_*`-Funktion (`_LEVEL_TO_COMPARE`, s.u.) -- ein zweiseitiges
# Uebersetzungs-Dict an den Aufrufstellen entfaellt, weil dort inzwischen
# ausschliesslich das kanonische Vokabular ankommt (`severity_for` direkt an
# `tone_css` durchgereicht).
_LEVEL_TO_COMPARE = {"green": "ok", "yellow": "caution", "orange": "warn", "red": "danger"}
_COMPARE_TO_LEVEL = {v: k for k, v in _LEVEL_TO_COMPARE.items()}


def _to_compare(level: str | None) -> str | None:
    """Kanonisches `severity_for`-Level -> Compare-lokales Vokabular.

    Issue #1377 Scheibe B2 (harte Vorgabe): KEIN `.get(level, "ok")`-Rueckfall
    -- `None` ("keine Aussage", z.B. Metrik ohne Katalog-Schwellen) bleibt
    `None` und wird NIE stillschweigend zu "ok"/gruen. Aufrufer behandeln
    `None` wie "ok" (keine Toenung), s. `_render_overview_row`/`_render_hour_row`.
    """
    return _LEVEL_TO_COMPARE[level] if level is not None else None


# Issue #1214 Scheibe 2: Zell-Toenung stammt aus der zentralen tone_css-Palette
# (design_tokens), nicht mehr aus einem lokal duplizierten Mapping. _RISK_CELL
# bleibt als abgeleiteter Kompat-Alias erhalten (registrierte Konsumenten +
# Regressionstest test_official_alert_badge_color.py locken diese Werte); es ist
# ab jetzt nur noch eine Ableitung von tone_css, keine eigene Farbquelle mehr.
_RISK_CELL = {
    "caution": tone_css("yellow"),
    "warn": tone_css("orange"),
    "danger": tone_css("red"),
}
_INFO_CELL = ("#dde8f3", "#1e3a5f")

# Issue #1056 v2.0: Warn-Chip-Zellfarbe je amtlicher Warnstufe (bg-Tint, fg) --
# eigene Map, harmonisch zu den Badge-Rand-Farben, NICHT die Metrik-Palette
# _RISK_CELL (die bleibt fuer Temp/Wind/etc. unveraendert).
_ALERT_LEVEL_CELL = {
    1: ("#dbeadd", G_SUCCESS),
    2: ("#f2e4b0", G_ALERT_L2),
    3: ("#f4d3c6", G_ALERT_L3),
    4: ("#e4d7f5", G_ALERT_L4),
}


# Issue #2792 S1c-1: jede `_sev_*` bekommt das aufgeloeste Ampel-Objekt als
# Pflicht-Schluesselwort; gebunden wird es je Rendern in `build_cv2_metrics`/
# `build_hour_metrics` (keine Modulliste mit eingebackener Ampel, AC-20).
def _sev_temp(v: float, *, ampel: dict) -> str:
    # Issue #1377 Scheibe B2: Hitze- UND Kaelte-Seite via severity_for statt
    # der bisherigen rein hitzeseitigen Handschwelle. Bewusst gewollte Folge:
    # die Kaelte-Seite (z.B. -6°C -> "warn") wird in der Vergleichsmatrix
    # jetzt erstmals sichtbar, identisch zum Trip-Briefing.
    return _to_compare(severity_for("temperature", v, ampel=ampel))


def _sev_wind(v: float, *, ampel: dict) -> str:
    # Issue #1214 Scheibe 2 (Wind-Schwellen-Angleichung, AC-3): via
    # severity_for statt der bislang hartcodierten >40/>30/>20. Sichtbare,
    # bewusst gewollte Folge: 45 km/h zeigt jetzt gelb (caution) statt rot
    # (danger) — identisch zum Trip-Briefing (helpers.ampel_level).
    return _to_compare(severity_for("wind", v, ampel=ampel))


def _sev_gust(v: float, *, ampel: dict) -> str:
    # Issue #1377 Scheibe B2: via severity_for statt hartcodierter
    # Handschwellen. Grenz-Inklusivitaet: `>=` ab EINSCHLIESSLICH der
    # Schwelle -- genau 30 km/h faerbt "caution" statt "ok".
    return _to_compare(severity_for("gust", v, ampel=ampel))


def _sev_rain(v: float, *, ampel: dict) -> str:
    return _to_compare(severity_for("precipitation", v, ampel=ampel))


def _sev_uv(v: float, *, ampel: dict) -> str:
    return _to_compare(severity_for("uv_index", v, ampel=ampel))


def _sev_pop(v: float, *, ampel: dict) -> str:
    return _to_compare(severity_for("rain_probability", v, ampel=ampel))


def _sev_visibility(v: float, *, ampel: dict) -> str:
    """v in Metern -- niedrige Sicht ist kritischer (<2000/<1000/<500m via
    severity_for statt der bisherigen <5000/<3000/<1000m)."""
    return _to_compare(severity_for("visibility", v, ampel=ampel))


def _sev_windrichtung(loc: LocationResult, *, ampel: dict) -> Optional[str]:
    """Issue #3228: Windrichtungs-Zelle des Ortes nach dem hoechsten
    ``wind_unerwuenscht_kmh`` der Stunden (live aus ``hourly_data``). Orte
    haben keine Fahrtrichtung: geerbtes ``gegenwind`` ergibt keinen Wert."""
    werte = [w for dp in loc.hourly_data or ()
             if (w := zeilen_wert_kmh(ampel, dp)) is not None]
    return _to_compare(severity_for("wind_direction", max(werte), ampel=ampel)) if werte else None


def _sev_mit_richtung(sev_level: Optional[str], dp, *, ampel: dict) -> Optional[str]:
    """Issue #3228 (Merge): Wind-Zelle mit Kompass = hoehere der beiden Stufen."""
    wert = zeilen_wert_kmh(ampel, dp)
    if wert is None:
        return sev_level
    return _to_compare(mit_windrichtung(
        _COMPARE_TO_LEVEL.get(sev_level), {"_wind_unerwuenscht_kmh": wert}, ampel=ampel))



# Issue #1474/#2666: LOW/MED/HIGH-Woerter aus der geteilten Quelle
# (``thunder_scale.thunder_label``, je Sprache) -- NUR NONE bleibt lokal (der
# Platzhalter ``NO_VALUE`` statt "kein", Issue #1670). Wochentage kommen aus ``i18n.format.fmt_weekday``.
# Issue #1491: die Ordnung stammt jetzt aus der EINEN geteilten Zuordnung
# (metric_format.thunder_ampel_band) statt aus einem eigenen Woerterbuch --
# uebersetzt ueber dieselbe _LEVEL_TO_COMPARE-Palette wie die anderen
# Ampel-Metriken (green->ok, yellow->caution, orange->warn, red->danger).
# Aussehen des Ortsvergleichs bleibt dadurch unveraendert (Spec AC-7).


def _fmt_deg(v) -> str:
    # Issue #3707: gerundete Null ohne Vorzeichen ("0°" statt "-0°").
    return f"{round_text(v)}°" if v is not None else NO_VALUE


def _fmt_kmh(v) -> str:
    return f"{v:.0f}" if v is not None else NO_VALUE


def _fmt_rain(v) -> str:
    return f"{v:.1f}" if v else "·"


def _fmt_uv(v) -> str:
    return f"{v:.0f}" if v is not None else NO_VALUE


def _fmt_pop(v) -> str:
    return f"{v:.0f}%" if v is not None else NO_VALUE


def _fmt_visibility(v) -> str:
    # Issue #1237 (AC-2): nur der Zahlenwert -- die Einheit steht in der
    # Einheiten-Legende unter den Stundentabellen (analog Trip-Briefing).
    return f"{v / 1000:.1f}" if v is not None else NO_VALUE


def _fmt_thunder(
    v, hail: Optional[bool] = None, signals: Optional[list[str]] = None,
    *, lang: Lang = "de", luecke: bool = False,
) -> str:
    """Gewitterstufen-Label des Ortsvergleichs.

    Issue #1475 Nachbesserung (Punkt 5a): ``hail`` ist ADDITIV mit Default
    ``None`` — Alt-Aufrufer mit EINEM Argument bleiben zeichengleich
    (``format_hail_note(None)`` liefert nichts). Nur bei bestaetigtem Hagel
    (``True``) haengt der rein deskriptive Zusatz an (ADR-0007, kein Rat).
    Die Stufe ``v`` selbst wird davon NIE beeinflusst (AC-10).

    Issue #1680 S1: ``signals`` (die tragenden Zutaten der Stufe) ist aus
    demselben Grund ein DRITTER Parameter mit Default ``None`` und steht VOR
    dem Hagel-Hinweis. 🔴 Der Zusatz gehoert weiterhin bewusst NICHT in den
    Rumpf, sondern bleibt an der AUFRUFSTELLE: diese Funktion speist ueber
    ``_HOUR_FMT_OVERRIDES["thunder"]`` AUCH die Compare-Stundentabelle, und
    jede Stundenzeile muss die Zutat IHRES EIGENEN Datenpunkts nennen (S3
    AC-9) -- ein Rumpf-Zusatz koennte das gar nicht unterscheiden und wuerde
    zugleich die Uebersichtszeile mitveraendern (S3 AC-14).

    Issue #1680 S3: die Compare-Stundentabelle uebergibt den dritten Parameter
    ab jetzt (``_render_hour_row()`` unten, Klartext-Pendant
    ``comparison.render_comparison_text()``). Der Scheibe-1-Entscheid "die
    Stundentabelle bleibt unveraendert" (dortiges AC-11) ist mit PO-Entscheid
    vom 2026-08-13 abgeloest -- der Satz oben stand bis dahin hier und
    behauptete das Gegenteil des heutigen Codes.

    Issue #3903: ``luecke`` = Gewitterdaten fehlen, ``?`` nach ``mit_luecke``.
    """
    if v is None and not luecke:
        return NO_VALUE
    key = "NONE" if v is None else v.value if hasattr(v, "value") else str(v)
    label = (
        NO_VALUE if key == "NONE"
        else thunder_label(key, lang=lang, default=NO_VALUE)
    )
    from output.metric_format import format_hail_note, thunder_signal_label
    teile = [label]
    if signals:
        teile.append(", ".join(thunder_signal_label(s, lang=lang) for s in signals))
    note = format_hail_note(hail, lang=lang)
    return mit_luecke(" · ".join(teile), luecke, f" · {note}" if note else "")


def _sev_thunder(v, *, ampel: dict):
    # Issue #2792 S1c-4b (AC-5/AC-19 c): Gewitterfarbe aus der zentralen
    # Abbildung `thunder_color` mit der Preset-Ampel -- „keins" ist jetzt
    # gruen wie in der Trip-Tabelle (die fruehere Sonderregel „NONE
    # unmarkiert", #1491, ist damit abgeloest).
    return _to_compare(_thunder_band(v, ampel=ampel))


def _sev_rain_safe(v, *, ampel: dict) -> str:
    return _sev_rain(v or 0.0, ampel=ampel)


# Woerter aus dem Katalog ``vergleich.niederschlagsart.*`` (Issue #2666);
# seit #3139 geteilt ueber ``output.metric_format.precip_type_label``.

def _fmt_precip_type(v, *, lang: Lang = "de") -> str:
    """Niederschlagsart-TAGESWERT (Issue #1324): PrecipType-Enum -> Wort in
    ``lang``, analog ``_fmt_thunder``. Wortquelle: ``precip_type_label``
    (Issue #3139)."""
    return precip_type_label(v, lang=lang)


def fmt_word_cell(fmt, value, lang: Lang, hail=None, signals=None, luecke: bool = False) -> str:
    """Zelltext ueber ``fmt``; die zwei Wort-Formatierer bekommen ``lang``
    (Gewitter zusaetzlich Hagel/Zutaten/Luecke), alle anderen bleiben Zahlen."""
    if fmt is _fmt_thunder:
        return fmt(value, hail, signals, lang=lang, luecke=luecke)
    if fmt is _fmt_precip_type:
        return fmt(value, lang=lang)
    return fmt(value)


def _fmt_visibility_overview(v) -> str:
    """Sicht-TAGESWERT der Uebersichts-Matrix (Issue #1285).

    Nutzt die bestehende Compare-Darstellung (`_fmt_visibility`: Meter -> km,
    eine Nachkommastelle) und haengt die Einheit an -- anders als die
    Stundentabelle hat die Uebersicht keine Einheiten-Legende unter sich, in
    der "km" sonst stuende. Der zugrundeliegende Wert bleibt der Trip-Wert in
    Metern (AC-15), nur die Anzeige ist compare-typisch.
    """
    return f"{_fmt_visibility(v)} km" if v is not None else NO_VALUE


# Issue #1214 Scheibe 2: "metric_id" verweist auf den Katalog-Eintrag
# (metric_catalog._METRICS) und ist die dokumentierte Verbindung fuer die
# Konsolidierung. In dieser Scheibe wird nur wind ueber severity_for/Katalog
# gefahren (Wind-45-Fix); die uebrigen Severity-/Format-Helfer bleiben lokal,
# weil der Katalog fuer sie KEINE aequivalenten display_thresholds/decimals
# bereitstellt (s. Report-Auffaelligkeit) und ein Umstellen sonst still das
# Rendering aendern wuerde. Die metric_id-Felder bereiten Scheibe 3+ vor.
#
# Issue #1285: precip_sum/pop_max/thunder_max/visibility_min sind NEU -- ihre
# Auswahl wurde bis 2026-07-16 STILL verworfen, weil es die Zeile gar nicht
# gab. "fmt" (optional) ersetzt die Zahl+Einheit-Standardformatierung
# `_fmt_metric` -- noetig fuer Nicht-Zahlwerte (Gewitter ist ein
# ThunderLevel-Enum und kracht in `f"{value:.0f}"` mit TypeError) und fuer die
# m->km-Umrechnung der Sicht. Zeilen OHNE "fmt" verhalten sich unveraendert.
# Issue #1401 Scheibe A2a: JEDE Metrik-Zeile nennt jetzt ihre zentrale
# Wettergroesse ("metric_id", src/app/metric_catalog.py) UND die gezeigte
# Auswertung ("aggregation" -- Schluessel aus deren `summary_fields`). Die
# Paare sind aus dem bereits kuratierten Compare-Katalog
# (output/renderers/compare_metric_catalog.py) uebernommen, nicht neu erfunden.
# Vollstaendig haelt die Verknuepfung der Waechter
# tests/unit/test_compare_mail_metric_link_completeness.py -- er schlaegt an,
# sobald eine neue Zeile ohne Verknuepfung dazukommt (Bug-Typ #1296/#1324).
# Issue #1401 Scheibe A2b: das getippte "label" ist ENTFALLEN -- die
# Beschriftung wird zur Renderzeit aus dem Register abgeleitet
# (`derive_row_labels`, s.u.). Nur die Warn-Zeile traegt weiter einen festen
# Text, weil sie keine Wettergroesse ist.
# Issue #1848 Scheibe B: "unit" und "decimals" sind aus demselben Grund
# ENTFALLEN -- das Register fuehrt beide je MetricDefinition, dieselbe
# Ableitung (`derive_row_labels`) haengt sie an die Zeilen-Kopie. Getippt
# bleiben hier nur noch die Angaben, die es im Register NICHT gibt: welche
# Zeilen existieren, ihre Reihenfolge, "aggregation", "sev" und die drei
# "fmt"-Ausnahmen fuer Nicht-Zahlwerte bzw. die m->km-Umrechnung.
# Issue #2792 S1c-1 (AC-20): ``CV2_ZEILEN`` ist nur noch die STRUKTUR; die
# "sev"-Funktionen sind ungebunden (Pflicht-``ampel``). Gerendert wird
# ausschliesslich ueber ``build_cv2_metrics(ampel=...)``, je Rendern neu.
CV2_ZEILEN = [
    {"key": "warn", "label": "Amtliche Warnungen", "kind": "warn",
     "label_key": "vergleich.zeile.amtliche_warnungen"},
    {"key": "temp_max", "metric_id": "temperature", "aggregation": "max",
     "sev": _sev_temp},
    {"key": "wind_max", "metric_id": "wind", "aggregation": "max",
     "sev": _sev_wind},
    {"key": "precip_sum", "metric_id": "precipitation", "aggregation": "sum",
     "sev": _sev_rain},
    {"key": "pop_max", "metric_id": "rain_probability", "aggregation": "max",
     "sev": _sev_pop},
    {"key": "thunder_max", "metric_id": "thunder", "aggregation": "max",
     "fmt": _fmt_thunder, "sev": _sev_thunder},
    {"key": "sunny_hours", "metric_id": "sunshine", "aggregation": "sum"},
    {"key": "cloud_avg", "metric_id": "cloud_total", "aggregation": "avg"},
    {"key": "uv_max", "metric_id": "uv_index", "aggregation": "max",
     "sev": _sev_uv},
    {"key": "visibility_min", "metric_id": "visibility", "aggregation": "min",
     "fmt": _fmt_visibility_overview, "sev": _sev_visibility},
    {"key": "snow_depth_cm", "metric_id": "snow_depth", "aggregation": "max"},
    {"key": "snow_new_cm", "metric_id": "fresh_snow", "aggregation": "sum"},
    # Issue #1296: vier weitere bis 2026-07-17 STILL verworfene Zeilen (analog
    # #1285). freezing_level ohne "sev" (kein AC verlangt Faerbung, s. Spec
    # Known Limitations). Issue #1377 Scheibe B2: temp_min bekommt
    # jetzt ebenfalls "sev" (_sev_temp) -- der Katalog fuehrt fuer
    # "temperature" seit Scheibe A beidseitige Schwellen (Hitze UND Kaelte),
    # `severity_for` wertet beide Richtungen aus und liefert fuer einen
    # Tiefstwert automatisch die Kaelte-Seite. Ohne diese Verdrahtung bliebe
    # die Kaelte-Warnung in der Vergleichsmatrix unsichtbar (AC-5).
    {"key": "temp_min", "metric_id": "temperature", "aggregation": "min",
     "sev": _sev_temp},
    {"key": "gust_max", "metric_id": "gust", "aggregation": "max",
     "sev": _sev_gust},
    # Issue #1585: die cape_max-Zeile ist ersatzlos entfallen. Ohne das zeigte
    # ein Alt-Vergleich ohne gespeicherte `active_metrics` (= kein Filter)
    # weiterhin eine CAPE-Zeile -- am Renderer gemessen, nicht vermutet.
    {"key": "freezing_level", "metric_id": "freezing_level",
     "aggregation": "min"},
    # Issue #1324: zehn weitere additive Zeilen (keine Severity-Faerbung, s.
    # Spec Known Limitations). Klasse A (Renderer-ID = LocationResult-Feld):
    {"key": "wind_direction_avg", "metric_id": "wind_direction",
     "aggregation": "avg", "sev_loc": _sev_windrichtung},  # #3228
    {"key": "wind_chill_min", "metric_id": "wind_chill", "aggregation": "min"},
    {"key": "wind_chill_max", "metric_id": "wind_chill", "aggregation": "max"},
    {"key": "cloud_low_avg", "metric_id": "cloud_low", "aggregation": "avg"},
    {"key": "cloud_mid_avg", "metric_id": "cloud_mid", "aggregation": "avg"},
    {"key": "cloud_high_avg", "metric_id": "cloud_high", "aggregation": "avg"},
    # Klasse B (Live-Aggregat ueber _DAILY_AGGREGATE_FIELD):
    {"key": "humidity_avg", "metric_id": "humidity", "aggregation": "avg"},
    {"key": "dewpoint_avg", "metric_id": "dewpoint", "aggregation": "avg"},
    {"key": "pressure_avg", "metric_id": "pressure", "aggregation": "avg"},
    {"key": "precip_type", "metric_id": "precip_type", "aggregation": "max",
     "fmt": _fmt_precip_type},
    {"key": "snowfall_limit", "metric_id": "snowfall_limit",
     "aggregation": "min"},
]


# Issue #1106: ersetzt _HOUR_COLUMNS -- 9 konfigurierbare Wert-Spalten,
# kanonische Reihenfolge (AC-8). "Zeit" ist keine Metrik hier, sondern fest
# verdrahtete erste Spalte in _render_hour_row/_render_hour_table.
#
# Issue #1401 Scheibe A2b: kein getipptes "label" mehr -- die Spaltenueberschrift
# UND die Einheiten-Legende darunter kommen aus `derive_row_labels()`.
#
# Issue #1406 Scheibe B: die Spaltenliste wird nicht mehr getippt, sondern aus
# dem zentralen Register ABGELEITET (`hourly_selectable_metric_ids()`) --
# abzueglich des Merge-Signals Windrichtung (keine eigene Spalte) und der
# ausdruecklich ausgenommenen Groessen (AC-11, `HOURLY_EXCLUDED_METRIC_IDS`,
# seit #3819 aus dem Katalog abgeleitet: ``stellen_sperre(., "hourly", .)``).
# Damit gibt es keine zehnte Handkopie des Vokabulars mehr.
#
# Formatierung: Standard ist der geteilte, katalog-getriebene
# `format_value(metric_id, wert, style="bare")` -- reine Zahl ohne Einheit,
# weil die Einheit in der Legende unter der Tabelle steht. Die
# `_HOUR_FMT_OVERRIDES` unten halten NUR die Faelle, in denen die
# Compare-Stundendarstellung bewusst abweicht: die beiden Enum-Groessen
# (Gewitter/Niederschlagsart lassen sich nicht runden) und die sechs
# historischen Darstellungen der Bestandsspalten, die zeichengleich bleiben
# muessen (AC-4).
_HOUR_FMT_OVERRIDES = {
    "temperature": _fmt_deg,
    "wind_chill": _fmt_deg,
    "wind": _fmt_kmh,
    "gust": _fmt_kmh,
    "precipitation": _fmt_rain,
    "uv_index": _fmt_uv,
    "rain_probability": _fmt_pop,
    "visibility": _fmt_visibility,
    "thunder": _fmt_thunder,       # Enum -- nicht generisch rundbar
    "precip_type": _fmt_precip_type,  # Enum -- dito
}
# Abweichende Ampel-Formeln; OB eine Spalte faerbt, entscheidet allein
# ``faerbt_an("orte_stunden", …)`` (#3260 S3c).
_HOUR_SEV_OVERRIDES: dict[str, object] = {
    "precipitation": _sev_rain_safe,  # None/0 sollen dieselbe Stufe liefern
    "thunder": _sev_thunder,          # Enum statt Zahl
}


def _make_hour_fmt(metric_id: str):
    """Generischer Zellen-Formatierer einer Stundenspalte (Named Factory statt
    Inline-Closure -- eine Funktion je Groesse, kein Spaetbindungs-Fehler)."""
    def fmt(value) -> str:
        return format_value(metric_id, value, style="bare")
    return fmt


def _make_hour_sev(metric_id: str):
    """Generische Ampel einer Stundenspalte -- dieselbe Formel wie im Trip
    (`severity_for`), uebersetzt ins Compare-Vokabular. Ungebunden wie die
    `_sev_*` (Pflicht-``ampel``), gebunden in `build_hour_metrics`."""
    def sev(value, *, ampel: dict):
        return _to_compare(severity_for(metric_id, value, ampel=ampel))
    return sev


def _mit_ampel(zeilen: list[dict], *, ampel: dict) -> list[dict]:
    """Zeilen-Kopien, deren "sev" an DIESE Ampel gebunden ist (Issue #2792
    S1c-1, AC-20): je Rendern neu, keine Zustandsuebernahme zwischen Abos."""
    return [
        {**z, **{k: partial(z[k], ampel=ampel) for k in ("sev", "sev_loc") if k in z}}
        for z in zeilen
    ]


def build_cv2_metrics(*, ampel: dict) -> list[dict]:
    """Uebersichts-Zeilen (``CV2_ZEILEN``) mit an ``ampel`` gebundener Farbe.
    Issue #2799 S7a1: Zeilen ohne eigene "sev" erhalten die generische Stufe,
    wenn ``faerbt_an("orte_uebersicht", …)`` (zur Renderzeit gelesen).
    Issue #2799 S7b2d2: nach der Ortshoehe bewertete Grenzen erhalten statt
    "sev" den Zeilenschluessel ``bezug_loc`` (Text und Stufe je Ort)."""
    from app.ampel import faerbt_an
    zeilen = [
        {**z, "bezug_loc": partial(_bezug_loc, metric_id=z["key"], ampel=ampel)}
        if _bezug_aktiv(z["key"], ampel=ampel)
        else {**z, "sev": _make_hour_sev(z["metric_id"])}
        if "sev" not in z and "sev_loc" not in z
        and faerbt_an("orte_uebersicht", z.get("metric_id")) else z
        for z in CV2_ZEILEN
    ]
    return _mit_ampel(zeilen, ampel=ampel)


def build_hour_metrics(*, ampel: dict) -> list[dict]:
    """Stunden-Spalten (``_hour_zeilen``) mit an ``ampel`` gebundener Farbe."""
    return _mit_ampel(_hour_zeilen(), ampel=ampel)


def _hour_zeilen() -> list[dict]:
    """STRUKTUR der Stundenspalten; "sev" ungebunden (Pflicht-``ampel``)."""
    rows: list[dict] = []
    for metric_id in hourly_selectable_metric_ids():
        if metric_id in HOURLY_MERGE_ONLY_METRIC_IDS:
            continue
        metric = get_metric(metric_id)
        row = {
            "key": metric.dp_field,
            "metric_id": metric_id,
            "fmt": _HOUR_FMT_OVERRIDES.get(metric_id) or _make_hour_fmt(metric_id),
        }
        # Ohne Ampel-Schwellen KEINE Ampel verdrahten -- sonst uebersetzte
        # "keine Aussage" in ein stilles Gruen (tests/tdd/
        # test_compare_katalog_schwellen.py). Entscheidung einzig ueber
        # ``faerbt_an`` (#3260 S3c), keine zweite Liste; Gewitter (Enum) und
        # Niederschlag tragen ihre eigene Formel aus ``_HOUR_SEV_OVERRIDES``.
        sev = _HOUR_SEV_OVERRIDES.get(metric_id)
        if sev is None and faerbt_an("orte_stunden", metric_id):
            sev = _make_hour_sev(metric_id)
        if sev is not None:
            row["sev"] = sev
        rows.append(row)
    return rows


def derive_row_labels(
    rows: list[dict], form: str = "short", *, lang: Lang = "de",
) -> list[dict]:
    """Issue #1401 Scheibe A2b: Beschriftung der Mail-Tabellenzeilen aus dem
    zentralen Wetter-Namensregister ableiten statt sie zu tippen.

    Issue #1453 (PO-Regel "Form folgt Platz"): dieselbe Ableitung liefert ZWEI
    Formen, je nachdem wieviel Platz die Zielstelle hat --

    * ``form="short"`` (Vorgabe): die englische Fachkurzform ``col_label``.
      Das ist die Stundentabelle (bis 22 Spalten, harte Platzgrenze) und die
      Einheiten-Legende darunter.
    * ``form="long"``: der ausgeschriebene deutsche Registername ``label_de``.
      Das ist die Uebersichtstabelle (Zeilenkopf, praktisch unbegrenzt Platz)
      -- im HTML-Teil wie im Klartext-Teil derselben Mail.

    Kommt dieselbe Form innerhalb der uebergebenen (= aktuell sichtbaren)
    Zeilenmenge mehrfach vor, waeren die Zeilen ununterscheidbar -- dann haengt
    jede betroffene Zeile ihre Auswertung an. Der Zusatz folgt der Form: kurz
    der rohe Auswertungsschluessel ("Temp max"), lang die deutsche Auswertung
    ``aggregation_label_de`` ("Temperatur Maximum") -- genau wie im bereits
    deutschen 3-Tages-Ausblick (``compare_outlook_metric_ids.py:110-115``).

    Zeilen ohne ``metric_id`` (Warn-Zeile) behalten ihren festen Text.
    Rueckgabe sind KOPIEN -- die Modul-Konstanten bleiben unberuehrt.

    Issue #1848 Scheibe B: dieselbe Ableitung liefert zusaetzlich ``unit`` und
    ``decimals`` aus derselben ``MetricDefinition``, aus der schon die
    Beschriftung kommt. ``CV2_METRICS`` tippt beides nicht mehr; die Leseseite
    (``_render_overview_row`` -> ``_fmt_metric``) liest sie unveraendert aus
    der Zeile, merkt von der Umstellung also nichts. Fuer die drei Zeilen mit
    eigenem ``fmt`` (Gewitter, Sicht, Niederschlagsart) werden die Felder aus
    Konsistenz mitgeliefert, ihr ``fmt``-Zweig ruft ``_fmt_metric`` aber gar
    nicht auf -- dort ist die Ableitung ohne beobachtbare Wirkung.

    Ein unbekannter ``form``-Wert ist ein ``ValueError``, KEIN stiller Rueckfall
    auf die Kurzform (Adversary F001, #1453). Begruendung ist ein Muster, das in
    dieser Sitzung viermal auftrat: ein fehlender oder unbekannter Parameter
    faellt lautlos auf einen Standardwert zurueck, und die Mail sieht danach
    plausibel aus, obwohl sie das Falsche zeigt -- ``build_token_line()`` ohne
    ``profile`` (Wintersport-Token erschienen nie, #1450),
    ``render_compare_html()`` ohne ``hourly_metrics`` (Vorschau zeigte immer
    alle Spalten), ``_visible_hour_metrics(None)`` als "alle Spalten" (haette
    Bestandsvergleiche ungefragt von 9 auf 22 Spalten springen lassen). Ein
    Tippfehler ("Long", "lang") wuerde hier die ganze Uebersichtstabelle
    unbemerkt wieder englisch beschriften -- genau die Regression, die diese
    Lieferung behebt. Deshalb laut scheitern.
    """
    if form not in ("short", "long"):
        raise ValueError(
            f"derive_row_labels: unbekannte Namensform {form!r} -- zulaessig "
            f"sind nur 'short' (englische Kurzform, Stundentabelle) und 'long' "
            f"(ausgeschriebener deutscher Registername, Uebersichtstabelle)"
        )
    lang_long = form == "long"  # Issue #2666: ``lang`` ist jetzt die Sprache

    def _base(row: dict) -> str:
        if not row.get("metric_id"):
            return t(row["label_key"], lang) if row.get("label_key") else row.get("label", "")
        metric = get_metric(row["metric_id"])
        return metric.label(lang) if lang_long else metric.col_label

    labels = [_base(row) for row in rows]
    mehrfach = {label for label in labels if labels.count(label) > 1}
    out = []
    for row, label in zip(rows, labels):
        if label in mehrfach and row.get("aggregation"):
            zusatz = row["aggregation"]
            if lang_long:
                zusatz = aggregation_label(zusatz, lang) or zusatz
            label = f"{label} {zusatz}"
        abgeleitet: dict = {}
        if row.get("metric_id"):
            metric = get_metric(row["metric_id"])
            abgeleitet = {"unit": metric.unit, "decimals": metric.decimals}
        out.append({**row, "label": label, **abgeleitet})
    return out


# Issue #2792 S1c-4b (AC-24, ADR-0106): die Korridor-mark-Markierung (#1231
# Slice 7, #1425) ist abgeschaltet -- die Ampel ist die einzige Bewertung,
# die markierten Bereiche stehen per Migration in der Ampel. ``corridors=``
# bleibt an ``render_compare_html`` als ignoriertes Argument.


# ---------------------------------------------------------------------------
# Warn-Kürzel-Mapping (dünner Anzeige-Layer über OfficialAlert.hazard)
# ---------------------------------------------------------------------------

def _warn_short(alert, lang: Lang = "de") -> tuple[str, str]:
    """(Kuerzel-Text, Severity) je hazard. Fallback: alert.label ungekuerzt."""
    if alert.hazard == "extreme_heat":
        return t("vergleich.warnchip.hitze", lang), "warn"
    if alert.hazard == "wildfire_risk":
        sev = {2: "caution", 3: "warn", 4: "danger"}.get(alert.level, "warn")
        return t("vergleich.warnchip.brand", lang, stufe=alert.level), sev
    if alert.hazard == "access_ban":
        return t("vergleich.warnchip.zugang", lang), "caution"
    if alert.hazard == "flood":
        sev = {2: "caution", 3: "warn", 4: "danger"}.get(alert.level, "warn")
        return t("vergleich.warnchip.hochwasser", lang), sev
    if alert.hazard == "avalanche":
        sev = {2: "caution", 3: "warn", 4: "danger"}.get(alert.level, "warn")
        return t("vergleich.warnchip.lawine", lang), sev
    if alert.hazard == "avalanche_bulletin":
        # Issue #1441: Originalstufe 1-5 (ersatzweise `level`), jede Stufe explizit
        # -- Stufe 5 nie schwaecher als 4, Stufe 1 eine Info.
        stufe = alert.native_level if alert.native_level is not None else alert.level
        sev = {1: "info", 2: "caution", 3: "warn", 4: "danger", 5: "danger"}.get(stufe, "danger")
        return t("vergleich.warnchip.lawine_stufe", lang, stufe=stufe), sev
    # Issue #2668: ausser Deutsch der Anzeige-Titel der amtlichen Warnung (Sprachblock).
    return _alert_text(alert, lang), "info"


def _dedup_alerts(alerts: list) -> list:
    """Duenner Wrapper um die kanonische Dedup-Quelle `dedupe_official_alerts`
    (Issue #1217/#1218): Uebersichts-Chip und Pro-Ort-Streifen nutzen dieselbe
    Gruppierung `(region_label or label, hazard)` + hoechste Stufe."""
    from output.renderers.alert.official_alerts import dedupe_official_alerts

    return [a for a, _ in dedupe_official_alerts([(a, []) for a in alerts])]


def _render_warn_cell(alerts: list, lang: Lang = "de") -> str:
    """Warn-Zellen-Inhalt: gestapelte Kuerzel-Chips oder '—' bei keiner Warnung.

    Block-Divs statt Flexbox (Outlook-fest, AC-8) -- stapeln sich von selbst.
    """
    if not alerts:
        return f'<span style="color:#b8b4a8;font-size:12px;">{NO_VALUE}</span>'
    chips = []
    seen: set[tuple[str, str, str, tuple[str, str]]] = set()
    for alert in alerts:
        short, _sev = _warn_short(alert, lang)
        bg, fg = _ALERT_LEVEL_CELL.get(alert.level, _ALERT_LEVEL_CELL[4])
        # Issue #1451: NAMESPACED Identitaet wie `dedupe_official_alerts` --
        # ohne sie kollabieren Warnungen VERSCHIEDENER Regionen zu einem Chip.
        # Der Namespace-Tag ist Pflicht (F002): ein zufaellig gleicher String
        # zwischen `region_label` der einen und `label` der anderen Warnung
        # darf nicht kollabieren.
        if alert.dedup_id:
            region_ident = ("id", alert.dedup_id)
        elif alert.region_label:
            region_ident = ("region", alert.region_label)
        else:
            region_ident = ("label", alert.label)
        visual_key = (short, bg, fg, region_ident)
        if visual_key in seen:
            continue
        seen.add(visual_key)
        chips.append(
            f'<div style="display:inline-block;font-size:9.5px;font-weight:700;'
            f'letter-spacing:0.01em;padding:2px 6px;margin:1px auto;white-space:nowrap;'
            f'background:{bg};color:{fg};border:1px solid {fg}22;">{_html.escape(short)}</div>'
        )
    return "".join(chips)


# ---------------------------------------------------------------------------
# Uebersichtstabelle (Metriken x Orte)
# ---------------------------------------------------------------------------

# Issue #1285: Uebersichts-Zeilen, deren Tageswert NICHT als gleichnamiges
# LocationResult-Feld vorliegt. (Renderer-Zeilen-Key -> LocationResult-Feld /
# SegmentWeatherSummary-Feld). Beide Quellen tragen denselben Namen, weil das
# LocationResult-Feld exakt das Trip-Aggregat spiegelt.
_DAILY_AGGREGATE_FIELD: dict[str, str] = {
    "precip_sum": "precip_sum_mm",
    "pop_max": "pop_max_pct",
    "thunder_max": "thunder_level_max",
    "uv_max": "uv_index_max",
    "visibility_min": "visibility_min_m",
    # Issue #1296, Klasse B: cape_max/freezing_level haben KEIN LocationResult-
    # Feld (anders als temp_min/gust_max, die ueber den field-is-None-Zweig von
    # _metric_value direkt per getattr(loc, key) gelesen werden) -- der Wert
    # kommt ausschliesslich aus der Live-Ableitung (_daily_summary).
    "cape_max": "cape_max_jkg",
    "freezing_level": "freezing_level_m",
    # Issue #1324, Klasse B: kein LocationResult-Feld, Wert kommt aus der
    # Live-Ableitung (_daily_summary -> SegmentWeatherSummary).
    "humidity_avg": "humidity_avg_pct",
    "dewpoint_avg": "dewpoint_avg_c",
    "pressure_avg": "pressure_avg_hpa",
    "precip_type": "precip_type_dominant",
    "snowfall_limit": "snowfall_limit_m",
}


def _daily_summary(loc: LocationResult):
    """Tages-Aggregat eines Ortes aus ``hourly_data`` (kanonische Trip-Regeln).

    Der Renderer darf sich NICHT darauf verlassen, dass die ComparisonEngine
    gelaufen ist: der Validator-Render-Pfad fuettert denselben Renderer ohne
    Engine (``dict_to_comparison_result()`` -- der frühere zweite Fuetterer --
    ist mit Issue #1727 S5c als toter Code entfernt). Genau dieses Live-Ableiten aus
    ``hourly_data`` macht ``uv_max`` heute schon (Issue #1110); die vier neuen
    Zeilen folgen demselben Muster.
    """
    from services.weather_metrics import summarize_points

    return summarize_points(loc.hourly_data)


def _metric_value(loc: LocationResult, key: str, summary=None):
    field = _DAILY_AGGREGATE_FIELD.get(key)
    if field is None:
        return getattr(loc, key, None)
    # Engine-Wert hat Vorrang; fehlt er (kein Engine-Lauf), live ableiten.
    value = getattr(loc, field, None)
    if value is not None:
        return value
    if summary is None:
        summary = _daily_summary(loc)
    value = getattr(summary, field, None) if summary is not None else None
    if value is None and key == "thunder_max" and loc_thunder_gap(loc, summary):
        return ThunderLevel.NONE  # #3903: die Zeile bleibt stehen und zeigt `?`
    return value


def loc_thunder_gap(loc: LocationResult, summary=None) -> bool:
    """Issue #3903: fehlen die Gewitterdaten dieses Ortes am Berichtstag? Aus
    denselben Stunden wie die Stufe, fuer alle Orte-Ausgaben."""
    if summary is None:
        summary = _daily_summary(loc)
    return bool(getattr(summary, "thunder_gap", False))


def gewitter_bereiche(enabled_metrics, hourly_metrics, outlook_enabled: bool,
                      outlook_metrics) -> tuple[bool, bool]:
    """Issue #3909: (Uebersicht oder Stundenverlauf, Ausblick) tragen Gewitter? Der
    Satz nennt nur Luecken, die dort auch als `?` sichtbar sind (Trip-Regel)."""
    from output.renderers.compare_outlook_metric_ids import ausblick_zeigt_gewitter

    return (enabled_metrics is None or "thunder_max" in enabled_metrics
            or "thunder_level" in (hourly_metrics or ()),
            bool(outlook_enabled and ausblick_zeigt_gewitter(outlook_metrics)))


def gewitter_gezeigt(enabled_metrics, hourly_metrics, outlook_enabled: bool,
                     outlook_metrics) -> bool:
    """Issue #3903: traegt Uebersicht, Stundenverlauf (leer = aus) oder Ausblick
    der Orte Gewitter? Nur dann gehoert der Ausfallsatz in den Bericht."""
    return any(gewitter_bereiche(enabled_metrics, hourly_metrics, outlook_enabled,
                                 outlook_metrics))


def _cv2_katalog_id(metric_id: str) -> Optional[str]:
    """Katalog-ID einer Uebersichtszeile (Zeilenschluessel), sonst ``None``."""
    return next((z.get("metric_id") for z in CV2_ZEILEN if z["key"] == metric_id), None)


def _bezug_aktiv(metric_id: str, *, ampel: dict | None) -> bool:
    """Issue #2799 S7b2d1: Grenze der Orte-Uebersicht nach der Ortshoehe
    bewertet? Die Anzeige bleibt absolut (#3925). S7b2d2: hierher verlegt
    (unterste Schicht, ein Helfer fuer alle Orte-Kanaele)."""
    from app.ampel import AMPEL_RELATIV, faerbt_an

    catalog_id = _cv2_katalog_id(metric_id)
    return (ampel is not None and catalog_id in AMPEL_RELATIV
            and faerbt_an("orte_uebersicht", catalog_id))


def _bezug_zelle(
    loc_result: LocationResult, metric_id: str, lang: Lang, *, ampel: dict,
) -> tuple[Optional[str], Optional[str]]:
    """Issue #3925: (Text, Stufe) einer Grenze, absolut in m ueber Meer („2280 m",
    in jeder ``lang`` gleich); die Stufe rechnet intern relativ zur Ortshoehe.

    Schaerfster Stundenwert nach Ampel, wenn er gelb oder schlechter ist,
    sonst ``tagesgrenze_m`` (dieselbe Zahl wie in SMS und Trip-Telegram).
    Die Stufe gehoert immer zur gezeigten, gerundeten Zahl.
    Ohne Stundenwerte das Aggregat (``_metric_value``), gefiltert nach
    derselben Regel wie ``messwerte``; "kein Wert" -> ``(None, None)``.
    Ohne Marker ``bezug_m`` (Ort ohne Hoehe): Tagesgrenze, Stufe ``None``."""
    from types import SimpleNamespace

    from app.ampel import ampel_schaerfe, ampel_stufe, schlimmster_index
    from output.metric_format import messwerte, tagesgrenze_m

    catalog_id = _cv2_katalog_id(metric_id)
    tageswert = _metric_value(loc_result, metric_id)
    werte = [w for w, _ts in messwerte(catalog_id, loc_result.hourly_data)]
    if not werte:  # Rueckfall Aggregat, "kein Wert" nach derselben Regel
        tag = SimpleNamespace(ts=None, **{get_metric(catalog_id).dp_field: tageswert})
        werte = [w for w, _ts in messwerte(catalog_id, [tag])]
        if not werte:
            return None, None
    grenze = round(tagesgrenze_m(catalog_id, (tageswert,), werte))
    if "bezug_m" not in ampel:
        return f"{grenze} m", None
    wert = round(werte[schlimmster_index(werte, lambda v: ampel_schaerfe(ampel, catalog_id, v))])
    if ampel_stufe(ampel, catalog_id, wert) not in ("yellow", "orange", "red"):
        wert = grenze
    return f"{wert} m", ampel_stufe(ampel, catalog_id, wert)


def _bezug_loc(
    loc: LocationResult, lang: Lang, *, metric_id: str, ampel: dict,
) -> tuple[Optional[str], Optional[str]]:
    """Issue #2799 S7b2d2: (Text, Stufe) der HTML-Zelle mit der Ampel DIESES
    Ortes (Bezug = seine Hoehe); Text und Stufe aus demselben Treffer."""
    return _bezug_zelle(loc, metric_id, lang,
                        ampel=ampel_mit_bezug(ampel, bezug_fuer(loc.location)))


def loc_hail_flag(loc: LocationResult, summary=None) -> Optional[bool]:
    """Issue #1475 Nachbesserung (Punkt 5b): DER EINE Weg, an das Hagel-
    Kennzeichen eines verglichenen Ortes zu kommen — genutzt von der
    HTML-Uebersicht, der Klartext-Fassung und den Ortsvergleich-Kanaelen
    SMS/Telegram (#1481 DRY-Pflicht, keine Parallel-Logik je Kanal).

    Reihenfolge wie bei ``_metric_value``: Engine-Wert am ``LocationResult``
    hat Vorrang, sonst wird aus ``hourly_data`` live abgeleitet (kanonisch
    ueber ``summarize_points``/``hail_priority``).
    """
    value = getattr(loc, "hail_flag", None)
    if value is not None:
        return value
    if summary is None:
        summary = _daily_summary(loc)
    return getattr(summary, "hail_flag", None) if summary is not None else None


def loc_thunder_signals(loc: LocationResult, summary=None) -> Optional[list[str]]:
    """Issue #1680 S1: DER EINE Weg an die Herkunft der Gewitterstufe eines
    verglichenen Ortes — genutzt von HTML-Uebersicht, Klartext und Telegram
    (#1481 DRY-Pflicht, keine Parallel-Logik je Kanal).

    🔴 ANDERS als ``loc_hail_flag``: es gibt KEIN Engine-Feld fuer die
    Herkunft, wohl aber eines fuer die Stufe (``thunder_level_max``, #1285),
    dem ``_metric_value`` Vorrang gibt. Eine blind live abgeleitete Herkunft
    wuerde also eine Stufe aus dem Engine-Lauf mit einer Herkunft aus einer
    ZWEITEN, unabhaengigen Rechnung paaren.

    Deshalb: Traeger NUR, wenn die live abgeleitete Stufe der ANGEZEIGTEN
    gleicht. Sonst ``None`` — lieber keine Angabe als eine, die zu einer
    anderen als der gezeigten Stufe gehoert (ADR-0007, ADR-0048).
    """
    if summary is None:
        summary = _daily_summary(loc)
    if summary is None:
        return None
    signals = getattr(summary, "thunder_level_max_signals", None)
    if not signals:
        return None
    gezeigt = _metric_value(loc, "thunder_max", summary)
    if gezeigt is None or gezeigt != getattr(summary, "thunder_level_max", None):
        return None
    return signals


def _fmt_metric(value, decimals, unit: str) -> str:
    if value is None:
        return NO_VALUE
    # Issue #3707: ohne "-0" und "°" ohne Leerzeichen ("131°"), wie format_value.
    text = round_text(value, decimals if decimals is not None else 0)
    # Issue #3762: Einheiten-Regel nur noch in metric_format.mit_einheit.
    return mit_einheit(text, unit)


# Issue #3039: Groessen mit Einfachform, deren Einfach-Zelle im HTML der
# Ampelpunkt aus `fmt_val` ist (wie im Trip, `indicator_keys`).
# Issue #3156: die Katalog-Menge (eine Quelle, inkl. Regenwahrscheinlichkeit).
_FRIENDLY_AMPEL_METRIC_IDS = AMPEL_METRIC_IDS


def _friendly_overview_html(
    m: dict, value, loc: LocationResult, summary, lang: Lang, *, ampel: dict,
) -> str | None:
    """Einfach-Zelle einer Uebersichtszeile der HTML-Mail (Issue #3039) oder
    ``None`` (= Roh). Wiederverwendung wie im Trip: Ampelpunkt fuer Wind/Boeen/
    Niederschlag/Regenwahrscheinlichkeit und Gewitter ueber ``fmt_val``; Wort/Symbol der uebrigen
    Groessen ueber dieselbe Kette wie der Ausblick (``_friendly_outlook_text``)."""
    from output.renderers.compare_outlook_metric_ids import _friendly_outlook_text
    from output.renderers.email.helpers import fmt_val

    catalog_id = m.get("metric_id")
    if catalog_id is None:
        return None
    if catalog_id in _FRIENDLY_AMPEL_METRIC_IDS:
        col_key = get_metric(catalog_id).col_key
        return fmt_val(
            col_key, value, html=True, format_modes={col_key: "raw"},
            indicator_keys={col_key}, lang=lang, ampel=ampel,
        )
    if catalog_id == "thunder":
        return fmt_val(
            "thunder", value, html=True, format_modes={"thunder": "symbol"},
            row={"_hail_flag": loc_hail_flag(loc, summary),
                 "_thunder_gap": loc_thunder_gap(loc, summary)}, lang=lang, ampel=ampel,
        )
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return _friendly_outlook_text(catalog_id, number, lang)


def _render_overview_row(
    m: dict, locations: list[LocationResult],
    summaries: dict | None = None, lang: Lang = "de",
    *, einfach_fn=None,
) -> str:
    summaries = summaries or {}
    label_cell = (
        f'<td style="text-align:left;padding:8px 5px;font-family:{FONT_UI};'
        f'color:{G_INK_MUTED};font-weight:500;font-size:12px;'
        f'border-right:1px solid #f0ece1;">{_html.escape(m["label"])}</td>'
    )
    cells = [label_cell]
    for loc in locations:
        if m["key"] == "warn":
            content = NO_VALUE if loc.error is not None else _render_warn_cell(_dedup_alerts(loc.official_alerts), lang)
            cells.append(
                f'<td style="text-align:center;padding:7px 5px;vertical-align:middle;'
                f'border-right:1px solid #f0ece1;">{content}</td>'
            )
            continue
        value = (
            None if loc.error is not None
            else _metric_value(loc, m["key"], summaries.get(id(loc)))
        )
        sev_fn = m.get("sev")
        sev_level = sev_fn(value) if (sev_fn and value is not None) else None
        if m.get("sev_loc") and value is not None:  # #3228: Wert je Ort
            sev_level = m["sev_loc"](loc)
        # #3925: Text absolut, Stufe nach der Ortshoehe, beide aus derselben Zahl
        bezug = m["bezug_loc"](loc, lang) if m.get("bezug_loc") and value is not None else None
        if bezug is not None:
            sev_level = _to_compare(bezug[1])
        bg, fg, weight = "transparent", G_INK, "500"
        if sev_level and sev_level != "ok":
            # Issue #1214 Scheibe 2: Zell-Toenung ueber die zentrale tone_css-
            # Palette (kanonisches Vokabular), Compare-lokal -> kanonisch.
            bg, fg = tone_css(_COMPARE_TO_LEVEL[sev_level])
            weight = "700"
        fmt_fn = m.get("fmt")
        einfach = (
            einfach_fn(m, value, loc, summaries.get(id(loc)), lang)
            if einfach_fn is not None and value is not None and bezug is None else None
        )
        if bezug is not None:
            text = _html.escape(bezug[0]) if bezug[0] is not None else NO_VALUE
        elif einfach is not None:
            # Issue #3039: Einfach aus `channel_layouts["email"]`; die
            # Zelltoenung (`sev`) oben bleibt unveraendert.
            text = einfach
        elif fmt_fn is _fmt_thunder:
            # Issue #1475 Nachbesserung (Punkt 5b, Aufrufstelle 1): die
            # Gewitter-Zeile bekommt zusaetzlich das Hagel-Kennzeichen DIESES
            # Ortes durchgereicht — alle anderen Zeilen bleiben unveraendert.
            # Issue #1680 S1: dazu die tragenden Zutaten DIESES Ortes.
            summary = summaries.get(id(loc))
            text = fmt_word_cell(fmt_fn, value, lang, loc_hail_flag(loc, summary),
                                 loc_thunder_signals(loc, summary),
                                 loc_thunder_gap(loc, summary))
        elif fmt_fn:
            text = fmt_word_cell(fmt_fn, value, lang)
        else:
            text = _fmt_metric(value, m.get("decimals"), m.get("unit", ""))
        cells.append(
            f'<td style="text-align:center;padding:8px 5px;font-family:{FONT_DATA};'
            f'font-size:12.5px;background:{bg};color:{fg};font-weight:{weight};'
            f'border-right:1px solid #f0ece1;">{text}</td>'
        )
    return f'<tr style="border-bottom:1px solid #f0ece1;">{"".join(cells)}</tr>'


def _visible_metrics(
    enabled_metrics: list[str] | None, lang: Lang = "de", *, ampel: dict,
    alerts_enabled: bool = True,
) -> list[dict]:
    """Issue #1104: filtert die NUMERISCHEN Uebersichts-Zeilen auf
    ``enabled_metrics`` (Liste von Renderer-Metrik-IDs wie "wind_max"). Die
    Warn-Zeile ("Amtliche Warnungen") ist immer sichtbar UND immer erste
    Zeile (AC-7), unabhaengig von ihrer Position/Abwesenheit in
    ``enabled_metrics``. ``None`` = kein Filter (alle Zeilen,
    Rueckwaertskompatibilitaet).

    Issue #1335 Scheibe 1 (AC-1): die uebrigen Zeilen folgen der Reihenfolge
    von ``enabled_metrics`` statt der festen ``CV2_METRICS``-
    Deklarationsreihenfolge.

    Issue #1453: der Zeilenkopf der Uebersicht hat praktisch unbegrenzt Platz
    und traegt deshalb den ausgeschriebenen deutschen Registernamen
    (``form="long"``). Die Stundentabelle (``_visible_hour_metrics``) bleibt
    bei der englischen Kurzform -- beide Formen kommen aus derselben
    Ableitung, es gibt keine zweite Namensliste."""
    zeilen = build_cv2_metrics(ampel=ampel)
    # Issue #3047 B-OM-2 (AC-28): Schalter "Amtliche Warnungen" aus -> keine
    # Warnzeile (sonst laesen sich die Striche wie "keine Warnung", obwohl nie
    # abgefragt wurde); der Klartext laesst sie ebenso weg.
    if not alerts_enabled:
        zeilen = [m for m in zeilen if m["key"] != "warn"]
    warn_row = [m for m in zeilen if m["key"] == "warn"]
    ordered = select_cv2_rows(zeilen, enabled_metrics)
    return derive_row_labels(warn_row + ordered, form="long", lang=lang)


def select_cv2_rows(rows: list[dict], enabled_metrics: list[str] | None) -> list[dict]:
    """Issue #2991: EIN Zeilenfilter fuer HTML- und Klartext-Uebersicht.

    ``None`` = alle ``rows`` in deren Folge, ``[]`` = keine Zeile. Sonst die
    Folge von ``enabled_metrics``; ``warn`` (reine HTML-Zeile, vom Aufrufer
    vorangestellt), Duplikate und unbekannte IDs fallen weg."""
    if enabled_metrics is None:
        return [m for m in rows if m["key"] != "warn"]
    by_key = {m["key"]: m for m in rows if m["key"] != "warn"}
    return [by_key[k] for k in dict.fromkeys(enabled_metrics) if k in by_key]


def rowless_count(enabled_metrics: list[str] | None, row_keys) -> int:
    """Issue #1405 S3: Anzahl gewaehlter Groessen OHNE Zeilendefinition in
    ``row_keys`` -- genau die, die der Zeilenfilter (``select_cv2_rows``,
    Issue #2991) verwirft. Die Warn-Zeile ist immer sichtbar
    und zaehlt nie. ``None`` (kein Filter) = 0."""
    if enabled_metrics is None:
        return 0
    return sum(
        1 for k in dict.fromkeys(enabled_metrics) if k != "warn" and k not in row_keys
    )


def _render_selection_gap_html(count: int, lang: Lang = "de") -> str:
    """Hinweiszeile unter der Uebersichtstabelle (Issue #1405 S3); leer bei 0."""
    from output.renderers.channel_layout import selection_gap_notice

    notice = selection_gap_notice(count, scope="vergleich", lang=lang)
    if not notice:
        return ""
    return (
        f'<div style="margin-top:6px;font-size:11px;font-family:{FONT_UI};'
        f'color:{G_INK};">{_html.escape(notice)}</div>'
    )


def _render_fallback_notice_html(locations: list[LocationResult], lang: Lang = "de",
                                 *, gewitter: tuple = (False, False)) -> str:
    """Vertretungshinweis je Ort unter der Uebersicht (Issue #1563, Spec R5).

    Zeilen aus dem geteilten Baustein ``build_compare_fallback_lines``
    (Formulierung einzig in ``fallback_notice``); ohne Zeilen ``""`` (AC-4).
    ``gewitter`` (#3903/#3909): (Werte, Ausblick) zeigen Gewitter, davor je Ort der Satz.
    """
    from output.renderers.fallback_notice import build_compare_fallback_lines, ort_gewitter_satz

    zeilen = [z for loc in locations
              if any(gewitter) and (z := ort_gewitter_satz(loc, lang=lang, bereiche=gewitter))]
    zeilen += build_compare_fallback_lines(locations, lang=lang)
    if not zeilen:
        return ""
    divs = "".join(
        f'<div style="margin-top:4px;font-size:11px;font-family:{FONT_UI};'
        f'color:{G_INK};">{_html.escape(z)}</div>'
        for z in zeilen
    )
    return f'<div style="padding:6px 24px 0;">{divs}</div>'


def _render_vortag_html(vortag_zeilen, lang: Lang = "de") -> str:
    """Issue #3342: Block "Vergleich zum Vortag" (eine Zeile je Ort); leer = ``""``."""
    if not vortag_zeilen:
        return ""
    divs = "".join(
        f'<div style="margin-top:4px;font-size:13px;font-family:{FONT_UI};'
        f'color:{G_INK};">{_html.escape(z)}</div>'
        for _name, z in vortag_zeilen
    )
    return (
        f'<div style="padding:14px 24px 0;" data-block="vortag">'
        f'{_render_section_head(t("vergleich.vortag.orte.titel", lang).upper(), "", "")}{divs}</div>'
    )


def _render_overview_table(
    locations: list[LocationResult],
    enabled_metrics: list[str] | None = None,
    unresolved_count: int = 0,
    lang: Lang = "de",
    *,
    ampel: dict,
    metric_formats: dict[str, bool] | None = None,
    alerts_enabled: bool = True,
) -> str:
    header_cells = [
        f'<th style="text-align:left;padding:9px 5px;font-size:10px;'
        f'color:{G_INK_FAINT};border-right:1px solid #f0ece1;">'
        f'{t("vergleich.uebersicht.spalte_metrik", lang)}</th>'
    ]
    for loc in locations:
        name = _html.escape(loc.location.name)
        header_cells.append(
            f'<th style="text-align:center;padding:9px 5px;font-size:11px;'
            f'font-family:{FONT_UI};font-weight:600;color:{G_INK};'
            f'border-right:1px solid #f0ece1;">{name}</th>'
        )
    header_row = (
        f'<tr style="background:{G_PAPER};border-bottom:1px solid #e6e1d3;">'
        f'{"".join(header_cells)}</tr>'
    )
    visible = _visible_metrics(enabled_metrics, lang, ampel=ampel, alerts_enabled=alerts_enabled)
    # Tages-Aggregate EINMAL je Ort ableiten (nicht je Zeile x Ort) -- nur wenn
    # ueberhaupt eine Zeile davon lebt.
    summaries: dict = {}
    if any(m["key"] in _DAILY_AGGREGATE_FIELD for m in visible):
        summaries = {
            id(loc): _daily_summary(loc)
            for loc in locations if loc.error is None and loc.hourly_data
        }
    rows = "".join(
        _render_overview_row(
            m, locations, summaries, lang,
            # Issue #3039: Einfach-Zelle an DIESE Ampel gebunden (Muster `_mit_ampel`).
            einfach_fn=(
                partial(_friendly_overview_html, ampel=ampel)
                if (metric_formats or {}).get(m["key"])
                # #3515: der Katalog verlangt auch bei Roh einen Ampelpunkt.
                or katalog_form(m.get("metric_id"), "email", "html", "raw") == "ampelpunkt"
                else None
            ),
        )
        for m in visible
    )
    table = (
        f'<table cellspacing="0" cellpadding="0" style="width:100%;min-width:760px;'
        f'border-collapse:collapse;font-family:{FONT_DATA};'
        f'font-variant-numeric:tabular-nums;">'
        f'<thead>{header_row}</thead><tbody>{rows}</tbody></table>'
    )
    gap = rowless_count(enabled_metrics, {m["key"] for m in CV2_ZEILEN})
    return (
        f'<div style="overflow-x:auto;-webkit-overflow-scrolling:touch;'
        f'margin-top:12px;border:1px solid #e6e1d3;">{table}</div>'
        + _render_selection_gap_html(gap + unresolved_count, lang)
    )


def _render_warn_banner(locations: list[LocationResult], lang: Lang = "de") -> str:
    """Aggregat-WarnBlock-Banner (Issue #1216): geteilter embedded WarnBlock mit
    Orts-Scope. Nennt die höchste amtliche Stufe + den führenden Ort („höchste
    Stufe ROT · Marseille") und zählt die betroffenen Orte je Gefahr („6 von 7
    Orten"). ADDITIV zum Bestands-Warn-Lead, zur Matrix-Warn-Zeile und zum
    Pro-Ort-Streifen (PO-Entscheidung Frage D, additiver Umbau)."""
    valid = [loc for loc in locations if loc.error is None]
    alerted = [loc for loc in valid if loc.official_alerts]
    if not alerted:
        return ""

    total = len(valid)
    leading_loc = None
    leading_alert = None
    # Issue #1441 (AC-11, ADR-0089): primaer das Farblevel. Die Originalstufe
    # (Lagebericht 5 vor 4) entscheidet einen Gleichstand NUR innerhalb
    # derselben Gefahrenart -- nie ueber Skalen hinweg; sonst bleibt die
    # zuerst gefundene Warnung fuehrend.
    for loc in alerted:
        for a in loc.official_alerts:
            if (leading_alert is None or a.level > leading_alert.level or (
                    a.level == leading_alert.level and a.hazard == leading_alert.hazard
                    and comparable_level(a) > comparable_level(leading_alert))):
                leading_alert, leading_loc = a, loc
    word = _level_word(leading_alert.level, lang)
    count_line = t("vergleich.warn.hoechste_stufe", lang, stufe=word,
                   ort=leading_loc.location.name)
    if leading_alert.hazard == "avalanche_bulletin":
        # Issue #1441: keine Awareness-Leiter/Ampelwort fuer die EAWS-Skala.
        stufe = leading_alert.native_level or leading_alert.level
        count_line = t("vergleich.warn.lawinenstufe", lang, stufe=stufe,
                       ort=leading_loc.location.name)

    # Je Gefahr die höchststufige Warnung, Meter nach Stufe absteigend.
    by_hazard: dict = {}
    for loc in alerted:
        for a in loc.official_alerts:
            cur = by_hazard.get(a.hazard)
            if cur is None or comparable_level(a) > comparable_level(cur):
                by_hazard[a.hazard] = a
    notices = []
    for a in sorted(by_hazard.values(), key=lambda x: -x.level):
        hz_locs = [loc for loc in alerted if any(x.hazard == a.hazard for x in loc.official_alerts)]
        if len(hz_locs) > 1:
            chip = t("vergleich.warn.n_von_m_orten", lang, n=len(hz_locs), gesamt=total)
        else:
            chip = hz_locs[0].location.name if hz_locs else ""
        notices.append(OfficialAlertNotice(
            alert=a, scope_label="", sms_scope="",
            affected_chips=[chip] if chip else [], free_chips=[],
        ))

    return render_warn_block(
        notices, variant="embedded",
        source_label=official_alert_source_label(leading_alert.source, lang=lang),
        source_url=getattr(leading_alert, "url", None), count_line=count_line,
        tz=location_tz(leading_loc.location), lang=lang,
    )


# ---------------------------------------------------------------------------
# Stundentabellen (alle Orte)
# ---------------------------------------------------------------------------

def _sev_cell_style(level: Optional[str]) -> tuple[str, str, str]:
    if level is None or level == "ok":
        return "transparent", G_INK, "500"
    # Issue #1214 Scheibe 2: zentrale tone_css-Palette, Compare-lokal -> kanonisch.
    bg, fg = tone_css(_COMPARE_TO_LEVEL[level])
    return bg, fg, "700"


def _hour_td(
    text: str, bg: str = "transparent", fg: str = G_INK, weight: str = "500",
    align: str = "center",
) -> str:
    return (
        f'<td style="text-align:{align};padding:8px 4px;font-size:13px;'
        f'background:{bg};color:{fg};font-weight:{weight};'
        f'border-right:1px solid #f0ece1;">{text}</td>'
    )


def _visible_hour_metrics(
    hourly_metrics: list[str], zeilen: list[dict],
) -> list[dict]:
    """Issue #1106: filtert ``HOUR_METRICS`` auf ``hourly_metrics`` (Liste von
    Renderer-Metrik-IDs wie "t2m_c").

    Issue #3096 (ADR-0121): ``hourly_metrics`` ist immer eine konkrete Liste.
    Die Vorgabe "nie eingestellt" (neun Spalten, #1406 Scheibe B) loest
    ``compare_hourly_metric_ids`` genau einmal auf; der Renderer fuehrt keine
    eigene Vorgabeliste und keinen ``None``-Sonderpfad mehr (``None`` ist ein
    ``TypeError``).

    Issue #1335 Scheibe 1 (AC-2): die sichtbaren Spalten folgen der Reihenfolge
    von ``hourly_metrics`` statt der festen ``HOUR_METRICS``-Deklarations-
    reihenfolge. "wind_direction_deg" ist bewusst KEIN ``HOUR_METRICS``-Key
    (reines Merge-Signal, s. ``_should_merge_wind_dir``) -- es erzeugt hier nie
    eine eigene Spalte.

    ``zeilen`` (Issue #2792 S1c-1): ``build_hour_metrics(ampel=...)`` fuer die
    gefaerbte Tabelle, ``_hour_zeilen()`` fuer reine Struktur-Fragen."""
    by_key = {m["key"]: m for m in zeilen}
    return derive_row_labels([by_key[k] for k in hourly_metrics if k in by_key])


def has_visible_hour_columns(hourly_metrics: list[str]) -> bool:
    """Issue #1366 (Nachtrag): Erzeugt diese Auswahl ueberhaupt eine Wert-
    Spalte? Antwortet aus ``HOUR_METRICS`` heraus, damit es keine zweite,
    driftende Liste "welche Kennung hat eine Spalte" gibt.

    ``False`` heisst: die Stundentabelle haette nur die fest verdrahtete
    Zeit-Spalte. Das trifft die bewusste Leerauswahl (``[]``) ebenso wie eine
    Auswahl aus ausschliesslich Merge-Signalen -- "wind_direction_deg" ist
    aufloesbar, hat aber bewusst keinen ``HOUR_METRICS``-Eintrag (s.
    ``_should_merge_wind_dir``)."""
    return bool(_visible_hour_metrics(hourly_metrics, _hour_zeilen()))


def _should_merge_wind_dir(hourly_metrics: list[str]) -> bool:
    """Issue #1335 Scheibe 1 (AC-3/AC-4), analog Trip-Muster
    ``helpers.should_merge_wind_dir``: Windrichtung wird nur dann als
    Kompass-Text in die Wind-Zelle gemergt, wenn BEIDE explizit in der
    Auswahl stehen -- "wind10m_kmh" (Wind-Spalte) UND "wind_direction_deg"
    (Merge-Signal). Die Vorgabe "nie eingestellt" enthaelt kein
    "wind_direction_deg" (Merge-only, #3096) und merged deshalb nie -- kein
    stiller Verhaltenswechsel fuer Bestandsnutzer ohne Konfiguration."""
    return "wind10m_kmh" in hourly_metrics and "wind_direction_deg" in hourly_metrics


def _hour_einfach_text(
    m: dict, value, formats: dict | None, lang: Lang = "de",
    *, html: bool, ampel: dict, telegram: bool = False,
) -> str | None:
    """Einfach-Zelle einer Stundenverlauf-Spalte (Issue #3097) oder ``None``
    (= Roh). ``formats`` ist ``{kennung: bool}`` (wahr = Einfach). Die Form
    (HTML Ampelpunkt in der Farbe der Abo-Ampel bzw. Symbol, Klartext Wort/
    Symbol, Niederschlag Stunden-Skala) waehlt seit #3260 S1b allein
    ``metric_format.darstellung`` aus dem Katalog -- keine Kennungsliste hier.
    ``telegram`` (#3869 B3): dieselbe Zelle wie HTML, Ampelpunkt als Emoji."""
    metric_id = m.get("metric_id")
    if value is None or not (formats or {}).get(metric_id):
        return None
    zelle = darstellung(metric_id, value, stelle="hourly",
                        ausgabeart="html" if html or telegram else "text",
                        fmt="simplified", ampel=ampel, lang=lang)
    if telegram:
        return tabellen_zelle(zelle)
    return zelle.html if html else zelle.text


def hour_cell_texts(
    dp, visible: list[dict], merge_wind_dir: bool = False,
    *, lang: Lang = "de", hourly_metric_formats: dict | None = None,
    ampel: dict, html: bool, telegram: bool = False,
) -> list[tuple[str, str]]:
    """Issue #3425: EINE Zellkette einer Stunde fuer HTML- und Klartext-
    Stundenverlauf -- (Label, Text) je sichtbarer Spalte in deren Folge, ohne
    Zeitlabel (je Medium: Klartext ``HH:MM``, HTML ``HH``). ``html`` waehlt nur
    die Einfach-Form (Ampelpunkt gegen Wort/Symbol, #3097); ``telegram`` den
    Ampelpunkt als Emoji (#3869)."""
    pairs = []
    for m in visible:
        value = getattr(dp, m["key"], None)
        luecke = hat_luecke(m["key"], dp)
        if luecke and value == ThunderLevel.NONE:
            value = None  # #3903: kein gruener Punkt, sondern `?`
        einfach = _hour_einfach_text(
            m, value, hourly_metric_formats, lang, html=html, ampel=ampel, telegram=telegram)
        # Issue #1475 Nachbesserung (AC-8): die Compare-Stundentabelle zeigt
        # Gewitter als TEXT -- der Hagel-Zusatz haengt als Text an, NICHT als
        # Doppelring (das ist ausschliesslich die Trip-Stundentabelle).
        if einfach is not None:
            text = mit_luecke(einfach, luecke)
        elif m["fmt"] is _fmt_thunder:
            # Issue #1680 S3 (Spec D4): die Herkunft der Stufe DIESER Stunde --
            # `value` (`dp.thunder_level`) und `dp.thunder_level_signals`
            # stammen aus DEMSELBEN Datenpunkt (AC-9). Die Uebergabe sitzt
            # hier, NICHT im Rumpf von `_fmt_thunder()` -- der speist auch die
            # Uebersichtszeile (AC-14). KANAL: die Compare-SMS erreicht diese
            # Stelle nie (`_fmt_overview_cell(..., include_origin=False)`,
            # seit #3172 Token-Zeile in `orte_sms.py`).
            text = fmt_word_cell(m["fmt"], value, lang, getattr(dp, "hail_flag", None),
                                 getattr(dp, "thunder_level_signals", None), luecke)
        else:
            text = fmt_word_cell(m["fmt"], value, lang)
        # Issue #1335 Scheibe 1 (AC-3): Windrichtung als Kompass-Text an die
        # Wind-Zelle angehaengt, analog Trip-Muster -- keine eigene Spalte.
        if merge_wind_dir and m["key"] == "wind10m_kmh":
            compass = degrees_to_compass(getattr(dp, "wind_direction_deg", None))
            if compass:
                text = mit_richtung(text, compass)
        pairs.append((m["label"], text))
    return pairs


def _render_hour_row(
    dp, visible: list[dict], merge_wind_dir: bool = False,
    *, tz: ZoneInfo, lang: Lang = "de",
    hourly_metric_formats: dict | None = None, ampel: dict,
) -> str:
    # Issue #1237 (AC-1): nur die Stunde ("07"), kein Minutenanteil -- identisch
    # zur bereits korrekten Trip-Briefing-Formatierung (helpers.dp_to_row).
    # Issue #1378: die Stunde ist die ORTSZEIT-Stunde des Ortes (geteilter
    # Umrechner utils.timezone.local_hour, Trip-Vorbild helpers.py:93/142) --
    # `dp.ts` ist naive UTC (Hausnorm #1345) und wurde bisher roh beschriftet.
    # Issue #1402: `tz` ist PFLICHTPARAMETER, der einzige Aufrufer
    # (`_render_hour_table`) loest ihn immer ueber `location_tz()` auf.
    hh = f"{local_hour(dp.ts, tz):02d}" if hasattr(dp.ts, "astimezone") else str(dp.ts)
    cells = _hour_td(hh, fg=G_INK_MUTED, align="left")
    texts = hour_cell_texts(dp, visible, merge_wind_dir, lang=lang, ampel=ampel,
                            hourly_metric_formats=hourly_metric_formats, html=True)
    for m, (_, text) in zip(visible, texts):
        # Issue #3097: Zelltoenung (`sev`) unabhaengig von Einfach/Roh.
        value = getattr(dp, m["key"], None)
        sev_fn = m.get("sev")
        sev_level = sev_fn(value) if (sev_fn and value is not None) else None
        if merge_wind_dir and m["key"] == "wind10m_kmh":
            sev_level = _sev_mit_richtung(sev_level, dp, ampel=ampel)  # #3228
        cells += _hour_td(text, *_sev_cell_style(sev_level))
    return f'<tr style="border-bottom:1px solid #f0ece1;">{cells}</tr>'


def _render_hour_table(
    loc: LocationResult, hourly_metrics: list[str],
    lang: Lang = "de",
    *, ampel: dict, hourly_metric_formats: dict | None = None,
) -> str:
    visible = _visible_hour_metrics(hourly_metrics, build_hour_metrics(ampel=ampel))
    merge_wind_dir = _should_merge_wind_dir(hourly_metrics)
    tz = location_tz(loc.location)  # Issue #1378 — EIN Aufloeser (E3)
    columns = [t("vergleich.stunden.zeit", lang)] + [m["label"] for m in visible]
    # Issue #2666: Ausrichtung nach Position (erste Spalte = Zeit), nicht Wort.
    ths = "".join(
        f'<th style="text-align:{"left" if i == 0 else "center"};padding:6px 4px;'
        f'font-size:11px;color:{G_INK};font-weight:600;border-right:1px solid #f0ece1;">'
        f'{col}</th>'
        for i, col in enumerate(columns)
    )
    header = f'<tr style="background:{G_PAPER};border-bottom:1px solid #e6e1d3;">{ths}</tr>'
    rows = "".join(
        _render_hour_row(dp, visible, merge_wind_dir, tz=tz, lang=lang,
                         hourly_metric_formats=hourly_metric_formats, ampel=ampel)
        for dp in loc.hourly_data
    )
    table = (
        f'<table cellspacing="0" cellpadding="0" style="width:100%;'
        f'border-collapse:collapse;margin-top:12px;font-family:{FONT_DATA};'
        f'font-size:12px;font-variant-numeric:tabular-nums;">'
        f'<thead>{header}</thead><tbody>{rows}</tbody></table>'
    )
    return (
        f'<div style="overflow-x:auto;-webkit-overflow-scrolling:touch;'
        f'margin-top:12px;border:1px solid #e6e1d3;">{table}</div>'
    )


def _location_heading(
    loc: LocationResult, ref_ts=None, *, eyebrow: str,
    title: Optional[str] = None,
) -> str:
    """Ort-Kopf ("ORT <Name>") MIT angeschriebener Zeitbasis.

    ``eyebrow``/``title`` (#1368): derselbe Kopfbau traegt auch die eigene
    Ausblick-Ueberschrift ("AUSBLICK 3-Tages-Ausblick (CEST)") -- kein
    zweiter Kopfbau, damit die Zeitbasis-Anschrift aus #1378 an BEIDEN
    Bloecken identisch entsteht. ``eyebrow`` ist Pflicht (#2923): der Text
    kommt immer aus dem Katalog in der Nutzersprache, kein deutscher Default.

    Issue #1378 (Adversary F002): die Zeitzonen-Kennzeichnung darf nicht nur
    an der zentralen "Erstellt"-Kopfzeile haengen — die nennt ausschliesslich
    die Zone des ERSTgenannten Ortes. Zwei Ortsbloecke koennen identische
    Stunden-Beschriftungen (09..16) tragen und trotzdem verschiedene Zonen
    meinen (AC-6); ein nicht aufloesbarer Ort faellt sichtbar auf UTC zurueck
    (AC-7). Deshalb schreibt JEDER Block seine eigene Zeitbasis an.

    ``ref_ts`` ist der Zeitpunkt, den der Block auch zeigt — das Kuerzel ist
    zeitpunktabhaengig (CEST im Sommer, CET im Winter). Der Namens-Span bleibt
    unveraendert, damit Ableser/Validator ("ORT <Name>"-Marker) weiter greifen.
    """
    name = _html.escape(title if title is not None else loc.location.name)
    tz_span = ""
    if ref_ts is not None:
        label = _html.escape(tz_abbrev(ref_ts, location_tz(loc.location)))
        tz_span = (
            f'<span style="font-family:{FONT_DATA};font-size:11px;'
            f'color:{G_INK_MUTED};"> ({label})</span>'
        )
    return (
        f'<div style="padding-bottom:8px;border-bottom:2px solid {G_INK};">'
        f'<span style="font-family:{FONT_DATA};font-size:11px;font-weight:600;'
        f'color:{G_ACCENT};letter-spacing:0.1em;">{eyebrow}</span> '
        f'<span style="font-size:15px;font-weight:600;color:{G_INK};">{name}</span>'
        f'{tz_span}</div>'
    )


def hourly_block_visible(locations: list[LocationResult], hourly_enabled: bool) -> bool:
    """Issue #3425: EIN Praedikat fuer den Stundenverlauf in HTML und
    Klartext -- wahr nur bei eingeschaltetem Stundenverlauf UND mindestens
    einem Ort ohne Fehler mit Stundendaten (feat_3122 AC-10, #1366). Steuert
    Ueberschrift und Ort-Abschnitte, NICHT den Ausblick (#1323)."""
    return bool(hourly_enabled) and any(
        loc.error is None and bool(loc.hourly_data) for loc in locations)


def _render_location_section(
    loc: LocationResult, index: int, hourly_metrics: list[str],
    lang: Lang = "de",
    *, ampel: dict, hourly_metric_formats: dict | None = None,
) -> str:
    """Ort-Kopf + Langform-Warn-Streifen + Stundentabelle. Entfaellt bei Fehler
    bzw. fehlenden Stundendaten (SPEC §4)."""
    if not hourly_block_visible([loc], True):
        return ""
    header = _location_heading(
        loc, loc.hourly_data[0].ts,
        eyebrow=t("vergleich.stunden.ort_eyebrow", lang),
    )
    strip = ""
    if loc.official_alerts:
        # F002 (Adversary Fix-Runde): kein Ortsnamen-Praefix im Compare-Streifen
        # (der Ort-Kopf direkt darueber nennt den Namen bereits) -- geloest per
        # leerem Gruppen-Label am Compare-Aufruf, das Shared-Modul selbst
        # (ADR-0011, Trip-Pfad) bleibt unveraendert.
        # Issue #1134: Dedup identischer Warnungen. Issue #1056 v2.0: Badge-
        # Farbe ist amtstreu level-basiert (kein severity_fn mehr).
        strip = render_official_alerts_html(
            [("", _dedup_alerts(loc.official_alerts))], lang=lang,
        )
    return (
        f'<div style="padding:{20 if index else 14}px 24px 0;">'
        f'{header}{strip}'
        f'{_render_hour_table(loc, hourly_metrics, lang, ampel=ampel, hourly_metric_formats=hourly_metric_formats)}</div>'
    )


# ---------------------------------------------------------------------------
# Epic #1301 B4 — 3-Tage-Ausblick je Ort (geteilter Renderer/Zeilenbau)
# ---------------------------------------------------------------------------

def _group_by_calendar_day(points: list, tz: ZoneInfo, cap: int = 3) -> list[tuple]:
    """Gruppiert eine flache Punktliste nach Kalendertag, Cap auf `cap` Tage.

    Issue #1378 (AC-9): Tagesgrenze ist die ORTS-Mitternacht, nicht die
    UTC-Mitternacht -- bei UTC+2 gehoeren die Punkte 22:00-23:59 UTC bereits
    zum FOLGENDEN Ortstag. Issue #1402: `tz` ist PFLICHTPARAMETER — der
    einzige Aufrufer loest ihn immer ueber `location_tz()` auf."""
    by_day: dict = {}
    for dp in points:
        by_day.setdefault(local_dt(dp.ts, tz).date(), []).append(dp)
    days = sorted(by_day)[:cap]
    return [(d, by_day[d]) for d in days]


def _build_location_outlook_rows(
    loc: LocationResult, outlook_metrics: list[dict] | None = None,
    outlook_metric_formats: dict[str, bool] | None = None,
    lang: Lang = "de",
    *,
    ampel: dict,
    time_window: tuple[int, int],
) -> list[dict]:
    """AC-5/AC-8: bis zu 3 Tages-Zeilen aus `outlook_hourly_data`, ueber
    denselben Aggregator (`summarize_points`) und denselben Zeilenbau
    (`build_outlook_row`) wie der Trip-Pfad (Trip/Compare-Teilungs-
    Invariante).

    Issue #1378: die Zeitzone kommt aus dem EINEN Aufloeser (`location_tz`,
    Vorrang `SavedLocation.timezone`, sonst Koordinaten) statt aus der frueheren
    Ad-hoc-Kette `location.timezone or "UTC"` -- die fiel fuer jeden Ort ohne
    gepflegtes Feld still auf Serverzeit zurueck (AC-5).

    Issue #3900: ``time_window`` (Tagesfenster des Abos, Pflicht ohne
    Vorgabe) gilt fuer jede Groesse. Die Punkte gehen ueber denselben Filter
    wie der Ueberblick, bei einem Fenster ueber Mitternacht also Abend d bis
    Morgen d+1. Ein Tag ohne Fensterstunde (der Folgemorgen nach dem letzten
    Ausblickstag) ergibt keine Zeile."""
    from services.comparison_engine import _filter_by_target_date_and_window
    from services.weather_metrics import summarize_points

    # Issue #1361/#1368 (AC-8): eine bewusst geleerte Auswahl ergibt KEINE
    # Zeilen — HTML- und Klartext-Pfad lassen den Block daraufhin beide ganz
    # entfallen (statt einer Tagestabelle mit nur der Wochentag-Spalte). Eine
    # Bedingung an EINER Stelle, nicht zwei Kopien in den Renderern.
    if isinstance(outlook_metrics, list) and not outlook_metrics:
        return []

    tz = location_tz(loc.location)

    start_hour, end_hour = time_window

    rows = []
    for day, _ in _group_by_calendar_day(loc.outlook_hourly_data, tz):
        day_points = _filter_by_target_date_and_window(
            loc.outlook_hourly_data, day, start_hour, end_hour, tz)
        if not day_points:
            continue
        summary = summarize_points(day_points)
        weekday = fmt_weekday(day, lang)
        rows.append(_outlook_row(
            summary, day_points, weekday, tz, metrics=outlook_metrics,
            # Issue #3900: ohne Fenster gaelte fuer Gewitter 4-19 Uhr.
            day_window_start_hour=start_hour, day_window_end_hour=end_hour,
            # Issue #2049: der Ortsvergleich hat kein `trip_display_config`,
            # aus dem `build_outlook_row` die Zuordnung selbst holen koennte --
            # sie muss hier ausdruecklich ankommen, sonst bleibt der
            # Umschalter des Ortsvergleichs-Editors wirkungslos.
            outlook_metric_formats=outlook_metric_formats,
            # Issue #2750: Zellentexte (Wortskalen) in Nutzersprache.
            lang=lang,
            # Issue #2792 S1c-1: Zell-Hintergruende nach der Ampel des
            # Presets, nicht nach einer im Zeilenbau neu aufgeloesten.
            ampel=ampel,
            # Issue #2792 S1c-4a: Zweig ausdruecklich, nicht ueber `dc is None`.
            context="vergleich",
        ))
    return rows


# Issue #1368: der Block hiess bisher wie der Stundenblock darueber ("ORT
# <Name>") und war damit fuer den Empfaenger nicht als Ausblick erkennbar.
# Issue #2666/#3155: der Renderer liest ``vergleich.ausblick.titel`` (je
# Sprache); der fruehere Hardcode ``OUTLOOK_HEADING`` ist entfallen.


def _render_outlook_unavailable(
    loc: LocationResult, index: int, with_location: bool = False,
    lang: Lang = "de",
) -> str:
    """Fix #1505: benannter Ausblick-Zustand statt stillem ``""``.

    Derselbe Block-Rahmen wie die Erfolgstabelle (Padding-`div` + Kopf mit
    Eyebrow "AUSBLICK"), damit der Zustandstext an genau der Stelle steht, an
    der sonst die Tabelle stuende. Der Zustandstext selbst kommt aus dem
    geteilten Baustein ``outlook_state_hint`` (#1486) -- keine
    Compare-eigene Kopie, keine neuen ``OutlookState``-Werte.

    Kein Referenzzeitpunkt (``ref_ts=None``): ohne Datenpunkte gibt es keine
    Zeitbasis, die man ehrlich anschreiben koennte."""
    from output.renderers.email.outlook_state_hint import (
        OutlookState, render_outlook_state_html,
    )

    heading = t("vergleich.ausblick.titel", lang)
    title = f"{loc.location.name} · {heading}" if with_location else heading
    header = _location_heading(
        loc, None, eyebrow=t("vergleich.ausblick.eyebrow", lang), title=title,
    )
    hint = render_outlook_state_html(OutlookState.UNAVAILABLE, lang=lang)
    return (
        f'<div style="padding:{20 if index else 14}px 24px 0;">'
        f'{header}{hint}</div>'
    )


def _render_location_outlook(
    loc: LocationResult, index: int,
    outlook_metrics: list[dict] | None = None,
    with_location: bool = False,
    outlook_metric_formats: dict[str, bool] | None = None,
    lang: Lang = "de",
    *, ampel: dict, time_window: tuple[int, int],
) -> str:
    """AC-5/AC-9: Ausblick-Tabelle je Ort; entfaellt fail-soft bei Fehler
    bzw. leerem `outlook_hourly_data` (kein Crash, restliche Mail
    unveraendert).

    Issue #1368: eigene Ueberschrift "3-Tages-Ausblick" statt des ein
    zweites Mal wiederholten Ortsnamens. ``with_location=True`` stellt den
    Ortsnamen voran -- noetig, wenn der Stundenblock desselben Ortes (der
    ihn sonst nennt) nicht gerendert wird.

    Fix #1505: die drei stillen Ausstiege (Fehler, leere Rohdaten, leere
    Zeilen nach Metrik-Filterung) sahen fuer den Empfaenger alle gleich aus
    -- eine unerklaerte Leerstelle. Sie liefern jetzt alle denselben
    benannten Zustand (``OutlookState.UNAVAILABLE``) ueber den geteilten
    Baustein aus #1486 (kein Compare-eigener Nachbau)."""
    if loc.error is not None or not loc.outlook_hourly_data:
        return _render_outlook_unavailable(loc, index, with_location, lang)
    rows = _build_location_outlook_rows(
        loc, outlook_metrics, outlook_metric_formats, lang, ampel=ampel,
        time_window=time_window)
    if not rows:
        return _render_outlook_unavailable(loc, index, with_location, lang)
    # Issue #1378: dieselbe angeschriebene Zeitbasis wie beim Stundenblock
    # (geteilter Kopfbau, kein zweiter) — auch die Ausblick-Tageszeilen
    # und ihre @-Stunden-Tokens stehen in dieser Zeitbasis.
    heading = t("vergleich.ausblick.titel", lang)
    title = f"{loc.location.name} · {heading}" if with_location else heading
    header = _location_heading(
        loc, loc.outlook_hourly_data[0].ts,
        eyebrow=t("vergleich.ausblick.eyebrow", lang), title=title,
    )
    table = render_outlook_table(
        rows, show_acc=False, metrics=outlook_metrics, lang=lang, ampel=ampel)
    return (
        f'<div style="padding:{20 if index else 14}px 24px 0;">'
        f'{header}{table}</div>'
    )


def _render_official_alerts_block(locations: list[LocationResult]) -> str:
    """Badges fuer amtliche Warnungen je Ort (Thin-Wrapper, ADR-0011).

    Nicht mehr Teil des Hauptrenderpfads (v2 nutzt Warn-Chips in der
    Uebersichtstabelle + Langform-Streifen je Ort), aber als generischer
    Baustein erhalten (Byte-Gleichheit zu #1087 fuer registrierte Konsumenten).
    """
    entries = [(loc.location.name, loc.official_alerts) for loc in locations]
    return render_official_alerts_html(entries)


# ---------------------------------------------------------------------------
# Header / Section-Head / Legende / Footer
# ---------------------------------------------------------------------------

def _render_warning_banner(warning_text: str) -> str:
    """Orange-Banner mit G_WARNING-Akzent (allgemeine Betriebswarnungen,
    z.B. nicht verfuegbare Standorte -- unabhaengig von amtlichen Warnungen)."""
    safe = _html.escape(warning_text)
    return (
        f'<div style="background:{G_BOX_WARNING_BG};'
        f'border-left:4px solid {G_WARNING};'
        f'padding:12px 16px;margin:8px 20px;'
        f'border-radius:4px;font-family:{FONT_UI};font-size:14px;'
        f'color:{G_INK};">'
        f'{safe}</div>'
    )


def _render_header(
    result: ComparisonResult, tz: ZoneInfo, lang: Lang = "de", *, vorlage_label: str,
) -> str:
    # Issue #2796 S4a (ADR-0108 P3): Kennzeile nennt die Vorlage, nicht das Profil.
    label_text = f"{t('vergleich.kopf.titel', lang)} · {_html.escape(vorlage_label)}"
    label_style = (
        f"font-family:{FONT_DATA};font-size:10px;"
        f"color:{G_ACCENT};letter-spacing:0.08em;"
        f"text-transform:uppercase;margin:0 0 6px 0;"
    )

    weekday = fmt_weekday(result.target_date, lang)
    date_str = fmt_date_numeric(result.target_date, lang)
    # Issue #1268: keine Zeitfenster-Angabe mehr in der Kopfzeile — die
    # Bewertung laeuft immer ueber den ganzen Tag, es gibt nichts zu zeigen.
    date_line = f"{weekday}, {date_str}"
    date_style = f"font-family:{FONT_DATA};font-size:13px;color:{G_INK};margin-top:6px;"

    profil_val = _html.escape(vorlage_label)
    orte_val = str(len(result.locations))
    # Issue #1378 (AC-4/AC-8): Erzeugungszeit des Vergleichs (`created_at`,
    # dieselbe Quelle wie der Klartext-Teil -- vorher `datetime.now()`, das
    # beim Rendern erneut die Serveruhr las) in der Ortszeit des
    # ERSTGENANNTEN Ortes, mit erkennbarem Zeitzonen-Kuerzel. Ohne
    # aufloesbare Zeitzone steht dort sichtbar "(UTC)" statt einer
    # vorgetaeuschten Ortszeit (AC-7) -- der Aufrufer (`render_compare_email`)
    # entscheidet das bereits VOR dem Aufruf explizit (Issue #1402: `tz` ist
    # hier PFLICHTPARAMETER, kein stiller Rueckfall mehr).
    erstellt_val = _html.escape(local_stamp(result.created_at, tz))
    # Issue #1305: keine Horizont-Kachel mehr — analog #1268 (Zeitfenster-Zeile
    # entfiel ersatzlos). Der Wert ist kein Nutzer-relevanter Datenpunkt.

    cell_label_style = (
        f"font-family:{FONT_DATA};font-size:9px;"
        f"color:{G_INK_FAINT};text-transform:uppercase;"
        f"letter-spacing:0.08em;padding-bottom:2px;"
    )
    cell_value_style = f"font-family:{FONT_UI};font-size:14px;color:{G_INK};font-weight:600;"

    def _cell(label: str, value: str, width: str) -> str:
        return (
            f'<td width="{width}" style="vertical-align:top;padding:0 8px 0 0;">'
            f'<div style="{cell_label_style}">{label}</div>'
            f'<div style="{cell_value_style}">{value}</div>'
            f'</td>'
        )

    profil, orte, erstellt = (
        t("vergleich.kopf.profil", lang), t("vergleich.kopf.orte", lang),
        t("vergleich.kopf.erstellt", lang),
    )
    desktop_cells = (
        _cell(profil, profil_val, "33%")
        + _cell(orte, orte_val, "33%")
        + _cell(erstellt, erstellt_val, "34%")
    )
    desktop_table = (
        f'<table class="header-stats-desktop" cellspacing="0" cellpadding="0" '
        f'style="width:100%;margin-top:14px;border-collapse:collapse;">'
        f'<tr>{desktop_cells}</tr></table>'
    )

    mobile_row1 = _cell(profil, profil_val, "50%") + _cell(orte, orte_val, "50%")
    mobile_row2 = _cell(erstellt, erstellt_val, "100%")
    mobile_table = (
        f'<table class="header-stats-mobile" cellspacing="0" cellpadding="0" '
        f'style="display:none;width:100%;margin-top:14px;border-collapse:collapse;">'
        f'<tr>{mobile_row1}</tr><tr>{mobile_row2}</tr></table>'
    )

    wrapper_style = f"background:{G_PAPER};padding:22px;border-bottom:1px solid #e6e1d3;"
    return (
        f'<div class="header-wrapper" style="{wrapper_style}">'
        f'<div style="{label_style}">{label_text}</div>'
        f'<div style="{date_style}">{date_line}</div>'
        f'{desktop_table}{mobile_table}</div>'
    )


def _render_section_head(accent: str, title: str, hint: str) -> str:
    return (
        f'<table style="width:100%;border-collapse:collapse;"><tr>'
        f'<td style="text-align:left;padding:0 0 8px;border-bottom:2px solid {G_INK};">'
        f'<span style="font-family:{FONT_DATA};font-size:11px;font-weight:600;'
        f'color:{G_ACCENT};letter-spacing:0.1em;">{_html.escape(accent)}</span> '
        f'<span style="font-size:14px;font-weight:600;color:{G_INK};">{_html.escape(title)}</span>'
        f'</td>'
        f'<td style="text-align:right;padding:0 0 8px;border-bottom:2px solid {G_INK};'
        f'font-family:{FONT_DATA};font-size:10px;color:{G_INK_FAINT};">'
        f'{_html.escape(hint)}</td>'
        f'</tr></table>'
    )


def _units_legend_text(visible: list[dict], lang: Lang = "de") -> str:
    """Issue #1237 (AC-2): Einheiten-Zeile fuer die sichtbaren Stunden-Spalten.
    Einheit je Spalte kommt aus dem Metrik-Katalog (`display_unit`, sonst
    `unit`), formatiert vom geteilten Helfer `helpers.format_units_legend` --
    dieselbe Quelle wie die Trip-Briefing-Legende (keine Kopie)."""
    from app.metric_catalog import _METRICS_BY_ID
    from output.renderers.email.helpers import format_units_legend

    pairs: list[tuple[str, str]] = []
    for m in visible:
        mdef = _METRICS_BY_ID.get(m.get("metric_id", ""))
        if mdef is None:
            continue
        pairs.append((m["label"], mdef.display_unit if mdef.display_unit else mdef.unit))
    return format_units_legend(pairs, lang=lang)


def _column_legend_text(
    visible: list[dict], outlook_metrics: list[dict] | None = None,
    outlook_enabled: bool = False, lang: Lang = "de",
) -> str:
    """Issue #1472 (AC-1/AC-8): Spalten-Zeile fuer die sichtbaren Stunden-
    Spalten -- 'Spalten: Thdr = Gewitter · Visib = Sichtweite'.

    Beide Seiten des Paares stammen aus DERSELBEN Ableitung wie der
    Tabellenkopf (`derive_row_labels`), positionsgleich gezippt: kurz = der
    gerenderte Spaltenkopf, lang = der ausgeschriebene deutsche Registername.
    Damit traegt die Legende bei gleichlautender Kurzform denselben
    Auswertungs-Zusatz wie der Kopf ('Temp max = Temperatur Maximum') statt
    ein Kuerzel zu erklaeren, das in der Tabelle gar nicht vorkommt.
    Formatiert vom geteilten Helfer `helpers.format_column_legend` -- dieselbe
    Quelle wie die Trip-Briefing-Legende (keine Kopie).

    ``outlook_enabled``/``outlook_metrics`` (#2136/ADR-0068, AC-5): ist der
    3-Tages-Ausblick DERSELBEN Mail sichtbar, werden zusaetzlich dessen
    Spaltenkoepfe aufgeloest -- `outlook_legend_pairs()` (geteilt mit der
    Trip-Legende), `format_column_legend()` dedupliziert bereits
    gleichlautende Kuerzel."""
    from output.renderers.email.helpers import format_column_legend, outlook_legend_pairs

    kurz = derive_row_labels(visible, form="short")
    lang_form = derive_row_labels(visible, form="long", lang=lang)
    pairs = [(k["label"], lng["label"]) for k, lng in zip(kurz, lang_form)]
    if outlook_enabled:
        pairs += outlook_legend_pairs(outlook_metrics, lang=lang)
    return format_column_legend(pairs, lang=lang)


def _render_units_legend(
    hourly_metrics: list[str], outlook_metrics: list[dict] | None = None,
    outlook_enabled: bool = False, lang: Lang = "de",
) -> str:
    """Einheiten-Legende UNTER der Stundentabelle (nicht im Spaltenkopf) --
    die Spaltenkoepfe bleiben 'Zeit'/'Sicht' (AC-2). Issue #1472: darunter die
    zweite Zeile, die die englischen Kuerzel aufloest (ADR-0042-Bedingung).
    #2136/ADR-0068 (AC-5): ``outlook_enabled``/``outlook_metrics`` speisen die
    Spalten-Legende zusaetzlich mit den Ausblick-Kuerzeln."""
    visible = _visible_hour_metrics(hourly_metrics, _hour_zeilen())
    blocks = ""
    for text in (
        _units_legend_text(visible, lang),
        _column_legend_text(visible, outlook_metrics, outlook_enabled, lang),
    ):
        if not text:
            continue
        blocks += (
            f'<div style="margin-top:8px;font-family:{FONT_DATA};font-size:10px;'
            f'color:{G_INK_MUTED};">{_html.escape(text)}</div>'
        )
    return blocks


def legend_visible(hourly_enabled: bool, outlook_enabled: bool) -> bool:
    """Issue #3425: EINE Bedingung fuer Einheiten-/Spalten-Legende in HTML
    und Klartext -- sichtbar, sobald Stundenverlauf ODER Ausblick sichtbar ist
    (#2136/ADR-0068 AC-5)."""
    return bool(hourly_enabled or outlook_enabled)


def _render_legend(
    hourly_metrics: list[str], hourly_enabled: bool = True,
    outlook_metrics: list[dict] | None = None, outlook_enabled: bool = False,
    lang: Lang = "de",
) -> str:
    # Issue #2666: dieselben Stufenwoerter wie die Trip-Legende (mail.legende.risk_*).
    items = [
        (color, t(f"mail.legende.risk_{stufe}", lang)) for color, stufe in (
            ("#2f8a3e", "gruen"), ("#e3b008", "gelb"), ("#e07b1a", "orange"),
            ("#c52a22", "rot"),
        )
    ]
    dots = "".join(
        f'<span style="display:inline-block;margin-right:16px;font-family:{FONT_DATA};'
        f'font-size:10px;color:{G_INK_MUTED};">'
        f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
        f'background:{color};margin-right:6px;vertical-align:middle;"></span>{label}</span>'
        for color, label in items
    )
    # #2136/ADR-0068 (AC-5): die Legende bleibt sichtbar, sobald der Ausblick
    # sichtbar ist -- auch wenn die Stundentabelle abgeschaltet ist.
    units = (
        _render_units_legend(hourly_metrics, outlook_metrics, outlook_enabled, lang)
        if legend_visible(hourly_enabled, outlook_enabled) else ""
    )
    return (
        f'<div style="background:{G_PAPER};border-top:1px solid #e6e1d3;padding:18px 24px;'
        f'margin-top:22px;font-family:{FONT_DATA};font-size:10px;color:{G_INK_MUTED};">'
        f'<span style="font-weight:600;color:{G_INK_FAINT};letter-spacing:0.08em;'
        f'text-transform:uppercase;margin-right:16px;">{t("mail.tabelle.risiko", lang)}</span>{dots}'
        f'<span style="color:{G_INK_FAINT};">{t("vergleich.legende.warn_kuerzel", lang)}</span>'
        f'{units}'
        f'</div>'
    )


def _compute_next_send(
    preset: Optional[dict], locations_by_id: dict, lang: Lang = "de",
) -> Optional[str]:
    """Issue #1969 (AC-26/AC-27): KEINE eigene Rechnung mehr — die zentrale
    Ableitung ``next_compare_briefing`` mit ``strict_after=True`` (der gerade
    laufende Versand zaehlt nicht als naechster). Slots, Wochentag, ``end_date``
    und Pause wirken; Datum/Uhrzeit/Kuerzel in der Ortszone (fix_1727_s5c AC-5).
    ``None`` (-> '—'), wenn nichts mehr ansteht oder kein Preset bekannt ist.
    """
    if not preset:
        return None
    from services.next_briefing import next_compare_briefing

    nb = next_compare_briefing(
        preset, locations_by_id, datetime.now(timezone.utc), strict_after=True,
    )
    if nb.get("at") is None:
        return None
    tag = date.fromisoformat(nb["local_date"])
    return f'{fmt_date_numeric(tag, lang)} {nb["local_time"]} {nb["tz_abbr"]}'


def _render_abo_footer(
    preset_name, preset, locations_by_id: dict, location_count: int, vorlage_label: str,
    lang: Lang = "de",
) -> str:
    name = _html.escape(preset_name) if preset_name else t("vergleich.fuss.abo_name", lang)
    next_send = _compute_next_send(preset, locations_by_id, lang) or NO_VALUE
    # #3122 B5 (AC-36): Mehrzahl ueber .one/.other -- bei einem Ort "1 Ort".
    abo_zeile = tn("vergleich.fuss.abo_zeile", location_count, lang,
                   vorlage=_html.escape(vorlage_label))
    return (
        f'<div style="padding:20px 24px;background:{G_PAPER};border-top:1px solid #e6e1d3;">'
        f'<table style="width:100%;border-collapse:collapse;"><tr>'
        f'<td style="vertical-align:top;width:50%;">'
        f'<span style="font-family:{FONT_DATA};font-size:10px;color:{G_INK_FAINT};'
        f'text-transform:uppercase;letter-spacing:0.1em;">{t("vergleich.fuss.dieses_abo", lang)}</span>'
        f'<div style="font-size:14px;font-weight:600;margin-top:4px;color:{G_INK};">{name}</div>'
        f'<div style="font-size:11px;color:{G_INK_MUTED};margin-top:4px;'
        f'font-family:{FONT_DATA};line-height:1.6;">'
        f'{abo_zeile}</div>'
        f'</td>'
        f'<td style="vertical-align:top;width:50%;">'
        f'<span style="font-family:{FONT_DATA};font-size:10px;color:{G_INK_FAINT};'
        f'text-transform:uppercase;letter-spacing:0.1em;">'
        f'{t("vergleich.fuss.naechster_versand", lang)}</span>'
        f'<div style="font-size:14px;font-weight:600;margin-top:4px;'
        f'font-family:{FONT_DATA};color:{G_INK};">{next_send}</div>'
        f'</td></tr></table></div>'
    )


def _render_app_footer(lang: Lang = "de") -> str:
    # Issue #1241/warnmail-Spec AC-5 (Befund 4a): dezente Herkunfts-Fußzeile
    # (SSoT-Helper) -- keine per-Ort-Provider-Info hier verfügbar (Known
    # Limitation der Spec), fester Fallback "Open-Meteo" (ADR-0029) statt
    # des internen Renderer-Pfads.
    from output.renderers.email.helpers import (
        build_origin_footer, render_origin_footer_html,
    )
    origin_html = render_origin_footer_html(build_origin_footer(
        "compare", source="Open-Meteo", lang=lang,
    ))
    return (
        f'<div style="padding:16px 24px 20px;background:{G_INK};color:#9a978d;'
        f'font-size:11px;font-family:{FONT_DATA};">'
        f'<span style="color:#ffffff;font-weight:600;letter-spacing:0.06em;">GREGOR ZWANZIG</span>'
        f' <span style="color:#5a5750;">·</span> {t("vergleich.kopf.titel_kurz", lang)}'
        f'<div style="margin-top:8px;padding-top:8px;border-top:1px solid #3a3835;font-size:10px;">'
        f'<a href="#" style="color:{G_ACCENT};text-decoration:none;margin-right:16px;">'
        f'{t("vergleich.fuss.app_oeffnen", lang)}</a>'
        f'<a href="#" style="color:#9a978d;text-decoration:none;margin-right:16px;">'
        f'{t("vergleich.fuss.abo_bearbeiten", lang)}</a>'
        f'<a href="#" style="color:#9a978d;text-decoration:none;margin-right:16px;">'
        f'{t("vergleich.fuss.orte_aendern", lang)}</a>'
        f'<a href="#" style="color:#9a978d;text-decoration:none;">'
        f'{t("vergleich.fuss.abmelden", lang)}</a>'
        f'</div></div>'
        + origin_html
    )


def location_render_order(locations: list[LocationResult]) -> list[LocationResult]:
    """Zentraler Orts-Reihenfolge-Helfer (Issue #1359 Scheibe 2): reicht die
    bereits in ``ComparisonResult.locations`` ankommende, vom Nutzer
    konfigurierte Reihenfolge unveraendert durch -- einheitlich fuer
    Uebersichts-Spalten, Stundentabellen-Abschnitte (hier), Klartext, Telegram
    und SMS (output.renderers.comparison, importiert von dort -- keine
    Doppel-Implementierung).

    Bleibt als einziger Choke-Point bestehen (fruehere alphabetische
    Sortierung, PO-Update 2026-07-08, abgeloest durch #1359): sollte kuenftig
    doch wieder eine serverseitige Sortierregel gebraucht werden, gibt es
    weiterhin genau eine Stelle dafuer statt vier Aufrufstellen."""
    return list(locations)


# ---------------------------------------------------------------------------
# Oeffentliche API
# ---------------------------------------------------------------------------

def render_compare_html(
    result: ComparisonResult,
    *,
    profile: Optional[ActivityProfile] = None,
    warnings: list[str] | None = None,
    enabled_metrics: list[str] | None = None,
    hourly_metrics: list[str] | None = None,
    hourly_enabled: bool = True,
    preset_name: Optional[str] = None,
    corridors: list[Corridor] | None = None,
    outlook_enabled: bool = False,
    outlook_metrics: list[dict] | None = None,
    outlook_metric_formats: dict[str, bool] | None = None,
    undelivered: list | None = None,
    preset: dict,
    unresolved_count: int = 0,
    lang: Lang = "de",
    show_fallback_notice: bool = False,
    metric_formats: dict[str, bool] | None = None,
    hourly_metric_formats: dict[str, bool] | None = None,
    vortag_zeilen: list | None = None,
) -> str:
    """Rendert ComparisonResult als HTML-Mail (v2-Layout, Issue #1110).

    ``metric_formats`` (Issue #3039): ``{renderer_id: einfach}`` aus
    ``channel_layouts["email"]``; Einfach zeigt Ampelpunkt/Wort/Symbol wie
    der Trip, die Zelltoenung bleibt. ``None`` = heutiger Festzustand.

    ``hourly_metric_formats`` (Issue #3097): ``{kennung: einfach}`` des
    Stundenverlaufs aus ``display_config.hourly_metric_formats``, getrennt von
    ``metric_formats``; ``None``/fehlender Eintrag = Roh (byte-gleich).

    Issue #2792 S1c-4b: ``preset`` ist Pflicht ohne Default; die Farben
    folgen der Ampel des Presets (``resolve_ampel(preset)``), die Kopfzelle
    „Profil" zeigt das Label der aufgeloesten Vorlage. ``corridors`` ist ein
    ignoriertes Argument (Markierung abgeschaltet, AC-24).

    Pure Function — keine Seiteneffekte, kein Netzwerk. Kein Score/Winner.

    Args:
        result: ComparisonResult aus ComparisonEngine.
        profile: ohne Wirkung auf die Mail seit #2796 S4a -- Kennzeile, Kopfzelle
            und Abo-Fuss nennen die aufgeloeste Vorlage (``preset``); bewertet
            wird vor dem Rendern (``profile_for_template``).
        warnings: Liste allgemeiner Betriebswarnungen (orange Banner).
        enabled_metrics: Optionale Liste von Renderer-Metrik-IDs (z.B.
            "wind_max"/"cloud_avg"), filtert UND ordnet die numerischen
            Uebersichts-Zeilen in genau dieser Reihenfolge (Issue #1335
            Scheibe 1, AC-1). Die Warn-Zeile "Amtliche Warnungen" ist immer
            sichtbar und immer erste Zeile (AC-7). ``None`` = alle Metriken
            in CV2_METRICS-Reihenfolge (Default, rueckwaertskompatibel).
        hourly_metrics: Optionale Liste von Renderer-Metrik-IDs (Issue #1106,
            z.B. "t2m_c"/"thunder_level"), filtert UND ordnet die Wert-Spalten
            je Stundentabelle in genau dieser Reihenfolge (Issue #1335
            Scheibe 1, AC-2). "wind_direction_deg" erzeugt keine eigene
            Spalte, sondern merged als Kompass-Text in die Wind-Zelle, wenn
            "wind10m_kmh" ebenfalls ausgewaehlt ist (AC-3/AC-4). "Zeit"
            bleibt immer erste Spalte. Ohne Angabe (``None``, nur direkte
            Aufrufe ohne Preset) wird die Vorgabe "nie eingestellt" hier am
            Einstieg ueber ``resolve_hourly_metrics(None)`` aus ihrer einzigen
            Quelle ``compare_hourly_metric_ids`` geholt (#3096); die
            Produktivketten reichen immer eine konkrete Liste.
        hourly_enabled: Issue #1107 -- ``False`` laesst die komplette
            Stundenverlauf-Sektion (Kopf "STUNDEN" + alle Orts-
            Stundentabellen) weg. ``hourly_metrics`` (Spalten-Filter,
            #1106) hat dann keine Wirkung mehr, da die Sektion gar nicht
            gerendert wird. Default ``True`` (rueckwaertskompatibel,
            identisch zum Verhalten vor diesem Slice).
        preset_name: Name des Compare-Presets fuer den Abo-Footer.
        preset: Issue #1969 -- das rohe Preset-Dict; der Fuss "Naechster
            Versand" nennt daraus den echten Termin (Slots, Wochentag,
            ``end_date``, Pause). Fehlt es, steht dort ``NO_VALUE``. Die frueheren
            Parameter ``preset_schedule``/``preset_weekday`` sind entfallen.
        corridors: ohne Wirkung seit Issue #2792 S1c-4b (AC-24); die
            gespeicherten Bereiche bleiben erhalten, markiert wird nicht mehr.
        outlook_enabled: Epic #1301 B4 -- ``True`` zeigt je Ort einen bis zu
            3-Tage-Ausblick (Tagestabelle ohne ACC-Spalte, `show_acc=False`,
            ADR-0005/#710). Default ``False`` (rueckwaertskompatibel; der
            Aufrufer resolved den tatsaechlichen Default ueber
            `resolve_compare_render_options`, s. `report_config_resolver.py`).
        outlook_metrics: Issue #1361/#1368 — Auswahl der Ausblick-Spalten im
            Neuformat (`[{"metric_id", "aggregation"}]`, dasselbe Vokabular
            wie `active_metrics`). Filtert UND ordnet die Wert-Spalten der
            Tagestabelle. `None` (Altbestand) = die bisherigen sieben festen
            Spalten, unveraendert.
        outlook_metric_formats: Issue #2049 — Roh/Einfach je Ausblick-Groesse
            (`{kennung: bool}`, ``True`` = Einfach). `None`/fehlender Eintrag
            = Rohzahl, der Ausblick-Default ist hart "Roh". Wirkt auf den
            Zellentext, NICHT auf die Ampel-Hintergrundtoenung.
        unresolved_count: Issue #1405 S3 -- gewaehlte Eintraege ohne
            Renderer-Zuordnung (``CompareRenderOptions.unresolved_by_channel``).
            Zusammen mit den Groessen ohne Zeilendefinition als Hinweiszeile
            unter der Uebersichtstabelle; bei 0 kein Hinweis.
        lang: Issue #2666 -- Sprache aller Nutzertexte (``de`` byte-gleich zu
            vorher); Kurzformen der Stundentabelle bleiben (ADR-0042).
        show_fallback_notice: Issue #1563 -- ``True`` (nur Briefing) zeigt
            unter der Uebersicht je vertretenem Ort eine Hinweiszeile;
            Default ``False`` (Alarm-Pfade, AC-8). Ohne Vertretung byte-gleich.

    Returns:
        HTML-String (DOCTYPE bis </html>).

    Issue #1360: der frueher akzeptierte, sofort verworfene Parameter
    `top_n_details` (#1104) ist ersatzlos entfallen. Die Mail zeigt immer ALLE
    Orte — ein Aufruf mit `top_n_details=` scheitert jetzt sichtbar mit
    `TypeError` statt still zu wirken wie eine Einstellung.
    """
    warnings = warnings or []
    if hourly_metrics is None:
        hourly_metrics = resolve_hourly_metrics(None)
    # Issue #2792 S1c-4b: Einstieg loest die Ampel des Presets auf (je
    # Rendern, AC-20/AC-25).
    ampel = resolve_ampel(preset)
    locations = location_render_order(result.locations)

    # Issue #1378 (AC-4): Kopfzeilen-Zeitbasis = Ortszeit des ERSTGENANNTEN
    # Ortes der konfigurierten Reihenfolge (`location_render_order`, #1359) --
    # nicht alphabetisch, nicht Serverzeit. #2015 C4-36: erster AUFLOESBARER
    # Ort (uebersprungen statt still auf UTC zurueckgefallen).
    header_tz = first_resolvable_tz(r.location for r in locations) if locations else UTC
    # AC-15/AC-19 f: Kopfzelle „Vorlage" = Label der aufgeloesten Vorlage;
    # #2796 S4a: dieselbe Quelle fuer Kennzeile und Abo-Fuss.
    vorlage_label = t(vorlage_label_schluessel(ampel["template"]), lang)
    header_html = _render_header(result, header_tz, lang, vorlage_label=vorlage_label)
    warnings_html = "".join(_render_warning_banner(w) for w in warnings)
    warn_banner_html = _render_warn_banner(locations, lang)
    # Issue #1349 (Scheibe 3) — geteilter Baustein aus unavailable_hint.py,
    # kein Nachbau. Nur bei gesetztem Flag aufgerufen (AC-2 Byte-Identitaet).
    from output.renderers.email.unavailable_hint import (
        any_official_alerts_unavailable, render_official_alerts_unavailable_html,
    )
    unavailable_banner_html = (
        render_official_alerts_unavailable_html(lang=lang)
        if any_official_alerts_unavailable(locations) else ""
    )

    # Issue #3047 B-OM-2: Preset-Schalter "Amtliche Warnungen" (fehlend = an).
    alerts_enabled = (
        preset.get("official_alerts_enabled") if isinstance(preset, dict) else None
    ) is not False
    # #3122 B5 (AC-36): bei genau einem Ort weder "alle Orte" noch "1 Orte".
    overview_head = (
        t("vergleich.abschnitt.uebersicht", lang),
        tn("vergleich.uebersicht.titel", len(locations), lang),
        t("vergleich.uebersicht.scrollen", lang),
    )
    overview_html = (
        f'<div style="padding:6px 24px 0;">'
        f'{_render_section_head(*overview_head)}'
        f'{_render_overview_table(locations, enabled_metrics, unresolved_count, lang, ampel=ampel, metric_formats=metric_formats, alerts_enabled=alerts_enabled)}</div>'
    )
    # Issue #1563: leer ohne Vertretung -> faellt durch den `if part`-Filter.
    fallback_html = (
        _render_fallback_notice_html(locations, lang, gewitter=gewitter_bereiche(
            enabled_metrics, hourly_metrics if hourly_enabled else (), outlook_enabled,
            outlook_metrics)) if show_fallback_notice else ""
    )
    vortag_html = _render_vortag_html(vortag_zeilen, lang)  # Issue #3342
    # Issue #1278 (Nebenbefund, AC-12): die dritte Angabe war fest "09–16 Uhr" --
    # ein toter Rest des mit #1268 abgeschafften Zeitfensters. Die Bewertung
    # laeuft seit #1268 ueber den ganzen Tag; die Angabe behauptete eine
    # Einschraenkung, die es nicht gibt. Ersatzlos leer (analog zur bereits
    # entfernten Zeitfenster-Zeile im Klartext-Header, comparison.py:77).
    hourly_head = (t("vergleich.abschnitt.stunden", lang),
                   tn("vergleich.stunden.titel", len(locations), lang), "")
    hourly_head_html = (
        f'<div style="padding:26px 24px 0;">'
        f'{_render_section_head(*hourly_head)}</div>'
    ) if hourly_block_visible(locations, hourly_enabled) else ""

    # Issue #1323: der 3-Tage-Ausblick je Ort (Epic #1301 B4) steht direkt
    # unter dessen eigener Stundentabelle, statt als Sammelblock hinter
    # allen Orten. Eine Per-Ort-Schleife (Reihenfolge = Uebersichts-Spalten)
    # statt zwei getrennt gejointen Bloecken. Fail-soft je Ort bleibt
    # erhalten (_render_location_section/_render_location_outlook liefern
    # bei fehlenden Daten "").
    def _per_location(loc, i: int) -> str:
        # Issue #2799 S7b1c: Ampel je Ort mit der Ortshoehe als Bezug (Kopf
        # und Uebersichtstabelle bleiben bei der Preset-Ampel, S7b2).
        ampel_ort = ampel_mit_bezug(ampel, bezug_fuer(loc.location))
        section = (
            _render_location_section(loc, i, hourly_metrics, lang, ampel=ampel_ort,
                                     hourly_metric_formats=hourly_metric_formats)
            if hourly_enabled else ""
        )
        if not outlook_enabled:
            return section
        # Issue #1368: der Ausblick-Kopf nennt den Ort nur dann, wenn der
        # Stundenblock desselben Ortes ihn nicht schon nennt (abgeschalteter
        # Stundenverlauf, fehlende Stundendaten) — sonst waere der Block
        # ortslos.
        return section + _render_location_outlook(
            loc, i, outlook_metrics, with_location=not section,
            outlook_metric_formats=outlook_metric_formats, lang=lang, ampel=ampel_ort,
            time_window=result.time_window,
        )

    per_location_html = "".join(
        _per_location(loc, i) for i, loc in enumerate(locations)
    )

    # Issue #1461 S3b-1: derselbe Baustein wie im Trip-Briefing (kein Nachbau,
    # Teilungs-Invariante). Zeitbasis ist die Kopfzeilen-Zeitzone des
    # erstgenannten Ortes -- `render_compare_html()` kennt keine eigene `tz`.
    from output.renderers.email.undelivered_hint import (
        has_undelivered, render_undelivered_html,
    )
    undelivered_html = (
        render_undelivered_html(undelivered, tz=header_tz, lang=lang)
        if has_undelivered(undelivered) else ""
    )

    legend_html = _render_legend(
        hourly_metrics, hourly_enabled, outlook_metrics, outlook_enabled, lang,
    )
    abo_html = _render_abo_footer(
        preset_name,
        preset,
        {lr.location.id: lr.location for lr in locations},
        len(locations), vorlage_label, lang,
    )
    from output.renderers.email.command_block import render_commands_html
    commands_html = render_commands_html("vergleich", lang=lang)
    app_footer_html = _render_app_footer(lang)

    # Nur nicht-leere Bloecke einreihen (kein Doppel-Newline durch leeren
    # Warn-Lead/keine Warnungen, analog zur Anti-Erosion-Regel aus #1034).
    body_html = "\n".join(
        part for part in (
            header_html, warnings_html, warn_banner_html, unavailable_banner_html,
            overview_html, fallback_html, vortag_html, hourly_head_html, per_location_html,
            undelivered_html, legend_html, abo_html, commands_html, app_footer_html,
        ) if part
    )

    style_block = f"""<style>
body {{ margin:0;padding:0;background:{G_PAPER};font-family:{FONT_UI};color:{G_INK}; }}
.container {{ max-width:680px;margin:0 auto;background:#ffffff; }}
table {{ border-collapse:collapse; }}
th, td {{ vertical-align:top; }}
@media (max-width: 480px) {{
    .container {{ max-width:100% !important; }}
    .header-stats-desktop {{ display:none !important; }}
    .header-stats-mobile {{ display:table !important; }}
    table {{ font-size:12px !important; }}
    .header-wrapper {{ padding:18px !important; }}
}}
</style>"""

    return f"""<!DOCTYPE html>
<html lang="{'en' if lang == 'en' else 'de'}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t('vergleich.kopf.titel_kurz', lang)}</title>
{WEB_FONT_LINK}
{style_block}
</head>
<body>
<div class="container">
{body_html}
</div>
</body>
</html>"""


__all__ = [
    "render_compare_html",
    "CV2_ZEILEN",
    "build_cv2_metrics",
    "build_hour_metrics",
    "derive_row_labels",
    "has_visible_hour_columns",
    "location_render_order",
]
