"""Validator render service.

Encapsulates alert-channel and compare-email rendering used by the validator
router so that api/routers/validator.py does not import output.renderers.*
directly.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date as date_type
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from app.models import (
    ChangeSeverity,
    ForecastMeta,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    TripSegment,
    WeatherChange,
)
from app.ampel import ampel_mit_bezug, bezug_fuer, resolve_ampel
from app.profile import ActivityProfile
from app.trip import Trip
from i18n import resolve_user_lang
from app.user import ComparisonResult, LocationResult, SavedLocation
from output.renderers.alert.model import AlertMessage
from output.renderers.alert.project import (
    onset_event_from_fields, onset_event_from_nowcast,  # Issue #2982
    to_alert_message,
)
from output.renderers.alert.render import (
    render_email,
    render_sms,
    render_subject,
    render_telegram,
)
from output.renderers.email.compare_html import render_compare_html
from output.renderers.sms_trip import SMS_MULTI_SYMBOLS_BY_METRIC, SMS_SYMBOL_BY_METRIC
from output.tokens.builder import build_token_line
from output.tokens.dto import DailyForecast, HourlyValue, MetricSpec, NormalizedForecast
from output.tokens.render import render_line_with_survivors
from services.ampel_alarm import RANG  # Issue #2875: Stufen der Ampel
from services.fehler_code import fehler_mit_code  # Issue #2219
from services.rain_extent import RainZone  # Issue #2051 S2b
from utils.timezone import local_fmt, to_utc, tz_for_coords


def _first_trip_coords(trip_obj: Trip) -> "tuple[float, float] | None":
    """Koordinaten des ersten Wegpunkts mit Lage -- dieselbe Quelle fuer die
    Buendel-Zone (`_alert_tz_for_trip`) und die Platzhalter-Segmente."""
    stages = getattr(trip_obj, "stages", None) or []
    for stage in stages:
        waypoints = getattr(stage, "waypoints", None) or []
        for wp in waypoints:
            lat = getattr(wp, "lat", None)
            lon = getattr(wp, "lon", None)
            if lat is not None and lon is not None:
                return float(lat), float(lon)
    return None


def _alert_tz_for_trip(trip_obj: Trip):
    """Best-effort timezone for alert rendering from trip coordinates."""
    coords = _first_trip_coords(trip_obj)
    return tz_for_coords(*coords) if coords else timezone.utc


SCHWERE_ERLAUBT = tuple(s.value for s in ChangeSeverity)


def validate_change_severity(severity: Any) -> None:
    """Issue #2219 (C5-52): EINE Severity-Pruefung fuer Trip- und
    Compare-Zweig der Alarm-Vorschau. Erlaubt sind genau die Werte von
    `ChangeSeverity` (keine zweite Liste); sonst `ValueError` mit Code
    `schwere_unbekannt` (der Router lokalisiert ueber `.code`)."""
    if severity not in SCHWERE_ERLAUBT:
        raise fehler_mit_code(
            ValueError, "schwere_unbekannt",
            severity=severity, erlaubt=", ".join(SCHWERE_ERLAUBT),
        )


AMPEL_ARTEN = ("verschaerfung", "sprung", "entwarnung")


def validate_ampel_fields(art: Any, stufe_von: Any, stufe_bis: Any) -> None:
    """Issue #2875: EINE Pruefung der Ampel-Felder fuer Trip- und Compare-Zweig.
    Alle drei leer = Delta-Alarm wie bisher. Sonst: ``art`` aus ``AMPEL_ARTEN``
    und beide Stufen aus ``RANG`` (green/yellow/orange/red), keine Stufe ohne
    ``art``. Verstoss -> ``ValueError`` mit Code ``ampel_feld_ungueltig``."""
    if art is None and stufe_von is None and stufe_bis is None:
        return
    werte = (art, stufe_von, stufe_bis)
    gueltig = all(isinstance(w, str) for w in werte) and (
        art in AMPEL_ARTEN and stufe_von in RANG and stufe_bis in RANG)
    if not gueltig:  # Nicht-Text (Liste, Objekt, Zahl) ist ungueltig, nie TypeError
        raise fehler_mit_code(
            ValueError, "ampel_feld_ungueltig",
            **{k: "—" if w is None else w for k, w in zip(("art", "stufe_von", "stufe_bis"), werte)},
            arten=", ".join(AMPEL_ARTEN), stufen=", ".join(RANG),
        )


def _preview_segment(segment: TripSegment) -> SegmentWeatherData:
    """Issue #2069: echtes ``TripSegment`` des Bezugstags als Render-Eintrag
    ohne Stundenreihe (Distanz, Hoehenmeter, Koordinaten, km-Spanne echt)."""
    now = datetime.now(timezone.utc)
    return SegmentWeatherData(
        segment=segment,
        timeseries=NormalizedTimeseries(
            meta=ForecastMeta(
                provider=Provider.OPENMETEO, model="validator-preview",
                run=now, grid_res_km=1.0, interp="none",
            ),
            data=[],
        ),
        aggregated=SegmentWeatherSummary(),
        fetched_at=now,
        provider="openmeteo",
    )


def _with_payload_times(segment: TripSegment, seg_time: Any) -> TripSegment:
    """``segment_times`` ueberschreiben NUR Start und Ende (HH:MM in UTC wie
    die Synthese ``_synthesize_segment_times``); das Datum bleibt das des
    echten Segments am Bezugstag."""
    if seg_time is None:
        return segment
    sh, sm = (int(p) for p in seg_time.start.split(":"))
    eh, em = (int(p) for p in seg_time.end.split(":"))
    start = to_utc(segment.start_time).replace(hour=sh, minute=sm)
    end = start.replace(hour=eh, minute=em)
    if end <= start:
        end += timedelta(days=1)
    return replace(
        segment, start_time=start, end_time=end,
        duration_hours=(end - start).total_seconds() / 3600.0,
    )


def _bezugstag_segments(
    trip_obj: Trip, bezugstag: "date_type | None", changes: list, segment_times: list,
) -> list[SegmentWeatherData]:
    """Issue #2069: echte Segmente des Bezugstags, beschraenkt auf die im
    Payload genannten Kennungen -- ersetzt die frueheren Platzhalter."""
    from services.trip_segments import convert_trip_to_segments

    if bezugstag is None:
        return []
    times = {str(st.segment_id): st for st in segment_times}
    wanted = set(times) | {str(c.segment_id) for c in changes}
    return [
        _preview_segment(_with_payload_times(seg, times.get(str(seg.segment_id))))
        for seg in convert_trip_to_segments(trip_obj, bezugstag)
        if str(seg.segment_id) in wanted
    ]


def _bezugstag_segment_km(trip_obj: Trip, bezugstag: "date_type | None") -> dict:
    from services.trip_segments import convert_trip_to_segments, measured_segment_km

    if bezugstag is None:
        return {}
    return measured_segment_km(convert_trip_to_segments(trip_obj, bezugstag))


def _reference_now(trip_obj: Trip, bezugstag: "date_type | None", now_utc: datetime) -> datetime:
    """Issue #2069 (AC-6): Referenzzeit des Renderers = derselbe Uhrzeitpunkt
    AM Bezugstag (Ortszeit des Trips) -- der Text lautet wie ein Versand an
    diesem Tag, nie "morgen"/"in 3 Tagen" relativ zum realen Heute."""
    from services.trip_day import trip_local_now

    local_now = trip_local_now(trip_obj, now_utc)
    if bezugstag is None or bezugstag == local_now.date():
        return now_utc
    return to_utc(datetime.combine(bezugstag, local_now.timetz()))


def render_alert_preview(
    trip_obj: Trip,
    body: Any,
    *,
    user_id: Optional[str] = None,
    bezugstag: "date_type | None" = None,
) -> dict:
    """Render alert preview across all channels.

    Returns a dict with subject, email_html, email_plain, telegram, sms.
    Issue #1948 Scheibe S2: ``official`` (Zweig b) und ``nowcast_frames``
    (Zweig c) sind zwei weitere exklusive Payload-Typen neben ``onset``
    und ``changes`` — der Router garantiert bereits Vier-Wege-Exklusivitaet.

    Issue #1737 (Spec v1.1 Schritt 8): ``user_id`` ist die ECHTE Nutzer-
    Kennung des Auth-Kontexts. Nur mit ihr beschafft der ``changes``-Zweig
    Anker und frische Reihe serverseitig (wie der Versand) und zeigt
    Stundenzeilen; ``None`` = keine Stundenreihen (nie ``"default"``).

    Issue #2069: ``bezugstag`` (Router, ``preview_reference_date``) waehlt
    die echten Segmente fuer ``changes``/``official``; die Antwort traegt
    additiv ``bezugstag`` (ISO oder ``None``) und ``stundenreihe`` (bool).
    """
    if getattr(body, "official", None):
        out =_render_official_preview(trip_obj, body.official, bezugstag)
        return {**out, **_bezug_fields(bezugstag, False)}
    if getattr(body, "nowcast_frames", None) is not None:
        return _render_nowcast_replay(trip_obj, body.nowcast_frames)

    alert_tz = _alert_tz_for_trip(trip_obj)
    # Issue #2020 Scheibe 2: dieselbe Referenzzeit fuer Stand-Zeile und
    # Zeitbezug der Vorschau (Muster `notification_service`).
    now_utc = datetime.now(timezone.utc)
    stand_at = local_fmt(now_utc, alert_tz)
    has_onset = body.onset is not None

    if has_onset:
        # Issue #2982: EIN Baustein, generisch ueber alle `OnsetEvent`-Felder
        # (API-Payload `OnsetPayload` UND Replay-Event). Nur die Regenzonen
        # brauchen eine Umwandlung: der Payload traegt `RainZonePayload`.
        # Bekannte Vorschau-Luecken bleiben (der Payload traegt weder
        # `gap_km` noch `stage_number`).
        onset_ev = onset_event_from_fields(
            body.onset,
            rain_zones=tuple(
                RainZone(
                    km_from=z.km_from, km_to=z.km_to,
                    onset_minutes=z.onset_minutes,
                    event_end_minutes=z.event_end_minutes,
                )
                for z in getattr(body.onset, "rain_zones", [])
            ),
        )
        msg = AlertMessage(
            trip_short=trip_obj.name,
            stand_at=stand_at,
            events=(onset_ev,),
            source=body.onset.source_label,
            cooldown_display=getattr(body.onset, "cooldown_display", None),
            ampel=resolve_ampel(trip_obj),  # Issue #2792 S1c-4b: Ampel des Trips
        )
    else:
        changes = [
            WeatherChange(
                metric=c.metric,
                old_value=c.old_value,
                new_value=c.new_value,
                delta=c.delta,
                threshold=c.threshold,
                severity=ChangeSeverity(c.severity),
                direction=c.direction,
                segment_id=c.segment_id,
                stufe_von=c.stufe_von,  # Issue #2875: Ampel-Felder wie im Versand
                stufe_bis=c.stufe_bis,
                art=c.art,
            )
            for c in body.changes
        ]
        series = _preview_series(trip_obj, user_id, now_utc)
        if bezugstag is None:
            bezugstag = _preview_reference_date(trip_obj, now_utc)
        msg = _deviation_preview_message(
            trip_obj, changes, body.segment_times, user_id=user_id,
            tz=alert_tz, stand_at=stand_at, now_utc=now_utc,
            bezugstag=bezugstag, series=series,
        )

    # Issue #2875 (AC-3): Sprache DIESES Kontos wie im Versand; ohne echte
    # Nutzerkennung "de" (nie "default"). SMS bleibt sprachneutral.
    lang = resolve_user_lang(user_id) if user_id else "de"
    subject = render_subject(msg, lang=lang)
    email_html, email_plain = render_email(msg, lang=lang)
    telegram = render_telegram(msg, lang=lang)
    sms = render_sms(msg)
    return {
        "subject": subject,
        "email_html": email_html,
        "email_plain": email_plain,
        "telegram": telegram,
        "sms": sms,
        **_bezug_fields(None if has_onset else bezugstag, not has_onset and bool(series[1])),
    }


def _bezug_fields(bezugstag: "date_type | None", stundenreihe: bool) -> dict:
    """Issue #2069 (AC-7): additive Antwortfelder der Alarm-Vorschau."""
    return {
        "bezugstag": bezugstag.isoformat() if bezugstag else None,
        "stundenreihe": stundenreihe,
    }


def _preview_reference_date(trip_obj: Trip, now_utc: datetime) -> "date_type | None":
    from services.trip_day import preview_reference_date

    return preview_reference_date(trip_obj, now_utc)


def _preview_series(trip_obj: Trip, user_id: Optional[str], now_utc: datetime) -> tuple:
    """Issue #1737: (Anker, frische Reihe) des Nutzers -- ``(None, None)``
    ohne echte Nutzerkennung (nie ``"default"``)."""
    from services.alert_preview_hours import trip_preview_series

    if not user_id:
        return None, None
    return trip_preview_series(trip_obj, user_id=user_id, now_utc=now_utc)


def _deviation_preview_message(
    trip_obj: Trip, changes: list, segment_times: list, *,
    user_id: Optional[str], tz, stand_at: str, now_utc: datetime,
    bezugstag: "date_type | None" = None, series: "tuple | None" = None,
) -> AlertMessage:
    """Issue #1737: Abweichungs-Vorschau. Liegen Anker und frische Reihe des
    Nutzers vor, laeuft die Projektion wie in ``send_deviation_alert`` (echte
    Segmente, Anker, Anzeigemodus des Trips) -- die Stundenzeilen entstehen
    nur aus diesen Reihen, die Ereignisse aus den synthetischen ``changes``.

    Issue #2069: sonst die ECHTEN Segmente des Bezugstags (ohne
    Stundenzeilen), Referenzzeit des Renderers = Bezugstag (AC-6)."""
    from services.notification_service import (
        _alert_format_modes, _alert_indicator_keys,
    )

    anchor, fresh = series if series is not None else _preview_series(
        trip_obj, user_id, now_utc,
    )
    if bezugstag is None:
        bezugstag = _preview_reference_date(trip_obj, now_utc)
    # Issue #2792 S1c-4b: Einstieg Alarm-Pfad, Ampel des Trips; Issue #3944:
    # relative Grenzen auf die hoechste Stelle der Etappe, wie im Versand.
    ampel = ampel_mit_bezug(
        resolve_ampel(trip_obj), bezug_fuer(trip_obj.get_stage_for_date(bezugstag)))
    if not fresh:
        return to_alert_message(
            changes,
            _bezugstag_segments(trip_obj, bezugstag, changes, segment_times),
            trip_obj.name,
            tz=tz, stand_at=stand_at, ampel=ampel,
            now_utc=_reference_now(trip_obj, bezugstag, now_utc),
        )
    return to_alert_message(
        changes, fresh, trip_obj.name, tz=tz, stand_at=stand_at, now_utc=now_utc,
        anchor_segments=anchor,
        format_modes=_alert_format_modes(trip_obj.display_config),
        indicator_keys=_alert_indicator_keys(trip_obj.display_config),
        ampel=ampel,
    )


def _parse_official_dt(value: "str | None") -> "datetime | None":
    return None if value is None else datetime.fromisoformat(value)


def _render_official_preview(
    trip_obj: Trip, payloads: list, bezugstag: "date_type | None" = None,
) -> dict:
    """Issue #1948 Scheibe S2 (Zweig b): Render-Sequenz aus
    ``notification_service.send_official_alert`` (Z. 846-882) gespiegelt --
    der zustandslose Preview braucht weder Versandkanaele noch
    Trip-Notification-Historie. #1929-Sperrzone (``official_alerts.py``:
    1896-2104) wird ausschliesslich AUFGERUFEN, keine Zeile darin geaendert.
    """
    from services.official_alerts.models import OfficialAlert
    from output.renderers.alert.official_alerts import (
        build_official_alert_notices, render_official_alert_mail_plain,
        render_official_alert_sms, render_official_alert_subject,
        render_official_alert_telegram, render_warn_block,
    )
    from services.notification_service import (
        _official_source_label_for, _official_source_url_for,
    )

    alert_tz = _alert_tz_for_trip(trip_obj)
    tagged = [
        (
            OfficialAlert(
                source=p.source, hazard=p.hazard, level=p.level, label=p.label,
                valid_from=_parse_official_dt(p.valid_from),
                valid_to=_parse_official_dt(p.valid_to),
                url=p.url, region_label=p.region_label, dedup_id=p.dedup_id,
            ),
            p.segment_ids,
        )
        for p in payloads
    ]
    # Issue #2069 (AC-3): gemessene km-Spanne der Bezugstag-Segmente, wie
    # der Versand (`trip_alert.py`: `measured_segment_km(segments)`).
    dto_notices = build_official_alert_notices(
        trip_obj, tagged, segment_km=_bezugstag_segment_km(trip_obj, bezugstag),
    )
    source_label = _official_source_label_for(dto_notices)
    source_url = _official_source_url_for(dto_notices)
    stand_at = local_fmt(datetime.now(timezone.utc), alert_tz)
    subject = render_official_alert_subject(dto_notices, prefix=trip_obj.name, tz=alert_tz)
    html = render_warn_block(
        dto_notices, variant="standalone", source_label=source_label,
        source_url=source_url, stand_at=stand_at, tz=alert_tz,
        context_label=trip_obj.name,
    )
    plain = render_official_alert_mail_plain(
        dto_notices, source_label=source_label, stand_at=stand_at,
        tz=alert_tz, context_label=trip_obj.name, source_url=source_url,
    )
    telegram = render_official_alert_telegram(
        dto_notices, prefix=trip_obj.name, source_label=source_label, tz=alert_tz,
    )
    sms = render_official_alert_sms(dto_notices, tz=alert_tz)
    return {
        "subject": subject, "email_html": html, "email_plain": plain,
        "telegram": telegram, "sms": sms,
    }


def _render_nowcast_replay(trip_obj: Trip, body_nf: Any) -> dict:
    """Issue #1948 Scheibe S2 (Zweig c): Replay eines Frame-Mitschnitts ueber
    dieselbe ``_derive_result``-Ableitung wie der Live-Radar-Pfad. Kein
    Onset im Fenster -> expliziter Leerbefund statt Exception/HTTP 500."""
    from types import SimpleNamespace

    from providers.brightsky import RadarFrame
    from services.radar_service import RadarNowcastService

    frames = [
        RadarFrame(
            timestamp=datetime.fromisoformat(f.timestamp),
            precip_mm_h=f.precip_mm_h, is_convective=f.is_convective,
        )
        for f in body_nf.frames
    ]
    svc = RadarNowcastService()
    now = datetime.now(timezone.utc)
    result = svc._derive_result(frames, body_nf.source, now=now)
    # Issue #2050 S2b: ein bereits laufendes Ereignis IST ein Ereignis, auch
    # ohne kuenftigen Beginn -- sonst meldete die Vorschau "kein Onset",
    # waehrend der Versandweg alarmiert (AC-14b).
    if result.onset_minutes is None and not result.already_running:
        return {
            "onset_detected": False, "subject": None, "email_html": None,
            "email_plain": None, "telegram": None, "sms": None,
        }

    alert_tz = _alert_tz_for_trip(trip_obj)
    # Issue #2982: der Replay baut sein Event ueber DENSELBEN Baustein wie
    # Versand und Ortsvergleich (Beginn, Tagesbezug #2219, Ende, Reichweite,
    # Guete, Menge, Gewitterpruefung aus DEMSELBEN `_derive_result`-Ergebnis).
    # Replay-eigene Eingaben: Quellen-Label aus `_SOURCE_LABELS`, km-Spanne und
    # Segment-Kennung des Mitschnitts.
    onset_ev = onset_event_from_nowcast(
        result, now_utc=now, tz=alert_tz,
        intensity_label=result.intensity_label,
        source_label=RadarNowcastService._SOURCE_LABELS.get(
            result.source, result.source,
        ),
        km_from=body_nf.km_from, km_to=body_nf.km_to,
        segment_id=getattr(body_nf, "segment_id", None),
    )
    out = render_alert_preview(
        trip_obj, SimpleNamespace(onset=onset_ev, official=None, nowcast_frames=None),
    )
    out["onset_detected"] = True
    return out


def render_compare_email_preview(body: Any) -> str:
    """Render compare-email HTML for the validator without fetching weather data."""
    ActivityProfile(body.profile)  # ungueltiges Profil scheitert vor jedem Aufbau
    target_date = date_type.fromisoformat(body.target_date)

    stub_location = SavedLocation(
        id="preview-1",
        name="Vorschau-Ort",
        lat=47.0,
        lon=11.0,
        elevation_m=2000,
    )
    loc_result = LocationResult(
        location=stub_location,
        score=85,
        error=None,
    )
    result = ComparisonResult(
        locations=[loc_result],
        time_window=(body.time_window[0], body.time_window[1]),
        target_date=target_date,
    )
    # Issue #1406 Scheibe B (AC-8): die Stundenverlauf-Auswahl wird
    # durchgereicht -- bis dahin zeigte die Vorschau immer die volle
    # Spaltenmenge und ein Nachweis ueber diesen Endpunkt sah die Wirkung der
    # Auswahl gar nicht (Muster #1435 E3b: `build_token_line()` ohne
    # `profile=`). `getattr` statt `body.hourly_metrics`, damit auch aeltere
    # Aufrufer ohne das Feld weiterhin durchlaufen.
    return render_compare_html(result, **compare_preview_render_kwargs(body))


def compare_preview_render_kwargs(body: Any) -> dict:
    """Render-Argumente der Validator-Vorschau (ohne Wetterdaten).

    Issue #3122 B1b: kein eigener Lesepfad -- aus dem Body entsteht ein
    Orte-Preset (``display_config.placements`` mit Stundenverlauf-Haken und
    -Formen aus ``_stunden_tabelle``, ``hourly_enabled``), das durch dieselbe
    Aufloesung wie der Versand geht (Kanal-Listen-Resolver, #3237). Ohne
    Auswahl gilt die Vorgabe;
    ``getattr`` fuer aeltere Aufrufer ohne die Felder."""
    from services.report_config_resolver import resolve_compare_render_options

    display_config: dict = {}
    if getattr(body, "hourly_metrics", None) is not None:
        display_config["placements"] = _stunden_tabelle(
            _hourly_kennungen(body.hourly_metrics),
            getattr(body, "hourly_metric_formats", None) or {})
    opts = resolve_compare_render_options(
        {"display_config": display_config, "hourly_enabled": body.hourly_enabled})
    return {
        "profile": ActivityProfile(body.profile),
        "hourly_enabled": opts.hourly_enabled,
        "hourly_metrics": opts.hourly_metrics,
        "hourly_metric_formats": opts.hourly_metric_formats,
        # Issue #2792 S1c-4b: die Vorschau kennt nur das Profil des
        # Validators; daraus loest der Renderer die Vorlage auf.
        "preset": {"profil": body.profile},
    }


def _stunden_tabelle(kennungen: list, formate: dict) -> dict:
    """#3237: Stundenverlauf-Auswahl der Vorschau als Tabelle (Haken ``hourly``
    und Form je gewaehlter Katalog-ID, sonst ohne Haken) -- Versandweg."""
    from services.channel_list_resolver import tabellen_grundauswahl

    grund, _eltern = tabellen_grundauswahl({}, "compare")
    gewaehlt = [k for k in dict.fromkeys(kennungen) if k in grund]
    rows = [{"metric_id": k, "places": {"hourly": True},
             "formats": {"hourly": "simplified" if formate.get(k) else "raw"}}
            for k in gewaehlt]
    rows += [{"metric_id": k, "places": {"hourly": False}} for k in grund if k not in gewaehlt]
    return {"version": 1, "rows": rows}


def _hourly_kennungen(felder: list) -> list:
    """Body-Auswahl (Renderer-Feldnamen wie ``t2m_c``, #1406) -> Katalog-IDs
    des gespeicherten Formats; je Feld die erste Katalog-ID. Unbekannte Werte
    (auch schon Katalog-IDs) gehen unveraendert weiter."""
    from app.metric_catalog import get_all_metrics

    zuordnung: dict = {}
    for m in get_all_metrics():
        zuordnung.setdefault(m.dp_field, m.id)
    return [zuordnung.get(f, f) for f in felder]


# ---------------------------------------------------------------------------
# SMS-Fidelity-Vorschau (Issue #923, ADR-0011).
# ---------------------------------------------------------------------------

# Feste Beispiel-Vorhersage fuer die Metrik-Editor-SMS-Vorschau -- kein
# Live-Wetter, keine Trip-Daten (siehe Source-Kommentar der Spec: zustandslos
# wie alert-preview/compare-email-preview). Bewusst ein Extremsturm-Szenario
# (Wind/Boeen/Niederschlag/Schnee ueber realistischen Spitzenwerten): nur so
# ueberschreitet die volle Token-Zeile aller SMS-faehigen Metriken zusammen
# die 160-Zeichen-Grenze und macht die §6-Kuerzung (AC-2) ueberhaupt sichtbar
# -- mit rein realistischen Sturmwerten bleibt die kompakte Token-Zeile fuer
# nur eine Etappe strukturell unter 160 Zeichen. Temperatur/gefuehlte
# Temperatur bleiben in einem realistischen Bereich (weniger auffaellig fuer
# Nutzer als Wind/Niederschlag/Schnee-Groessenordnungen).
# Issue #1824 (A): der Bereichs-Token ('D-12/28' statt 'K-12 D28') macht die
# Zeile um 3 Zeichen kuerzer und schob sie unter die 160er-Grenze -- die
# Kuerzung waere damit unsichtbar geworden und AC-2 haette den falschen Zweig
# geprueft. Die drei Schnee-Groessen tragen deshalb je eine Stelle mehr; sie
# waren schon vorher bewusst unrealistisch und dienen allein diesem Zweck.
SMS_FIDELITY_SAMPLE_FORECAST = NormalizedForecast(
    days=(
        DailyForecast(
            temp_min_c=-12.0, temp_max_c=28.0,
            night_temp_min_c=-15.0,
            wind_chill_min_c=-18.0, wind_chill_max_c=24.0,
            night_wind_chill_min_c=-21.0,
            wind_chill_c=-18.0,
            # #2422 S6 (B1): Stunden-Serie der gefuehlten Temperatur, damit die
            # Vorschau bei aktivem wind_chill einen echten 'TF<°C>@<h>' zeigt
            # statt der Nullform 'TF-'.
            wind_chill_hourly=tuple(
                HourlyValue(h, v) for h, v in zip(
                    range(6, 18),
                    (-18.0, -17.0, -14.0, -10.0, -6.0, -3.0,
                     0.0, 2.0, 4.0, 1.0, -4.0, -9.0),
                )
            ),
            rain_hourly=tuple(
                HourlyValue(h, v) for h, v in zip(
                    range(6, 18),
                    # Issue #2792 S1c-4b (E1): erste Stunde gelb, danach rot --
                    # die Hervorhebung nach der Ampel zeigt so wieder
                    # „Einsatz(Spitze)" und die volle Zeile bleibt > 160.
                    (2.0, 318.0, 432.0, 555.0, 585.0, 625.0,
                     670.0, 720.0, 845.0, 660.0, 445.0, 260.0),
                )
            ),
            pop_hourly=tuple(
                HourlyValue(h, v) for h, v in zip(
                    range(6, 18), (15, 25, 35, 48, 60, 70, 82, 90, 98, 85, 60, 30),
                )
            ),
            wind_hourly=tuple(
                HourlyValue(h, v) for h, v in zip(
                    range(6, 18),
                    (35, 926, 938, 952, 970, 990, 1012, 1128, 1142, 1180, 1420, 1350),
                )
            ),
            gust_hourly=tuple(
                HourlyValue(h, v) for h, v in zip(
                    range(6, 18),
                    (40, 1244, 1258, 1278, 1302, 1330, 1358, 1385, 1415, 1455, 2080, 1980),
                )
            ),
            thunder_hourly=tuple(
                HourlyValue(h, v) for h, v in zip(
                    range(6, 18), (0, 0, 1, 1, 2, 2, 3, 3, 3, 2, 1, 0),
                )
            ),
            # Fix #1887 E6 Scheibe A: der Wegfall von 'WC-18' (~6 Zeichen)
            # drueckte die volle Zeile von vormals 161 auf 155 Zeichen --
            # unter die 160er-Kuerzungsgrenze, wodurch die Vorschau gar
            # nichts mehr kuerzt und ihren Zweck verliert. Die 1-Zeichen-
            # Reserve von vorher war selbst die Ursache: ein einzelnes
            # entfallendes Kuerzel konnte sie kippen. Alle drei Schnee-
            # Groessen (s. Issue #1824 (A) oben) tragen deshalb je eine
            # weitere Stelle mehr -- dieselbe Technik, nur wiederholt
            # angewendet, kein neues Muster. Ergebnis (s. Testnachweis):
            # volle Zeile 176 Zeichen, gekuerzte Zeile genau 160 -- die
            # Kuerzung reizt die Grenze wieder aus, statt sie deutlich zu
            # unterschreiten.
            snow_depth_cm=2450000000000.0,
            snowfall_limit_m=9800000000000.0,
            snow_new_24h_cm=1850000000000.0,
        ),
        DailyForecast(thunder_hourly=(HourlyValue(10, 2.0),)),
    ),
)

# metric_id -> SMS-Symbol(e), die diese Metrik in der Token-Zeile traegt.
# SMS_MULTI_SYMBOLS_BY_METRIC hat Vorrang (deckt mehr Symbole ab, u.a.
# 'thunder' -> ('TH:','TH+:') statt nur 'TH:' aus SMS_SYMBOL_BY_METRIC).
def _symbols_for_metric(metric_id: str) -> tuple[str, ...]:
    syms = SMS_MULTI_SYMBOLS_BY_METRIC.get(metric_id)
    if syms is not None:
        return syms
    sym = SMS_SYMBOL_BY_METRIC.get(metric_id)
    return (sym,) if sym else ()


def build_sms_fidelity_specs(metric_ids: list[str]) -> list[MetricSpec]:
    """Disabled-Specs fuer alle nicht angefragten SMS-Symbole -- Spiegel von
    trip_report.py:283-307 (Bug #944/#1415), hier mit `metric_ids` (Editor-
    Auswahl) statt `dc.metrics` (Trip-Konfiguration) als Aktivmenge.
    Issue #3816 (#3260 S5): keine Format-Specs -- die SMS hat je Groesse eine
    Form (Bewoelkung immer als Zahl), wie im Versandpfad."""
    active_metric_ids = set(metric_ids)
    specs: list[MetricSpec] = [
        MetricSpec(symbol=sym, enabled=False)
        for metric_id, sym in SMS_SYMBOL_BY_METRIC.items()
        if metric_id not in active_metric_ids
    ]
    # 'TF' entsteht nie ohne MetricSpec (needs_spec): bei aktivem wind_chill
    # braucht die Vorschau eine ausdrueckliche aktive Spec (#2422 S6).
    if "wind_chill" in active_metric_ids:
        specs.append(MetricSpec(symbol=SMS_SYMBOL_BY_METRIC["wind_chill"], enabled=True))
    specs += [
        MetricSpec(symbol=sym, enabled=metric_id in active_metric_ids)
        for metric_id, syms in SMS_MULTI_SYMBOLS_BY_METRIC.items()
        for sym in syms
    ]
    return specs


def render_sms_fidelity_preview(metric_ids: list[str]) -> dict:
    """Rendert die SMS-Kurzform fuer die Metrik-Editor-Vorschau ueber
    dieselbe Pipeline wie der Versandpfad (build_token_line()+render_line()-
    Familie) -- kein zweiter Renderer im Frontend (ADR-0011)."""
    specs = build_sms_fidelity_specs(metric_ids)
    token_line = build_token_line(
        SMS_FIDELITY_SAMPLE_FORECAST, specs,
        report_type="evening", stage_name="Etappe",
        # Issue #2792 S1c-4b: die zustandslose Editor-Vorschau kennt kein Abo
        # (Request-Body nur ``metric_ids``, kein Trip, keine dc, kein Nutzer)
        # -- bewusst die Vorlage „allgemein". Folge: die Vorschau kann vom
        # Versand eines Abos mit anderer Vorlage abweichen (Nebenbefund).
        ampel=resolve_ampel({"display_config": {"preset_name": "allgemein"}}),
    )
    line, survivor_symbols = render_line_with_survivors(token_line, 160)
    carried_ids = [
        metric_id for metric_id in metric_ids
        if any(sym in survivor_symbols for sym in _symbols_for_metric(metric_id))
    ]
    return {
        "line": line,
        "char_count": len(line),
        "max_length": 160,
        "carried_ids": carried_ids,
    }
