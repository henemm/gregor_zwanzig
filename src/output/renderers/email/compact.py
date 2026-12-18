"""Compact plain-text e-mail renderer (Issue #722).

Pure function render_compact(): builds a minimal ASCII-only text body with
fixed sections: header + official alerts + metrics overview + outlook + footer.
Baustein-toggles (show_highlights, daily_summary, etc.) are intentionally
ignored — compact always shows only overview + outlook (PO decision).
#3047 WV6: official alerts stand first, directly after the header.

SPEC: docs/specs/modules/issue_722_email_compact_format.md
"""
from __future__ import annotations

import inspect
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional
from zoneinfo import ZoneInfo

from app.ampel import resolve_ampel
from app.models import SegmentWeatherData, UnifiedWeatherDisplayConfig
from i18n import Lang, t
from utils.ascii_fold import fold_ascii
from utils.timezone import local_fmt

from output.renderers.day_window import DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR
from output.renderers.fallback_notice import (
    build_fallback_lines, select_fallback_meta, trip_gewitter_satz,
)
from output.renderers.trip_metric_ids import resolve_trip_active_metrics
from output.renderers.compare_outlook_metric_ids import outlook_columns
from output.renderers.email.helpers import (
    _AMPEL_STAGE_TONES,
    build_confidence_hint, build_metrics_summary_pills, build_origin_footer,
    format_trend_tokens, render_origin_footer_text,
)
from output.renderers.email.thunder_branch import (
    thunder_cell_compact, thunder_column_index,
)
from output.renderers.email.profile_signature import profile_signature
from output.renderers.email.plain import _report_heading
from output.renderers.alert.official_alerts import (
    collect_trip_alert_entries, render_official_alerts_plain,
)
from output.renderers.email.unavailable_hint import (
    any_official_alerts_unavailable, render_official_alerts_unavailable_plain,
)
from output.renderers.email.undelivered_hint import (
    has_undelivered, render_undelivered_plain,
)
from output.renderers.email.outlook_state_hint import (
    OutlookState as _OutlookState, render_outlook_state_plain,
)

if TYPE_CHECKING:
    from app.models import NormalizedTimeseries, StabilityResult
    from output.renderers.email.outlook_state_hint import OutlookState
from app.profile import ActivityProfile

# ---------------------------------------------------------------------------
# ASCII transliteration map
# ---------------------------------------------------------------------------
_ASCII_MAP = str.maketrans({
    "·": "-", "—": "-", "–": "-",
    "↑": "+", "↓": "-",
    "°": "",
    "⚡": "T", "━": "=",
})


def _ascii(text: str) -> str:
    """Transliterate to pure ASCII: typographic symbols locally, umlauts/
    accents via the shared fold_ascii() (single source of truth, #1253)."""
    text = text.translate(_ASCII_MAP)
    return fold_ascii(text)


# Issue #795/AC-10: ASCII-Schwerezeichen je Ampelstufe (compact, 7bit/ASCII).
# Stufenindex 0..3 == _AMPEL_STAGE_TONES (SSoT mit der #759-Stundentabelle und
# der HTML/Plain-Pill-Faerbung). gruen → "" · gelb → "!" · orange → "!!" ·
# rot → "!!!". Klasse 2 / neutral / unbekannt → "" (kein Praefix).
_AMPEL_ASCII_SEVERITY = ("", "!", "!!", "!!!")


def _severity_prefix(tone: str) -> str:
    """Leitet das ASCII-Schwerezeichen aus DERSELBEN Ampelstufe ab wie die
    HTML/Plain-Pills (kein zweites Schwellen-Hardcoding). KEIN rohes
    [AMPEL_*]/[TONE]-Marker mehr."""
    if tone in _AMPEL_STAGE_TONES:
        return _AMPEL_ASCII_SEVERITY[_AMPEL_STAGE_TONES.index(tone)]
    return ""


def _compact_thunder_field(tok: dict, stage: dict, lang: Lang = "de") -> str:
    """Gewitterspalte der Kompakt-Ausblick-Zeile (#1671).

    Nutzt denselben Entscheidungs-Helfer wie ``render_outlook_plain()`` und
    ``_outlook_lines()`` (thunder_branch.resolve_thunder_day_branch) -- Tagesteil
    mit Onset-Uhrzeit (Wort@Stunde + optionaler Peak-Zusatz -- #1493 loest
    insoweit die Zeichengleichheits-Zusicherung AC-13 aus #1680 S5a ab),
    Nachtteil als Zusatz MIT Uhrzeit. KEIN Herkunfts-Zusatz
    (``thunder_day_origin`` wird bewusst nicht gelesen, PO-Entscheidung 1 der
    Spec -- der Herkunfts-Teil von AC-13 bleibt fuer die Kompakt-Mail in
    Kraft).

    #1848 A3: der Zellenbau ist nach ``thunder_branch.thunder_cell_compact()``
    gewandert -- dieselbe Quelle ruft jetzt auch der konfigurierbare
    Ausblick-Zweig unten. Diese Funktion bleibt als benannte Aufrufstelle
    stehen (Bestands-Tests und Lesbarkeit der Zeile), traegt aber keine
    eigene Formatierung mehr.
    """
    return thunder_cell_compact(tok, stage, lang=lang)


# Issue #2665: dieselben Schluessel wie Klartext/HTML (``mail.stabilitaet.*``);
# ``_ascii`` faltet "—"/Umlaute -- fuer Deutsch exakt der fruehere Kompakt-Text.
_STABILITY_LABELS = ("STABIL", "WECHSELHAFT", "FRAGIL")


def _stability_text(label: str, lang: Lang) -> str:
    if label in _STABILITY_LABELS:
        # i18n-dynamic: mail.stabilitaet.
        return _ascii(t(f"mail.stabilitaet.{label.lower()}", lang))
    return _ascii(t("mail.stabilitaet.unbekannt", lang, label=label))


def _ausblick_name(lang: Lang) -> str:
    return _ascii(t("mail.ausblick.name", lang))


def render_compact(*, dc: UnifiedWeatherDisplayConfig, **kwargs) -> str:
    """Einstieg ohne Ampel: loest die Abo-Ampel aus ``dc`` auf (#2799 S7b1b).

    Parameter wie ``render_compact_mit_ampel`` (ohne ``ampel``)."""
    return render_compact_mit_ampel(dc=dc, ampel=resolve_ampel(dc), **kwargs)


def render_compact_mit_ampel(
    *,
    segments: list[SegmentWeatherData],
    dc: UnifiedWeatherDisplayConfig,
    multi_day_trend: Optional[list[dict]],
    # #1720 S2: fertig aufgeloeste Ausblick-Spalten (trip_report.py, aus dem
    # UNGEKOLLABIERTEN dc) -- None = Altbestand (feste Felder), [] = bewusst
    # geleerte Auswahl (ganzer Block entfaellt).
    outlook_metrics: Optional[list[dict]] = None,
    outlook_state: Optional["OutlookState"] = None,
    outlook_horizon_days: Optional[int] = None,
    stability_result: Optional["StabilityResult"],
    tz: ZoneInfo,
    report_type: str,
    trip_name: str,
    stage_name: Optional[str],
    stage_stats: Optional[dict],
    profile: Optional[ActivityProfile] = None,
    night_weather: Optional["NormalizedTimeseries"] = None,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    trip_metrics_altbestand: bool = True,
    undelivered: Optional[list] = None,
    lang: Lang = "de",
    # #2799 S7b1b: Ampel des Einstiegs (Abo oder bezugsbereinigt), Pflicht.
    ampel: dict,
    **_ignored,
) -> str:
    """Render compact plain-text e-mail body. Pure function.

    Ignores all baustein-toggles; always shows header + alerts + metrics +
    outlook + footer.
    Returns ASCII-only string (str.isascii() == True guaranteed).
    """
    sig = profile_signature(profile, lang=lang)

    # --- Defensive Guard: leere Segment-Liste ---
    if not segments:
        guard_lines: list[str] = []
        guard_lines.append(f"{sig.eyebrow}")
        guard_lines.append(_report_heading(trip_name, report_type, lang))
        if stage_name:
            guard_lines.append(stage_name)
        guard_lines.append("")
        guard_lines.append("-" * 40)
        guard_lines.append(t("mail.fusszeile.erstellt", lang,
                             zeit=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')))
        return _ascii("\n".join(guard_lines))

    lines: list[str] = []

    # --- Header ---
    report_date = local_fmt(segments[0].segment.start_time, tz, "%d.%m.%Y")
    lines.append(f"{sig.eyebrow}")
    lines.append(_report_heading(trip_name, report_type, lang))
    if stage_name:
        lines.append(stage_name)
    lines.append(report_date)
    if stage_stats:
        parts = []
        if "distance_km" in stage_stats:
            parts.append(f"{stage_stats['distance_km']:.1f} km")
        if "ascent_m" in stage_stats:
            parts.append(f"+{stage_stats['ascent_m']:.0f}m")
        if "descent_m" in stage_stats:
            parts.append(f"-{stage_stats['descent_m']:.0f}m")
        if parts:
            lines.append(" | ".join(parts))
    lines.append("")

    # #3047 WV6 (AC-25): Warnblock direkt nach dem Kopf, vor jedem
    # Metrik-Inhalt -- dieselbe Stelle wie im Klartext (plain.py).
    # Issue #1087: amtliche Warnungen — kurze Textzeile je Eintrag
    # (Sicherheitsrelevanz, gemeinsamer Renderer, Epic #1073 Punkt 6).
    _alert_entries = collect_trip_alert_entries(segments)
    if _alert_entries:
        lines.append(f"== {t('mail.kompakt.warnungen', lang)} ==")
        for _line in render_official_alerts_plain(_alert_entries, lang=lang):
            lines.append(_ascii(f"  ! {_line}"))
        lines.append("")

    # Issue #1348: Hinweis "amtliche Warnungen nicht abrufbar" — orthogonal zu
    # echten Warnungen, ASCII-Praefix "!!", nur bei gesetztem Ausfall-Flag.
    if any_official_alerts_unavailable(segments):
        lines.append(_ascii(
            f"  {render_official_alerts_unavailable_plain(ascii_safe=True, lang=lang)}"
        ))
        lines.append("")

    # --- Metriken-Ueberblick --- Issue #1394 (T2b): gemeinsamer Resolver
    # statt eigener Ersatzliste. Ueberschrift + Pillen-Schleife entfallen,
    # wenn keine Pillen entstehen (AC-3; Fall A gewinnt erstmals den
    # Standard-Satz statt einer leeren Ueberschrift, AC-6).
    metric_ids = resolve_trip_active_metrics(
        dc.metrics, altbestand=trip_metrics_altbestand,
    )
    # Issue #2792 S1c-4b / #2799 S7b1b: die Ampel kommt vom Einstieg.
    # (E1): Erwaehnung nach der Ampel, `sms_threshold` wirkt nicht mehr.
    # Issue #1728 Scheibe 1 (DEC-5): unbedingt die Spanne, kein Lesen von
    # ``mc.aggregations``.
    pills = build_metrics_summary_pills(
        segments, metric_ids, tz=tz,
        night_weather=night_weather, has_gap=has_gap,
        day_window_start_hour=day_window_start_hour,
        day_window_end_hour=day_window_end_hour, lang=lang,
        ampel=ampel, report_type=report_type,
    ) if metric_ids else []
    if pills:
        lines.append(f"== {_ascii(t('mail.pille.ueberschrift', lang))} ==")
        for label, tone in pills:
            # Issue #795/AC-10: dezentes ASCII-Schwerezeichen aus der Ampelstufe
            # statt rohem [AMPEL_*]/[TONE]-Marker (gruen→kein, gelb→!, orange→!!,
            # rot→!!!; Klasse 2/neutral→kein).
            prefix = _severity_prefix(tone)
            lead = f"{prefix} " if prefix else ""
            lines.append(f"  {lead}{label}")
    # Issue #3903: fehlende Gewitterdaten direkt unter den Werten.
    gewitter_satz = trip_gewitter_satz(
        segments, night_weather, multi_day_trend, outlook_metrics,
        werte_gezeigt="thunder" in metric_ids, lang=lang, ascii_safe=True, tz=tz)
    if gewitter_satz:
        lines.append(f"  {gewitter_satz}")
    if pills or gewitter_satz:
        lines.append("")

    # --- Ausblick: Grosswetterlage + Naechste Etappen ---
    if stability_result is not None:
        lines.append(_stability_text(stability_result.label, lang))
        lines.append("")

    confidence_hint = build_confidence_hint(
        segments, now=datetime.now(tz), tz=tz, lang=lang,
    )
    if confidence_hint:
        lines.append(_ascii(confidence_hint))
        lines.append("")

    # #1720 S2: eine bewusst geleerte Auswahl ([]) laesst den GESAMTEN
    # Ausblick entfallen -- auch den Zustands-Fallback. Der Nutzer hat den
    # Abschnitt abgewaehlt, nicht nur die Spalten. None (Altbestand) faellt
    # unveraendert in die bisherigen Zweige.
    if outlook_metrics != []:
        if multi_day_trend:
            lines.append(_ausblick_name(lang))
            if outlook_metrics is not None:
                # Label-Wert-Muster wie render_outlook_plain() (outlook.py:333)
                # -- kein drittes Format. Bei 1..N frei gewaehlten Spalten
                # traegt das Label die Zuordnung, nicht die Spaltenposition.
                columns = outlook_columns(outlook_metrics)
                # #1848 A3: Gewitterspalte aus DEMSELBEN Zellenbau wie der
                # feste Zweig darunter (_compact_thunder_field) -- `cells`
                # traegt dort nur das Stufenwort ohne Onset-Uhrzeit und
                # Nachtanteil.
                gew_index = thunder_column_index(columns)
                for stage in multi_day_trend:
                    weekday = stage.get("weekday", "")
                    # #3260 S1b: ASCII-Fassung (Bewoelkung Wortstufe statt
                    # Emoji-Kurzname); Altbau-Zeilen ohne sie: Text.
                    cells = stage.get("cells_ascii") or stage.get("cells") or []
                    texte = [cells[i] if i < len(cells) else "–"
                             for i in range(len(columns))]
                    if gew_index is not None:
                        texte[gew_index] = _compact_thunder_field(
                            format_trend_tokens(stage, lang=lang, ampel=ampel), stage, lang,
                        )
                    values = "  ".join(
                        f"{c['label']} {texte[i]}" for i, c in enumerate(columns)
                    )
                    lines.append(_ascii(f"{weekday:<3} {values}".rstrip()))
            else:
                for stage in multi_day_trend:
                    tok = format_trend_tokens(stage, lang=lang, ampel=ampel)
                    weekday = stage.get("weekday", "")
                    name = stage.get("name", "")
                    thunder_field = _compact_thunder_field(tok, stage, lang)
                    line = (
                        f"{weekday:<3} {name:<26} {tok['temp_str']:<8} "
                        f"{tok['precip_str']:<5} {tok['wind_str']:<5} {thunder_field}"
                    )
                    lines.append(_ascii(line))
            lines.append("")
        elif outlook_state is not None and outlook_state != _OutlookState.FOUND:
            # Fix #1486: benannter Zustand statt stiller Leerstelle. ascii_safe,
            # weil der Compact-Body durchgaengig ASCII ist ("!!" statt "⚠️").
            lines.append(_ausblick_name(lang))
            lines.append(_ascii(render_outlook_state_plain(
                outlook_state, outlook_horizon_days, ascii_safe=True, lang=lang,
            )))
            lines.append("")

    # Issue #1461 S3b-1: "E-Mail" heisst BEIDE Mail-Formate — das Kurzformat
    # zeigt denselben Abschnitt (AC-9), ascii_safe wie der uebrige Body.
    if has_undelivered(undelivered):
        lines.append(_ascii(render_undelivered_plain(
            undelivered, tz=tz, ascii_safe=True, lang=lang,
        )))
        lines.append("")

    # --- Footer ---
    lines.append("-" * 40)
    lines.append(t("mail.fusszeile.erstellt", lang,
                   zeit=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')))
    model_name = segments[0].timeseries.meta.model if segments[0].timeseries else "n/a"
    lines.append(t("mail.fusszeile.daten", lang, provider=segments[0].provider,
                   modell=model_name))

    # Issue #1492 S2b AC-2: Herkunfts-Vertretung war in der Kompakt-Mail
    # bisher gar nicht sichtbar (0 von 7 Ausgaben) — dieselben Zeilen wie in
    # Vollversion und Telegram, aus dem geteilten Modul (R6). Steht VOR
    # _ascii(), das Umlaute faltet. Segmentauswahl GETEILT ueber alle vier
    # Ausgaben (`select_fallback_meta`) — sie durchsucht alle Etappen.
    lines.extend(build_fallback_lines(select_fallback_meta(segments), lang=lang))

    # Issue #1241/warnmail-Spec AC-5 (Befund 4a): Herkunfts-Fußzeile VOR
    # _ascii() (faltet '·' → '-', kurz halten wegen 2048-Byte-Limit des
    # Compact-Validators) -- Zeile 2 zeigt die echte Datenquelle
    # (`segments[0].provider`), nicht mehr den internen Renderer-Pfad.
    lines.append(render_origin_footer_text(build_origin_footer(
        "trip-briefing", "compact", source=segments[0].provider, lang=lang,
    )))

    body = "\n".join(lines)
    return _ascii(body)


# #2799 S7b1b: der Einstieg ``render_compact`` reicht per ``**kwargs`` durch, zeigt
# aber die Parameter des Ziels (ohne ``ampel``) -- Muster ``html.py``.
_ZIEL = inspect.signature(render_compact_mit_ampel)
render_compact.__signature__ = _ZIEL.replace(
    parameters=[p for p in _ZIEL.parameters.values() if p.name != "ampel"])
