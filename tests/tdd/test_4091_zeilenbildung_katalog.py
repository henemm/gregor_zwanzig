"""#4091: Zeilenbildung der Trip-Mail fragt den Katalog (AC-1 bis AC-5).

SPEC: docs/specs/fast/zeilenbildung-katalog-4091.md

* AC-1: keine ID_VERZWEIGUNG/ID_SAMMLUNG mehr in den genannten Funktionen
  (Fundstellen ueber den echten Scanner der Ratsche).
* AC-2: drei neue Katalogfelder, gesetzt genau an den genannten Groessen.
* AC-3: Nacht-Aggregat aus ``metric_format.nacht_wert`` -- die Regel wirkt
  aus dem Katalogfeld, nicht aus der Kennung.
* AC-4: Windrichtung wandert nur bei Wind + Windrichtung ``scale`` in die
  Windspalte (``metric_format.in_fremder_spalte``).
* AC-5: Hinweis "Minimum im 2h-Block" aus ``metric_format.nacht_hinweis_minimum``.

Kern-Schicht: echte Katalog-Definitionen, echte Zeilenbildung, kein Mock.
"""
from __future__ import annotations

import ast
import dataclasses
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.metric_catalog import _METRICS, get_metric
from app.models import (
    ForecastDataPoint, MetricConfig, PrecipType, ThunderLevel, UnifiedWeatherDisplayConfig,
)
from tests.helpers.katalog_verarbeitung_scan import (
    ID_SAMMLUNG, ID_VERZWEIGUNG, REPO_ROOT, scanne_python,
)

_UTC = ZoneInfo("UTC")
_T0 = datetime(2026, 8, 20, 22, 0, tzinfo=timezone.utc)


def _dc(*eintraege: tuple[str, object]) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="t4091",
        metrics=[MetricConfig(metric_id=mid, enabled=True, format_mode=fm) for mid, fm in eintraege],
    )


# ---------------------------------------------------------------------------
# AC-1: Fundstellen
# ---------------------------------------------------------------------------

_DATEIEN = {
    "src/output/renderers/email/helpers.py": ("should_merge_wind_dir", "dp_to_row",
                                              "aggregate_night_block"),
    "src/output/renderers/trip_report.py": ("_dp_to_row", "_aggregate_night_block"),
}


def _funktionsbereiche(pfad: str, namen: tuple[str, ...]) -> dict[str, range]:
    baum = ast.parse((REPO_ROOT / pfad).read_text(encoding="utf-8"))
    return {k.name: range(k.lineno, k.end_lineno + 1) for k in ast.walk(baum)
            if isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef)) and k.name in namen}


def _funde(pfad: str):
    return [f for f in scanne_python([REPO_ROOT / pfad], REPO_ROOT)
            if f.art in (ID_VERZWEIGUNG, ID_SAMMLUNG)]


@pytest.mark.parametrize("pfad", sorted(_DATEIEN))
def test_ac1_zeilenbildung_ohne_kennungs_verzweigung(pfad):
    bereiche = _funktionsbereiche(pfad, _DATEIEN[pfad])
    assert sorted(bereiche) == sorted(_DATEIEN[pfad]), bereiche
    treffer = [str(f) for f in _funde(pfad)
               if any(f.zeile in b for b in bereiche.values())]
    assert not treffer, "Kennungs-Wissen in der Zeilenbildung:\n" + "\n".join(treffer)


def test_ac1_trip_report_ganz_ohne_kennungs_fund():
    """Spec: ``trip_report.py`` danach ohne Eintrag (auch der SMS-Spec-Block)."""
    treffer = [str(f) for f in _funde("src/output/renderers/trip_report.py")]
    assert not treffer, "\n".join(treffer)


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall,hinweis", [
    ("nur_gefuehlt", True), ("nur_temperatur", False), ("nur_nullgradgrenze", False),
])
def test_ac1_nacht_hinweis_folgt_dem_katalogfeld(fall, hinweis, lang, monkeypatch):
    """Katalogfeld getauscht: der Hinweis haengt am Feld, nicht an der Kennung."""
    import pydantic.v1.types  # noqa: F401
    from freezegun import freeze_time

    import app.metric_catalog as katalog
    from i18n import t
    from tests.tdd._zeilenbildung_4091_matrix import GESTELLTE_UHR, render

    for mid, wert in (("temperature", False), ("freezing_level", False), ("wind_chill", True)):
        monkeypatch.setitem(katalog._METRICS_BY_ID, mid,
                            dataclasses.replace(katalog._METRICS_BY_ID[mid], nacht_hinweis_minimum=wert))
    with freeze_time(GESTELLTE_UHR):
        aus = render(fall, lang)
    text = t("mail.nacht.hinweis_minimum", lang)
    assert (text in aus["mail_html"]) is hinweis
    assert (text in aus["mail_text"]) is hinweis


# ---------------------------------------------------------------------------
# AC-2: Katalogfelder
# ---------------------------------------------------------------------------

def test_ac2_neue_katalogfelder_genau_an_den_genannten_groessen():
    ist = {m.id: (m.nacht_aggregation, m.nacht_hinweis_minimum, m.in_spalte_von)
           for m in _METRICS}
    soll = {mid: ("", False, "") for mid in ist}
    soll["thunder"] = ("stufe_max", False, "")
    soll["precip_type"] = ("letzter", False, "")
    soll["temperature"] = ("", True, "")
    soll["freezing_level"] = ("", True, "")
    soll["wind_direction"] = ("", False, "wind")
    assert ist == soll


# ---------------------------------------------------------------------------
# AC-3: Nacht-Aggregat
# ---------------------------------------------------------------------------

def _block(arten=(PrecipType.RAIN, PrecipType.SNOW, None)) -> list[ForecastDataPoint]:
    """Gewitter keine/hoch/mittel, Niederschlagsart in ``arten``, 5/3 °C, 0,4 + 0,6 mm."""
    werte = ((ThunderLevel.NONE, 5.0, 0.4), (ThunderLevel.HIGH, 3.0, 0.6), (ThunderLevel.MED, None, None))
    return [ForecastDataPoint(ts=_T0 + timedelta(minutes=40 * i), thunder_level=g, t2m_c=t,
                              precip_1h_mm=p, precip_type=a)
            for i, ((g, t, p), a) in enumerate(zip(werte, arten))]


_NACHT_DC = _dc(("thunder", None), ("precip_type", None), ("temperature", None),
                ("precipitation", None))


def _nacht_zeilen(dps):
    from output.renderers.email.helpers import aggregate_night_block
    from output.renderers.trip_report import TripReportFormatter

    return {"helpers": aggregate_night_block(dps, _NACHT_DC, 2, tz=_UTC),
            "trip_report": TripReportFormatter()._aggregate_night_block(dps, _NACHT_DC, 2)}


@pytest.mark.parametrize("arten,letzte", [
    ((PrecipType.RAIN, PrecipType.SNOW, None), PrecipType.SNOW),
    ((PrecipType.SNOW, PrecipType.RAIN, None), PrecipType.RAIN),
])
def test_ac3_nachtblock_wie_vorher(arten, letzte):
    for quelle, zeile in _nacht_zeilen(_block(arten)).items():
        assert zeile[get_metric("thunder").col_key] == ThunderLevel.HIGH, quelle
        assert zeile[get_metric("precip_type").col_key] == letzte, quelle
        assert zeile[get_metric("temperature").col_key] == 3.0, quelle
        assert zeile[get_metric("precipitation").col_key] == pytest.approx(1.0), quelle


def test_ac3_nacht_wert_regelfall():
    from output.metric_format import nacht_wert

    assert nacht_wert(get_metric("temperature"), [5.0, 3.0, 4.0]) == 3.0   # mehrere inkl. min
    assert nacht_wert(get_metric("gust"), [30.0, 50.0, 40.0]) == 50.0      # max
    assert nacht_wert(get_metric("precipitation"), [0.4, 0.6]) == pytest.approx(1.0)  # sum
    assert nacht_wert(get_metric("humidity"), [60, 80]) == 70             # avg
    assert nacht_wert(get_metric("thunder"),
                      [ThunderLevel.NONE, ThunderLevel.HIGH, ThunderLevel.MED]) == ThunderLevel.HIGH
    assert nacht_wert(get_metric("precip_type"),
                      [PrecipType.SNOW, PrecipType.RAIN]) == PrecipType.RAIN


@pytest.mark.parametrize("aggs", [("max", "min"), ("avg", "min")])
def test_ac3_mehrere_aggregationen_mit_min_liefern_das_minimum(aggs):
    """Regelfall-Zweig "mehrere Aggregationen inkl. min -> min" auch dann, wenn
    ``min`` NICHT an erster Stelle steht (im Katalog steht es heute immer vorn)."""
    from output.metric_format import nacht_wert

    definition = dataclasses.replace(get_metric("gust"), default_aggregations=aggs)
    assert nacht_wert(definition, [30.0, 10.0, 50.0]) == 10.0


def test_ac3_regel_wirkt_aus_dem_feld_nicht_aus_der_kennung():
    """Eine Groesse mit ``max`` im Katalog liefert mit ``nacht_aggregation="letzter"``
    den letzten Wert; mit ``"stufe_max"`` die hoechste Stufe."""
    from output.metric_format import nacht_wert

    boeen = get_metric("gust")
    assert boeen.default_aggregations == ("max",)
    assert nacht_wert(dataclasses.replace(boeen, nacht_aggregation="letzter"), [30.0, 50.0, 40.0]) == 40.0
    stufen = [ThunderLevel.NONE, ThunderLevel.HIGH, ThunderLevel.MED]
    assert nacht_wert(dataclasses.replace(boeen, nacht_aggregation="stufe_max"), stufen) == ThunderLevel.HIGH
    gewitter = get_metric("thunder")
    assert nacht_wert(dataclasses.replace(gewitter, nacht_aggregation=""), stufen) != ThunderLevel.HIGH


# ---------------------------------------------------------------------------
# AC-4: Windrichtung in der Windspalte
# ---------------------------------------------------------------------------

_WIND_FAELLE = {
    "wind_und_richtung_scale": (_dc(("wind", None), ("wind_direction", "scale")), True),
    "richtung_katalog_vorgabe": (_dc(("wind", None), ("wind_direction", None)), True),
    "windrichtung_raw": (_dc(("wind", None), ("wind_direction", "raw")), False),
    "wind_aus": (_dc(("wind_direction", "scale")), False),
    "windrichtung_aus": (_dc(("wind", None)), False),
}


@pytest.mark.parametrize("fall", sorted(_WIND_FAELLE))
def test_ac4_windrichtung_nur_bei_wind_und_scale_in_der_windspalte(fall):
    from output.metric_format import in_fremder_spalte
    from output.renderers.email.helpers import aggregate_night_block, dp_to_row, should_merge_wind_dir
    from output.renderers.trip_report import TripReportFormatter

    dc, verschmolzen = _WIND_FAELLE[fall]
    assert in_fremder_spalte(dc) == (frozenset({"wind_direction"}) if verschmolzen else frozenset())
    assert should_merge_wind_dir(dc) is verschmolzen
    dp = ForecastDataPoint(ts=_T0, wind10m_kmh=20.0, wind_direction_deg=270)
    fmt = TripReportFormatter()
    zeilen = [dp_to_row(dp, dc, tz=_UTC), fmt._dp_to_row(dp, dc),
              aggregate_night_block([dp], dc, 2, tz=_UTC), fmt._aggregate_night_block([dp], dc)]
    richtung_aktiv = any(m.metric_id == "wind_direction" for m in dc.metrics)
    for zeile in zeilen:
        assert ("_wind_dir_deg" in zeile) is verschmolzen, (fall, zeile)
        assert ("wind_dir" in zeile) is (richtung_aktiv and not verschmolzen), (fall, zeile)


# ---------------------------------------------------------------------------
# AC-5: Hinweis "Minimum im 2h-Block"
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("metric_id,hinweis", [
    ("temperature", True), ("freezing_level", True),
    ("wind_chill", False), ("snowfall_limit", False), ("precipitation", False),
])
def test_ac5_hinweis_aus_dem_katalog(metric_id, hinweis):
    from output.metric_format import nacht_hinweis_minimum

    assert nacht_hinweis_minimum(_dc((metric_id, None))) is hinweis
    aus = UnifiedWeatherDisplayConfig(metrics=[MetricConfig(metric_id=metric_id, enabled=False)])
    assert nacht_hinweis_minimum(aus) is False


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall,hinweis", [
    ("nur_temperatur", True), ("nur_nullgradgrenze", True),
    ("nur_gefuehlt", False), ("nur_schneefallgrenze", False),
])
def test_ac5_hinweis_in_html_und_text(fall, hinweis, lang):
    import pydantic.v1.types  # noqa: F401
    from freezegun import freeze_time

    from i18n import t
    from tests.tdd._zeilenbildung_4091_matrix import GESTELLTE_UHR, render

    with freeze_time(GESTELLTE_UHR):
        aus = render(fall, lang)
    text = t("mail.nacht.hinweis_minimum", lang)
    assert (text in aus["mail_html"]) is hinweis
    assert (text in aus["mail_text"]) is hinweis
