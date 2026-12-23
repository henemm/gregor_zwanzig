"""Erzeugt die deviation-alert-Fixtures (#3625) aus dem ECHTEN Produktpfad.

Kette wie ``NotificationService.send_deviation_alert`` bzw.
``send_multi_location_deviation_alert``: Trip/Preset aus Roh-JSON (Loader),
Ampel-Ereignisse aus ``ampel_alarm._ereignis`` (Abo-Ampel), Projektion
``to_alert_message``/``to_multi_point_alert_message`` mit
``_alert_format_modes``/``_alert_indicator_keys``, Texte aus
``render_channel_texts``, MIME aus ``build_mime_message``. Feste Zeiten.
Aufruf aus dem Worktree:  uv run python <dieses Skript>
"""
from __future__ import annotations

import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from app.ampel import resolve_ampel  # noqa: E402
from app.loader import load_trip_from_dict  # noqa: E402
from app.models import (  # noqa: E402
    ForecastDataPoint, ForecastMeta, GPXPoint, NormalizedTimeseries, Provider,
    SegmentWeatherData, SegmentWeatherSummary, ThunderLevel, TripSegment,
)
from output.renderers.alert.project import to_alert_message, to_multi_point_alert_message  # noqa: E402
from services import ampel_alarm  # noqa: E402
from services.alert_channel_texts import render_channel_texts  # noqa: E402
from services.notification_service import _alert_format_modes, _alert_indicator_keys  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "mail"
UTC = timezone.utc
TZ = ZoneInfo("Europe/Paris")
TAG = (2026, 10, 29)
NOW_UTC = datetime(*TAG, 6, 30, tzinfo=UTC)   # 07:30 Ortszeit
STAND = "07:30"
DATUM_KOPF = "Thu, 29 Oct 2026 07:30:00 +0100"

# --------------------------------------------------------------------------- #
# Konfigurationen (Persistenzformat, wie data/users/<u>/trips/<id>.json)
# --------------------------------------------------------------------------- #
FOLGE = ["temperature", "wind", "gust", "precipitation", "thunder"]


def trip_konfig(user: str, gust_form: str, precip_form: str) -> dict:
    stages = []
    for i in range(3):
        stages.append({
            "id": f"T{i + 1}", "name": f"Etappe {i + 1}",
            "date": f"2026-10-{28 + i:02d}",
            "waypoints": [
                {"id": f"G{i}a", "name": "Start", "lat": 42.20, "lon": 9.05, "elevation_m": 400},
                {"id": f"G{i}b", "name": "Ziel", "lat": 42.25, "lon": 9.09, "elevation_m": 1200},
            ],
        })
    rows = [{"metric_id": m, "formats": {"email": "raw", "telegram": "raw"}} for m in FOLGE]
    for r in rows:
        if r["metric_id"] == "gust":
            r["formats"] = {"email": gust_form, "telegram": gust_form}
        if r["metric_id"] == "precipitation":
            r["formats"] = {"email": precip_form, "telegram": precip_form}
    tid = f"golden-alarm-{user}"
    return {
        "id": tid, "name": "GR20 Golden", "stages": stages,
        "aggregation": {"profile": "summer_trekking"},
        "display_config": {
            "trip_id": tid,
            "metrics": [{"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
                        for i, m in enumerate(FOLGE)],
            "placements": {"version": 1, "rows": rows, "outlook_reports": []},
            "ampel": {"template": "alpen-trekking"},
        },
        "report_config": {
            "trip_id": tid, "enabled": True, "morning_time": "07:00:00",
            "evening_time": "18:00:00", "send_email": True, "send_sms": False,
            "send_telegram": False, "email_format": "full", "alert_on_changes": True,
        },
        "alert_rules": [
            {"id": "r-gust", "kind": "absolute", "metric": "wind_gust", "threshold": 50,
             "unit": "km/h", "severity": "warning", "enabled": True, "channels": ["email"]},
            {"id": "r-precip", "kind": "absolute", "metric": "precipitation_sum",
             "threshold": 5, "unit": "mm", "severity": "warning", "enabled": True,
             "channels": ["email"]},
            {"id": "r-tmin", "kind": "absolute", "metric": "temperature_min", "threshold": 0,
             "unit": "°C", "severity": "warning", "enabled": True, "channels": ["email"]},
            {"id": "r-temp", "kind": "absolute", "metric": "temperature_max", "threshold": 30,
             "unit": "°C", "severity": "warning", "enabled": False, "channels": ["email"]},
        ],
    }


ORTE_PRESET = {
    "id": "golden-orte", "name": "Golden Orte", "profil": "allgemein",
    "location_ids": ["golden-0", "golden-1"],
    "display_config": {
        "ampel": {"template": "allgemein"},
        "metric_alert_levels": {"wind_gust": "standard", "precipitation_sum": "standard"},
    },
}

# --------------------------------------------------------------------------- #
# Wetter: Anker (alt) und frische Reihe je Stunde (UTC)
# --------------------------------------------------------------------------- #
META = ForecastMeta(provider=Provider.OPENMETEO, model="arome_france",
                    run=datetime(*TAG, 0, 0, tzinfo=UTC), grid_res_km=1.3, interp="point_grid")


def _dp(stunde: int, gust: float, precip: float, temp: float) -> ForecastDataPoint:
    return ForecastDataPoint(
        ts=datetime(*TAG, stunde, 0, tzinfo=UTC), t2m_c=temp, wind10m_kmh=18.0,
        gust_kmh=gust, precip_1h_mm=precip, pop_pct=60, cloud_total_pct=70,
        thunder_level=ThunderLevel.NONE, wind_chill_c=12.0, visibility_m=20000.0,
        wmo_code=61, is_day=1,
    )


STUNDEN = list(range(6, 17))  # 07:00..17:00 Ortszeit
# Boeen: alt 30..40 (gelb), neu bis 56 (orange): 8 betroffene Stunden -> Kappung
GUST_ALT = {h: 30.0 + (h % 3) for h in STUNDEN}
# Kappung: 9 betroffene Stunden; die sechs staerksten (Stufe orange) liegen
# nicht zusammenhaengend (09:00 und 12:00 Ortszeit nur gelb) -> Luecke.
GUST_NEU = {6: 31, 7: 52, 8: 53, 9: 40, 10: 54, 11: 55, 12: 41, 13: 56, 14: 57, 15: 38, 16: 31}
PREC_ALT = {h: 0.2 for h in STUNDEN}
TEMP_ALT = {h: 5.0 for h in STUNDEN}
# Tagestief (Seite unten): neu -4 (orange in alpen-trekking: < -3)
TEMP_NEU = {6: 3.0, 7: -1.0, 8: -4.0, 9: -2.0, 10: 1.0, 11: 4.0, 12: 6.0, 13: 7.0, 14: 7.0, 15: 6.0, 16: 5.0}
PREC_NEU = {6: 0.2, 7: 0.2, 8: 0.4, 9: 1.6, 10: 2.4, 11: 1.8, 12: 0.2, 13: 0.2, 14: 0.2, 15: 0.2, 16: 0.2}


def _reihe(gust: dict, prec: dict, temp: dict) -> NormalizedTimeseries:
    return NormalizedTimeseries(meta=META, data=[_dp(h, gust[h], prec[h], temp[h]) for h in STUNDEN])


def _segment(gust: dict, prec: dict, temp: dict) -> SegmentWeatherData:
    seg = TripSegment(
        segment_id=2,
        start_point=GPXPoint(lat=42.20, lon=9.05, elevation_m=400.0, distance_from_start_km=0.0),
        end_point=GPXPoint(lat=42.25, lon=9.09, elevation_m=1200.0, distance_from_start_km=8.0),
        start_time=datetime(*TAG, 6, 0, tzinfo=UTC), end_time=datetime(*TAG, 16, 0, tzinfo=UTC),
        duration_hours=10.0, distance_km=8.0, ascent_m=800.0, descent_m=0.0,
    )
    agg = SegmentWeatherSummary(gust_max_kmh=max(gust.values()),
                                precip_sum_mm=round(sum(prec.values()), 1),
                                temp_min_c=min(temp.values()), temp_max_c=max(temp.values()))
    return SegmentWeatherData(segment=seg, timeseries=_reihe(gust, prec, temp), aggregated=agg,
                              fetched_at=datetime(*TAG, 6, 0, tzinfo=UTC), provider="openmeteo")


def _feld(field: str):
    return next(f for f in ampel_alarm.AMPEL_FELDER if f.field == field)


def _changes(ampel: dict, alt: SegmentWeatherData, neu: SegmentWeatherData, sid: str,
             felder=("gust_max_kmh", "precip_sum_mm", "temp_min_c")) -> list:
    out = []
    for field in felder:
        feld = _feld(field)
        ab = ampel_alarm._ALARM_AB_RANG[ampel["metrics"][feld.catalog_id]["alarm_ab"]]
        ch = ampel_alarm._ereignis(feld, ampel, ab, ampel_alarm._werte(alt, feld, None),
                                   ampel_alarm._werte(neu, feld, None), sid)
        assert ch is not None, f"kein Ampel-Ereignis fuer {field}"
        ch.occurred_at = datetime(*TAG, {"gust_max_kmh": 14, "precip_sum_mm": 10,
                                         "temp_min_c": 8}[field], 0, tzinfo=UTC)
        out.append(ch)
    return out


def _mime(name: str, *, subject: str, html: str, plain: str, lang: str, to: str) -> bytes:
    from output.channels.email import build_mime_message

    msg = build_mime_message(
        subject=subject, body=html, from_addr="gregor_zwanzig@henemm.com",
        to_header=to, reply_to=None, html=True, plain_text_body=plain,
        mail_type="deviation-alert", mail_format=None,
        message_id=f"<{name}.golden-{lang}@henemm.com>", lang=lang,
    )
    msg.replace_header("Date", DATUM_KOPF)
    msg.set_boundary(f"==golden-{lang}-{name}==")
    return msg.as_bytes()


def trip_mail(konfig: dict, lang: str, name: str, to: str) -> bytes:
    trip = load_trip_from_dict(copy.deepcopy(konfig))
    ampel = resolve_ampel(trip)
    alt, neu = _segment(GUST_ALT, PREC_ALT, TEMP_ALT), _segment(GUST_NEU, PREC_NEU, TEMP_NEU)
    msg = to_alert_message(
        _changes(ampel, alt, neu, "2"), [neu], trip.name, tz=TZ, stand_at=STAND,
        now_utc=NOW_UTC, stage_number=2, anchor_segments=[alt],
        format_modes=_alert_format_modes(trip.display_config),
        indicator_keys=_alert_indicator_keys(trip.display_config), ampel=ampel,
    )
    texts = render_channel_texts(msg, lang=lang)
    return _mime(name, subject=texts.subject, html=texts.html, plain=texts.plain, lang=lang,
                 to=to)


def orte_mail(preset: dict, name: str) -> bytes:
    from services.point_weather import PointWeatherData

    ampel = resolve_ampel(preset)
    groups, anker = [], {}
    for ort, lat, lon in (("Innsbruck", 47.27, 11.39), ("Lienz", 46.83, 12.77)):
        alt, neu = _segment(GUST_ALT, PREC_ALT, TEMP_ALT), _segment(GUST_NEU, PREC_NEU, TEMP_ALT)

        def _pt(s):
            return PointWeatherData(id=ort.lower(), name=ort, lat=lat, lon=lon,
                                    timeseries=s.timeseries, aggregated=s.aggregated,
                                    fetched_at=s.fetched_at, provider="openmeteo")
        groups.append((ort, _changes(ampel, alt, neu, ort.lower(),
                                     ("gust_max_kmh", "precip_sum_mm")), _pt(neu)))
        anker[ort] = _pt(alt)
    msg = to_multi_point_alert_message(groups, tz=ZoneInfo("Europe/Vienna"), stand_at=STAND,
                                       anchor_points=anker, ampel=ampel)
    texts = render_channel_texts(msg, lang="de")
    return _mime(name, subject=texts.subject, html=texts.html, plain=texts.plain, lang="de",
                 to="golden-orte@henemm.com")


# --------------------------------------------------------------------------- #
# Fix-Loop 2 (#3625 F013/F015): weitere Ereignisarten aus derselben Kette --
# Wind (Einfach), Tageshoechst, Neuschnee, Sicht, UV, Gewitter (Verschaerfung),
# Boeen (Entwarnung), Niederschlag (Sprung rot -> rot), Vorlage alpen-trekking.
# --------------------------------------------------------------------------- #
FOLGE_C = ["temperature", "wind", "gust", "precipitation", "thunder", "visibility",
           "uv_index", "fresh_snow"]


def trip_konfig_c() -> dict:
    konfig = trip_konfig("c", gust_form="raw", precip_form="raw")
    dc = konfig["display_config"]
    dc["metrics"] = [{"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
                     for i, m in enumerate(FOLGE_C)]
    dc["placements"]["rows"] = [
        {"metric_id": m, "formats": {"email": "simplified" if m == "wind" else "raw",
                                     "telegram": "raw"}} for m in FOLGE_C]
    dc["ampel"] = {"template": "alpen-trekking", "metrics": {"uv_index": {"alarm_ab": "orange"}}}
    konfig["alert_rules"] = []
    return konfig


def _je_stunde(werte: dict, rest: float) -> dict:
    return {h: werte.get(h, rest) for h in STUNDEN}


# Stundenwerte (UTC-Stunde -> Wert); alt = Anker, neu = frische Reihe.
C_ALT = {
    "t2m_c": _je_stunde({}, 24.0), "wind10m_kmh": _je_stunde({}, 20.0),
    "gust_kmh": _je_stunde({9: 55.0, 10: 52.0}, 30.0),
    "precip_1h_mm": _je_stunde({8: 6.0, 9: 6.0, 10: 4.0}, 0.0),
    "visibility_m": _je_stunde({}, 5000), "uv_index": _je_stunde({}, 3.0),
    "snow_new_24h_cm": _je_stunde({}, 0.0), "thunder_level": _je_stunde({}, ThunderLevel.NONE),
}
C_NEU = {
    "t2m_c": _je_stunde({11: 29.0, 12: 31.0, 13: 30.5}, 24.0),
    "wind10m_kmh": _je_stunde({12: 46.0, 13: 50.0, 14: 47.0}, 20.0),
    "gust_kmh": _je_stunde({}, 20.0),
    "precip_1h_mm": _je_stunde({8: 9.0, 9: 10.0, 10: 8.0}, 0.0),
    "visibility_m": _je_stunde({7: 800, 8: 150}, 5000), "uv_index": _je_stunde({12: 9.0}, 3.0),
    "snow_new_24h_cm": _je_stunde({7: 6.0, 8: 6.0}, 0.0),
    "thunder_level": _je_stunde({14: ThunderLevel.HIGH, 15: ThunderLevel.MED}, ThunderLevel.NONE),
}


def _segment_c(w: dict) -> SegmentWeatherData:
    seg = _segment(GUST_ALT, PREC_ALT, TEMP_ALT)
    rang = {ThunderLevel.NONE: 0, ThunderLevel.LOW: 1, ThunderLevel.MED: 2, ThunderLevel.HIGH: 3}
    reihe = NormalizedTimeseries(meta=META, data=[ForecastDataPoint(
        ts=datetime(*TAG, h, 0, tzinfo=UTC), pop_pct=60, cloud_total_pct=70, wind_chill_c=12.0,
        wmo_code=61, is_day=1, **{k: v[h] for k, v in w.items()}) for h in STUNDEN])
    agg = SegmentWeatherSummary(
        temp_min_c=min(w["t2m_c"].values()), temp_max_c=max(w["t2m_c"].values()),
        wind_max_kmh=max(w["wind10m_kmh"].values()), gust_max_kmh=max(w["gust_kmh"].values()),
        precip_sum_mm=round(sum(w["precip_1h_mm"].values()), 1),
        visibility_min_m=min(w["visibility_m"].values()), uv_index_max=max(w["uv_index"].values()),
        snow_new_sum_cm=round(sum(w["snow_new_24h_cm"].values()), 1),
        thunder_level_max=max(w["thunder_level"].values(), key=rang.get))
    return SegmentWeatherData(segment=seg.segment, timeseries=reihe, aggregated=agg,
                              fetched_at=seg.fetched_at, provider="openmeteo")


C_FELDER = {"wind_max_kmh": 13, "temp_max_c": 12, "snow_new_sum_cm": 8,
            "visibility_min_m": 8, "uv_index_max": 12, "thunder_level_max": 14,
            "gust_max_kmh": 9, "precip_sum_mm": 9}


def _changes_frei(ampel: dict, alt, neu, sid: str, felder: dict) -> list:
    out = []
    for field, stunde in felder.items():
        feld = _feld(field)
        ab = ampel_alarm._ALARM_AB_RANG[ampel["metrics"][feld.catalog_id]["alarm_ab"]]
        ch = ampel_alarm._ereignis(feld, ampel, ab, ampel_alarm._werte(alt, feld, None),
                                   ampel_alarm._werte(neu, feld, None), sid)
        assert ch is not None, f"kein Ampel-Ereignis fuer {field}"
        ch.occurred_at = datetime(*TAG, stunde, 0, tzinfo=UTC)
        out.append(ch)
    return out


def trip_mail_c(konfig: dict, lang: str) -> bytes:
    trip = load_trip_from_dict(copy.deepcopy(konfig))
    ampel = resolve_ampel(trip)
    alt, neu = _segment_c(C_ALT), _segment_c(C_NEU)
    msg = to_alert_message(
        _changes_frei(ampel, alt, neu, "2", C_FELDER), [neu], trip.name, tz=TZ, stand_at=STAND,
        now_utc=NOW_UTC, stage_number=2, anchor_segments=[alt],
        format_modes=_alert_format_modes(trip.display_config),
        indicator_keys=_alert_indicator_keys(trip.display_config), ampel=ampel,
    )
    texts = render_channel_texts(msg, lang=lang)
    return _mime(f"deviation_alert_c_{lang}", subject=texts.subject, html=texts.html,
                 plain=texts.plain, lang=lang,
                 to="golden-c@henemm.com" if lang == "de" else "golden-c+en@henemm.com")


ORTE_GEWITTER_PRESET = {
    "id": "golden-orte-g", "name": "Golden Orte Gewitter", "profil": "allgemein",
    "location_ids": ["golden-0"], "display_config": {"ampel": {"template": "allgemein"}},
}


def orte_gewitter_mail(preset: dict) -> bytes:
    from services.point_weather import PointWeatherData

    ampel = resolve_ampel(preset)
    alt, neu = _segment_c(C_ALT), _segment_c(C_NEU)

    def _pt(s):
        return PointWeatherData(id="innsbruck", name="Innsbruck", lat=47.27, lon=11.39,
                                timeseries=s.timeseries, aggregated=s.aggregated,
                                fetched_at=s.fetched_at, provider="openmeteo")
    changes = _changes_frei(ampel, alt, neu, "innsbruck",
                            {"thunder_level_max": 14, "precip_sum_mm": 9})
    msg = to_multi_point_alert_message([("Innsbruck", changes, _pt(neu))],
                                       tz=ZoneInfo("Europe/Vienna"), stand_at=STAND,
                                       anchor_points={"Innsbruck": _pt(alt)}, ampel=ampel)
    texts = render_channel_texts(msg, lang="de")
    return _mime("deviation_alert_orte_gewitter", subject=texts.subject, html=texts.html,
                 plain=texts.plain, lang="de", to="golden-orte@henemm.com")


def main() -> None:
    konfig_a = trip_konfig("a", gust_form="simplified", precip_form="raw")
    konfig_b = trip_konfig("b", gust_form="raw", precip_form="simplified")
    konfig_c = trip_konfig_c()
    mails = {
        "deviation_alert_de": trip_mail(konfig_a, "de", "deviation_alert", "golden@henemm.com"),
        "deviation_alert_en": trip_mail(konfig_a, "en", "deviation_alert", "golden+en@henemm.com"),
        "deviation_alert_nutzer_b_de": trip_mail(konfig_b, "de", "deviation_alert_b",
                                                 "golden-b@henemm.com"),
        "deviation_alert_orte_de": orte_mail(ORTE_PRESET, "deviation_alert_orte"),
        "deviation_alert_c_de": trip_mail_c(konfig_c, "de"),
        "deviation_alert_c_en": trip_mail_c(konfig_c, "en"),
        "deviation_alert_orte_gewitter_de": orte_gewitter_mail(ORTE_GEWITTER_PRESET),
    }
    konfigs = {"deviation_alert_trip_a": konfig_a, "deviation_alert_trip_b": konfig_b,
               "deviation_alert_orte": ORTE_PRESET, "deviation_alert_trip_c": konfig_c,
               "deviation_alert_orte_gewitter": ORTE_GEWITTER_PRESET}
    for stamm, eml in mails.items():
        (FIX / f"{stamm}.eml").write_bytes(eml)
        print(FIX / f"{stamm}.eml")
    for stamm, konfig in konfigs.items():
        (FIX / f"{stamm}.konfig.json").write_text(
            json.dumps(konfig, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(FIX / f"{stamm}.konfig.json")


if __name__ == "__main__":
    main()
