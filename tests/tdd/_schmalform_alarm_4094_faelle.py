"""Faelle und Erzeugung des Vorher-Stands fuer #4094 (Schmalform + Alarm-Bausteine).

SPEC: docs/specs/fast/telegram-schmalform-alarm-katalog-4094.md (Test Plan, AC-3/AC-4).

Das Soll ``tests/fixtures/schmalform_alarm_4094_vorher.json`` ist mit dem
UNVERAENDERTEN Code vor #4094 erzeugt::

    uv run python -m tests.tdd._schmalform_alarm_4094_faelle --erzeugen

Telegram-Schmalform: alle Nachrichten (``render_telegram_bubbles_mit_ampel``)
abends und morgens, DE/EN, fuer die Konfig-Matrix

* Temperatur, gefuehlte Temperatur und ihre Nachtwerte (alle 16 Teilmengen,
  dazu Wind) -- Wanderextrema, Nachtwert als Untergrenze, eigene Nachtzeile;
* Gewitter (keine/leicht/stark) x Datenluecke der Gewitterdaten x Ziel-
  Datenluecke -- mit Tagesstufe (Tagesfenster) und ohne (Rueckfall
  ``_overview_line`` ueber die Gehzeit-Zeilen), Achtung-Block und
  Stundentabelle (``_zelle_ab_gelb``);
* Windrichtung zusammengefuehrt (``scale``) und eigen (``raw``).

Ampel-/Alarm-Bausteine: Ampel-Ereignisse Temperatur (``temp_max_c``),
Tiefsttemperatur (``temp_min_c``), Niederschlag (``precip_sum_mm``) und das
Gewitter-Ereignis mit Hagel (``thunder_level_max``), je Betreff, Mail (Text
und HTML), Telegram und SMS in DE/EN, mit Stundenzeilen aus Anker- und
Frischreihe. Echte Modellobjekte, echte Renderer, feste Eingaben, kein Mock.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from itertools import product
from pathlib import Path

from app.ampel import ampel_mit_bezug, resolve_ampel
from app.models import (
    ChangeSeverity, ForecastDataPoint, ForecastMeta, MetricConfig, NormalizedTimeseries,
    Provider, SegmentWeatherSummary, ThunderLevel, UnifiedWeatherDisplayConfig, WeatherChange,
)
from output.renderers.alert.project import to_alert_message
from output.renderers.alert.render import (
    render_email, render_sms, render_subject, render_telegram,
)
from output.renderers.email.helpers import dp_to_row
from output.renderers.narrow import _overview_line, render_telegram_bubbles_mit_ampel
from utils.timezone import local_hour
from tests.helpers.telegram_briefing_fixture import HOECHSTE_STELLE_M, START, TZ, _segment

SOLL = Path(__file__).resolve().parents[1] / "fixtures" / "schmalform_alarm_4094_vorher.json"
TRIP = "Testtour"
LANGS = ("de", "en")
BERICHTE = ("evening", "morning")
TEMP_IDS = ("temperature", "wind_chill", "temperature_night", "wind_chill_night")
STUFEN = ("NONE", "LOW", "HIGH")
TRENNER = "\n---\n"


# ---------------------------------------------------------------------------
# Eingaben
# ---------------------------------------------------------------------------

def _punkt(dp: ForecastDataPoint, *, stufe: ThunderLevel, luecke: bool) -> ForecastDataPoint:
    """Gefuehlte Temperatur deutlich unter der gemessenen, Windrichtung wechselnd,
    Gewitter 13-15 Uhr in ``stufe``, optional Gewitter-Datenluecke um 10 Uhr."""
    h = local_hour(dp.ts, TZ)
    return replace(
        dp, wind_chill_c=round(dp.t2m_c - 4.0 - (h % 3), 1),
        wind_direction_deg=(200 + 10 * h) % 360,
        thunder_level=stufe if 13 <= h <= 15 else ThunderLevel.NONE,
        thunder_gap=luecke and h == 10)


def _seg(seg_id, km, hours, *, stufe: ThunderLevel = ThunderLevel.NONE, luecke: bool = False):
    seg = _segment(seg_id, km, hours, [])
    data = [_punkt(dp, stufe=stufe, luecke=luecke) for dp in seg.timeseries.data]
    return replace(seg, timeseries=replace(seg.timeseries, data=data),
                   aggregated=replace(seg.aggregated, thunder_level_max=stufe))


def _nacht() -> NormalizedTimeseries:
    """Nacht am Ziel: Ankunft 16 Uhr bis 06 Uhr Folgetag, gemessen 2,4 °C,
    gefuehlt -3,1 °C als Minimum (beide verschieden von den Gehzeit-Werten)."""
    day0 = START.replace(hour=0)
    data = []
    for h in range(16, 31):
        t2m = 2.4 + abs(h - 27) * 0.6
        data.append(ForecastDataPoint(
            ts=day0 + timedelta(hours=h), t2m_c=round(t2m, 1),
            wind_chill_c=round(t2m - 5.5, 1), wind10m_kmh=12.0, gust_kmh=25.0,
            precip_1h_mm=0.0, cloud_total_pct=30, thunder_level=ThunderLevel.NONE,
            humidity_pct=70, pop_pct=10.0, visibility_m=15000, freezing_level_m=2600,
            wind_direction_deg=250))
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="golden",
                        run=day0.astimezone(timezone.utc), grid_res_km=1.0,
                        interp="point_grid")
    return NormalizedTimeseries(meta=meta, data=data)


def _dc(eintraege: list[tuple[str, str | None]]) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="t4094",
        metrics=[MetricConfig(metric_id=mid, enabled=True, bucket="primary", order=i,
                              format_mode=fm)
                 for i, (mid, fm) in enumerate(eintraege)],
        updated_at=START,
    )


def _tabellen(segments, dc) -> list[list[dict]]:
    out = []
    for sd in segments:
        # Gehzeit-Stunden beidseitig inklusive (Ortszeit; naive ts = UTC, #1345)
        von, bis = local_hour(sd.segment.start_time, TZ), local_hour(sd.segment.end_time, TZ)
        out.append([dp_to_row(dp, dc, tz=TZ) for dp in sd.timeseries.data
                    if von <= local_hour(dp.ts, TZ) <= bis])
    return out


def _bubbles(dc, report_type: str, lang: str, *, stufe=ThunderLevel.NONE,
             luecke: bool = False, has_gap: bool = False) -> str:
    segments = [_seg(1, (0.0, 8.4), (7, 12), stufe=stufe, luecke=luecke),
                _seg("Ziel", (8.4, 14.2), (12, 16), stufe=stufe, luecke=luecke)]
    bubbles = render_telegram_bubbles_mit_ampel(
        segments=segments, seg_tables=_tabellen(segments, dc), dc=dc,
        ampel=ampel_mit_bezug(resolve_ampel(dc), HOECHSTE_STELLE_M),
        report_type=report_type, tz=TZ, trip_name=TRIP, night_weather=_nacht(),
        has_gap=has_gap, lang=lang)
    return TRENNER.join(b.text for b in bubbles)


# ---------------------------------------------------------------------------
# Faelle Telegram-Schmalform
# ---------------------------------------------------------------------------

def temp_auswahl(maske: int) -> list[str]:
    return [mid for i, mid in enumerate(TEMP_IDS) if maske & (1 << i)]


def temp_fall(maske: int, report_type: str, lang: str) -> str:
    return _bubbles(_dc([("wind", None)] + [(m, None) for m in temp_auswahl(maske)]),
                    report_type, lang)


def gewitter_fall(stufe: str, luecke: bool, has_gap: bool, report_type: str, lang: str) -> str:
    dc = _dc([("temperature", None), ("thunder", None), ("precipitation", None)])
    return _bubbles(dc, report_type, lang, stufe=ThunderLevel[stufe], luecke=luecke,
                    has_gap=has_gap)


def gewitter_rueckfall(stufe: str, has_gap: bool, lang: str) -> str:
    """Kurzuebersicht ohne Tagesstufe (kein Tagesfenster-Kontext)."""
    dc = _dc([("thunder", None)])
    segments = [_seg(1, (0.0, 14.2), (7, 16), stufe=ThunderLevel[stufe])]
    return _overview_line("thunder", _tabellen(segments, dc), set(), has_gap=has_gap,
                          ampel=resolve_ampel(dc), lang=lang)


def wind_fall(modus: str, report_type: str, lang: str) -> str:
    return _bubbles(_dc([("wind", None), ("gust", None), ("wind_direction", modus)]),
                    report_type, lang)


def telegram_faelle() -> dict[str, callable]:
    faelle = {}
    for maske, rt, lang in product(range(16), BERICHTE, LANGS):
        name = "+".join(temp_auswahl(maske)) or "ohne"
        faelle[f"tg|temp|{name}|{rt}|{lang}"] = (temp_fall, (maske, rt, lang))
    for stufe, luecke, gap, rt, lang in product(STUFEN, (False, True), (False, True),
                                                 BERICHTE, LANGS):
        faelle[f"tg|gewitter|{stufe}|luecke={int(luecke)}|gap={int(gap)}|{rt}|{lang}"] = (
            gewitter_fall, (stufe, luecke, gap, rt, lang))
    for stufe, gap, lang in product(STUFEN, (False, True), LANGS):
        faelle[f"tg|gewitter_ohne_tagesstufe|{stufe}|gap={int(gap)}|{lang}"] = (
            gewitter_rueckfall, (stufe, gap, lang))
    for modus, rt, lang in product(("scale", "raw"), BERICHTE, LANGS):
        faelle[f"tg|windrichtung|{modus}|{rt}|{lang}"] = (wind_fall, (modus, rt, lang))
    return faelle


# ---------------------------------------------------------------------------
# Faelle Ampel-Alarme
# ---------------------------------------------------------------------------

#: (Feld, alt, neu, Richtung, Art, Stufe von, Stufe bis)
ALARME = {
    "temperatur": ("temp_max_c", 24.0, 33.0, "increase", "verschaerfung", "yellow", "orange"),
    "tiefsttemperatur": ("temp_min_c", 2.0, -6.0, "decrease", "sprung", "green", "orange"),
    "niederschlag": ("precip_sum_mm", 4.0, 22.0, "increase", "verschaerfung", "yellow", "red"),
    "gewitter_hagel": ("thunder_level_max", 0.0, 2.0, "increase", None, None, None),
}


#: Verschiebung der ALTEN Reihe (Anker) je Fall: (Feld, Summand) -- damit
#: die Stundenzeilen alt -> neu entstehen.
_ANKER_VERSATZ = {
    "temperatur": ("t2m_c", -9.0), "tiefsttemperatur": ("t2m_c", 8.0),
    "niederschlag": ("precip_1h_mm", 0.0), "gewitter_hagel": (None, 0.0),
}


def _frische_reihe(fall: str, dp: ForecastDataPoint) -> ForecastDataPoint:
    if fall == "niederschlag":
        h = local_hour(dp.ts, TZ)
        return replace(dp, precip_1h_mm=6.0 if 12 <= h <= 14 else dp.precip_1h_mm)
    return dp


def _alarm_segmente(fall: str):
    """Ein Segment 07-16 Uhr (Gewitter 13-15 Uhr liegt im Fenster)."""
    stufe = ThunderLevel.HIGH if fall == "gewitter_hagel" else ThunderLevel.NONE
    frisch = _seg(1, (0.0, 14.2), (7, 16), stufe=stufe)
    frisch = replace(frisch, timeseries=replace(frisch.timeseries, data=[
        _frische_reihe(fall, dp) for dp in frisch.timeseries.data]))
    if fall == "gewitter_hagel":
        frisch = replace(frisch, aggregated=SegmentWeatherSummary(
            hail_flag=True, thunder_level_max=ThunderLevel.HIGH))
    anker = _seg(1, (0.0, 14.2), (7, 16), stufe=ThunderLevel.NONE)
    feld, summand = _ANKER_VERSATZ[fall]
    if feld is not None:
        anker = replace(anker, timeseries=replace(anker.timeseries, data=[
            replace(dp, **{feld: round(getattr(dp, feld) + summand, 1)})
            for dp in anker.timeseries.data]))
    return frisch, anker


def alarm_fall(fall: str, lang: str) -> str:
    feld, alt, neu, richtung, art, von, bis = ALARME[fall]
    ampel_felder = {} if art is None else {"art": art, "stufe_von": von, "stufe_bis": bis}
    ch = WeatherChange(
        metric=feld, old_value=alt, new_value=neu, delta=neu - alt, threshold=1.0,
        severity=ChangeSeverity.MAJOR, direction=richtung, segment_id="1",
        occurred_at=datetime(2026, 10, 29, 12, 0, tzinfo=timezone.utc), **ampel_felder)
    frisch, anker = _alarm_segmente(fall)
    msg = to_alert_message(
        [ch], [frisch], TRIP, tz=TZ, stand_at="09:30", anchor_segments=[anker],
        ampel=resolve_ampel(None))
    html, plain = render_email(msg, lang=lang)
    teile = {"betreff": render_subject(msg, lang=lang), "mail_text": plain,
             "mail_html": html, "telegram": render_telegram(msg, lang=lang),
             "sms": render_sms(msg)}  # Protokoll-Token, sprachfrei
    return json.dumps(teile, ensure_ascii=False, sort_keys=True)


def alarm_faelle() -> dict[str, tuple]:
    return {f"alarm|{fall}|{lang}": (alarm_fall, (fall, lang))
            for fall, lang in product(ALARME, LANGS)}


def alle_faelle() -> dict[str, tuple]:
    return {**telegram_faelle(), **alarm_faelle()}


def rendern(name: str) -> str:
    fn, args = alle_faelle()[name]
    return fn(*args)


def ist() -> dict[str, str]:
    return {name: fn(*args) for name, (fn, args) in alle_faelle().items()}


if __name__ == "__main__" and "--erzeugen" in sys.argv:
    daten = ist()
    SOLL.parent.mkdir(parents=True, exist_ok=True)
    SOLL.write_text(json.dumps(daten, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    print(f"{SOLL.name}: {len(daten)} Faelle")
