"""Nacht-Gewitter-Warnung je Etappe (Issue #16, ADR-0132).

Ist an einer Etappe ``night_watch`` gesetzt, prueft der Alarmlauf die Nacht am
Etappenziel (Ende des Ziel-Segments bis 06:00 Ortszeit des Folgetags) auf
Gewitter und warnt ueber dieselben Kanaele wie jeder andere Gewitter-Alarm.

Eng begrenzte Ausnahme zu ADR-0021 / #1955: dieser eine Alarm ignoriert die
Ruhezeit (``alert_quiet_from/to``). Alle anderen Alarmarten bleiben in der
Ruhezeit zurueckgehalten; die Ruhezeit-Stufe wird hier bewusst nie gerufen.

SPEC: docs/specs/modules/feat_16_nacht_ueberwachen.md
"""
from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime, time, timedelta, timezone
from typing import TYPE_CHECKING

from app.day_window import display_end_time
from app.models import (
    ChangeSeverity,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
    WeatherChange,
)
from app.thunder_scale import thunder_ordinal
from services import alert_daily_limit, alert_log
from services import alert_urgency
from services.alert_gate import (
    HAZARD_CLASS_WET,
    check_event_identity_gate,
    record_event_identity,
)
from services.alert_preset import ORDINAL_LEVEL_BOUNDS
from services.trip_day import anchor_tz
from services.trip_segments import convert_trip_to_segments
from utils.timezone import local_dt, location_tz, to_utc

if TYPE_CHECKING:
    from app.trip import Stage, Trip
    from services.trip_alert import TripAlertService

logger = logging.getLogger("trip_alert")

NACHT_SCOPE = "nacht"  # eigener Sperrzeit-Topf
_THUNDER_FIELD = "thunder_level_max"
_SEVERITY_BY_ORDINAL = {
    thunder_ordinal(ThunderLevel.HIGH): ChangeSeverity.MAJOR,
    thunder_ordinal(ThunderLevel.MED): ChangeSeverity.MODERATE,
}


def _reach_min(service: "TripAlertService", trip: "Trip") -> int:
    """Schwelle aus der VORHANDENEN Gewitter-Empfindlichkeit des Trips
    (entspannt/standard ab HIGH, sensibel ab MED); ohne Einstellung: standard."""
    detector = service._select_change_detector(trip)
    level = getattr(detector, "_ordinal_levels", {}).get(_THUNDER_FIELD, "standard")
    bounds = ORDINAL_LEVEL_BOUNDS.get(level) or ORDINAL_LEVEL_BOUNDS["standard"]
    return thunder_ordinal(bounds[0])


def _utc(ts: datetime) -> datetime:
    """Zeitstempel der Reihe als UTC-aware (naive Werte gelten als UTC)."""
    return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)


def nachtfenster(trip: "Trip", stage: "Stage"):
    """(Ziel-Segment, Fensterbeginn UTC, Fensterende UTC) oder None.

    Beginn = Ende des Ziel-Segments (Alarm-Obergrenze), Ende = 06:00 ORTSZEIT
    des Folgetags am Etappenziel (Zone vom Ziel, nie von der Serveruhr)."""
    segments = convert_trip_to_segments(trip, stage.date)
    if not segments:
        return None
    ziel = segments[-1]
    tz = location_tz(ziel.end_point)
    folgetag = local_dt(display_end_time(ziel), tz).date() + timedelta(days=1)
    ende = to_utc(datetime.combine(folgetag, time(6, 0), tzinfo=tz))
    return ziel, ziel.end_time, ende


def check_night_thunder(
    service: "TripAlertService", trip: "Trip", now_utc: datetime,
) -> bool:
    """Prueft alle Etappen mit gesetzter Checkbox; True, wenn gewarnt wurde.

    Fail-soft je Etappe: ein Fehler (z. B. Wetterabruf) wird benannt geloggt
    und stoppt weder die uebrigen Etappen noch den Lauf der uebrigen Trips."""
    from services.trip_report_scheduler import trip_pausiert

    stages = [
        s for s in (trip.stages or [])
        if getattr(s, "night_watch", None) is True and len(s.waypoints) >= 2
    ]
    if not stages or trip_pausiert(trip, now_utc):
        return False
    sent = False
    for stage in stages:
        try:
            if _check_stage(service, trip, stage, now_utc):
                sent = True
        except Exception as e:
            logger.error(
                "Nacht-Gewitter-Pruefung fuer Trip %s Etappe %s fehlgeschlagen (%s)",  # i18n-log
                trip.id, stage.id, e,
            )
    return sent


def _check_stage(
    service: "TripAlertService", trip: "Trip", stage: "Stage", now_utc: datetime,
) -> bool:
    fenster = nachtfenster(trip, stage)
    if fenster is None:
        return False
    ziel, start_utc, ende_utc = fenster
    if now_utc < start_utc or now_utc >= ende_utc:
        return False  # vor Ankunft nie, nach 06:00 vorbei
    # Ein Briefing in Minuten bringt die Lage ohnehin (wie jeder Alarm).
    if service._is_briefing_imminent(trip, now_utc):
        return False

    from services.segment_weather import fetch_night_weather

    leer = SegmentWeatherData(
        segment=ziel, timeseries=None, aggregated=SegmentWeatherSummary(),
        fetched_at=now_utc, provider="openmeteo",
    )
    reihe = fetch_night_weather(
        leer, getattr(service, "_night_provider", None), user_id=service._user_id,
    )
    if reihe is None:
        logger.warning(
            "Nacht-Gewitter: Wetterabruf fuer Trip %s Etappe %s ohne Ergebnis",  # i18n-log
            trip.id, stage.id,
        )
        return False

    ab = max(now_utc, start_utc).replace(minute=0, second=0, microsecond=0)
    stunden = [p for p in reihe.data if ab <= _utc(p.ts) < ende_utc]
    reach_min = _reach_min(service, trip)
    treffer = [p for p in stunden if thunder_ordinal(p.thunder_level) >= reach_min]
    if not treffer:
        return False
    spitze = max(treffer, key=lambda p: thunder_ordinal(p.thunder_level))
    ordinal = thunder_ordinal(spitze.thunder_level)
    beginn = min(_utc(p.ts) for p in treffer)
    letzte = max(_utc(p.ts) for p in treffer)

    change = WeatherChange(
        metric=_THUNDER_FIELD, old_value=0.0, new_value=float(ordinal),
        delta=float(ordinal), threshold=1.0,
        severity=_SEVERITY_BY_ORDINAL.get(ordinal, ChangeSeverity.MINOR),
        direction="increase", segment_id="Ziel", occurred_at=beginn, nacht=True,
    )
    urgency = alert_urgency.urgency_from_changes([change])
    kennung = f"Nacht:{stage.id}"
    fenster_start, fenster_ende = beginn, letzte + timedelta(hours=1)

    gate = check_event_identity_gate(
        user_id=service._user_id, entity_id=trip.id, hazard_class=HAZARD_CLASS_WET,
        segment_ids=[kennung], severity=urgency, now=now_utc,
        window_start=fenster_start, window_end=fenster_ende, source="deviation",
    )
    if not gate.allowed:
        service._protokolliere_unterdrueckung(
            trip, reason=alert_log.REASON_FORECAST_CHANGE, gate_reason=gate.reason,
        )
        return False

    # Sperrzeit (eigener Topf, urgency-bewusst: eine Verschaerfung geht durch)
    # und Tages-Obergrenze wie beim Radar-Gate, OHNE Ruhezeit-Stufe.
    cooldown = (
        trip.alert_cooldown_minutes if trip.alert_cooldown_minutes is not None
        else service._throttle_hours * 60
    )
    sperr_key = f"{trip.id}:{stage.id}"
    last_at, last_urgency = service._throttle_store.last_sent_with_urgency(
        NACHT_SCOPE, sperr_key,
    )
    verschaerft = last_urgency is None or alert_urgency.exceeds(urgency, last_urgency)
    if (
        cooldown and last_at is not None
        and now_utc - last_at < timedelta(minutes=cooldown) and not verschaerft
    ):
        service._protokolliere_unterdrueckung(
            trip, reason=alert_log.REASON_FORECAST_CHANGE,
            gate_reason=alert_log.REASON_COOLDOWN,
        )
        return False
    zone = anchor_tz(trip, now_utc)
    durchbruch = False
    if not alert_daily_limit.is_allowed(
        service._user_id, now_utc, zone, reason="forecast_change",
    ):
        durchbruch = alert_daily_limit.escalation_breaks_through(
            service._user_id, now_utc, zone, urgency,
        )
        if not durchbruch:
            service._protokolliere_unterdrueckung(
                trip, reason=alert_log.REASON_FORECAST_CHANGE,
                gate_reason=alert_log.REASON_DAILY_LIMIT,
            )
            return False

    nacht = replace(
        ziel, start_point=ziel.end_point, start_time=start_utc, end_time=ende_utc,
        duration_hours=(ende_utc - start_utc).total_seconds() / 3600,
        distance_km=0.0, ascent_m=0.0, descent_m=0.0,
    )
    wetter = [SegmentWeatherData(
        segment=nacht, timeseries=reihe,
        aggregated=SegmentWeatherSummary(thunder_level_max=spitze.thunder_level),
        fetched_at=now_utc, provider="openmeteo",
    )]
    ergebnis = service._send_alert(trip, wetter, [change], stage_date=stage.date)
    effective = service._effective_alert_channels(trip, metrics=[change.metric])
    alert_log.append_entry(
        service._user_id, entity_id=trip.id, entity_type="trip", changes_count=1,
        severity=urgency, metrics=alert_log.register_pairs_from_changes([change]),
        reason=alert_log.REASON_FORECAST_CHANGE, effective_channels=effective,
        sent_channels=ergebnis.delivered_channels,
        reachable_channels=ergebnis.attempted_channels,
        below_threshold_channels=service._last_below_threshold_channels,
        blocked_reason_codes=ergebnis.blocked_reason_codes,
        event_at=beginn.isoformat(),
        measurement_point={"segment_id": "Ziel"},
        source=getattr(getattr(reihe, "meta", None), "provider", None),
    )
    if not ergebnis.sent:
        logger.warning(
            "Nacht-Gewitter-Warnung fuer Trip %s Etappe %s nicht zugestellt (%s)",  # i18n-log
            trip.id, stage.id, ergebnis.delivery_outcome,
        )
        return False  # nichts gebucht: der naechste Lauf versucht es erneut

    jetzt = datetime.now(timezone.utc)
    record_event_identity(
        user_id=service._user_id, entity_id=trip.id, hazard_class=HAZARD_CLASS_WET,
        segment_ids=[kennung], severity=urgency, now=jetzt,
        window_start=fenster_start, window_end=fenster_ende, source="deviation",
    )
    service._throttle_store.record(NACHT_SCOPE, sperr_key, jetzt, urgency=urgency)
    alert_daily_limit.increment(
        service._user_id, now_utc, zone, urgency=urgency,
        is_escalation_breakthrough=durchbruch,
    )
    return True
