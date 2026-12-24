"""Staging-Wetter-Anker setzen (Issue #2244).

SPEC: docs/specs/modules/feat_2244_staging_wetter_anker.md

Schreibt fuer einen Trip bzw. einen Ort eines Ortsvergleichs einen Anker, der
um definierte Deltas von den frischen Wetterwerten abweicht (Anker = frisch -
Delta). Danach loest der Validator den ECHTEN Scheduler-Lauf aus; der Detektor
sieht "frisch" dann um genau Delta hoeher.

Nur Test-Infrastruktur: die Core-Route (``api/routers/internal.py``) laesst den
Aufruf ausschliesslich bei ``GZ_ENV == "staging"`` zu. Der Dienst aendert weder
Detektor, Engine, Serialisierer noch Scheduler; er nutzt
- denselben Frisch-Abruf wie der Detektor (geteilter 10-Minuten-Cache),
- die vorhandenen Serialisierer (``save_dated`` bzw. ``CompareWeatherSnapshotService.save``),
- die vorhandenen Zustands-Dienste fuer den Reset.

Gates (Ruhezeit, Briefing steht an, pausierter Trip, stummer Vergleich) werden
nur gemeldet (``warnings``), nie umgangen. Nutzerdaten (Trips, Presets) werden
nie veraendert. ``user_id`` stammt immer aus dem Auth-Kontext des Aufrufers.
"""
from __future__ import annotations

import dataclasses
import math
from datetime import date, datetime, timezone
from typing import Any, Optional

from app.models import ThunderLevel
from services.weather_change_detection import (
    _ALERT_METRIC_TO_SUMMARY_FIELD,
    _ONSET_SUMMARY_FIELDS,
)

#: Erlaubte Delta-Felder: die numerischen Summary-Felder der
#: Change-Detection-Feld-Map; Zeitpunkt-Felder (Beginn-Weiche) sind
#: ausgeschlossen.
ERLAUBTE_FELDER: frozenset[str] = frozenset(
    feld for feld in _ALERT_METRIC_TO_SUMMARY_FIELD.values()
    if feld not in _ONSET_SUMMARY_FIELDS
) | {"snow_depth_cm", "temp_night_min_c"}  # Issue #3945: ohne eigenen ``AlertMetric``

SURFACES = ("trip", "compare")

_GEWITTER_STUFEN = list(ThunderLevel)


class AnkerFehler(Exception):
    """Abbruch mit HTTP-Status und stabiler Fehlerkennung (Katalog
    ``api.fehler.<code>``). Wird vor jedem Schreiben geworfen."""

    def __init__(self, status: int, code: str, **params: object) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.params = params


# ───────────────────────────── Validierung ─────────────────────────────


def validiere(surface: Any, location_id: Any, deltas: Any) -> dict[str, float]:
    """Prueft den Aufruf vollstaendig, bevor irgendetwas gelesen oder
    geschrieben wird; liefert die Deltas als ``float``."""
    if surface not in SURFACES:
        raise AnkerFehler(400, "invalid_surface", surface=str(surface))
    if surface == "compare" and not (isinstance(location_id, str) and location_id):
        raise AnkerFehler(400, "location_id_required")
    if not isinstance(deltas, dict) or not deltas:
        raise AnkerFehler(400, "invalid_delta", metric="deltas")
    unbekannt = sorted(str(k) for k in deltas if k not in ERLAUBTE_FELDER)
    if unbekannt:
        raise AnkerFehler(
            400, "unknown_metric", metric=", ".join(unbekannt),
            erlaubt=", ".join(sorted(ERLAUBTE_FELDER)),
        )
    geprueft: dict[str, float] = {}
    for feld, wert in deltas.items():
        gueltig = (
            isinstance(wert, (int, float)) and not isinstance(wert, bool)
            and math.isfinite(wert)
        )
        if not gueltig:
            raise AnkerFehler(400, "invalid_delta", metric=feld)
        geprueft[feld] = float(wert)
    return geprueft


# ───────────────────────────── Delta-Rechnung ─────────────────────────────


def _zahl(feld: str, wert: Any) -> Optional[float]:
    """Summary-Wert als Zahl; Gewitterstufe als Ordinalzahl (NONE=0..HIGH=3)."""
    if wert is None:
        return None
    if feld == "thunder_level_max":
        return float(_GEWITTER_STUFEN.index(ThunderLevel(wert)))
    return float(wert)


def _zurueck(feld: str, zahl: float) -> Any:
    """Ankerwert in den Typ des Summary-Felds zurueck; die Gewitterstufe wird
    auf die Skala begrenzt (kein Zwischenwert)."""
    if feld == "thunder_level_max":
        index = min(max(int(round(zahl)), 0), len(_GEWITTER_STUFEN) - 1)
        return _GEWITTER_STUFEN[index]
    return zahl


def verschiebe(summary, deltas: dict[str, float]):
    """Neue Summary mit ``feld = frisch - delta`` je Delta-Feld.

    Rueckgabe ``(summary_neu, fresh, anchor)``; ``fresh``/``anchor`` tragen
    die Zahlenwerte (Gewitter als Ordinalzahl, begrenzt). Ein Feld ohne
    Frischwert bleibt ohne Anker (``None``)."""
    fresh: dict[str, Optional[float]] = {}
    anchor: dict[str, Optional[float]] = {}
    ersatz: dict[str, Any] = {}
    for feld, delta in deltas.items():
        frisch = _zahl(feld, getattr(summary, feld, None))
        fresh[feld] = frisch
        if frisch is None:
            anchor[feld] = None
            continue
        ersatz[feld] = _zurueck(feld, frisch - delta)
        anchor[feld] = _zahl(feld, ersatz[feld])
    return dataclasses.replace(summary, **ersatz), fresh, anchor


#: Felder, die der Alarm aus der Stundenreihe liest statt aus dem Aggregat
#: (Issue #3944, ``ampel_alarm._werte``, Seite „beide").
STUNDENFELDER: tuple[str, ...] = ("freezing_level_m",)


def verschiebe_reihe(reihe, deltas: dict[str, float]):
    """Neue Stundenreihe mit ``feld = frisch - delta`` je Stunde fuer die
    ``STUNDENFELDER``; ohne solches Delta oder ohne Reihe unveraendert. Der
    geteilte Wetter-Cache wird nie veraendert (Kopie)."""
    felder = {f: deltas[f] for f in STUNDENFELDER if deltas.get(f)}
    if reihe is None or not felder:
        return reihe
    return dataclasses.replace(reihe, data=[
        dataclasses.replace(p, **{
            f: getattr(p, f) - d for f, d in felder.items() if getattr(p, f) is not None})
        for p in reihe.data
    ])


# ───────────────────────────── Reset ─────────────────────────────


def _tageszaehler_zuruecksetzen(user_id: str) -> None:
    """Tageszaehler des Nutzers auf 0 (alle Zonen), Read-Modify-Write: Datum
    und unbekannte Felder bleiben erhalten."""
    from services import alert_daily_limit
    from services.file_lock import atomic_write_json

    pfad = alert_daily_limit._counter_path(user_id)
    if not pfad.exists():
        return
    zonen = alert_daily_limit._load_zones(pfad)
    for eintrag in zonen.values():
        if isinstance(eintrag, dict):
            eintrag["count"] = 0
            eintrag.pop("escalation_breakthroughs", None)
            eintrag.pop("max_urgency_sent", None)
    atomic_write_json(pfad, {"zones": zonen})


def _zustand_zuruecksetzen(
    user_id: str, scope: str, throttle_key: str, state_id: str, reset: bool,
) -> dict[str, bool]:
    """Cooldown, Melde-Gedaechtnis und Tageszaehler des Ziels; bei
    ``reset=False`` bleibt alles unberuehrt."""
    if not reset:
        return {"throttle": False, "alert_state": False, "daily_count": False}
    from services.alert_state import AlertStateService
    from services.throttle_store import ThrottleStore

    ThrottleStore(user_id).clear(scope, throttle_key)
    AlertStateService(user_id=user_id).reset(state_id)
    _tageszaehler_zuruecksetzen(user_id)
    return {"throttle": True, "alert_state": True, "daily_count": True}


# ───────────────────────────── Trip ─────────────────────────────


def _lade_trip(user_id: str, trip_id: str):
    from app.loader import load_all_trips

    trip = next((t for t in load_all_trips(user_id=user_id) if t.id == trip_id), None)
    if trip is None:
        raise AnkerFehler(404, "trip_nicht_gefunden", trip_id=trip_id, user_id=user_id)
    return trip


def _entferne_trip_kanal_anker(user_id: str, trip_id: str) -> None:
    """Rollierende Kanal-Anker dieses Trips (inkl. kanalloser Altdatei)."""
    from app.loader import get_snapshots_dir

    ordner = get_snapshots_dir(user_id)
    if not ordner.is_dir():
        return
    for pfad in ordner.iterdir():
        name = pfad.name
        if name == f"{trip_id}_alarm_anchor.json" or (
            name.startswith(f"{trip_id}_alarm_anchor_") and name.endswith(".json")
        ):
            pfad.unlink(missing_ok=True)


def _trip_warnungen(user_id: str, trip, now: datetime) -> list[str]:
    from services.trip_alert import TripAlertService
    from services.trip_report_scheduler import trip_pausiert

    dienst = TripAlertService(user_id=user_id)
    warnungen = []
    if dienst._is_quiet_hours(trip, now):
        warnungen.append("quiet_hours_active")
    if dienst._is_briefing_imminent(trip, now):
        warnungen.append("briefing_due")
    if trip_pausiert(trip, now):
        warnungen.append("trip_paused")
    return warnungen


def _frisch_trip(user_id: str, segmente: list, enrich_snow: bool = False, nacht_tz=None) -> list:
    """Derselbe Abruf wie ``TripAlertService._fetch_fresh_weather``."""
    from providers.base import get_provider
    from services.segment_weather import (
        NACHT_IM_ALARM, SegmentWeatherService, fetch_night_weather, mit_nachtwert,
    )

    dienst = SegmentWeatherService(get_provider("openmeteo"))
    frisch = [
        dienst.fetch_segment_weather(
            seg, enrich_ensemble=False, enrich_snow=enrich_snow,
            priority="alert_check", user_id=user_id,
        )
        for seg in segmente
    ]
    if nacht_tz is None:
        return frisch
    return mit_nachtwert(frisch, fetch_night_weather(
        frisch[-1], user_id=user_id, **NACHT_IM_ALARM), nacht_tz)


def _trip_anker(user_id: str, trip_id: str, deltas: dict, reset: bool, now: datetime) -> dict:
    from services.trip_alert import trip_abruf_zusatz
    from services.trip_day import trip_local_today
    from services.trip_segments import convert_trip_to_segments
    from services.weather_snapshot import WeatherSnapshotService

    trip = _lade_trip(user_id, trip_id)
    heute = trip_local_today(trip, now)
    segmente = convert_trip_to_segments(trip, heute)
    if not segmente:
        raise AnkerFehler(409, "trip_not_active_today", trip_id=trip_id, datum=heute.isoformat())
    frisch = _frisch_trip(user_id, segmente, **trip_abruf_zusatz(trip, heute))
    anker, fresh, anchor = [], {}, {}
    for seg in frisch:
        summary, f, a = verschiebe(seg.aggregated, deltas)
        anker.append(dataclasses.replace(
            seg, aggregated=summary, timeseries=verschiebe_reihe(seg.timeseries, deltas)))
        # Antwort: erster Segmentwert je Feld (Referenz fuer den Validator).
        for feld in deltas:
            if fresh.get(feld) is None:
                fresh[feld], anchor[feld] = f[feld], a[feld]
    WeatherSnapshotService(user_id=user_id).save_dated(trip_id, heute, anker)
    _entferne_trip_kanal_anker(user_id, trip_id)
    zurueck = _zustand_zuruecksetzen(user_id, "trip", trip_id, trip_id, reset)
    return _antwort("trip", trip_id, heute, fresh, anchor, zurueck,
                    _trip_warnungen(user_id, trip, now))


# ───────────────────────────── Ortsvergleich ─────────────────────────────


def _lade_vergleich(user_id: str, preset_id: str, location_id: str):
    from app.loader import load_all_locations
    from services.compare_preset_access import load_compare_alert_presets

    preset = next(
        (p for p in load_compare_alert_presets(user_id) if p.get("id") == preset_id), None,
    )
    if preset is None:
        raise AnkerFehler(404, "vergleich_nicht_gefunden", preset_id=preset_id, user_id=user_id)
    orte = {loc.id: loc for loc in load_all_locations(user_id=user_id)}
    if location_id not in (preset.get("location_ids") or []) or location_id not in orte:
        raise AnkerFehler(404, "vergleich_orte_fremd", orte=location_id)
    return preset, orte


def _entferne_vergleich_merker(user_id: str, preset_id: str, location_id: str) -> None:
    """Nur die Kanal-Merker DIESES Ortes."""
    from app.loader import get_data_dir

    ordner = get_data_dir(user_id) / "compare_weather_snapshots"
    if not ordner.is_dir():
        return
    praefix = f"{preset_id}__{location_id}__alarm_"
    for pfad in ordner.iterdir():
        if pfad.name.startswith(praefix) and pfad.name.endswith(".json"):
            pfad.unlink(missing_ok=True)


def _vergleich_warnungen(preset: dict, orte: dict, now: datetime) -> list[str]:
    from services.compare_alert_guard import is_silenced
    from services.deviation_alert_engine import DeviationAlertEngine
    from utils.timezone import first_resolvable_tz

    zone = first_resolvable_tz(
        (orte.get(lid) for lid in preset.get("location_ids") or []),
        context_label=preset.get("id", ""),
    )
    warnungen = []
    if DeviationAlertEngine.is_quiet_hours(
        now, preset.get("alert_quiet_from"), preset.get("alert_quiet_to"), zone,
        context_label=preset.get("id", ""),
    ):
        warnungen.append("quiet_hours_active")
    if is_silenced(preset):
        warnungen.append("preset_muted")
    return warnungen


def _vergleich_anker(
    user_id: str, preset_id: str, location_id: str, deltas: dict, reset: bool, now: datetime,
) -> dict:
    from services.compare_alert import vergleich_schnee_abruf
    from services.compare_location_weather_source import CompareLocationWeatherSource
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from services.report_config_resolver import resolve_compare_time_window

    preset, orte = _lade_vergleich(user_id, preset_id, location_id)
    loc = orte[location_id]
    start_hour, end_hour = resolve_compare_time_window(preset)
    # Derselbe Zuschnitt wie der Briefing-Anker (Ortstag, Tagesfenster).
    punkt = CompareLocationWeatherSource().fetch(
        loc.id, loc.lat, loc.lon, start_hour, end_hour, tage_ab_ortstag=0,
        elevation_m=loc.elevation_m, user_id=user_id, now=now,
        **vergleich_schnee_abruf(preset),
    )
    summary, fresh, anchor = verschiebe(punkt.aggregated, deltas)
    anker = dataclasses.replace(punkt, aggregated=summary, fetched_at=now,
                                timeseries=verschiebe_reihe(punkt.timeseries, deltas))
    CompareWeatherSnapshotService(user_id=user_id).save(preset_id, location_id, anker)
    _entferne_vergleich_merker(user_id, preset_id, location_id)
    zurueck = _zustand_zuruecksetzen(
        user_id, "compare_preset", preset_id, f"{preset_id}:{location_id}", reset,
    )
    return _antwort("compare", preset_id, punkt.target_date, fresh, anchor, zurueck,
                    _vergleich_warnungen(preset, orte, now))


# ───────────────────────────── Einstieg ─────────────────────────────


def _antwort(surface, entity_id, target_date: Optional[date], fresh, anchor, zurueck, warnungen) -> dict:
    return {
        "surface": surface,
        "entity_id": entity_id,
        "target_date": target_date.isoformat() if target_date else None,
        "fresh": fresh,
        "anchor": anchor,
        "reset": zurueck,
        "warnings": warnungen,
    }


def set_weather_anchor(
    user_id: str,
    surface: Any,
    entity_id: Any,
    location_id: Any,
    deltas: Any,
    reset: bool = True,
) -> dict:
    """Anker = frisch - Delta fuer einen Trip bzw. einen Vergleichsort setzen.

    ``user_id`` MUSS aus dem Auth-Kontext stammen (nie ``"default"``).
    Wirft ``AnkerFehler`` (400/404/409) vor jedem Schreiben."""
    if not user_id or user_id == "default":
        raise ValueError("set_weather_anchor: echte user_id erforderlich")  # i18n-log
    geprueft = validiere(surface, location_id, deltas)
    if not (isinstance(entity_id, str) and entity_id):
        code = "trip_nicht_gefunden" if surface == "trip" else "vergleich_nicht_gefunden"
        raise AnkerFehler(404, code, trip_id="", preset_id="", user_id=user_id)
    now = datetime.now(timezone.utc)
    if surface == "trip":
        return _trip_anker(user_id, entity_id, geprueft, reset is not False, now)
    return _vergleich_anker(user_id, entity_id, location_id, geprueft, reset is not False, now)
