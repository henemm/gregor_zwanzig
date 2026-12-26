"""TDD RED -- #3902: fehlende Daten sind "ohne Wert", nie 0; Nullgradgrenze = Tiefstwert.

SPEC: docs/specs/fast/orte_nullwerte.md (AC-1 bis AC-5)

Kern-Schicht, deterministisch, ohne Netz, KEIN Mock()/patch()/MagicMock:

* Orte-Bericht ueber die ECHTE ``ComparisonEngine.run`` -> ``fetch_forecast_for_location``;
  einzige Naht ist die Netzgrenze ``_fetch_compare_series`` (per Attribut-Rebind durch
  eine echte Funktion ersetzt, die eine Open-Meteo-artige ``NormalizedTimeseries``
  liefert). Danach die echten Versand-Einstiege ``compare_kanaltexte_rendern``
  (SMS + Telegram), ``compare_premium_sms_rendern`` und ``compare_email_rendern``.
* Trip-Bericht ueber den echten Einstieg ``TripReportFormatter.format_email``
  (E-Mail, Telegram, SMS) und die Etappen-Aggregation ``aggregate_stage``.

Erfundene Orts- und Tourennamen ("Testalm", "Testtour").
"""
from __future__ import annotations

import dataclasses
import re
from datetime import timedelta

import pytest
from freezegun import freeze_time

from app.models import (
    ForecastDataPoint, ForecastMeta, MetricConfig, NormalizedTimeseries, PrecipType,
    Provider, UnifiedWeatherDisplayConfig,
)
from app.user import SavedLocation
from services.weather_metrics import WeatherMetricsService, aggregate_stage, summarize_points
from tests.tdd import _3712_trip_fixture as F
from tests.tdd import _3869_orte_telegram_helfer as H

NUTZER = "testnutzer-3902"

#: AC-4: Stundenwerte der Nullgradgrenze 2100..2700 m, Mittel genau 2401 m.
NULLGRAD = [2100, 2200, 2300, 2400, 2500, 2600, 2700, 2408]
assert sum(NULLGRAD) / len(NULLGRAD) == 2401


# ---------------------------------------------------------------------------
# Orte-Bericht: echte Engine mit Open-Meteo-artiger Reihe
# ---------------------------------------------------------------------------


def _om_punkte(**fest) -> list[ForecastDataPoint]:
    """Zieltag (0-23 Uhr Ortszeit) + Ausblick, so wie Open-Meteo sie liefert: keine
    Neuschneefelder (``openmeteo.py`` setzt beide auf None). ``fest`` ueberschreibt
    Felder an jedem Punkt."""
    punkte = H.stunden(0, 23) + H.ausblick()
    basis = {"snow_new_24h_cm": None, "snow_new_acc_cm": None}
    return [dataclasses.replace(p, **{**basis, **fest}) for p in punkte]


def _totalausfall() -> list[ForecastDataPoint]:
    """AC-1: weder Direktstrahlung noch Bewoelkung an irgendeiner Stunde."""
    return _om_punkte(dni_wm2=None, cloud_total_pct=None)


def _orte_lauf(punkte: list[ForecastDataPoint]):
    """Echter ``ComparisonEngine.run`` fuer einen Ort; Netzgrenze durch echte Funktion
    ersetzt (kein Mock). Liefert das ``ComparisonResult``."""
    import services.comparison_engine as ce

    ort = SavedLocation(id="ort-3902", name="Testalm", lat=47.2, lon=11.4,
                        elevation_m=600, timezone="Europe/Vienna")
    original = ce._fetch_compare_series

    def aufgezeichnet(loc, hours, user_id):  # echte Funktion an der Netzgrenze
        meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_d2", grid_res_km=2.0)
        return NormalizedTimeseries(meta=meta, data=list(punkte)), None, None

    ce._fetch_compare_series = aufgezeichnet
    try:
        with freeze_time(H.JETZT):
            result = ce.ComparisonEngine.run(
                locations=[ort], time_window=(0, 23), target_date=H.ZIELTAG,
                official_alerts_enabled=False, user_id=NUTZER,
            )
    finally:
        ce._fetch_compare_series = original
    assert result.locations and result.locations[0].error is None, result.locations
    return result


def _orte_kanaele(result, zeilen: list[str]) -> dict[str, str]:
    """Alle vier Kanaele des Orte-Berichts ueber die echten Versand-Einstiege."""
    from services.compare_briefing_aufbau import (
        compare_email_rendern, compare_kanaltexte_rendern, compare_premium_sms_rendern,
    )

    roh = H.abo(zeilen)
    with freeze_time(H.JETZT):
        kontext = H._kontext(roh, result, None)
        sms, telegram = compare_kanaltexte_rendern(kontext)
        premium = compare_premium_sms_rendern(kontext, sms)
        html_, text = compare_email_rendern(H._kontext(roh, result, None))
    return {"sms": sms, "premium": premium, "telegram": "\n".join(telegram),
            "mail_html": html_, "mail_text": text}


def _sichtbar(dokument: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", dokument))


#: "0.0 h" / "0.0h" / "0,0 h" als Sonnenwert.
NULL_SONNE = re.compile(r"(?<![\d.,])0[.,]0\s?h\b")


# ---------------------------------------------------------------------------
# AC-1: Totalausfall -> Sonne "ohne Wert" in allen Kanaelen
# ---------------------------------------------------------------------------


def test_ac1_sonnenstunden_none_bei_leerer_liste():
    assert WeatherMetricsService.calculate_sunny_hours([]) is None


def test_ac1_sonnenstunden_none_ohne_jede_grundlage():
    punkte = _totalausfall()
    assert WeatherMetricsService.calculate_sunny_hours(punkte) is None


def test_ac1_orte_engine_sonne_ohne_wert():
    lr = _orte_lauf(_totalausfall()).locations[0]
    assert lr.sunny_hours is None, f"Totalausfall ergibt Sonne {lr.sunny_hours!r} statt ohne Wert"


def test_ac1_orte_mail_ohne_null_sonne():
    kanaele = _orte_kanaele(_orte_lauf(_totalausfall()), ["sunshine", "temperature"])
    sichtbar = _sichtbar(kanaele["mail_html"])
    treffer = [sichtbar[max(0, m.start() - 40):m.end() + 20] for m in NULL_SONNE.finditer(sichtbar)]
    assert not treffer, f"E-Mail (HTML) zeigt Sonne 0.0 h ohne Datengrundlage: {treffer}"
    assert not NULL_SONNE.search(kanaele["mail_text"]), kanaele["mail_text"][:600]


def test_ac1_orte_telegram_ohne_null_sonne():
    kanaele = _orte_kanaele(_orte_lauf(_totalausfall()), ["sunshine", "temperature"])
    sonnen_zeilen = [z for z in kanaele["telegram"].splitlines() if "Sonne" in z]
    assert sonnen_zeilen, "Vorbedingung: Sonne ist im Telegram gewaehlt"
    falsch = [z for z in sonnen_zeilen if re.search(r"(?<![\d.])0[.,]0(?![\d])", z)]
    assert not falsch, f"Telegram zeigt Sonne 0.0 ohne Datengrundlage: {falsch}"


@pytest.mark.parametrize("kanal", ["sms", "premium"])
def test_ac1_orte_sms_ohne_null_sonne(kanal):
    kanaele = _orte_kanaele(_orte_lauf(_totalausfall()), ["sunshine", "temperature"])
    text = kanaele[kanal]
    assert not re.search(r"\bSU0(?![.,]?[1-9])", text), (
        f"{kanal}: Sonnen-Token mit 0 ohne Datengrundlage: {text!r}")


# ---------------------------------------------------------------------------
# AC-2: Grundlage vorhanden -> Rechnung wie heute (Regressionsschutz)
# ---------------------------------------------------------------------------


def _p(h: int, **felder) -> ForecastDataPoint:
    return H.punkt(H.ZIELTAG, h, **{"dni_wm2": None, "cloud_total_pct": None, **felder})


def test_ac2_dni_pfad_unveraendert():
    # 200 W/m2 -> 1.0, 120 W/m2 -> 0.5 (Band 60..180), 30 -> 0.0, eine Stunde ohne DNI -> 0.0
    punkte = [_p(10, dni_wm2=200.0), _p(11, dni_wm2=120.0), _p(12, dni_wm2=30.0),
              _p(13, cloud_total_pct=0)]
    assert WeatherMetricsService.calculate_sunny_hours(punkte) == 1.5


def test_ac2_bewoelkungs_pfad_unveraendert():
    punkte = [_p(10, cloud_total_pct=0), _p(11, cloud_total_pct=50), _p(12)]
    assert WeatherMetricsService.calculate_sunny_hours(punkte) == 1.5


def test_ac2_dauernebel_bleibt_null():
    punkte = [_p(h, cloud_total_pct=100) for h in range(8, 18)]
    assert WeatherMetricsService.calculate_sunny_hours(punkte) == 0.0


def test_ac2_orte_engine_mit_grundlage_echter_wert():
    lr = _orte_lauf(_om_punkte(dni_wm2=None)).locations[0]
    # H.punkt: Bewoelkung 20+3h % je Stunde -> echter Wert > 0
    assert lr.sunny_hours is not None and lr.sunny_hours > 0


# ---------------------------------------------------------------------------
# AC-3: Neuschnee ohne Quelle -> ohne Wert, mit Quelle -> unveraendert
# ---------------------------------------------------------------------------


def _schneefall_ohne_neuschnee() -> list[ForecastDataPoint]:
    """Open-Meteo-artig: 22,5 mm Schneefall am Zieltag, aber kein Neuschneefeld."""
    punkte = _om_punkte()
    tag = [p for p in punkte if p.ts.date() == H.ZIELTAG][:15]
    nass = {id(p) for p in tag}
    return [dataclasses.replace(p, precip_1h_mm=1.5, precip_type=PrecipType.SNOW)
            if id(p) in nass else dataclasses.replace(p, precip_1h_mm=0.0) for p in punkte]


def test_ac3_vorbedingung_22_5_mm_schneefall():
    punkte = _schneefall_ohne_neuschnee()
    assert round(sum(p.precip_1h_mm for p in punkte), 1) == 22.5
    assert all(p.snow_new_acc_cm is None for p in punkte)


def test_ac3_orte_engine_neuschnee_ohne_wert():
    lr = _orte_lauf(_schneefall_ohne_neuschnee()).locations[0]
    assert lr.snow_new_cm is None, f"Neuschnee {lr.snow_new_cm!r} ohne Datengrundlage"


def test_ac3_fetch_forecast_neuschnee_ohne_wert():
    """Rohergebnis der Datenschicht (``fetch_forecast_for_location``)."""
    import services.comparison_engine as ce

    punkte = _schneefall_ohne_neuschnee()
    original = ce._fetch_compare_series

    def aufgezeichnet(loc, hours, user_id):
        meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_d2", grid_res_km=2.0)
        return NormalizedTimeseries(meta=meta, data=punkte), None, None

    ce._fetch_compare_series = aufgezeichnet
    try:
        roh = ce.fetch_forecast_for_location(
            SavedLocation(id="ort-3902", name="Testalm", lat=47.2, lon=11.4, elevation_m=600),
            user_id=NUTZER)
    finally:
        ce._fetch_compare_series = original
    assert roh.get("snow_new_cm") is None, f"snow_new_cm={roh.get('snow_new_cm')!r}"


def test_ac3_orte_kanaele_ohne_null_neuschnee():
    kanaele = _orte_kanaele(_orte_lauf(_schneefall_ohne_neuschnee()), ["fresh_snow", "temperature"])
    tg_zeilen = [z for z in kanaele["telegram"].splitlines() if "Neuschnee" in z and "<pre>" not in z]
    falsch_tg = [z for z in tg_zeilen if re.search(r"Neuschnee\s+0\s?cm", z)]
    assert not falsch_tg, f"Telegram zeigt Neuschnee 0 cm ohne Quelle: {falsch_tg}"
    assert not re.search(r"Neuschnee\s+0\s?cm", _sichtbar(kanaele["mail_html"])), "E-Mail: Neuschnee 0 cm"
    for kanal in ("sms", "premium"):
        assert not re.search(r"\bNS24\+0(?![.,]?[1-9])", kanaele[kanal]), (
            f"{kanal}: Neuschnee-Token 0 ohne Quelle: {kanaele[kanal]!r}")


def test_ac3_echter_neuschnee_unveraendert():
    punkte = _om_punkte()
    tag = sorted((p for p in punkte if p.ts.date() == H.ZIELTAG), key=lambda p: p.ts)
    acc = {id(p): float(min(i, 6)) for i, p in enumerate(tag)}
    punkte = [dataclasses.replace(p, snow_new_acc_cm=acc.get(id(p))) for p in punkte]
    result = _orte_lauf(punkte)
    assert result.locations[0].snow_new_cm == 6.0
    kanaele = _orte_kanaele(result, ["fresh_snow", "temperature"])
    assert re.search(r"Neuschnee\s+6\s?cm", kanaele["telegram"]), kanaele["telegram"][:800]
    assert re.search(r"\bNS24\+6\b", kanaele["sms"]), kanaele["sms"]


# ---------------------------------------------------------------------------
# AC-4: Nullgradgrenze = Tiefstwert in Orte- und Trip-Pfad
# ---------------------------------------------------------------------------


def _ortstag(p: ForecastDataPoint):
    """Kalendertag zur Ortszeit (Fixture-Zone Europe/Vienna, Dezember = UTC+1)."""
    return (p.ts + timedelta(hours=1)).date()


def _nullgrad_punkte() -> list[ForecastDataPoint]:
    """Zieltag und jeder Ausblickstag: 2100..2700 m, Tagesmittel genau 2401 m."""
    punkte = _om_punkte()
    tage: dict = {}
    for p in sorted(punkte, key=lambda q: q.ts):
        tage.setdefault(_ortstag(p), []).append(p)
    neu = []
    for tagespunkte in tage.values():
        for i, p in enumerate(tagespunkte):
            neu.append(dataclasses.replace(p, freezing_level_m=NULLGRAD[i % len(NULLGRAD)]))
    return neu


def test_ac4_summarize_points_tiefstwert():
    punkte = [p for p in _nullgrad_punkte() if _ortstag(p) == H.ZIELTAG]
    assert sum(p.freezing_level_m for p in punkte) / len(punkte) == 2401
    assert summarize_points(punkte).freezing_level_m == 2100


def test_ac4_orte_ausblick_tiefstwert():
    result = _orte_lauf(_nullgrad_punkte())
    lr = result.locations[0]
    tage = [p for p in (lr.outlook_hourly_data or [])]
    assert tage, "Vorbedingung: Ausblickpunkte vorhanden"
    kanaele = _orte_kanaele(result, ["freezing_level", "temperature"])
    ausblick = [z for z in kanaele["telegram"].splitlines() if z.startswith("0°-Grenze")]
    assert ausblick, f"Vorbedingung: Ausblick-Zeile Nullgradgrenze: {kanaele['telegram'][-600:]}"
    werte = re.findall(r"\d{4}", ausblick[0])
    assert werte and all(w == "2100" for w in werte), f"Ausblick zeigt Mittel statt Tiefstwert: {ausblick[0]!r}"
    mail = _sichtbar(kanaele["mail_html"])
    assert "2401" not in mail and "2400 m" not in mail, "E-Mail zeigt Mittelwert der Nullgradgrenze"


def test_ac4_orte_tageswert_tiefstwert():
    kanaele = _orte_kanaele(_orte_lauf(_nullgrad_punkte()), ["freezing_level", "temperature"])
    assert re.search(r"Nullgradgrenze\s+2100\s?m", kanaele["telegram"]), kanaele["telegram"][:600]
    assert re.search(r"\bFZ2100\b", kanaele["sms"]), kanaele["sms"]


def _trip_segment(sid, km, stunden, werte_: list[int]):
    """Trip-Segment mit echter Level-1-Aggregation (compute_basis + compute_extended)."""
    s = F.segment("ruhig", sid, km, stunden)
    fenster = [d for d in s.timeseries.data if stunden[0] <= d.ts.astimezone(F.TZ).hour <= stunden[1]]
    data = [dataclasses.replace(d, freezing_level_m=werte_[i % len(werte_)]) for i, d in enumerate(fenster)]
    ts = dataclasses.replace(s.timeseries, data=data)
    svc = WeatherMetricsService()
    basis = svc.compute_basis_metrics(ts, tz=F.TZ)
    return dataclasses.replace(s, timeseries=ts, aggregated=svc.compute_extended_metrics(ts, basis))


def test_ac4_trip_segment_tiefstwert():
    seg = _trip_segment(1, (0.0, 6.2), (7, 14), NULLGRAD)
    assert seg.aggregated.freezing_level_m == 2100


def test_ac4_trip_etappe_tiefstwert():
    segmente = [
        _trip_segment(1, (0.0, 6.2), (7, 10), [2100, 2200, 2300, 2400]),
        _trip_segment(2, (6.2, 11.0), (11, 14), [2500, 2600, 2700, 2408]),
    ]
    assert segmente[0].aggregated.aggregation_config["freezing_level_m"] == "min"
    assert aggregate_stage(segmente).freezing_level_m == 2100


# ---------------------------------------------------------------------------
# AC-5: Trip-Bericht mit Luecken / ohne jede Grundlage
# ---------------------------------------------------------------------------


def _trip_dc(metriken=("temperature", "sunshine")) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="testtour-3902",
        metrics=[MetricConfig(metric_id=m, enabled=True, bucket="primary", order=i,
                              format_mode="raw", use_friendly_format=False)
                 for i, m in enumerate(metriken)],
        updated_at=F.START)


def _trip_report(ohne_grundlage, ersatz: dict | None = None):
    """Echter Trip-Bericht; Stunden mit ``ohne_grundlage(dp)`` tragen weder DNI noch
    Bewoelkung (bzw. ``ersatz``-Felder)."""
    from output.renderers.trip_report import TripReportFormatter

    leer = ersatz if ersatz is not None else {"dni_wm2": None, "cloud_total_pct": None}
    segs = []
    for sid, km, st in F.SEGMENTE:
        s = F.segment("ruhig", sid, km, st)
        data = [dataclasses.replace(d, **leer) if ohne_grundlage(d) else d for d in s.timeseries.data]
        segs.append(dataclasses.replace(s, timeseries=dataclasses.replace(s.timeseries, data=data)))
    return TripReportFormatter().format_email(
        segs, trip_name="Testtour", report_type="morning", display_config=_trip_dc(),
        tz=F.TZ, stage_name="E1")


def test_ac5_trip_ohne_jede_grundlage_kein_null_sonne():
    rep = _trip_report(lambda d: True)
    sonnen_zeilen = [z for b in rep.telegram_bubbles for z in b.splitlines() if "Sonnenstunden" in z]
    assert sonnen_zeilen, "Vorbedingung: Sonnenstunden im Trip-Telegram gewaehlt"
    falsch = [z for z in sonnen_zeilen if re.search(r"(?<![\d.])0[.,]0(?!\d)|trübe", z)]
    assert not falsch, f"Trip-Telegram zeigt Sonne 0 ohne Datengrundlage: {falsch}"
    assert not re.search(r"\bSU0(?![.,]?[1-9])", rep.sms_text or ""), f"Trip-SMS: {rep.sms_text!r}"
    assert not NULL_SONNE.search(_sichtbar(rep.email_html)), "Trip-Mail zeigt Sonne 0.0 h"
    assert not NULL_SONNE.search(rep.email_plain), "Trip-Mail (Text) zeigt Sonne 0.0 h"


def _luecke(d) -> bool:
    return d.ts.astimezone(F.TZ).hour in (9, 10, 13)


def test_ac5_trip_luecke_zaehlt_nicht_als_sonne():
    """Stunden ohne Grundlage zaehlen nicht als Sonne: dasselbe Ergebnis wie dieselben
    Stunden mit gemessenem DNI 0 (Grenzfall: keine Sonne) -- in jedem Kanal."""
    mit_luecke = _trip_report(_luecke)
    dni_null = _trip_report(_luecke, ersatz={"dni_wm2": 0.0, "cloud_total_pct": None})
    def tageswerte(rep):
        tg = [z for b in rep.telegram_bubbles for z in b.splitlines() if "Sonnenstunden" in z]
        mail = [z.strip() for z in rep.email_plain.splitlines() if z.strip().startswith("Sonne ")]
        return rep.sms_text, tg, mail

    sms, tg, mail = tageswerte(mit_luecke)
    assert tg and mail, "Vorbedingung: Sonnen-Tageswert in Telegram und Mail"
    assert (sms, tg, mail) == tageswerte(dni_null)


# ---------------------------------------------------------------------------
# Fix-Loop 1 (Adversary F001/F002): Zusicherung dort, wo sie wirkt
# ---------------------------------------------------------------------------


def _segmente_ohne_grundlage():
    leer = {"dni_wm2": None, "cloud_total_pct": None}
    segs = []
    for sid, km, st in F.SEGMENTE:
        s = F.segment("ruhig", sid, km, st)
        data = [dataclasses.replace(d, **leer) for d in s.timeseries.data]
        segs.append(dataclasses.replace(s, timeseries=dataclasses.replace(s.timeseries, data=data)))
    return segs


def test_f001_sonne_pille_fehlt_ohne_grundlage():
    """F001: ``calculate_sunny_hours`` -> None; die Sonne-Pille entfaellt (wie bei 0),
    statt ``None`` als Wert zu formatieren."""
    from app.ampel import resolve_ampel
    from output.renderers.email.helpers import build_metrics_summary_pills

    pills = build_metrics_summary_pills(
        _segmente_ohne_grundlage(), ["sunshine", "temperature"], tz=F.TZ,
        ampel=resolve_ampel(None))
    sonne = [t for t, _ in pills if t.startswith("Sonne")]
    assert not sonne, f"Sonne-Pille ohne Datengrundlage: {sonne}"


def test_f001_trip_mail_ohne_sonne_pille():
    """F001 ueber den echten Trip-Mail-Weg: keine "Sonne …h"-Pille im HTML."""
    rep = _trip_report(lambda d: True)
    sichtbar = _sichtbar(rep.email_html)
    assert not re.search(r"Sonne\s+(None|–|-)?\s?h\b", sichtbar), (
        f"Trip-Mail zeigt Sonne-Pille ohne Grundlage: {sichtbar[:800]}")


def test_f002_engine_ohne_neuschnee_schluessel_ohne_wert():
    """F002: Rohergebnis der Datenschicht ganz OHNE Schluessel ``snow_new_cm``
    (echte Funktion an der Netzgrenze, die den Schluessel entfernt): die Engine
    uebernimmt "ohne Wert", keine Vorgabe 0."""
    import services.comparison_engine as ce

    original = ce.fetch_forecast_for_location

    def ohne_schluessel(*args, **kwargs):
        roh = original(*args, **kwargs)
        roh.pop("snow_new_cm", None)
        return roh

    ce.fetch_forecast_for_location = ohne_schluessel
    try:
        lr = _orte_lauf(_om_punkte()).locations[0]
    finally:
        ce.fetch_forecast_for_location = original
    assert lr.snow_new_cm is None, f"Neuschnee {lr.snow_new_cm!r} ohne Schluessel"
