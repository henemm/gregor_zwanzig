"""Nacht-Gewitter-Warnung je Etappe (Issue #16, ADR-0133).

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
from typing import TYPE_CHECKING, NamedTuple

from app.day_window import display_end_time
from app.models import (
    AlertMetric,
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
from services.weather_change_detection import is_alert_metric_active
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


def _reach_min(trip: "Trip") -> int:
    """Schwelle aus der VORHANDENEN Gewitter-Empfindlichkeit des Trips
    (entspannt/standard ab HIGH, sensibel ab MED); ohne wirksame Stufe (keine,
    „off" oder Gewitter im Reiter Wetter nicht aktiv): standard."""
    dc = trip.display_config
    level = None
    if is_alert_metric_active(AlertMetric.THUNDER_LEVEL, dc):  # False ohne dc
        level = (dc.metric_alert_levels or {}).get(AlertMetric.THUNDER_LEVEL.value)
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


class _Treffer(NamedTuple):
    """Ausgewertete Gewitter-Stunden der Nacht (Spitze, Beginn, Ereignis)."""

    spitze: object
    beginn: datetime
    letzte: datetime
    change: WeatherChange
    urgency: object

    @property
    def fenster_ende(self) -> datetime:
        return self.letzte + timedelta(hours=1)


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
    reihe = _hole_nachtreihe(service, trip, stage, ziel, now_utc)
    if reihe is None:
        return False
    treffer = _werte_aus(service, trip, reihe, now_utc, start_utc, ende_utc)
    if treffer is None:
        return False
    if not _sperren_erlauben(service, trip, stage, treffer, now_utc):
        return False
    zone = anchor_tz(trip, now_utc)
    erlaubt, durchbruch = _tageslimit(service, trip, zone, treffer, now_utc)
    if not erlaubt:
        return False
    ergebnis = _sende_und_protokolliere(
        service, trip, stage, ziel, reihe, treffer, (start_utc, ende_utc), now_utc,
    )
    if not ergebnis.sent:
        logger.warning(
            "Nacht-Gewitter-Warnung fuer Trip %s Etappe %s nicht zugestellt (%s)",  # i18n-log
            trip.id, stage.id, ergebnis.delivery_outcome,
        )
        return False  # nichts gebucht: der naechste Lauf versucht es erneut
    _buche(service, trip, stage, treffer, zone, durchbruch, now_utc)
    return True


def _hole_nachtreihe(service, trip, stage, ziel, now_utc: datetime):
    """Nachtreihe am Etappenziel oder None (mit Warn-Log)."""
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
    return reihe


def _werte_aus(
    service, trip, reihe, now_utc: datetime, start_utc: datetime, ende_utc: datetime,
) -> "_Treffer | None":
    """Gewitter-Stunden ab max(jetzt, Beginn) bis Fensterende; None ohne Treffer."""
    ab = max(now_utc, start_utc).replace(minute=0, second=0, microsecond=0)
    stunden = [p for p in reihe.data if ab <= _utc(p.ts) < ende_utc]
    reach_min = _reach_min(trip)
    treffer = [p for p in stunden if thunder_ordinal(p.thunder_level) >= reach_min]
    if not treffer:
        return None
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
    return _Treffer(spitze, beginn, letzte, change, urgency)


def _sperren_erlauben(service, trip, stage, treffer: _Treffer, now_utc) -> bool:
    """Identitaets-Gate und Sperrzeit (eigener Topf, urgency-bewusst)."""
    urgency = treffer.urgency
    gate = check_event_identity_gate(
        user_id=service._user_id, entity_id=trip.id, hazard_class=HAZARD_CLASS_WET,
        segment_ids=[f"Nacht:{stage.id}"], severity=urgency, now=now_utc,
        window_start=treffer.beginn, window_end=treffer.fenster_ende,
        source="deviation",
    )
    if not gate.allowed:
        service._protokolliere_unterdrueckung(
            trip, reason=alert_log.REASON_FORECAST_CHANGE, gate_reason=gate.reason,
        )
        return False

    # Sperrzeit (eigener Topf, urgency-bewusst: eine Verschaerfung geht durch)
    # und Tages-Obergrenze wie beim Radar-Gate, OHNE Ruhezeit-Stufe.
    cooldown = service._effective_cooldown(trip)
    last_at, last_urgency = service._throttle_store.last_sent_with_urgency(
        NACHT_SCOPE, f"{trip.id}:{stage.id}",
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
    return True


def _tageslimit(service, trip, zone, treffer: _Treffer, now_utc) -> tuple[bool, bool]:
    """Tages-Obergrenze mit Eskalations-Durchbruch: (erlaubt, durchbruch)."""
    if alert_daily_limit.is_allowed(
        service._user_id, now_utc, zone, reason="forecast_change",
    ):
        return True, False
    durchbruch = alert_daily_limit.escalation_breaks_through(
        service._user_id, now_utc, zone, treffer.urgency,
    )
    if not durchbruch:
        service._protokolliere_unterdrueckung(
            trip, reason=alert_log.REASON_FORECAST_CHANGE,
            gate_reason=alert_log.REASON_DAILY_LIMIT,
        )
        return False, False
    return True, True


def _sende_und_protokolliere(
    service, trip, stage, ziel, reihe, treffer: _Treffer, fenster, now_utc,
):
    """Versand ueber die Alarm-Kanaele und Eintrag ins Alarm-Protokoll."""
    start_utc, ende_utc = fenster
    change = treffer.change
    nacht = replace(
        ziel, start_point=ziel.end_point, start_time=start_utc, end_time=ende_utc,
        duration_hours=(ende_utc - start_utc).total_seconds() / 3600,
        distance_km=0.0, ascent_m=0.0, descent_m=0.0,
    )
    wetter = [SegmentWeatherData(
        segment=nacht, timeseries=reihe,
        aggregated=SegmentWeatherSummary(
            thunder_level_max=treffer.spitze.thunder_level,
        ),
        fetched_at=now_utc, provider="openmeteo",
    )]
    ergebnis = service._send_alert(trip, wetter, [change], stage_date=stage.date)
    effective = service._effective_alert_channels(trip, metrics=[change.metric])
    alert_log.append_entry(
        service._user_id, entity_id=trip.id, entity_type="trip", changes_count=1,
        severity=treffer.urgency,
        metrics=alert_log.register_pairs_from_changes([change]),
        reason=alert_log.REASON_FORECAST_CHANGE, effective_channels=effective,
        sent_channels=ergebnis.delivered_channels,
        reachable_channels=ergebnis.attempted_channels,
        below_threshold_channels=service._last_below_threshold_channels,
        blocked_reason_codes=ergebnis.blocked_reason_codes,
        event_at=treffer.beginn.isoformat(),
        measurement_point={"segment_id": "Ziel"},
        source=getattr(getattr(reihe, "meta", None), "provider", None),
    )
    return ergebnis


def _buche(service, trip, stage, treffer: _Treffer, zone, durchbruch, now_utc):
    """Buchung NUR nach Zustellung: Identitaet und Sperrzeit mit echter Uhr,
    Tages-Obergrenze mit ``now_utc``."""
    urgency = treffer.urgency
    jetzt = datetime.now(timezone.utc)
    record_event_identity(
        user_id=service._user_id, entity_id=trip.id, hazard_class=HAZARD_CLASS_WET,
        segment_ids=[f"Nacht:{stage.id}"], severity=urgency, now=jetzt,
        window_start=treffer.beginn, window_end=treffer.fenster_ende,
        source="deviation",
    )
    service._throttle_store.record(
        NACHT_SCOPE, f"{trip.id}:{stage.id}", jetzt, urgency=urgency,
    )
    alert_daily_limit.increment(
        service._user_id, now_utc, zone, urgency=urgency,
        is_escalation_breakthrough=durchbruch,
    )
