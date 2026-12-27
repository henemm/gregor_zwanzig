"""
Trip report scheduler service.

Feature 3.3: Scheduled trip weather reports (Morning 07:00, Evening 18:00).
Generates and sends HTML email reports for active trips.

SPEC: docs/specs/modules/trip_report_scheduler.md v1.0
"""
from __future__ import annotations

import dataclasses
import inspect
import json
import logging
import os
import re
import threading
import time as time_module
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, NamedTuple, Optional, Tuple
from zoneinfo import ZoneInfo

import httpx

from app.ampel import ampel_mit_bezug, bezug_fuer, resolve_ampel
from app.config import Settings, resolve_public_url
from app.loader import LoaderError, get_data_dir, load_all_trips, update_trip
from i18n import Lang, resolve_user_lang, t
from i18n.format import fmt_date_numeric, fmt_weekday
from services import pending_briefings
from services.file_lock import LockTimeout
from services.send_lock import release_send_lock, try_acquire_send_lock
from utils.pii_masking import mask_addr_for_pii_log
from app.models import (
    NormalizedTimeseries,
    SegmentWeatherData,
    SegmentWeatherSummary,
    StabilityResult,
    TripSegment,
    slot_aktiv,
)
from services import alert_daily_limit
from services.alert_briefing_anchor import (
    briefing_target_day_is_current,
    record_briefing_dispatch_failure,
    reset_alert_memory,
    write_anchor_and_reset_memory,
)
from services.alert_check_state import report_unit_failure
from services.briefing_slots import (  # noqa: F401  (Re-Export, #1777)
    NACHHOL_FENSTER_STUNDEN, VERMERK_AUSGAENGE, BriefingSlotStore, fenster_offen,
    tagesminute, viertelstunde)
from services.day_comparison import DayComparison
from services.notification_service import NotificationService, TripReportRequest, abschnitt_id
from services.user_tier import (
    premium_sms_allowed, resolve_restricted_channel_flags, sms_allowed,
)
from utils.geo import haversine_km
from utils.timezone import local_dt, tz_for_coords

if TYPE_CHECKING:
    from app.models import TripReportConfig
    from app.trip import Stage, Trip
    from providers.openmeteo import EnsembleHourStats
    from services.report_config_resolver import ReportRenderOptions

# Issue #766: Inter-Mail-Delay beim Sammelversand, um Rate-Limits (452) zu
# vermeiden. Hinweis: `time` ist hier die datetime.time-Klasse — der echte
# Zeit-Modul wird als `time_module` importiert.
INTER_MAIL_DELAY_SECONDS = 2


class OnDemandErgebnis(NamedTuple):
    """Fix #1795 AC-7: Rückgabetyp von ``send_on_demand_report`` — ein bloßer
    Outcome-String (die frühere ``-> bool``-Annotation war seit #1007 ohnehin
    falsch) reicht dem Aufrufer nicht, WELCHER Ortstag tatsächlich benutzt
    wurde (``_send_trip_report_outcome`` löst ihn intern über
    ``datetime.now(timezone.utc)`` zum Ausführungs-, nicht Empfangszeitpunkt
    auf). Ein NamedTuple ist nicht ``True`` und fällt in einem Normalisierer,
    der noch mit dem alten bool/str rechnet, laut in den else-Zweig — eine
    vergessene Migrationsstelle wird sichtbar rot, nicht still falsch.
    """
    outcome: str
    zieltag: date

# Issue #1113: >75 % fehlende Segmente -> Guard wie Totalausfall (#1012);
# Retry-Budget pro Segment bei transienten Fetch-Fehlern (1s/2s Backoff).
OUTAGE_WITHHOLD_RATIO = 0.75
FETCH_RETRY_ATTEMPTS = 2
FETCH_RETRY_BACKOFF_SECONDS = 1
# #2439: Gesamtfrist der parallelen Segmentschleife (frueher unbegrenzt seriell;
# jeder Einzelabruf hat weiter seine eigenen Provider-Zeitgrenzen).
FETCH_WEATHER_DEADLINE_SECONDS = 600.0

# Adversary Finding F002: nur HTTP 5xx/Timeout/Overloaded gelten als
# transient und rechtfertigen einen Retry — alles andere (z. B. ungültige
# Koordinaten) wird sofort als has_error markiert, kein Sleep.
# Adversary Finding F005: Text-Marker "timeout" matcht nicht den echten
# httpx-Fehlertext ("timed out") — daher zuerst über den Exception-TYP
# pruefen (deckt auch die vom Provider gewrappte Fehlerkette via __cause__
# ab), Text-Marker nur als Fallback fuer nicht-httpx-Fehlerquellen.
_TRANSIENT_FETCH_ERROR_MARKERS = (
    "502", "503", "504", "timeout", "timed out", "overloaded",
)

# Issue #1725: VERMERK_AUSGAENGE/NACHHOL_FENSTER_STUNDEN seit #1777 geteilt in
# `services.briefing_slots` (oben re-exportiert).

# Issue #2422 S3 (AC-6): Ausgang eines per `skip_next` uebersprungenen Slots.
# Bewusst NICHT in VERMERK_AUSGAENGE -- das sind Ausgaenge eines
# Versandversuchs, und hier findet keiner statt. Er schliesst den Slot trotzdem
# ab (`is_recorded*` zaehlt jeden gesetzten Ausgang): sonst kaeme das
# uebersprungene Briefing im naechsten Stundentakt des Nachhol-Fensters doch.
AUSGANG_UEBERSPRUNGEN = "skipped"


def _is_transient_fetch_error(exc: Exception) -> bool:
    status_code = getattr(exc, "status_code", None)
    if status_code is not None:
        return status_code in (502, 503, 504)
    if isinstance(exc, httpx.TimeoutException) or isinstance(
        getattr(exc, "__cause__", None), httpx.TimeoutException
    ):
        return True
    message = str(exc).lower()
    return any(marker in message for marker in _TRANSIENT_FETCH_ERROR_MARKERS)

logger = logging.getLogger("trip_report_scheduler")
# #2439: Laufzeit-Journal der Befehle (Dauer je Befehl und je Phase des Briefing-Baus).
dauer_logger = logging.getLogger("befehl_dauer")


class _Phasenuhr:
    """#2439 (AC-2): Phasenzeiten des Briefing-Baus. `wechsel(name)` beginnt eine
    Phase; die Zeit bis zum naechsten Wechsel gehoert ihr. `rest` wird nicht
    ausgegeben. Ausgabe: eine Zeile je Phase."""

    def __init__(self, trip_id: str) -> None:
        self._trip_id = trip_id
        self._summe: dict[str, float] = {}
        self._name = "rest"
        self._t = time_module.monotonic()

    def wechsel(self, name: str) -> None:
        jetzt = time_module.monotonic()
        self._summe[self._name] = self._summe.get(self._name, 0.0) + (jetzt - self._t)
        self._name, self._t = name, jetzt

    def abschluss(self) -> None:
        self.wechsel("rest")
        for name, sekunden in self._summe.items():
            if name != "rest":
                dauer_logger.info(
                    "phase=%s trip=%s dauer_ms=%d", name, self._trip_id, round(sekunden * 1000),
                )


def _fetch_segment_mit_wiederholung(
    service, segment: TripSegment, user_id: Optional[str], fail_fast: "threading.Event",
    ergaenzen_bis: Optional[datetime] = None,
) -> SegmentWeatherData:
    """Ein Segment mit Retry/Backoff (#1113); liefert bei Misserfolg ein
    has_error-Objekt statt zu werfen. ``ergaenzen_bis``: #3904, nur gesetzt
    durchgereicht (``fetch_segment_weather``)."""
    bis = {"ergaenzen_bis": ergaenzen_bis} if ergaenzen_bis is not None else {}
    last_error: Exception | None = None
    returned_error_data: SegmentWeatherData | None = None
    attempts = 1 if fail_fast.is_set() else FETCH_RETRY_ATTEMPTS + 1
    for attempt in range(attempts):
        if attempt > 0 and fail_fast.is_set():
            # #1113 Lastschutz: ein anderes Segment ist endgueltig gescheitert
            # ("Provider ist down") -- keine weiteren Versuche mehr.
            break
        try:
            # Bug #288: Skip ensemble per-segment; will be added once via
            # _enrich_ensemble_for_trip() to keep API-Calls at 1/Report.
            data = service.fetch_segment_weather(
                segment, enrich_ensemble=False, user_id=user_id, **bis,
            )
        except Exception as e:
            last_error = e
            returned_error_data = None
            has_more_attempts = attempt < attempts - 1
            if has_more_attempts and _is_transient_fetch_error(e):
                # Issue #1113: kurzer Backoff gegen transiente 503er,
                # bevor der Fehler-Platzhalter erzeugt wird.
                time_module.sleep(FETCH_RETRY_BACKOFF_SECONDS * (attempt + 1))
                continue
            logger.error(
                f"Weather fetch failed for segment {segment.segment_id} "
                f"after {attempt + 1} attempt(s): {e}"
            )
            break
        if data.has_error:
            # Adversary F005-Folgefund: SegmentWeatherService faengt
            # ProviderRequestError bereits intern ab (WEATHER-04) und
            # liefert statt eines Raise ein has_error-Objekt zurueck.
            # Daher muss die Retry-Pruefung auch den Rueckgabewert
            # inspizieren, nicht nur geworfene Exceptions.
            last_error = RuntimeError(data.error_message)
            returned_error_data = data
            has_more_attempts = attempt < attempts - 1
            if has_more_attempts and _is_transient_fetch_error(last_error):
                time_module.sleep(FETCH_RETRY_BACKOFF_SECONDS * (attempt + 1))
                continue
            logger.error(
                f"Weather fetch failed for segment {segment.segment_id} "
                f"after {attempt + 1} attempt(s): {data.error_message}"
            )
            break
        return data
    # Adversary F004: Fail-Fast nur, wenn dieses Segment sein volles
    # Retry-Budget durchlaufen hat UND der letzte Fehler transient war
    # ("Provider ist wirklich down"); gilt fuer Segmente, die danach starten.
    if attempt == attempts - 1 and _is_transient_fetch_error(last_error):
        fail_fast.set()
    if returned_error_data is not None:
        return returned_error_data
    return _fehler_platzhalter(segment, last_error)


def _fehler_platzhalter(segment: TripSegment, fehler: BaseException) -> SegmentWeatherData:
    """WEATHER-04: Error-Placeholder statt auslassen."""
    return SegmentWeatherData(
        segment=segment,
        timeseries=None,
        aggregated=SegmentWeatherSummary(),
        fetched_at=datetime.now(timezone.utc),
        provider="unknown",
        has_error=True,
        error_message=str(fehler),
    )


def _tag_fenster(bereiche) -> list[tuple[datetime, datetime]]:
    """Ein Fenster je Abruf-Bereich (erster Tag, letzter Tag) -- DER Zuschnitt, den
    `thunder_enrichment._fetch_lightning_density` fuer eine Open-Meteo-Reihe bildet,
    die die ganzen Tage enthaelt (auch bei kurzem Segment): von = max(erster Tag
    00:00, volle aktuelle Stunde) - 1 h, bis = letzter Tag 23:00. Je Abruf EIN
    Fenster (nicht je Tag): der Hauptabruf deckelt die Offsets ab `von` selbst."""
    stunde = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    fenster = []
    for d0, d1 in sorted(set(bereiche)):
        von = max(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc), stunde) - timedelta(hours=1)
        bis = datetime(d1.year, d1.month, d1.day, tzinfo=timezone.utc) + timedelta(hours=23)
        if bis > von:
            fenster.append((von, bis))
    return fenster


def thunder_prewarm_windows(segments) -> list[tuple[datetime, datetime]]:
    """#2439 (AC-7): DWD-Fenster der Segmente mit DEMSELBEN Zuschnitt wie der
    spaetere Hauptabruf (Open-Meteo-Datum = Datum von Start und Ende des Segments)."""
    return _tag_fenster({(s.start_time.date(), s.end_time.date()) for s in segments})

# Issue #2220 (C5-58): die vier heute bekannten `restrict_to_channel`-Namen —
# ausschliesslich fuer den Namens-Guard in `_resolve_channel_flags`, kein
# Kanal-Enum (Spec: Cross-Cutting-Refactoring waere unverhaeltnismaessig).
_BEKANNTE_KANAELE = {"email", "sms", "premium_sms", "telegram"}


def _slot_zeit(trip: "Trip", report_type: str) -> time:
    """Konfigurierte Orts-Uhrzeit eines Slots — EINE Fassung fuer den
    Sammellauf, das Faelligkeits-Praedikat (#1594) und die Anzeige.

    Issue #2795: inklusive Minute (Viertelstunden-Raster, 06:45 bleibt 06:45)."""
    rc = trip.report_config
    zeit = None
    if rc is not None:
        zeit = rc.morning_time if report_type == "morning" else rc.evening_time
    if zeit is not None:
        return viertelstunde(time(zeit.hour, zeit.minute))  # #2795 F006: wie Go
    return time(7, 0) if report_type == "morning" else time(18, 0)


def _slot_stunde(trip: "Trip", report_type: str) -> int:
    """Konfigurierte Ortsstunde eines Slots (Nachliefer-Marker ``slot_hour``)."""
    return _slot_zeit(trip, report_type).hour


def trip_briefing_due_at(
    trip: "Trip", moment: datetime, *, user_id: str,
) -> bool:
    """Ist fuer diesen Trip zum Zeitpunkt ``moment`` ein geplantes Briefing
    faellig? — das REINE Faelligkeits-Praedikat (Issue #1594).

    Beantwortet dieselbe Frage wie :meth:`TripReportSchedulerService._collect_due_trips`
    (Aktiv-Filter + Faelligkeits-Fenster + Vermerk), aber SEITENEFFEKTFREI und
    fuer EINEN Trip: kein `save_trip()`, kein Versand, keine Reservierung.

    🔴 Ohne ``skip_next``-Verbrauch (``_skip_next_verbrauchen``, Read-Modify-
    Write MIT ``save_trip()``): wuerde die Vorlauf-Sperre ihn mitbenutzen,
    verbrauchte sie den Wunsch im 15-Minuten-Alarmtakt, bevor der
    Briefing-Scheduler ihn je saehe — das Briefing kaeme trotzdem. Fuer die
    Faelligkeit ist der Unterschied folgenlos: ein uebersprungenes Briefing
    bleibt ein geplantes Briefing.

    Alle uebrigen Aktiv-Filter sind zwingend enthalten (AC-8): Etappe am
    Zieltag, ``paused_at``, ``slot_aktiv`` (Issue #2422 S3: Gesamtschalter
    UND Einzel-Slot-Schalter), ``paused_until``. Fehlt
    einer, schwiege der Alarm fuer einen Trip OHNE geplantes Briefing — ohne
    Ersatz, also verschluckt statt ersetzt (Fehlerklasse #1555/#1584).

    Args:
        trip: der Trip.
        moment: Zeitpunkt (UTC), gegen den geprueft wird — die Vorlauf-Sperre
            wertet dasselbe Praedikat auch gegen spaetere Zeitpunkte aus.
        user_id: echte Nutzer-Kennung (Mandantentrennung, nie ``"default"``) —
            traegt den Vermerk-Speicher.
    """
    from services.trip_day import trip_local_now

    if trip_pausiert(trip, moment):
        return False
    vor_ort = trip_local_now(trip, moment)
    store = BriefingSlotStore(user_id)
    return any(
        _slot_faellig_vor_ort(trip, report_type, vor_ort, store)
        for report_type in ("morning", "evening")
    )


def trip_pausiert(trip: "Trip", moment: datetime) -> bool:
    """Pause-Teil des Aktiv-Filters (#1969 AC-11): ``paused_at`` gesetzt oder
    ``paused_until`` liegt nach ``moment``. EINE Fassung fuer Sammellauf,
    Faelligkeits-Praedikat und Anzeige „Naechstes Briefing"."""
    if trip.paused_at is not None:
        return True
    rc = trip.report_config
    if rc is not None and rc.paused_until is not None:
        pu = rc.paused_until
        if pu.tzinfo is None:
            pu = pu.replace(tzinfo=timezone.utc)
        if moment < pu:
            return True
    return False


def trip_slot_aktiv_am_ortstag(trip: "Trip", report_type: str, ortstag: date) -> bool:
    """Slot-Teil des Aktiv-Filters (#1969 AC-11): Slot eingeschaltet
    (Issue #2422 S3: Gesamtschalter UND Einzel-Slot) und Etappe am Zieltag
    (morning = Ortstag, evening = Ortstag+1)."""
    if not slot_aktiv(trip.report_config, report_type):
        return False
    zieltag = ortstag if report_type == "morning" else ortstag + timedelta(days=1)
    return trip.get_stage_for_date(zieltag) is not None


def nachhol_fenster_offen(trip: "Trip", report_type: str, vor_ort: datetime) -> bool:
    """Faelligkeits-Fenster (Issue #1725): ``slot <= ortszeit < slot +
    NACHHOL_FENSTER_STUNDEN`` — EINE Fassung fuer Sammellauf und Praedikat.
    Issue #2795: verglichen wird in Minuten, nicht nur die Stunde."""
    return fenster_offen(tagesminute(_slot_zeit(trip, report_type)), tagesminute(vor_ort))


def _slot_faellig_vor_ort(
    trip: "Trip", report_type: str, vor_ort: datetime, store: BriefingSlotStore,
) -> bool:
    """Ein Slot, bereits aufgeloeste Ortszeit, Pause schon geprueft."""
    if not trip_slot_aktiv_am_ortstag(trip, report_type, vor_ort.date()):
        return False
    if not nachhol_fenster_offen(trip, report_type, vor_ort):
        return False
    # Der Vermerk beendet das Nachhol-Fenster, sobald das Briefing raus
    # ist — sonst schwiege der Alarm bis zu drei Stunden nach einem
    # bereits zugestellten Briefing. Nach einem GESCHEITERTEN Versand
    # traegt er nicht (reserve-then-release, `:565-571`); dort endet die
    # Sperre ueber den Briefing-Anker (`check_briefing_imminent`, R6).
    # Issue #1897: `is_recorded` heisst ABGESCHLOSSEN. Ein Vermerk ohne
    # Ausgang (hart beendeter Prozess) beendet das Fenster NICHT mehr --
    # solange nichts rausging, muss die Alarm-Sperre halten, unabhaengig
    # vom Alter des Vermerks.
    return not store.is_recorded(
        trip.id, report_type, vor_ort.date(), zone=vor_ort.tzinfo,
    )


def trip_slot_due(
    trip: "Trip", report_type: str, moment: datetime, *, store: BriefingSlotStore,
) -> bool:
    """Das freie Faelligkeits-Praedikat JE SLOT (#1969 AC-11) — dieselbe Regel
    wie :func:`trip_briefing_due_at` (das ist ``any`` ueber beide Slots), aber
    mit Antwort, WELCHER Slot faellig ist. Seiteneffektfrei."""
    from services.trip_day import trip_local_now

    if trip_pausiert(trip, moment):
        return False
    return _slot_faellig_vor_ort(trip, report_type, trip_local_now(trip, moment), store)


def _trend_note(
    thunder: str, precip_mm: float, wind_kmh: int, *, lang: Lang = "de",
) -> str | None:
    """Returns a hint text when conditions are notable, else None (in ``lang``)."""
    from app.thunder_scale import thunder_low_statement_sentence
    # Grenzen im Katalog (#4043, geteilte Verarbeitung ADR-0127)
    from output.metric_format import trend_notiz_spuerbar

    notes = []
    if thunder == "LOW":
        # Issue #2176: "leicht" ist keine Ereignisbehauptung mehr. Die
        # Trend-Notiz kennt an dieser Stelle keine Traegerliste -- unbekannte
        # Herkunft ist KEINE reine Luftmasse (Spec AC-4), der Baustein
        # entscheidet das selbst.
        notes.append(thunder_low_statement_sentence("kurz", None, lang=lang))
    elif thunder != "NONE":
        notes.append(t("versand.scheduler.trend_gewitter", lang))
    if trend_notiz_spuerbar("precipitation", precip_mm):
        notes.append(t("versand.scheduler.trend_regen", lang, mm=f"{precip_mm:.0f}"))
    if trend_notiz_spuerbar("wind", wind_kmh):
        notes.append(t("versand.scheduler.trend_boeen", lang, kmh=wind_kmh))
    return " · ".join(notes) if notes else None


def _ausblick_zeilen(report_config, display_config, report_type: str):
    """#3122: ``view.outlook`` des Trips (``None`` ohne Anzeige-Konfiguration:
    Renderer-Vorgabe wie bisher)."""
    if display_config is None:
        return None
    from services.report_config_resolver import resolve_trip_view

    return resolve_trip_view(report_config, display_config, report_type).outlook


def _gewitter_ausgefallen(sw) -> bool:
    """Issue #3888: traegt die Reihe die Ausfall-Markierung aus #3879? Seit
    #3909 auch, wenn nur einzelne Punkte ``thunder_gap`` tragen (Teilausfall)."""
    reihe = getattr(sw, "timeseries", None)
    meta = getattr(reihe, "meta", None)
    return bool(getattr(meta, "thunder_unavailable", False)) or any(
        getattr(dp, "thunder_gap", False) for dp in getattr(reihe, "data", None) or ())


def _nur_etappentag(points: list, seg_weather: list, tz) -> list:
    """#3918: nur Punkte des Ortskalendertags der Etappe (Ortsdatum des Beginns
    des ersten Segments in ``tz``). Der Abruf laeuft tageweise in UTC und reicht
    westlich von UTC in Ortsvor- und Ortsfolgetag; der Ausblick kennt je Punkt
    nur die Ortsstunde. Ohne Segment-Startzeit ungefiltert (fail-soft)."""
    beginn = getattr(getattr(seg_weather[0], "segment", None), "start_time", None) \
        if seg_weather else None
    if beginn is None:
        return points
    tag = local_dt(beginn, tz).date()
    return [dp for dp in points if local_dt(dp.ts, tz).date() == tag]


def trend_zeile(
    stage_trip, agg, seg_weather: list, weekday: str, tz, *,
    report_type: str, lang: Lang = "de", bezug_m: Optional[float] = None,
) -> dict:
    """Eine Ausblick-Zeile, wie ``_build_trend`` sie baut (#3047 F007: aus
    ``_build_trend`` herausgeloest, ohne Verhaltensaenderung, damit der
    Pruefkatalog genau diesen Aufruf faehrt statt ihn nachzubauen).

    ``agg``: Tagesaggregat der Etappe; ``seg_weather``: deren Wetterdaten;
    ``tz``: Zeitzone (Pflicht, der Aufrufer loest sie auf).
    ``date``/``name``/``note`` setzt der Aufrufer.
    ``bezug_m``: hoechste Stelle der Etappe (#2799 S7b2e); ``None`` = ohne
    Bezug, Nullgrad-/Schneefallgrenze bleiben absolut und neutral.
    """
    # Epic #1301 B4: Zeilenbau in geteilten Baustein extrahiert
    # (build_outlook_row, Trip/Compare-Teilungs-Invariante).
    from output.renderers.email.outlook import build_outlook_row
    # Issue #1653: konfiguriertes Tagesfenster durchreichen, damit die
    # Gewitter-Zelle des Ausblicks Tag und Nacht am selben Fenster trennt
    # wie die Gewitter-Vorschau (#1651).
    from app.day_window import resolve_configured_window

    _flat_points = _nur_etappentag([
        dp for sw in seg_weather if sw.timeseries is not None
        for dp in sw.timeseries.data
    ], seg_weather, tz)
    dc = getattr(stage_trip, "display_config", None)
    _rc = getattr(stage_trip, "report_config", None)
    _win_start, _win_end = resolve_configured_window(
        getattr(_rc, "day_window_start_hour", None),
        getattr(_rc, "day_window_end_hour", None),
    )
    return build_outlook_row(
        agg, _flat_points, weekday, tz,
        # Issue #2792 S1c-4b (Spec v1.5 Punkt 3): je stage_trip dessen
        # Ampel; `sms_threshold` wirkt nicht mehr (E1).
        # #2799 S7b2e: Bezug je Etappe fuer die relativen Metriken.
        ampel=ampel_mit_bezug(resolve_ampel(stage_trip), bezug_m),
        # #3122: die Ausblick-Zeilen des View-Models (Auswahl, Folge, Roh/
        # Einfach) statt der rohen Konfiguration; ``()`` = Block entfaellt.
        outlook_rows=_ausblick_zeilen(_rc, dc, report_type), report_type=report_type,
        # Issue #2792 S1c-4a: Trip-Zweig ausdruecklich, auch ohne dc.
        context="route",
        day_window_start_hour=_win_start,
        day_window_end_hour=_win_end,
        # #1848 A1 (AC-1/AC-2/AC-3): Gehzeit-Fenster statt Etappenaggregat
        # fuer Temperatur/gefuehlte Temperatur. Die Ableitung passiert
        # INNERHALB von build_outlook_row -- der Zeitplaner darf dieses
        # Renderer-Modul nicht selbst importieren
        # (test_scheduler_has_no_output_imports).
        segments=seg_weather,
        # Issue #2750: Ausblick-Zellen (Wortskalen) in Nutzersprache.
        lang=lang,
    )


def _ortsmitternacht(segments: list) -> Optional[datetime]:
    """#3904: Ende des Ortstags der Ankunft (Zone am Ziel des letzten Segments)."""
    if not segments:
        return None
    letztes = segments[-1]
    tz = tz_for_coords(letztes.end_point.lat, letztes.end_point.lon)
    tag = local_dt(letztes.end_time, tz).date() + timedelta(days=1)
    return datetime.combine(tag, time(0), tzinfo=tz)


def _night_thunder_hours(night_weather, fc_date: date, to_local):
    """``night_weather`` -> ``(Ortszeit-Stunde, ThunderLevel)`` fuer EINEN Tag.

    Issue #1651: die Nacht-Zeitreihe (Ankunft heute -> 06:00 morgen) ist fuer
    die Stunden, die sie abdeckt, die massgebliche Quelle des Nacht-Zusatzes
    -- dieselbe, aus der auch die „Nacht am Ziel"-Tabelle derselben Mail
    entsteht. ``None`` (keine Reihe, keine Punkte am Zieltag) heisst: keine
    Gegenquelle, es gilt allein die eigene Etappen-Reihe.
    """
    data = getattr(night_weather, "data", None)
    if not data:
        return None
    # Issue #2205: drittes Element = Hagel-Kennzeichen DERSELBEN Stunde.
    hours = [
        (to_local(dp.ts).hour, dp.thunder_level, getattr(dp, "hail_flag", None))
        for dp in data
        if dp.thunder_level is not None and to_local(dp.ts).date() == fc_date
    ]
    return hours or None


def _parse_hhmm(value: str) -> Optional[time]:
    """Parse 'HH:MM' to a time; returns None on malformed input.

    Issue #296 — used to consume persisted Naismith arrival_calculated values.
    """
    try:
        return time.fromisoformat(value)
    except (ValueError, TypeError):
        return None


#: Issue #2587: Laden/atomares Schreiben stehen im geteilten Modul
#: `services.pending_briefings` (ADR-0097). Die alten Namen bleiben aus
#: diesem Modul importierbar (Bestandstests, State-Datei unten).
_load_pending_entries = pending_briefings.load_pending_entries
_write_pending_data = pending_briefings.write_pending_data


def _trip_marker(trip_id) -> "pending_briefings.Match":
    """Issue #2587: Trip-Vermerk dieses Trips -- Ortsvergleich-Vermerke
    (``kind == "vergleich"``, kein ``trip_id``) werden nie getroffen."""
    return lambda e: pending_briefings.is_trip_entry(e) and e.get("trip_id") == trip_id


@dataclasses.dataclass
class CorruptTripObservability:
    """Ergebnis eines Beobachtbarkeits-Laufs (Issue #1262 AC-4)."""

    skipped_count: int
    corrupt_files: List[str]
    newly_notified: List[str]


#: MQ-Betreff je Art einer kaputten Briefing-Datei (Fix #2286 AC-6).
_CORRUPT_SUBJECT_BY_KIND = {
    "trip": "Kaputter Trip",
    "vergleich": "Kaputter Vergleich",
    "unbekannt": "Kaputte Briefing-Datei",
}

#: Rohtext-Heuristik fuer unparsbare Dateien (Fix #2286): nur ein explizites
#: ``"kind": "vergleich"`` gilt als Vergleich, sonst ehrlich "unbekannt".
_RAW_KIND_VERGLEICH = re.compile(r'"kind"\s*:\s*"vergleich"')


def _mq_notify_infra(filename: str, detail: str, kind: str = "trip") -> None:
    """Produktions-``notify``: sendet genau EINE MQ-Meldung (Prioritaet
    ``high``) an Instanz ``infra`` ueber den etablierten claude-mq-Helper
    (``src.lib.mq_notify.send_mq``, gleiches Ziel wie
    ``/home/hem/claude-mq/send.sh``, aber ohne Subprozess-Aufruf).

    Ist im AC-4-Test durch einen aufrufsprotokollierenden Spy ersetzt (Seam)
    — hier keine Geschaeftslogik-Mocks. Fail-soft bereits in ``send_mq``
    eingebaut: ohne ``CLAUDE_MQ_SECRET`` (z.B. lokale Testlaeufe) wird
    still uebersprungen, ein Versandfehler wird nur geloggt — der Zaehler
    bleibt in jedem Fall sichtbar (kein Crash des Scheduler-Laufs).

    Fix #2286 (AC-6): der Betreff richtet sich nach der Art der Datei
    (``trip``/``vergleich``/``unbekannt``)."""
    from lib.mq_notify import send_mq

    prefix = _CORRUPT_SUBJECT_BY_KIND.get(kind, _CORRUPT_SUBJECT_BY_KIND["unbekannt"])
    subject = f"{prefix} beim Laden uebersprungen: {filename}"
    send_mq("gregor", "infra", "high", subject, detail)


def _notify_accepts_kind(notify: callable) -> bool:
    """True, wenn der Callback die Art als ``kind`` annimmt. Aeltere
    Callbacks mit Vertrag ``notify(filename, detail)`` (Issue #1262) bleiben
    gueltig und werden ohne Art aufgerufen."""
    try:
        params = inspect.signature(notify).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(
        p.name == "kind" or p.kind is inspect.Parameter.VAR_KEYWORD for p in params
    )


def _classify_corrupt_briefing(path: Path) -> Optional[Tuple[str, str]]:
    """Prueft eine Datei in ``briefings/`` (Fix #2286 AC-6). Liefert
    ``(art, detail)`` fuer eine kaputte Datei, sonst ``None``.

    - unparsbar: Rohtext-Heuristik -> ``vergleich`` oder ``unbekannt``
    - parsbares Vergleichs-Preset: Strukturpruefung per
      ``compare_preset_from_dict`` (wie der Lader) -> ``vergleich``
    - alles andere ueber den echten Trip-Lader ``load_trip`` -> ``trip``
    """
    from app.loader import _migrate_preset_display_config, compare_preset_from_dict, load_trip

    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 — unlesbar zaehlt
        return "unbekannt", str(exc)
    try:
        raw = json.loads(text)
    except Exception as exc:  # noqa: BLE001 — unparsbar zaehlt
        return ("vergleich" if _RAW_KIND_VERGLEICH.search(text) else "unbekannt"), str(exc)
    if isinstance(raw, dict) and raw.get("kind") == "vergleich":
        try:
            data = raw
            if "display_config" in data:
                data = {**data, "display_config": _migrate_preset_display_config(data["display_config"])}
            compare_preset_from_dict(data)
        except Exception as exc:  # noqa: BLE001 — jede Strukturursache zaehlt
            return "vergleich", str(exc)
        return None
    try:
        load_trip(raw)
    except Exception as exc:  # noqa: BLE001 — jede Ladefehlerursache zaehlt
        return "trip", str(exc)
    return None


def record_corrupt_trip_observability(
    user_id: str,
    notify: Optional[callable] = None,
) -> CorruptTripObservability:
    """Issue #1262 AC-4: macht beim Laden uebersprungene/kaputte Trips sichtbar.

    Scannt ``get_briefings_dir(user_id)``, versucht jede Datei ueber den echten
    Loader-Pfad (``load_trip``) zu laden und zaehlt die nicht ladbaren. Fuer
    jede NEU entdeckte kaputte Datei wird ``notify(filename, detail)`` genau
    EINMAL aufgerufen (Dedup-Schluessel = Dateiname, persistent ueber Laeufe).
    Der Dedup-Zustand und der letzte Zaehler landen als Diagnostics-Datei unter
    ``get_data_dir(user_id)/diagnostics`` (Status-Sichtbarkeit).

    Fix #2286 (AC-6): klassifiziert jede kaputte Datei als ``trip``,
    ``vergleich`` oder ``unbekannt`` (inkl. strukturell kaputter
    Vergleichs-Presets), schreibt zusaetzlich ``by_kind`` und reicht die Art
    als ``kind`` an Callbacks durch, die sie annehmen (MQ-Betreff je Art).
    """
    from app.loader import get_briefings_dir, get_data_dir

    briefings_dir = get_briefings_dir(user_id)
    corrupt: List[Tuple[str, str, str]] = []
    if briefings_dir.exists():
        for path in sorted(briefings_dir.glob("*.json")):
            befund = _classify_corrupt_briefing(path)
            if befund is not None:
                kind, detail = befund
                corrupt.append((path.name, detail, kind))

    diag_dir = get_data_dir(user_id) / "diagnostics"
    state_path = diag_dir / "corrupt_trips.json"
    previous: dict = {}
    if state_path.exists():
        try:
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            previous = loaded if isinstance(loaded, dict) else {}
        except (json.JSONDecodeError, OSError):
            previous = {}
    already: set[str] = set(previous.get("notified", []) or [])

    with_kind = notify is not None and _notify_accepts_kind(notify)
    newly: List[str] = []
    for filename, detail, kind in corrupt:
        if filename in already:
            continue
        already.add(filename)
        newly.append(filename)
        if notify is not None:
            if with_kind:
                notify(filename, detail, kind=kind)
            else:
                notify(filename, detail)

    by_kind = {"trip": 0, "vergleich": 0, "unbekannt": 0}
    for _, _, kind in corrupt:
        by_kind[kind] += 1

    diag_dir.mkdir(parents=True, exist_ok=True)
    # Adversary F001: atomarer Schreib (tmp + os.replace) statt write_text —
    # ein Absturz mitten im Schreiben (Restart/Deploy/OOM) darf das
    # Dedup-Gedaechtnis nicht zerstoeren, sonst meldet der naechste Tick ALLE
    # zuvor gemeldeten kaputten Trips erneut per MQ.
    # Fix #2286: Read-Modify-Write mit Merge -- unbekannte Felder bleiben.
    _write_pending_data(state_path, {
        **previous,
        "notified": sorted(already),
        "last_skipped_count": len(corrupt),
        "last_run": datetime.now(timezone.utc).isoformat(),
        "by_kind": by_kind,
    })

    return CorruptTripObservability(
        skipped_count=len(corrupt),
        corrupt_files=[name for name, _, _ in corrupt],
        newly_notified=newly,
    )


# Issue #1756/#2124: Lock-Logik liegt im geteilten Modul services.send_lock
# (auch vom Compare-Versand genutzt); diese Namen bleiben als duenne Huellen.
def _try_acquire_send_lock(user_id: str, trip_id: str, report_type: str) -> bool:
    return try_acquire_send_lock(user_id, trip_id, report_type)


def _release_send_lock(user_id: str, trip_id: str, report_type: str) -> None:
    release_send_lock(user_id, trip_id, report_type)


def _briefing_queries(sink: list, sw) -> list:
    """Issue #1441 S2: Pro-Quelle-Ergebnis eines Briefing-Abrufs als
    `AllClearQuery` (Ort = gerundete Koordinate, wie im Alarm-Pfad)."""
    from services.official_alert_allclear import AllClearQuery, scope_token

    return [
        AllClearQuery(
            scope=scope_token(q.lat, q.lon), scope_ids=(str(sw.segment.segment_id),),
            window_start=q.window_start, window_end=q.window_end, sources=q.sources,
            shown=tuple(sw.official_alerts or ()),
        )
        for q in sink
    ]


class TripReportSchedulerService:
    """
    Service for scheduled trip weather reports.

    Generates and sends trip weather reports (HTML email)
    for all active trips at scheduled times.

    Example:
        >>> service = TripReportSchedulerService()
        >>> service = TripReportSchedulerService(user_id="u1")
        >>> sent, failed = service.send_due_reports(datetime.now(timezone.utc))
    """

    # Issue #2217: Trips, deren Faelligkeits-/Filterpruefung im letzten
    # Sammellauf mit einer Ausnahme scheiterte (-> `failed` der Antwort).
    collect_failed: int = 0
    # Issue #2672: nur Platzhalter fuer per ``__new__`` gebaute Instanzen
    # (Bestandstests); ``__init__`` setzt die Sprache JE NUTZER.
    _lang: Lang = "de"

    def __init__(self, settings: Optional[Settings] = None, *, user_id: str) -> None:
        """
        Initialize the service.

        Args:
            settings: App settings (default: load from config)
            user_id: User identifier for data scoping
        """
        self._settings = settings if settings else Settings().with_user_profile(user_id)
        # Issue #2672: Sprache EINMAL je Nutzer (Dienstobjekt) lesen und an
        # Versand und eigene Hinweise durchreichen -- kein Modulzustand.
        self._lang: Lang = resolve_user_lang(user_id)
        self._notification_service = NotificationService(
            self._settings, user_id, lang=self._lang,
        )
        self._user_id = user_id
        # Issue #2036 CI-Nachschlag (PR #2058): Objekt-Attribut statt
        # durchgereichtem Keyword-Parameter an _build_stage_trend /
        # _collect_future_stage_weather -- diese Methoden werden von
        # mehreren netzfreien Tests komplett ueberschrieben (Test-Doubles),
        # ein neuer Keyword-Parameter dort ist fuer sie ein Signaturbruch.
        # PreviewService._build_report schaltet dieses Attribut direkt nach
        # dem Konstruieren auf False -- eine Vorschau darf den Trip-Bestand
        # nicht als Seiteneffekt veraendern (AC-7 Nebenpfad).
        self.persist_backfill: bool = True
        # Issue #1405 S4b (B21): gescheiterte Begleit-Hinweise (Telegram
        # "unvollstaendig", Service-Fehlermail) bei zugestelltem Briefing.
        # `notice_failed` zaehlt im Lauf (Reset in `_collect_due_trips`),
        # `last_notice_failed` erhaelt die aufrufende Instanz nach
        # `send_due_reports` (Router -> notice_failed, status "partial").
        self.notice_failed = 0
        self.last_notice_failed = 0

    @classmethod
    def nur_ableitung(cls, lang: Lang) -> "TripReportSchedulerService":
        """Instanz nur fuer die netzfreie Gewitter-Ableitung
        (``gewitter_aus_trend``) ohne Nutzerbezug: keine Settings, kein
        Versanddienst, Sprache vom Aufrufer (#3373, Karte "Was steht wo").
        Versand-Methoden scheitern laut (``_settings`` fehlt)."""
        obj = cls.__new__(cls)
        obj._lang = lang
        return obj

    def send_due_reports(self, now_utc: datetime) -> Tuple[int, int]:
        """
        Send reports for trips whose configured time matches their LOCAL hour.

        Called hourly by the scheduler. Checks both morning and evening
        times per trip against the hour in that trip's own timezone.

        Issue #1724: hiess bis dahin `send_reports_for_hour(current_hour)` und
        bekam eine in `Europe/Vienna` vorberechnete Stunde. Der Name war Teil
        des Fehlers -- "die Stunde" gibt es nicht, es gibt nur die Stunde
        EINER Zone. Uebergeben wird jetzt der Zeitpunkt; die Stunde entsteht je
        Trip (ADR-0051 Regel 2).

        Issue #766: Sammelt alle fälligen Mails, sendet sie mit 2s Pause
        zwischen aufeinanderfolgenden Versendungen (Rate-Limit-Schutz) und
        liefert ein (sent, failed)-Tuple zurück, damit der Status-Endpoint
        Teilfehler sichtbar machen kann.

        Issue #1207: Thin-Wrapper -- delegiert an den geteilten
        Versand-Orchestrator (`run_briefing_dispatch`), der das Skelett
        (Settings, Fälligkeits-/Delay-/Tally-Schleife) mit dem
        Compare-Versandweg teilt. Verhalten unverändert (AC-3).

        Adversary Fix-Loop F002: reicht das bereits von dieser Instanz
        gehaltene `self._settings` durch (statt es im Orchestrator neu laden
        zu lassen) -- ein per Konstruktor injiziertes Settings-Objekt wird
        so nicht mehr stillschweigend verworfen.

        Args:
            now_utc: Zeitpunkt des Laufs (zeitzonenbehaftet, UTC).

        Returns:
            Tuple (sent, failed): Anzahl erfolgreich versendeter und
            fehlgeschlagener Reports.
        """
        # Issue #1262 AC-4: Beobachtbarkeit uebersprungener/kaputter Trips —
        # einmal pro Scheduler-Lauf, fail-soft (darf den Sendelauf nie
        # crashen, auch wenn SMTP nicht konfiguriert ist). Trip-spezifisch
        # (basiert auf load_all_trips/briefings) -- bewusst NICHT im
        # geteilten run_briefing_dispatch, der auch den Compare-Versandweg
        # bedient.
        try:
            record_corrupt_trip_observability(self._user_id, notify=_mq_notify_infra)
        except Exception as e:
            logger.warning("record_corrupt_trip_observability fehlgeschlagen: %s", e)  # i18n-log

        from services.dispatch_orchestrator import run_briefing_dispatch

        self.last_notice_failed = 0  # Issue #1405 S4b: Reset je Lauf
        return run_briefing_dispatch(
            "route", self._user_id, now_utc, settings=self._settings,
            notice_sink=self,
        )

    def _collect_due_trips(self, now_utc: datetime) -> List[Tuple["Trip", str, date]]:
        """Sammelt alle (trip, report_type, ortstag)-Tripel, die JETZT fällig sind.

        Issue #1207: Extrahiert aus dem Sendelauf fuer Delegation durch
        `TripDispatchStrategy.collect_due()` -- Morgen- UND Abend-Fälligkeit
        werden VOR dem Versand gesammelt, damit das Inter-Mail-Delay über
        beide Slots hinweg greift.

        Issue #1724 (ADR-0051 Regel 2): der Parameter ist ein ZEITPUNKT, keine
        vorberechnete Stunde. Eine Stunde traegt immer die Zone dessen, der sie
        ausgerechnet hat -- frueher `Europe/Vienna`, eine Konstante ohne
        fachliche Herleitung. Die Stunde entsteht jetzt je Trip aus DESSEN
        Ortszeit, damit ein auf 07:00 gestelltes Briefing ueberall um 07:00
        Ortszeit ankommt statt um 17:00 (Auckland) oder 22:00 des Vortages
        (PCT).

        Issue #1725: Faelligkeit ist ein FENSTER, keine Stundengleichheit --
        `konfigurierte_stunde <= ortsstunde < konfigurierte_stunde +
        NACHHOL_FENSTER_STUNDEN`, kombiniert mit dem Vermerk-Filter unten.
        Ein Ortstag hat nicht immer 24 Stunden: am Fruehjahrs-Umstellungstag
        fehlt eine Ortsstunde ersatzlos (ein auf 02:00 gestelltes Briefing
        entfiel), am Herbsttag existiert sie zweimal (es ging zweimal raus).
        Das Fenster faengt zusaetzlich den Cron-Tick auf, der an genau diesen
        Tagen weltweit fuer ALLE Nutzer ausfaellt (`cron.New(cron.WithLocation)`
        in `internal/scheduler/scheduler.go`, Verhalten von `robfig/cron/v3`).
        Erst der Vermerk macht das Fenster gefahrlos -- ohne ihn waere `>=`
        stuendlicher Serienversand.

        Drittes Element ist der ORTSTAG DES LAUFS -- zusammen mit
        Trip-Kennung und Slot der Idempotenz-Schluessel. Ausdruecklich NICHT
        `target_date`: das Abend-Briefing berichtet ueber morgen, gehoert aber
        zum heutigen Slot. Ortstag und Ortsstunde entstehen aus EINER
        Zonen-Aufloesung (`trip_local_now`) -- zwei koennen an der Tagesgrenze
        auseinanderfallen (#1697).

        Der Vermerk-Filter sitzt HIER und nicht erst im Versand (Pruefort =
        Wirkort): `_process_pending_markers` raeumt den #1012-Nachliefer-Marker
        weg, sobald der Trip in `due_trip_ids_now` steht -- eine unehrlich
        lange Liste legte den Nachliefermechanismus lautlos still.

        Issue #2422 S3 (AC-6): `skip_next` wird erst NACH Fenster und Vermerk
        verbraucht -- nur ein Slot, der jetzt tatsaechlich ginge, loest den
        Nutzerwunsch ein (bis dahin geschah das in `_get_active_trips` bei
        jedem Sammellauf, unabhaengig von der Faelligkeit) und wird mit
        `AUSGANG_UEBERSPRUNGEN` vermerkt, damit er im Fenster nicht nachkommt.
        """
        from services.trip_day import trip_local_now

        self.collect_failed = 0
        self.notice_failed = 0  # Issue #1405 S4b: Reset je Sammellauf
        store = BriefingSlotStore(self._user_id)
        store.repair_if_corrupt(moment=now_utc)  # #2231: VOR der Schleife
        due: List[Tuple["Trip", str, date]] = []
        for report_type in ("morning", "evening"):
            for trip in self._get_active_trips(report_type, now_utc):
                try:
                    vor_ort = trip_local_now(trip, now_utc)
                    # Issue #1969 (AC-11): dieselbe Fensterregel wie das freie
                    # Praedikat (`trip_slot_due`) und die Anzeige.
                    if not nachhol_fenster_offen(trip, report_type, vor_ort):
                        continue
                    ortstag = vor_ort.date()
                    # Issue #1897: hier zaehlt „wird jetzt ein Versand
                    # stattfinden?" -- ein LEBENDIGER Vermerk (Versand laeuft) haelt
                    # den Trip aus der Liste, ein VERWAISTER bringt ihn zurueck.
                    if store.is_recorded_or_claimed(
                        trip.id, report_type, ortstag, zone=vor_ort.tzinfo,
                        moment=now_utc,
                    ):
                        continue
                    # Issue #2422 S3 (AC-6): erst hier ginge das Briefing wirklich
                    # raus -- nur dieser Slot darf `skip_next` verbrauchen. Der
                    # Vermerk schliesst das Nachhol-Fenster fuer diesen Slot.
                    if self._skip_next_verbrauchen(trip):
                        store.record_outcome(
                            trip.id, report_type, ortstag, AUSGANG_UEBERSPRUNGEN,
                        )
                        continue
                    due.append((trip, report_type, ortstag))
                except Exception:
                    # Issue #2217: ein kaputter Trip reisst den Sammellauf nicht mit;
                    # kein Vermerk, kein skip_next-Verbrauch (Nachhol-Fenster bleibt offen).
                    report_unit_failure("Briefing-Sammellauf (Faelligkeit)", trip.id)
                    self.collect_failed += 1
        return due

    def _dispatch_due_item(
        self, trip: "Trip", report_type: str, local_day: date,
        *, now_utc: datetime,
    ) -> Optional[str]:
        """Versand EINES faelligen Slots, abgesichert durch den Vermerk (#1725).

        Reserve-then-release: der Vermerk entsteht VOR dem Versandversuch und
        wird nur bei `channels_unreachable` oder einer Ausnahme wieder
        zurueckgenommen. Stirbt der Prozess mitten im Versand, bleibt er
        stehen -- nie doppelt, im schlimmsten Fall ein ausgelassener Slot.

        Ausschliesslich `TripDispatchStrategy.dispatch_one` ruft diese Methode.
        Dadurch bleiben die On-Demand-Pfade (Test-Knopf, Inbound-Kommandos,
        Legacy-CLI) vom Vermerk unberuehrt, ohne dass ein zusaetzliches Flag
        noetig waere (AC-12) -- sie rufen `_send_trip_report_outcome` direkt.

        Issue #1897: `now_utc` ist der Lauf-Zeitpunkt und wird an `reserve`
        durchgereicht -- EIN Moment pro Lauf, keine zweite Zeitabfrage. Er
        entscheidet, ob ein Vermerk ohne Ausgang zu einem laufenden Versand
        gehoert (blockiert) oder verwaist ist (wird uebernommen).

        Returns:
            Den Ausgang des Versandversuchs -- oder `None`, wenn gar keiner
            stattfand (Slot bereits vermerkt oder Sperre nicht zu bekommen,
            fail-closed, AC-13). Eine Ausnahme aus dem Versand wird nach dem
            `release` WEITERGEREICHT, nicht geschluckt.
        """
        from services.trip_day import trip_tz

        store = BriefingSlotStore(self._user_id)
        if not store.reserve(
            trip.id, report_type, local_day, zone=trip_tz(trip), moment=now_utc,
        ):
            logger.warning(
                "Slot %s/%s am %s nicht reservierbar -- kein Versandversuch",  # i18n-log
                trip.id, report_type, local_day,
            )
            return None
        try:
            outcome = self._send_trip_report_outcome(trip, report_type)
        except Exception:
            store.release(trip.id, report_type, local_day)
            raise
        if outcome in VERMERK_AUSGAENGE:
            store.record_outcome(trip.id, report_type, local_day, outcome)
        elif outcome == "channels_unreachable":
            store.release(trip.id, report_type, local_day)
        else:
            # #2231: unbekannter Ausgang ⇒ Slot sperren statt freigeben, sonst
            # drohen im Nachholfenster Mehrfachversaende an alle Kanaele.
            logger.error(
                "Unbekannter Versand-Ausgang %r fuer Slot %s/%s am %s -- "
                "Slot gesperrt, kein Nachholversand",
                outcome, trip.id, report_type, local_day,
            )
            store.record_outcome(
                trip.id, report_type, local_day,
                outcome if isinstance(outcome, str) and outcome else "unknown",
            )
            # #2218: unbekannter Ausgang (inkl. None) bleibt vom "kein
            # Versandversuch"-None (oben) unterscheidbar.
            return outcome if isinstance(outcome, str) and outcome else "unknown"
        return outcome

    def _process_pending_markers(
        self, now_utc: datetime, due_trip_ids_now: set,
    ) -> Tuple[int, int]:
        """Issue #1012 (b2): Verarbeitet offene Nachliefer-Marker VOR den
        regulären Slots. Für jeden Marker:
        - Trip regulär JETZT fällig (beliebiger report_type) -> Marker
          verfällt ersatzlos (AC-7), kein Re-Send hier (der reguläre Slot
          übernimmt).
        - Zuvor fehlende Segmente liefern jetzt Daten -> vollständiges
          Briefing mit Hinweis-Präfix nachliefern, Marker entfernen (AC-6).
        - Weiterhin fehlende Daten -> kein Re-Send, attempts += 1 (Lärmschutz).

        Issue #1662: Ein Versandfehler-Marker (`reason == "dispatch_error"`)
        weicht an zwei Stellen ab — er verfällt, sobald sein Zieltag vorbei
        ist, und er überlebt die reguläre Fälligkeit, bis der reguläre Versand
        dieser Stunde tatsächlich gelungen ist. Die Segment-Schnittmenge wird
        für ihn übersprungen (`failed_segment_ids` ist per Definition leer).

        Returns:
            ``(delivered, failed)`` — erfolgreich nachgelieferte Briefings
            (zählen als 'sent') und gescheiterte Nachlieferungen
            (``no_weather``/``channels_unreachable``, Issue #1405 S4b).
            ``no_channels``/``no_stage`` und ein weiter gestörter Wetterdienst
            ohne Versand (Lärmschutz #1012) zählen weder noch.
        """
        path = get_data_dir(self._user_id) / "pending_briefings.json"
        # Issue #2587 (Blocker): nur Trip-Vermerke -- Ortsvergleich-Vermerke in
        # derselben Datei werden weder gelesen noch veraendert noch geloescht.
        entries = pending_briefings.entries_matching(path, pending_briefings.is_trip_entry)
        if not entries:
            return 0, 0

        all_trips = {t.id: t for t in load_all_trips(user_id=self._user_id)}
        delivered = 0
        failed = 0

        for entry in entries:
            trip_id = entry.get("trip_id")
            trip = all_trips.get(trip_id)
            # Issue #1662: Versandfehler-Vermerke gehen einen eigenen Weg —
            # `failed_segment_ids` ist bei ihnen per Definition leer, die
            # Segment-Schnittmenge unten waere also immer leer und zoege den
            # sachlich falschen Schluss "jetzt liegen vollstaendige Daten vor".
            is_dispatch_error = entry.get("reason") == "dispatch_error"

            if trip is None:
                self._remove_pending_marker(trip_id)
                continue

            # Issue #1662 AC-4: Verfall ueber den Zieltag (geteilte, reine
            # Entscheidungsfunktion) — ein Morgen-Briefing von gestern ist
            # heute wertlos und wird nicht mehr zugestellt.
            # Issue #1727 S5b (ADR-0044): der Vergleichstag ist der ORTSTAG
            # DIESER Tour und kommt von hier — `now_utc` liegt als Parameter
            # vor, `trip` steht im Zugriff. Vorher loeste die Funktion still
            # `date.today()` auf: im Mismatch-Fenster verfiel der Vermerk einen
            # Tag zu frueh (Briefing nie nachgeliefert) oder wurde einen Tag zu
            # lange weitergeschleppt.
            from services.trip_day import trip_local_today

            if is_dispatch_error and not briefing_target_day_is_current(
                entry.get("date"), today=trip_local_today(trip, now_utc),
            ):
                self._remove_pending_marker(trip_id)
                continue

            if trip_id in due_trip_ids_now:
                # Issue #1662 AC-5/AC-6 (Punkt 6): Ein Versandfehler-Vermerk
                # verfaellt hier NICHT mehr blind. Der regulaere Versand dieser
                # Stunde ist der "letzte Versuch" — gelingt er, raeumt
                # `_send_trip_report_outcome` den Vermerk weg; scheitert er
                # erneut, schreibt derselbe Fehlerpfad einen frischen. Ein
                # zusaetzlicher Catch-up-Versand hier erzeugte dagegen eine
                # zweite, fast inhaltsgleiche Nachricht wenige Minuten vor dem
                # regulaeren Briefing.
                if not is_dispatch_error:
                    self._remove_pending_marker(trip_id)
                continue

            target_date = date.fromisoformat(entry["date"])
            report_type = entry["report_type"]
            segments = self._convert_trip_to_segments(trip, target_date)
            if not segments:
                self._remove_pending_marker(trip_id)
                continue

            if is_dispatch_error:
                # Issue #1662 AC-3: eigener Text — bei einem Versandfehler
                # waren die Daten nie das Problem, und der Nutzer hat kein
                # "Vorher", das aktualisiert wuerde. Kein Technikjargon.
                # Issue #2587: geteilter Baustein mit dem Ortsvergleich.
                prefix = pending_briefings.dispatch_error_hint(
                    entry.get("slot_hour"), entry.get("slot_minute"), lang=self._lang,
                )
                if pending_briefings.is_mail_only(entry):
                    outcome = self._mail_nachholen(trip, report_type, prefix)
                else:
                    self._remove_pending_marker(trip_id)
                    outcome = self._send_trip_report_outcome(
                        trip, report_type, catchup_prefix=prefix,
                    )
                # Issue #1405 S4b (#8): Einordnung wie `dispatch_one` -- sent
                # zaehlt, no_channels/no_stage sind neutral, der Rest
                # (no_weather, channels_unreachable) ist ein verpasstes Briefing.
                if outcome == "sent":
                    delivered += 1
                elif outcome not in ("no_channels", "no_stage"):
                    failed += 1
                continue

            segment_weather = self._fetch_weather(segments)
            failed_ids_now = {
                str(s.segment.segment_id) for s in segment_weather if s.has_error
            }
            previously_failed = set(entry.get("failed_segment_ids") or [])
            if previously_failed & failed_ids_now:
                # Mindestens ein zuvor fehlendes Segment liefert weiterhin
                # keine Daten -> kein Re-Send, nie zwei identische Briefings.
                self._bump_pending_marker_attempts(trip_id)
                continue

            was_complete_failure = len(previously_failed) >= len(segments)
            if was_complete_failure:
                prefix = t("versand.scheduler.nachgeliefert", self._lang,
                           stunde=pending_briefings.slot_uhrzeit(
                               entry.get("slot_hour"), entry.get("slot_minute")))
            elif failed_ids_now:
                # Adversary Finding F003: ein (neues) Segment schlägt beim
                # Nachliefer-Versuch fehl, obwohl kein zuvor bekanntes
                # Segment mehr betroffen ist — "vollständig" wäre hier
                # widersprüchlich zum gleichzeitig gesetzten
                # partial_outage_hint (siehe _send_trip_report_outcome).
                prefix = t("versand.scheduler.aktualisiert_unvollstaendig", self._lang)
            else:
                prefix = t("versand.scheduler.aktualisiert_vollstaendig", self._lang)
            # Marker zuerst entfernen (RMW) — schlägt die Nachlieferung
            # erneut (teilweise) fehl, schreibt der reguläre Sendepfad
            # selbst einen frischen Marker (siehe _send_trip_report_outcome).
            self._remove_pending_marker(trip_id)
            outcome = self._send_trip_report_outcome(
                trip, report_type, catchup_prefix=prefix,
            )
            if outcome == "sent":
                delivered += 1
            elif outcome not in ("no_channels", "no_stage"):
                failed += 1

        return delivered, failed

    def _mail_nachholen(self, trip: "Trip", report_type: str, prefix: str) -> str:
        """Issue #3260 S2b1: holt NUR die gescheiterte Mail nach (AC-2..AC-7).

        Mail inzwischen aus => Vermerk neutral verwerfen (AC-7). Der Vermerk
        wird erst nach zugestellter Mail entfernt; scheitert sie erneut, bleibt
        er mit erhaltenem ``created_at`` stehen und ``attempts`` waechst (AC-4)
        -- der Verfall ueber den Zieltag begrenzt die Versuche. Die Ausnahme
        wird hier gefangen (Diagnose-Spur schrieb der Sendepfad), damit der
        stuendliche Lauf der uebrigen Trips weiterlaeuft.
        """
        mail_an = self._resolve_channel_flags(trip.report_config, self._user_id)[0]
        if not mail_an:
            self._remove_pending_marker(trip.id)
            return "no_channels"
        try:
            outcome = self._send_trip_report_outcome(
                trip, report_type, catchup_prefix=prefix,
                restrict_to_channel="email", mail_only_catchup=True,
            )
        except Exception as exc:  # noqa: BLE001 -- Vermerk bleibt, s. Docstring
            logger.error("Mail-Nachholen fuer %s gescheitert: %s", trip.id, exc)
            outcome = "channels_unreachable"
        if outcome == "sent":
            self._remove_pending_marker(trip.id)
        else:
            self._bump_pending_marker_attempts(trip.id)
        return outcome

    def _write_pending_marker(
        self,
        trip: "Trip",
        report_type: str,
        target_date: date,
        failed_segment_ids: List[str],
        reason: Optional[str] = None,
        channels: Optional[List[str]] = None,
    ) -> None:
        """Issue #1012 (b2): Schreibt/ersetzt den Nachliefer-Marker eines Trips.

        Read-Modify-Write auf data/users/<uid>/pending_briefings.json —
        ersetzt einen ggf. bestehenden Marker desselben Trips (keine Duplikate).

        `reason` (Issue #1662): `"dispatch_error"` kennzeichnet einen
        Versandfehler-Vermerk (leere `failed_segment_ids`). Ohne Angabe bleibt
        das Feld weg — Bestandsmarker (Wetterfehler) sind unveraendert, es ist
        keine Migration noetig (Go ignoriert unbekannte Felder).
        """
        path = get_data_dir(self._user_id) / "pending_briefings.json"
        slot_hour = (
            self._get_morning_hour(trip) if report_type == "morning"
            else self._get_evening_hour(trip)
        )
        marker = {
            "trip_id": trip.id,
            "report_type": report_type,
            "date": target_date.isoformat(),
            "slot_hour": slot_hour,
            "slot_minute": _slot_zeit(trip, report_type).minute,  # #2795, additiv
            "failed_segment_ids": failed_segment_ids,
            "attempts": 0,
            "created_at": datetime.now(tz=timezone.utc).isoformat(),
        }
        if reason is not None:
            marker["reason"] = reason
        if channels is not None:  # #3260 S2b1, additiv: fehlt = alle Kanaele
            marker["channels"] = list(channels)
        # Issue #2587: RMW ueber das geteilte Modul, nur der Trip-Schluessel.
        pending_briefings.upsert_entry(path, _trip_marker(trip.id), marker)

    def _mark_briefing_undelivered(
        self, trip: "Trip", report_type: str, target_date: date, *, on_demand: bool,
    ) -> None:
        """Issue #1662 AC-1: Vermerkt ein Briefing, das NIEMAND bekommen hat.

        EINE Stelle fuer beide Ausgaenge eines vollstaendig gescheiterten
        Versands, damit sie nicht auseinanderlaufen (dieselbe Erwaegung, aus der
        #1629 den Anker in `_anchor_and_reset` gebuendelt hat): der Versand
        wirft (E-Mail-Pfad) ODER er wirft nicht, aber die Zustellbilanz ist leer
        (SMS-/Telegram-Fehler sind fail-soft). Haenge der Vermerk nur am ersten
        Fall, waere ein Briefing genau dann still verloren, wenn E-Mail gar
        nicht konfiguriert ist (Adversary-Befund F001 — betrifft den geplanten
        Premium-SMS-Weg auf ein Garmin inReach).

        Kein betroffener Wetterabschnitt: bei einem Versandfehler waren die
        Daten nie das Problem. Ad-hoc-Abruf bleibt gegenueber gespeichertem
        Zustand wirkungslos (#1007, AC-7).
        """
        if on_demand:
            return
        self._write_pending_marker(
            trip, report_type, target_date,
            failed_segment_ids=[], reason="dispatch_error",
        )

    def _clear_dispatch_error_marker(self, trip_id: str) -> None:
        """Issue #1662 AC-5: Ein gelungener Versand macht den
        Versandfehler-Vermerk dieses Trips gegenstandslos.

        Entfernt ausschliesslich Versandfehler-Vermerke (RMW) —
        Wetterfehler-Vermerke (#1012) bleiben unberuehrt, sie haengen an einer
        anderen Bedingung (Segment-Schnittmenge).
        """
        path = get_data_dir(self._user_id) / "pending_briefings.json"
        mine = _trip_marker(trip_id)
        pending_briefings.remove_entries(
            path, lambda e: mine(e) and e.get("reason") == pending_briefings.DISPATCH_ERROR,
        )

    def _remove_pending_marker(self, trip_id: str) -> None:
        """Issue #1012 (b2): Entfernt den Nachliefer-Marker eines Trips (RMW).

        Issue #2587: trifft nur Trip-Vermerke (auch bei ``trip_id is None``)."""
        path = get_data_dir(self._user_id) / "pending_briefings.json"
        pending_briefings.remove_entries(path, _trip_marker(trip_id))

    def _bump_pending_marker_attempts(self, trip_id: str) -> None:
        """Issue #1012 (b2, Lärmschutz): attempts += 1, Marker bleibt bestehen."""
        path = get_data_dir(self._user_id) / "pending_briefings.json"
        pending_briefings.bump_attempts(path, _trip_marker(trip_id))

    def _get_morning_hour(self, trip: "Trip") -> int:
        """Get configured morning hour for trip (default: 7).

        Issue #1594: die Regel steht in `_slot_stunde()` — dieselbe Fassung,
        die das Faelligkeits-Praedikat der Vorlauf-Sperre benutzt.
        """
        return _slot_stunde(trip, "morning")

    def _get_evening_hour(self, trip: "Trip") -> int:
        """Get configured evening hour for trip (default: 18). S. oben."""
        return _slot_stunde(trip, "evening")

    def _get_active_trips(self, report_type: str, now_utc: datetime) -> List["Trip"]:
        """
        Get trips that are active for the given report type.

        - morning: Trips with a stage for today
        - evening: Trips with a stage for tomorrow

        Issue #1724: "heute" ist der ORTStag DIESES Trips (ADR-0044), nicht
        das Datum der Serveruhr. Der Zieltag wird deshalb IN der Schleife je
        Trip bestimmt -- vorher stand er davor und galt fuer alle gleich. In
        Auckland lag er dadurch bis zu zwoelf Stunden am Tag daneben, und
        `get_stage_for_date` vergleicht strikt: kein Treffer heisst, der Trip
        wird still uebersprungen.

        Args:
            report_type: "morning" or "evening"
            now_utc: Zeitpunkt des Laufs. Pflichtparameter -- ein Default auf
                die Systemuhr wuerde genau die Umgebungsuhr wieder einfuehren,
                die ADR-0051 Regel 3 verbietet.

        Returns:
            List of active Trip objects
        """
        all_trips = load_all_trips(user_id=self._user_id)

        active = []
        for trip in all_trips:
            try:
                # Issue #1969 (AC-11): Etappe am Zieltag + Slot-Schalter und Pause
                # stehen in den freien Funktionen, die auch trip_briefing_due_at
                # und die Anzeige „Naechstes Briefing" rufen. Ortstag des Laufs
                # wie bisher ueber `_get_target_date` (morning-Zieltag = Ortstag).
                ortstag = self._get_target_date("morning", trip, now_utc)
                if not trip_slot_aktiv_am_ortstag(trip, report_type, ortstag):
                    continue
                # Issue #995: Trip-Detail-Pause-Button (Go-Feld paused_at) unterdrückt
                # den automatischen Versand. NUR hier — NICHT in load_all_trips(),
                # sonst würde der Alert-Dispatch (trip_alert.py) fälschlich mit
                # unterdrückt. Manueller Test-Versand (send_test_report) umgeht diese
                # Funktion ohnehin und bleibt unberührt.
                if trip_pausiert(trip, now_utc):
                    continue
                # Issue #2422 S3 (AC-6): `skip_next` wird NICHT mehr hier verbraucht
                # (das geschah bei jedem Stundenlauf, unabhaengig von der
                # Faelligkeit), sondern erst vom tatsaechlich faelligen Slot, s.
                # `_skip_next_verbrauchen`.
                active.append(trip)
            except Exception:
                # Issue #2217: ein kaputter Trip reisst den Sammellauf nicht mit;
                # kein Vermerk, kein skip_next-Verbrauch (Nachhol-Fenster bleibt offen).
                report_unit_failure("Briefing-Sammellauf (aktive Trips)", trip.id)
                self.collect_failed += 1

        logger.debug(f"Active trips ({report_type}): {[t.id for t in active]}")
        return active

    def _skip_next_verbrauchen(self, trip: "Trip") -> bool:
        """Verbraucht den Nutzerwunsch „naechstes Briefing ueberspringen"
        (Read-Modify-Write) und meldet, ob dieses Briefing entfaellt.

        Issue #2422 S3 (AC-6): nur fuer ein Briefing aufrufen, das JETZT
        tatsaechlich ginge -- sonst verbraucht ein nicht faelliger oder
        abgeschalteter Slot den Wunsch, und das naechste Briefing kommt doch.
        """
        rc = trip.report_config
        if rc is None or rc.skip_next is not True:
            return False
        # #2158: idempotent unter der Sperre -- nur wenn die FRISCHE Datei
        # skip_next noch true traegt, wird es verbraucht (kein Stale-Objekt
        # ueberschreibt Browser-Aenderungen).
        verbraucht: dict = {}

        def _verbrauche(fresh: "Trip") -> "Trip":
            frc = fresh.report_config
            if frc is None or frc.skip_next is not True:
                return fresh
            verbraucht["ja"] = True
            return dataclasses.replace(
                fresh, report_config=dataclasses.replace(frc, skip_next=False),
            )

        try:
            update_trip(self._user_id, trip.id, _verbrauche)
        except (LockTimeout, LoaderError) as e:
            # Ueberspringen-Zusage gilt: Trip in diesem Lauf NICHT senden,
            # der Wunsch bleibt stehen und wird im naechsten Lauf erneut versucht.
            logger.warning(
                "skip_next fuer Trip %s nicht verbrauchbar (%s) -- Trip wird in "  # i18n-log
                "diesem Lauf nicht gesendet", trip.id, e,
            )
            return True
        return bool(verbraucht.get("ja"))

    def _get_target_date(self, report_type: str, trip: "Trip", now_utc: datetime) -> date:
        """
        Get the target date for the report type.

        Issue #1724 (ADR-0044): "heute" ist der Ortstag DIESES Trips. Vorher
        stand hier `date.today()` -- das Datum der Prozess-Zeitzone, auf dem
        Server `Etc/UTC`. Das war der in #1697 ausdruecklich offen gelassene
        Briefing-Pfad.

        Args:
            report_type: "morning" or "evening"
            trip: Trip, dessen Ortszeit den Kalendertag bestimmt
            now_utc: Zeitpunkt des Laufs (Pflichtparameter, s.
                `_get_active_trips`)

        Returns:
            date object (Ortstag fuer morning, Ortstag+1 fuer evening)
        """
        from services.trip_day import trip_local_today

        today = trip_local_today(trip, now_utc)
        if report_type == "morning":
            return today
        else:  # evening
            return today + timedelta(days=1)

    def _compute_stage_stats(self, stage) -> dict:
        """Compute aggregate stats for a stage from its waypoints."""
        wps = stage.waypoints
        if len(wps) < 2:
            return {}

        total_dist = 0.0
        total_ascent = 0.0
        total_descent = 0.0
        max_elev = max(wp.elevation_m for wp in wps)

        for i in range(len(wps) - 1):
            total_dist += haversine_km(
                wps[i].lat, wps[i].lon, wps[i + 1].lat, wps[i + 1].lon,
            )
            diff = wps[i + 1].elevation_m - wps[i].elevation_m
            if diff > 0:
                total_ascent += diff
            else:
                total_descent += abs(diff)

        return {
            "distance_km": round(total_dist, 1),
            "ascent_m": round(total_ascent),
            "descent_m": round(total_descent),
            "max_elevation_m": max_elev,
        }

    def select_test_stage(
        self, trip: "Trip", report_type: str, now_utc: datetime,
    ) -> Optional["Stage"]:
        """Pick the stage to use for a TEST briefing when no stage matches today/tomorrow.

        Issue #768 — Test-Pfad-Fallback (NICHT der reguläre Scheduler):

        - Wählt die zeitlich **nächste kommende** Etappe mit ``date >= heute``
          (kleinstes Datum). ``trip.get_future_stages`` ist strikt ``>`` und schließt
          „heute" aus — daher hier eine eigene ``>=``-Auswahl.
        - Liegen **alle** Etappen in der Vergangenheit, fällt es auf die chronologisch
          **erste** (früheste) Etappe zurück.
        - Leere ``stages`` → ``None``.

        Issue #1727 S5b (ADR-0044): „heute" ist der Ortstag DIESES Trips, nicht
        der Tag der Prozess-Zeitzone (auf dem Server `Etc/UTC`). Sonst zaehlte
        eine ortszeitlich bereits vergangene Etappe noch als „kommend" — der
        Test-Versand nahm die falsche Etappe. `now_utc` ist Pflichtparameter
        (ADR-0051 Regel 3): der Zeitpunkt kommt vom Aufrufer, damit der ganze
        Briefing-Aufbau auf EINER Zeitabfrage steht.

        Args:
            trip: Trip object.
            report_type: "morning" or "evening" (nicht ausschlaggebend für die Wahl,
                Teil des Kontrakts für Aufrufer-Symmetrie).
            now_utc: Zeitpunkt des Laufs (Pflichtparameter, s. `_get_target_date`).

        Returns:
            Die gewählte Stage oder None bei leeren stages.
        """
        from services.trip_day import trip_local_today

        if not trip.stages:
            return None
        today = trip_local_today(trip, now_utc)
        upcoming = sorted(
            (s for s in trip.stages if s.date >= today),
            key=lambda s: s.date,
        )
        if upcoming:
            return upcoming[0]
        return min(trip.stages, key=lambda s: s.date)

    def send_test_report(self, trip: "Trip", report_type: str) -> bool:
        """
        Send a manual test report for a trip.

        Public wrapper around _send_trip_report for UI-triggered sends.

        Issue #768: Test-Pfad aktiviert den Etappen-Fallback und kennzeichnet
        die Mail als Vorschau ([TEST]-Präfix + Hinweiszeile).

        Args:
            trip: Trip object
            report_type: "morning" or "evening"

        Returns:
            True if report was sent, False if no matching stage data found

        Raises:
            ValueError: If report_type is invalid
            Exception: If email sending fails
        """
        if report_type not in ("morning", "evening"):
            raise ValueError(f"Invalid report_type: {report_type}")
        # Issue #1725 (Adversary F006): `angefordert=True` — dieser Weg traegt
        # das Inbound-Kommando „report" (`trip_command_processor._trigger_report`).
        return self._send_trip_report(
            trip, report_type, allow_test_fallback=True, angefordert=True,
        )

    def send_test_report_outcome(
        self,
        trip: "Trip",
        report_type: str,
        *,
        restrict_to_channel: str | None = None,
        sent_channels_sink: list | None = None,
    ) -> str:
        """
        Public outcome-returning variant of send_test_report() (Issue #1325).

        Analog zum bestehenden send_on_demand_report()-Muster (#1007): lässt
        Aufrufer (API-Router) "no_stage" von "no_weather" unterscheiden,
        statt beides auf einen bloßen bool zu kollabieren. send_test_report()
        selbst bleibt für seine 6 bestehenden bool-Aufrufer unangetastet.

        Args:
            trip: Trip object
            report_type: "morning" or "evening"
            restrict_to_channel: Issue #3440 — Menü „Test schicken": genau
                dieser Kanal (Naht #2126); `None` = alle eingerichteten.
            sent_channels_sink: Issue #3440 — erhält die tatsächlich
                zugestellten Kanäle (für `sent_channels` der Antwort).

        Returns:
            Outcome string: "sent" | "no_stage" | "no_weather" | "no_channels" |
            "channels_unreachable"

        Raises:
            ValueError: If report_type is invalid
        """
        if report_type not in ("morning", "evening"):
            raise ValueError(f"Invalid report_type: {report_type}")
        # Issue #1756: Idempotenz-Lock gegen doppelten Versand bei erneutem Klick.
        # Issue #3440: der Lock gilt je Abo, nicht je Kanal (AC-13).
        if not _try_acquire_send_lock(self._user_id, trip.id, report_type):
            return "already_in_progress"
        self._zuletzt_gesendet: list[str] = []
        try:
            if restrict_to_channel is not None and not any(
                resolve_restricted_channel_flags(restrict_to_channel, self._user_id)
            ):
                # Issue #3440 (AC-8): gewaehlter Kanal per Tarif gesperrt — wie
                # der Ortsvergleich (`send_one_compare_preset`) "nicht erreichbar".
                return "channels_unreachable"
            # Issue #1725 (Adversary F006): `angefordert=True` — dieser Weg traegt
            # den Test-Versand-Knopf (`api/routers/scheduler.send_test_trip_report`).
            return self._send_trip_report_outcome(
                trip, report_type, allow_test_fallback=True, angefordert=True,
                restrict_to_channel=restrict_to_channel,
            )
        finally:
            _release_send_lock(self._user_id, trip.id, report_type)
            if sent_channels_sink is not None:
                sent_channels_sink.extend(self._zuletzt_gesendet)

    def send_on_demand_report(
        self,
        trip: "Trip",
        report_type: str,
        *,
        restrict_to_channel: str | None = None,
    ) -> OnDemandErgebnis:
        """
        Send an on-demand full briefing triggered by an inbound heute/morgen command.

        Issue #1007: Wiederverwendung des Test-Versand-Pfads (#768), aber OHNE
        Etappen-Fallback (kein Ausweichen auf eine andere Etappe, wenn am
        Zieltag keine Etappe liegt) und OHNE „[TEST]"-Präfix — stattdessen eine
        dezente „auf Anfrage"-Kennzeichnung im Mail-Body.

        Fix #1795 AC-7: der Zieltag wird HIER einmal aufgelöst (Ortstag, s.
        `_get_target_date`) und an `_send_trip_report_outcome` durchgereicht
        — derselbe Wert kommt im Rückgabe-`zieltag` an, statt dass ein
        Aufrufer ihn ein zweites Mal aus `received_at` raten muss (Nebengewinn:
        `_trigger_on_demand` verliert dadurch seinen eigenen `target_date`-
        Parameter).

        Args:
            trip: Trip object
            report_type: "morning" (heute) or "evening" (morgen)
            restrict_to_channel: Issue #2126 — Kanaltreue der Ad-hoc-Antwort.
                Kanalname ("email"/"sms"/"premium_sms"/"telegram") des
                Anfragewegs; der Versand geht dann ausschliesslich dorthin,
                auch wenn der Kanal im Trip abgeschaltet ist (AC-4). `None`
                (Default) ist das neutrale Element: keine Einschraenkung,
                exakt die bisherige Kanal-Auflösung.

        Returns:
            OnDemandErgebnis(outcome, zieltag) — outcome: "sent" | "no_stage" |
            "no_weather" | "no_channels" | "channels_unreachable" (Issue #1007
            Adversary-Fix F001/F002 — Outcome-Unterscheidung statt eines
            bloßen bool, damit der Aufrufer "keine Etappe" von "keine
            Wetterdaten" und von "kein Kanal aktiv" unterscheiden kann);
            zieltag: der TATSAECHLICH benutzte Ortstag.
        """
        if report_type not in ("morning", "evening"):
            raise ValueError(f"Invalid report_type: {report_type}")
        zieltag = self._get_target_date(report_type, trip, datetime.now(timezone.utc))
        # Issue #1756: geteilter Lock-Key-Raum mit send_test_report_outcome().
        if not _try_acquire_send_lock(self._user_id, trip.id, report_type):
            return OnDemandErgebnis(outcome="already_in_progress", zieltag=zieltag)
        try:
            # Issue #1725: `angefordert=True` NEBEN `on_demand=True` — die beiden
            # bedeuten Verschiedenes, siehe `_send_trip_report_outcome`.
            outcome = self._send_trip_report_outcome(
                trip, report_type, on_demand=True, angefordert=True, target_date=zieltag,
                restrict_to_channel=restrict_to_channel,
            )
        finally:
            _release_send_lock(self._user_id, trip.id, report_type)
        return OnDemandErgebnis(outcome=outcome, zieltag=zieltag)

    def _send_trip_report(
        self,
        trip: "Trip",
        report_type: str,
        allow_test_fallback: bool = False,
        on_demand: bool = False,
        angefordert: bool = False,
    ) -> bool:
        """
        Generate and send report for a single trip — legacy bool wrapper.

        Issue #1007 Adversary-Fix F001: die öffentlichen Aufrufer
        (send_test_report, send_reports_for_hour) behalten ihre
        EXAKTE bool-Semantik von vorher (True auch bei "no_channels" —
        pre-existing Verhalten, nicht Teil dieses Issues). Die Outcome-
        Unterscheidung steckt in _send_trip_report_outcome().

        Returns:
            True if report was sent (or generated but no channel was
            configured), False if no matching stage/weather data found.
        """
        outcome = self._send_trip_report_outcome(
            trip, report_type, allow_test_fallback=allow_test_fallback,
            on_demand=on_demand, angefordert=angefordert,
        )
        return outcome in ("sent", "no_channels")

    def _send_trip_report_outcome(
        self,
        trip: "Trip",
        report_type: str,
        allow_test_fallback: bool = False,
        on_demand: bool = False,
        catchup_prefix: str | None = None,
        angefordert: bool = False,
        target_date: date | None = None,
        restrict_to_channel: str | None = None,
        mail_only_catchup: bool = False,
    ) -> str:
        """Briefing bauen und senden (Doku: `_briefing_bauen_und_senden`); schreibt
        zusaetzlich die Phasenzeiten (#2439, AC-2) ins Journal.

        `mail_only_catchup` (#3260 S2b1): Nachholen NUR der gescheiterten Mail
        -- ohne Anker-/Alarm-Reset, amtliche Warnungen, first_briefing,
        Radar-Throttle und ohne Vermerk-Pflege (die macht `_mail_nachholen`).
        Bewusst NICHT `on_demand` (das unterdrueckte auch den Fehler-Vermerk)."""
        uhr = _Phasenuhr(trip.id)
        try:
            return self._briefing_bauen_und_senden(
                trip, report_type, allow_test_fallback, on_demand, catchup_prefix,
                angefordert, target_date, restrict_to_channel, uhr, mail_only_catchup,
            )
        finally:
            uhr.abschluss()

    def _briefing_bauen_und_senden(
        self,
        trip: "Trip",
        report_type: str,
        allow_test_fallback: bool,
        on_demand: bool,
        catchup_prefix: str | None,
        angefordert: bool,
        target_date: date | None,
        restrict_to_channel: str | None,
        uhr: "_Phasenuhr",
        mail_only_catchup: bool = False,
    ) -> str:
        """
        Generate and send report for a single trip.

        Args:
            trip: Trip object
            report_type: "morning" or "evening"
            catchup_prefix: Issue #1012 (b2) — Hinweiszeile für nachgelieferte
                Briefings ("Nachgeliefert …" / "Aktualisiert …"), wird von
                _process_pending_markers() bei erfolgreicher Nachlieferung
                gesetzt.
            angefordert: Issue #1725 (Adversary F006) — der Versand geht auf
                eine Nutzeranfrage zurück (SMS „heute"/„morgen", Test-Versand-
                Knopf, Inbound-Kommando „report") statt auf den regulären Slot.
                Fließt AUSSCHLIESSLICH in den `briefing_log.json`-Eintrag, damit
                die Rückwärts-Ableitung ihn überspringen kann (AC-12).
                🔴 Bewusst NICHT `on_demand` mitbenutzt: dieses Flag trägt
                sieben weitere Bedeutungen über acht Lesestellen (weil
                `_mark_briefing_undelivered` zweimal vorkommt; vor diesem Fix
                waren es neun — die neunte, der Log-Eintrag, ist jetzt
                `angefordert`), die für Test-Versand und „report" allesamt
                unerwünscht wären. Es
                unterdrückt den Ausfall-Hinweisversand
                (`send_no_data_hint`-Zweig im Totalausfall), setzt eine
                „auf Anfrage"-Kennzeichnung in den Mail-Text
                (`on_demand_prefix` in `_build_trip_report_request`), hält
                Anker und Alarm-Gedächtnis an
                (`write_anchor_and_reset_memory` in `_anchor_and_reset`),
                unterdrückt beide Nachliefer-Marker
                (`_mark_briefing_undelivered` im Ausnahme- UND im
                `channels_unreachable`-Zweig, `_write_pending_marker` beim
                Teilausfall), verhindert das Aufräumen des
                Versandfehler-Vermerks (`_clear_dispatch_error_marker`) und
                die Entdopplung amtlicher Warnungen
                (`record_official_alerts_reported`). Ein Flag mit zwei
                Bedeutungen führt den nächsten Leser in die Irre.
                Absichtlich Namen statt Zeilennummern: diese Aufzählung stand
                zuerst mit Zahlen hier und zeigte nach dem eigenen Commit um
                30 Zeilen daneben — ausgerechnet der Verweis auf die
                Log-Zeile landete auf dem Gegenbeispiel (Adversary F008).
            target_date: Fix #1795 — optionaler, bereits aufgelöster Ortstag.
                Gesetzt (von `send_on_demand_report`): wird STATT der
                internen `datetime.now(timezone.utc)`-Auflösung unten benutzt
                — EINE Auflösung, kein Zweitauflöser. `None` (Default): die
                sechs bestehenden Aufrufer bleiben unverändert, die Funktion
                löst den Zieltag wie bisher selbst zum Ausführungszeitpunkt
                auf.
            restrict_to_channel: Issue #2126 — Kanalname des Anfragewegs oder
                `None` (neutral). Wird an `_resolve_channel_flags` gereicht,
                und zwar an BEIDEN Stellen, an denen Kanal-Flags entstehen:
                im Haupt-Request (`_build_trip_report_request`) UND im
                No-Data-Hint-Zweig unten. Nur den Request-Bau umzustellen
                liesse den Ausfall-Hinweis am eingeschränkten Kanal vorbei
                laufen.

        Returns:
            "no_stage" if no matching stage, "no_weather" if the weather
            fetch failed, "no_channels" if stage+weather were fine but no
            channel is configured for the trip, "channels_unreachable" if a
            channel was configured but none was actually reached (Issue
            #1403 AC-4), "sent" otherwise.

        Raises:
            Exception: If weather fetch or email send fails
        """
        logger.info(f"Generating {report_type} report for trip: {trip.name}")

        # 1. Convert trip to segments
        # Issue #1727 S5b: EINE Zeitabfrage fuer den gesamten Briefing-Aufbau,
        # hier oben gebunden statt weiter unten mehrfach implizit aufgeloest.
        # Sie speist Zieltag, Etappen-Rueckfall, Klemme, Ausblick und
        # Gewitter-Ausblick — zwischen ihnen liegt ein Wetterabruf mit
        # Retry-Backoff und damit moeglicherweise eine Mitternacht
        # (gemessener Praezedenzfall: dispatch_orchestrator.py:157-163).
        now_utc = datetime.now(timezone.utc)
        # Issue #1724: Zieltag aus der Ortszeit DIESES Trips (ADR-0044).
        # Fix #1795: ein bereits aufgeloester `target_date` (s. Docstring)
        # ersetzt die interne Auflösung — kein zweiter Auflöser.
        if target_date is None:
            target_date = self._get_target_date(report_type, trip, now_utc)
        # Issue #3128: Segment-, Wetter-, Anreicherungs- und Render-Aufbau im
        # gemeinsamen Baustein (auch von der Vorschau genutzt); Zwischenstopps,
        # Phasenuhr, Anker, Marker und Logs bleiben hier.
        from services import trip_briefing_aufbau as aufbau

        segments, trip, target_date = aufbau.trip_segmente_mit_testersatz(
            self, trip, target_date, report_type, now_utc,
            allow_test_fallback=allow_test_fallback,
        )

        if not segments:
            logger.warning(f"No segments for trip {trip.id} on {target_date}")
            return "no_stage"

        logger.debug(f"Created {len(segments)} segments for {trip.id}")

        # Issue #1325: Datums-Klemme NUR für den Wetter-Abruf im Test-
        # Fallback-Pfad. target_date (Stage-Header, Marker, Snapshot, s.u.)
        # bleibt unverändert auf dem echten (ggf. vergangenen) Etappendatum —
        # nur die Segment-Zeiten, die in _fetch_weather() gehen, wandern auf
        # "heute", damit ein echter Forecast statt eines toten
        # Vergangenheits-Requests entsteht.
        #
        # Issue #1727 S5b (ADR-0044): verglichen wird gegen den ORTSTAG der
        # Tour. `target_date` ist bereits ortsrichtig (`_get_target_date` ->
        # `trip_local_today`); ein roher `date.today()` daneben stellte zwei
        # verschiedene Tagesbegriffe in denselben `<`-Vergleich.
        weather_segments = segments
        geklemmt_test = aufbau.trip_test_klemme(
            self, trip, segments, target_date, now_utc,
            allow_test_fallback=allow_test_fallback,
        )
        if geklemmt_test is not None:
            weather_segments = geklemmt_test
        elif on_demand and report_type == "morning":
            # Issue #2417 AC-31 (Epic #2133 S2/#2186-Zusage): der On-Demand-
            # "heute"-Abruf mitten am Tag beginnt "ab jetzt", nicht an der
            # geplanten Gehzeit-Startstunde -- sonst zeigt die Stundentabelle
            # bereits vergangene Stunden (Vorbild: WeatherExtractor.
            # _restfenster_aggregat, dieselbe Zusage fuer den Einzelmetrik-
            # Abruf). NUR "morning"/"heute": "morgen" fragt einen noch
            # bevorstehenden Tag ab, an dem es keine vergangenen Stunden
            # gibt. `on_demand` ist ausschliesslich in send_on_demand_report()
            # True (s. Docstring dort) -- der geplante Morgen-Report VOR
            # Tagesbeginn (on_demand=False) bleibt unveraendert, weil dieser
            # Zweig dann gar nicht erst greift.
            _geklemmt = self._clamp_segments_to_now(segments, now_utc)
            # Adversary-Vorgriff: ist die geplante Gehzeit bereits VOLLSTAENDIG
            # vorbei (Abruf abends nach Etappenende), liefert die Klemme eine
            # leere Liste -- das darf NIE als "keine Wetterdaten" (erfundene
            # Provider-Stoerung) beim Nutzer ankommen. Fail-soft aufs
            # Altverhalten (ganzer Tag), statt "no_weather" vorzutaeuschen.
            weather_segments = _geklemmt if _geklemmt else segments

        # 1b. Compute local timezone from coordinates for display
        # (tz_for_coords now imported top-level — Bug #401)
        trip_tz = tz_for_coords(segments[0].start_point.lat, segments[0].start_point.lon)

        # Issue #1208: EINZIGER Ableitungspfad report_config → render-wirksame
        # Optionen; ersetzt 5 Direktzugriffe + den Patch-Hack (779) weiter unten.
        from services.report_config_resolver import resolve_report_render_options
        render_options = resolve_report_render_options(
            trip.report_config, trip.display_config, report_type,
        )

        # 2. Wind exposition detection (before weather fetch, needs TripSegments)
        from services.wind_exposition import WindExpositionService
        try:
            min_elev_kwargs = {}
            if trip.report_config and trip.report_config.wind_exposition_min_elevation_m is not None:
                min_elev_kwargs["min_elevation_m"] = trip.report_config.wind_exposition_min_elevation_m
            exposed_sections = WindExpositionService().detect_exposed_from_segments(
                segments, **min_elev_kwargs
            )
        except Exception as e:
            logger.warning(f"Wind exposition detection failed for {trip.id}: {e}")
            exposed_sections = []

        # 2a. #2439: DWD-Tagesfenster vorwaermen (Pool 2), danach trifft der
        # Hauptabruf den Cache.
        uhr.wechsel("vorwaermen")
        self._dwd_vorwaermen(
            trip, weather_segments, target_date, render_options.show_multi_day_trend,
        )

        # 3. Fetch weather for each segment
        uhr.wechsel("zieltag")
        segment_weather = aufbau.trip_wetter_laden(self, weather_segments)
        if on_demand and report_type == "morning":
            segment_weather = self._ab_jetzt_beschneiden(segment_weather, now_utc)
        # Issue #2961 (ADR-0117 Nachtrag): Handversand/Befehl am erschoepften
        # Tageskontingent -- kein Teil-Briefing, auch kein Ausfall-Hinweis.
        # Ohne manuellen Kontext (Zeitplan-Versand) immer False.
        from services.forecast_budget import manuell_abgelehnt
        if manuell_abgelehnt():
            return "kontingent_erschoepft"
        uhr.wechsel("warnungen")

        # Issue #1087: amtliche Warnungen pro eindeutigem Segment-Startpunkt,
        # strukturell kein Fetch bei official_alerts_enabled=False (analog
        # comparison_engine.py Fetch-Gating, #1040-Pointer-Muster).
        # Issue #1441 S2: Quellen-Gesundheit DIESES Briefing-Laufs je Ort -- fuer
        # den Senk-/Tombstone-Pfad nach Zustellung.
        # Issue #3047 E4: Briefing ODER Alarm an -> beides an (geteilte Lese-Regel).
        official_queries = aufbau.trip_amtliche_warnungen_laden(
            self, trip, segment_weather, segments,
        )

        # Issue #1113: Schwelle statt binärem Totalausfall (#1012) —
        # _fetch_weather() liefert bei Provider-Fehlern pro Segment einen
        # has_error=True-Platzhalter statt einer leeren Liste, die Liste ist
        # also nie leer.
        error_segments = [s for s in segment_weather if s.has_error]
        error_ratio = len(error_segments) / len(segment_weather) if segment_weather else 1.0
        partial_outage_hint = None

        if not segment_weather or error_ratio > OUTAGE_WITHHOLD_RATIO:
            logger.warning(f"All-failed weather data for trip {trip.id}")
            # #3260 S2b1: Mail-Nachholen schreibt keinen Wetter-Vermerk (der
            # ersetzte den Mail-only-Vermerk und schickte spaeter alle Kanaele).
            if not on_demand and not mail_only_catchup:
                # On-Demand (#1007) erzeugt weder Hinweis-Versand noch Marker —
                # der Bot antwortet synchron mit eigenem Hinweistext.
                # Issue #2126: dieselbe Auflösung wie der Haupt-Request — sonst
                # ginge der Ausfall-Hinweis am eingeschränkten Kanal vorbei.
                hint_email, hint_sms, hint_premium_sms, hint_telegram = (
                    self._resolve_channel_flags(
                        trip.report_config, self._user_id,
                        restrict_to_channel=restrict_to_channel,
                    )
                )
                self._notification_service.send_no_data_hint(
                    trip,
                    report_type,
                    send_email=hint_email,
                    send_sms=hint_sms,
                    send_telegram=hint_telegram,
                    send_premium_sms=hint_premium_sms,
                )
                self._write_pending_marker(
                    trip, report_type, target_date,
                    failed_segment_ids=[str(s.segment.segment_id) for s in error_segments],
                )
            return "no_weather"
        elif error_segments:
            # Teilausfall unterhalb der Schwelle: Hinweis statt Rückhalten.
            missing = ", ".join(
                t("versand.scheduler.abschnitt", self._lang, id=abschnitt_id(s, self._lang))
                for s in error_segments
            )
            partial_outage_hint = t(
                "versand.scheduler.teilausfall", self._lang, abschnitte=missing,
            )

        # 2b. Ensemble-Anreicherung: 1 API-Call für letzten Waypoint der letzten Etappe
        uhr.wechsel("ensemble")
        self._enrich_ensemble_for_trip(trip, segment_weather)
        uhr.wechsel("rest")

        # 2c-5. Issue #3128: Wetterlage (F12, #479), Etappe/Stats, Nachtwetter
        # (beide report_types, #1313), Mehrtages-Trend (#1208, vor dem
        # Gewitter #1275, Fix #1486) und Gewitter-Vorschau (#1275, #1651)
        # im gemeinsamen Baustein -- seriell, die Phasenuhr misst ueber den
        # Rueckruf weiter jede Phase (nacht/ausblick/gewitter_vorschau).
        anreicherung = aufbau.trip_anreicherung_bauen(
            self, trip, target_date, segment_weather,
            report_type=report_type, now_utc=now_utc, trip_tz=trip_tz,
            render_options=render_options, phase=uhr.wechsel,
        )
        stability_result = anreicherung.stability_result
        stage_name = anreicherung.stage_name
        stage_stats = anreicherung.stage_stats
        night_weather = anreicherung.night_weather
        multi_day_trend = anreicherung.multi_day_trend
        outlook_state = anreicherung.outlook_state
        outlook_horizon_days = anreicherung.outlook_horizon_days
        thunder_forecast = anreicherung.thunder_forecast

        # 7b. Vortag-Vergleich (Issue #750): gestrigen Snapshot laden + Deltas
        # berechnen. Fail-soft — fehlt der Vortag, bleibt day_comparison None.
        # Issue #1208: Patch-Hack (`trip.display_config.show_compact_summary =
        # trip.report_config.show_compact_summary`) entfaellt ersatzlos — der
        # Resolver liest show_compact_summary bereits aus report_config,
        # keine Mutation von trip.display_config mehr noetig.
        day_comparison = None
        if render_options.show_yesterday_comparison:
            try:
                from services.weather_snapshot import WeatherSnapshotService
                from services.day_comparison import DayComparisonService
                yday = WeatherSnapshotService(self._user_id).load_dated(
                    trip.id, target_date - timedelta(days=1))
                if yday:
                    day_comparison = DayComparisonService().compare(segment_weather, yday)
            except Exception as e:
                logger.warning(f"Vortag-Vergleich übersprungen für {trip.id}: {e}")  # i18n-log
                day_comparison = None

        # 7c. Issue #1439: Starkregen-Kurzfristhinweis (planmaessiger Pfad) —
        # Segment-Auswahl/Naehe-Guard/Budget-Gate/Fetch laufen VOR dem Bau des
        # TripReportRequest, damit ein zu weit entferntes Segment oder ein
        # ausgeschoepftes Tagesbudget keinen Nowcast-Call verursacht. Liefert
        # nur Rohdaten (intensity_label, onset_minutes, Ende, Waechter) — die
        # Textformatierung (Renderer-Aufruf) passiert im NotificationService
        # (Architektur-Grenze).
        starkregen_nowcast = self._build_starkregen_hint(
            trip, segments, datetime.now(timezone.utc), target_date,
        )

        # Issue #2961: Nacht/Trend/Gewitter-Vorschau koennen die Schaetzung
        # ueberschritten haben -- auch dann keine unvollstaendige Zustellung.
        if manuell_abgelehnt():
            return "kontingent_erschoepft"
        # 8. NotificationService: render + send (Issue #1022).
        # Der Scheduler liefert nur noch ein DTO; Renderer-/Transport-Imports
        # bleiben im NotificationService.
        uhr.wechsel("rendern")
        request = self._build_trip_report_request(
            trip=trip,
            report_type=report_type,
            segment_weather=segment_weather,
            trip_tz=trip_tz,
            stage_name=stage_name,
            stage_stats=stage_stats,
            night_weather=night_weather,
            thunder_forecast=thunder_forecast,
            multi_day_trend=multi_day_trend,
            outlook_state=outlook_state,
            outlook_horizon_days=outlook_horizon_days,
            stability_result=stability_result,
            day_comparison=day_comparison,
            exposed_sections=exposed_sections,
            allow_test_fallback=allow_test_fallback,
            on_demand=on_demand,
            catchup_prefix=catchup_prefix,
            partial_outage_hint=partial_outage_hint,
            render_options=render_options,
            starkregen_nowcast=starkregen_nowcast,
            restrict_to_channel=restrict_to_channel,
        )
        # 8b. Issue #1467 S2 AG5: Anker und Melde-Gedächtnis hängen an EINER
        # Bedingung, in EINEM geteilten Baustein, den auch der Ortsvergleich
        # benutzt. Beides steht HIER oben, weil der Fehlerpfad des Versands
        # (unten) exakt denselben Aufruf braucht (#1629) — zwei Fassungen
        # dürften auseinanderlaufen, dieser eine darf es nicht.
        # Issue #1007: On-Demand-Abruf (heute/morgen-Kommando) ist read-only
        # gegenüber Snapshot-/Alert-Zustand — Baseline bleibt das letzte
        # reguläre Briefing. Ein On-Demand-Abruf für nur EINEN Zieltag würde
        # sonst die kombinierte Momentaufnahme (heute+morgen) mit dem einen
        # Zieltag überschreiben und Alerts/Vortag-Vergleich für den jeweils
        # anderen Tag verfälschen (`write_anchor_and_reset_memory` steigt bei
        # on_demand=True aus, hier wird nichts nachgebaut).
        # Issue #816 (B): Briefing = neue, stabile Alert-Referenz → das
        # Melde-Gedächtnis des Trips zurücksetzen, damit der nächste Alert
        # wieder gegen das frische Briefing vergleicht.
        def _write_briefing_anchor() -> None:
            try:
                from services.segment_weather import mit_nachtwert
                from services.weather_snapshot import WeatherSnapshotService
                _snapshot_svc = WeatherSnapshotService(self._user_id)
                stand = mit_nachtwert(segment_weather, night_weather, trip_tz)  # #3945
                _snapshot_svc.save(trip.id, stand, target_date)
                _snapshot_svc.save_dated(trip.id, target_date, stand)
            except Exception as e:
                logger.warning(f"Failed to save weather snapshot for {trip.id}: {e}")

        def _anchor_and_reset() -> None:
            if mail_only_catchup:  # #3260 S2b1 AC-3: Anker gehoert dem Briefing
                return
            write_anchor_and_reset_memory(
                user_id=self._user_id,
                entity_ids=[trip.id],
                write_anchor=_write_briefing_anchor,
                on_demand=on_demand,
                reset_memory=self._reset_alert_state_after_briefing,
                # Issue #1461 S3b-1: Briefing-Zeitstempel unter der PROTOKOLL-
                # Kennung (hier deckungsgleich mit der Anker-Kennung).
                briefing_entity_id=trip.id,
                briefing_entity_type="trip",
            )

        # Issue #1629: Wirft der Versand (E-Mail propagiert, SMS/Telegram sind
        # fail-soft), fiel bisher alles darunter aus — insbesondere der Anker.
        # Ergebnis am 08.08.: ein ganzer Tag ohne Abweichungs-Alarm. Ein bloß
        # nicht zustellbares Briefing (`result.sent == False`) schreibt ihn seit
        # jeher; hier wird nur Gleichbehandlung hergestellt. Bewusst
        # `except Exception` — Auslöser war der Empfänger-Schutz, es kann jeder
        # Kanalfehler sein. Der Block umschließt AUSSCHLIESSLICH den
        # Versandaufruf: über dem Wetterabruf entstünde ein Anker aus
        # unvollständigen Daten, also eine Referenz, die nie ein Briefing war
        # (AC-10).
        uhr.wechsel("versand")
        try:
            result = self._notification_service.send_trip_report(request)
        except Exception as exc:
            record_briefing_dispatch_failure(
                user_id=self._user_id, kind="route", entity_id=trip.id, error=exc,
            )
            _anchor_and_reset()
            # Issue #1662: Hier ist laut Zustellbilanz KEIN Kanal durchgekommen
            # (sonst wäre die Ausnahme gar nicht bis hierher gelangt) — das
            # Briefing wird zur Nachlieferung vorgemerkt, statt ersatzlos
            # verloren zu gehen. Zweiter Aufrufer derselben Stelle: der
            # ausnahmefreie Weg unten (`not result.sent`).
            self._mark_briefing_undelivered(
                trip, report_type, target_date, on_demand=on_demand or mail_only_catchup,
            )
            # Unverändert weiterreichen: `dispatch_orchestrator` zählt den Lauf
            # weiterhin als fehlgeschlagen und protokolliert ihn (AC-3).
            raise
        uhr.wechsel("rest")
        # Issue #3440: zugestellte Kanaele fuer den Handversand (sent_channels).
        self._zuletzt_gesendet = list(result.sent_channels) if result.sent else []
        errors = request.failed_segments
        # Issue #1405 S4b (B21): ein gescheiterter Begleit-Hinweis (Telegram
        # "unvollstaendig", Service-Fehlermail) bei ZUGESTELLTEM Briefing ist
        # kein verpasstes Briefing -- er zaehlt als `notice_failed` des Laufs
        # (status "partial"), nicht als `failed` (ADR-0086).
        if result.sent:
            self.notice_failed += len(result.notice_failures)

        # Issue #1439 AC-6: ein erfolgreich versendeter Kurzfristhinweis
        # schreibt denselben Radar-Cooldown, den ein echter Radar-Alert nach
        # Versand ohnehin schreibt (trip_alert.py:935) — Wiederverwendung des
        # bestehenden Throttles statt eines neuen State-Mechanismus. Der
        # naechste 15-Minuten-Poll ist dadurch an seiner ERSTEN Pruefung
        # bereits blockiert (kein widerspruechlicher Folge-Alert).
        if starkregen_nowcast and result.sent and not mail_only_catchup:
            from services.throttle_store import ThrottleStore
            ThrottleStore(self._user_id).record("radar", trip.id, datetime.now(timezone.utc))

        # Issue #393: Briefing-Log für Cockpit-Kachel "Was geht heute raus".
        # Issue #1007 Adversary-Fix F001: bei explizit konfiguriertem "kein
        # Kanal aktiv" wird KEIN Log-Eintrag mit channels=[] geschrieben.
        # Issue #1403: dieselbe Unterscheidung gilt für die Protokollzeile —
        # "Trip report sent" nur bei tatsächlichem Versand, sonst eine
        # abweichende Warnzeile, damit echter und ausgebliebener Versand im
        # Protokoll unterscheidbar sind.
        # Issue #1403 AC-4: ein Kanal kann konfiguriert, aber technisch nicht
        # erreichbar sein (z.B. Telegram ohne gültige Bot-Verbindung) —
        # result.sent_channels bleibt dann leer, obwohl no_channel_configured
        # False ist (result.sent ist die ehrliche Zustellfähigkeits-Aussage,
        # notification_service.py:408). Gleiche Konsequenz wie beim
        # "kein Kanal aktiv"-Fall: kein briefing_log-Eintrag (sonst täuscht ein
        # Eintrag mit channels=[] der Cockpit-Kachel #393/#1007 einen Versand
        # vor), aber eine eigene, unterscheidbare Protokollzeile.
        if result.no_channel_configured:
            logger.warning(
                f"Trip report NOT sent (no channel configured): {trip.name} ({report_type})"
            )
        elif not result.sent:
            logger.warning(
                f"Trip report NOT sent (configured channel unreachable): {trip.name} ({report_type})"
            )
        else:
            # Issue #1847: die Erfolgszeile nennt zusaetzlich die tatsaechlich
            # zugestellten Kanaele und — sofern E-Mail dabei war — den
            # E-Mail-Empfaenger. Vorbild ist der Compare-Pfad
            # (scheduler_dispatch_service.py:571, "Compare preset %s sent to
            # %s"): dort war "Versand gemeldet, Postfach leer" in einer Minute
            # aufgeklaert, hier kostete dieselbe Falle eine Stunde (vierte
            # Wiederholung: #1351, #1403, #1782, #1847). #2157: nur die beiden
            # Betriebspostfaecher bleiben unmaskiert (mask_addr_for_pii_log).
            mail_empfaenger = (
                self._settings.mail_to if "email" in result.sent_channels else None
            )
            mail_empfaenger_fuer_log = (
                mask_addr_for_pii_log(mail_empfaenger) if mail_empfaenger else None
            )
            self._append_briefing_log(
                trip.id, report_type, result.sent_channels,
                angefordert=angefordert, mail_empfaenger=mail_empfaenger_fuer_log,
            )
            if not angefordert and not mail_only_catchup:
                # Issue #2521 S2: nur planmaessig zugestellte Briefings haken
                # "Erstes Briefing erhalten" ab (fail-soft, einmalig).
                from services.first_briefing import mark_first_briefing

                mark_first_briefing(self._user_id)
            logger.info(
                "Trip report sent: %s (%s) via %s%s",
                trip.name,
                report_type,
                ",".join(result.sent_channels),
                f" to {mail_empfaenger_fuer_log}" if mail_empfaenger_fuer_log else "",
            )

        # 8c. Issue #1662 AC-5: Der gelungene Versand macht einen offenen
        # Versandfehler-Vermerk gegenstandslos — der Nutzer hat sein Briefing
        # auf dem regulären Weg bekommen, eine Nachlieferung würde doppeln.
        if result.sent and not on_demand and not mail_only_catchup:
            self._clear_dispatch_error_marker(trip.id)
            # Issue #3260 S2b1 AC-1: NACH dem Clear, sonst raeumte er den
            # frischen Mail-only-Vermerk im selben Lauf wieder weg.
            if "email" in result.failed_channels:
                self._write_pending_marker(
                    trip, report_type, target_date, failed_segment_ids=[],
                    reason="dispatch_error", channels=pending_briefings.MAIL_ONLY,
                )

        # 9. Issue #1012: Teilausfall-Marker (Service-Error-Mail wurde bereits
        # vom NotificationService verschickt, weil failed_segments im Request
        # mitgeliefert wurden).
        # #3260 S2b1 (F004, bewusst): im REGULAEREN Lauf mit Teilausfall UND
        # Mail-Fehler ersetzt dieser volle Vermerk den Mail-only-Vermerk aus 8c
        # -- die Teilausfall-Nachlieferung erreicht ohnehin alle Kanaele inkl. Mail.
        if errors and not on_demand and not mail_only_catchup:
            self._write_pending_marker(
                trip, report_type, target_date,
                failed_segment_ids=[str(s.segment.segment_id) for s in errors],
            )

        # 10. Save weather snapshot for alert comparison — der Anker-Aufruf
        # selbst steht bei 8b (siehe dort), damit Erfolgs- und Fehlerpfad des
        # Versands nachweislich denselben benutzen (#1629).
        # Issue #1614 Teil 1: eine amtliche Warnung, die bereits erfolgreich im
        # Trip-Briefing gemeldet wurde, darf der unabhaengige 15-Minuten-
        # Alarm-Checker nicht bis zu 15 Minuten spaeter nochmal als eigene,
        # redundante Nachricht verschicken. Beide Bedingungen sind zwingend:
        # result.sent (sonst waere eine NIE zugestellte Warnung faelschlich
        # als "gemeldet" markiert, AC-4) UND not on_demand (Ad-hoc-Abruf
        # bleibt read-only, #1007, AC-3). VOR write_anchor_and_reset_memory,
        # damit ein Exception-Pfad dort das Record nicht verschluckt.
        if result.sent and not on_demand and not mail_only_catchup:
            all_official_alerts = [
                a for sw in segment_weather for a in (sw.official_alerts or [])
            ]
            if all_official_alerts:
                from services.alert_briefing_anchor import record_official_alerts_reported
                record_official_alerts_reported(
                    user_id=self._user_id, entity_id=trip.id, alerts=all_official_alerts,
                )
            # Issue #1441 S2 (PO 15.10.): auch OHNE gezeigte Warnung -- das
            # Briefing senkt das Gedaechtnis bzw. setzt den Tombstone.
            from services.alert_briefing_anchor import settle_official_alerts_after_briefing
            try:
                settle_official_alerts_after_briefing(
                    user_id=self._user_id, entity_id=trip.id, queries=official_queries,
                )
            except Exception:
                logger.warning("Briefing-Entwarnungspfad fehlgeschlagen fuer %s", trip.id,  # i18n-log
                               exc_info=True)

        _anchor_and_reset()

        # Issue #2280: EINE Ableitung fuer Trip und Ortsvergleich (send_outcomes).
        from services.send_outcomes import outcome_from_result

        outcome = outcome_from_result(result)
        if outcome == "no_channels":
            # Kein Vermerk: hier ist nichts ausgefallen, es war nichts
            # vorgesehen (#1662 — Abgrenzung zum Zweig darunter).
            return "no_channels"
        if outcome == "channels_unreachable":
            # Issue #1403 AC-4: konfiguriert, aber kein Kanal tatsächlich
            # betreten (z.B. Telegram ohne gültige Bot-Verbindung) — ehrlich
            # unterscheidbar vom "no_channels"-Fall oben.
            # Issue #1662 AC-1: Auch hier hat NIEMAND das Briefing bekommen —
            # nur eben ohne Ausnahme (SMS/Telegram sind fail-soft). Deshalb
            # derselbe Vermerk wie im `except`-Zweig; "unerreichbar" bleibt
            # dabei ein Ergebnis und wird KEINE Ausnahme.
            self._mark_briefing_undelivered(
                trip, report_type, target_date, on_demand=on_demand or mail_only_catchup,
            )
            return "channels_unreachable"
        return "sent"

    def _resolve_channel_flags(
        self,
        config: Optional["TripReportConfig"],
        user_id: str,
        *,
        restrict_to_channel: str | None = None,
    ) -> tuple[bool, bool, bool, bool]:
        """Liefert (send_email, send_sms, send_premium_sms, send_telegram).

        Issue #2126: EINE Stelle für die Kanal-Auflösung, die vorher wortgleich
        zweimal im Fliesstext stand (Haupt-Request und No-Data-Hint-Zweig).

        `restrict_to_channel` überschreibt für den genannten Kanal die
        Trip-Konfiguration (send_X = True) und setzt alle anderen Kanäle auf
        False — es wird NICHT zusätzlich UND-verknüpft, sonst bliebe ein im
        Trip abgeschalteter Anfrageweg stumm (AC-4). Die Tier-Gates
        (`sms_allowed`/`premium_sms_allowed`) werden dabei nicht übersprungen:
        überschrieben wird die Trip-Einstellung, nicht die Berechtigung (AC-5).
        `None` ist das neutrale Element und liefert exakt die alte Formel.

        🔴 Premium-SMS hängt an `premium_sms_allowed()`, NICHT an
        `sms_allowed()` — in BEIDEN Zweigen (Issue #1676 S2a, ADR-0049,
        Spec D7). `sms_allowed()` lässt `standard` durch; Premium-SMS spricht
        ein Satellitengerät an, jede Nachricht kostet, und eine
        Wiederverwendung des SMS-Gates wäre eine stille Rechte-Ausweitung.
        Die Unterscheidung war ein eigenes Ticket wert und stand vor #2126
        als Kommentar an beiden Formelstellen; sie lebt jetzt hier.
        """
        if restrict_to_channel is not None:
            if restrict_to_channel not in _BEKANNTE_KANAELE:
                # Issue #2220 (C5-58): nur Beobachtbarkeit, das Ergebnis
                # bleibt unveraendert vier-mal False — der Guard prueft den
                # NAMEN, nicht das Ergebnis-Tupel (AC-9-Falle: "sms" ohne
                # Tier-Berechtigung liefert dasselbe Tupel, ist aber ein
                # bekannter Name und darf keine Warnung ausloesen).
                logger.warning(
                    "Unbekannter Kanalname in restrict_to_channel: %r", restrict_to_channel
                )
            # Issue #2282 S2 (AC-7): geteilt mit dem Ortsvergleich.
            return resolve_restricted_channel_flags(restrict_to_channel, user_id)

        send_email = not config or config.send_email
        send_sms = config is not None and config.send_sms and sms_allowed(user_id)
        # Issue #1676 S2a: eigenes Tier-Gate (nur premium), NICHT
        # sms_allowed() -- das laesst standard durch (Spec D7).
        send_premium_sms = (
            config is not None
            and config.send_premium_sms
            and premium_sms_allowed(user_id)
        )
        send_telegram = config is not None and config.send_telegram
        return send_email, send_sms, send_premium_sms, send_telegram

    def _build_trip_report_request(
        self,
        *,
        trip: "Trip",
        report_type: str,
        segment_weather: list[SegmentWeatherData],
        trip_tz: ZoneInfo,
        stage_name: str | None,
        stage_stats: dict | None,
        night_weather: Optional[NormalizedTimeseries],
        thunder_forecast: Optional[dict],
        multi_day_trend: Optional[list[dict]],
        stability_result: Optional[StabilityResult],
        outlook_state=None,
        outlook_horizon_days: Optional[int] = None,
        day_comparison: Optional[DayComparison],
        exposed_sections: list,
        allow_test_fallback: bool,
        on_demand: bool,
        catchup_prefix: str | None,
        partial_outage_hint: str | None = None,
        render_options: Optional["ReportRenderOptions"] = None,
        starkregen_nowcast: Optional[tuple] = None,  # Issue #2050 S2b: fuenftes
        # Glied `already_running`; Issue #2051 S3: sechstes Glied
        # `source_reach_minutes`; Issue #2063: Glieder 7-9 exakte Zeitpunkte
        restrict_to_channel: str | None = None,
    ) -> TripReportRequest:
        """Baut das DTO, das an den NotificationService übergeben wird (Issue #1022).

        WEATHER-04: Fehlerhafte Segmente werden explizit als `failed_segments`
        übergeben, damit der NotificationService bei SMS-only-Trips eine
        Service-E-Mail verschicken kann.
        """
        config = trip.report_config
        errors = [s for s in segment_weather if s.has_error]
        # Issue #2126: Kanal-Flags entstehen in `_resolve_channel_flags` —
        # dieselbe Auflösung benutzt der No-Data-Hint-Zweig.
        send_email, send_sms, send_premium_sms, send_telegram = (
            self._resolve_channel_flags(
                config, self._user_id, restrict_to_channel=restrict_to_channel,
            )
        )
        return TripReportRequest(
            trip=trip,
            report_type=report_type,
            segment_weather=segment_weather,
            trip_tz=trip_tz,
            stage_name=stage_name,
            stage_stats=stage_stats,
            night_weather=night_weather,
            thunder_forecast=thunder_forecast,
            multi_day_trend=multi_day_trend,
            outlook_state=outlook_state,
            outlook_horizon_days=outlook_horizon_days,
            stability_result=stability_result,
            day_comparison=day_comparison,
            exposed_sections=exposed_sections,
            report_config=config,
            display_config=trip.display_config,
            profile=trip.aggregation.profile,
            shortcode=getattr(trip, 'shortcode', None) or None,
            stage_total=len(trip.stages) if trip.stages else None,
            trip_url=resolve_public_url(self._settings, f"/trips/{trip.id}"),
            send_email=send_email,
            send_sms=send_sms,
            send_premium_sms=send_premium_sms,
            send_telegram=send_telegram,
            test_prefix=allow_test_fallback,
            on_demand_prefix=on_demand,
            catchup_prefix=catchup_prefix,
            partial_outage_hint=partial_outage_hint,
            failed_segments=errors,
            on_demand=on_demand,
            render_options=render_options,
            starkregen_nowcast=starkregen_nowcast,
        )

    def _build_starkregen_hint(
        self,
        trip: "Trip",
        segments: List[TripSegment],
        now_utc: datetime,
        target_date: Optional[date] = None,
    ) -> Optional[tuple]:
        """Starkregen-Kurzfristhinweis (Issue #1439): liefert die Rohdaten
        (``intensity_label``, ``onset_minutes``, seit Issue #2051 S1
        zusaetzlich ``event_end_minutes`` und
        ``event_ongoing_beyond_horizon``, seit #2050 S2b ``already_running``,
        seit #2051 S3 ``source_reach_minutes``;
        ``onset_minutes`` ist seither optional, weil ein laufendes Ereignis
        ohne kuenftigen Beginn auskommt) fuer den planmaessigen
        Briefing-Pfad, wenn der bereits produktive `RadarNowcastService`
        (#656) fuer den Startpunkt des aktiven/naechsten Segments Starkregen
        innerhalb von `NOWCAST_HORIZON_MIN` erkennt.

        Architektur-Grenze (`tests/unit/test_notification_service.py::
        test_scheduler_has_no_output_imports`): der Scheduler liefert nur ein
        DTO, KEINEN Renderer-Aufruf — die Textformatierung
        (`format_starkregen_hint()`) passiert in `notification_service.py`.

        Segment-Auswahl nach derselben Grundregel wie
        `TripAlertService.check_radar_alerts()` (trip_alert.py:917-955):
        aktives Segment, sonst Vorschau auf das erste. Den tagesuebergreifenden
        Vortags-Rueckgriff des Alarm-Pfads (Issue #1667 S3) hat dieser Pfad
        BEWUSST nicht — `_get_target_date` ist strikt vorwaertsgerichtet
        (morgens `today`, abends `today+1`) und die Briefing-Kopfdaten stammen
        aus `trip.get_stage_for_date(target_date)`; ein Vortags-Rueckgriff
        erzeugte hier ein Briefing mit heutiger Etappe im Kopf und gestriger
        Koordinate im Regenhinweis. Die Live-Ueberwachung eines noch laufenden
        Vortagssegments ist Aufgabe von `check_radar_alerts()` (alle ~15 min),
        nicht der zweimal taeglichen Briefing-Erzeugung.
        Naehe-Guard und Budget-Gate laufen VOR dem
        Fetch — ein zu weit entferntes Segment oder ausgeschoepftes Tagesbudget
        verursacht keinen Nowcast-Call (AC-1/AC-2). Fail-soft bei Fetch-Fehlern
        (ADR-0018, AC-4).
        """
        if not segments:
            return None

        active = None
        for seg in segments:
            if seg.start_time <= now_utc <= seg.end_time:
                active = seg
                break
        if active is None:
            if now_utc < segments[0].start_time:
                active = segments[0]
            else:
                return None

        from services.radar_service import NOWCAST_HORIZON_MIN

        if active.start_time > now_utc:
            minutes_until_start = (active.start_time - now_utc).total_seconds() / 60.0
            if minutes_until_start > NOWCAST_HORIZON_MIN:
                return None

        # Issue #1726: reine Lesestelle (bucht nie), liest aber denselben
        # Zaehler wie der Alarm-Pfad — also auf dem Kalendertag der TOUR.
        from services.trip_day import anchor_tz

        if not alert_daily_limit.is_allowed(
            self._user_id, now_utc, anchor_tz(trip, now_utc), reason="nowcast",
        ):
            return None

        from services.radar_service import INTENSITY_HEAVY, RadarNowcastService

        # Issue #2017: abgefragt wird die Position zur MITTE des eigenen
        # Vorhersagefensters, nicht der Startpunkt des Segments. Der Offset ist
        # bewusst ein ANDERER als im Alarm-Pfad (`trip_alert.py`,
        # `RADAR_MEASURE_OFFSET_MIN`, seit #2261 A-1 vom Onset-Grenzwert
        # entkoppelt): dieser Pfad kennt keinen Onset-Grenzwert und
        # akzeptiert jeden Treffer im vollen 180-Minuten-Fenster, sein
        # Fehlerfenster ist entsprechend groesser.
        # Geteilt wird die POSITIONSBERECHNUNG, nicht der Offset — und schon
        # gar nicht die Segmentwahl oben (die bleibt vorwaertsgerichtet,
        # #1667 S3).
        from services import radar_service as radar_service_mod
        from services.trip_segments import position_at_time

        _at = now_utc + timedelta(minutes=radar_service_mod.NOWCAST_HORIZON_MIN // 2)
        # `target_date` ist der Ortstag, unter dem die Segmente oben gebaut
        # wurden; ohne ihn muesste `position_at_time()` den Tag aus einem
        # UTC-Zeitstempel raten und laege oestlich/westlich der Datumsgrenze
        # daneben. Optional mit Fallback, damit bestehende Aufrufer
        # unveraendert bleiben.
        _seg_date = target_date if target_date is not None else active.start_time.date()
        # Fail-soft wie der Nowcast-Abruf darunter (ADR-0018, #1439 AC-4):
        # Der Starkregen-Hinweis ist eine ZUGABE zum Briefing. Wirft die
        # Positionsbestimmung, darf das den Hinweis kosten — nicht das
        # Briefing, in dem er stehen sollte. Beim 90-Minuten-Offset dieses
        # Pfads ist der Tagesueberlauf real erreichbar (der 27-Minuten-Offset
        # des Alarm-Pfads erreicht ihn unter den heutigen Tagesfenster-Regeln
        # nicht), die Vorwaertssuche laedt dort also wirklich den Folgetag.
        # Eigener `try` statt Aufnahme in den Nowcast-`try` unten: derselbe
        # Weg (`return None`), aber eine unterscheidbare Meldung — sonst
        # firmierte ein Positionsfehler als fehlgeschlagener Abruf.
        try:
            _pos = position_at_time(trip, active, _seg_date, _at, user_id=self._user_id)
        except Exception as e:
            logger.warning(
                "Starkregen-Kurzfristhinweis: Positionsbestimmung fuer %s "  # i18n-log
                "fehlgeschlagen (%s) — der Hinweis entfaellt, das Briefing "
                "selbst bleibt unberuehrt.",
                trip.id, e,
            )
            return None
        lat = _pos.lat
        lon = _pos.lon
        # Hoehe wandert mit, auf ganze Meter normalisiert — Begruendung wie
        # im Alarm-Pfad (Cache-Schluessel, #1991).
        _elevation_m = (
            int(round(_pos.elevation_m)) if _pos.elevation_m is not None else None
        )
        try:
            radar_svc = RadarNowcastService()
            # Issue #1329 C2: der Scheduler ist ein Hintergrund-/Cron-Prozess
            # wie der 15-Minuten-Alarm-Poll, kein direkter Nutzerklick.
            result = radar_svc.get_nowcast(
                lat, lon, elevation_m=_elevation_m, priority="polling",
                user_id=self._user_id,
            )
        except Exception as e:
            logger.warning(f"Starkregen-Kurzfristhinweis: Nowcast fehlgeschlagen fuer {trip.id}: {e}")  # i18n-log
            return None

        # Issue #2050 S2b: ein bereits LAUFENDES Ereignis hat keinen kuenftigen
        # Beginn, wenn es in der laufenden Viertelstunde endet -- an dieser
        # Bedingung brach der Briefing-Hinweis fuer genau diesen Fall ab,
        # bevor irgendetwas geprueft wurde. Die STAERKE-Schwelle bleibt
        # unangetastet: sie liest seit S2b auch das laufende Frame mit, ein
        # laufender Starkregen erfuellt sie also aus eigener Kraft.
        if result.intensity_label != INTENSITY_HEAVY:
            return None
        if result.onset_minutes is None and not result.already_running:
            return None

        # Issue #2051 S1: Ende und R4-Waechter wandern mit -- das alte
        # Zwei-Tupel konnte das Ende gar nicht transportieren. Rohdaten
        # bleiben Rohdaten: die Textformatierung passiert weiterhin im
        # NotificationService (Architektur-Grenze).
        # Issue #2050 S2b: `already_running` als fuenftes Glied. Ohne es kaeme
        # der Laufend-Zustand am Formatierer nie an -- der Renderer-Zweig
        # waere gebaut und unerreichbar.
        # Issue #2051 S3 (Adversary-Fund F002): `source_reach_minutes` als
        # SECHSTES Glied. Genau DIESER Pfad kennt keinen Vorlauf-Deckel und
        # ist damit die Flaeche, aus der der Ticket-Realfall stammt -- ohne
        # dieses Glied kaeme die Reichweite hier NIE an, waehrend die Guete
        # (haengt an Feldern, die schon im Tupel waren) sehr wohl ankommt.
        return (
            result.intensity_label, result.onset_minutes,
            result.event_end_minutes, result.event_ongoing_beyond_horizon,
            result.already_running, result.source_reach_minutes,
            # Issue #2063: exakte Frame-Zeitpunkte (Glieder 7-9).
            getattr(result, "onset_at", None),
            getattr(result, "event_end_at", None),
            getattr(result, "source_reach_at", None),
        )

    def _reset_alert_state_after_briefing(self, trip_id: str) -> None:
        """Issue #816 (B): Alert-Melde-Gedächtnis nach Briefing-Versand löschen.

        Issue #1467 S2 AG5: nur noch überschreibbare Naht — die Reset-Logik
        (inkl. fail-soft und Log) liegt in `reset_alert_memory()`, der EINEN
        Fassung für Trip und Ortsvergleich. Kein Nachbau hier.
        """
        reset_alert_memory(user_id=self._user_id, entity_id=trip_id)

    def _append_briefing_log(
        self, trip_id: str, kind: str, channels: List[str], angefordert: bool = False,
        mail_empfaenger: Optional[str] = None,
    ) -> None:
        """Issue #393: Hängt einen Briefing-Versand-Eintrag an briefing_log.json an.

        Wird von Go (GET /api/cockpit/status) read-only gelesen. Kein Bereinigen —
        das Frontend filtert auf "heute".

        Issue #1725 (Adversary F004/F006): `angefordert` hält fest, dass der
        Eintrag aus einem vom Nutzer ANGEFORDERTEN Versand stammt und nicht aus
        dem regulären Slot. Angefordert sind alle drei Wege, die AC-12
        aufzählt: SMS „heute"/„morgen" (`send_on_demand_report`), der
        Test-Versand-Knopf (`send_test_report_outcome`, gerufen von
        `api/routers/scheduler.send_test_trip_report`) und das Inbound-Kommando
        „report" (`send_test_report`, gerufen von
        `trip_command_processor._trigger_report`). Die
        Rückwärts-Ableitung in `briefing_slots._log_bezeugt_versand`
        überspringt solche Einträge — ohne das Feld nähme eine Nutzeranfrage
        dem Nutzer sein reguläres Briefing desselben Ortstags (AC-12).

        Der Eintrag selbst wird weiterhin geschrieben: ihn wegzulassen änderte
        die Cockpit-Kachel #393, und das ist eine andere Scheibe. Der
        JSON-Schlüssel heißt weiterhin `on_demand` — er ist das Wire-Format,
        das `briefing_slots` liest; Go liest die Datei nur
        (`store.LoadBriefingLog`, kein Schreibpfad), ignoriert unbekannte
        Felder und schreibt sie deshalb auch nicht weg.

        Issue #1847: `mail_empfaenger` hält fest, an WELCHE Adresse das
        Briefing per E-Mail ging — sonst ist „Versand gemeldet, Postfach leer"
        nachträglich nicht mehr auflösbar (vierte Wiederholung derselben Falle:
        #1351, #1403, #1782, #1847). Der Schlüssel `mail_to` entsteht nur, wenn
        E-Mail auch tatsächlich zugestellt wurde — ein Eintrag, der bei JEDEM
        Versand eine Adresse nennt, wäre keine Zustell-Aussage. Rein additiv:
        die bestehenden Schlüssel bleiben unverändert, Go ignoriert den neuen
        (s.o.).
        """
        # Issue #2281: duenner Wrapper um den geteilten, gesperrten Schreib-
        # Helfer (Trip/Ortsvergleich). `trip_id` bleibt zusaetzlich im Eintrag.
        from services.briefing_log import append_briefing_log

        append_briefing_log(
            self._user_id, "trip", trip_id, kind, channels, angefordert,
            mail_empfaenger,
        )

    def _convert_trip_to_segments(
        self,
        trip: "Trip",
        target_date: date,
        *,
        persist: Optional[bool] = None,
    ) -> List[TripSegment]:
        """Thin delegator — real logic lives in services.trip_segments (Issue #822).

        Behaviour is bit-identical to the previous inline implementation;
        the refactor is a pure Extract Function with no semantic change.

        Issue #2036: davor die einmalige Nachruestung der gemessenen
        Wegstrecke aus dem GPX-Bestand des Nutzers (AC-7). Sie ist der
        Produktionspfad fuer BESTANDS-Trips -- der Import-Weg (AC-6) deckt
        nur neu angelegte Etappen ab. Fail-soft und ohne Treffer folgenlos:
        der Trip laeuft dann unveraendert weiter (AC-10).

        Args:
            persist: an ``backfill_stage_distances`` durchgereicht (Issue
                #2036 CI-Nachschlag, PR #2055/#2058). ``None`` (Default)
                heisst: das Objekt-Attribut ``self.persist_backfill``
                entscheidet (Default ``True`` fuer alle Versandpfade --
                Alarm, Briefing-Dispatch, On-Demand-Fetch). Ein expliziter
                Wert hier gewinnt immer -- so ruft ``PreviewService`` diesen
                direkten Aufruf mit ``persist=False``, waehrend die
                Nebenpfade ueber ``_build_stage_trend`` /
                ``_collect_future_stage_weather`` OHNE Keyword rufen und
                stattdessen ueber das am Scheduler gesetzte Attribut
                gesteuert werden (Signaturbruch-Fix #2058: diese beiden
                Methoden werden von Test-Doubles komplett ueberschrieben).
        """
        # `getattr` mit Default: die Segment-Umwandlung ist eine reine
        # Funktion und wird auch an teilinitialisierten Instanzen gerufen
        # (kein __init__-Durchlauf, also auch kein persist_backfill-Attribut).
        effective_persist = (
            getattr(self, "persist_backfill", True) if persist is None else persist
        )
        from services.track_resolution import backfill_stage_distances
        from services.trip_segments import convert_trip_to_segments
        # `getattr`: die Segment-Umwandlung ist eine reine Funktion und wird
        # auch an teilinitialisierten Instanzen gerufen -- ohne Nutzerbezug
        # gibt es keinen GPX-Bestand, also auch nichts nachzutragen.
        user_id = getattr(self, "_user_id", None)
        if user_id:
            trip = backfill_stage_distances(
                trip, user_id, target_date, persist=effective_persist,
            )
        self._last_converted_trip = trip
        return convert_trip_to_segments(trip, target_date)

    def _clamp_segments_to_today(
        self, segments: List[TripSegment], from_date: date, today: date,
    ) -> List[TripSegment]:
        """Shift segment start_time/end_time from `from_date` to today (Issue #1325).

        Pure helper — kein Netz-/IO-Zugriff. Erhält den Uhrzeit-Anteil, nur
        das Kalenderdatum wandert um `today - from_date` Tage nach vorne.
        Ausschließlich für den Wetter-Abruf-Input im Test-Fallback-Pfad
        genutzt, damit ein veralteter Test-Trip (alle Etappen in der
        Vergangenheit) trotzdem einen echten Forecast statt eines toten
        historischen Datums bekommt.

        Issue #1727 S5b: `today` kommt PFLICHTWEISE vom Aufrufer, der ihn dort
        bereits ortsrichtig hat (`trip_local_today`). Diese Funktion sieht kein
        `Trip`-Objekt und könnte den Ortstag gar nicht selbst bestimmen — ein
        eigenes `date.today()` verschob die Segmentzeiten im Mismatch-Fenster
        um einen Tag zu wenig oder zu weit (ADR-0044).
        """
        delta_days = (today - from_date).days
        if delta_days <= 0:
            return segments
        shift = timedelta(days=delta_days)
        return [
            dataclasses.replace(
                seg,
                start_time=seg.start_time + shift,
                end_time=seg.end_time + shift,
            )
            for seg in segments
        ]

    def _clamp_segments_to_now(
        self, segments: List[TripSegment], now_utc: datetime,
    ) -> List[TripSegment]:
        """Kappt das Wetter-Abruf-Fenster auf "ab jetzt" (Issue #2417 AC-31).

        Analog zu ``WeatherExtractor._restfenster_aggregat`` (Issue #2186):
        ein bereits vollstaendig vergangenes Segment entfaellt, ein
        angebrochenes bekommt ``now_utc`` als neuen ``start_time`` -- der
        bereits verstrichene Teil der geplanten Gehzeit taucht dann weder in
        der Stundentabelle noch in der Kurzuebersicht auf. Liegt ``now_utc``
        noch VOR dem Segmentbeginn (z. B. ein frueher On-Demand-Abruf), bleibt
        das Segment unveraendert -- reines No-Op fuer diesen Fall.

        Nur fuer den Wetter-Abruf-INPUT (analog ``_clamp_segments_to_today``);
        ``target_date`` (Stage-Header, Marker, Snapshot) bleibt unberuehrt.
        """
        result: List[TripSegment] = []
        for seg in segments:
            if now_utc >= seg.end_time:
                continue
            if now_utc > seg.start_time:
                result.append(dataclasses.replace(seg, start_time=now_utc))
            else:
                result.append(seg)
        return result

    @staticmethod
    def _ab_jetzt_beschneiden(segment_weather: list, now_utc: datetime) -> list:
        """Stundenpunkte des angebrochenen ("heute"-geklemmten) Etappenteils ab
        der aktuellen Stunde (Issue #2417 AC-31, #3091).

        Seit #3091 beginnt der erste Etappenteil am Tagesfenster-Start
        (``day_window.segment_window_points``) und ignoriert den von
        ``_clamp_segments_to_now`` auf "jetzt" gesetzten Start -- die volle
        Tages-Zeitreihe enthielte wieder vergangene Stunden. Darum werden die
        Punkte VOR der aktuellen Stunde aus einer KOPIE der Zeitreihe entfernt
        (der geteilte Cache bleibt unberuehrt). Nur der geklemmte Teil
        (``start_time == now_utc``) ist betroffen.
        """
        from utils.timezone import to_utc

        grenze = to_utc(now_utc).replace(minute=0, second=0, microsecond=0)
        result = []
        for sw in segment_weather:
            ts = sw.timeseries
            if sw.has_error or ts is None or sw.segment.start_time != now_utc:
                result.append(sw)
                continue
            kopie = dataclasses.replace(
                ts, data=[dp for dp in ts.data if to_utc(dp.ts) >= grenze],
            )
            result.append(dataclasses.replace(sw, timeseries=kopie))
        return result

    @staticmethod
    def _vorwaerm_bedarf(trip, segments, target_date, trend_an: bool) -> list:
        """(Ort, Abruf-Bereiche), die der Hauptabruf beim DWD tatsaechlich anfragt -- nicht
        mehr: Zieltag-Segmente (Start je Segment), Nacht (Ziel der letzten Etappe,
        Tag und Folgetag), und die kommenden Etappen am Ort ihrer Wegpunkte, die
        Ausblick (erste 3, wenn `trend_an`) bzw. Gewitter-Vorschau (nur Etappen am
        Tag +1/+2) abfragen. Orte naeher als 0,3 Grad teilen sich einen Ausschnitt."""
        from app.day_window import display_end_time
        from providers.openmeteo import is_within_forecast_horizon
        from services.trip_day import trip_local_today

        wuensche = [
            ((s.start_point.lat, s.start_point.lon, s.start_point.elevation_m),
             {(s.start_time.date(), s.end_time.date())}) for s in segments
        ]
        # Nacht: Reihe ab Ankunft bis 06:00 des Folgetags (`fetch_night_weather`).
        ziel = segments[-1].end_point
        ankunft = display_end_time(segments[-1]).date()
        wuensche.append(
            ((ziel.lat, ziel.lon, ziel.elevation_m),
             {(ankunft, ankunft + timedelta(days=1))})
        )
        # Tagesbasis wie `_build_stage_trend`: Ortstag der Tour.
        heute = trip_local_today(trip, datetime.now(timezone.utc))
        vorschau = {target_date + timedelta(days=1), target_date + timedelta(days=2)}
        kommende = trip.get_future_stages(target_date)
        for stage in (kommende[:3] if trend_an else [s for s in kommende if s.date in vorschau]):
            if is_within_forecast_horizon(stage.date, heute):
                wuensche.extend(
                    ((w.lat, w.lon, w.elevation_m), {(stage.date, stage.date)})
                    for w in stage.waypoints
                )
        orte: list = []  # [(lat, lon, hoehe, tage)]
        for (lat, lon, hoehe), tage in wuensche:
            for ort in orte:
                if abs(ort[0] - lat) <= 0.3 and abs(ort[1] - lon) <= 0.3:
                    ort[3] |= tage
                    break
            else:
                orte.append([lat, lon, hoehe, set(tage)])
        return orte

    def _dwd_vorwaermen(
        self, trip, segments: List[TripSegment], target_date, trend_an: bool = True,
    ) -> None:
        """#2439 (S1): DWD-Tagesfenster (Zieltag, Nacht, +1, +2) vorab mit Pool 2
        laden. Nur fuer `de_direct`-Orte; Kernsuite-Naht: mit Fixture-Verzeichnis
        und unveraendertem Produktions-`BASE_URL` kein Netz. Fehler nur ins Journal."""
        try:
            from providers import dwd
            from providers.base import get_provider
            from providers.thunder_routing import thunder_provider_for

            if os.environ.get("GZ_TEST_FIXTURE_DIR") and dwd.BASE_URL == dwd.PRODUKTIV_BASE_URL:
                return
            if not segments:
                return
            from app.config import Location
            for lat, lon, hoehe, tage in self._vorwaerm_bedarf(trip, segments, target_date, trend_an):
                fenster = _tag_fenster(tage)
                if fenster and thunder_provider_for(lat, lon) == "de_direct":
                    get_provider("de_direct").prewarm_windows(
                        Location(
                            latitude=lat, longitude=lon,
                            elevation_m=None if hoehe is None else int(hoehe),
                        ), fenster,
                    )
        except Exception:
            logger.warning("Vorwärmen fehlgeschlagen", exc_info=True)  # i18n-log

    def _lade_amtliche_warnungen(self, segment_weather, segments) -> list:
        """#1539 S5: amtliche Warnungen je eindeutigem Segment-Startpunkt
        parallel (Provider ``official_alerts``). Der Worker liefert nur
        ``(alerts, unavailable, sink)``; Zuweisung an die Segmente und
        ``official_queries`` entstehen im Hauptfaden in Koordinatenreihenfolge.
        Fehler/``skipped`` -> ``[]`` + ``unavailable=True`` (#1348, nie Entwarnung)."""
        ziele: list = []
        seen_coords: set[tuple[float, float]] = set()
        for sw in segment_weather:
            if sw.has_error:
                continue
            coord = (
                round(sw.segment.start_point.lat, 3),
                round(sw.segment.start_point.lon, 3),
            )
            if coord in seen_coords:
                continue
            seen_coords.add(coord)
            ziele.append((sw, coord))

        official_queries: list = []
        try:
            from services.official_alerts import (
                collect_source_queries, get_official_alerts_with_status,
            )
            from services.parallel_fetch import fetch_ordered

            def _abruf(ziel):
                _sink: list = []
                with collect_source_queries(_sink):
                    alerts, unavailable = get_official_alerts_with_status(
                        *ziel[1],
                        window_start=segments[0].start_time,
                        window_end=segments[-1].end_time,
                    )
                return alerts, unavailable, _sink

            ergebnisse = [
                (out.item[0], out.value, out.skipped or out.error)
                for out in fetch_ordered(
                    ziele, _abruf, provider="official_alerts",
                    deadline_at=time_module.monotonic() + FETCH_WEATHER_DEADLINE_SECONDS,
                )
            ]
        except Exception as e:
            ergebnisse = [(sw, None, e) for sw, _coord in ziele]
        for sw, wert, grund in ergebnisse:
            if grund is None:
                sw.official_alerts, sw.official_alerts_unavailable, _sink = wert
                official_queries.extend(_briefing_queries(_sink, sw))
                continue
            logger.warning(
                "trip_report_scheduler: official_alerts nicht ladbar (%s)", grund,  # i18n-log
                exc_info=grund if isinstance(grund, BaseException) else None,
            )
            sw.official_alerts = []
            # Issue #1348: unerwarteter Fehler -> sicherheitsseitig warnen.
            sw.official_alerts_unavailable = True
        return official_queries

    def _fetch_weather(
        self,
        segments: List[TripSegment],
        provider=None,
        ergaenzen_bis: Optional[datetime] = None,
    ) -> List[SegmentWeatherData]:
        """
        Fetch weather data for all segments.

        Uses SegmentWeatherService with provider fallback chain.

        Args:
            segments: List of TripSegment objects
            provider: Optional WeatherProvider instance. When None (default),
                the standard OpenMeteo provider is used. Injecting a
                FixtureProvider here enables the Demo-Mode (Issue #483)
                without any Live-API call.
            ergaenzen_bis: Issue #3904 (nur Trip-Ausblick): Grenze der
                Modellende-Ergaenzung fuer das LETZTE Segment (Ankunft); die
                uebrigen bleiben bei ihrem Ende (hoechstens ein Zusatzabruf).

        Returns:
            List of SegmentWeatherData objects
        """
        from providers.base import get_provider
        from services.segment_weather import SegmentWeatherService

        # OpenMeteo with automatic regional model selection (AROME, ICON-D2, ECMWF)
        # — unless caller injects an alternative provider (Issue #483: Demo-Mode).
        if provider is None:
            provider = get_provider("openmeteo")
        service = SegmentWeatherService(provider)

        # #2439 (S2): Segmente parallel (Semaphore je Provider), Ergebnis in
        # Segmentreihenfolge. Adversary Finding F002: sobald EIN Segment trotz
        # aller Retries endgueltig gescheitert ist, bekommen spaeter startende
        # Segmente nur noch 1 Versuch (`fail_fast`), damit der >75 %-Guard einen
        # Totalausfall in Sekunden statt Minuten erkennt.
        from services.parallel_fetch import fetch_ordered

        fail_fast = threading.Event()
        ergebnisse = fetch_ordered(
            segments,
            lambda seg: _fetch_segment_mit_wiederholung(
                service, seg, self._user_id, fail_fast,
                ergaenzen_bis if seg is segments[-1] else None),
            provider="open_meteo",
            deadline_at=time_module.monotonic() + FETCH_WEATHER_DEADLINE_SECONDS,
        )
        weather_data = []
        for out in ergebnisse:
            if out.error is None and out.skipped is None and out.value is not None:
                weather_data.append(out.value)
                continue
            fehler = out.error or RuntimeError(f"Wetterabruf nicht abgeschlossen ({out.skipped})")  # i18n-log
            logger.error(f"Weather fetch failed for segment {out.item.segment_id}: {fehler}")
            weather_data.append(_fehler_platzhalter(out.item, fehler))

        return weather_data

    def _fetch_night_weather(
        self,
        last_segment: SegmentWeatherData,
    ) -> Optional[NormalizedTimeseries]:
        """
        Fetch night weather from arrival until 06:00 next morning.

        Issue #1315: thin delegator — the actual fetch lives in
        ``services.segment_weather.fetch_night_weather`` so the Vorschau
        (preview_service) can reuse the exact same behaviour (Konsolidierung,
        kein Duplikat). Versand-Verhalten unveraendert.
        """
        from services.segment_weather import fetch_night_weather
        return fetch_night_weather(last_segment, user_id=self._user_id)

    def _enrich_ensemble_for_trip(
        self,
        trip: "Trip",
        weather_data: List[SegmentWeatherData],
    ) -> None:
        """Bug #288: Add ensemble-spread confidence once per trip.

        Performs a single Ensemble-API call for the last waypoint of the
        last stage, then propagates confidence_pct / spread_t2m_k /
        spread_precip_mm onto every DataPoint of every segment. Finally,
        SegmentWeatherSummary.confidence_pct_min is set retroactively
        (the dataclass is not frozen).

        Args:
            trip: Trip whose last stage / last waypoint anchors the call.
            weather_data: Segment-weather list to enrich in-place.
        """
        from providers.base import get_provider
        from providers.openmeteo import OpenMeteoProvider
        from app.config import Location

        if not weather_data:
            return

        # 1. Issue #1983 AC-11: Anker ist der letzte Wegpunkt (end_point) des
        # LETZTEN Segments aus dem UEBERGEBENEN `weather_data` -- nicht mehr
        # der letzte Wegpunkt der gesamten Tour (`trip.stages[-1]`). Alle drei
        # Aufrufer uebergeben bereits eine etappen-spezifische Liste; der
        # Anker war bisher der einzige Teil, der das ignorierte (Spec
        # "Architektur-Befund").
        last_segment = weather_data[-1].segment
        if last_segment is None:
            return
        end_point = last_segment.end_point
        location = Location(
            latitude=end_point.lat,
            longitude=end_point.lon,
            name="Etappenziel",
            elevation_m=end_point.elevation_m,
        )

        # 2. Derive time range from weather_data
        all_starts = [w.segment.start_time for w in weather_data if w.segment]
        all_ends = [w.segment.end_time for w in weather_data if w.segment]
        if not all_starts or not all_ends:
            return
        start = min(all_starts)
        end = max(all_ends)

        # 3. Ensemble-API call (best-effort: failures must not crash report)
        provider = get_provider("openmeteo")
        if not isinstance(provider, OpenMeteoProvider):
            return
        try:
            spreads = provider._fetch_ensemble_spread(location, start, end)
        except Exception as e:
            logger.warning("_enrich_ensemble_for_trip: ensemble fetch failed: %s", e)
            return

        if not spreads:
            return

        # 4. Timestamp-normalised lookup (mirrors openmeteo.py:770-787)
        now_utc = datetime.now(timezone.utc)
        spreads_naive: Dict[datetime, "EnsembleHourStats"] = {}
        for k, v in spreads.items():
            k_naive = k.replace(tzinfo=None) if k.tzinfo is not None else k
            spreads_naive[k_naive] = v

        self._apply_ensemble_spreads(weather_data, spreads_naive, now_utc)

    def _apply_ensemble_spreads(
        self,
        weather_data: List[SegmentWeatherData],
        spreads_naive: Dict[datetime, "EnsembleHourStats"],
        now_utc: datetime,
    ) -> None:
        """Propagate pre-computed ensemble spreads onto DataPoints and set confidence_pct_min.

        No API call — works exclusively on provided data. Extracted from
        _enrich_ensemble_for_trip() to allow direct testing without a live provider.

        Issue #1983 (Gewitter S6): setzt zusaetzlich `dp.thunder_probability_pct`
        und wendet die Modelllauf-Mehrheit an -- Anhebung auf HIGH ab
        `MODELLLAUF_ANHEBUNG_MIN_PCT`, Ein-Stufen-Daempfung unter
        `MODELLLAUF_DAEMPFUNG_MAX_PCT` (AUSSER ein bereits radar-bestaetigter
        Punkt, Sicherheits-Invariante "Beobachtung schlaegt Modell", Spec
        Abschnitt "Sicherheits-Invariante").
        """
        from providers.openmeteo import compute_confidence_pct
        from app.thunder_scale import (
            MODELLLAUF_ANHEBUNG_MIN_PCT,
            MODELLLAUF_DAEMPFUNG_MAX_PCT,
            dampen_thunder_level_by_one_step,
            elevate_thunder_level_by_modelllauf,
        )
        from app.models import ThunderLevel

        # 5. Propagate confidence onto every DataPoint of every segment
        for weather_item in weather_data:
            seg = weather_item.segment
            seg_start = seg.start_time if seg is not None else None
            seg_end = seg.end_time if seg is not None else None

            # 5a. Per-DataPoint enrichment when timeseries exists
            if weather_item.timeseries is not None:
                for dp in weather_item.timeseries.data:
                    dp_ts_naive = dp.ts.replace(tzinfo=None) if dp.ts.tzinfo else dp.ts
                    stats = spreads_naive.get(dp_ts_naive)
                    if stats is None:
                        continue
                    s_t = stats.spread_t2m_k
                    s_p = stats.spread_precip_mm
                    dp.spread_t2m_k = s_t
                    dp.spread_precip_mm = s_p
                    if s_t is not None and s_p is not None:
                        dp_ts_utc = dp.ts if dp.ts.tzinfo else dp.ts.replace(tzinfo=timezone.utc)
                        lead_h = max(0.0, (dp_ts_utc - now_utc).total_seconds() / 3600.0)
                        dp.confidence_pct = compute_confidence_pct(s_t, s_p, lead_h)

                    share_pct = stats.thunder_member_share_pct
                    if share_pct is None:
                        continue
                    # AC-2..AC-9: das rohe Feld wird IMMER gesetzt, unabhaengig
                    # von Anhebung/Daempfung/neutral (Spec Anwendung Punkt 1).
                    dp.thunder_probability_pct = share_pct
                    if share_pct >= MODELLLAUF_ANHEBUNG_MIN_PCT:
                        dp.thunder_level, dp.thunder_level_signals = (
                            elevate_thunder_level_by_modelllauf(
                                dp.thunder_level, dp.thunder_level_signals
                            )
                        )
                    elif (
                        share_pct < MODELLLAUF_DAEMPFUNG_MAX_PCT
                        and "radar" not in (dp.thunder_level_signals or [])
                    ):
                        gedaempft = dampen_thunder_level_by_one_step(dp.thunder_level)
                        if gedaempft != dp.thunder_level:
                            dp.thunder_level = gedaempft
                            if gedaempft == ThunderLevel.NONE:
                                dp.thunder_level_signals = None

                # 6a. confidence_pct_min from DataPoints (SegmentWeatherSummary not frozen)
                valid_conf = [
                    dp.confidence_pct
                    for dp in weather_item.timeseries.data
                    if dp.confidence_pct is not None
                ]
                if valid_conf:
                    weather_item.aggregated.confidence_pct_min = min(valid_conf)
                    continue

            # 5b/6b. Fallback: aggregate confidence directly from spreads within
            # the segment time window (when timeseries is missing or empty)
            if seg_start is None or seg_end is None:
                continue
            seg_start_naive = (
                seg_start.replace(tzinfo=None) if seg_start.tzinfo else seg_start
            )
            seg_end_naive = (
                seg_end.replace(tzinfo=None) if seg_end.tzinfo else seg_end
            )
            spread_confs: List[float] = []
            for ts_naive, stats in spreads_naive.items():
                if ts_naive < seg_start_naive or ts_naive > seg_end_naive:
                    continue
                s_t = stats.spread_t2m_k
                s_p = stats.spread_precip_mm
                if s_t is None or s_p is None:
                    continue
                ts_utc = ts_naive.replace(tzinfo=timezone.utc)
                lead_h = max(0.0, (ts_utc - now_utc).total_seconds() / 3600.0)
                spread_confs.append(compute_confidence_pct(s_t, s_p, lead_h))
            if spread_confs:
                weather_item.aggregated.confidence_pct_min = min(spread_confs)

    def _build_stage_trend(
        self,
        trip,
        target_date: date,
        now_utc: datetime,
        tz=None,
        report_type: str = "evening",
    ):
        """
        Build trend rows for each future stage (v4.0 column layout).

        SPEC: docs/specs/modules/multi_day_trend.md v5.0

        Fix #1486: liefert ein ``TrendResult`` statt ``Optional[list[dict]]``.
        ``result.rows`` ist UNVERAENDERT der bisherige Rueckgabewert (Liste
        mit >= 1 Zeile oder ``None``) — der Thunder-Reuse-Pfad (#1275) und der
        Vorschau-Vergleich (ADR-0025/#1297) lesen genau dieses Feld weiter.
        ``result.state`` benennt zusaetzlich, WARUM der Ausblick entfaellt
        (vorher fuenf Ausstiege, alle mit demselben stummen ``None``).

        Issue #1727 S5b (ADR-0044/ADR-0051 Regel 3): ``now_utc`` ist
        PFLICHTPARAMETER ohne Default. Der Vorhersage-Horizont wird gegen den
        ORTSTAG der Tour gemessen (``trip_local_today``), nicht gegen den
        Servertag — ``stage.date`` ist ein Etappentag mit Ortstag-Semantik, ein
        Servertag daneben mischt zwei Tagesbegriffe. Und der Zeitpunkt kommt
        vom Aufrufer, weil zwischen dessen Zeitabfrage und diesem Aufruf ein
        Wetterabruf mit Retry-Backoff liegt: eine eigene Aufloesung koennte
        bereits den naechsten Ortstag tragen, waehrend ``target_date`` noch auf
        dem alten steht.

        Issue #2036 CI-Nachschlag (PR #2055/#2058): der Trend baut Segmente
        fuer BIS ZU DREI zukuenftige Etappen, nicht nur fuer ``target_date``.
        Ob ``_convert_trip_to_segments`` dabei persistiert, steuert NICHT
        ein Parameter hier (Signaturbruch fuer Test-Doubles, die diese
        Methode komplett ueberschreiben), sondern das Objekt-Attribut
        ``self.persist_backfill`` -- ``PreviewService`` schaltet es am
        Scheduler auf ``False``, bevor diese Methode gerufen wird.
        """
        from app.models import OutlookState, TrendResult
        from providers.openmeteo import (
            OPENMETEO_MAX_FORECAST_DAYS,
            is_within_forecast_horizon,
        )
        from services.trip_day import trip_local_today
        from services.weather_metrics import aggregate_stage

        future_stages = trip.get_future_stages(target_date)
        if not future_stages:
            # Klasse A: normaler Tourabschluss — bewusst KEIN Log.
            return TrendResult(rows=None, state=OutlookState.NO_STAGES)

        trend = []
        # Fix #1486: Ausfallgruende sammeln. Kommt am Ende WENIGSTENS EINE
        # Zeile zustande, gilt FOUND (Bestandsverhalten `trend if trend`);
        # sonst gewinnt UNAVAILABLE vor BEYOND_HORIZON (Stoerung geht vor
        # Information).
        failures: set = set()
        horizon_days: Optional[int] = None
        today = trip_local_today(trip, now_utc)
        # #1539 S5 Phase 1 (seriell, Hauptfaden): Umwandlung + Trip-Fortschreibung.
        vorbereitet: list = []
        for stage in future_stages[:3]:
            if not is_within_forecast_horizon(stage.date, today):
                # Fix #1486: war logger.debug — im Betrieb unsichtbar.
                logger.warning(
                    "Stage %s (%s) beyond Open-Meteo forecast horizon (today+%d), skipping trend",
                    stage.id, stage.date, OPENMETEO_MAX_FORECAST_DAYS,
                )
                failures.add(OutlookState.BEYOND_HORIZON)
                horizon_days = OPENMETEO_MAX_FORECAST_DAYS
                continue
            try:
                self._last_converted_trip = None
                segments = self._convert_trip_to_segments(trip, stage.date)
                if self._last_converted_trip is not None:
                    trip = self._last_converted_trip
                if not segments:
                    # Fix #1486: bisher voellig stumm.
                    logger.warning(
                        "Stage %s (%s): kein Ausblick — keine Segmente aufloesbar",  # i18n-log
                        stage.id, stage.date,
                    )
                    failures.add(OutlookState.UNAVAILABLE)
                    continue
                vorbereitet.append((stage, segments, trip))
            except Exception as e:
                logger.warning(f"Failed to build trend for stage {stage.id}: {e}")
                failures.add(OutlookState.UNAVAILABLE)

        # Phase 2 (parallel) + Phase 3 (seriell, Etappenreihenfolge).
        for (stage, _segs, stage_trip), seg_weather, grund in self._abrufe_fuer_etappen(vorbereitet):
            if isinstance(grund, str):
                logger.warning(
                    "Stage %s (%s): kein Ausblick — Abruf nicht abgeschlossen (%s)",  # i18n-log
                    stage.id, stage.date, grund,
                )
                failures.add(OutlookState.UNAVAILABLE)
                continue
            if grund is not None:
                logger.warning(f"Failed to build trend for stage {stage.id}: {grund}")
                failures.add(OutlookState.UNAVAILABLE)
                continue
            try:
                if not seg_weather:
                    # Fix #1486: bisher voellig stumm.
                    logger.warning(
                        "Stage %s (%s): kein Ausblick — keine Wetterdaten",  # i18n-log
                        stage.id, stage.date,
                    )
                    failures.add(OutlookState.UNAVAILABLE)
                    continue

                agg = aggregate_stage(seg_weather)

                # note bleibt trip-eigen (kein Feld von build_outlook_row),
                # aus denselben Werten berechnet, die build_outlook_row intern
                # aus `agg` ableitet.
                _thunder_name = (
                    agg.thunder_level_max.name
                    if agg.thunder_level_max is not None else "NONE"
                )
                note = _trend_note(
                    _thunder_name,
                    float(agg.precip_sum_mm or 0.0),
                    int(agg.wind_max_kmh or 0),
                    lang=self._lang,
                )
                _tz = tz if tz is not None else ZoneInfo("UTC")
                # #3047 F007: Zeilenbau in `trend_zeile` (modulweit, vom
                # Pruefkatalog direkt gefahren).
                row = trend_zeile(
                    stage_trip, agg, seg_weather,
                    fmt_weekday(stage.date, self._lang), _tz,
                    report_type=report_type, lang=self._lang,
                    # #2799 S7b2e: dieselbe Quelle wie der Hauptpfad.
                    bezug_m=bezug_fuer(self._compute_stage_stats(stage)),
                )
                # Issue #1275: explicit calendar date so the thunder forecast
                # can reuse this row (matched by date, gap-safe) instead of
                # re-fetching the same stage. Additive — consumers read only
                # their known keys (format_trend_tokens).
                row["date"] = stage.date
                row["name"] = stage.name
                row["note"] = note
                # #3396: Etappen-Konfidenz fuer die Wetterlage (F12, #479),
                # additiv wie ``date`` — Renderer lesen nur bekannte Schluessel.
                row["confidence_pct_min"] = agg.confidence_pct_min
                # #3888: Gewitterausfall der Folge-Etappe fuer `TH+:`, additiv.
                row["thunder_unavailable"] = any(
                    _gewitter_ausgefallen(sw) for sw in seg_weather)

                trend.append(row)
            except Exception as e:
                logger.warning(f"Failed to build trend for stage {stage.id}: {e}")
                failures.add(OutlookState.UNAVAILABLE)
                continue

        if trend:
            return TrendResult(rows=trend, state=OutlookState.FOUND)
        if OutlookState.UNAVAILABLE in failures:
            return TrendResult(rows=None, state=OutlookState.UNAVAILABLE)
        if OutlookState.BEYOND_HORIZON in failures:
            return TrendResult(
                rows=None,
                state=OutlookState.BEYOND_HORIZON,
                horizon_days=horizon_days,
            )
        # Unerreichbar (future_stages ist hier nicht leer und jede Etappe
        # nimmt genau einen der Ausgaenge) — fail-soft auf Klasse A.
        return TrendResult(rows=None, state=OutlookState.NO_STAGES)

    def _build_thunder_forecast_from_trend_or_fetch(
        self,
        trip,
        target_date: date,
        now_utc: datetime,
        tz: Optional[ZoneInfo],
        multi_day_trend=None,
        night_weather=None,
    ) -> Optional[dict]:
        """Issue #1275: derive the +1/+2 thunder forecast from the SAME data as
        the E-Mail-Outlook table.

        Primary path — reuse the already-built ``multi_day_trend`` rows, matched
        by explicit calendar date (``row["date"] == target_date + offset``):
        NO extra weather fetch in the evening default, where the trend exists.

        Fallback — only for offsets NOT present in the trend (trend disabled,
        typically morning, or the stage is beyond the 3-row trend window): run
        the dedicated single-stage fetch + aggregation, fail-soft.

        Issue #1402: `tz` ist PFLICHTPARAMETER (kein `=None`-Default mehr) --
        beide Aufrufer (Versandpfad + Vorschau) übergeben immer eine echte,
        aus Koordinaten aufgeloeste Zone; Tests, die den Fail-soft-Pfad ohne
        aufloesbaren Ort pruefen, übergeben weiterhin bewusst `tz=None`.

        Issue #1498 (Fall 2): beide Bauwege klemmen auf das geteilte
        Tagesfenster (Default 04-19, pro Trip konfigurierbar) — vorher las
        die Vorschau den vollen Kalendertag 00-23 und behauptete damit
        Nachtstunden („ab 02:00"), fuer die die Nacht-Tabelle derselben
        Mail mit eigener Quelle (`night_weather`) zustaendig ist; die zwei
        Aussagen widersprachen sich an einer echt zugestellten Staging-Mail.
        Die Vorschau ist eine TAGES-Aussage und nutzt dasselbe Fenster wie
        SMS/Telegram/Fusszeile (ADR-0025).

        Issue #1651: ``night_weather`` (dieselbe Reihe, die auch die
        „Nacht am Ziel"-Tabelle speist) laesst den Satz ein Gewitter
        AUSSERHALB des Fensters zusaetzlich nennen -- angehaengt an ``text``,
        die Tages-Aussage (``level``/``hour``) bleibt geklemmt. Beide
        Aufrufer (Versand und Vorschau) reichen sie durch; genau das traegt
        die Paritaet aus AC-9/AC-11.

        Issue #1727 S5b: ``now_utc`` ist PFLICHTPARAMETER und wird
        unveraendert an ``_collect_future_stage_weather`` durchgereicht —
        diese Funktion trifft selbst KEINE Tagesentscheidung (kein eigener
        Fundort), sie haelt nur den Zeitpunkt auf demselben Weg wie der
        Rest des Briefing-Aufbaus.

        Issue #2036 CI-Nachschlag (PR #2055/#2058): der Fallback-Fetch baut
        ebenfalls Segmente fuer zukuenftige Etappen (analog
        ``_build_stage_trend``) -- auch hier steuert ``self.persist_backfill``
        am Scheduler-Objekt, nicht ein Parameter hier (Begruendung s.o.).
        """
        from app.day_window import resolve_configured_window

        _rc = getattr(trip, "report_config", None)
        win_start, win_end = resolve_configured_window(
            getattr(_rc, "day_window_start_hour", None),
            getattr(_rc, "day_window_end_hour", None),
        )
        forecast, missing_dates = self.gewitter_aus_trend(
            trip, target_date, tz=tz, multi_day_trend=multi_day_trend,
            night_weather=night_weather,
        )

        if missing_dates:
            fetched = self._collect_future_stage_weather(
                trip, target_date, now_utc=now_utc, wanted_dates=missing_dates,
            )
            fetched_fc = (
                self._build_thunder_forecast(
                    fetched, target_date, tz=tz,
                    window_start=win_start, window_end=win_end,
                    night_weather=night_weather,
                )
                if fetched else None
            ) or {}
            for _offset, key in [(1, "+1"), (2, "+2")]:
                if key not in forecast and key in fetched_fc:
                    forecast[key] = fetched_fc[key]

        # Fix #1482: "Etappe existiert, aber keine Daten" von "gar keine Etappe"
        # unterscheiden. Nur der erste Fall ist eine Datenluecke und muss in der
        # Kurzform als "TH+:?" erscheinen statt als Entwarnung "TH+:-".
        # Der Marker liegt unter einem eigenen Schluessel, NICHT unter "+1"/"+2"
        # — die E-Mail-Renderer iterieren genau diese beiden und lesen dort
        # 'date'/'text'; ein Eintrag ohne diese Felder wuerde sie brechen.
        # Fail-soft wie der Rest dieser Methode: ohne Trip-Objekt (Vorschau-Pfad)
        # gibt es keine Etappenliste — dann bleibt es beim Bestandsverhalten.
        future_stages = (
            trip.get_future_stages(target_date) if trip is not None else []
        )
        stage_dates = {s.date for s in future_stages}
        gaps = {
            key
            for offset, key in [(1, "+1"), (2, "+2")]
            if key not in forecast and target_date + timedelta(days=offset) in stage_dates
        }
        if gaps:
            forecast["_gap_offsets"] = gaps

        return forecast if forecast else None

    def gewitter_aus_trend(
        self,
        trip,
        target_date: date,
        *,
        tz: Optional[ZoneInfo],
        multi_day_trend=None,
        night_weather=None,
    ) -> Tuple[dict, set]:
        """Netzfreier Teil der Gewitter-Vorschau (#1275, herausgeloest #3373):
        Eintraege ``+1``/``+2`` aus den Trend-Zeilen (Abgleich ueber
        ``row["date"] == target_date + offset``) und die Daten ohne Zeile.
        Der Versand (``_build_thunder_forecast_from_trend_or_fetch``) und das
        Beispiel der Karte "Was steht wo" leiten darueber ab."""
        from app.day_window import resolve_configured_window

        def _local(dt):
            # #1402: nie .astimezone(tz) auf einem naiven ts -- local_dt geht
            # ueber den zentralen Naiv-Guard (Hausnorm "naiv = UTC", #1345).
            return local_dt(dt, tz) if tz else dt

        _rc = getattr(trip, "report_config", None)
        win_start, win_end = resolve_configured_window(
            getattr(_rc, "day_window_start_hour", None),
            getattr(_rc, "day_window_end_hour", None),
        )
        forecast: dict = {}
        trend_by_date = {
            row["date"]: row
            for row in (multi_day_trend or [])
            if row.get("date") is not None
        }
        missing_dates: set = set()
        for offset, key in [(1, "+1"), (2, "+2")]:
            fc_date = target_date + timedelta(days=offset)
            row = trend_by_date.get(fc_date)
            if row is not None:
                forecast[key] = self._thunder_entry_from_trend_row(
                    row, fc_date, window_start=win_start, window_end=win_end,
                    # "+2" liegt jenseits der Nacht-Reihe (endet 06:00 morgen)
                    # -- dort gibt es keine Gegenquelle (Spec, Punkt 4).
                    night_hourly=(
                        _night_thunder_hours(night_weather, fc_date, _local)
                        if offset == 1 else None
                    ),
                )
            else:
                missing_dates.add(fc_date)
        return forecast, missing_dates

    def _thunder_entry_from_trend_row(
        self,
        row: dict,
        fc_date: date,
        *,
        window_start: Optional[int] = None,
        window_end: Optional[int] = None,
        night_hourly=None,
    ) -> dict:
        """Map one ``multi_day_trend`` row to a thunder_forecast entry (#1275).

        Level und "ab HH:MM" aus den ``row["hourly_thunder"]``-Proben
        (HourlyValue, bereits Ortszeit-Stunde) INNERHALB des Tagesfensters
        ``window_start``..``window_end`` (#1498 Fall 2; ``None`` -> Default
        4/19 via ``resolve_configured_window``). ``row["thunder"]``
        (Kalendertags-Maximum) dient nur noch als Fail-soft, wenn keine
        Stundenprobe im Fenster liegt. The return format matches
        ``_build_thunder_forecast`` so all downstream consumers
        (SMS/Telegram/E-Mail-Vorschau) stay unchanged.

        Issue #1402: der frühere ``tz``-Parameter wurde entfernt — er wurde
        nirgends im Funktionskörper gelesen (die Lokalisierung ist bereits
        VOR dieser Stelle in ``row["hourly_thunder"]`` erfolgt, s. o.). Ein
        ungenutzter ``tz=None``-Parameter täuschte Zeitzonen-Bezug vor, ohne
        ihn zu haben — irreführender als ein sichtbarer Rückfall.

        Issue #1474 Adversary F004: die vormals lokale ``{NONE:0,MED:1,HIGH:2}``-
        Kopie kannte ``LOW`` nicht -- Lookup warf ``KeyError`` und riss den
        Versandpfad mit. ``thunder_label_value()`` ist die geteilte Render-
        Skala (auch ``hourly_thunder`` selbst wird darüber gebaut, s.
        ``outlook.py::build_outlook_row``), also bleibt der Werte-Vergleich
        konsistent statt einer zweiten, driftenden Kopie.

        Issue #1651: ``night_hourly`` (optional, ``(Stunde, ThunderLevel)``-
        Paare aus ``night_weather``) laesst den Satz ein Gewitter AUSSERHALB
        des Fensters zusaetzlich NENNEN. Rein additiv -- ``level``/``hour``
        (die Tages-Aussage, aus der SMS und Ampel lesen) bleiben geklemmt,
        nur ``text`` waechst um den Halbsatz.
        """
        from app.day_window import (
            format_night_addendum, hour_in_window, night_addendum,
            resolve_configured_window,
        )
        from app.models import ThunderLevel
        from app.thunder_scale import (
            format_hail_note, thunder_headline_sentence, thunder_label_value,
            thunder_ordinal, thunder_signal_label, union_of_max_carriers,
        )

        win_start, win_end = resolve_configured_window(window_start, window_end)
        # Rueckabbildung Sample-Wert -> Level ueber die geteilte Render-Skala
        # selbst (#1474: keine Handkopie).
        _value_to_level = {thunder_label_value(lv): lv for lv in ThunderLevel}
        all_hourly = tuple(row.get("hourly_thunder") or ())
        windowed = [
            hv for hv in all_hourly
            if hour_in_window(int(hv.hour), win_start, win_end)
        ]
        if windowed:
            # Issue #1498 (Fall 2): Level aus den Stundenproben IM Fenster,
            # nicht aus dem Kalendertags-Maximum `row["thunder"]` — sonst
            # setzt ein reines Nachtgewitter (02:00) die Tages-Vorschau.
            # Sortierung ueber thunder_ordinal (ADR-0025, Entscheidung 3:
            # Skalen getrennt).
            level = max(
                (
                    _value_to_level.get(int(hv.value), ThunderLevel.NONE)
                    for hv in windowed
                ),
                key=thunder_ordinal,
            )
            # Issue #1680 S5b: die tragende Zutat der TAGES-Stufe, aus der
            # S5a-Traegerquelle `row["hourly_thunder_signals"]` und mit
            # DEMSELBEN Fensterfilter, der oben `windowed` erzeugt -- eine
            # zweite, unabhaengige Fensterauflösung waere genau die
            # Fehlerklasse aus #1653/#1498 (Stufe aus dem einen, Herkunft aus
            # dem anderen Fenster). Vorbild: `helpers.format_trend_tokens()`.
            carriers = union_of_max_carriers(
                (stufe, traeger)
                for stunde, stufe, traeger in (
                    row.get("hourly_thunder_signals") or ()
                )
                if hour_in_window(int(stunde), win_start, win_end)
            )
        else:
            # Fail-soft (Known Limitation): ohne Stundenproben im Fenster
            # keine Klemmung — Kalendertags-Maximum wie bisher, nie eine
            # blinde Entwarnung ueber unbeobachtete Stunden (#1331-Lehre).
            try:
                level = ThunderLevel[row.get("thunder") or "NONE"]
            except KeyError:
                level = ThunderLevel.NONE
            # Issue #1680 S5b (Spec AC-8): zu einer Stufe aus dem
            # Kalendertags-Maximum gibt es KEINE zum Fenster passende
            # Traegerquelle -- "keine Herkunft" ist hier die einzig ehrliche
            # Antwort, nicht die Herkunft irgendeiner unbeobachteten Stunde.
            carriers = None
        when = None
        hour = None
        if level != ThunderLevel.NONE:
            hours = [
                int(hv.hour)
                for hv in windowed
                if hv.value == thunder_label_value(level)
            ]
            if hours:
                hour = min(hours)
                when = f"{hour:02d}:00"
        # Issue #2028: Satzkopf aus der EINEN Quelle (Fetch-Weg nutzt dieselbe).
        # LOW-Herkunft aus DERSELBEN `carriers`-Rechnung, die unten den
        # ·-Zusatz speist (#2176).
        lang = self._lang
        text = thunder_headline_sentence(level, when, carriers, lang=lang)
        # Issue #1680 S5b: die Herkunft steht unmittelbar hinter der
        # Tagesaussage -- VOR dem Nacht-Halbsatz und (weil sie Teil von `text`
        # ist) auch vor dem Hagel-Zusatz, den erst der Renderer anhaengt.
        # Der Level-Check steht bewusst HIER, am Wirkort: "Kein Gewitter
        # erwartet" traegt nie eine Herkunft (Spec AC-6), und ohne
        # Traegerliste entsteht kein leerer ·-Trenner (Spec AC-11).
        if level != ThunderLevel.NONE and carriers:
            text += " · " + ", ".join(thunder_signal_label(n, lang=lang) for n in carriers)
        # Issue #2205: Hagel je Stunde aus `row["hourly_hail"]` (Stunden mit
        # bestaetigtem Hagel, `build_outlook_row`) -- NICHT `row["hail"]`, das
        # den ganzen Kalendertag inkl. Nacht abdeckt. Tages-Hagel ueber
        # DIESELBE `windowed`-Menge wie die Stufe (wie der Rueckfall ueber
        # `thunder_dps`); ohne Stundenprobe im Fenster Fail-soft wie `level`.
        _hail_hours = {int(h) for h in (row.get("hourly_hail") or ())}
        if not windowed:
            day_hail = row.get("hail")
        elif any(int(hv.hour) in _hail_hours for hv in windowed):
            day_hail = True
        elif row.get("hail") is True:
            day_hail = False
        else:
            day_hail = row.get("hail")
        # Tages-Hagel steht hinter der Herkunft und VOR dem Nacht-Halbsatz --
        # der Renderer haengt seit #2205 nichts mehr an die ganze Zeile.
        _day_hail_note = format_hail_note(day_hail, lang=lang)
        if _day_hail_note:
            text += f" · {_day_hail_note}"
        # Issue #1651: das Gewitter AUSSERHALB des Fensters wird angehaengt
        # genannt. Quelle sind dieselben, ohnehin vorliegenden Stundenproben
        # der Zeile -- fuer 00:00-06:00 des Folgetags schlaegt `night_hourly`
        # sie, weil dieselbe Reihe daneben als Nacht-Tabelle steht.
        own_hourly = [
            (int(hv.hour), _value_to_level.get(int(hv.value), ThunderLevel.NONE),
             True if int(hv.hour) in _hail_hours else None)
            for hv in all_hourly
        ]
        add = night_addendum(own_hourly, night_hourly, win_start, win_end)
        if add:
            text += format_night_addendum(*add, lang=lang)
        return {
            "date": fmt_date_numeric(fc_date, lang),
            "level": level,
            # ADR-0025, Entscheidung 4: die Stunde wird durchgereicht, damit der
            # SMS-Pfad sie nicht erfinden muss. None = keine Stunde bekannt.
            "hour": hour,
            "text": text,
            # Issue #1475 Nachbesserung (Punkt 4a): auch der PRIMAERE Pfad
            # (Trend-Zeile, Abend-Default) traegt das Hagel-Kennzeichen --
            # sonst waere der Wurzelfix im Regelbetrieb wirkungslos und nur
            # im Fallback-Fetch sichtbar. Issue #2205: fensterbezogen wie
            # `level` (SMS `+HL` passt damit zu `TH+`).
            "hail": day_hail,
            # Issue #3888: nur die Kurzform liest den Schluessel (`TH+:…?`).
            "thunder_unavailable": bool(row.get("thunder_unavailable")),
        }

    def _collect_future_stage_weather(
        self,
        trip,
        target_date: date,
        now_utc: datetime,
        wanted_dates=None,
    ) -> List[SegmentWeatherData]:
        """Issue #1275: fetch weather for the actual next future stages,
        aggregated later across ALL their segments.

        Issue #1402: der frühere ``tz``-Parameter wurde entfernt — er wurde
        nirgends im Funktionskörper gelesen (diese Methode liefert rohe
        ``SegmentWeatherData``, keine formatierten Uhrzeiten; die
        Lokalisierung passiert erst nachgelagert). Ein ungenutzter
        ``tz=None``-Parameter täuschte Zeitzonen-Bezug vor, ohne ihn zu
        haben.

        Used only as the FALLBACK when the multi-day trend does not already
        cover a needed offset (see _build_thunder_forecast_from_trend_or_fetch).
        ``wanted_dates`` limits the fetch to exactly the uncovered calendar
        day(s); defaults to {+1, +2}.

        Reuses the exact fetch/enrich chain of `_build_stage_trend` so the
        thunder forecast and the E-Mail-Outlook table share ONE data source.
        Matching is by explicit calendar date (``stage.date == target_date +
        offset``), NOT by list position — a rest day (no stage on that
        calendar day) therefore yields an absent entry instead of silently
        borrowing a later stage's weather (see spec Known Limitations).

        Fail-soft: a per-stage fetch error is logged and the stage skipped, so
        the corresponding TH+ key is simply absent (SMS shows ``TH+:-``) —
        the report is never blocked.

        Issue #1727 S5b (ADR-0044/ADR-0051 Regel 3): ``now_utc`` ist
        PFLICHTPARAMETER, der Horizont wird gegen den ORTSTAG der Tour
        gemessen. Dieser Rueckfall liegt noch HINTER dem Trend-Bauweg, also
        noch spaeter im Wetterabruf — eine eigene Zeitaufloesung koennte hier
        bereits auf dem naechsten Ortstag stehen (s. ``_build_stage_trend``).
        """
        from providers.openmeteo import is_within_forecast_horizon
        from services.trip_day import trip_local_today

        # #1498 (Fall 2, Beifang): ohne Trip-Objekt (Vorschau-Pfad, s.
        # Fail-soft-Zusage oben und #1482-Guard im Aufrufer) gibt es keine
        # Etappenliste — vorher stuerzte genau dieser Fall mit
        # AttributeError, sobald der Trend einen Offset nicht abdeckte.
        # Issue #1727 S5b: Reihenfolge bewusst UNVERAENDERT — dieser Ausstieg
        # steht VOR der Zonen-Aufloesung, die ohne Trip nicht ginge.
        if trip is None:
            return []

        collected: List[SegmentWeatherData] = []
        today = trip_local_today(trip, now_utc)
        wanted = wanted_dates if wanted_dates is not None else {
            target_date + timedelta(days=1),
            target_date + timedelta(days=2),
        }
        # #1539 S5 Phase 1 (seriell, Hauptfaden): Umwandlung + Trip-Fortschreibung.
        vorbereitet: list = []
        for stage in trip.get_future_stages(target_date):
            if stage.date not in wanted:
                continue
            if not is_within_forecast_horizon(stage.date, today):
                continue
            try:
                self._last_converted_trip = None
                segments = self._convert_trip_to_segments(trip, stage.date)
                if self._last_converted_trip is not None:
                    trip = self._last_converted_trip
                if not segments:
                    continue
                vorbereitet.append((stage, segments, trip))
            except Exception as e:
                logger.warning(
                    f"Thunder-forecast fetch failed for stage {stage.id}: {e}"
                )
        # Phase 2 (parallel) + Phase 3 (seriell, Etappenreihenfolge).
        for (stage, _segs, _trip), seg_weather, grund in self._abrufe_fuer_etappen(vorbereitet):
            if grund is not None:
                logger.warning(
                    f"Thunder-forecast fetch failed for stage {stage.id}: {grund}"
                )
                continue
            if seg_weather:
                collected.extend(seg_weather)
        return collected

    def _folge_etappen_konfidenz(
        self,
        trip,
        target_date: date,
        *,
        now_utc: datetime,
        tz,
    ) -> List[Optional[int]]:
        """#3396: Konfidenz der naechsten bis zu 3 Folge-Etappen (Fallback der
        Wetterlage, wenn kein verwertbarer Trend vorliegt).

        Vorbereitung wie Trend-Phase 1 (``_build_stage_trend``): Horizont gegen
        den Ortstag (``trip_local_today``), ``_convert_trip_to_segments`` mit
        Trip-Fortschreibung; Abruf ueber ``_abrufe_fuer_etappen``. Es werden
        keine Zeilen gerendert. Liefert je Folge-Etappe im Horizont (in
        Etappenreihenfolge, also ein Praefix von ``get_future_stages()[:3]``)
        ``aggregate_stage(...).confidence_pct_min``; ``None`` bei Fehler oder
        ohne Daten (fail-soft). ``tz`` ist Pflicht ohne stillen Default
        (Zeitzonen-Waechter #1402) und bleibt fuer die Schnittstellen-Paritaet
        mit ``_build_stage_trend`` erhalten; der Horizont misst am Ortstag.
        """
        from providers.openmeteo import is_within_forecast_horizon
        from services.trip_day import trip_local_today
        from services.weather_metrics import aggregate_stage

        today = trip_local_today(trip, now_utc)
        etappen = [
            stage for stage in trip.get_future_stages(target_date)[:3]
            if is_within_forecast_horizon(stage.date, today)
        ]
        werte: dict = {stage.date: None for stage in etappen}
        vorbereitet: list = []
        for stage in etappen:
            try:
                self._last_converted_trip = None
                segments = self._convert_trip_to_segments(trip, stage.date)
                if self._last_converted_trip is not None:
                    trip = self._last_converted_trip
                if segments:
                    vorbereitet.append((stage, segments, trip))
            except Exception as e:
                logger.warning(f"Wetterlage-Fallback: Etappe {stage.id} nicht vorbereitet: {e}")  # i18n-log
        if not vorbereitet:
            return list(werte.values())
        for (stage, _segs, _trip), seg_weather, grund in self._abrufe_fuer_etappen(vorbereitet):
            if grund is not None:
                logger.warning(f"Wetterlage-Fallback: Abruf Etappe {stage.id} fehlgeschlagen: {grund}")  # i18n-log
                continue
            if not seg_weather:
                continue
            try:
                werte[stage.date] = aggregate_stage(seg_weather).confidence_pct_min
            except Exception as e:
                logger.warning(f"Wetterlage-Fallback: Etappe {stage.id} nicht auswertbar: {e}")  # i18n-log
        return list(werte.values())

    def _abrufe_fuer_etappen(self, vorbereitet: list) -> list:
        """#1539 S5: gemeinsamer Netzteil von Trend und Gewitter-Fallback.

        ``vorbereitet``: ``(stage, segments, trip)`` je Etappe aus der seriellen
        Phase 1 (``trip`` = Stand NACH dieser Etappe). Je Etappe laufen
        ``_fetch_weather`` + ``_enrich_ensemble_for_trip`` parallel (Provider
        ``open_meteo``, endliche Frist). Liefert in Eingabereihenfolge
        ``(item, seg_weather | None, grund)``; ``grund`` ist ``None``, die
        Ausnahme oder der ``skipped``-Grund (``deadline``/``timeout``)."""
        from contextlib import nullcontext

        from providers.call_log import override_call_source, resolve_call_source
        from services.parallel_fetch import fetch_ordered
        from services.segment_weather import nimmt_ergaenzen_bis

        # Diagnose-Herkunft (#338) HIER aufloesen: der Worker kennt die Frames
        # `_build_stage_trend`/`render_sms_preview` nicht (Muster S3).
        quelle = resolve_call_source()

        # #3904: nur der Ausblick ergaenzt bis zur Ortsmitternacht der Ankunft
        # (Nachtzusatz); Zeitplaner-Ersatz mit fester Signatur bleibt unberuehrt.
        bis_moeglich = nimmt_ergaenzen_bis(self._fetch_weather)

        def _abruf(item):
            _stage, segments, trip = item
            bis = {"ergaenzen_bis": _ortsmitternacht(segments)} if bis_moeglich else {}
            with override_call_source(quelle) if quelle != "unbekannt" else nullcontext():
                seg_weather = self._fetch_weather(segments, **bis)
                if seg_weather:
                    self._enrich_ensemble_for_trip(trip, seg_weather)
            return seg_weather

        ergebnisse = fetch_ordered(
            vorbereitet, _abruf, provider="open_meteo",
            deadline_at=time_module.monotonic() + FETCH_WEATHER_DEADLINE_SECONDS,
        )
        return [(out.item, out.value, out.skipped or out.error) for out in ergebnisse]

    def _build_thunder_forecast(
        self,
        segments,
        target_date: date,
        tz: Optional[ZoneInfo],
        *,
        window_start: Optional[int] = None,
        window_end: Optional[int] = None,
        night_weather=None,
    ) -> Optional[dict]:
        """
        Build thunder forecast for +1 and +2 days.

        Issue #1275: aggregates the thunder level over ALL segments of the
        given future stage(s) — not just a single (today's-last) segment — so
        SMS/Telegram/E-Mail-Vorschau agree with the E-Mail-Outlook table (which
        uses ``aggregate_stage`` over the same future-stage segments). A data
        point counts for a calendar day by its LOCAL date (TZ-correct).

        Args:
            segments: A single ``SegmentWeatherData`` (back-compat) or a list
                of them — typically the segments of the actual next stage(s).
            target_date: Base date; entries are keyed by day offset (+1/+2).
            tz: Trip timezone for local-date/-hour resolution. Kann `None`
                sein (s. u.), ist aber PFLICHT anzugeben -- kein stiller
                Default mehr.

        Returns:
            Dict with "+1" and/or "+2" entries, or None if no thunder data.

        Issue #1402: `tz` ist jetzt PFLICHTPARAMETER (kein `=None`-Default
        mehr) -- alle Aufrufer (der interne Kettenaufruf aus
        `_build_thunder_forecast_from_trend_or_fetch` UND alle Tests)
        übergeben ihn bereits immer explizit, wenn auch teils bewusst als
        `None` (fail-soft-Pfade ohne aufloesbaren Ort). Ein WEGGELASSENER
        Aufruf faellt jetzt sofort mit `TypeError` auf, statt lautlos UTC zu
        rendern.

        Issue #1474 Adversary F005: die vormals lokale ``{NONE:0,MED:1,HIGH:2}``-
        Kopie kannte ``LOW`` nicht -- ``_ORD.get(lv, 0)`` gab LOW denselben
        Rang wie NONE (konnte gegen NONE verlieren) UND der Text-Zweig fiel
        mangels eigenem LOW-Fall in den ELSE-Zweig ("Starkes Gewitter
        erwartet"), das genaue Gegenteil der AC-6-Deckelung. ``thunder_ordinal()``
        ist die geteilte Sortier-Skala -- kein zweites, driftendes Ordinal.
        """
        from app.models import ThunderLevel
        from app.thunder_scale import (
            format_hail_note, thunder_headline_sentence, thunder_ordinal,
            thunder_signal_label,
        )
        # Issue #1475 Nachbesserung (Punkt 4a): das Hagel-Aggregat kommt ueber
        # den kanonischen Basis-Metrik-Weg (``summarize_points`` ->
        # ``_compute_hail_flag`` -> ``hail_priority``) statt ueber einen
        # direkten Renderer-Import — der Scheduler darf per Architektur-Wache
        # (tests/unit/test_notification_service.py) nichts aus ``output``
        # ziehen ausser dem einen erlaubten geteilten Baustein.
        from services.weather_metrics import summarize_points

        # Back-compat: accept a single SegmentWeatherData. Duck-typed rather
        # than isinstance() to survive the app.models / src.app.models
        # dual-import split.
        if not isinstance(segments, (list, tuple)):
            segments = [segments]
        if not segments:
            return None

        def _local(dt):
            # Issue #1402: NIE .astimezone(tz) direkt auf einem naiven dp.ts
            # -- das deutet die Prozess-Zeitzone statt der Hausnorm "naiv =
            # UTC" (#1345). local_dt() geht ueber den zentralen Naiv-Guard.
            return local_dt(dt, tz) if tz else dt

        # Issue #1498 (Fall 2): nur Stunden im geteilten Tagesfenster zaehlen
        # — die Vorschau ist eine Tages-Aussage; Nachtstunden gehoeren der
        # Nacht-Tabelle. Liegt im Fenster gar kein Datenpunkt, entsteht KEIN
        # Eintrag — das greift in `_gap_offsets` (#1482) als ehrliche
        # Datenluecke ("?") statt einer blinden Entwarnung (#1331-Lehre).
        from app.day_window import (
            format_night_addendum, hour_in_window, night_addendum,
            resolve_configured_window,
        )
        win_start, win_end = resolve_configured_window(window_start, window_end)

        forecast = {}
        for offset, key in [(1, "+1"), (2, "+2")]:
            fc_date = target_date + timedelta(days=offset)
            # Issue #1651: der volle Kalendertag wird zuerst gesammelt, damit
            # die Stunden AUSSERHALB des Fensters fuer den Nacht-Zusatz zur
            # Verfuegung stehen. `thunder_dps` -- die Tages-Aussage -- bleibt
            # unveraendert auf das Fenster geklemmt (#1498 Fall 2).
            day_dps = [
                dp
                for sw in segments
                if sw.timeseries and sw.timeseries.data
                for dp in sw.timeseries.data
                if _local(dp.ts).date() == fc_date and dp.thunder_level
            ]
            thunder_dps = [
                dp for dp in day_dps
                if hour_in_window(_local(dp.ts).hour, win_start, win_end)
            ]
            if not thunder_dps:
                continue

            # F002: determine the peak level first, then the CHRONOLOGICALLY
            # earliest data point carrying it — never rely on segment/list
            # order (two segments both HIGH at different hours must yield the
            # earlier hour). Mirrors _thunder_entry_from_trend_row's min()-logic.
            level = max(
                (dp.thunder_level for dp in thunder_dps),
                key=thunder_ordinal,
            )
            earliest_ts = min(
                dp.ts for dp in thunder_dps if dp.thunder_level == level
            )
            earliest_local = _local(earliest_ts)
            when = earliest_local.strftime("%H:%M")
            # Issue #1680 S5b: der ohnehin vorhandene summarize_points()-Aufruf
            # (bisher nur fuer `hail_flag`, s.u.) wird in eine Variable
            # gehoben und zusaetzlich um die Traegerliste der Tagesstufe
            # gelesen. Beide Groessen entstehen ueber DIESELBE `thunder_dps`-
            # Menge, aus der auch `level` stammt -- kein zweiter Datenzugriff,
            # keine zweite Fensterfilterung.
            # Issue #2176: der Aufruf steht jetzt VOR dem Textbau, weil die
            # LOW-Aussage die Traegerliste selbst braucht (herkunftsabhaengig).
            summary = summarize_points(thunder_dps)
            carriers = getattr(summary, "thunder_level_max_signals", None)
            # Issue #2028: Satzkopf aus der EINEN Quelle (wortgleich zum
            # Trend-Weg); `when` ist hier immer gesetzt.
            text = thunder_headline_sentence(level, when, carriers, lang=self._lang)
            # Herkunft unmittelbar hinter der Tagesaussage, VOR dem
            # Nacht-Halbsatz (und damit vor dem Hagel-Zusatz des Renderers).
            # Level-Check am Wirkort (Spec AC-6), Traeger-Guard gegen den
            # leeren ·-Trenner bei Alt-Fixturen ohne Traegerfeld (AC-11).
            if level != ThunderLevel.NONE and carriers:
                text += " · " + ", ".join(
                    thunder_signal_label(n, lang=self._lang) for n in carriers
                )
            # Issue #2205: Tages-Hagel (dieselbe `thunder_dps`-Menge) hinter
            # der Herkunft und VOR dem Nacht-Halbsatz, wortgleich zum Trend-Weg.
            _day_hail_note = format_hail_note(
                getattr(summary, "hail_flag", None), lang=self._lang,
            )
            if _day_hail_note:
                text += f" · {_day_hail_note}"
            # Issue #1651: Nacht-Zusatz, wortgleich zum Trend-Weg (eine
            # Wortlaut-Quelle: format_night_addendum). `night_weather` reicht
            # nur bis 06:00 des Folgetags und ist deshalb allein fuer "+1"
            # eine Gegenquelle; "+2" traegt ausschliesslich seine eigene Reihe.
            add = night_addendum(
                [(_local(dp.ts).hour, dp.thunder_level,
                  getattr(dp, "hail_flag", None)) for dp in day_dps],
                _night_thunder_hours(night_weather, fc_date, _local)
                if offset == 1 else None,
                win_start, win_end,
            )
            if add:
                text += format_night_addendum(*add, lang=self._lang)
            forecast[key] = {
                "date": fmt_date_numeric(fc_date, self._lang),
                "level": level,
                # ADR-0025, Entscheidung 4: echte Stunde durchreichen statt sie
                # im SMS-Renderer zu erfinden. Bei NONE gibt es keine Stunde.
                "hour": None if level == ThunderLevel.NONE else earliest_local.hour,
                "text": text,
                # Issue #1475 Nachbesserung (Punkt 4a): Hagel-Kennzeichen der
                # Vorschau — ueber DIESELBE thunder_dps-Menge, die auch
                # level/hour liefert (kein zweiter Datenzugriff). Beeinflusst
                # `level` an keiner Stelle (AC-10).
                "hail": getattr(summary, "hail_flag", None),
                # Issue #3888: `segments` mischt +1 und +2 -- es zaehlen nur
                # Segmente mit Punkten an diesem Kalendertag.
                "thunder_unavailable": any(
                    _gewitter_ausgefallen(sw)
                    and any(_local(dp.ts).date() == fc_date for dp in sw.timeseries.data)
                    for sw in segments
                ),
            }

        return forecast if forecast else None
