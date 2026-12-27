"""#4091: Konfig-Matrix der Trip-Zeilenbildung (Stundenzeilen + Nachtblöcke).

SPEC: docs/specs/fast/zeilenbildung-katalog-4091.md, Test Plan / AC-6.

Gemeinsamer Helfer fuer den Vorher-Schnappschuss
``tests/fixtures/zeilenbildung_4091_vorher.json`` und den Gleichheitstest
``tests/tdd/test_4091_zeilenbildung_gleich_vorher.py``. Echte Renderer
(``TripReportFormatter.format_email``: Trip-Mail HTML + Text, Telegram-Blasen,
Trip-SMS), feste ``ForecastDataPoint``-Reihen, keine Uhr, kein Netz, kein Mock.

Aufnahme (nur am UNVERAENDERTEN Stand vor dem Umbau, einmalig)::

    uv run python -m tests.tdd._zeilenbildung_4091_matrix --schreibe
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from app.models import (  # noqa: E402
    ForecastDataPoint, ForecastMeta, GPXPoint, MetricConfig, NormalizedTimeseries,
    PrecipType, Provider, SegmentWeatherData, ThunderLevel, TripSegment,
    UnifiedWeatherDisplayConfig,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "zeilenbildung_4091_vorher.json"
#: Feste Wanduhr (Erzeugungszeit im Mail-Kopf, Sendezeit-Label).
GESTELLTE_UHR = "2026-08-20T05:00:00+00:00"
_TZ = ZoneInfo("Europe/Vienna")
_TAG = datetime(2026, 8, 20, tzinfo=timezone.utc)
SPRACHEN = ("de", "en")

#: Basis jeder Konfiguration ausser der Temperatur-Gruppe: Niederschlag als
#: neutrale Spalte, damit jede Tabelle (Tag + Nacht) eine Metrikspalte hat.
_BASIS = (("precipitation", None),)

#: Name -> aktive Groessen (Kennung, format_mode; None = Katalog-Vorgabe).
KONFIGURATIONEN: dict[str, tuple[tuple[str, object], ...]] = {
    # AC-4: vier Wind-Konfigurationen.
    "wind_und_richtung_scale": _BASIS + (("wind", None), ("wind_direction", "scale")),
    "windrichtung_raw": _BASIS + (("wind", None), ("wind_direction", "raw")),
    "wind_aus_richtung_scale": _BASIS + (("wind_direction", "scale"),),
    "windrichtung_aus": _BASIS + (("wind", None),),
    # AC-3: Gewitter und Niederschlagsart an/aus.
    "gewitter_und_art": _BASIS + (("thunder", None), ("precip_type", None)),
    "nur_gewitter": _BASIS + (("thunder", None),),
    "nur_art": _BASIS + (("precip_type", None),),
    "gewitter_und_art_aus": _BASIS,
    # AC-5: Temperaturgroessen einzeln an.
    "nur_temperatur": (("temperature", None),),
    "nur_nullgradgrenze": (("freezing_level", None),),
    "nur_gefuehlt": (("wind_chill", None),),
    "nur_schneefallgrenze": (("snowfall_limit", None),),
    # Gesamtfall: alles zugleich (Windrichtung in der Windspalte).
    "alles": (("temperature", None), ("wind_chill", None), ("wind", None),
              ("wind_direction", "scale"), ("precipitation", None),
              ("thunder", None), ("precip_type", None),
              ("freezing_level", None), ("snowfall_limit", None)),
}

_GEWITTER = (ThunderLevel.NONE, ThunderLevel.HIGH, ThunderLevel.MED, ThunderLevel.NONE,
             ThunderLevel.LOW, ThunderLevel.NONE)
# #4091 F001: Dreierfolge, damit 2h-Nachtbloecke "Maximum" (alphabetisch, str-Enum)
# und "letzter Wert" unterscheiden (z. B. SNOW dann RAIN, RAIN dann MIXED).
_ART = (PrecipType.SNOW, PrecipType.RAIN, PrecipType.MIXED)


def _punkt(ts: datetime, i: int) -> ForecastDataPoint:
    """Ein Stundenpunkt mit wechselnden, aus dem Index ``i`` festgelegten Werten."""
    return ForecastDataPoint(
        ts=ts,
        t2m_c=12.0 - (i % 5) * 1.5,
        wind10m_kmh=10.0 + (i % 4) * 6.0,
        wind_direction_deg=(40 + i * 37) % 360,
        gust_kmh=25.0 + (i % 3) * 9.0,
        precip_1h_mm=round(0.2 * (i % 4), 1),
        pop_pct=20 + (i % 5) * 10,
        cloud_total_pct=30 + (i % 3) * 25,
        humidity_pct=60,
        thunder_level=_GEWITTER[i % len(_GEWITTER)],
        precip_type=_ART[i % len(_ART)],
        freezing_level_m=2800 - (i % 4) * 150,
        snowfall_limit_m=2500 - (i % 3) * 200,
        wind_chill_c=9.0 - (i % 5) * 2.0,
        is_day=1 if 5 <= ts.hour <= 18 else 0,
        wmo_code=(3, 61, 95, 2)[i % 4],
    )


def _meta() -> ForecastMeta:
    return ForecastMeta(provider=Provider.OPENMETEO, model="icon_d2",
                        run=_TAG, grid_res_km=2.0, interp="nearest")


def segment() -> SegmentWeatherData:
    """Eine Etappe 06-14 UTC (08-16 Ortszeit) mit Stundenpunkten 04-15 UTC."""
    from services.weather_metrics import WeatherMetricsService

    punkte = [_punkt(_TAG + timedelta(hours=h), h) for h in range(4, 16)]
    reihe = NormalizedTimeseries(meta=_meta(), data=punkte)
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=47.27, lon=11.39, elevation_m=1000.0),
        end_point=GPXPoint(lat=47.30, lon=11.45, elevation_m=1800.0),
        start_time=_TAG + timedelta(hours=6), end_time=_TAG + timedelta(hours=14),
        duration_hours=8.0, distance_km=14.0, ascent_m=900.0, descent_m=100.0,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=reihe,
        aggregated=WeatherMetricsService().compute_basis_metrics(reihe, tz=None),
        fetched_at=_TAG, provider="openmeteo",
    )


def nacht() -> NormalizedTimeseries:
    """Nachtpunkte von der Ankunft (16 Ortszeit) bis Folgetag 06 Ortszeit."""
    punkte = [_punkt(_TAG + timedelta(hours=h), h) for h in range(14, 29)]
    return NormalizedTimeseries(meta=_meta(), data=punkte)


def display_config(name: str) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="zeilenbildung-4091",
        metrics=[MetricConfig(metric_id=mid, enabled=True, format_mode=fm)
                 for mid, fm in KONFIGURATIONEN[name]],
    )


def render(name: str, lang: str) -> dict[str, str]:
    """Trip-Mail HTML + Text, Telegram-Blasen, Trip-SMS ueber den echten Formatierer."""
    from output.renderers.trip_report import TripReportFormatter

    bericht = TripReportFormatter().format_email(
        [segment()], "Zeilen-Trip", "evening", display_config=display_config(name),
        night_weather=nacht(), tz=_TZ, stage_name="Etappe 4091", lang=lang,
    )
    return {
        "mail_html": bericht.email_html,
        "mail_text": bericht.email_plain,
        "telegram": "\n---\n".join(bericht.telegram_bubbles),
        "sms": bericht.sms_text or "",
    }


def alle() -> dict[str, dict[str, str]]:
    """Gesamte Matrix unter der gestellten Uhr: ``"<name>.<lang>" -> Kanaele``."""
    import pydantic.v1.types  # noqa: F401  (vor dem Einfrieren laden)
    from freezegun import freeze_time

    with freeze_time(GESTELLTE_UHR):
        return {f"{name}.{lang}": render(name, lang)
                for name in KONFIGURATIONEN for lang in SPRACHEN}


_TABELLE = re.compile(r"<table\b.*?</table>", re.S)
_STIL = re.compile(r'\s(?:style|class)="[^"]*"')


def schnappschuss(ausgabe: dict[str, str]) -> dict[str, str]:
    """Ablageform eines Falls: Text, Telegram, SMS im Wortlaut; die Mail-HTML
    (rund 95 KB je Fall, ueberwiegend gleiches Geruest) als SHA-256 ueber den
    vollen Wortlaut (Gleichheit des Hashes = Zeichengleichheit) plus ihre
    Tabellen ohne Stil-/Klassen-Attribute, damit eine Abweichung lesbar bleibt."""
    html = ausgabe["mail_html"]
    return {
        "mail_html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "mail_html_tabellen": _STIL.sub("", "\n".join(_TABELLE.findall(html))),
        "mail_text": ausgabe["mail_text"],
        "telegram": ausgabe["telegram"],
        "sms": ausgabe["sms"],
    }


def main(argv: list[str]) -> int:
    if "--schreibe" not in argv:
        print("Aufruf: python -m tests.tdd._zeilenbildung_4091_matrix --schreibe")
        return 2
    abzug = {fall: schnappschuss(aus) for fall, aus in alle().items()}
    FIXTURE.write_text(json.dumps(abzug, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                       encoding="utf-8")
    print(f"geschrieben: {FIXTURE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
