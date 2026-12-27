"""Projektion WeatherChange → AlertMessage (Issue #917, AC-1).

field→metric_id via Reverse-Lookup über den Katalog `summary_fields`, mit
Disambiguierung mehrdeutiger Felder (`temp_min_c` → `temperature` *und*
`temperature_cold`) anhand der WeatherChange-`direction`. Kein stiller Fallback.
"""
from __future__ import annotations

import dataclasses
import logging
from datetime import datetime, timedelta, timezone

from app.ampel import AMPEL_OHNE_STUNDE, AMPEL_RELATIV, ampel_mit_bezug
from app.metric_catalog import (
    ONSET_AGGREGATION, get_cmp, metric_and_aggregation_for_field,
    metric_id_for_field_direction,
)
from output.metric_format import traegt_hagel
from utils.timezone import (
    _as_utc, day_offset, local_dt, local_fmt, resolve_location_tz,
)
from .model import (
    AlertEvent, AlertMessage, OnsetEvent, OnsetShiftEvent,
)
# Issue #2020 Scheibe 2: EIN Wochentagskuerzel-Erzeuger fuer die Kurzform --
# derselbe, den die amtliche Warnung schon benutzt (kein Nachbau).
from .official_alerts import _de_weekday_short
from .hours import affected_hours
from .segments import normalize_segment_id

logger = logging.getLogger("alert_project")

# Marker im `source`-Feld eines Ortsvergleich-Onset-Alarms (Issue #1948 S4).
# Gesetzt in `to_multi_location_onset_alert_message`, GELESEN in
# `render._render_sms_onset` — nur so kann der Ein-Ort-Fall (Invariante:
# `location_label is None`) den Ortsnamen aus `trip_short` zeigen statt der
# sinnlosen km-0-0-Spanne. Benannte Konstante statt Freitext, damit ein
# Auseinanderdriften von Setz- und Lesestelle sichtbar bricht.
COMPARE_RADAR_SOURCE = "compare-radar"


def event_end_display(
    now_utc: datetime, nowcast, tz,
) -> tuple[str | None, int, bool, str | None]:
    """Anzeigefassung des Ereignis-Endes (Issue #2051 S1):
    `("HH:MM", Versatz, Untergrenze?, Wochentagskuerzel)`.

    EINE Fassung fuer BEIDE Onset-Pfade (Trip-Radar-Alarm und
    Ortsvergleich-Buendel, ADR-0021) — zwei Kopien dieser vier Zeilen wuerden
    genau so auseinanderlaufen wie die Uhrzeit-/Tagesbezugs-Ableitung des
    Beginns es koennte.

    `(None, 0, False)` heisst "es gibt kein Ende" — das Nowcast-Ergebnis
    traegt keines (kein Beginn erkannt, keine Frames).

    Das dritte Feld ist der R4-Waechter `event_ongoing_beyond_horizon`. Seit
    dem PO-Entscheid vom 2026-08-22 (Spec v1.1) unterdrueckt er die
    Ende-Angabe NICHT mehr, sondern waehlt ihre FORM: `True` heisst "der
    genannte Zeitpunkt ist eine belegte Untergrenze, kein bekanntes Ende".
    Er reist deshalb GEMEINSAM mit der Uhrzeit — eine Textstelle, die nur die
    Uhrzeit bekaeme, wuerde eine Untergrenze als bekanntes Ende ausgeben und
    damit das Gegenteil der Datenlage behaupten (AC-20).

    Der Tagesversatz stammt aus dem ENDE-Zeitpunkt, nicht vom Beginn: Beginn
    23:50 und Ende 00:40 liegen an verschiedenen Kalendertagen.

    Issue #2054: das vierte Feld ist die DARSTELLUNG desselben Versatzes fuer
    die Kurzform -- das Wochentagskuerzel in DERSELBEN Zone `tz`, aus der auch
    der Versatz stammt (ein aus der UTC-Zeit gebildetes Kuerzel laege kurz
    nach Ortsmitternacht um einen Tag daneben). `None` bei Versatz 0.
    """
    end_minutes = getattr(nowcast, "event_end_minutes", None)
    if end_minutes is None:
        return None, 0, False, None
    ongoing = bool(getattr(nowcast, "event_ongoing_beyond_horizon", False))
    from services.radar_service import nowcast_moment

    end_dt = nowcast_moment(  # Issue #2063: exakte Frame-Zeit
        getattr(nowcast, "event_end_at", None), now_utc, end_minutes,
    )
    offset = day_offset(now_utc, end_dt, tz)
    weekday = _de_weekday_short(local_dt(end_dt, tz)) if offset else None
    return local_fmt(end_dt, tz), offset, ongoing, weekday


def onset_display(
    now_utc: datetime, onset_minutes: int, tz, onset_at: datetime | None = None,
) -> tuple[str, int, str | None]:
    """Anzeigefassung des Beginns (Issue #2219, B2-72 = #2085):
    `("HH:MM", Versatz, Wochentagskuerzel)`.

    Dieselbe Regel wie `event_end_display`: der Versatz entscheidet, das
    Kuerzel steht nur bei Versatz != 0 und stammt aus der ORTSZEIT `tz`.
    Issue #2982: genutzt vom EINEN Baustein `onset_event_from_nowcast`
    (Trip-Versand, Ortsvergleich, Replay). Issue #2063: `onset_at` (exakter
    Zeitpunkt) geht vor `now_utc + onset_minutes`.
    """
    onset_dt = onset_at if onset_at is not None else (
        now_utc + timedelta(minutes=onset_minutes)
    )
    offset = day_offset(now_utc, onset_dt, tz)
    weekday = _de_weekday_short(local_dt(onset_dt, tz)) if offset else None
    return local_fmt(onset_dt, tz)[-5:], offset, weekday


def source_reach_display(now_utc: datetime, nowcast, tz) -> tuple[str | None, int]:
    """Anzeigefassung der Reichweite der Quelle (Issue #2051 S3):
    `("HH:MM", Versatz)` oder `(None, 0)`.

    EINE Fassung fuer BEIDE Onset-Pfade (Muster `event_end_display`).
    `(None, 0)`, wenn keine Reichweite bekannt ist (`source_reach_minutes is
    None` -- keine Beobachtung im Fenster) ODER `event_ongoing_beyond_horizon`
    gesetzt ist (E5) -- die S1-Untergrenzenform (`Regen mindestens bis
    HH:MM`) traegt die Reichweiten-Aussage in diesem Fall bereits implizit;
    eine zusaetzliche Reichweiten-Angabe waere Dopplung.
    """
    reach_minutes = getattr(nowcast, "source_reach_minutes", None)
    if reach_minutes is None:
        return None, 0
    if bool(getattr(nowcast, "event_ongoing_beyond_horizon", False)):
        return None, 0
    from services.radar_service import nowcast_moment

    reach_dt = nowcast_moment(  # Issue #2063: exakte Frame-Zeit
        getattr(nowcast, "source_reach_at", None), now_utc, reach_minutes,
    )
    return local_fmt(reach_dt, tz), day_offset(now_utc, reach_dt, tz)


def location_sharpness_display(
    now_utc: datetime, onset_minutes: int | None, event_end_minutes: int | None, tz,
) -> tuple[str | None, int]:
    """Anzeigefassung der Guete-Grenzzeit (Issue #2051 S3): `("HH:MM",
    Versatz)` der Grenzzeit `now + LOCATION_SHARPNESS_LIMIT_MIN` oder
    `(None, 0)`, wenn WEDER `onset_minutes` NOCH `event_end_minutes` jenseits
    der Grenze liegen (oder beide `None` sind).

    Die Entscheidung wird HIER getroffen (E4) -- der Renderer prueft
    anschliessend nur noch auf `None`, keine zweite Schwellpruefung dort
    (sonst zwei Wahrheiten, Muster AC-20). Liest die Grenze bei JEDEM
    Aufruf ueber die Modulreferenz, bindet sie NICHT beim Import (AC-16,
    Laufzeit-Drift-Schutz -- Muster `RADAR_ONSET_THRESHOLD_MIN`)."""
    import services.radar_service as radar_service_mod

    limit = radar_service_mod.LOCATION_SHARPNESS_LIMIT_MIN
    jenseits = (
        (onset_minutes is not None and onset_minutes > limit)
        or (event_end_minutes is not None and event_end_minutes > limit)
    )
    if not jenseits:
        return None, 0
    limit_dt = now_utc + timedelta(minutes=limit)
    return local_fmt(limit_dt, tz), day_offset(now_utc, limit_dt, tz)


# Issue #2982: Felder, die als Sequenz ankommen koennen (Request-Listen,
# Payload-Listen), im frozen `OnsetEvent` aber hashbar bleiben muessen.
_TUPEL_FELDER = ("rain_zones", "gap_km")


def _onset_tupel(werte: dict) -> dict:
    for name in _TUPEL_FELDER:
        if name in werte:
            werte[name] = tuple(werte[name])
    return werte


def onset_event_from_nowcast(
    nc, *, now_utc: datetime, tz, intensity_label: str, source_label: str,
    km_from: float = 0.0, km_to: float = 0.0, **ortskontext,
) -> OnsetEvent:
    """EIN Baustein NowcastResult -> OnsetEvent (Issue #2982, ADR-0021).

    Gemeinsam fuer Trip-Versand, Ortsvergleich-Buendel und Replay. Der Beginn
    folgt `alert_log.nowcast_onset_at` (laufend = JETZT), die Anzeigefelder
    den geteilten Fassungen dieses Moduls. Bewusste Pfad-Unterschiede bleiben
    EINGABEN: Labels, Zeitzone `tz`, km-Lage und der Ortskontext
    (`location_label`, `segment_id`, `km_measured`, `rain_zones`, `gap_km`,
    `briefing_context`, ...), der unveraendert auf das Event geht.
    """
    from services.alert_log import nowcast_onset_at

    # Issue #2063: der exakte Beginn (Frame-Zeit) direkt, kein doppeltes
    # Abschneiden des Vorlaufs.
    onset_time, onset_offset, onset_weekday = onset_display(
        now_utc, 0, tz, onset_at=nowcast_onset_at(nc, now_utc),
    )
    end_time, end_offset, end_ongoing, end_weekday = event_end_display(now_utc, nc, tz)
    reach_time, reach_offset = source_reach_display(now_utc, nc, tz)
    sharp_time, sharp_offset = location_sharpness_display(
        now_utc, nc.onset_minutes, getattr(nc, "event_end_minutes", None), tz,
    )
    return OnsetEvent(
        already_running=bool(getattr(nc, "already_running", False)),
        onset_minutes=nc.onset_minutes or 0,
        onset_time=onset_time,
        onset_day_offset=onset_offset,
        onset_weekday=onset_weekday,
        km_from=km_from, km_to=km_to,
        is_convective=nc.is_convective,
        intensity_label=intensity_label, source_label=source_label,
        onset_precip_mm=getattr(nc, "onset_precip_mm", None),
        event_end_time=end_time,
        event_end_day_offset=end_offset,
        event_end_weekday=end_weekday,
        event_ongoing_beyond_horizon=end_ongoing,
        source_reach_time=reach_time,
        source_reach_day_offset=reach_offset,
        location_sharpness_limit_time=sharp_time,
        location_sharpness_limit_day_offset=sharp_offset,
        convective_checked=getattr(nc, "convective_checked", True),
        **_onset_tupel(dict(ortskontext)),
    )


def onset_event_from_fields(obj, **overrides) -> OnsetEvent:
    """Objekt mit gleichnamigen Attributen -> OnsetEvent (Issue #2982).

    Generisch ueber `dataclasses.fields(OnsetEvent)`: ein kuenftiges Feld
    reist ohne Nachtrag mit (Request, API-Payload, Replay). Fehlende
    Attribute fallen auf die Dataclass-Defaults, `overrides` (z. B.
    `stage_number`) gehen vor. `onset_minutes=None` (laufender Regen ohne
    kuenftigen Beginn) wird 0 -- der Renderer-Vertrag verlangt eine Zahl und
    liest sie im Laufend-Fall nirgends.
    """
    werte = {}
    for feld in dataclasses.fields(OnsetEvent):
        if feld.name in overrides:
            werte[feld.name] = overrides[feld.name]
        elif hasattr(obj, feld.name):
            werte[feld.name] = getattr(obj, feld.name)
    if "onset_minutes" in werte:
        werte["onset_minutes"] = werte["onset_minutes"] or 0
    return OnsetEvent(**_onset_tupel(werte))


def _resolve_metric_id(field: str, direction: str) -> str:
    """summary_field → catalog metric_id, disambiguiert per Richtung.

    Issue #2408: dünner Verweis auf die Katalog-Primitive
    `metric_id_for_field_direction` (EINE Heimat der Metrik-Auflösung,
    ADR-0021). Verhalten unverändert: `decrease` → cmp='unter'
    (temperature_cold), sonst cmp='über'; unbekannt → KeyError, mehrdeutig
    ohne cmp → ValueError.
    """
    return metric_id_for_field_direction(field, direction)


def _metric_id_of(ch) -> str:
    """Katalog-ID eines Ereignisses. Issue #2793 S2b: ein Ampel-Ereignis auf
    `temp_min_c` meint immer die Kaelteseite (auch die Entwarnung, deren Wert
    steigt) -- sonst nennte der Text die Hitzeseite."""
    if getattr(ch, "art", None) is not None and ch.metric == "temp_min_c":
        return _resolve_metric_id(ch.metric, "decrease")
    return _resolve_metric_id(ch.metric, ch.direction)


def _metric_id_or_skip(ch) -> str | None:
    """Issue #2408: Katalog-ID oder `None` (Ereignis auslassen, Warn-Log).

    Ein unauflösbares Feld (Katalog-Drift) darf nicht den ganzen Alarm samt
    amtlicher Warnung abbrechen; die Leer-Entscheidung trifft der Sender."""
    try:
        return _metric_id_of(ch)
    except (KeyError, ValueError) as e:
        logger.warning(
            "Alarm-Ereignis auf Feld %r ausgelassen: Metrik nicht auflösbar (%s)",  # i18n-log
            ch.metric, e,
        )
        return None


def _ampel_fields(ch) -> dict:
    """Farbpaar und Art eines Ampel-Ereignisses (Issue #2793 S2b); leer fuer
    Δ-Ereignisse -> `AlertEvent` byte-identisch zum Bestand."""
    if getattr(ch, "art", None) is None:
        return {}
    return {"stufe_von": ch.stufe_von, "stufe_bis": ch.stufe_bis, "art": ch.art}


def _trip_segment(entry):
    """`SegmentWeatherData` ODER blankes `TripSegment` -> `TripSegment`
    (Issue #2036). Beide Bauformen kommen an: der Aenderungspfad reicht
    Wetterdaten herein, ein Aufrufer kann auch die nackten Segmente
    liefern. Ohne diese Normalisierung endet die zweite Bauform im
    `except`-Zweig und der Treffer verschwindet stumm."""
    return getattr(entry, "segment", entry)


def _find_segment(segments, segment_id: str):
    """Referenziertes Segment. Bei nicht auflösbarer/leerer segment_id Fallback
    auf das erste Segment (kein Crash im Versandpfad — der Detector liefert
    nicht immer eine exakte segment_id)."""
    match = next(
        (s for s in segments
         if str(_trip_segment(s).segment_id) == str(segment_id)),
        segments[0] if segments else None,
    )
    if match is None:
        raise KeyError(f"Kein Segment für segment_id={segment_id!r}")  # i18n-log
    return match


def _hail_flag_for(metric_id: str, entry) -> bool | None:
    """Hagel-Kennzeichen fuer ein Alarm-Ereignis (Issue #2205).

    Nur die Gewitter-Metrik traegt eine Hagelaussage. Quelle ist das
    Segment-Aggregat (`SegmentWeatherData.aggregated.hail_flag`, dieselbe
    Punktmenge wie `thunder_level_max`). Ein blanker `TripSegment`-Eintrag
    ohne Aggregat liefert `None` -> keine Hagelaussage."""
    if not traegt_hagel(metric_id):
        return None
    return getattr(getattr(entry, "aggregated", None), "hail_flag", None)


def _fmt_occurred_at(value, tz) -> str | None:
    """Peak-Zeitpunkt (UTC-`datetime`, s. `WeatherChange.occurred_at`) → "HH:MM"
    in ORTSZEIT (Issue #1386). Guard: naiv hereingereichte Zeitstempel gelten
    als UTC — sonst deutet `astimezone()` sie als System-Lokalzeit."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return local_fmt(value, tz)


# --- Issue #1468: Beginn-Verschiebung (eigener Formatierpfad) ---------------

def _is_onset_change(ch) -> bool:
    """Traegt diese `WeatherChange` eine Beginn-Verschiebung?

    Entschieden ueber den KATALOG (Auswertung des Summary-Felds), nicht ueber
    eine zweite Feldliste im Renderer -- sonst waere eine dritte Beginn-Groesse
    genau die Danebenpflege, die #1435 abgeschafft hat.
    """
    paar = metric_and_aggregation_for_field(ch.metric)
    return bool(paar) and paar[1] == ONSET_AGGREGATION


def _fmt_onset_at(epoch_seconds: float, tz) -> str:
    """Beginn-Zeitpunkt (Epochensekunden, s. `_onset_change()`) -> "HH:MM" in
    ORTSZEIT. Vorbild `_fmt_occurred_at()` -- bewusst NICHT ueber
    `format_metric_value()`, das aus einer Uhrzeit "15 h" machte."""
    return local_fmt(datetime.fromtimestamp(epoch_seconds, timezone.utc), tz)


def _onset_shift_text(delta_seconds: float, *, lang: str = "de") -> str:
    """Verschiebung als WORT, nicht als Vorzeichen: "2 h früher"/"2 h später".

    Positives Delta heisst spaeter (der Beginn wandert nach hinten). Der
    Betrag steht ohne Vorzeichen -- die Richtung traegt das Wort.
    """
    from i18n import t

    stunden = abs(delta_seconds) / 3600.0
    betrag = f"{stunden:.0f}" if abs(stunden - round(stunden)) < 0.05 else f"{stunden:.1f}"
    if lang != "en":  # Issue #2667: Dezimalpunkt nur englisch (ADR-0104 Nr. 6)
        betrag = betrag.replace(".", ",")
    key = "alarm.beginn.spaeter" if delta_seconds > 0 else "alarm.beginn.frueher"
    return t(key, lang, betrag=betrag)


def _to_onset_shift_event(
    ch, *, tz, km_from: float, km_to: float,
    segment_id: str | None = None, location_label: str | None = None,
    km_measured: bool = False,   # Issue #2036
    now_utc=None,                # Issue #2020 Scheibe 2
    stage_number: int | None = None,  # Issue #2122
) -> OnsetShiftEvent:
    to_utc = datetime.fromtimestamp(ch.new_value, timezone.utc)
    to_offset, to_past, _weekday = _when_fields(to_utc, now_utc, tz)
    metric_id, _aggregation = metric_and_aggregation_for_field(ch.metric)
    return OnsetShiftEvent(
        metric_id=metric_id,
        from_time=_fmt_onset_at(ch.old_value, tz),
        to_time=_fmt_onset_at(ch.new_value, tz),
        shift_text=_onset_shift_text(ch.delta),
        shift_seconds=ch.delta,  # Issue #2667: Langform in Nutzersprache
        km_from=km_from, km_to=km_to,
        segment_id=segment_id, location_label=location_label,
        km_measured=km_measured,  # Issue #2036
        to_day_offset=to_offset, to_is_past=to_past,
        stage_number=stage_number,  # Issue #2122
    )


# --- Issue #2020 Scheibe 2: Tagesbezug + Blickrichtung ----------------------

def _when_fields(target_utc, now_utc, tz) -> tuple[int, bool, str | None]:
    """(Tagesversatz, vergangen?, DE-Wochentagskuerzel) einer Zeitangabe.

    EINE Stelle fuer alle drei Groessen, damit Kalendertag und
    Vergangenheits-Kennzeichen nie aus verschiedenen Zonen stammen. Ohne
    Referenzzeit (Aufrufer ohne `now_utc`) bleibt alles auf dem neutralen
    Bestandswert -- der Renderer schreibt dann wie bisher die nackte Uhrzeit.
    """
    if target_utc is None or now_utc is None:
        return 0, False, None
    target_utc = _as_utc(target_utc)
    now_utc = _as_utc(now_utc)
    offset = day_offset(now_utc, target_utc, tz)
    weekday = _de_weekday_short(local_dt(target_utc, tz)) if offset else None
    return offset, target_utc < now_utc, weekday


def _remaining_fields(eintrag, ch, now_utc, tz) -> dict:
    """Restmenge/Ende/Fensterende EINES Niederschlags-Summen-Ereignisses.

    `eintrag` ist der ROHE Eintrag aus `_find_segment()` -- also die
    `SegmentWeatherData` mit ihrer Stundenreihe, NICHT das ueber
    `_trip_segment()` normalisierte `TripSegment` (Issue #2036). Ein blanker
    Segment-Eintrag traegt keine Reihe und faellt unten
    still auf "nicht bestimmbar" zurueck -- richtig, weil dort nichts zu
    rechnen ist.

    Gerechnet wird in `weather_change_detection._precip_remaining()` -- also
    an derselben Stelle und mit demselben Segmentfenster wie die "staerkste
    Stunde" (`_peak_occurred_at()`), bindende Invariante der Spec. HIER
    passiert nur die Umrechnung in Ortszeit und der Tagesbezug.

    Leeres dict = das Ereignis behaelt seinen "staerkste Stunde"-Kopf und
    sagt ueber die Restmenge nichts. Das gilt fuer alle drei Faelle, in denen
    es nichts zu sagen GIBT: andere Metrik, keine Referenzzeit -- und
    `remaining_mm is None`, also "nicht bestimmbar" (keine Stundenreihe,
    Provider-Fehler; z. B. der Vorschau-Stub des Validators). Der Mangelfall
    wird bewusst NUR in `_precip_remaining()` entschieden, nicht hier noch
    einmal parallel: zwei Stellen wuerden auseinanderlaufen, und ein
    unbestimmbares Ergebnis darf unter keinen Umstaenden als `0.0` (=
    "es kommt nachweislich nichts mehr") beim Renderer ankommen.
    """
    if ch.metric != "precip_sum_mm" or now_utc is None:
        return {}
    from services.weather_change_detection import _precip_remaining

    remaining_mm, ends_at = _precip_remaining(eintrag, now_utc)
    if remaining_mm is None:
        return {}
    ende_offset, _ende_past, ende_weekday = _when_fields(ends_at, now_utc, tz)
    fenster_offset, _f_past, _f_weekday = _when_fields(
        eintrag.segment.end_time, now_utc, tz,
    )
    return {
        "remaining_mm": remaining_mm,
        "remaining_until_time": _fmt_occurred_at(ends_at, tz),
        "remaining_until_day_offset": ende_offset,
        "remaining_until_weekday": ende_weekday,
        "window_end_time": local_fmt(_as_utc(eintrag.segment.end_time), tz),
        "window_end_day_offset": fenster_offset,
    }


def _hour_fields(metric_id, ch, fresh_ts, anchor_ts, tz, window=None, *, ampel) -> dict:
    """Stundenzeilen-Felder eines Ereignisses (Issue #1737) -- EINE Stelle fuer
    Trip UND Ortsvergleich. Best-effort: scheitert die Berechnung (Metrik ohne
    numerische Stundengroesse), bleibt das Ereignis ohne Zeilen -- der Alarm
    selbst geht trotzdem raus. ``AMPEL_OHNE_STUNDE`` hat nie Zeilen (#3945)."""
    if metric_id in AMPEL_OHNE_STUNDE:
        return {}
    try:
        return affected_hours(
            metric_id, fresh_ts, anchor_ts, threshold=ch.threshold,
            value_from=ch.old_value, tz=tz, window=window, ampel=ampel,
        )
    except Exception:
        logger.warning("Stundenzeilen fuer %s nicht bestimmbar", metric_id, exc_info=True)  # i18n-log
        return {}


def _anchor_entry(anchor_segments, segment_id):
    """ALTE Reihe DESSELBEN Segments (strikt per Kennung, kein Rueckfall auf das
    erste Segment -- eine fremde Etappe waere eine falsche Alt-Reihe)."""
    return next(
        (s for s in anchor_segments or []
         if str(_trip_segment(s).segment_id) == str(segment_id)),
        None,
    )


def _segment_window(eintrag):
    """(Start, Ende) des Segments in UTC; `None` ohne Zeiten (dann alle Stunden)."""
    seg = _trip_segment(eintrag)
    if getattr(seg, "start_time", None) is None or getattr(seg, "end_time", None) is None:
        return None
    return _as_utc(seg.start_time), _as_utc(seg.end_time)


def to_alert_message(
    changes, segments, trip_name, *, tz, stand_at,
    reference_at=None, now_utc=None, stage_number=None,
    anchor_segments=None, format_modes=None, indicator_keys=None, ampel: dict,
) -> AlertMessage:
    """WeatherChange-Events → kanonische AlertMessage. source bei Deviation = None.

    Issue #2792 S1c-1: ``ampel`` (aufgeloeste Profil-Ampel des Trips) faerbt
    die Stundenzeilen und reist auf der Nachricht mit (Pflicht, kein Default).

    Issue #1386: die Ereigniszeit („Wo & wann … · HH:MM", SMS `@HH`) wird HIER
    in ORTSZEIT formatiert — je Event aus den Koordinaten SEINER Etappe
    (`TripSegment.start_point`), `tz` ist Fallback ohne Koordinaten.

    Issue #2020 Scheibe 2: `now_utc` ist die REFERENZZEIT des Versands --
    ohne sie kann niemand entscheiden, welche Stunde noch bevorsteht. Aus ihr
    entstehen Tagesversatz und Vergangenheits-Kennzeichen jeder Zeitangabe
    sowie die Restmenge des Niederschlags-Summen-Ereignisses. Sie wird
    UEBERGEBEN, nie hier von der Systemuhr gelesen (AC-13); `None` laesst die
    Ausgabe byte-identisch zum Bestand.

    Issue #2122: `stage_number` ist additiv, optional (Muster `now_utc` o.).
    Vom Aufrufer bereits ueber `Trip.get_stage_for_date()` aufgeloest -- reist
    unveraendert auf JEDES erzeugte `AlertEvent`/`OnsetShiftEvent`
    durch. `None` laesst die Ausgabe byte-identisch (AC-8).

    Issue #1737: `anchor_segments` (ALTE Reihe, Anker) und `format_modes`
    (Kanal -> {col_key: Modus}) sind additiv. Aus beiden Reihen entstehen die
    Stundenzeilen je Ereignis; ohne Stundenreihe bleibt die Ausgabe gleich.
    """
    events: list[AlertEvent] = []
    onset_events: list[OnsetShiftEvent] = []
    for ch in changes:
        # Issue #2036 normalisiert auf das `TripSegment` (km, Kennung, Zone);
        # Issue #2020 Scheibe 2 braucht daneben den ROHEINTRAG, weil Restmenge
        # und Fensterende aus der Stundenreihe der `SegmentWeatherData`
        # entstehen -- die das normalisierte Segment nicht mehr traegt.
        eintrag = _find_segment(segments, ch.segment_id)
        match = _trip_segment(eintrag)
        km_from = match.start_point.distance_from_start_km
        km_to = match.end_point.distance_from_start_km
        # Issue #2036: Herkunft der Spanne (gemessen vs. Luftlinie) reist mit.
        km_measured = bool(getattr(match, "distance_measured", False))
        # Issue #1468: Beginn-Verschiebungen tragen einen ZEITPUNKT und gehen
        # deshalb NICHT durch den Zahlen-Formatierer (s. `OnsetShiftEvent`).
        if _is_onset_change(ch):
            onset_events.append(_to_onset_shift_event(
                ch, tz=_tz_for_location(match.start_point, tz),
                km_from=km_from, km_to=km_to,
                segment_id=normalize_segment_id(match.segment_id),
                km_measured=km_measured,
                now_utc=now_utc,
                stage_number=stage_number,
            ))
            continue
        metric_id = _metric_id_or_skip(ch)
        if metric_id is None:
            continue
        cmp = get_cmp(metric_id)
        if not cmp:
            raise ValueError(f"Leeres cmp für metric_id={metric_id!r}")  # i18n-log
        ev_tz = _tz_for_location(match.start_point, tz)
        occ_offset, occ_past, occ_weekday = _when_fields(
            ch.occurred_at, now_utc, ev_tz,
        )
        events.append(AlertEvent(
            metric_id=metric_id, value_from=ch.old_value, value_to=ch.new_value,
            threshold=ch.threshold, cmp=cmp,
            occurred_at=_fmt_occurred_at(ch.occurred_at, ev_tz),
            km_from=km_from, km_to=km_to,
            occurred_day_offset=occ_offset, occurred_is_past=occ_past,
            occurred_weekday=occ_weekday,
            nacht=bool(getattr(ch, "nacht", False)),  # Issue #16
            **_remaining_fields(eintrag, ch, now_utc, ev_tz),
            # Issue #1744 A1: die Kennung der TATSAECHLICH aufgeloesten Etappe
            # (nicht `ch.segment_id` — `_find_segment` faellt bei nicht
            # aufloesbarer Kennung auf das erste Segment zurueck, und der Alarm
            # muss den Ort nennen, den er auch km-seitig meint).
            segment_id=normalize_segment_id(match.segment_id),
            km_measured=km_measured,  # Issue #2036
            stage_number=stage_number,  # Issue #2122
            hail_flag=_hail_flag_for(metric_id, eintrag),  # Issue #2205
            **_ampel_fields(ch),  # Issue #2793 S2b
            **_hour_fields(
                metric_id, ch, getattr(eintrag, "timeseries", None),
                getattr(_anchor_entry(anchor_segments, match.segment_id), "timeseries", None),
                ev_tz, _segment_window(eintrag), ampel=ampel,
            ),
        ))
    return AlertMessage(
        trip_short=trip_name, stand_at=stand_at, events=tuple(events), source=None,
        onset_shift_events=tuple(onset_events), reference_at=reference_at,
        format_modes=dict(format_modes or {}),
        indicator_keys=dict(indicator_keys or {}), ampel=ampel,
    )


def to_multi_point_alert_message(
    groups, *, tz, stand_at, reference_at=None, anchor_points=None, format_modes=None,
    indicator_keys=None, ampel: dict, location_tzs=None,
) -> AlertMessage:
    """WeatherChange-Events MEHRERER gleichzeitig betroffener Vergleichs-Orte
    (Issue #1170, AC-7-Bündelung) → EINE kanonische AlertMessage.

    `groups`: `list[(location_name, changes, point)]` — `point` trägt
    `.lat`/`.lon` und liefert damit die ZEITZONE DIESES Ortes für die
    Ereigniszeit („Wo & wann … · HH:MM", SMS `@HH`; Issue #1386, vorher
    ungenutzt und die Zeit stand in Weltzeit). Ohne Koordinaten gilt für
    diesen Ort das Bündel-`tz` (Fallback, `_tz_for_location`) — das ist
    zugleich die einzige Rolle des `tz`-Parameters hier. Bei MEHR ALS EINER
    Gruppe trägt jedes `AlertEvent` das `location_label` SEINER Gruppe, damit
    der Renderer je Datenblock den richtigen Ort zeigt (statt nur den
    kollektiven `AlertMessage.location_label`).

    INVARIANTE: bei GENAU einer Gruppe ist das Ergebnis byte-identisch zu
    `to_point_alert_message()` — `to_point_alert_message()` delegiert
    deshalb direkt hierher (Einzel-Ort-Regressions-Invariante, #1169 AC-7).
    Dazu bleibt das per-Event `location_label` bei genau einer Gruppe None:
    nur das nachrichtenweite `AlertMessage.location_label` (Footer/Where)
    ist gesetzt — sonst zeigt der Mehr-Metrik-Zweig von `render_email` einen
    redundanten Orts-Präfix vor JEDER Metrik-Zeile (Issue #1170 Finding F007).

    Issue #1737: `anchor_points` (`{Ortsname: PointWeatherData}`, ALTE Reihe
    je Ort) und `format_modes` sind additiv; die frische Reihe steht in
    `point.timeseries`. Dieselbe Stundenzeilen-Logik wie der Trip-Pfad;
    `format_modes` folgt seit #3260 S2d der Tabelle des Presets (nicht mehr
    immer roh), ohne Eintrag bleibt eine Zelle roh.

    Issue #3120: `location_tzs` (`{Ortsname: ZoneInfo}`, Orts-Zeitzone je Ort)
    hat Vorrang vor `_tz_for_location`; ohne Zuordnung unveraendert.
    """
    events: list[AlertEvent] = []
    onset_events: list[OnsetShiftEvent] = []
    multi = len(groups) > 1
    for location_name, changes, point in groups:
        point_tz = (location_tzs or {}).get(location_name) or _tz_for_location(point, tz)
        # Issue #3944: relative Grenzen je Ort auf dessen Hoehe und Tagesfenster.
        ort_ampel = ampel_mit_bezug(ampel, getattr(point, "bezug_m", None))
        fenster = tuple(map(_as_utc, getattr(point, "fenster", None) or ())) or None
        for ch in changes:
            # Issue #1468: derselbe eigene Formatierpfad wie im Trip-Zweig --
            # der Ortsvergleich erbt den Beginn-Alarm ohne Zweitlogik.
            if _is_onset_change(ch):
                onset_events.append(_to_onset_shift_event(
                    ch, tz=point_tz, km_from=0.0, km_to=0.0,
                    location_label=location_name if multi else None,
                ))
                continue
            metric_id = _metric_id_or_skip(ch)
            if metric_id is None:
                continue
            cmp = get_cmp(metric_id)
            if not cmp:
                raise ValueError(f"Leeres cmp für metric_id={metric_id!r}")  # i18n-log
            events.append(AlertEvent(
                metric_id=metric_id, value_from=ch.old_value, value_to=ch.new_value,
                threshold=ch.threshold, cmp=cmp,
                occurred_at=_fmt_occurred_at(ch.occurred_at, point_tz),
                km_from=0.0, km_to=0.0,
                location_label=location_name if multi else None,
                **_ampel_fields(ch),  # Issue #2793 S2b
                **_hour_fields(
                    metric_id, ch, getattr(point, "timeseries", None),
                    getattr((anchor_points or {}).get(location_name), "timeseries", None),
                    point_tz, fenster if metric_id in AMPEL_RELATIV else None, ampel=ort_ampel,
                ),
            ))
    collective_label = ", ".join(name for name, _changes, _point in groups)
    return AlertMessage(
        trip_short=collective_label, stand_at=stand_at, events=tuple(events), source=None,
        location_label=collective_label,
        onset_shift_events=tuple(onset_events), reference_at=reference_at,
        format_modes=dict(format_modes or {}),
        indicator_keys=dict(indicator_keys or {}), ampel=ampel,
    )


def _tz_for_location(loc, fallback_tz):
    """Zeitzone DIESES Ortes (Issue #1385, entdoppelt in #1402).

    Delegiert an den EINEN Aufloeser ``resolve_location_tz()`` (Issue #1378,
    PO-Entscheidung E3) statt einer eigenen Koordinaten-Kopie -- damit
    zieht auch hier ein gesetztes ``SavedLocation.timezone``-Feld VOR den
    Koordinaten (vorher stumm ignoriert). Guard: kein Ortsobjekt, keine
    Koordinaten oder nicht aufloesbar → `fallback_tz` (das Bündel-`tz`),
    niemals ein Absturz im Versandpfad.
    """
    try:
        return resolve_location_tz(loc) or fallback_tz
    except Exception:
        return fallback_tz


def to_multi_location_onset_alert_message(
    groups, *, tz, stand_at, cooldown_display: str | None = None, ampel: dict,
) -> AlertMessage:
    """Radar-Onset-Ergebnisse MEHRERER gleichzeitig auslösender Vergleichs-Orte
    (Issue #1041 Slice 1a) → EINE kanonische AlertMessage.

    `groups`: `list[(location_name: str, location, NowcastResult)]` — `location`
    trägt `.lat`/`.lon` und damit die ZEITZONE DIESES Ortes. Die kurze Form
    `(location_name, NowcastResult)` bleibt zulässig (Aufrufer ohne Ortsobjekt);
    dann gilt für diesen Ort das übergebene Bündel-`tz`. Je Gruppe ein
    `OnsetEvent` (`km_from=km_to=0.0`, kein Etappen-km, Muster
    `to_multi_point_alert_message:98`). Bei MEHR ALS EINER Gruppe trägt jedes
    Event das `location_label` SEINER Gruppe (Renderer-Multi-Zweig).

    Issue #1385: `onset_time` („ab HH:MM") wird JE ORT in dessen eigener
    Ortszeit formatiert (`resolve_location_tz(loc)`, s. `_tz_for_location`
    oben — entdoppelt in #1402). Vorher galt das
    eine Bündel-`tz` (= Zeitzone des ERSTEN Ortes) für alle Orte — bei Orten in
    verschiedenen Zeitzonen war die Angabe für jeden weiteren Ort schlicht
    falsch. Fehlen Koordinaten (kein Ortsobjekt, `lat`/`lon` `None`), gilt für
    diesen Ort weiterhin das Bündel-`tz` (Guard statt Absturz).

    `tz` bleibt: (a) Zeitzone für `stand_at`, (b) Fallback ohne Koordinaten.
    ABSICHTLICH NICHT je Ort aufgelöst wird `stand_at` — es ist eine Aussage
    über die NACHRICHT („Stand: heute HH:MM", Fußzeile, genau EINMAL pro Mail),
    nicht über einen Ort; es bleibt in der Zeitzone des ersten Ortes. Das ist
    kein Bug (Issue #1385, bewusste Entscheidung).

    INVARIANTE: bei GENAU einer Gruppe bleibt das per-Event-`location_label`
    `None` — fällt damit auf den Single-Onset-Renderpfad zurück (AC-5).
    Issue #2598: das nachrichtenweite `AlertMessage.location_label` trägt
    dann den Ortsnamen (Kennzeichen Punkt-Kontext: Kopfzeilen nennen den Ort
    einmal, „Wo & wann" nennt ihn statt „km 0–0").
    `source` trägt den Marker `COMPARE_RADAR_SOURCE`, damit die Renderer
    weiterhin über den Onset-Zweig (`msg.source is not None`) routen — und
    damit `_render_sms_onset` den Ein-Ort-Fall an genau dieser Konstante
    erkennt (Issue #1948 S4, AC-6/AC-7).

    `cooldown_display`: optionaler, bereits formatierter Cooldown-Hinweis-Text
    (Issue Pflicht-Fix, analog `send_radar_alert()`s `cooldown_display`) —
    wird unverändert auf die gebaute `AlertMessage` durchgereicht.

    Härtung (#1041 Fix-Loop, Findings F001/F002): eine leere `groups`-Liste
    ist ein Aufrufer-Fehler → definierter `ValueError` statt `IndexError`.
    Orte ohne Onset (`NowcastResult.onset_minutes is None`) gehören nicht in
    einen Radar-Alarm-Bündel und werden VOR dem `OnsetEvent`/`timedelta`-Bau
    defensiv herausgefiltert; bleibt danach kein Ort übrig, ebenfalls
    `ValueError` (verhindert einen Absturz in Slice 1b).
    """
    if not groups:
        raise ValueError(
            "to_multi_location_onset_alert_message benötigt mindestens einen Ort"  # i18n-log
        )
    normalized = [
        (g[0], g[1], g[2]) if len(g) == 3 else (g[0], None, g[1]) for g in groups
    ]
    # Issue #2050 S2b: ein Ort, an dem es GERADE regnet, gehoert in das
    # Buendel -- auch wenn kein kuenftiger Beginn bestimmbar ist. Bis hierher
    # entschied allein `onset_minutes is not None`, und damit fiel genau der
    # laufende Ort still heraus, bevor sein `OnsetEvent` ueberhaupt gebaut
    # wurde (Bruchstelle 4).
    valid_groups = [
        (name, loc, nc) for name, loc, nc in normalized
        if nc.onset_minutes is not None or getattr(nc, "already_running", False)
    ]
    if not valid_groups:
        raise ValueError(
            "to_multi_location_onset_alert_message benötigt mindestens einen Ort "  # i18n-log
            "mit gesetztem onset_minutes"
        )
    multi = len(valid_groups) > 1
    now = datetime.now(timezone.utc)
    events: list[OnsetEvent] = []
    for location_name, loc, nc in valid_groups:
        # Issue #2009: Zone JE ORT aufloesen -- ein Buendel kann Orte in
        # verschiedenen Zonen tragen. Issue #2982: das Event baut der EINE
        # Baustein; Vergleichs-Eingaben sind rohes `intensity_label`/`source`,
        # km 0 (kein Streckenkonzept) und das Ortslabel nur im Mehr-Orte-Fall.
        events.append(onset_event_from_nowcast(
            nc, now_utc=now, tz=_tz_for_location(loc, tz),
            intensity_label=nc.intensity_label, source_label=nc.source,
            location_label=location_name if multi else None,
        ))
    # Issue #1767 (Entscheidung 1): EINE Reihenfolge fuer alle Kanaele --
    # frueherer Beginn zuerst (laufend = Minute 0), Gleichstand in der
    # Eingangsreihenfolge (= `preset["location_ids"]`, stabile Sortierung).
    order = sorted(
        range(len(events)),
        key=lambda i: 0 if events[i].already_running else events[i].onset_minutes,
    )
    events = [events[i] for i in order]
    trip_short = (
        ", ".join(valid_groups[i][0] for i in order)
        if multi else valid_groups[0][0]
    )
    return AlertMessage(
        trip_short=trip_short, stand_at=stand_at, events=tuple(events),
        source=COMPARE_RADAR_SOURCE, cooldown_display=cooldown_display, ampel=ampel,
        location_label=None if multi else trip_short,  # Issue #2598
    )


def to_point_alert_message(
    changes, points, entity_name, *, tz, stand_at, ampel: dict,
) -> AlertMessage:
    """WeatherChange-Events (Punkt-Kontext, Issue #1169) → kanonische
    AlertMessage — OHNE `_find_segment()`-Lookup (ein Vergleichs-Ort ist ein
    Punkt ohne km-Spanne, `km_from=km_to=0.0` als neutraler Platzhalter).
    Setzt zusätzlich `location_label`, damit der geteilte Renderer den
    Ortsnamen statt "km 0–0" zeigt (`render.py`).

    Issue #1170: EINE-Ort-Sonderfall von `to_multi_point_alert_message()` —
    Delegation statt Duplikation garantiert Byte-Identität (siehe dort).
    """
    point = points[0] if points else None
    return to_multi_point_alert_message(
        [(entity_name, changes, point)], tz=tz, stand_at=stand_at, ampel=ampel,
    )
