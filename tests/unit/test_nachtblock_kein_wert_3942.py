"""Bug #3942: Im 2-Stunden-Block "Nacht am Ziel" der Trip-Mail verdeckte eine
Schneefallgrenze von 0 (= "kein Wert", NULL_KEIN_WERT, ADR-0127) den echten
Wert der anderen Stunde: Stunden [0, 1500] ergaben "–" statt 1500.
Die Nullgradgrenze 0 bleibt ein echter Wert.

Pruefung an der fertig gerenderten Mail (PreviewService._render_email),
kein Netz, kein Mock.
"""
from __future__ import annotations

import dataclasses
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.models import NormalizedTimeseries
from services.preview_service import PreviewService
from tests.unit.test_preview_night_block import _dp, _last_segment, _meta, _trip


def _night(snow: dict[int, int], freeze: dict[int, int]) -> NormalizedTimeseries:
    """Nachtstunden 15..23 (20.7.) und 0..6 (21.7.); Werte je Stunde des 21.7."""
    hours = [datetime(2026, 7, 20, h, tzinfo=timezone.utc) for h in range(15, 24)]
    hours += [datetime(2026, 7, 21, h, tzinfo=timezone.utc) for h in range(0, 7)]
    data = []
    for dt in hours:
        dp = _dp(dt)
        if dt.day == 21:
            dp = dataclasses.replace(
                dp, snowfall_limit_m=snow.get(dt.hour, 0),
                freezing_level_m=freeze.get(dt.hour, 0))
        data.append(dp)
    return NormalizedTimeseries(meta=_meta(), data=data)


def _trip_mit_grenzen():
    trip = _trip(show_night_block=True)
    dc = trip.display_config
    metrics = [dataclasses.replace(m, enabled=True)
               if m.metric_id in ("snowfall_limit", "freezing_level") else m
               for m in dc.metrics]
    return dataclasses.replace(trip, display_config=dataclasses.replace(dc, metrics=metrics))


def _nacht_text(snow, freeze) -> str:
    report = PreviewService()._render_email(
        scheduler=None, segment_weather=[_last_segment()], trip=_trip_mit_grenzen(),
        report_type="evening", stage_name="Etappe 1", stage_stats=None,
        trip_tz=ZoneInfo("UTC"), stability_result=None,
        night_weather=_night(snow, freeze),
    )
    text = report.email_plain
    assert "Nacht am Ziel" in text, text[:2000]
    return text[text.index("Nacht am Ziel"):]


def _zelle(text: str, stunde: str, spalte: str) -> str:
    """Wert der Spalte ``spalte`` in der Nachtzeile ``stunde`` (Klartext-Tabelle)."""
    lines = text.splitlines()
    kopf = next(l for l in lines if l.strip().startswith("Zeit"))
    namen = re.split(r"\s{2,}", kopf.strip())
    for line in lines:
        if re.match(rf"\s*{stunde}\s", line):
            return dict(zip(namen, re.split(r"\s{2,}", line.strip())))[spalte]
    raise AssertionError(f"Keine Zeile {stunde} im Nachtblock:\n{text[:1500]}")


def test_schneefallgrenze_0_verdeckt_echten_wert_nicht():
    text = _nacht_text(snow={0: 0, 1: 1500}, freeze={0: 0, 1: 1500})
    assert _zelle(text, "00", "SnowL") == "1500", text[:1500]


def test_nullgradgrenze_0_bleibt_echter_wert():
    text = _nacht_text(snow={0: 0, 1: 1500}, freeze={0: 0, 1: 1500})
    assert _zelle(text, "00", "0°Line") == "0", text[:1500]


def test_lauter_schneefallgrenze_0_zeigt_kein_wert():
    text = _nacht_text(snow={}, freeze={0: 1500, 1: 1500})
    assert _zelle(text, "00", "SnowL") == "–", text[:1500]
