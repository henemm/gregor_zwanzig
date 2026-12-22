"""
Comparison Renderers — extracted from the former NiceGUI compare page (Epic #129 Phase A.1; the source module was removed in Phase A.3).

Pure-function renderers that turn ComparisonResult into HTML / Plain-Text for
email delivery. No NiceGUI dependency.

``render_comparison_html()`` war seit Issue #253 ein bestaetigter toter
Alt-Renderer (Score/Winner-Vertrag, nie vom echten Versandpfad aufgerufen --
``render_compare_email()`` nutzt ausschliesslich ``output.renderers.email.
compare_html.render_compare_html()``) und wurde mit Issue #1110 ENTFERNT
(koordiniert mit #1108). ``render_comparison_text()`` wurde im selben Zug auf
den v2-Vertrag umgestellt: kein Score/🏆 mehr, stattdessen Uebersicht +
amtliche Warnungen je Ort, Stundentabellen fuer alle Orte.

SPEC: docs/specs/epic_129a_1_compare_helpers.md
SPEC (v2): docs/specs/modules/issue_1110_compare_mail_v2.md
"""
from __future__ import annotations

from typing import Optional

from app.ampel import ampel_mit_bezug, ampel_seite, bezug_fuer, resolve_ampel
from app.metric_catalog import form as katalog_form, get_metric
from app.models import Corridor, MetricConfig, UnifiedWeatherDisplayConfig
from app.profile import ActivityProfile
from app.user import ComparisonResult, LocationResult
from i18n import Lang, t, tn
from i18n.format import fmt_date_numeric, fmt_weekday
from output.renderers.channel_layout import (
    CHANNEL_LIMITS, render_for_channel, selection_gap_notice,
)
from output.renderers.fallback_notice import (
    build_compare_fallback_lines, build_fallback_lines, ort_gewitter_satz,
)
from output.renderers.telegram_blocks import (
    AMPEL_PUNKT, aufklappbar, esc, pre_tabelle, symbol as _katalog_symbol, warn_zeile, wert_zeile,
)
# #3712: Ausblick-Zeilenbau liegt beim Trip-Renderer, Orte nutzen denselben Code.
from output.renderers.narrow import (  # _ausblick_tageszeilen: Re-Export (#3712-Tests)
    _TG_TABLE_WIDTH, _ausblick_tageszeilen, _zellen_packen, ausblick_teile,  # noqa: F401
    tabellen_geteilt, vermerke_gebuendelt,
)
from output.renderers.compare_metric_catalog import (
    COMPARE_METRIC_CATALOG, kuerzel_metric_id_for,
)
from output.renderers.compare_metric_ids import FRONTEND_TO_RENDERER_METRIC_ID
from output.renderers.email.compare_html import (
    CV2_ZEILEN, _bezug_aktiv, _bezug_zelle, _build_location_outlook_rows,
    _daily_summary, _hour_zeilen,
    _column_legend_text, _fmt_precip_type, _fmt_thunder,
    _fmt_visibility_overview, _metric_value, _should_merge_wind_dir,
    _units_legend_text, _visible_hour_metrics, derive_row_labels, fmt_word_cell,
    gewitter_bereiche, hour_cell_texts, hourly_block_visible, legend_visible,
    loc_hail_flag, loc_thunder_gap, loc_thunder_signals, location_render_order, rowless_count,
    select_cv2_rows,
)
from output.renderers.email.outlook_state_hint import (
    OutlookState, render_outlook_state_plain,
)
from output.renderers.email.unavailable_hint import (
    any_official_alerts_unavailable, render_official_alerts_unavailable_plain,
)
from output.renderers.email.undelivered_hint import (
    has_undelivered, render_undelivered_plain,
)
from utils.timezone import (
    first_resolvable_tz, local_dt, local_fmt, local_hour, local_stamp, location_tz, tz_abbrev,
)
from output.renderers.email.outlook import render_outlook_plain
from output.metric_format import NO_VALUE, format_value, hat_luecke, stunden_marke_erlaubt
# Nicht-abrufbar-Marker der SMS (sms_format.md §3.4d, Issue #3047 B-L2).
from output.tokens.builder import UNAVAILABLE_SYMBOL as _UNAVAILABLE_SYMBOL
from output.renderers.alert.official_alerts import (
    _word_boundary_truncate,
    build_official_alert_notices,
    official_alert_source_label,
    render_official_alerts_plain,
)
import services.alert_urgency as alert_urgency

# Issue #2991 (#1986 NEU-10): Klartext-Format je Uebersichts-Zeilenschluessel
# als REINE Zuordnung -- ohne eigene Reihenfolge, ohne eigene Zeilenwahl.
# Zeilenmenge, Folge und Auswahl-Luecke kommen allein aus `CV2_METRICS` und
# dem gemeinsamen Filter `select_cv2_rows` (compare_html.py), derselben
# Quelle wie im HTML-Teil. Wert-Quelle bleibt `_metric_value` (HTML-Paritaet,
# #1285); die Zellformate kommen aus dem zentralen Format-Katalog wie im
# HTML-Teil (`213°`, `4.0 h`, `40%`; Issue #3431, #3707, ADR-0095, #1481).
_PLAIN_FMT: dict[str, object] = {
    "temp_max": lambda v: format_value("temperature", v, style="plain"),
    "wind_max": lambda v: format_value("wind", v, style="plain"),
    "temp_min": lambda v: format_value("temperature", v, style="plain"),
    "gust_max": lambda v: format_value("wind", v, style="plain"),
    "wind_direction_avg": lambda v: format_value("wind_direction", v, style="plain"),
    "wind_chill_min": lambda v: format_value("temperature", v, style="plain"),
    "wind_chill_max": lambda v: format_value("temperature", v, style="plain"),
    "cloud_low_avg": lambda v: format_value("cloud_low", v, style="plain"),
    "cloud_mid_avg": lambda v: format_value("cloud_mid", v, style="plain"),
    "cloud_high_avg": lambda v: format_value("cloud_high", v, style="plain"),
    "precip_sum": lambda v: f"{v:.1f} mm",
    "pop_max": lambda v: f"{v:.0f}%",
    "thunder_max": _fmt_thunder,
    "uv_max": lambda v: f"{v:.0f}",
    "visibility_min": _fmt_visibility_overview,
    "freezing_level": lambda v: f"{v:.0f} m",
    "humidity_avg": lambda v: f"{v:.0f}%",
    "dewpoint_avg": lambda v: format_value("temperature", v, style="plain"),
    "pressure_avg": lambda v: f"{v:.0f} hPa",
    "precip_type": _fmt_precip_type,
    "snowfall_limit": lambda v: f"{v:.0f} m",
    "sunny_hours": lambda v: format_value("sunshine", v, style="plain"),
    "cloud_avg": lambda v: format_value("cloud_total", v, style="plain"),
    "snow_depth_cm": lambda v: format_value("snow_depth", v, style="plain"),
    "snow_new_cm": lambda v: f"{v:.0f} cm",
}


def _pruefe_plain_fmt(fmt_map: dict, cv2_zeilen) -> None:
    """Fail-fast (#2991, ersetzt `_sort_by_cv2_order`): die Format-Zuordnung
    deckt exakt die CV2-Schluessel ohne ``warn``. Abweichung -> ``ValueError``
    mit dem betroffenen Schluessel; keine Zeile faellt still weg."""
    cv2_keys = [m["key"] for m in cv2_zeilen if m["key"] != "warn"]
    nur_plain = [k for k in fmt_map if k not in cv2_keys]
    nur_cv2 = [k for k in cv2_keys if k not in fmt_map]
    if nur_plain or nur_cv2:
        raise ValueError(
            "_PLAIN_FMT and CV2_METRICS diverge: "
            f"only in _PLAIN_FMT: {nur_plain}; only in CV2_METRICS: {nur_cv2}"
        )


_pruefe_plain_fmt(_PLAIN_FMT, CV2_ZEILEN)

# Abgeleitete Sicht fuer Telegram, Compact, Orte-SMS und Placements
# (Renderer-Metrik-ID, Kanal-Label-Schluessel, Format) in CV2-Folge (#1356).
# Das Kanal-Label ``vergleich.zeile.<key>`` gilt nur fuer den Telegram-Pfad;
# die Mail leitet ihre Beschriftung aus `derive_row_labels` ab (#1401 A2b).
_PLAIN_ROWS: tuple[tuple[str, str, object], ...] = tuple(
    (m["key"], f"vergleich.zeile.{m['key']}", _PLAIN_FMT[m["key"]])
    for m in CV2_ZEILEN if m["key"] != "warn"
)

# Beschriftungs-Quelle des Klartext-Zwillings: dieselben Register-Verknuepfungen
# wie im HTML-Pfad, nach Zeilen-Key ansprechbar (Issue #1401 A2b).
_CV2_BY_KEY: dict[str, dict] = {m["key"]: m for m in CV2_ZEILEN}


def render_comparison_text(
    result: ComparisonResult,
    profile: Optional[ActivityProfile] = None,
    enabled_metrics: list[str] | None = None,
    *,
    outlook_enabled: bool = False,
    outlook_metrics: list[dict] | None = None,
    outlook_metric_formats: dict[str, bool] | None = None,
    hourly_metrics: list[str] | None = None,
    hourly_enabled: bool = True,
    undelivered: list | None = None,
    unresolved_count: int = 0,
    lang: Lang = "de",
    show_fallback_notice: bool = False,
    preset: dict,
    metric_formats: dict[str, bool] | None = None,
    hourly_metric_formats: dict[str, bool] | None = None,
    vortag_zeilen: list | None = None,
) -> str:
    """
    Render ComparisonResult als Klartext (v2, Issue #1110). ``lang``: #2666.
    ``metric_formats`` (Issue #3039): Roh/Einfach je Uebersichtszeile aus
    ``channel_layouts["email"]``; ``None`` = heutiger Festzustand.
    ``hourly_metric_formats`` (Issue #3097): Roh/Einfach je Stundenverlauf-
    Spalte, derselbe Einfach-Zweig wie im HTML; ``None`` = Roh.
    ``preset`` (Issue #2792 S1c-4a/4b): rohes Vergleichs-Preset, Pflicht ohne
    Default; seine Ampel bewertet die Ausblick-Zeilen.
    ``show_fallback_notice`` (Issue #1563): Vertretungshinweis je Ort unter
    der Uebersicht, nur Briefing; Default ``False``.

    Kein Score/🏆 mehr. Je Ort: amtliche Warnungen zuerst (#3047 WV6), dann
    Uebersichtswerte (Warnungen via
    ``render_official_alerts_plain()``, kein Copy-Paste, ADR-0011). Danach
    kompakte Stundentabellen fuer ALLE Orte (kein Rang-Praefix, keine
    Top-N-Beschraenkung mehr).

    Args:
        result: ComparisonResult aus ComparisonEngine.
        profile: Optional ActivityProfile (aktuell ohne Einfluss auf den
            Klartext-Inhalt, akzeptiert fuer API-Konsistenz mit
            ``render_compare_html``).
        enabled_metrics: Issue #1125. Filtert die Uebersichts-Zeilen je Ort
            auf die enthaltenen Renderer-Metrik-IDs (z.B. "temp_max",
            "wind_max") und bestimmt seit Issue #1359 auch deren
            REIHENFOLGE (Listenposition = Reihenfolge). ``None`` = kein
            Filter (alle Zeilen in Standard-Reihenfolge,
            Rueckwaertskompatibilitaet). Spiegelt exakt die Semantik von
            ``_visible_metrics()`` im HTML-Pfad
            (``output.renderers.email.compare_html``). Amtliche Warnungen
            bleiben davon unabhaengig immer sichtbar.
        hourly_metrics: Issue #1366 F003 (Staging-Fund, AC-4): Spalten-Filter
            fuer die Stundenzeile je Ort, exakt dieselbe Semantik wie im
            HTML-Pfad (``_visible_hour_metrics``) -- nur die gewaehlten, in der
            gewaehlten Reihenfolge. Ohne Angabe (``None``, nur direkte Aufrufe)
            gilt wie im HTML-Pfad die Vorgabe aus ``resolve_hourly_metrics(None)``
            (einzige Quelle ``compare_hourly_metric_ids``, #3096).
        hourly_enabled: Issue #1366 F003: ``False`` laesst den gesamten
            Stundenverlauf-Abschnitt (Ueberschrift + Tabellenzeilen) je Ort
            entfallen -- der 3-Tage-Ausblick haengt NICHT an dieser
            Bedingung und bleibt unveraendert sichtbar (Issue #1323).
        undelivered: Issue #1461 S3b-1 (AC-17): Vorfaelle, die seit dem
            letzten Briefing einen Kanal nicht erreicht haben. GLEICHER
            geteilter Baustein wie HTML-Pfad und Trip-Briefing. Der
            Klartext-Teil wird mitgesendet (`send_compare_report(...,
            plain_text_body=text_body)`) und ist kein toter Pfad -- ein hier
            fehlender Baustein wird von KEINEM Pflicht-Validator gefunden
            (`email_spec_validator` liest nur den HTML-Body; genau so blieb
            in #1366 `hourly_enabled` im Klartext monatelang wirkungslos).
            ``None``/leer = kein Abschnitt, keine Ueberschrift.
        unresolved_count: Issue #1405 S3 -- wie im HTML-Pfad: gewaehlte
            Eintraege ohne Renderer-Zuordnung; zusammen mit den Groessen ohne
            Zeile EINE Hinweiszeile unter der Uebersicht (Baustein
            ``selection_gap_notice``), bei 0 keine.

    Returns:
        Klartext-String fuer die E-Mail.
    """
    _ = profile  # akzeptiert fuer API-Konsistenz, aktuell ohne Wirkung
    if hourly_metrics is None:
        from output.renderers.compare_hourly_metric_ids import resolve_hourly_metrics

        hourly_metrics = resolve_hourly_metrics(None)
    # Issue #2792 S1c-4b: Einstieg loest die Ampel des Presets auf (fuer die
    # Ausblick-Zeilen).
    ampel = resolve_ampel(preset)

    target_date = result.target_date
    created_at = result.created_at
    # Zentraler Orts-Reihenfolge-Helfer (#1359, loest die alphabetische
    # Sortierung vom 2026-07-08 ab): die vom Nutzer eingestellte Ortsfolge
    # (`location_ids`) bleibt, identisch zu render_compare_html() -- keine
    # Doppel-Logik.
    locations = location_render_order(result.locations)
    if not locations:
        return t("vergleich.allgemein.keine_daten", lang)

    lines: list[str] = []
    lines.append(t("vergleich.kopf.titel", lang))
    lines.append("=" * 24)
    # #2210 C2-52: beide Sprachen ueber die sprachfesten i18n-Helfer (locale-unabhaengig).
    datum = f"{fmt_weekday(target_date, lang, kurz=False)}, {fmt_date_numeric(target_date, lang)}"
    lines.append(t("vergleich.kopf.datum", lang, datum=datum))
    # Issue #1268: Zeitfenster-Zeile ersatzlos entfernt (Bewertung = ganzer Tag).
    # Issue #1378 (AC-4/AC-8): Ortszeit des ERSTGENANNTEN Ortes plus
    # erkennbares Zeitzonen-Kuerzel -- identische Zeitbasis und identischer
    # Wert wie die HTML-Kopfzeile derselben Mail. #2015 C4-36: erster
    # AUFLOESBARER Ort, wie render_compare_html.
    kopf_tz = first_resolvable_tz(r.location for r in locations)
    erstellt = (
        f"{fmt_date_numeric(local_dt(created_at, kopf_tz), 'en')} {local_stamp(created_at, kopf_tz)}"
        if lang == "en" else local_stamp(created_at, kopf_tz, '%d.%m.%Y %H:%M')
    )
    lines.append(t("vergleich.kopf.erstellt_zeile", lang, zeit=erstellt))
    lines.append("")
    # Issue #3047 B-OM-1 (AC-28): derselbe Hinweis "nicht abrufbar" wie im
    # HTML-Teil derselben Mail (geteilter Baustein wie Trip-Klartext, #1348).
    if any_official_alerts_unavailable(locations):
        lines.append(render_official_alerts_unavailable_plain(lang=lang))
        lines.append("")
    lines.append("-" * 50)

    for loc_result in locations:
        loc = loc_result.location
        lines.append(loc.name)
        if loc_result.error is not None:
            lines.append("   " + t("vergleich.ort.fehler", lang, fehler=loc_result.error))
            lines.append("")
            continue

        # Amtliche Warnungen, eine Zeile pro Warnung (Epic #1073 Punkt 6,
        # gemeinsamer Renderer statt Copy-Paste). Issue #3047 (Konzept WV6):
        # wie im HTML-Teil ZUERST, vor den Metrik-Zeilen in Nutzerfolge.
        for line in render_official_alerts_plain([(loc.name, loc_result.official_alerts)], lang=lang):
            lines.append(f"   ⚠️ {line}")

        # Issue #1359: EINE geordnete Schleife statt fester if-Kette. Die
        # Werte kommen weiterhin aus DERSELBEN Quelle wie die HTML-Matrix
        # (`_metric_value` -> Engine-Feld bzw. live aus hourly_data), damit
        # HTML und Klartext derselben Mail nie auseinanderlaufen.
        # Issue #1401 A2b: die Beschriftung kommt aus derselben Ableitung wie
        # der HTML-Tabellenkopf -- der Kollisions-Zusatz ("Temp max"/"Temp
        # min") richtet sich damit nach genau denselben sichtbaren Zeilen.
        # Issue #1453: derselbe Uebersichtsblock wie im HTML-Teil -> dieselbe
        # Namensform (ausgeschriebener deutscher Registername). Ohne `form`
        # liefen HTML- und Klartext-Teil derselben Mail auseinander.
        # Issue #2991: Zeilenwahl ueber denselben Filter wie der HTML-Teil.
        labelled = derive_row_labels(
            select_cv2_rows(CV2_ZEILEN, enabled_metrics), form="long", lang=lang,
        )
        # Issue #2799 S7b2d1: Ampel je Ort (Ortshoehe) schon fuer die Uebersicht.
        ampel_ort = ampel_mit_bezug(ampel, bezug_fuer(loc))
        for row in labelled:
            metric_id = row["key"]
            fmt = _PLAIN_FMT[metric_id]
            value = _metric_value(loc_result, metric_id)
            if value is None:
                cell = NO_VALUE
            elif _bezug_aktiv(metric_id, ampel=ampel_ort):
                cell = _bezug_zelle(loc_result, metric_id, lang, ampel=ampel_ort)[0] or NO_VALUE
            else:
                # Issue #1680 S1: der Klartext-Teil der Mail zeigt die
                # Herkunft der Gewitterstufe genau wie der HTML-Teil.
                cell = _fmt_overview_cell(
                    fmt, value, loc_result, include_origin=True, lang=lang,
                    metric_id=metric_id,
                    friendly=bool((metric_formats or {}).get(metric_id)),
                )
            lines.append(f"   {row['label']}: {cell}")

        lines.append("")

    # Issue #1405 S3: EIN Hinweis je Mail unter der Uebersicht, dieselbe Zahl
    # wie im HTML-Teil (Zeilen ohne Definition + unmappbare Eintraege).
    gap_notice = selection_gap_notice(
        rowless_count(enabled_metrics, {m["key"] for m in CV2_ZEILEN}) + unresolved_count,
        scope="vergleich", lang=lang,
    )
    if gap_notice:
        lines.append(gap_notice)
        lines.append("")

    # Issue #1563: Vertretungshinweis je Ort, nur mit Zeilen (AC-4).
    fallback_zeilen = (
        build_compare_fallback_lines(locations, lang=lang) if show_fallback_notice else []
    )
    # Issue #3903: davor je betroffenem Ort der Satz zu fehlenden Gewitterdaten.
    bereiche = gewitter_bereiche(
        enabled_metrics, hourly_metrics if hourly_enabled else (), outlook_enabled,
        outlook_metrics)
    if show_fallback_notice and any(bereiche):
        fallback_zeilen = [z for loc in locations
                           if (z := ort_gewitter_satz(loc, lang=lang, bereiche=bereiche))
                           ] + fallback_zeilen
    if fallback_zeilen:
        lines.extend(fallback_zeilen)
        lines.append("")

    # Issue #3342: Block "Vergleich zum Vortag" (gleich im HTML-Teil).
    if vortag_zeilen:
        lines.append(t("vergleich.vortag.orte.titel", lang).upper())
        lines.extend(z for _name, z in vortag_zeilen)
        lines.append("")

    # Stundentabelle + 3-Tage-Ausblick (Epic #1301 B4) je Ort, direkt
    # untereinander (Issue #1323: der Ausblick folgt unmittelbar auf den
    # Stundenblock desselben Orts, statt gesammelt in einer eigenen
    # "AUSBLICK"-Sektion am Textende). Fail-soft je Ort -- fehlt Stunden-
    # oder Ausblickdaten, entfaellt nur der jeweils fehlende Teil.
    # Issue #1366 F003 (Staging-Fund, AC-4): dieselbe Spaltenauflösung wie im
    # HTML-Pfad (derselbe ``_visible_hour_metrics``, #3096: immer eine konkrete
    # Liste) -- nur die gewaehlten, in der gewaehlten Reihenfolge (Issue
    # #1335/#1359).
    visible_hour_metrics = _visible_hour_metrics(hourly_metrics, _hour_zeilen())
    merge_wind_dir = _should_merge_wind_dir(hourly_metrics)
    section_lines: list[str] = []
    # Zweiter Staging-Fund (2026-07-26): `section_lines` ist ein GEMEINSAMER
    # Puffer fuer Stundentabelle UND 3-Tage-Ausblick. Die Ueberschrift an ihm
    # aufzuhaengen beschriftete bei leerer Stundenauswahl den Ausblick als
    # "STUNDENVERLAUF". Sie haengt seit #3425 am gemeinsamen Praedikat
    # `hourly_block_visible` (wie der HTML-Sektionskopf): nur wenn ein Ort
    # ohne Fehler tatsaechlich Stundenzeilen schreibt.
    for loc_result in locations:
        if loc_result.error is not None:
            continue
        # hourly_enabled=False laesst die Tabelle entfallen -- der Ausblick
        # haengt NICHT an dieser Bedingung (Issue #1323, bleibt unabhaengig).
        have_hourly = hourly_block_visible([loc_result], hourly_enabled)
        # Issue #2799 S7b1c: Ampel je Ort mit der Ortshoehe als Bezug.
        ampel_ort = ampel_mit_bezug(ampel, bezug_fuer(loc_result.location))
        outlook_rows = (
            # Issue #2049: dieselbe Zuordnung wie der HTML-Pfad -- der
            # Pflicht-Validator liest nur HTML und ist im Klartext blind
            # (#1366-Erfahrung), die Zellen muessen trotzdem uebereinstimmen.
            _build_location_outlook_rows(
                loc_result, outlook_metrics, outlook_metric_formats, lang,
                ampel=ampel_ort, time_window=result.time_window)
            if outlook_enabled and loc_result.outlook_hourly_data else []
        )
        # Fix #1505 (AC-4): bei eingeschaltetem Ausblick ohne Zeilen (weder
        # Rohdaten noch etwas nach der Metrik-Filterung) stand hier bisher
        # NICHTS -- der Ort fiel unten sogar ganz aus dem Abschnitt. Jetzt
        # tritt derselbe benannte Zustand an die Stelle wie im HTML-Teil
        # (geteilter Baustein aus #1486, keine zweite Formulierung).
        outlook_state_text = (
            render_outlook_state_plain(OutlookState.UNAVAILABLE, lang=lang)
            if outlook_enabled and not outlook_rows else None
        )
        if not have_hourly and not outlook_rows and not outlook_state_text:
            continue
        # Issue #1378 (AC-3): dieselbe Ortszeit-Auflösung wie im HTML-Pfad --
        # der Pflicht-Validator liest nur HTML, der Klartext braucht die
        # Umstellung deshalb eigenstaendig (#1366-Erfahrung).
        tz = location_tz(loc_result.location)
        # Adversary F002: jeder Ortsblock schreibt seine EIGENE Zeitbasis an
        # (analog `compare_html._location_heading`) -- die "Erstellt"-Kopfzeile
        # nennt nur die Zone des erstgenannten Ortes und sagt ueber die
        # uebrigen Bloecke nichts. Referenzzeitpunkt ist der erste Punkt, den
        # der Block auch zeigt (Kuerzel ist sommer-/winterabhaengig) -- bei
        # abgeschaltetem Stundenverlauf also der des Ausblicks, nicht der
        # ungenutzten `hourly_data` (seit #1366/9ae845d8 ein realer Fall).
        _points = loc_result.hourly_data if have_hourly else loc_result.outlook_hourly_data
        # Fix #1505: ohne jeden Datenpunkt (nur Zustandstext) gibt es keinen
        # Referenzzeitpunkt -- dann steht der Ortsname ohne angeschriebene
        # Zeitbasis da, statt eine erfundene zu behaupten (oder zu crashen).
        section_lines.append(
            f"{loc_result.location.name} ({tz_abbrev(_points[0].ts, tz)})"
            if _points else loc_result.location.name
        )
        if have_hourly:
            for dp in loc_result.hourly_data:
                ts = local_fmt(dp.ts, tz) if hasattr(dp.ts, "astimezone") else str(dp.ts)
                # Issue #3425: dieselbe Zellkette wie die HTML-Fassung
                # (`hour_cell_texts`, inkl. Hagel/Signale #1475/#1680 und
                # Windrichtung #1335) -- nur das Zeitlabel ist je Medium.
                cells = [f"{label} {text}" for label, text in hour_cell_texts(
                    dp, visible_hour_metrics, merge_wind_dir, lang=lang,
                    hourly_metric_formats=hourly_metric_formats, ampel=ampel_ort,
                    html=False)]
                section_lines.append(f"   {ts}  " + "  ".join(cells))
        if outlook_rows:
            # Issue #1368: eigene Ueberschrift statt der Trip-Formulierung
            # "Nächste Etappen" (im Ortsvergleich gibt es keine Etappen) und
            # ohne das feste 26-Zeichen-Etappennamen-Feld, das der
            # Ortsvergleich nie befuellt (der Ortsname steht in der Zeile
            # darueber). Beides unabhaengig von einer gesetzten Auswahl --
            # sonst blieben Bestandsnutzer auf dem Fehler sitzen.
            section_lines.append(render_outlook_plain(
                outlook_rows, show_acc=False, metrics=outlook_metrics,
                heading=t("vergleich.ausblick.titel", lang), show_name=False, lang=lang,
                ampel=ampel_ort,
            ).strip("\n"))
        elif outlook_state_text:
            # Fix #1505 (AC-4): benannter Zustand an derselben Stelle wie
            # sonst die Ausblick-Tabelle, unter derselben Ueberschrift.
            section_lines.append(t("vergleich.ausblick.titel", lang))
            section_lines.append(f"   {outlook_state_text}")
        section_lines.append("")

    if section_lines:
        if hourly_block_visible(locations, hourly_enabled):
            lines.append(t("vergleich.stunden.klartext_titel", lang))
            lines.append("-" * 15)
        lines.extend(section_lines)

    # Issue #1472: Einheiten- UND Spalten-Legende. Der Klartext-Teil hatte
    # bisher GAR KEINE Legende (auch keine Einheiten-Zeile) -- die englischen
    # Kuerzel der Stundenzeilen waren hier nirgends aufloesbar (ADR-0042).
    # Beide Zeilen entstehen aus derselben Ableitung wie im HTML-Teil
    # (`_units_legend_text`/`_column_legend_text` mit denselben sichtbaren
    # Spalten), damit HTML und Klartext derselben Mail nie auseinanderlaufen.
    # Bedingung identisch zum HTML-Pfad (`_render_legend`): nur bei
    # eingeschalteter Stundentabelle.
    # #2136/ADR-0068 (AC-5): dieselbe Bedingungserweiterung wie im HTML-Pfad
    # (`_render_legend`) -- die Spalten-Legende bleibt sichtbar, sobald der
    # Ausblick sichtbar ist, auch bei abgeschalteter Stundentabelle.
    if legend_visible(hourly_enabled, outlook_enabled):
        for _legend in (
            _units_legend_text(visible_hour_metrics, lang),
            _column_legend_text(visible_hour_metrics, outlook_metrics, outlook_enabled, lang),
        ):
            if _legend:
                lines.append(_legend)

    # Issue #1461 S3b-1 (AC-17): an derselben Stelle wie im HTML-Teil (vor
    # Legende/Fuss) und ueber DENSELBEN Baustein wie Trip und Compare-HTML --
    # keine zweite Fassung. Zeitbasis wie die Kopfzeile derselben Mail.
    if has_undelivered(undelivered):
        lines.append("")
        lines.append(render_undelivered_plain(
            undelivered, tz=kopf_tz, lang=lang,
        ))
        lines.append("")

    from output.renderers.email.command_block import render_commands_plain
    lines.append("")
    lines.append(render_commands_plain("vergleich", lang=lang))
    lines.append("")
    lines.append("---")
    lines.append("Gregor Zwanzig")

    return "\n".join(lines)


def render_compare_email(
    result: ComparisonResult,
    *,
    profile: Optional[ActivityProfile] = None,
    warnings: list[str] | None = None,
    enabled_metrics: list[str] | None = None,
    hourly_metrics: set | None = None,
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
) -> tuple[str, str]:
    """Render both HTML and plain-text parts for a compare email (v2, #1110).

    Single entry point for all compare-email render callers. Keeps the HTML
    renderer (output.renderers.email.compare_html) and the plain-text renderer
    (this module) in one place. Kein Score/Winner mehr -- ``winner_tags``
    entfaellt vollstaendig. ``top_n_details`` (Issue #1104) ist mit Issue #1360
    ersatzlos entfallen -- der Wert wurde von jedem Renderer verworfen, die Mail
    zeigt immer ALLE Orte. ``enabled_metrics``
    filtert die numerischen Uebersichts-Zeilen (s. ``render_compare_html``).
    ``hourly_metrics`` (Issue #1106) filtert die Wert-Spalten je
    Stundentabelle-Ort-Sektion, analog ``enabled_metrics``. ``hourly_enabled``
    (Issue #1107) schaltet die komplette Stundenverlauf-Sektion ein/aus.
    ``corridors`` (Issue #1231, Slice 7) reicht die Preset-Korridore fuer die
    mark-Markierung durch (s. ``render_compare_html``), wirkt nur auf die
    HTML-Zellfaerbung, der Klartext-Pfad bleibt unberuehrt.

    Returns:
        Tuple of (html_body, text_body).
    """
    from output.renderers.email.compare_html import render_compare_html

    html_body = render_compare_html(
        result,
        profile=profile,
        warnings=warnings,
        enabled_metrics=enabled_metrics,
        hourly_metrics=hourly_metrics,
        hourly_enabled=hourly_enabled,
        preset_name=preset_name,
        corridors=corridors,
        outlook_enabled=outlook_enabled,
        outlook_metrics=outlook_metrics,
        outlook_metric_formats=outlook_metric_formats,
        # Issue #1461 S3b-1: geteilter Hinweis-Baustein, derselbe wie im Trip.
        undelivered=undelivered,
        # Issue #1969 (AC-26): das rohe Preset fuer den Fuss "Naechster Versand".
        preset=preset,
        # Issue #1405 S3: dieselbe Zahl in BEIDE Fassungen der Mail.
        unresolved_count=unresolved_count,
        lang=lang,
        # Issue #1563: Vertretungshinweis in BEIDE Fassungen (nur Briefing).
        show_fallback_notice=show_fallback_notice,
        # Issue #3039: Roh/Einfach je Zeile aus `channel_layouts["email"]`.
        metric_formats=metric_formats,
        # Issue #3097: Roh/Einfach je Stundenverlauf-Spalte (eigener Schalter).
        hourly_metric_formats=hourly_metric_formats,
        vortag_zeilen=vortag_zeilen,
    )
    text_body = render_comparison_text(
        result, profile=profile, enabled_metrics=enabled_metrics,
        outlook_enabled=outlook_enabled,
        # Issue #1361/#1368: dieselbe Ausblick-Auswahl wie der HTML-Pfad --
        # der Pflicht-Validator liest nur HTML, der Klartext braucht sie
        # deshalb eigenstaendig (#1366-Erfahrung).
        outlook_metrics=outlook_metrics,
        # Issue #2049: aus demselben Grund auch die Roh/Einfach-Zuordnung.
        outlook_metric_formats=outlook_metric_formats,
        # Issue #1366 F003 (Staging-Fund, AC-4): dieselbe Quelle wie der
        # HTML-Pfad oben -- vorher kannte render_comparison_text diese beiden
        # Parameter gar nicht, der Klartext-Teil zeigte die Stundentabelle
        # unabhaengig von Auswahl/Schalter.
        hourly_metrics=hourly_metrics,
        hourly_enabled=hourly_enabled,
        # Issue #1461 S3b-1 (AC-17): beide Fassungen der Mail werden
        # zugestellt -- der Abschnitt gehoert in BEIDE, sonst waere der
        # Ortsvergleich gegenueber dem Trip (`email/plain.py`) schlechter
        # gestellt (Teilungs-Invariante).
        undelivered=undelivered,
        unresolved_count=unresolved_count,
        lang=lang,
        show_fallback_notice=show_fallback_notice,
        preset=preset,
        # Issue #3039: der Klartext zieht dieselbe Zeilenliste samt Format.
        metric_formats=metric_formats,
        hourly_metric_formats=hourly_metric_formats,
        vortag_zeilen=vortag_zeilen,
    )
    return html_body, text_body


# ---------------------------------------------------------------------------
# Kanal-Renderer Telegram / SMS (Issue #1270, Scheibe S3)
#
# SPEC: docs/specs/modules/compare_channel_preview_dispatch.md (AC-3)
# Neutralitaets-Vertrag identisch zu render_comparison_text (#1110): KEIN
# Score, KEIN Rang, keine Gewinner-Hervorhebung -- Score bleibt ausschliesslich
# interne Sortiergroesse der ComparisonEngine. Orte erscheinen in der vom
# Nutzer eingestellten Folge (gemeinsamer Helfer ``location_render_order``,
# #1359), damit die interne Score-Reihenfolge sich nicht als sichtbares
# Ranking niederschlaegt.
# Metrik-Vokabular = die Uebersichts-Metrik-IDs von render_comparison_text
# (Quelle: resolve_compare_render_options -> resolve_enabled_metrics). Keine
# eigene Metrik-Liste, insbesondere kein confidence_pct (#710/ADR-0005).
# ---------------------------------------------------------------------------

# Issue #3047 B-L4 (Runde 7, Tech-Lead-Entscheidung "Orte nie eingestellt =
# was die Mail zeigt", ADR-0095): ohne gespeicherte Auswahl (``None``) zeigen
# Telegram, SMS und Premium-SMS dieselben Zeilen in derselben Folge wie die
# Vergleichstabelle der Mail (``_visible_metrics(None)`` = alle CV2-Zeilen).
# Loest die fruehere feste Sechserliste ``_CHANNEL_METRICS`` ab (#1362 AC-7),
# in der Regen, Boeen und Gewitter fehlten. Kanal-Grenzen bleiben: SMS kuerzt
# vom Listenende (AC-23), Telegram ab Platz 8 in Zeile 2 (AC-24).
_NIE_EINGESTELLT_IDS: tuple[str, ...] = tuple(row[0] for row in _PLAIN_ROWS)

# Issue #1362 (Scheibe S5a): Label+Formatierung fuer ALLE 26 Compare-Groessen
# ueber dieselbe Tabelle wie der Klartext-Teil (_PLAIN_ROWS) -- ersetzt die
# alte 6-Groessen-if-Kette (_format_channel_metric) fuer den Telegram-Pfad.
_PLAIN_ROWS_BY_ID = {row[0]: row for row in _PLAIN_ROWS}


def _friendly_overview_text(
    metric_id: str, value, *, lang: Lang = "de",
) -> str | None:
    """Einfachform einer Uebersichtszeile (Issue #3039) oder ``None`` (= Roh).

    Wiederverwendung statt Parallel-Logik: Text-Kanaele (Telegram, Klartext
    der Mail) nutzen dieselbe Wort-/Symbol-Kette wie der Ausblick
    (``_friendly_outlook_text``: Tageswerte, Wind-/Boeen-Wort, Wolkensymbol,
    Himmelsrichtung). Die SMS kennt keine Einfachform (Issue #3816, #3260 S5:
    Bewoelkung immer als Zahl). Ohne eigene Einfachform bleibt die Zahl."""
    from output.renderers.compare_outlook_metric_ids import _friendly_outlook_text

    catalog_id = _CV2_BY_KEY.get(metric_id, {}).get("metric_id")
    if catalog_id is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return _friendly_outlook_text(catalog_id, number, lang)


def _fmt_overview_cell(
    fmt, value, loc_result: LocationResult, *, include_origin: bool = False,
    lang: Lang = "de", metric_id: str | None = None, friendly: bool = False,
    summary=None,
) -> str:
    """Issue #1475 Nachbesserung (Punkt 5b, Aufrufstellen 3/5/6): DIE EINE
    Stelle, an der die Ortsvergleich-Kanaele Klartext, SMS und Telegram ihren
    Uebersichtswert formatieren.

    Fuer die Gewitter-Zeile wird zusaetzlich das Hagel-Kennzeichen DIESES
    Ortes durchgereicht; alle uebrigen Zeilen bleiben zeichengleich. Ohne
    diesen gemeinsamen Baustein haette jeder der drei Kanaele eine eigene
    Kopie derselben Fallunterscheidung bekommen (#1481).

    Issue #1680 S1: ``include_origin`` schaltet die Herkunft der Gewitterstufe
    zu. Default ``False``; die Orte-SMS nutzt diese Funktion seit #3172 nicht
    mehr (Token-Zeile, ``output/renderers/orte_sms.py``).

    Issue #3039: ``friendly`` (Einfach aus ``channel_layouts``) schaltet fuer
    ``metric_id`` die Einfachform zu. Default ``False`` = heutiger
    Festzustand. Die SMS hat keine Einfachform (Issue #3816).
    """
    if friendly and metric_id is not None:
        einfach = _friendly_overview_text(metric_id, value, lang=lang)
        if einfach is not None:
            return einfach
    if fmt is _fmt_thunder:
        # ``summary`` (Issue #3047 B-L4): das je Ort einmal berechnete Aggregat.
        signale = loc_thunder_signals(loc_result, summary) if include_origin else None
        return fmt_word_cell(fmt, value, lang, loc_hail_flag(loc_result, summary), signale,
                             loc_thunder_gap(loc_result, summary))
    return fmt_word_cell(fmt, value, lang)

# Issue #1362 (Scheibe S5b): Compare-Renderer-ID -> zentrale Katalog-Metrik-ID
# (wie von ``metric_catalog.kurzform_kuerzel()`` erwartet), abgeleitet aus den
# ZWEI bestehenden Uebersetzungstabellen -- kein drittes, hier neu getipptes
# Vokabular (s. Spec "Vier inkompatible Metrik-Vokabulare").
#
# Issue #2232: gelesen wird die KUERZEL-Kennung (``kuerzel_metric_id`` mit
# Rueckfall auf ``metric_id``, aufgeloest ueber ``kuerzel_metric_id_for()`` --
# eine Regel, eine Stelle). Nur so senden Trip und Ortsvergleich fuer
# Tageshoechst/-tiefst dasselbe Kuerzel (``D``/``L``/``FD``/``FL``). Die
# Auflösungs-Identitaet (``metric_id``) bleibt davon unberuehrt: sie traegt
# weiterhin Wert, Fenster, Alarm, Ausblick und Persistenz.
_METRIC_ID_BY_FRONTEND_KEY = {
    entry["key"]: kuerzel_metric_id_for(entry) for entry in COMPARE_METRIC_CATALOG
}
_RENDERER_TO_CATALOG_METRIC_ID: dict[str, str] = {
    renderer_id: _METRIC_ID_BY_FRONTEND_KEY[frontend_key]
    for frontend_key, renderer_id in FRONTEND_TO_RENDERER_METRIC_ID.items()
}

def _ampel_stunde(loc_result: LocationResult, metric_id: str, value, *, ampel: dict | None) -> str:
    """Issue #3047 B-L3 (Konzept §5 P8, ADR-0097): ``@h``-Marke einer
    Ampel-Groesse wie im Trip-Telegram (``narrow._overview_line``): nur wenn
    der Wert nach den Ampel-Grenzen des Presets gelb oder schlechter ist; die
    Stunde ist die Spitzen- (obere Grenze) bzw. Tiefststunde (untere Grenze)
    der Stundenwerte des Ortes in Ortszeit. "" = gruen, keine Ampel-Groesse,
    keine Ampel (Preset fehlt) oder keine Stundenwerte."""
    catalog_id = _CV2_BY_KEY.get(metric_id, {}).get("metric_id")
    # Groessen ohne Ampel-Leser liefern ueber ``ampel_seite`` nie eine Seite.
    if ampel is None or isinstance(value, bool):
        return ""
    try:
        seite = ampel_seite(ampel, catalog_id, float(value))
    except (TypeError, ValueError):
        return ""
    if seite is None:
        return ""
    feld = get_metric(catalog_id).dp_field
    punkte = [(p.ts, getattr(p, feld, None)) for p in loc_result.hourly_data]
    punkte = [(ts, float(v)) for ts, v in punkte if v is not None]
    if not punkte:
        return ""
    werte = [v for _, v in punkte]
    ziel = max(werte) if seite == "oben" else min(werte)
    ts = punkte[werte.index(ziel)][0]
    return f"@{local_dt(ts, location_tz(loc_result.location)).hour:02d}"


def _plain_metric_cell(
    loc_result: LocationResult, metric_id: str, lang: Lang = "de",
    friendly: bool = False, *, ampel: dict | None, summary=None,
) -> str | None:
    """"Label Wert"-Zelle fuer ``metric_id``, aus derselben Quelle wie der
    Klartext-Teil derselben Mail (``_PLAIN_ROWS``/``_metric_value``, Issue
    #1362 -- keine zweite Werte-/Formatierungsquelle). ``None`` = Wert nicht
    vorhanden ODER ``metric_id`` unbekannt (Zelle entfaellt).

    ``ampel`` (Issue #3047 B-L3): bei Einfach traegt eine Ampel-Groesse die
    ``@h``-Marke des Trip-Telegrams (``_ampel_stunde``)."""
    row = _PLAIN_ROWS_BY_ID.get(metric_id)
    if row is None:
        return None
    _, label_key, fmt = row
    value = _metric_value(loc_result, metric_id, summary)
    if value is None:
        return None
    if _bezug_aktiv(metric_id, ampel=ampel):
        text = _bezug_zelle(loc_result, metric_id, lang, ampel=ampel)[0]
        return f"{t(label_key, lang)} {text}" if text is not None else None
    zelle = _fmt_overview_cell(
        fmt, value, loc_result, include_origin=True, lang=lang,
        metric_id=metric_id, friendly=friendly, summary=summary,
    )
    # #3260 S1c (AC-1.7): die Marke folgt dem Katalog (``STUNDEN_MARKE``).
    catalog_id = _CV2_BY_KEY.get(metric_id, {}).get("metric_id")
    marke = (_ampel_stunde(loc_result, metric_id, value, ampel=ampel)
             if friendly and stunden_marke_erlaubt(catalog_id) else "")
    return f"{t(label_key, lang)} {zelle}{marke}"


def _channel_layout_for_metrics(channel: str, metric_ids: list[str]):
    """Baut aus einer bereits ORTS-GEFILTERTEN, nutzergeordneten Metrik-ID-
    Liste (``metric_ids`` -- seit #1359 Listenposition = Reihenfolge) eine
    ``UnifiedWeatherDisplayConfig`` und delegiert Priorisierung/Abschneiden an
    ``channel_layout.render_for_channel()`` -- dieselbe Logik wie der
    Trip-Kanal-Renderer (Issue #1362, Spec 'Die Naht'). Alle gewaehlten
    Groessen werden ``bucket="primary"`` (Compare kennt keine
    primary/secondary-Unterscheidung); ``order`` ist die Listenposition.

    Adversary-Korrektur (Gegenpruefung #1362): der Aufrufer MUSS
    ``metric_ids`` bereits auf die an diesem Ort tatsaechlich vorhandenen
    Werte gefiltert haben -- diese Funktion selbst kennt keine Orte/Werte
    mehr und darf deshalb je Ort mit unterschiedlichen Listen aufgerufen
    werden (s. ``render_compare_telegram``). Der fruehere ``None``-Fallback
    auf die alte Sechserliste ist in den Aufrufer gewandert (dort steht auch
    die Ortsabhaengigkeit). KEIN ``auto_distribute()`` -- das schluesselt auf
    Trip-Metrik-IDs, ein zu Compare inkompatibles Vokabular (s. Spec
    Implementation Details Punkt 1)."""
    metrics = [
        MetricConfig(metric_id=mid, bucket="primary", order=i)
        for i, mid in enumerate(metric_ids)
    ]
    dc = UnifiedWeatherDisplayConfig(metrics=metrics)
    return render_for_channel(channel, dc, report_type="evening")


def render_compare_telegram(
    result: ComparisonResult,
    *,
    enabled_metrics: list[str] | None = None,
    preset_name: Optional[str] = None,
    unresolved_count: int = 0,
    lang: Lang = "de",
    show_fallback_notice: bool = False,
    metric_formats: dict[str, bool] | None = None,
    outlook_enabled: bool = False,
    outlook_metrics: list[dict] | None = None,
    outlook_metric_formats: dict[str, bool] | None = None,
    preset: dict | None = None,
    vortag: dict | None = None,
    report_type: Optional[str] = None,
    zaehle_fehlende: bool | None = None,
    hourly_metrics: list[str] | None = None,
    hourly_enabled: bool = True,
    hourly_metric_formats: dict[str, bool] | None = None,
) -> list[str]:
    """Orte-Briefing als Telegram-Nachrichtenliste (ADR-0134, Issue #3710):
    ``[Kopf, Ort_1, ..., Ort_n]`` in Abo-Reihenfolge, je Nachricht
    Telegram-HTML (``parse_mode="HTML"``). Kein Kuerzen ueber alle Orte mehr:
    jeder Ort ist eine eigene Nachricht ("Steckbrief", ~1300 Zeichen).

    ``vortag`` (Issue #3342): ``{ort_id: DayComparison}``; je Ortsblock eine
    Zeile "Ggue. Vortag: ..." (leer/fehlend = keine Zeile). ``report_type``
    = Slot des Briefings (morgens ohne "Temp min"-Delta wie beim Trip;
    ``None`` = abends). Die Zeile steht sichtbar unter den Wertzeilen der
    Ort-Nachricht (#3710).

    ``outlook_*``/``preset`` (Issue #3047 B-K7): 3-Tages-Ausblick je Ort mit
    denselben Optionen wie ``render_compare_email`` (Ampel aus ``preset``).
    ``metric_formats`` (Issue #3039): ``{renderer_id: einfach}``; ``None`` =
    Festzustand (Roh). ``show_fallback_notice`` (Issue #1563): Vertretungs-
    hinweis je Ort im aufklappbaren Block. ``unresolved_count`` (Issue #1405
    S3): gewaehlte Eintraege ohne Renderer-Zuordnung, Hinweis je Ort.
    ``report_type`` (#3710): Briefing-Art in der Kopfzeile.
    ``zaehle_fehlende`` (Issue #3756, #3047 B-L4): Hinweis "ohne Wert" je Ort
    nur bei gespeicherter Auswahl; ``None`` = abgeleitet aus
    ``enabled_metrics is not None``.
    ``hourly_*`` (Issue #3840): sichtbarer Stundenverlauf je Ort wie in der
    Mail (Spalten, Zellkette); ``hourly_metrics=None`` oder ohne ``preset``
    = kein Stundenverlauf.

    Reine Funktion, kein Score/Rang. Die ersten Plaetze (Tabellen-Budget
    ``CHANNEL_LIMITS["telegram"]``, 7 Werte) stehen sichtbar je eine Zeile,
    alles Weitere im aufklappbaren Block -- nichts faellt weg (#3047 B-K5).
    """
    # Issue #1362: Nutzerauswahl (dedupliziert, in ihrer Reihenfolge; `None`
    # faellt auf die nie-eingestellt-Liste zurueck), Layout JE ORT.
    dedup_ids = list(dict.fromkeys(
        enabled_metrics if enabled_metrics is not None else _NIE_EINGESTELLT_IDS
    ))
    locations = location_render_order(result.locations)
    if not locations:
        return [esc(t("vergleich.allgemein.keine_daten", lang))]
    # Issue #3047 B-K7/AC-24: ohne Preset kein Ausblick (Profil-Ampel S1c-4b).
    if outlook_enabled and preset is None:
        raise TypeError("render_compare_telegram: preset ist Pflicht bei outlook_enabled")
    ampel = resolve_ampel(preset) if preset is not None else None
    # Ohne Ampel kein Stundenverlauf (#3840) und keine Legende (#3869 B5).
    stunden = (hourly_metrics if ampel is not None else None, hourly_enabled, hourly_metric_formats)
    kopf = "\n".join(z for z in [
        _telegram_kopf(result.target_date, locations, preset_name, report_type, lang),
        aufklappbar(_telegram_legende(locations, stunden, lang))] if z)
    if zaehle_fehlende is None:
        zaehle_fehlende = enabled_metrics is not None
    gewitter = gewitter_bereiche(
        enabled_metrics, stunden[0] if hourly_enabled else (), outlook_enabled, outlook_metrics
    ) if show_fallback_notice else (False, False)
    # Issue #2799 S7b1c: je Ort mit Ortshoehe als Bezug; ohne Preset bleibt None.
    # Wirkt auf Wertzeilen UND Ausblick (beide lesen outlook[3]).
    return [kopf] + [
        nachricht for loc_result in locations for nachricht in _telegram_ort_nachrichten(
            loc_result, dedup_ids, lang, metric_formats, unresolved_count,
            (outlook_enabled, outlook_metrics, outlook_metric_formats,
             None if ampel is None
             else ampel_mit_bezug(ampel, bezug_fuer(loc_result.location)),
             result.time_window),
            zaehle_fehlende=zaehle_fehlende, fallback=show_fallback_notice,
            vortag=(vortag or {}).get(loc_result.location.id),
            report_type=report_type or "evening", stunden=stunden, gewitter=gewitter,
        )
    ]


def _telegram_kopf(zieltag, locations, preset_name: Optional[str], report_type: Optional[str],
                   lang: Lang) -> str:
    """Kopf-Nachricht: ``<b>{Abo}</b> · {Briefing-Art} · {Datum}``, ggf. der
    Hinweis "Warnungen nicht abrufbar" (#3047 B-L2, sicherheitsrelevant,
    EINMAL statt je Ort) und die Zeile "N Orte: a, b, c". Kein Wort
    "Vergleich" (ADR-0124 Nr. 10)."""
    from output.renderers.briefing_typ import briefing_typ

    art = (t("mail.kopf.briefing", lang, typ=briefing_typ(report_type, lang)) if report_type
           else t("vergleich.telegram.briefing", lang))
    teile = ([f"<b>{esc(preset_name)}</b>"] if preset_name else []) + [
        esc(art), esc(fmt_date_numeric(zieltag, lang))]
    zeilen = [" · ".join(teile)]
    if any_official_alerts_unavailable(locations):
        zeilen.append(esc(render_official_alerts_unavailable_plain(lang=lang)))
    namen = ", ".join(loc.location.name for loc in locations)
    zeilen.append(esc(tn("vergleich.telegram.orte_zeile", len(locations), lang, orte=namen)))
    return "\n".join(zeilen)


def _telegram_ort_nachrichten(
    loc_result, dedup_ids: list[str], lang: Lang, metric_formats: dict[str, bool] | None,
    unresolved_count: int, outlook: tuple, *, zaehle_fehlende: bool, fallback: bool,
    vortag=None, report_type: str = "evening", stunden: tuple = (None, False, None),
    gewitter: tuple = (False, False),
) -> list[str]:
    """Steckbrief eines Ortes, von oben (#3869): ``<b>📍 Name</b>``, amtliche
    Warnungen, sichtbare Werte, Stundenverlauf, "Ggue. Vortag: ..." (#3342),
    3-Tages-Ausblick, zuletzt EIN aufklappbarer Block ohne Tabelle (weitere
    Werte, "ohne Wert: ...", Hinweise, Quellen). In der Regel eine Nachricht,
    ueberlang mit Fortsetzung (``_in_nachrichten``).

    ``zaehle_fehlende=False`` (#3047 B-L4, "nie eingestellt"): Zeilen ohne
    Wert entfallen ohne Hinweis, wie in der Mail (``rowless_count(None) == 0``)."""
    name = loc_result.location.name
    if loc_result.error is not None:
        return _in_nachrichten(
            name, [esc(t("vergleich.ort.fehler", lang, fehler=loc_result.error))], lang)
    warn, quellen = _telegram_warn_zeilen(loc_result, lang)
    sichtbar, weitere, werte_da = _telegram_wertzeilen(
        loc_result, dedup_ids, lang, metric_formats, ampel=outlook[3])
    verlauf, stunden_da = _telegram_stundenverlauf(loc_result, stunden, lang, ampel=outlook[3])
    ausblick, ausblick_da = _telegram_ausblick(loc_result, outlook, lang)
    rest = ([esc(t("vergleich.telegram.weitere_werte", lang))] + weitere) if weitere else []
    rest += _telegram_ohne_wert(werte_da + stunden_da, ausblick_da, lang, heute=zaehle_fehlende)
    if unresolved_count > 0:
        rest.append(esc(_telegram_no_data_notice(unresolved_count, lang)))
    if fallback:
        rest += [esc(z) for z in build_fallback_lines(loc_result.forecast_meta, lang=lang)]
    # Issue #3903: fehlende Gewitterdaten direkt unter den Werten.
    satz = (ort_gewitter_satz(loc_result, lang=lang, bereiche=gewitter, mit_name=False)
            if any(gewitter) else "")
    return _in_nachrichten(name, [
        *warn, "\n".join(sichtbar), esc(satz), *verlauf, *_telegram_vortag_zeile(vortag, report_type, lang),
        ausblick, aufklappbar(rest + quellen)], lang)


def _in_nachrichten(name: str, abschnitte: list[str], lang: Lang) -> list[str]:
    """Abschnitte (HTML) der Reihe nach unter den Ortskopf; was ueber die
    Telegram-Grenze (UTF-16-Zaehlung) ginge, folgt als ``(Fortsetzung)``. Ein
    Abschnitt wird nie geteilt, nichts faellt weg (#3869 AC-11)."""
    out: list[list[str]] = [[f"<b>📍 {esc(name)}</b>"]]
    for abschnitt in filter(None, abschnitte):
        laenge = len("\n".join([*out[-1], abschnitt]).encode("utf-16-le")) // 2
        if laenge > CHANNEL_LIMITS["telegram"]["max_chars"] and len(out[-1]) > 1:
            out.append([f"<b>📍 {esc(t('vergleich.telegram.fortsetzung', lang, name=name))}</b>"])
        out[-1].append(abschnitt)
    return ["\n".join(teile) for teile in out]


def _telegram_ohne_wert(heute_da: list[tuple[str, bool]], ausblick_da: dict[str, bool],
                        lang: Lang, *, heute: bool) -> list[str]:
    """Die EINE Zeile "ohne Wert" (#3869 B6): ``(Katalog-Kennung, hat Wert)``
    aus Werten und Stundenverlauf mit dem Ausblick zusammengefuehrt, jede
    Groesse einmal; ``(heute)``/``(Ausblick)``, wenn sie nur dort fehlt.
    ``heute=False``: nie eingestellt, fehlende Tageswerte bleiben ungenannt."""
    da = {m for m, wert in heute_da if wert}
    fehlt = [m for m, _wert in heute_da if m not in da]
    namen = []
    for mid in dict.fromkeys((fehlt if heute else []) + [m for m, w in ausblick_da.items() if not w]):
        name = get_metric(mid).label(lang)
        if mid not in fehlt:
            name = t("vergleich.telegram.ohne_wert_ausblick", lang, name=name)
        elif ausblick_da.get(mid):
            name = t("vergleich.telegram.ohne_wert_heute", lang, name=name)
        namen.append(name)
    return [esc(t("vergleich.telegram.ohne_wert", lang, liste=", ".join(namen)))] if namen else []


def _stunden_spalten(loc_result, stunden: tuple) -> list[tuple[dict, bool]]:
    """(Spalte, hat an diesem Ort einen Wert) des Stundenverlaufs in der
    Reihenfolge der Auswahl, wie in der Mail; leer ohne Stundenverlauf."""
    metrics, enabled, _formats = stunden
    if metrics is None or not hourly_block_visible([loc_result], enabled):
        return []
    return [(m, any(getattr(dp, m["key"], None) is not None
                    or hat_luecke(m["key"], dp)  # #3903: zeigt `?`
                    for dp in loc_result.hourly_data))
            for m in _visible_hour_metrics(list(metrics), _hour_zeilen())]


#: Zeichen je Kuerzelzeile der Legende (#3869 B5).
_LEGENDE_BREITE = 44


def _telegram_legende(locations, stunden: tuple, lang: Lang) -> list[str]:
    """Kuerzel-Legende der Kopfnachricht (#3869 B5): nur Spalten, die mindestens
    ein Ort zeigt, in der Reihenfolge der Auswahl; Einheit nur bei Zahlenwerten."""
    metrics, _enabled, formats = stunden
    spalten = [s for loc in locations for s in _stunden_spalten(loc, stunden)]
    gezeigt = {m["metric_id"]: m["key"] for m, wert in spalten if wert}
    eintraege = []
    for mid in dict.fromkeys(m["metric_id"] for m, _wert in spalten if m["metric_id"] in gezeigt):
        metrik = get_metric(mid)
        teile = [metrik.compact_label, t(f"vergleich.telegram.legende.{mid}", lang)]
        if not (formats or {}).get(mid) or katalog_form(mid, "hourly", "html", "simplified") == "zahl":
            teile.append(metrik.display_unit or metrik.unit)
        if gezeigt[mid] == "wind10m_kmh" and _should_merge_wind_dir(list(metrics)):
            teile.append(t("vergleich.telegram.legende_richtung", lang))
        eintraege.append(" ".join(filter(None, teile)))
    if not eintraege:
        return []
    return [esc(z) for z in [t("vergleich.telegram.legende_titel", lang),
                             *_zellen_packen(eintraege, _LEGENDE_BREITE),
                             t("vergleich.telegram.legende_ampel", lang)]]


def _telegram_stundenverlauf(loc_result, stunden: tuple, lang: Lang, *,
                             ampel: dict | None) -> tuple[list[str], list[tuple[str, bool]]]:
    """Issue #3840/#3869: (sichtbare Abschnitte, ``(Katalog-Kennung, hat Wert)``).

    Ueberschrift + ``<pre>``-Tabellen: Spalten und Zellen wie die Orte-Mail
    (``_visible_hour_metrics``, ``hour_cell_texts``), Kopf mit Katalog-Kuerzeln,
    Zahlen rechtsbuendig, Zeit = Ortszeit-Stunde. Spalten ohne Wert in allen
    Stunden entfallen; passen sie nicht in ``_TG_TABLE_WIDTH``, entstehen mehrere
    Tabellen. Gewitter zeigt nur die Stufe; Herkunfts-/Hagel-Zusatz steht
    gebuendelt darunter (``09–23 Uhr ↳ ⚡ leicht · CAPE``)."""
    spalten = _stunden_spalten(loc_result, stunden)
    da = [(m["metric_id"], wert) for m, wert in spalten]
    werte = [m for m, wert in spalten if wert]
    if not werte:
        return [], da
    matrix, vermerke = _stunden_matrix(loc_result, werte, stunden[0], stunden[2], lang, ampel=ampel)
    tabellen = [pre_tabelle(z, lang=lang) for z in tabellen_geteilt(matrix, _TG_TABLE_WIDTH)]
    titel = (f"<b>{esc(t('vergleich.telegram.stundenverlauf', lang))}</b> "
             f"({esc(t('vergleich.telegram.ortszeit', lang))})")
    marken = [t("vergleich.telegram.vermerk_stunde", lang, stunde=z[0]) for z in matrix[1:]]
    zeilen = [esc(t("vergleich.telegram.vermerk_stunden", lang, bereiche=b, vermerk=v))
              for b, v in vermerke_gebuendelt(vermerke, marken)]
    return [f"{titel}\n{tabellen[0]}", *tabellen[1:], "\n".join(zeilen)], da


def _stunden_matrix(loc_result, werte: list[dict], metrics, formats, lang: Lang, *,
                    ampel: dict) -> tuple[list[list[str]], list[tuple[int, str]]]:
    """(Kopf + je Stunde eine Zellenzeile, Gewitter-Vermerke als ``(Zeile, ⚡ ...)``):
    Zellen aus der Zellkette der Orte-Mail ohne °/% (Einheit in der Legende), die
    Gewitterzelle auf die Stufe gekuerzt (``gewitter_stufenwort``); was dabei
    wegfaellt, traegt der Vermerk."""
    from output.metric_format import gewitter_stufenwort

    merge, tz = _should_merge_wind_dir(list(metrics)), location_tz(loc_result.location)
    matrix = [[t("telegram.tabelle.zeit", lang)]
              + [get_metric(m["metric_id"]).compact_label for m in werte]]
    vermerke: list[tuple[int, str]] = []
    for i, dp in enumerate(loc_result.hourly_data):
        zellen = [f"{local_hour(dp.ts, tz):02d}"]
        for m, (_label, text) in zip(werte, hour_cell_texts(
                dp, werte, merge, lang=lang, hourly_metric_formats=formats, ampel=ampel,
                html=False, telegram=True)):
            if m["fmt"] is _fmt_thunder:
                kurz = gewitter_stufenwort(text)
                if kurz != text.lstrip("⚡"):
                    vermerke.append((i, f"⚡ {text.lstrip('⚡')}"))
                text = kurz
            zellen.append(text.rstrip("°%"))
        matrix.append(zellen)
    return matrix, vermerke


def _telegram_vortag_zeile(vortag, report_type: str, lang: Lang) -> list[str]:
    """Issue #3342: dieselbe Zeile "Ggue. Vortag: ..." wie beim Trip (#752),
    sichtbar je Ort-Nachricht; leer ohne Vortag-Stand oder ohne Abweichung."""
    if vortag is None:
        return []
    from output.renderers.narrow import _tg_vortag_line

    zeile = _tg_vortag_line(vortag, report_type, lang=lang)
    return [esc(zeile)] if zeile else []


def _telegram_wertzeilen(
    loc_result, dedup_ids: list[str], lang: Lang, metric_formats: dict[str, bool] | None,
    *, ampel: dict | None,
) -> tuple[list[str], list[str], list[tuple[str, bool]]]:
    """(sichtbare Wertzeilen, weitere Wertzeilen, ``(Katalog-Kennung, hat Wert)``).

    Sichtbar sind die ersten Plaetze und jeder spaetere Wert ab gelb (#3869 B9),
    in der Reihenfolge der Auswahl. Werte sind ortsabhaengig -- Verfuegbarkeit VOR der Platz-Kappung pruefen
    (Adversary-Korrektur #1362); Zelltext aus der EINEN Quelle
    ``_plain_metric_cell``, Ampelstufe wie die Uebersicht der Mail
    (``build_cv2_metrics``, ab gelb Punkt + Fett)."""
    from output.renderers.email.compare_html import build_cv2_metrics

    summary = _daily_summary(loc_result) if loc_result.hourly_data else None
    zellen = {
        mid: _plain_metric_cell(loc_result, mid, lang, friendly=bool((metric_formats or {}).get(mid)),
                                ampel=ampel, summary=summary)
        for mid in dedup_ids
    }
    verfuegbar = [mid for mid in dedup_ids if zellen[mid] is not None]
    da = [(_CV2_BY_KEY[mid]["metric_id"], zellen[mid] is not None)
          for mid in dedup_ids if mid in _PLAIN_ROWS_BY_ID]
    zeilen_ampel = {m["key"]: m for m in build_cv2_metrics(ampel=ampel)} if ampel else {}

    def stufe(mid: str) -> Optional[str]:
        # Issue #3925: Stufe (nach der Ortshoehe) der gezeigten absoluten Zahl.
        if _bezug_aktiv(mid, ampel=ampel):
            return _bezug_zelle(loc_result, mid, lang, ampel=ampel)[1]
        return _telegram_stufe(zeilen_ampel.get(mid), loc_result, mid, summary)

    stufen = {mid: stufe(mid) for mid in verfuegbar}
    zeilen = {mid: wert_zeile(zellen[mid], stufen[mid], lang=lang, symbol=_telegram_symbol(mid))
              for mid in verfuegbar}
    erste = list(_channel_layout_for_metrics("telegram", verfuegbar).table_columns)
    vorn = erste + [m for m in verfuegbar if m not in erste and stufen[m] in AMPEL_PUNKT]
    return ([zeilen[m] for m in vorn] or [esc(t("vergleich.telegram.keine_werte", lang))],
            [zeilen[m] for m in verfuegbar if m not in vorn], da)


def _telegram_symbol(mid: str) -> str:
    """Katalog-Symbol (#3710) einer Uebersichtszeile ueber ihre Katalog-Kennung."""
    return _katalog_symbol(_CV2_BY_KEY.get(mid, {}).get("metric_id"))


def _telegram_stufe(zeile: dict | None, loc_result, mid: str, summary) -> Optional[str]:
    """Kanonische Ampelstufe (``yellow``/``orange``/``red``) einer Wertzelle
    nach derselben Zeilen-Ampel wie die Uebersicht der Mail; sonst ``None``."""
    from output.renderers.email.compare_html import _COMPARE_TO_LEVEL

    if zeile is None:
        return None
    value = _metric_value(loc_result, mid, summary)
    if value is None:
        return None
    sev = zeile["sev_loc"](loc_result) if zeile.get("sev_loc") else (
        zeile["sev"](value) if zeile.get("sev") else None)
    return _COMPARE_TO_LEVEL.get(sev) if sev and sev != "ok" else None


def _telegram_warn_zeilen(loc_result, lang: Lang) -> tuple[list[str], list[str]]:
    """(sichtbare Warnzeilen, Quellenzeilen fuer den aufklappbaren Block).

    Je amtliche Warnung eine Zeile ``{Ampelpunkt} <b>{Name}</b> · {Zeitraum}``
    (Ortszeit), hoechste Stufe zuerst; Filter und Bausteine wie das
    Trip-Telegram (#1332, Startschwelle "gering" #1461 S3b-2b). Quelle,
    Lagebericht-Link und Behoerden-Hinweise stehen aufklappbar."""
    from output.renderers.alert.official_alerts import (
        _display_label, _format_validity, _is_eaws, _level_emoji, _sort_notices,
        official_alert_authority_notes,
    )

    _min_level = alert_urgency.min_official_level_for_threshold("LOW")
    filtered = [a for a in loc_result.official_alerts if a.level >= _min_level]
    if not filtered:
        return [], []
    tz = location_tz(loc_result.location)
    ordered = _sort_notices(build_official_alert_notices(None, [(a, []) for a in filtered], lang=lang))
    zeilen = []
    for n in ordered:
        zeit = (_format_validity(n.alert, tz=tz, lang=lang, telegram=True)
                if n.alert.valid_from and n.alert.valid_to else "")
        zeilen.append(warn_zeile(_level_emoji(n.alert.level), _display_label(n.alert, lang=lang), zeit))
    # Issue #3840: Quellenzeile beschriftet ("Warnquelle: ...").
    quellen = [t("vergleich.telegram.warnquelle", lang, quelle=" · ".join(dict.fromkeys(
        official_alert_source_label(a.source, lang=lang) for a in filtered)))]
    quellen += [n.alert.url for n in ordered if _is_eaws(n.alert) and n.alert.url]
    quellen += official_alert_authority_notes([n.alert for n in ordered], lang=lang)
    return zeilen, [esc(q) for q in quellen]


def _telegram_ausblick(loc_result, outlook: tuple, lang: Lang) -> tuple[str, dict[str, bool]]:
    """Issue #3047 B-K7/AC-24, #3710: (3-Tages-Ausblick eines Ortes als fetter
    Kopf + ``<pre>``-Tabelle, Katalog-Kennung -> hat einen Wert). Zeilen aus demselben Zeilenbau wie die Vergleichs-Mail
    (``_build_location_outlook_rows``), Form aus dem Trip-Telegram
    (``narrow._outlook_lines``). Schalter aus oder bewusst leere Liste ->
    nichts; eingeschaltet ohne Daten -> benannter Zustand wie in der Mail."""
    enabled, metrics, formats, ampel, time_window = outlook
    if not enabled or metrics == []:
        return "", {}
    rows = (
        _build_location_outlook_rows(
            loc_result, metrics, formats, lang, ampel=ampel, time_window=time_window)
        if loc_result.outlook_hourly_data else []
    )
    rumpf, da = ausblick_teile(rows, metrics, lang, ampel=ampel) if rows else (
        esc(render_outlook_state_plain(OutlookState.UNAVAILABLE, lang=lang)), {})
    rumpf = rumpf or esc(t("vergleich.telegram.keine_werte", lang))  # alle Groessen ohne Wert
    return f"<b>{esc(t('telegram.kopf.ausblick', lang))}</b>\n{rumpf}", da



def _telegram_no_data_notice(no_data_count: int, lang: Lang = "de") -> str:
    """Ehrlicher Hinweis fuer OHNE-DATEN (#1362, Adversary-Fund/Gegenpruefung):
    eine ausgewaehlte Groesse hat an DIESEM Ort keinen Wert (z.B. Ausfall der
    Fallback-Kette) -- anders als der Platzmangel-Fall
    (``_telegram_metric_notice``) ist das KEIN Verdraengungs-Effekt der
    7-Zellen-Grenze. Beide Faelle bleiben getrennt zaehlbar (Invariante:
    sichtbare Zellen + Platzmangel-Zaehler + Ohne-Daten-Zaehler == Anzahl
    gewaehlter Groessen). Bewusst OHNE "vollstaendig per E-Mail": die Mail
    zeigt fuer diese Groesse ebenfalls keinen Wert (nur einen "-"-Platzhalter,
    s. ``render_comparison_text``), das waere also ein falsches Versprechen.
    Leer, wenn nichts fehlt. Issue #1405 S3: Wortlaut aus dem EINEN Baustein
    ``selection_gap_notice`` (geteilt mit E-Mail HTML/Klartext)."""
    return selection_gap_notice(no_data_count, scope="ort", lang=lang)


def _official_alert_sms_marker(
    entries: tuple[tuple[str, str, "int | None"], ...],
) -> str:
    """`!`-Kuerzel-Marker aus den geteilten `(Kuerzel, Stufe, Stunde)`-Tripeln
    (`official_alerts_to_sms_entries`) -- ausschliesslich fuer Compare-SMS
    (Issue #1332 AC-1/AC-4; PO-Korrektur 2026-07-23: Compare-Telegram
    verwendet dieses Kuerzel NICHT mehr, s. `render_compare_telegram`). Kein
    zweiter Kuerzel-Katalog: das Tripel kommt bereits gefiltert (>= orange)
    und sortiert aus dem geteilten Kern, hier nur noch String-Bau.
    Leeres Tripel -> leerer Marker (kein Ort ohne anzuzeigende Warnung zeigt
    einen `!`)."""
    if not entries:
        return ""
    # Issue #1441: dieselbe Token-Grammatik wie die Trip-SMS (geteilter Helfer).
    from output.tokens.hazard_symbols import alert_entry_token_parts

    parts = ["".join(alert_entry_token_parts(symbol, level, hour)) for symbol, level, hour in entries]
    return "!" + " ".join(parts)


def _sms_location_variants(
    loc_result, enabled_metrics: list[str] | None,
    metric_formats: dict[str, bool] | None = None,
    *, nummer: int, ampel: dict, trenner: str = " ",
) -> list[str]:
    """Formen EINES Ortsteils der SMS, absteigend nach Listenzeilen (Index d =
    d Listenzeilen vom Listenende entfernt; letzte Form: keine Listenzeile).

    Issue #3172 (ADR-0125): je Ort die Token-Zeile der Trip-SMS
    (``orte_sms.orte_token_formen`` ueber ``build_token_line``), Ortsteil
    ``O{n} {Token}`` -- ``nummer`` = 1-basierte Stelle in der Reihenfolge des
    Abos (PO 2026-11-19: keine Ortsnamen in der SMS, Orte wie Etappen
    nummeriert). ``-`` = geprueft und unauffaellig, ``?`` = kein Wert; die
    Zaehler ``+N``/``?N`` der frueheren Zellform entfallen.

    Orte ohne abrufbare Daten (``error``) bleiben als ``"O{n} n/a"``
    sichtbar statt weggefiltert (#1269): ein weggefilterter Ort waere weder
    sichtbar noch im ``+k Orte`` gezaehlt. Amtliche Warnungen stehen als
    ``!``-Block am Ende des Ortsteils und fallen beim Kuerzen nie weg (#1332).
    ``ampel`` = aufgeloeste Abo-Ampel (Pflicht, kein stiller Fallback, F002).
    ``trenner`` (#3758): Token-Trenner, ``_TG_TOKEN`` fuer die Telegram-Kurzform.
    """
    from output.renderers.orte_sms import orte_token_formen

    return orte_token_formen(
        loc_result, enabled_metrics, metric_formats, nummer=nummer, ampel=ampel,
        trenner=trenner,
    )


def _location_sms_alert_marker(loc_result) -> str:
    """`!`-Marker der amtlichen Warnungen EINES Ortes ("" ohne Warnung/Fehlerort).

    Issue #1461 S3b-2b (AC-17): Startschwelle "gering" -- dieselben Eintraege
    wie im Warnblock der Token-Zeile (``orte_sms.orte_warn_eintraege``)."""
    from output.renderers.orte_sms import orte_warn_eintraege

    return _official_alert_sms_marker(orte_warn_eintraege(loc_result))


#: Zeichengrenze der Orte-SMS (#3172, PO 2026-11-19): dieselbe wie die
#: Trip-SMS (``SMSTripFormatter.format_sms(max_length=160)``). Die Premium-SMS
#: rendert mit ``CHANNEL_LIMITS["premium_sms"]`` neu, wenn der Text laenger ist
#: (Regel wie beim Trip, #3100; ``compare_briefing_aufbau``).
ORTE_SMS_MAX_ZEICHEN = 160

#: #3758 (Scheibe A2 aus #3706): Trenner der Telegram-Kurzform -- ein Token je
#: Zeile, je Ort ein Block (eine Leerzeile dazwischen). Gemessen und gekuerzt
#: wird immer an der SMS-Form (Trenner " "), damit beide dieselben Orte und
#: Token behalten; normalisiert ist die Telegram-Form die SMS.
_TG_TOKEN = "\n"
_TG_BLOCK = "\n\n"


def _sms_fit_locations(
    forms: list[list[str]], gewarnt: set[int], max_chars: int,
    *, ausgabe: list[list[str]] | None = None,
) -> str | None:
    """Issue #3047 AC-23 / #3172 (ADR-0125 Nr. 4). Einpassung von hinten:

    1. gesucht wird die groesste Zeilenzahl k, bei der alle gezeigten Orte mit
       je k Listenzeilen (bzw. allen, wenn ein Ort weniger hat) passen --
       alle Orte tragen gleich viele Zeilen, gekuerzt vom Listenende;
    2. erst wenn auch k = 1 nicht passt, entfallen ganze Orte vom Ende als
       `` +k Orte`` -- Orte OHNE amtliche Warnung zuerst; die gezeigten Orte
       behalten ihre Nummer ``O{n}``;
    3. sind nur Orte mit Warnung (oder ein einziger Ort) uebrig, darf auch
       die erste Listenzeile fallen (k = 0, der ``!``-Block bleibt).

    ``forms[i]`` = Formen des Ortes i (``_sms_location_variants``, Index d =
    d Zeilen entfernt). Orte stehen durch ein Leerzeichen getrennt
    hintereinander (PO 2026-11-19: jedes Zeichen zaehlt). ``None`` = nicht
    einmal ein Ort ohne Zeile passt (Degenerationsfall beim Aufrufer).

    ``ausgabe`` (#3758): Telegram-Formen derselben Gestalt wie ``forms``; die
    Wahl trifft die SMS-Form, ausgegeben werden dann die Telegram-Formen, je
    Ort ein Block, ``+k Orte`` als eigener Schlussblock."""
    n = len(forms)
    shown = list(range(n))
    while shown:
        notice = _sms_location_overflow_notice(n - len(shown))
        meiste = max(len(forms[i]) - 1 for i in shown)
        # Ohne jede Listenzeile (leere SMS-Liste) ist k = 0 die einzige Form.
        floor = 0 if len(shown) == 1 or all(i in gewarnt for i in shown) else min(1, meiste)
        for k in range(meiste, floor - 1, -1):
            wahl = [(i, max(len(forms[i]) - 1 - k, 0)) for i in shown]
            body = " ".join(forms[i][d] for i, d in wahl) + notice
            if len(body) <= max_chars:
                if ausgabe is None:
                    return body
                return _TG_BLOCK.join(ausgabe[i][d] for i, d in wahl) + (
                    _sms_location_overflow_notice(n - len(shown), _TG_BLOCK))
        ohne = [i for i in shown if i not in gewarnt]
        shown.remove(ohne[-1] if ohne else shown[-1])
    return None


def render_compare_sms(
    result: ComparisonResult,
    *,
    enabled_metrics: list[str] | None = None,
    unresolved_count: int = 0,
    metric_formats: dict[str, bool] | None = None,
    preset: dict | None = None,
    max_chars: int = ORTE_SMS_MAX_ZEICHEN,
    telegram: bool = False,
) -> str:
    """Orte-SMS (Issue #1270), Kern: ``_render_compare_sms_body``.

    ``telegram`` (#3758, A2 aus #3706): Telegram-Kurzform -- derselbe Inhalt,
    je Ort ein Block, ein Token je Zeile, ``+k Orte``/``X?`` je eine Zeile im
    Schlussblock. Kuerzung und Budget wie die SMS (gemessen an der SMS-Form).

    Issue #3172 (ADR-0125, PO 2026-11-19): je Ort ``O{n} {Token}`` -- die
    Token-Zeile der Trip-SMS, ohne Kopf, ohne Datum, ohne Ortsnamen, Orte
    durch ein Leerzeichen getrennt (``O1 D-5/0 W- R- O2 D-4/1 W- R-``).
    ``preset`` ist das Orte-Abo: Einstieg wie ``render_compare_telegram``, die
    Abo-Ampel (Hervorhebung ``@h``) wird hier genau einmal aufgeloest
    (``resolve_ampel``; ohne Abo die Standard-Vorlage wie
    ``render_comparison_text``). ``max_chars`` = Zeichengrenze (160 wie die Trip-SMS;
    die Premium-SMS uebergibt ihre 153). ``unresolved_count`` (unmappbare
    Eintraege) erzeugt kein Zeichen mehr -- die Mail weist sie aus; der
    Parameter bleibt fuer die Aufrufer.

    Issue #3047 B-L2 (sms_format.md §3.4d): ist an einem Ort ein amtlicher
    Warndienst ausgefallen, endet die SMS mit dem Marker ``X?``. Er ist fester
    Bestandteil wie im Trip (faellt nie weg): das Budget des Kerns wird um ihn
    verkleinert, die Zeilen-/Orts-Kuerzung weicht ihm."""
    ampel = resolve_ampel(preset)
    marker = (
        f" {_UNAVAILABLE_SYMBOL}"
        if any_official_alerts_unavailable(result.locations) else ""
    )
    body = _render_compare_sms_body(
        result, enabled_metrics=enabled_metrics, metric_formats=metric_formats,
        max_chars=max_chars - len(marker), ampel=ampel, telegram=telegram,
    )
    if not (telegram and marker):
        return body + marker
    # Telegram: ``X?`` als eigene Zeile, im Schlussblock nach ``+k Orte``.
    schluss = "\n" if body.rpartition(_TG_BLOCK)[2].startswith("+") else _TG_BLOCK
    return body + schluss + _UNAVAILABLE_SYMBOL


def _render_compare_sms_body(
    result: ComparisonResult,
    *,
    enabled_metrics: list[str] | None,
    metric_formats: dict[str, bool] | None,
    max_chars: int | None,
    ampel: dict,
    telegram: bool = False,
) -> str:
    """Rendert die Orte-SMS ohne ``X?`` (Issue #1270, #3172); ``telegram``
    (#3758) liefert dieselbe Auswahl in der Telegram-Kurzform.

    ``metric_formats`` (Issue #3039): ``{renderer_id: einfach}`` aus
    ``channel_layouts``; wirkt in der SMS nicht (#3816: keine Formwahl,
    Bewoelkung immer als Zahl ``CT70@13``).

    Reine Funktion, kein Score/Rang (AC-3). Die Orte heissen ``O1``, ``O2``,
    ... in der Reihenfolge des Abos, ueber ALLE Orte gezaehlt; ein Ort ohne
    Daten bleibt als ``O{n} n/a`` sichtbar (#1269), auch wenn kein Ort Daten
    hat (der Versand schickt dann ohnehin nichts, ``no_weather``).

    Ueberlauf (ADR-0011:42, #1269): erst werden die Listenzeilen aller Orte
    vom Listenende gekuerzt, erst danach entfallen Orte und werden als
    ` +k Orte` AUSGEWIESEN (``_sms_fit_locations``). Endgarantie:
    ``len <= max_chars``.
    """
    locations = location_render_order(result.locations)

    def _formen(trenner: str) -> list[list[str]]:
        return [
            # Issue #2799 S7b1c: Ampel je Ort mit der Ortshoehe als Bezug.
            _sms_location_variants(loc, enabled_metrics, metric_formats, nummer=i + 1,
                                   ampel=ampel_mit_bezug(ampel, bezug_fuer(loc.location)),
                                   trenner=trenner)
            for i, loc in enumerate(locations)
        ]

    forms = _formen(" ")
    tg_forms = _formen(_TG_TOKEN) if telegram else None
    if max_chars is None or not forms:
        if tg_forms is not None:
            return _TG_BLOCK.join(f[0] for f in tg_forms)
        return " ".join(f[0] for f in forms)

    gewarnt = {i for i, loc in enumerate(locations) if _location_sms_alert_marker(loc)}
    body = _sms_fit_locations(forms, gewarnt, max_chars, ausgabe=tg_forms)
    if body is not None:
        return body
    # Degenerationsfall: schon der erste Ort ohne Listenzeile (nur sein
    # Warnblock) sprengt das Budget -- dann EIN sichtbar gekuerzter Ortsteil.
    marker = _sms_location_overflow_notice(len(forms) - 1)
    gekuerzt = _sichtbar_gekuerzt(forms[0][-1], max_chars - len(marker))
    body = (gekuerzt + marker)[:max_chars]
    if tg_forms is None or body != gekuerzt + marker:
        return body
    # #3758: Telegram positionsgleich aus der gekuerzten SMS-Form ableiten.
    gleich = next((j for j, (a, b) in enumerate(zip(forms[0][-1], gekuerzt)) if a != b),
                  min(len(forms[0][-1]), len(gekuerzt)))
    return (tg_forms[0][-1][:gleich] + gekuerzt[gleich:]
            + _sms_location_overflow_notice(len(forms) - 1, _TG_BLOCK))


def _sichtbar_gekuerzt(text: str, budget: int) -> str:
    """``text`` auf ``budget`` Zeichen, eine Kuerzung bleibt als ``...`` sichtbar.
    Der Helfer schneidet nur an Wortgrenzen mit "..."; findet er keine,
    schneidet er hart und stumm. Ein abgeschnittener Ortsteil darf aber nicht
    wie ein vollstaendiger aussehen."""
    fitted = _word_boundary_truncate(text, max(budget, 0))
    if fitted != text and not fitted.endswith("..."):
        fitted = fitted[: max(len(fitted) - 3, 0)] + "..."
    return fitted


def _sms_location_overflow_notice(omitted: int, trenner: str = " ") -> str:
    """Orts-Ueberlauf-Hinweis (#1269) am NACHRICHTENENDE: zaehlt weggelassene
    ORTE, mit dem Zusatz "Orte" (#1362 S5b). Leer, wenn nichts entfaellt.
    ``trenner`` (#3758): ``_TG_BLOCK`` = eigener Schlussblock im Telegram."""
    if omitted <= 0:
        return ""
    return f"{trenner}+{omitted} Orte"
