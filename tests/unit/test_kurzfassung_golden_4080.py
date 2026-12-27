"""Vorher-Nachher-Gleichheit der Kurzfassung (Issue #4080, AC-3).

SPEC: docs/specs/fast/kurzfassung-wortfunktionen-4080.md (AC-1..AC-4).

Die Wolken-, Niederschlags-, Wind- und Gewitter-Saetze der Kurzfassung
ziehen von ``CompactSummaryFormatter`` nach ``output.metric_format`` um. Der
Umzug darf keinen Satz veraendern. ``kurzfassung_golden_4080.json`` wurde mit
dem Code VOR dem Umzug erzeugt; dieser Test baut dieselben Faelle (echte
``ForecastDataPoint``/``SegmentWeatherSummary``, keine Mocks) ueber den echten
Kern ``format_weather_summary`` in DE und EN und vergleicht zeichengleich.

Die Kurzfassung ist die EINE Quelle des Satzes fuer E-Mail (Plain/HTML) und
Telegram; SMS/Premium-SMS lesen ihn nicht (eigene Tokens) -- Gleichheit hier
deckt damit jeden Kanal ab, der den Satz zeigt.

Dazu Tests auf die neuen oeffentlichen ``metric_format``-Funktionen und darauf,
dass die Kurzfassung keine eigene Wortfunktion mehr traegt (AC-2).

Regeneration (nur bewusst, nur mit dem Code VOR einer Aenderung!)::

    uv run python -m tests.unit.test_kurzfassung_golden_4080
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from app.models import (
    ForecastDataPoint,
    MetricConfig,
    PrecipType,
    SegmentWeatherSummary,
    ThunderLevel,
    UnifiedWeatherDisplayConfig,
)

GOLDEN = Path(__file__).with_name("kurzfassung_golden_4080.json")
TZ = ZoneInfo("Europe/Berlin")
SPRACHEN = ("de", "en")
# 2026-07-11 04:00 Ortszeit (MESZ, UTC+2) = 02:00 UTC; Fenster 04..19 Uhr.
_START_UTC = datetime(2026, 7, 11, 2, 0, tzinfo=timezone.utc)
_STUNDEN = 16


def _punkte(**je_stunde) -> list[ForecastDataPoint]:
    """16 Stundenpunkte 04..19 Ortszeit. ``je_stunde``: Feld -> Funktion(h_lokal)."""
    punkte = []
    for i in range(_STUNDEN):
        h = 4 + i
        felder = {"t2m_c": 12.0, "wind10m_kmh": 8.0, "gust_kmh": 10.0,
                  "precip_1h_mm": 0.0, "cloud_total_pct": 40}
        for feld, fn in je_stunde.items():
            felder[feld] = fn(h)
        punkte.append(ForecastDataPoint(ts=_START_UTC + timedelta(hours=i), **felder))
    return punkte


def _summary(**extra) -> SegmentWeatherSummary:
    werte = {"temp_min_c": 8.0, "temp_max_c": 16.0, "cloud_avg_pct": 55,
             "wind_direction_avg_deg": 225}
    werte.update(extra)
    return SegmentWeatherSummary(**werte)


def _dc(*, wolken_friendly: bool = True, richtung: bool = True,
        thunder_friendly: bool = True) -> UnifiedWeatherDisplayConfig:
    metriken = [
        MetricConfig(metric_id="cloud_total", use_friendly_format=wolken_friendly),
        MetricConfig(metric_id="precipitation"),
        MetricConfig(metric_id="wind"),
        MetricConfig(metric_id="gust"),
        MetricConfig(metric_id="thunder", use_friendly_format=thunder_friendly),
    ]
    if richtung:
        metriken.append(MetricConfig(metric_id="wind_direction"))
    return UnifiedWeatherDisplayConfig(trip_id="golden-4080", metrics=metriken)


def _regen(stunden: dict[int, float]):
    return lambda h: stunden.get(h, 0.0)


def _gewitter(stunden: dict[int, ThunderLevel]):
    return lambda h: stunden.get(h, ThunderLevel.NONE)


def faelle() -> dict:
    """Name -> (summary, hourly, dc, has_gap). Deckt die Faelle aus AC-3 ab."""
    nass = {h: 1.2 for h in range(4, 20)}
    return {
        # Wolken
        "wolken_emoji_fenster": (_summary(), _punkte(cloud_total_pct=lambda h: 10 + 5 * h),
                                 _dc(), False),
        "wolken_prozent_fenster": (_summary(), _punkte(cloud_total_pct=lambda h: 90),
                                   _dc(wolken_friendly=False), False),
        "wolken_aggregat_fallback": (_summary(cloud_avg_pct=73),
                                     _punkte(cloud_total_pct=lambda h: None),
                                     _dc(wolken_friendly=False), False),
        "wolken_ohne_wert": (_summary(cloud_avg_pct=None),
                             _punkte(cloud_total_pct=lambda h: None), _dc(), False),
        # Regen: Dauer, Spitze, ab, bis, Fenster
        "regen_dauer": (_summary(), _punkte(precip_1h_mm=_regen(nass)), _dc(), False),
        "regen_dauer_mit_spitze": (
            _summary(), _punkte(precip_1h_mm=_regen({**nass, 13: 9.0})), _dc(), False),
        "regen_ab": (_summary(), _punkte(precip_1h_mm=_regen(
            {h: 2.5 for h in range(14, 20)})), _dc(), False),
        "regen_bis": (_summary(), _punkte(precip_1h_mm=_regen(
            {h: 0.6 for h in range(4, 9)})), _dc(), False),
        "regen_fenster": (_summary(), _punkte(precip_1h_mm=_regen(
            {11: 0.4, 12: 3.0, 13: 1.0})), _dc(), False),
        "regen_einzelstunde_spitze": (_summary(), _punkte(precip_1h_mm=_regen(
            {12: 6.0})), _dc(), False),
        "regen_randstunde_spitze": (_summary(), _punkte(precip_1h_mm=_regen(
            {4: 0.3, 5: 1.5, 18: 0.2, 19: 0.8})), _dc(), False),
        "regen_unter_grenze_spuren": (_summary(), _punkte(precip_1h_mm=_regen(
            {h: 0.05 for h in range(4, 8)})), _dc(), False),
        # Schnee / gemischt / unbekannte Art
        "schnee": (_summary(), _punkte(
            precip_1h_mm=_regen({h: 1.0 for h in range(9, 15)}),
            precip_type=lambda h: PrecipType.SNOW if 9 <= h < 15 else None),
            _dc(), False),
        "gemischt": (_summary(), _punkte(
            precip_1h_mm=_regen({h: 1.0 for h in range(9, 15)}),
            precip_type=lambda h: PrecipType.MIXED if h == 10 else PrecipType.RAIN),
            _dc(), False),
        "schnee_und_regen": (_summary(), _punkte(
            precip_1h_mm=_regen({h: 1.0 for h in range(9, 15)}),
            precip_type=lambda h: PrecipType.SNOW if h < 12 else PrecipType.RAIN),
            _dc(), False),
        "spuren_schnee_unter_grenze": (_summary(), _punkte(
            precip_1h_mm=_regen({h: 0.05 for h in range(4, 8)}),
            precip_type=lambda h: PrecipType.SNOW),
            _dc(), False),
        # Trocken mit und ohne Datenluecke
        "trocken": (_summary(), _punkte(), _dc(), False),
        "trocken_mit_luecke": (_summary(), _punkte(), _dc(), True),
        "regen_mit_luecke": (_summary(), _punkte(precip_1h_mm=_regen(
            {h: 2.5 for h in range(14, 20)})), _dc(), True),
        # Wind mit Kompass und Boeen
        "wind_kompass_boeen": (_summary(), _punkte(
            wind10m_kmh=lambda h: 20.0 + h, gust_kmh=lambda h: 70.0 if h == 15 else 30.0),
            _dc(), False),
        "wind_ohne_kompass": (_summary(), _punkte(
            wind10m_kmh=lambda h: 45.0, gust_kmh=lambda h: 50.0),
            _dc(richtung=False), False),
        "wind_ohne_richtung_im_aggregat": (_summary(wind_direction_avg_deg=None), _punkte(
            wind10m_kmh=lambda h: 65.0, gust_kmh=lambda h: 95.0 if h == 7 else 66.0),
            _dc(), False),
        "wind_still": (_summary(), _punkte(
            wind10m_kmh=lambda h: 0.0, gust_kmh=lambda h: 0.0), _dc(), False),
        "wind_ohne_werte": (_summary(), _punkte(
            wind10m_kmh=lambda h: None, gust_kmh=lambda h: None), _dc(), False),
        # Gewitter LOW/MED/HIGH mit Herkunft und Hagel
        "gewitter_low_cape": (_summary(), _punkte(
            thunder_level=_gewitter({12: ThunderLevel.LOW, 13: ThunderLevel.LOW}),
            thunder_level_signals=lambda h: ["cape"] if h in (12, 13) else None),
            _dc(), False),
        "gewitter_med_hagel_ja": (_summary(), _punkte(
            thunder_level=_gewitter({14: ThunderLevel.MED, 15: ThunderLevel.LOW}),
            thunder_level_signals=lambda h: (["wettercode", "cape"] if h == 14
                                             else ["cape"] if h == 15 else None),
            hail_flag=lambda h: True if h == 14 else None),
            _dc(), False),
        "gewitter_high_hagel_nein": (_summary(), _punkte(
            thunder_level=_gewitter({16: ThunderLevel.HIGH, 17: ThunderLevel.HIGH,
                                     18: ThunderLevel.MED}),
            thunder_level_signals=lambda h: (["blitzdichte"] if h == 16
                                             else ["blitzpotenzial"] if h == 17
                                             else ["cape"] if h == 18 else None),
            hail_flag=lambda h: False if h in (16, 17, 18) else None),
            _dc(thunder_friendly=False), False),
        "gewitter_med_ohne_herkunft": (_summary(), _punkte(
            thunder_level=_gewitter({9: ThunderLevel.MED})), _dc(), False),
        # Alles zusammen
        "alles_zusammen": (_summary(), _punkte(
            cloud_total_pct=lambda h: 80,
            precip_1h_mm=_regen({h: 2.0 for h in range(13, 20)}),
            wind10m_kmh=lambda h: 30.0, gust_kmh=lambda h: 60.0 if h == 16 else 35.0,
            thunder_level=_gewitter({16: ThunderLevel.HIGH}),
            thunder_level_signals=lambda h: ["wettercode"] if h == 16 else None,
            hail_flag=lambda h: True if h == 16 else None),
            _dc(), False),
        "ohne_aggregat": (None, _punkte(), _dc(), False),
        "ohne_stunden": (_summary(), [], _dc(), False),
    }


def baue_saetze() -> dict:
    from output.renderers.compact_summary import CompactSummaryFormatter

    ergebnis = {}
    for name, (summary, hourly, dc, has_gap) in faelle().items():
        for lang in SPRACHEN:
            ergebnis[f"{name}.{lang}"] = CompactSummaryFormatter().format_weather_summary(
                summary, hourly, "Etappe", dc, TZ, has_gap=has_gap, lang=lang,
            )
    return ergebnis


def test_ac3_jeder_satz_zeichengleich_zum_stand_vor_dem_umzug():
    soll = json.loads(GOLDEN.read_text(encoding="utf-8"))
    ist = baue_saetze()
    assert set(ist) == set(soll), "Fallliste und Golden-Datei laufen auseinander"
    abweichend = {k: (soll[k], ist[k]) for k in soll if soll[k] != ist[k]}
    assert not abweichend, f"Saetze weichen vom Stand vor dem Umzug ab: {abweichend}"


def test_ac3_golden_deckt_jede_satzart_ab():
    """Gegenprobe gegen eine leere oder triviale Golden-Datei: jede Satzart
    aus AC-3 steht mindestens einmal wirklich im Text."""
    soll = json.loads(GOLDEN.read_text(encoding="utf-8"))
    alle_de = " | ".join(v for k, v in soll.items() if k.endswith(".de"))
    alle_en = " | ".join(v for k, v in soll.items() if k.endswith(".en"))
    for stueck in ("trocken?", "Schneefall", "Niederschlag", "Böen", "SW", "max 13:00",
                   "ab 14:00", "bis 8:00", "11:00–14:00", "Hagel: ja", "CAPE",
                   "Instabile Luftmasse", "Gewitter hoch", "Gewitter mittel"):
        assert stueck in alle_de, f"{stueck!r} fehlt in den DE-Saetzen"
    for stueck in ("dry?", "light snow", "gusts", "SW", "Hail: yes", "Thunderstorm high"):
        assert stueck in alle_en, f"{stueck!r} fehlt in den EN-Saetzen"
    assert alle_de != alle_en


# ---------------------------------------------------------------------------
# Die vier oeffentlichen Satzfunktionen in metric_format (AC-2/AC-4)
# ---------------------------------------------------------------------------

def test_metric_format_wolken_satz():
    from output.metric_format import wolken_satz

    hourly = _punkte(cloud_total_pct=lambda h: 90)
    assert wolken_satz(_summary(), friendly=False, lang="de", hourly=hourly) == "Wolken 90%"
    assert wolken_satz(_summary(), friendly=False, lang="en", hourly=hourly) == "Clouds 90%"
    assert wolken_satz(SegmentWeatherSummary(cloud_avg_pct=None), friendly=True) is None


def test_metric_format_niederschlag_satz_nimmt_zeitzone_sprache_luecke_ausdruecklich():
    """Erwartete Saetze mit dem Code VOR dem Umzug erzeugt (14 Uhr Berlin = 12 Uhr UTC)."""
    from output.metric_format import niederschlag_satz

    hourly = _punkte(precip_1h_mm=_regen({h: 2.5 for h in range(14, 20)}))
    assert niederschlag_satz(_summary(), hourly, tz=ZoneInfo("UTC"), lang="de") \
        == "trocken, mäßiger Regen ab 12:00"
    assert niederschlag_satz(_summary(), hourly, tz=TZ, lang="de") \
        == "trocken, mäßiger Regen ab 14:00"
    trocken = _punkte()
    assert niederschlag_satz(_summary(), trocken, tz=TZ, lang="de", has_gap=True) == "trocken?"
    assert niederschlag_satz(_summary(), trocken, tz=TZ, lang="en", has_gap=False) == "dry"
    assert niederschlag_satz(None, hourly, tz=TZ, lang="de") is None


def test_metric_format_wind_satz_boeen_zur_ortszeit():
    from output.metric_format import wind_satz

    hourly = _punkte(wind10m_kmh=lambda h: 20.0, gust_kmh=lambda h: 70.0 if h == 15 else 30.0)
    assert wind_satz(_summary(), hourly, tz=TZ, lang="de", wind_dir_enabled=True) \
        == "mäßiger Wind SW 20 km/h, Böen bis 70 km/h ab 15:00"
    assert wind_satz(_summary(), hourly, tz=ZoneInfo("UTC"), lang="de",
                     wind_dir_enabled=False) == "mäßiger Wind 20 km/h, Böen bis 70 km/h ab 13:00"


def test_metric_format_gewitter_satz_mit_hagel_und_herkunft():
    from output.metric_format import gewitter_satz

    hourly = _punkte(
        thunder_level=_gewitter({14: ThunderLevel.MED}),
        thunder_level_signals=lambda h: ["wettercode"] if h == 14 else None,
        hail_flag=lambda h: True if h == 14 else None,
    )
    assert gewitter_satz(hourly, tz=TZ, lang="de") \
        == "Gewitter mittel 14:00–15:00 · Wettercode · Hagel: ja"
    assert gewitter_satz(hourly, tz=TZ, lang="en") \
        == "Thunderstorm medium 14:00–15:00 · Weather code · Hail: yes"
    assert gewitter_satz(_punkte(), tz=TZ, lang="de") is None


def test_ac2_kurzfassung_traegt_keine_eigene_wortfunktion_mehr():
    """AC-2: keine der entfernten Methoden (auch nicht umbenannt) bleibt am
    Formatter; der Kern ruft die vier metric_format-Funktionen."""
    import inspect

    from output.renderers import compact_summary
    from output.renderers.compact_summary import CompactSummaryFormatter

    for name in ("_format_clouds", "_format_precipitation", "_precip_adjective",
                 "_precip_wort", "_find_rain_pattern", "_format_wind",
                 "_find_wind_peak", "_format_thunder"):
        assert not hasattr(CompactSummaryFormatter, name), name
    quelle = inspect.getsource(compact_summary)
    for fn in ("wolken_satz", "niederschlag_satz", "wind_satz", "gewitter_satz"):
        assert f"{fn}(" in quelle, f"Kurzfassung ruft {fn} nicht"
    for verraeter in ("local_hour(", "precip_1h_mm", "gust_kmh", "thunder_level",
                      "cloud_total_pct", "wortstufe("):
        assert verraeter not in quelle.split("def format_location_summary")[0] \
            .split("def format_weather_summary")[1], (
            f"Kurzfassung baut noch selbst aus Messwerten: {verraeter}")


if __name__ == "__main__":
    GOLDEN.write_text(json.dumps(baue_saetze(), ensure_ascii=False, indent=1, sort_keys=True)
                      + "\n", encoding="utf-8")
    print(GOLDEN)
