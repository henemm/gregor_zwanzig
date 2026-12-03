"""
Trip report formatter v2 for email delivery.

Feature 3.1 v2: Hourly segment tables, night block, thunder forecast.
SPEC: docs/specs/modules/trip_report_formatter_v2.md

Generates HTML + plain-text via the channel renderer (β3 Adapter).

DEPRECATION (β3, render-pipeline-consolidation): This class is now a thin
Adapter that delegates RENDER to src.output.renderers.email.render_email().
Domain logic (compact_summary, RiskEngine, subject building)
stays here. β6 will remove this Adapter when all callers move to the
renderer directly. SPEC: docs/specs/modules/output_channel_renderers.md §A8.
"""
from __future__ import annotations

import dataclasses
from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING, Optional
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from app.trip import Trip
    from output.renderers.email.outlook_state_hint import OutlookState
    from services.day_comparison import DayComparison

from utils.timezone import local_dt, local_fmt, local_hour

from app.ampel import ampel_mit_bezug, bezug_fuer, resolve_ampel
from services.windrichtung import segment_peilung_deg, zeilen_wert_kmh
from app.metric_catalog import build_default_display_config, get_col_defs, get_metric, get_metric_by_col_key
from app.models import (
    ExposedSection,
    ForecastDataPoint,
    NormalizedTimeseries,
    RiskLevel,
    RiskType,
    SegmentWeatherData,
    StabilityResult,
    TripReport,
    TripReportConfig,
    UnifiedWeatherDisplayConfig,
    WeatherChange,
)
from app.profile import ActivityProfile
from i18n import Lang
from output.renderers.channel_layout import CHANNEL_LIMITS
from output.renderers.day_window import (
    display_end_time, resolve_configured_window, segment_window_points,
)
import services.alert_urgency as alert_urgency
from services.alert_channel_threshold import resolve_threshold
from services.report_config_resolver import (
    ReportRenderOptions, resolve_report_render_options, resolve_trip_view,
)
from services.risk_engine import RiskEngine
from output.renderers.email import render_email_mit_ampel
from output.renderers.email.helpers import (
    NO_HOURLY_COLUMN_METRIC_IDS,
    build_format_modes,
    build_friendly_keys,
    channel_metric_configs,
    outlook_auswahl,
    telegram_metric_configs,
)
from output.tokens.dto import MetricSpec, TokenLine


class TripReportFormatter:
    """Formatter for trip weather reports (HTML + plain-text email)."""

    _tz: ZoneInfo = ZoneInfo("UTC")

    def format_email(
        self,
        segments: list[SegmentWeatherData],
        trip_name: str,
        report_type: str,
        display_config: Optional[UnifiedWeatherDisplayConfig] = None,
        night_weather: Optional[NormalizedTimeseries] = None,
        thunder_forecast: Optional[dict] = None,
        multi_day_trend: Optional[list[dict]] = None,
        outlook_state: Optional["OutlookState"] = None,
        outlook_horizon_days: Optional[int] = None,
        changes: Optional[list[WeatherChange]] = None,
        stage_name: Optional[str] = None,
        stage_stats: Optional[dict] = None,
        exposed_sections: Optional[list[ExposedSection]] = None,
        tz: Optional[ZoneInfo] = None,
        profile: Optional[ActivityProfile] = None,
        stability_result: Optional[StabilityResult] = None,
        report_config: Optional[TripReportConfig] = None,
        day_comparison: Optional["DayComparison"] = None,
        shortcode: Optional[str] = None,
        stage_total: Optional[int] = None,
        trip_url: Optional[str] = None,
        render_options: Optional[ReportRenderOptions] = None,
        trip: Optional["Trip"] = None,
        has_gap: bool = False,
        undelivered: Optional[list] = None,
        starkregen_hint_text: Optional[str] = None,
        *,
        lang: Lang = "de",
    ) -> TripReport:
        """Format trip segments into HTML + plain-text email.

        ``has_gap`` (Issue #1331/#1334 Fix-Loop 3, F003): explizite,
        vorberechnete Ziel-Datenluecke (Segment-Luecke ODER Nacht-Luecke).
        KEINE eigene Ableitung mehr aus ``night_weather`` hier — das war die
        Ursache des Over-Flaggings (Golden-Tests, ``preview_service.py``, die
        nie Nachtdaten holen, zeigten faelschlich `?`). Der EINZIGE
        Berechnungspunkt ist der echte Versandpfad
        (``notification_service.send_trip_report``, wo ``night_weather``
        real vorliegt — Scheduler #1313) via
        ``notification_service.compute_has_gap()`` (aus
        ``day_window.build_day_window_points()``). Default False:
        Vorschau/Tests/Goldens, die diesen Parameter weglassen, bekommen
        KEINE Luecke unterstellt.
        """
        if not segments:
            raise ValueError("Cannot format email with no segments")

        # Issue #1208: Resolver ist der EINZIGE Ableitungsweg report_config →
        # render-wirksame Optionen. render_options=None (Default) reproduziert
        # das Bestandsverhalten via internem Fallback (AC-4).
        options = render_options or resolve_report_render_options(
            report_config, display_config, report_type,
        )
        # Epic #1319 Scheibe B: EINE Aufloesung des konfigurierten
        # Tagesfensters, an alle vier Kurzformen + Gap-Kopplung durchgereicht.
        _dw_start, _dw_end = resolve_configured_window(
            getattr(report_config, "day_window_start_hour", None),
            getattr(report_config, "day_window_end_hour", None),
        )

        dc = display_config or build_default_display_config()
        # Issue #1394 (T0): Altbestand-Signal VOR der Kanal-Kollabierung
        # messen -- der einzige Zeitpunkt, an dem die Original-Konfiguration
        # Fall A (Feld fehlt/leer) noch von Fall B (bewusste Leerauswahl,
        # alle enabled=False) unterscheidet. Die Kollabierung unten filtert
        # in beiden Faellen auf eine leere Liste (Kritischer Befund, Spec).
        _trip_metrics_altbestand = len(dc.metrics) == 0
        # Issue #1575 Scheibe 3: die SMS-Auswahl muss VOR der Email-Kollabierung
        # gezogen werden -- danach traegt ``dc.metrics`` nur noch die
        # Email-Auswahl und die SMS koennte strukturell nie eine eigene haben.
        _dc_uncollapsed = dc
        # Issue #3096 (ADR-0121): E-Mail-Zeilen EINMAL aus dem Kanal-Listen-
        # Resolver, auf dem UNGEKOLLABIERTEN dc (die Kollabierung unten
        # erzwingt enabled=True, eine zweite Kaskade darauf waere unbewiesen).
        # Die Spaltenfolge der Mail (HTML und Klartext) kommt allein hieraus.
        # Issue #3122: mit den eingeschalteten Briefings des Abos (Vorbelegung
        # des 3-Tages-Ausblicks); traegt das Abo die Tabelle ``placements``,
        # entsteht das View-Model allein daraus.
        _channel_view = resolve_trip_view(report_config, _dc_uncollapsed, report_type)
        _email_rows = _channel_view.email
        # Issue #3098 (ADR-0121): Telegram-Zeilen aus demselben Resolver-Lauf.
        _telegram_rows = _channel_view.telegram
        # Issue #3096 (AC-2): die Datenzeilen folgen fuer JEDEN report_type
        # derselben E-Mail-Liste (dieselbe Kaskade ``trip_channel_metrics``);
        # ohne Kanal-Ebene ist das wie bisher die Grundauswahl (nur enabled).
        # Morgen/Abend unveraendert; ``update``/``alert`` folgen damit neu der
        # E-Mail-Auswahl statt der Grundauswahl (PO-Entscheidung 2026-11-17).
        # Zugestellte Alarm-Mails laufen ueber output/renderers/alert (#921).
        # Issue #434: kanal-bewusste Auflösung (per_report > per_channel > global).
        # Issue #3122: Auswahl, Folge und Roh/Einfach der Mail (HTML, Klartext,
        # Kompakt) kommen allein aus den E-Mail-Zeilen des View-Models
        # (Adapter ``channel_metric_configs``) -- keine zweite Kaskade; davon
        # leben friendly/format/indicator keys, Kacheln, Nacht und Kompakt.
        active_metrics = channel_metric_configs(_email_rows, dc)
        # Force enabled=True on all active metrics so downstream guards don't skip them
        # Issue #2422 S3 (AC-16): Layout-Eintraege tragen keine
        # Erwaehnungsschwelle -- die globale (KL-4, wie in der SMS) wird
        # uebernommen; ein am Layout-Eintrag gesetzter Wert gewinnt.
        _globale_schwelle = {
            mc.metric_id: mc.sms_threshold for mc in _dc_uncollapsed.metrics
        }
        active_metrics = [
            dataclasses.replace(
                mc, enabled=True,
                sms_threshold=(mc.sms_threshold if mc.sms_threshold is not None
                               else _globale_schwelle.get(mc.metric_id)),
            )
            for mc in active_metrics
        ]
        dc = dataclasses.replace(dc, metrics=active_metrics)
        self._tz = tz or ZoneInfo("UTC")
        self._exposed_sections = exposed_sections
        self._friendly_keys = build_friendly_keys(dc)
        trip_id = trip_name.lower().replace(" ", "-")
        trip_id = "".join(c for c in trip_id if c.isalnum() or c == "-")

        # Extract hourly data for each segment
        # Issue #2792 S1c-4b / #3228: EINE Aufloesung der Abo-Ampel (Mail-Zeilen + SMS).
        # #2799 S7b1a: mit Bezugshoehe (hoechster Wegpunkt der Etappe).
        _ampel = ampel_mit_bezug(resolve_ampel(_dc_uncollapsed), bezug_fuer(stage_stats))
        seg_tables = self._window_rows(
            segments, dc, ampel=_ampel, start_hour=_dw_start, end_hour=_dw_end)

        # Night rows (both report types — Issue #1313, gated via dc.show_night_block)
        night_rows = []
        if night_weather and dc.show_night_block:
            last_seg = segments[-1]
            # Bug #398: Nacht-Block beginnt bei der LOKALEN Ankunftsstunde.
            # Issue #1599: Anzeige-Ende statt Alarm-Obergrenze.
            arrival_dt = display_end_time(last_seg.segment)
            arrival_hour = local_hour(arrival_dt, self._tz)
            # Issue #1347: kanonisches Ankunftsdatum aus derselben Quelle wie
            # arrival_hour ableiten (analog day_window-Fix 0b2cc5ed) -- nicht
            # aus dem kontaminierbaren night_weather.data[0].ts.
            # Issue #1402: local_dt() statt rohem .astimezone() -- ein naives
            # end_time (Hausnorm UTC, #1345) sonst als Prozess-Lokalzeit gedeutet.
            arrival_date = local_dt(arrival_dt, self._tz).date()
            night_rows = self._extract_night_rows(
                night_weather, arrival_hour, dc.night_interval_hours, dc,
                arrival_date=arrival_date,
            )

        # Multi-day trend (respects config — scheduler already filters by report_type)
        effective_trend = multi_day_trend if multi_day_trend else None

        # F2: Compact summary (natural-language per stage)
        compact_summary = None
        if options.show_compact_summary:
            compact_summary = self._generate_compact_summary(
                segments, stage_name, dc, night_weather, has_gap=has_gap,
                day_window_start_hour=_dw_start, day_window_end_hour=_dw_end,
                report_type=report_type, lang=lang,
            )

        # β3 Adapter (§A2/§A6): RENDER an pure renderer delegieren.
        # Domain-Werte (compact_summary) sind oben berechnet; tz,
        # exposed_sections, friendly_keys werden als explizite kwargs übergeben.
        token_line = TokenLine(
            stage_name=stage_name or trip_name,
            report_type=report_type,  # type: ignore[arg-type]
            trip_name=trip_name,
        )
        # Issue #1208: die 4 toten #790-Toggles (show_quick_take_tags,
        # show_highlights, daily_summary_metrics, show_metrics_summary) werden
        # NICHT mehr aus report_config gelesen (RENDER_NEUTRAL, strukturell
        # wirkungslos seit #790 — render_email() absorbiert sie in
        # **_ignored). Bestandsverhalten bleibt identisch, weil diese Werte
        # dort ohnehin nie in den Output einfliessen.
        # F001/F002 (#750/#752): Defense-in-Depth für den Vortag-Vergleich-Toggle.
        # AC-3: show_yesterday_comparison=False → Sektion erscheint NICHT.
        if not options.show_yesterday_comparison:
            day_comparison = None
        # Issue #623 AC-5: Sendezeit für das Kontext-Label im HTML-Trend-Block.
        _sent_at = datetime.now(timezone.utc)
        # Issue #1720 S1 (F001) / S2: Ausblick-Spalten GENAU EINMAL aufloesen,
        # aus dem UNGEKOLLABIERTEN Stand (Muster #1575) -- der Ausblick hat
        # keine Kanal-Ebene. Dieselbe Variable geht an render_email() (HTML,
        # Klartext, Kompakt) UND an render_telegram_bubbles(); ein zweiter
        # Aufruf koennte die beiden Konsumenten spaeter auseinanderlaufen
        # lassen (ADR-0055 Punkt 4).
        # Issue #3122: Auswahl und Folge aus ``view.outlook`` (``()`` -> ``[]``
        # = Block entfaellt in HTML, Klartext, Kompakt und Telegram).
        _outlook_metrics, _ = outlook_auswahl(_channel_view.outlook)
        email_html, email_plain = render_email_mit_ampel(
            token_line,
            segments=segments,
            seg_tables=seg_tables,
            display_config=dc,
            night_rows=night_rows,
            night_weather=night_weather,
            has_gap=has_gap,
            day_window_start_hour=_dw_start,
            day_window_end_hour=_dw_end,
            thunder_forecast=thunder_forecast,
            multi_day_trend=effective_trend,
            outlook_state=outlook_state,
            outlook_horizon_days=outlook_horizon_days,
            outlook_metrics=_outlook_metrics,
            # Issue #3096: Spaltenfolge aus dem Resolver (oben, ungekollabiert).
            email_rows=_email_rows,
            changes=changes,
            stage_name=stage_name,
            stage_stats=stage_stats,
            compact_summary=compact_summary,
            tz=self._tz,
            exposed_sections=exposed_sections,
            friendly_keys=self._friendly_keys,
            profile=profile,
            stability_result=stability_result,
            show_stage_stats=options.show_stage_stats,
            show_stability=options.show_stability,
            sent_at=_sent_at,
            day_comparison=day_comparison,
            stage_total=stage_total,
            trip_url=trip_url,
            email_format=options.email_format,
            trip_metrics_altbestand=_trip_metrics_altbestand,
            # Issue #1425 Schritt 1: trip.corridors markiert Stundentabellen-
            # Zellen im HTML-Teil (Durchreichweg trip.py:193 -> render_email
            # -> render_html, geteilter Baustein mit dem Compare-Renderer).
            corridors=trip.corridors if trip is not None else None,
            # Issue #1461 S3b-1: Vorfaelle als expliziter kwarg — der
            # Renderer bleibt rein und laedt nichts nach (Spec §A1/§A5/§A6).
            # Ohne den kwarg (Vorschau, Goldens, CLI) unveraendert.
            undelivered=undelivered,
            starkregen_hint_text=starkregen_hint_text,
            # Issue #2664/#2665: Sprache der Mail (HTML, Klartext, Kompakt).
            lang=lang,
            ampel=_ampel,  # #2799 S7b1a: nur HTML-Teil
        )
        first_agg = segments[0].aggregated
        email_subject = self._generate_subject(
            trip_name, report_type, segments[0].segment.start_time,
            stage_name=stage_name,
            temp_max_c=first_agg.temp_max_c,
            wind_max_kmh=first_agg.wind_max_kmh,
            gust_max_kmh=first_agg.gust_max_kmh,
            tz=self._tz,
            shortcode=shortcode,
            lang=lang,  # Issue #2671
        )

        # Issue #1001: Multi-Bubble-Telegram-Rendering (ersetzt #360-Narrow-Body).
        # Reine Zusatzberechnung — email_plain bleibt unveraendert.
        # Issue #1719 Scheibe 2 (K2): Telegram folgt ohne eigene Kanal-Ebene
        # der GRUNDAUSWAHL, nicht der kollabierten E-Mail-Auswahl (analog dem
        # _dc_uncollapsed-Muster fuer SMS, #1575). seg_tables (oben, Z. 146)
        # bleibt fuer die E-Mail unveraendert (AC-6) -- Telegram bekommt eine
        # EIGENE, aus derselben unverfaelschten Basis gebaute Zeilenmenge,
        # sonst blieben Telegram-Zellen leer ("-"), weil _dp_to_row() nur
        # Metriken eintraegt, die in der uebergebenen dc enabled sind.
        # Issue #3098 (ADR-0121): die Menge/Folge/Format kommt ausschliesslich
        # aus der Resolver-Telegram-Liste (Adapter ``telegram_metric_configs``).
        # Seit #3277 traegt das Modell keine Kanal-Ebenen mehr; die Klasse
        # ist die Basisklasse (keine Unterklassen-Methode liest einen Altpfad).
        _dc_telegram = UnifiedWeatherDisplayConfig(**{
            **{f.name: getattr(_dc_uncollapsed, f.name)
               for f in dataclasses.fields(UnifiedWeatherDisplayConfig) if f.init},
            "metrics": telegram_metric_configs(_telegram_rows, _dc_uncollapsed),
        })
        seg_tables_telegram = self._window_rows(
            segments, _dc_telegram, ampel=_ampel, start_hour=_dw_start, end_hour=_dw_end)
        # Adversary F004 (S2-Fix-Runde): dc=_dc_telegram statt dc=_dc_uncollapsed
        # -- render_telegram_bubbles() liest dc NICHT nur fuer die
        # Spalten-/Zeilenermittlung (render_for_channel(), idempotent gegen
        # eine bereits kaskadierte dc), sondern narrow.py:735/741/776 lesen
        # dc.get_enabled_metric_ids() DIREKT, ohne durch get_metrics_for_channel()
        # zu gehen. Mit _dc_uncollapsed (der rohen, ungefilterten Grundauswahl)
        # blieb die Telegram-Kurzuebersicht + Fusszeile (Sicht/0°C-Grenze/
        # Gewitter) vom D1-D4-Schnitt UNBERUEHRT -- eine Metrik mit
        # evening_enabled=False erschien dort trotzdem (als "-"-Geisterzeile
        # bzw., mit passenden Segment-Aggregaten, mit echtem Zahlenwert).
        # _dc_telegram traegt die Resolver-Telegram-Liste (#3098) -- EINE
        # Quelle fuer Tabellenspalten, Kurzuebersicht, Fusszeile UND
        # Windrichtung-Merge.
        from output.renderers.narrow import render_telegram_bubbles_mit_ampel
        telegram_bubbles_result = render_telegram_bubbles_mit_ampel(
            segments=segments,
            seg_tables=seg_tables_telegram,
            dc=_dc_telegram,
            report_type=report_type,
            tz=self._tz,
            trip_name=trip_name,
            # #2429 (B3): Telegram zeigt SEINE Roh/Einfach-Wahl, nicht die der
            # (kollabierten) E-Mail.
            friendly_keys=build_friendly_keys(_dc_telegram),
            # #3047 Runde 7 (#3063 P2): Roh/Einfach je Zeile wie in der Mail
            # (sonst zeigte die Windrichtung Roh den Kompasswert).
            format_modes=build_format_modes(_dc_telegram),
            stability_result=stability_result,
            multi_day_trend=effective_trend,
            outlook_state=outlook_state,
            outlook_horizon_days=outlook_horizon_days,
            # #1720 S2: DIESELBE Aufloesung wie fuer render_email() -- der
            # Ausblick hat keine Kanal-Ebene, also NICHT aus _dc_telegram.
            outlook_metrics=_outlook_metrics,
            day_comparison=day_comparison,
            night_weather=night_weather,
            trip=trip,
            has_gap=has_gap,
            day_window_start_hour=_dw_start,
            day_window_end_hour=_dw_end,
            starkregen_hint_text=starkregen_hint_text,
            lang=lang,  # Issue #2671: Versand reicht die Nutzersprache durch
            ampel=_ampel,  # #2799 S7b1a: dieselbe bezugsbereinigte Ampel
        )
        telegram_bubbles = [b.text for b in telegram_bubbles_result]
        telegram_actions_markup = (
            telegram_bubbles_result[-1].reply_markup if telegram_bubbles_result else None
        )

        from output.renderers.sms_trip import (
            SMSTripFormatter,
            SMS_MULTI_SYMBOLS_BY_METRIC, SMS_NULLFORM_METRIC_IDS,
            SMS_SYMBOL_BY_METRIC, build_extended_metric_specs, sms_rows_to_maps,
        )
        # Issue #3099 (ADR-0121): Menge, Nutzer-Position und Roh/Einfach der
        # SMS kommen aus der SMS-Liste des Resolvers (unkollabierte dc, Muster
        # #3096/#3098); der Altpfad get_metrics_for_channel("sms") entfaellt.
        # Die Editor-Reihenfolge wirkt immer (#2422 S2a); Warnblock bleibt hinten.
        sms_metric_ids, _sms_position_by_metric, _sms_format_by_metric = (
            sms_rows_to_maps(_channel_view.sms)
        )
        # Issue #2792 S1c-4b (E1, Spec v1.5 Punkt 4): die frueheren SMS-
        # Schwellwerte aus `MetricConfig.sms_threshold` (#624/#1482) entfallen;
        # die SMS bekommt die Ampel derselben dc wie die Mail (unten).
        # Bug #944: SMS-Symbole ohne aktive Metrik als deaktivierte Specs führen,
        # damit SD/SL nicht erscheinen, wenn die Metrik im Trip nicht gewählt ist —
        # unabhängig davon, ob Schneedaten in der Vorhersage vorhanden sind.
        # Issue #1677: die Schleife deckt jetzt BEIDE Faelle ab (aktiv UND
        # abgewaehlt), nicht mehr nur die Abwahl -- vorher entstand fuer
        # AKTIVE Kern-/Wintersport-Symbole (R/PR/W/G/SD/SL/NS24+) gar keine
        # Spec (Builder nutzte den spec=None-Default-Zweig), also auch keine
        # Stelle, an der eine Nutzer-Position haengen konnte. enabled/disabled
        # bleibt dabei exakt die bisherige Bug-#944-Logik.
        active_metric_ids = sms_metric_ids
        _disabled_sms_specs = [
            MetricSpec(
                symbol=sym,
                enabled=metric_id in active_metric_ids,
                position=_sms_position_by_metric.get(metric_id),
            )
            for metric_id, sym in SMS_SYMBOL_BY_METRIC.items()
            if (
                # Fix-Loop #1660 B: die 14 erweiterten Metriken sind hier
                # AUSGENOMMEN -- sie bekommen unten ueber build_extended_metric_
                # specs() eine Spec in BEIDEN Faellen (aktiv UND abgewaehlt), nicht
                # nur bei Abwahl. Ohne diese Ausnahme entstuenden doppelte Specs
                # fuer dasselbe Symbol.
                metric_id not in SMS_NULLFORM_METRIC_IDS
                # 'thunder' bekommt seine Spec(s) ausschliesslich ueber die
                # SMS_MULTI_SYMBOLS_BY_METRIC-Schleife unten (TH:/TH+:) --
                # sonst entstuende ein zweiter, konkurrierender 'TH:'-Eintrag.
                and metric_id != "thunder"
            )
        ]
        # Root-Cause-Fix (Adversary/Staging-E2E #1660 B, Prod-Bug): vorher
        # bekamen aktive der 14 Metriken KEINE Spec -> builder.py's
        # `if spec is None and not samples: continue` liess sie bei fehlenden
        # Daten komplett entfallen statt die Null-Form (§9) zu rendern.
        _disabled_sms_specs += build_extended_metric_specs(
            active_metric_ids, _sms_position_by_metric, _sms_format_by_metric,
        )
        # Issue #1410 §6: die Temperatur-Token erscheinen NUR bei aktivierter
        # Metrik -- dasselbe Pruefmuster wie oben fuer SD/SL. Anders als dort
        # wird die Spec in BEIDEN Faellen mitgegeben: nur so kann der Builder
        # "aktiviert, aber keine Daten" (Null-Form, §9) von "gar nicht
        # gewaehlt" (kein Token) unterscheiden.
        # Issue #1415: gilt jetzt auch fuer die GEMESSENE Temperatur (N/K/D);
        # sie war bis dahin unbedingt und blieb als einzige Groesse auch nach
        # Abwahl in der SMS stehen.
        # Issue #1677 DEC-5: alle Symbole EINER Mehrfach-Symbol-Metrik
        # erben dieselbe position (EIN Metrik-Anker, kein Pro-Symbol-Drift).
        _disabled_sms_specs += [
            MetricSpec(
                symbol=sym,
                enabled=metric_id in active_metric_ids,
                position=_sms_position_by_metric.get(metric_id),
            )
            for metric_id, syms in SMS_MULTI_SYMBOLS_BY_METRIC.items()
            for sym in syms
        ]
        # Issue #1728 Scheibe 1 (DEC-4): das zusaetzliche Auswertungs-Gate
        # (_AGG_GATE_SYMBOLS, #1660 A Mechanismus 2) entfaellt ersatzlos.
        # K/D/FK/FD haengen jetzt an je eigenen Katalog-Groessen
        # (temperature_day_low/_high, wind_chill_day_low/_high), die die
        # Schleife oben bereits generisch ueber SMS_MULTI_SYMBOLS_BY_METRIC
        # gegen active_metric_ids prueft -- zwei parallele Gating-Mechanismen
        # fuer dieselbe Frage waeren der Fehler, den DEC-1 vermeidet.
        # Issue #1461 S3b-2a: SMS-Kanal-Schwelle des Trips -> niedrigste
        # amtliche Warnstufe fuer den Kurznachrichten-Bericht. Ohne gesetzten
        # Wert gilt die SMS-Vorbelegung aus der einen Quelle (#2801: 'mittel').
        _sms_alert_min_level = alert_urgency.min_official_level_for_threshold(
            resolve_threshold(
                "sms", trip.alert_channel_thresholds if trip else None,
            )
        )
        # Issue #868: SMS-Text immer erzeugen (max 160 Zeichen, Standard-SMS-Limit).
        _sms_kwargs = dict(
            stage_name=stage_name or trip_name,
            report_type=report_type,
            thunder_forecast=thunder_forecast,
            disabled_specs=_disabled_sms_specs or None,
            night_weather=night_weather,
            has_gap=has_gap,
            day_window_start_hour=_dw_start,
            day_window_end_hour=_dw_end,
            sms_alert_min_level=_sms_alert_min_level,
            # Issue #2792 S1c-4b: Ampel aus derselben dc wie die Mail.
            ampel=_ampel,
        )
        sms_text = SMSTripFormatter().format_sms(
            segments, tz=self._tz, max_length=160, **_sms_kwargs,
        )
        # Issue #3100 (ADR-0124 Nr. 8, ADR-0121 Nr. 6): die Premium-SMS folgt
        # dem SMS-Text, hat aber die kuerzere Grenze 153 (channel_layout.py).
        # Passt der SMS-Text, ist es derselbe Text; sonst kuerzt derselbe
        # Formatter nach derselben Regel (vom Listenende, Warnung bleibt).
        # Bewusst KEINE eigene Premium-Auswahl (#2801).
        _premium_max = CHANNEL_LIMITS["premium_sms"]["max_chars"]
        premium_sms_text = (
            sms_text if len(sms_text) <= _premium_max
            else SMSTripFormatter().format_sms(
                segments, tz=self._tz, max_length=_premium_max, **_sms_kwargs,
            )
        )

        # Issue #3706: Telegram-Kurzform = derselbe SMS-Text, ein Token je
        # Zeile (gleiche Kuerzung, normalisiert byte-gleich zu ``sms_text``).
        telegram_kurzform_text = SMSTripFormatter().format_sms(
            segments, tz=self._tz, max_length=160, trenner="\n", **_sms_kwargs,
        )

        # Issue #1001 AC-10: telegram_kurzform ist wirkungslos (Kurzuebersicht-
        # Bubble erscheint unabhaengig vom Flag) — der fruehere Text-Anhang-
        # Zweig (Issue #614) entfaellt. Feld bleibt aus Altdaten-Kompatibilitaet
        # auf UnifiedWeatherDisplayConfig bestehen, wird hier nur nicht mehr
        # abgefragt.

        return TripReport(
            trip_id=trip_id,
            trip_name=trip_name,
            report_type=report_type,
            generated_at=datetime.now(timezone.utc),
            segments=segments,
            email_subject=email_subject,
            email_html=email_html,
            email_plain=email_plain,
            sms_text=sms_text,
            premium_sms_text=premium_sms_text,
            telegram_kurzform_text=telegram_kurzform_text,
            telegram_bubbles=telegram_bubbles,
            telegram_actions_markup=telegram_actions_markup,
            triggered_by="schedule" if not changes else "change_detection",
            changes=changes if changes else [],
        )

    # ------------------------------------------------------------------
    # Data extraction (shared between HTML and plain-text)
    # ------------------------------------------------------------------

    def _extract_hourly_rows(
        self, seg_data: SegmentWeatherData, dc: UnifiedWeatherDisplayConfig,
        *, ampel: dict, points: Optional[list[ForecastDataPoint]] = None,
    ) -> list[dict]:
        """Extract hourly data points of one segment.

        ``points`` (Issue #3091): die Stundenpunkte des Tagesfensters fuer
        diesen Etappenteil (``day_window.segment_window_points``) -- der
        Versandpfad uebergibt sie immer, damit die Etappentabelle dem
        Tagesfenster folgt (ADR-0035) und nicht der Gehzeit. Nur Direktaufrufe
        ohne Fenster-Kontext (``points=None``) filtern wie bisher auf die
        Segmentzeit.

        ``ampel`` (Issue #3228): aufgeloeste Abo-Ampel fuer den Seitenkanal
        ``_wind_unerwuenscht_kmh``; Pflicht ohne Default."""
        # WEATHER-04: Error-Segment hat keine Timeseries
        if seg_data.has_error or seg_data.timeseries is None:
            return []

        if points is None:
            start_h = seg_data.segment.start_time.hour
            # Issue #1599: Anzeige-Ende statt Alarm-Obergrenze (Ziel-Segment).
            end_h = display_end_time(seg_data.segment).hour
            points = []
            for dp in seg_data.timeseries.data:
                h = dp.ts.hour
                # Bug #399: Mitternachts-Übergang (start_h > end_h, z. B. 23…01).
                if (start_h <= h <= end_h) if start_h <= end_h else (h >= start_h or h <= end_h):
                    points.append(dp)
        # Issue #3228: Fahrtpeilung einmal je Segment (Windrichtung).
        peilung = segment_peilung_deg(seg_data.segment)
        rows = []
        for dp in points:
            row = self._dp_to_row(dp, dc)
            # Issue #3228: Seitenkanal fuer die Windrichtungs-Ampel (km/h),
            # nur wenn Modus != aus und ein Wert bestimmbar ist.
            unerwuenscht = zeilen_wert_kmh(ampel, dp, peilung)
            if unerwuenscht is not None:
                row["_wind_unerwuenscht_kmh"] = unerwuenscht
            rows.append(row)
        return rows

    def _window_rows(
        self, segments: list[SegmentWeatherData], dc: UnifiedWeatherDisplayConfig,
        *, ampel: dict, start_hour: int, end_hour: int,
    ) -> list[list[dict]]:
        """Stundenzeilen je Etappenteil im Tagesfenster (#3091, EINE Regel:
        ``day_window.segment_window_points``)."""
        return [
            self._extract_hourly_rows(
                s, dc, ampel=ampel,
                points=segment_window_points(segments, i, self._tz, start_hour, end_hour),
            )
            for i, s in enumerate(segments)
        ]

    def _extract_night_rows(
        self,
        night_weather: NormalizedTimeseries,
        arrival_hour: int,
        interval: int = 2,
        dc: Optional[UnifiedWeatherDisplayConfig] = None,
        arrival_date: Optional[date] = None,
    ) -> list[dict]:
        """Aggregate night data into 2h blocks from arrival to 06:00.

        Issue #1347: ``first_date`` verankert auf ``arrival_date`` (das
        kanonische Ankunftsdatum), NICHT auf ``night_weather.data[0].ts`` --
        letzteres kann durch WeatherCacheService's "covers"-Regel eine
        breitere, ungetrimmte Roh-Zeitreihe sein, die vor der echten Ankunft
        beginnt (Vortags-Kontamination). ``arrival_date`` ist optional mit
        Fallback auf das Bestandsverhalten (data[0].ts.date()), damit
        Direktaufrufer ohne segments (Tests/Vorschau) unveraendert bleiben --
        der echte Render-Pfad (format_email) liefert es kanonisch.
        """
        dc = dc or build_default_display_config()
        if not night_weather.data:
            return []

        # Issue #1402: local_dt() statt rohem .astimezone() -- s. Begruendung
        # oben bei arrival_date.
        first_date = arrival_date or local_dt(night_weather.data[0].ts, self._tz).date()

        # Step 1: Filter to night range
        night_dps: list[ForecastDataPoint] = []
        for dp in night_weather.data:
            dp_local_dt = local_dt(dp.ts, self._tz)
            h = dp_local_dt.hour
            is_same_day = dp_local_dt.date() == first_date
            is_next_day = dp_local_dt.date() == first_date + timedelta(days=1)
            in_range = (is_same_day and h >= arrival_hour) or (is_next_day and h <= 6)
            if in_range:
                night_dps.append(dp)

        if not night_dps:
            return []

        # Step 2: Group into 2h blocks
        blocks: dict[tuple, list[ForecastDataPoint]] = {}
        for dp in night_dps:
            dp_local_dt = local_dt(dp.ts, self._tz)
            block_start = dp_local_dt.hour - (dp_local_dt.hour % interval)
            block_key = (dp_local_dt.date(), block_start)
            blocks.setdefault(block_key, []).append(dp)

        # Step 3: Aggregate each block
        rows = []
        for block_key in sorted(blocks.keys()):
            dps = blocks[block_key]
            row = self._aggregate_night_block(dps, dc, interval)
            rows.append(row)

        return rows

    def _aggregate_night_block(
        self,
        dps: list[ForecastDataPoint],
        dc: UnifiedWeatherDisplayConfig,
        interval: int = 2,
    ) -> dict:
        """Aggregate data points in a 2h night block into a single row."""
        h = local_hour(dps[0].ts, self._tz)
        block_hour = h - (h % interval)
        row: dict = {"time": f"{block_hour:02d}"}
        merge_wind_dir = self._should_merge_wind_dir(dc)

        for mc in dc.metrics:
            if not mc.enabled:
                continue
            if mc.metric_id == "wind_direction" and merge_wind_dir:
                continue
            # #1484: Nachtfenster-Skalar, keine Stundenspalte — EINE Quelle
            # der Regel: email/helpers.NO_HOURLY_COLUMN_METRIC_IDS.
            if mc.metric_id in NO_HOURLY_COLUMN_METRIC_IDS:
                continue
            try:
                metric_def = get_metric(mc.metric_id)
            except KeyError:
                continue
            # Issue #2209 / PO-Regel #710/#715: nicht waehlbare Metriken
            # (selectable=False, z.B. temperature_cold) still ignorieren.
            if not metric_def.selectable:
                continue

            # Collect non-None values
            values = [
                v for dp in dps
                if (v := getattr(dp, metric_def.dp_field, None)) is not None
            ]

            if not values:
                row[metric_def.col_key] = None
                continue

            # Special handling for enum types
            if metric_def.dp_field == "thunder_level":
                # Issue #1214 Scheibe 6: kanonische Ordnungsquelle statt lokalem Dict.
                from output.metric_format import max_thunder
                row[metric_def.col_key] = max_thunder(values)
                continue
            if metric_def.dp_field == "precip_type":
                row[metric_def.col_key] = values[-1]
                continue

            # Night aggregation rule:
            # Multi-agg metrics with "min" → use min (Temperatur, Nullgradgrenze)
            # All others → use their default_aggregations[0]
            agg = metric_def.default_aggregations[0]
            if len(metric_def.default_aggregations) > 1 and "min" in metric_def.default_aggregations:
                agg = "min"

            if agg == "min":
                row[metric_def.col_key] = min(values)
            elif agg == "max":
                row[metric_def.col_key] = max(values)
            elif agg == "sum":
                row[metric_def.col_key] = sum(values)
            elif agg == "avg":
                row[metric_def.col_key] = sum(values) / len(values)
            else:
                row[metric_def.col_key] = values[0]

        if merge_wind_dir and "wind" in row:
            import math
            dirs = [dp.wind_direction_deg for dp in dps if dp.wind_direction_deg is not None]
            if dirs:
                sin_sum = sum(math.sin(math.radians(d)) for d in dirs)
                cos_sum = sum(math.cos(math.radians(d)) for d in dirs)
                avg_deg = round(math.degrees(math.atan2(sin_sum / len(dirs), cos_sum / len(dirs))) % 360)
                row["_wind_dir_deg"] = avg_deg
            else:
                row["_wind_dir_deg"] = None

        # DNI-based emoji fields — use last data point's is_day, avg DNI, worst WMO
        row["_is_day"] = dps[-1].is_day if hasattr(dps[-1], 'is_day') else None
        dni_vals = [dp.dni_wm2 for dp in dps if getattr(dp, 'dni_wm2', None) is not None]
        row["_dni_wm2"] = sum(dni_vals) / len(dni_vals) if dni_vals else None
        # Issue #347: precompute sunny hours (h) for this block via the single
        # source of truth — sum of per-hour fractions, NOT the fraction of an avg.
        from services.weather_metrics import WeatherMetricsService
        row["_sunny_hours"] = WeatherMetricsService.calculate_sunny_hours(dps)
        from services.weather_metrics import _WMO_SEVERITY
        wmo_vals = [dp.wmo_code for dp in dps if getattr(dp, 'wmo_code', None) is not None]
        row["_wmo_code"] = max(wmo_vals, key=lambda c: _WMO_SEVERITY.get(c, 0)) if wmo_vals else None
        # Issue #1475 Nachbesserung (Punkt 2a): Hagel-Kennzeichen des Blocks
        # ueber die geteilte Aggregation (ja > unbekannt > nein).
        from output.metric_format import hail_priority
        row["_hail_flag"] = hail_priority(getattr(dp, "hail_flag", None) for dp in dps)
        from output.metric_format import union_of_max_carriers
        row["_thunder_signals"] = union_of_max_carriers(
            (dp.thunder_level, getattr(dp, "thunder_level_signals", None)) for dp in dps
        )

        return row

    def _dp_to_row(self, dp: ForecastDataPoint, dc: UnifiedWeatherDisplayConfig) -> dict:
        """Convert a single ForecastDataPoint to a row dict using MetricCatalog.

        Wind direction merging: When wind_direction has friendly format ON
        and wind is also enabled, the compass direction is appended to the
        wind value (e.g. "20 NW") instead of creating a separate column.
        """
        row: dict = {"time": f"{local_hour(dp.ts, self._tz):02d}"}
        merge_wind_dir = self._should_merge_wind_dir(dc)
        for mc in dc.metrics:
            if not mc.enabled:
                continue
            if mc.metric_id == "wind_direction" and merge_wind_dir:
                continue  # Merged into wind column below
            # #1484: Nachtfenster-Skalar, keine Stundenspalte — EINE Quelle
            # der Regel: email/helpers.NO_HOURLY_COLUMN_METRIC_IDS.
            if mc.metric_id in NO_HOURLY_COLUMN_METRIC_IDS:
                continue
            try:
                metric_def = get_metric(mc.metric_id)
            except KeyError:
                continue
            # Issue #2209 / PO-Regel #710/#715: nicht waehlbare Metriken
            # (selectable=False, z.B. temperature_cold) still ignorieren.
            if not metric_def.selectable:
                continue
            row[metric_def.col_key] = getattr(dp, metric_def.dp_field, None)
        if merge_wind_dir and "wind" in row:
            row["_wind_dir_deg"] = getattr(dp, "wind_direction_deg", None)
        # DNI-based emoji fields (SPEC: weather_emoji_dni.md)
        row["_is_day"] = getattr(dp, "is_day", None)
        row["_dni_wm2"] = getattr(dp, "dni_wm2", None)
        # Issue #347: precompute sunny hours (h) for this single hour.
        from services.weather_metrics import WeatherMetricsService
        row["_sunny_hours"] = WeatherMetricsService.calculate_sunny_hours([dp])
        row["_wmo_code"] = getattr(dp, "wmo_code", None)
        # Issue #1475 Nachbesserung (Punkt 2a): Seitenkanal fuer das Hagel-
        # Kennzeichen der Stunde — Quelle des Doppelrings in der Gewitter-Spalte.
        row["_hail_flag"] = getattr(dp, "hail_flag", None)
        row["_thunder_signals"] = getattr(dp, "thunder_level_signals", None)
        return row

    # ------------------------------------------------------------------
    # Column definitions
    # ------------------------------------------------------------------

    def _visible_cols(self, rows: list[dict]) -> list[tuple[str, str]]:
        """Return (key, label) for columns present in rows, ordered by MetricCatalog."""
        if not rows:
            return []
        keys = set(rows[0].keys()) - {"time"}
        return [(k, label) for k, label, _ in get_col_defs() if k in keys]

    def _build_units_legend(self, rows: list[dict]) -> str:
        """Build grouped units legend from visible columns.

        Groups metrics with the same unit, e.g. 'Temp, Feels °C · Wind, Gust km/h'.
        Uses display_unit if set, otherwise unit. Skips metrics without unit.
        """
        cols = self._visible_cols(rows)
        if not cols:
            return ""
        from collections import OrderedDict
        groups: OrderedDict[str, list[str]] = OrderedDict()
        for col_key, col_label in cols:
            try:
                m = get_metric_by_col_key(col_key)
            except KeyError:
                continue
            unit = m.display_unit if m.display_unit else m.unit
            if not unit:
                continue
            groups.setdefault(unit, []).append(col_label)
        if not groups:
            return ""
        parts = [f"{', '.join(labels)} {unit}" for unit, labels in groups.items()]
        return "Einheiten: " + " · ".join(parts)

    # ------------------------------------------------------------------
    # Subject
    # ------------------------------------------------------------------

    def _generate_subject(
        self,
        trip_name: str,
        report_type: str,
        dt: datetime,
        *,
        stage_name: Optional[str] = None,
        temp_max_c: Optional[float] = None,
        wind_max_kmh: Optional[float] = None,
        gust_max_kmh: Optional[float] = None,
        tz: ZoneInfo,
        shortcode: Optional[str] = None,
        lang: Lang = "de",
    ) -> str:
        """Generate §11-konformes E-Mail-Subject via output.subject filter.

        β2: Migrated from inline format to build_email_subject(token_line).
        Fix-Iteration 1 (2026-04-27): D/W/G Wetter-Tokens aus aggregated
        Segment-Werten befuellen — vorher endete das Subject bei `Abend —`.

        Spec: docs/specs/modules/output_subject_filter.md v1.0

        Wenn stage_name nicht gesetzt ist, wird das Datum als Stage-Substitut
        verwendet, damit Multi-Tag-Reports im Postfach unterscheidbar bleiben.

        Issue #1402: `tz` ist PFLICHTPARAMETER — der einzige Aufrufer
        (`format_email()`) uebergibt immer `self._tz` (zu diesem Zeitpunkt
        bereits gesetzt). Der fruehere `dt.strftime()`-Rohzweig ohne `tz`
        ist entfallen (genau der Bug #397 (F002) zugrunde liegende Fehler).
        """
        from output.subject import build_email_subject
        from output.tokens.dto import TokenLine

        # Issue #921: kein produktiver Aufrufer mit report_type='alert' mehr —
        # Alert-Versand läuft über output/renderers/alert/render.py. Toter
        # 'alert'→'update'-Sonderfall entfernt; report_type wird durchgereicht.
        rt = report_type
        # Stage-Name = explizite Stage falls vorhanden, sonst Datum als Diskriminator.
        # Bug #397 (F002): Datums-Fallback in Ortszeit, nicht UTC — sonst springt
        # das Datum bei Segment-Start nahe UTC-Mitternacht auf den falschen Tag.
        stage = stage_name if stage_name else local_fmt(dt, tz, "%d.%m.%Y")

        # AC-2 (#799): D/W/G-Kürzel nicht im E-Mail-Betreff — lesbar für Nicht-Techniker.
        # Token-Whitelist bleibt für SMS aktiv (output/subject.py unverändert).
        line = TokenLine(
            stage_name=stage,
            report_type=rt,  # type: ignore[arg-type]
            tokens=(),
            trip_name=trip_name,
            shortcode=shortcode or None,
        )
        return build_email_subject(line, lang=lang)

    # ------------------------------------------------------------------
    # Risk (per segment, used for overview)
    # ------------------------------------------------------------------

    # Risk labels for RiskEngine → formatter display
    _RISK_LABELS: dict[tuple[RiskType, RiskLevel], str] = {
        (RiskType.THUNDERSTORM, RiskLevel.HIGH): "⚠️ Thunder",
        (RiskType.THUNDERSTORM, RiskLevel.MODERATE): "⚠️ Thunder Risk",
        # Issue #1474 (AC-12): deutsches Wort statt generischem englischen
        # Fallback ("Thunderstorm") -- die einzige LOW-Instanz im ganzen
        # System (s. Spec Known Limitations).
        # Issue #2176: LOW traegt keine Gewitter-Ereignisbehauptung mehr --
        # dieselbe Umstellung wie `sms_trip._SMS_RISK_LABELS`.
        (RiskType.THUNDERSTORM, RiskLevel.LOW): "⚠️ Luftmasse leicht",
        (RiskType.WIND, RiskLevel.HIGH): "⚠️ Storm",
        (RiskType.WIND, RiskLevel.MODERATE): "⚠️ High Wind",
        (RiskType.RAIN, RiskLevel.HIGH): "⚠️ Heavy Rain",
        (RiskType.RAIN, RiskLevel.MODERATE): "⚠️ Heavy Rain",
        (RiskType.WIND_CHILL, RiskLevel.HIGH): "⚠️ Extreme Cold",
        (RiskType.POOR_VISIBILITY, RiskLevel.HIGH): "⚠️ Low Visibility",
        (RiskType.WIND_EXPOSITION, RiskLevel.HIGH): "⚠️ Exposed Ridge/Storm",
        (RiskType.WIND_EXPOSITION, RiskLevel.MODERATE): "⚠️ Exposed Ridge/Wind",
    }

    def _determine_risk(self, segment: SegmentWeatherData) -> tuple[str, str]:
        """Determine segment risk level via RiskEngine (F8 v2.0)."""
        engine = RiskEngine()
        assessment = engine.assess_segment(
            segment,
            exposed_sections=getattr(self, '_exposed_sections', None),
        )
        if not assessment.risks:
            return ("none", "✓ OK")
        top = assessment.risks[0]  # Sorted: HIGH first
        label = self._RISK_LABELS.get(
            (top.type, top.level), f"⚠️ {top.type.value.title()}"
        )
        return (top.level.value, label)

    # ------------------------------------------------------------------
    # Value formatting helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _should_merge_wind_dir(dc: UnifiedWeatherDisplayConfig) -> bool:
        """Check if wind_direction should be merged into wind column.

        Issue #435: trigger switched from `use_friendly_format` bool to
        `format_mode == "scale"`. Default (legacy) behaviour preserved via
        catalog default_format_mode="scale" for wind_direction.
        """
        from output.renderers.email.helpers import should_merge_wind_dir
        return should_merge_wind_dir(dc)

    # ------------------------------------------------------------------
    # F2: Compact summary generation
    # ------------------------------------------------------------------

    def _generate_compact_summary(
        self,
        segments: list[SegmentWeatherData],
        stage_name: Optional[str],
        dc: UnifiedWeatherDisplayConfig,
        night_weather: Optional[NormalizedTimeseries] = None,
        *,
        has_gap: bool = False,
        day_window_start_hour: Optional[int] = None,
        day_window_end_hour: Optional[int] = None,
        report_type: str = "evening",
        lang: Lang = "de",
    ) -> Optional[str]:
        """Generate compact natural-language summary for the stage."""
        if not segments or not stage_name:
            return None
        from output.renderers.compact_summary import CompactSummaryFormatter
        from output.renderers.day_window import DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR
        formatter = CompactSummaryFormatter()
        _start = DAY_WINDOW_START_HOUR if day_window_start_hour is None else day_window_start_hour
        _end = DAY_WINDOW_END_HOUR if day_window_end_hour is None else day_window_end_hour
        return formatter.format_stage_summary(
            segments, stage_name, dc, tz=self._tz, night_weather=night_weather,
            has_gap=has_gap,
            day_window_start_hour=_start,
            day_window_end_hour=_end,
            report_type=report_type,
            lang=lang,
        )

    @staticmethod
    def _shorten_stage_name(name: str, max_len: int = 25) -> str:
        """Shorten stage name like 'Tag 3: von Sóller nach Tossals Verds' → 'Sóller → Tossals Verds'."""
        import re
        m = re.match(r"(?:Tag\s+\d+[:\s]*)?von\s+(.+?)\s+nach\s+(.+)", name, re.IGNORECASE)
        if m:
            short = f"{m.group(1)} → {m.group(2)}"
            return short[:max_len] if len(short) > max_len else short
        return name[:max_len] if len(name) > max_len else name
