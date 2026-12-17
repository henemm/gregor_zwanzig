"""Issue #3888: fehlende Gewitterdaten stehen in jeder Kurzform am Gewitterwert.

Spec: docs/specs/modules/feat_3888_gewitter_kurzform.md (AC-1 bis AC-8)

Geprueft wird der fertige Text aus den echten Formattern. Fuer die Folge-Etappe
laeuft der echte Scheduler (Trendzeile und Ersatzabruf); ersetzt ist nur die
Netzgrenze: der Wetterabruf liefert eine feste Reihe je Etappentag.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import re
import subprocess
import sys
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import pytest

from app.metric_catalog import build_default_display_config
from app.models import (
    ForecastMeta, NormalizedTimeseries, Provider, SegmentWeatherData, ThunderLevel,
)
from app.trip import Stage, TimeWindow, Trip, Waypoint
from output.renderers.comparison import render_compare_sms
from output.renderers.trip_report import TripReportFormatter
from output.tokens.builder import build_token_line
from output.tokens.dto import DailyForecast, HourlyValue, NormalizedForecast
from services.report_config_resolver import resolve_report_render_options
from services.trip_report_scheduler import TripReportSchedulerService
from services.weather_metrics import WeatherMetricsService
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN
from tests.helpers.briefing_html_sprache_fixture import TZ, _dp, _segment
from tests.helpers.gewitterquellen import FEHLT, orte_ergebnis

pytestmark = pytest.mark.timeout(60)
UTC = timezone.utc
REPO = Path(__file__).resolve().parents[2]
VALIDATOR = REPO / ".claude" / "hooks" / "kanal_validator.py"
KURZFORMEN = ("sms_text", "premium_sms_text", "telegram_kurzform_text")
NONE, MED, HIGH = ThunderLevel.NONE, ThunderLevel.MED, ThunderLevel.HIGH


def _meta(*, fehlt: bool = False, ersatz: bool = False) -> ForecastMeta:
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_seamless", grid_res_km=2.2)
    if ersatz:
        meta.fallback_model = "eu_direct"
        meta.fallback_reason = "thunder_source_unavailable"
        meta.fallback_metrics = ["lightning_potential_lpi_jkg"]
    meta.thunder_unavailable = fehlt
    return meta


def _etappe(metas, gewitter: dict[int, ThunderLevel] | None = None, hagel: bool | None = None):
    """Je Meta ein Segment. `gewitter`: Stufe je UTC-Stunde (leer = ruhig)."""
    segmente = []
    for nr, meta in enumerate(metas, start=1):
        seg = _segment()
        daten = []
        for dp in seg.timeseries.data:
            stufe = (gewitter or {}).get(dp.ts.hour, NONE)
            daten.append(dataclasses.replace(
                dp, thunder_level=stufe, hail_flag=hagel if stufe != NONE else None))
        seg.segment = dataclasses.replace(seg.segment, segment_id=nr)
        seg.timeseries = NormalizedTimeseries(meta=meta, data=daten)
        segmente.append(seg)
    return segmente


def _bericht(segmente, lang: str = "de", **kw):
    dc = kw.pop("display_config", None) or build_default_display_config()
    return TripReportFormatter().format_email(
        segmente, "Testtrip", "evening", display_config=dc, stage_name="Etappe 1", tz=TZ,
        render_options=resolve_report_render_options(None, dc, "evening"), lang=lang, **kw)


def _token(text: str, symbol: str) -> str:
    """Das eine Token mit genau diesem Kuerzel (SMS wie Telegram-Kurzform)."""
    treffer = [t for t in text.split() if t.startswith(symbol)]
    assert len(treffer) == 1, f"{symbol} nicht genau einmal in {text!r}"
    return treffer[0]


# --------------------------------------------------------------------------- AC-1

@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("form", KURZFORMEN)
def test_ac1_ausfall_steht_am_gewitterwert(form, lang):
    """GIVEN Ausfall ohne Gewitter in der Grundvorhersage WHEN Kurzform THEN `TH:?`."""
    text = getattr(_bericht(_etappe([_meta(fehlt=True)]), lang), form)
    assert _token(text, "TH:") == "TH:?"


# --------------------------------------------------------------------------- AC-2

def test_ac2_gefundener_wert_bleibt_und_traegt_das_zeichen():
    """Gewitter 10 bis 12 UTC, stark um 12 UTC (Ortszeit +1) durch den ganzen Bericht."""
    stufen = {10: MED, 11: MED, 12: HIGH}
    ohne = _token(_bericht(_etappe([_meta()], stufen)).sms_text, "TH:")
    assert ohne == "TH:M@11(H@13)"
    assert _token(_bericht(_etappe([_meta(fehlt=True)], stufen)).sms_text, "TH:") == ohne + "?"


_M14_H16 = (HourlyValue(14, 2.0), HourlyValue(16, 3.0))


@pytest.mark.parametrize("stunden, hagel, luecke, soll", [
    ((), None, False, "?"),
    ((), True, False, "?+HL"),
    ((), None, True, "?"),
    ((), True, True, "?+HL"),
    (_M14_H16, None, False, "M@14(H@16)?"),
    (_M14_H16, None, True, "M@14(H@16)?"),
    ((HourlyValue(14, 3.0),), True, False, "H@14+HL?"),
    (_M14_H16, True, True, "M@14(H@16)+HL?"),
])
def test_ac2_wert_hagel_und_datenluecke(stunden, hagel, luecke, soll):
    """Beide Gewitter-Token folgen derselben Regel; nie `-?` oder `??`."""
    tag = DailyForecast(thunder_hourly=stunden, hail_flag=hagel, has_data_gap=luecke,
                        thunder_unavailable=True)
    zeile = build_token_line(NormalizedForecast(days=(tag, tag)), [], report_type="evening",
                             stage_name="E1", ampel=AMPEL_ALLGEMEIN)
    werte = {t.symbol: t.value for t in zeile.tokens if t.symbol.startswith("TH")}
    assert werte == {"TH:": soll, "TH+:": soll}


# --------------------------------------------------------------------------- AC-3

@pytest.mark.parametrize("metas, gekennzeichnet", [
    ([dict(fehlt=True), dict()], True),
    ([dict(), dict(fehlt=True)], True),
    ([dict(ersatz=True), dict(fehlt=True)], True),
    ([dict(fehlt=True), dict(ersatz=True)], True),
    ([dict(ersatz=True), dict()], False),
    ([dict(), dict()], False),
])
def test_ac3_kurzform_und_mail_sagen_dasselbe(metas, gekennzeichnet):
    bericht = _bericht(_etappe([_meta(**m) for m in metas]))
    assert (FEHLT["de"] in bericht.email_plain) is gekennzeichnet
    for form in KURZFORMEN:
        assert _token(getattr(bericht, form), "TH:") == ("TH:?" if gekennzeichnet else "TH:-")


# --------------------------------------------------------------------------- AC-4

HEUTE = datetime.now(UTC).date()


class _OhneNetz(TripReportSchedulerService):
    """Echter Scheduler; nur der Wetterabruf liefert feste Reihen."""

    def __init__(self, ausfall: set[int], gewitter=None, nur_zweites_segment: bool = False):
        super().__init__(user_id="tdd-3888")
        self.persist_backfill = False
        self._ausfall = {HEUTE + timedelta(days=n) for n in ausfall}
        self._gewitter = gewitter or {}
        self._nur_zweites = nur_zweites_segment

    def _fetch_weather(self, segments, *args, **kwargs):
        ergebnis = []
        for nr, seg in enumerate(segments):
            tag = seg.start_time.date()
            fehlt = tag in self._ausfall and (nr == 1 or not self._nur_zweites)
            daten = [dataclasses.replace(
                _dp(1, h, gewitter=self._gewitter.get(h, NONE)),
                ts=datetime.combine(tag, time(h), tzinfo=UTC)) for h in range(5, 18)]
            reihe = NormalizedTimeseries(meta=_meta(fehlt=fehlt), data=daten)
            ergebnis.append(SegmentWeatherData(
                segment=seg, timeseries=reihe,
                aggregated=WeatherMetricsService().compute_basis_metrics(reihe, tz=TZ),
                fetched_at=datetime.now(UTC), provider="openmeteo"))
        return ergebnis

    def _enrich_ensemble_for_trip(self, trip, weather_data):
        return None


def _trip() -> Trip:
    punkte = [Waypoint(id=f"W{i}", name=f"P{i}", lat=47.26 + i / 50, lon=11.40 + i / 50,
                       elevation_m=600 + 100 * i,
                       time_window=TimeWindow(start=time(8 + 2 * i), end=time(8 + 2 * i)))
              for i in range(3)]
    return Trip(id="tdd-3888", name="Testtrip", stages=[
        Stage(id=f"S{n}", name=f"Etappe {n}", date=HEUTE + timedelta(days=n),
              start_time=time(8), waypoints=punkte) for n in range(3)])


def _vorschau(scheduler, weg: str) -> dict:
    """Eintraege +1/+2 ueber den Trendzeilen- oder den Ersatzabruf-Weg."""
    trip, jetzt = _trip(), datetime.now(UTC)
    zeilen = None
    if weg == "trendzeile":
        zeilen = scheduler._build_stage_trend(trip, HEUTE, now_utc=jetzt, tz=TZ).rows
        assert [z["date"] for z in zeilen] == [HEUTE + timedelta(days=n) for n in (1, 2)]
    eintraege = scheduler._build_thunder_forecast_from_trend_or_fetch(
        trip, HEUTE, now_utc=jetzt, tz=TZ, multi_day_trend=zeilen)
    assert {"+1", "+2"} <= set(eintraege)
    return eintraege


@pytest.mark.parametrize("ausfall_tag", [0, 1, 2])
@pytest.mark.parametrize("weg", ["trendzeile", "ersatzabruf"])
def test_ac4_nur_der_betroffene_tag_ist_gekennzeichnet(weg, ausfall_tag):
    vorschau = _vorschau(_OhneNetz({ausfall_tag}), weg)
    # "+2" erscheint in keiner Kurzform; die Zuordnung je Tag zeigt der Eintrag.
    assert [bool(vorschau[k].get("thunder_unavailable")) for k in ("+1", "+2")] == [
        ausfall_tag == 1, ausfall_tag == 2]
    bericht = _bericht(_etappe([_meta(fehlt=ausfall_tag == 0)]), thunder_forecast=vorschau)
    for form in KURZFORMEN:
        text = getattr(bericht, form)
        assert _token(text, "TH:") == ("TH:?" if ausfall_tag == 0 else "TH:-"), form
        assert _token(text, "TH+:") == ("TH+:?" if ausfall_tag == 1 else "TH+:-"), form


@pytest.mark.parametrize("weg", ["trendzeile", "ersatzabruf"])
def test_ac4_gefundener_wert_der_folge_etappe_bleibt(weg):
    vorschau = _vorschau(_OhneNetz({1}, {13: HIGH}), weg)
    ohne = _vorschau(_OhneNetz(set(), {13: HIGH}), weg)
    wert = _token(_bericht(_etappe([_meta()]), thunder_forecast=ohne).sms_text, "TH+:")
    assert re.fullmatch(r"TH\+:H@\d+", wert)
    mit = _token(_bericht(_etappe([_meta()]), thunder_forecast=vorschau).sms_text, "TH+:")
    assert mit == wert + "?"


@pytest.mark.parametrize("weg", ["trendzeile", "ersatzabruf"])
def test_ac4_ein_segment_der_folge_etappe_genuegt(weg):
    vorschau = _vorschau(_OhneNetz({1}, nur_zweites_segment=True), weg)
    text = _bericht(_etappe([_meta()]), thunder_forecast=vorschau).sms_text
    assert _token(text, "TH+:") == "TH+:?"


# --------------------------------------------------------------------------- AC-5

@pytest.mark.parametrize("telegram", [False, True], ids=["sms", "telegram_kurzform"])
def test_ac5_nur_der_betroffene_ort_ist_gekennzeichnet(telegram):
    def orte(*metas) -> list[str]:
        ergebnis = orte_ergebnis(None)
        vorlage = ergebnis.locations[0]
        ergebnis.locations = [dataclasses.replace(
            vorlage, location=dataclasses.replace(vorlage.location, id=f"o{i}", name=f"Ort {i}"),
            hourly_data=[dataclasses.replace(p, thunder_level=NONE) for p in vorlage.hourly_data],
            forecast_meta=m) for i, m in enumerate(metas)]
        text = render_compare_sms(ergebnis, telegram=telegram)
        return re.split(r"(?=\bO\d\b)", text)[1:]

    ohne, mit = orte(_meta(), _meta(), _meta()), orte(_meta(), _meta(fehlt=True), _meta())
    assert [_token(t, "TH:") for t in ohne] == ["TH:-"] * 3
    assert mit == [ohne[0], ohne[1].replace("TH:-", "TH:?"), ohne[2]]


# --------------------------------------------------------------------------- AC-6

#: Stand vor #3888 (aufgenommen am 17.12.2026), ruhige Etappe ohne Ausfall.
BESTAND_SMS = "E1 N9 D9/14 TF- FN6 FD6/6 W- G54@7(60@13) R1.5@12 TH:- TH+:- CT70@7 SU2"


def test_ac6_ohne_ausfall_bytegleich_mit_ausfall_nur_gewitter():
    ruhig = {"+1": {"date": "30.10.", "text": "Kein Gewitter erwartet", "level": NONE,
                    "hour": None, "hail": None}}
    ausfall = copy.deepcopy(ruhig)
    ausfall["+1"]["thunder_unavailable"] = True
    ohne = _bericht(_etappe([_meta()]), thunder_forecast=ruhig)
    mit = _bericht(_etappe([_meta(fehlt=True)]), thunder_forecast=ausfall)
    assert ohne.sms_text == BESTAND_SMS
    for form in KURZFORMEN:
        soll = getattr(ohne, form).replace("TH:-", "TH:?").replace("TH+:-", "TH+:?")
        assert getattr(mit, form) == soll, form


def test_ac6_langformen_kennen_den_zusatzschluessel_nicht():
    """Mail und Telegram-Langform sind mit und ohne Schluessel im Eintrag `+1` gleich."""
    from tests.helpers.mail_zeitstempel import ohne_minutenstempel

    def langformen(**extra):
        vorschau = {"+1": {"date": "30.10.", "text": "Gewitter möglich ab 14:00", "level": MED,
                           "hour": 14, "hail": None, **extra}}
        b = _bericht(_etappe([_meta(fehlt=True)]), thunder_forecast=vorschau)
        return [ohne_minutenstempel(b.email_html), ohne_minutenstempel(b.email_plain),
                b.telegram_bubbles]

    assert langformen(thunder_unavailable=True) == langformen()


def _gewitter_werte(*tage: DailyForecast) -> dict[str, str]:
    zeile = build_token_line(NormalizedForecast(days=tage), [], report_type="evening",
                             stage_name="E1", ampel=AMPEL_ALLGEMEIN)
    return {t.symbol: t.value for t in zeile.tokens if t.symbol.startswith("TH")}


@pytest.mark.parametrize("heute, heute_soll", [((), "-"), (_M14_H16, "M@14(H@16)")])
@pytest.mark.parametrize("morgen, morgen_soll", [((), "-"), (_M14_H16, "M@14(H@16)")])
def test_ac6_ohne_angabe_des_merkmals_kein_fragezeichen(heute, heute_soll, morgen, morgen_soll):
    """Wer das Merkmal nicht setzt (Bestandsaufrufer), bekommt keine Kennzeichnung."""
    werte = _gewitter_werte(DailyForecast(thunder_hourly=heute),
                            DailyForecast(thunder_hourly=morgen))
    assert werte == {"TH:": heute_soll, "TH+:": morgen_soll}


def test_ac6_cli_adapter_kennt_kein_merkmal():
    """Der CLI-Weg (`trip_result`) baut den Tag ohne Merkmal: `TH:-`, nie `TH:?`."""
    from output.adapters.trip_result import _trip_result_to_normalized
    from tests.unit.test_trip_result_adapter import _make_simple_result

    tag = _trip_result_to_normalized(_make_simple_result()).days[0]
    assert _gewitter_werte(tag) == {"TH:": "-"}


# --------------------------------------------------------------------------- AC-7

def _konfig(daten: dict):
    from tests.tdd.test_3099_sms_resolver import _trip as trip_aus_json

    return trip_aus_json(copy.deepcopy(daten)).display_config


def test_ac7_volle_liste_bleibt_in_der_grenze():
    """Gekuerzt wird weiter vom Listenende: die Kuerzel mit Ausfall sind der Anfang
    derer ohne Ausfall."""
    from tests.tdd.test_3571_kanal_validator import _lang_daten

    dc = _konfig({k: v for k, v in _lang_daten().items() if k != "_lang"})
    gewitter = {10: MED, 12: HIGH}
    ohne = _bericht(_etappe([_meta()], gewitter, True), display_config=dc)
    mit = _bericht(_etappe([_meta(fehlt=True)], gewitter, True), display_config=dc)
    for form, grenze in (("sms_text", 160), ("premium_sms_text", 153)):
        text, bestand = getattr(mit, form), getattr(ohne, form)
        assert len(text) <= grenze
        assert _token(text, "TH:") == _token(bestand, "TH:") + "?"
        kuerzel = [re.match(r"\D+", t).group() for t in text.split()]
        assert kuerzel == [re.match(r"\D+", t).group() for t in bestand.split()][:len(kuerzel)]


def test_ac7_gewitter_abgewaehlt_kein_hinweis():
    from tests.tdd.test_3099_sms_resolver import _liste, _trip_dict

    dc = _konfig(_trip_dict(_liste(["wind", "gust", "precipitation"])))
    bericht = _bericht(_etappe([_meta(fehlt=True)]), display_config=dc)
    for form in KURZFORMEN:
        text = getattr(bericht, form)
        assert "W" in text and "TH" not in text and "?" not in text, form


# --------------------------------------------------------------------------- AC-8

@pytest.mark.parametrize("gewitter", [{}, {10: MED, 12: HIGH}], ids=["ruhig", "laengster_wert"])
def test_ac8_kanal_validator_besteht(tmp_path, gewitter):
    """Der echte Validator prueft den echten SMS-Text gegen die Trip-Konfiguration."""
    from tests.tdd.test_3099_sms_resolver import _liste, _trip_dict

    daten = _trip_dict(_liste(["thunder", "wind", "gust"]))
    vorschau = {"+1": {"date": "30.10.", "text": "x", "level": NONE, "hour": None,
                       "hail": None, "thunder_unavailable": True}}
    text = _bericht(_etappe([_meta(fehlt=True)], gewitter, True), thunder_forecast=vorschau,
                    display_config=_konfig(daten)).sms_text
    assert _token(text, "TH:") == ("TH:M@11(H@13)+HL?" if gewitter else "TH:?")
    (tmp_path / "konfig.json").write_text(json.dumps(daten), encoding="utf-8")
    (tmp_path / "sms.txt").write_text(text, encoding="utf-8")
    lauf = subprocess.run(
        [sys.executable, str(VALIDATOR), "--kanal", "sms", "--konfig",
         str(tmp_path / "konfig.json"), "--text-datei", str(tmp_path / "sms.txt"),
         "--log-dir", str(tmp_path)],
        capture_output=True, text=True, timeout=50, cwd=str(REPO))
    assert lauf.returncode == 0, f"{text!r}\n{lauf.stdout}{lauf.stderr}"


@pytest.mark.parametrize("wert, erlaubt", [
    ("?", True), ("?+HL", True), ("M@14?", True), ("M@14(H@16)+HL?", True),
    ("??", False), ("-?", False),
])
def test_ac8_wertform_im_kanal_parser(wert, erlaubt):
    sys.path.insert(0, str(VALIDATOR.parent))
    try:
        import _kanal_parser
        import kanal_validator
    finally:
        sys.path.remove(str(VALIDATOR.parent))
    arten = [t["art"] for t in _kanal_parser.sms_tokens(f"E1 TH:{wert} TH+:{wert}")[1:]]
    assert arten == ["metrik" if erlaubt else "unbekannt"] * 2
    assert len(wert) <= kanal_validator._MAX_WERT
