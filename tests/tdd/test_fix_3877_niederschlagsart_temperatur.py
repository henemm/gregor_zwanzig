"""TDD RED — Bugfix #3877: Niederschlagsart und Wettersymbol folgen der Temperatur.

SPEC: docs/specs/modules/fix_3877_niederschlagsart_temperatur.md (AC-1 bis AC-10)

RED-Ursache (heute): ``wmo_code`` und ``precip_type`` folgen allein dem
Wettercode der Quelle. Bei -10 °C steht "Regen" samt Regensymbol im Briefing,
bei 8 °C "Schnee".

Kern-Schicht, deterministisch, ohne Mocks: ein lokaler HTTP-Server liefert eine
Open-Meteo-foermige Antwort an den ECHTEN ``fetch_forecast``. Aufbau-Helfer und
Kanal-Kontexte stammen aus ``test_fix_3245_niederschlagsart.py``.
"""
from __future__ import annotations

import copy
import json
import re
import threading
from datetime import date, datetime, timedelta, timezone
from html import unescape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from app.config import Location
from app.models import (
    ForecastDataPoint, MetricConfig, NormalizedTimeseries, PrecipType, ThunderLevel,
    UnifiedWeatherDisplayConfig,
)
from providers import openmeteo as om
from tests.tdd.test_fix_3245_niederschlagsart import (
    _ORT, _antwort, _meta, _orte_kontext, _seg_mit, _stunde, _tagesfenster,
    SMS_CODE, UTC, WORDS,
)

RAIN, SNOW, FREEZING = PrecipType.RAIN, PrecipType.SNOW, PrecipType.FREEZING_RAIN
#: Spec-Tabelle "Regel je Datenpunkt", von Hand abgeschrieben.
FROST_CODES = [(51, 71), (61, 71), (53, 73), (63, 73), (55, 75), (65, 75),
               (80, 85), (81, 85), (82, 86)]
WAERME_CODES = [(71, 61), (73, 63), (75, 65), (77, 51), (85, 80), (86, 82)]
REGEN_SYMBOLE = ("🌧️", "🌦️")
SCHNEE_SYMBOLE = ("❄️", "🌨️")
#: (Quellcode, Temperatur, erwartete Art, passende Symbole, unpassende Symbole)
FAELLE = [
    pytest.param(61, -10.0, SNOW, SCHNEE_SYMBOLE, REGEN_SYMBOLE, id="frost"),
    pytest.param(73, 8.0, RAIN, REGEN_SYMBOLE, SCHNEE_SYMBOLE, id="waerme"),
]


def _wetter(stunden: list[tuple]) -> dict:
    """Open-Meteo-Antwort; ``stunden`` = Liste (Code, Menge, Temperatur)."""
    antwort = _antwort([(code, mm) for code, mm, _t in stunden])
    antwort["hourly"]["temperature_2m"] = [t for _c, _mm, t in stunden]
    antwort["hourly"]["direct_normal_irradiance"] = [0.0] * len(stunden)  # Symbolspalte
    return antwort


def _verfuegbarkeit(monkeypatch, tmp_path, fehlt: dict[str, list[str]]) -> None:
    """Modell-Verfuegbarkeit: ``fehlt`` nennt je Modell die fehlenden Groessen."""
    pfad = tmp_path / "model_availability.json"
    pfad.write_text(json.dumps({
        "probe_date": date.today().isoformat(),
        "models": {m["id"]: {
            "available": [p for p in om.PROBE_PARAMS if p not in fehlt.get(m["id"], [])],
            "unavailable": fehlt.get(m["id"], []),
        } for m in om.REGIONAL_MODELS},
    }))
    monkeypatch.setattr(om, "AVAILABILITY_CACHE_PATH", pfad)


@pytest.fixture
def wetterdienst(monkeypatch, tmp_path):
    """``wetterdienst(antwort, je_pfad)`` startet den lokalen Server und lenkt
    den echten Provider dorthin; ``je_pfad`` ersetzt die Antwort fuer einzelne
    Modell-Endpunkte."""
    server = []
    monkeypatch.delenv("GZ_TEST_FIXTURE_DIR", raising=False)
    # #4090: Gewittersignale kommen aus einer eigenen Quelle (Meteo-France u. a.)
    # und waeren bei offenem Netz echt abgefragt; ihre Ersatz-Herkunft traegt sich
    # in ``fallback_metrics`` ein. Diese Datei prueft Niederschlagsart/Temperatur,
    # nicht die Gewitterquelle: ohne Anreicherung bleibt der Lauf netzunabhaengig.
    monkeypatch.setattr(om.OpenMeteoProvider, "_enrich_thunder", lambda self, *a, **k: None)

    def start(antwort: dict, je_pfad: dict | None = None) -> None:
        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                daten = (je_pfad or {}).get(urlsplit(self.path).path, antwort)
                body = json.dumps(daten).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        server.append(srv)
        host, port = srv.server_address
        monkeypatch.setattr(om, "BASE_HOST", f"http://{host}:{port}")
        monkeypatch.setattr(om, "ENSEMBLE_BASE_HOST", f"http://{host}:{port}")
        _verfuegbarkeit(monkeypatch, tmp_path, {})

    yield start
    for srv in server:
        srv.shutdown()


@pytest.fixture
def abruf(wetterdienst):
    """Stunden (Code, Menge, Temperatur) -> Zeitreihe des echten Abrufs."""
    def _abruf(stunden: list[tuple]) -> NormalizedTimeseries:
        wetterdienst(_wetter(stunden))
        reihe = om.OpenMeteoProvider().fetch_forecast(_ORT, enrich_ensemble=False)
        assert len(reihe.data) == len(stunden)
        return reihe
    return _abruf


# --- AC-1 / AC-2: eindeutiger Widerspruch -----------------------------------

@pytest.mark.parametrize("quelle,erwartet", FROST_CODES)
def test_ac1_regencode_bei_frost_wird_schnee(abruf, quelle, erwartet):
    dp = abruf([(quelle, 1.2, -10.0)]).data[0]
    assert (dp.wmo_code, dp.precip_type) == (erwartet, SNOW)
    assert (dp.precip_1h_mm, dp.t2m_c) == (1.2, -10.0), "Menge/Temperatur veraendert"


@pytest.mark.parametrize("quelle,erwartet", WAERME_CODES)
def test_ac2_schneecode_bei_waerme_wird_regen(abruf, quelle, erwartet):
    dp = abruf([(quelle, 1.2, 8.0)]).data[0]
    assert (dp.wmo_code, dp.precip_type) == (erwartet, RAIN)
    assert (dp.precip_1h_mm, dp.t2m_c) == (1.2, 8.0), "Menge/Temperatur veraendert"


@pytest.mark.parametrize("code,temperatur,art", [
    (73, -10.0, SNOW), (63, 8.0, RAIN), (3, -10.0, None), (45, -10.0, None), (1, 8.0, None)])
def test_passende_codes_bleiben(abruf, code, temperatur, art):
    """Gegenprobe: ohne Widerspruch aendert sich nichts, auch Nebel/Wolken nicht."""
    dp = abruf([(code, 1.0, temperatur)]).data[0]
    assert (dp.wmo_code, dp.precip_type) == (code, art)


# --- AC-3: Grenzen ----------------------------------------------------------

def test_ac3_uebergangsbereich_gilt_die_quelle(abruf):
    reihe = abruf([(61, 1.0, -2.0), (61, 1.0, -2.1), (73, 1.0, 4.9), (73, 1.0, 5.0)])
    assert [(dp.wmo_code, dp.precip_type) for dp in reihe.data] == [
        (61, RAIN), (71, SNOW), (73, SNOW), (63, RAIN)]


# --- AC-4: gefrierender Regen bleibt immer -----------------------------------

@pytest.mark.parametrize("temperatur", [-30.0, 9.0])
def test_ac4_gefrierender_regen_bleibt_bei_jeder_temperatur(abruf, temperatur):
    quelle, ziel = (61, 71) if temperatur < 0 else (71, 61)
    reihe = abruf([(c, 0.5, temperatur) for c in (56, 57, 66, 67, quelle)])
    assert [(dp.wmo_code, dp.precip_type) for dp in reihe.data[:4]] == [
        (56, FREEZING), (57, FREEZING), (66, FREEZING), (67, FREEZING)]
    # Die Regel ist in derselben Reihe aktiv: die Ausnahme ist kein Zufall.
    assert reihe.data[4].wmo_code == ziel


# --- AC-5: Gewitter bei Frost -------------------------------------------------

@pytest.mark.parametrize("code", [95, 96, 99])
def test_ac5_gewitter_bei_frost_ist_schnee_mit_gewittersymbol(abruf, code):
    from output.metric_format import wetter_emoji  # #4077: vormals weather_metrics

    mild, frost = abruf([(code, 2.0, 3.0), (code, 2.0, -8.0)]).data
    assert mild.precip_type == RAIN, "Vorbedingung: im Uebergangsbereich gilt die Quelle"
    assert (frost.wmo_code, frost.precip_type) == (code, SNOW)
    assert frost.thunder_level == mild.thunder_level
    assert frost.thunder_level not in (None, ThunderLevel.NONE)
    assert frost.hail_flag is (True if code in (96, 99) else None)
    assert wetter_emoji(is_day=1, wmo_code=frost.wmo_code) == "⛈️"


# --- AC-6: nichts erfinden ----------------------------------------------------

def test_ac6_ohne_temperatur_oder_code_bleibt_alles(abruf):
    reihe = abruf([(61, 1.0, None), (73, 1.0, None), (None, 1.0, -10.0), (61, 1.0, -10.0)])
    assert [(dp.wmo_code, dp.precip_type, dp.precip_1h_mm) for dp in reihe.data] == [
        (61, RAIN, 1.0), (73, SNOW, 1.0), (None, None, 1.0), (71, SNOW, 1.0)]


def test_ac6_trockene_stunde_bekommt_nur_das_passende_symbol(abruf):
    reihe = abruf([(61, 0.0, -10.0), (71, 0.0, 8.0)])
    assert [(dp.wmo_code, dp.precip_type, dp.precip_1h_mm) for dp in reihe.data] == [
        (71, None, 0.0), (61, None, 0.0)]


def _punkt(**felder) -> ForecastDataPoint:
    return ForecastDataPoint(ts=datetime(2026, 12, 15, 8, tzinfo=timezone.utc), **felder)


def _anwenden(*punkte: ForecastDataPoint) -> NormalizedTimeseries:
    from app.precip_consistency import gleiche_niederschlagsart_an

    reihe = NormalizedTimeseries(meta=_meta("arome_france"), data=list(punkte))
    assert gleiche_niederschlagsart_an(reihe) is reihe
    return reihe


def test_ac6_vorhandene_art_ohne_code_bleibt_und_mixed_bleibt():
    """GeoSphere-Reihe (Totalausfall): Art aus eigenem Modellfeld, kein Code."""
    reihe = _anwenden(
        _punkt(t2m_c=-10.0, precip_1h_mm=1.0, precip_type=RAIN),
        _punkt(t2m_c=8.0, precip_1h_mm=1.0, precip_type=SNOW),
        _punkt(t2m_c=-10.0, precip_1h_mm=1.0, wmo_code=61, precip_type=PrecipType.MIXED),
        _punkt(t2m_c=8.0, precip_1h_mm=1.0, wmo_code=71, precip_type=PrecipType.MIXED))
    assert [dp.precip_type for dp in reihe.data] == [
        RAIN, SNOW, PrecipType.MIXED, PrecipType.MIXED]


# --- AC-7: Wert erst aus dem Ersatzmodell -------------------------------------

@pytest.mark.parametrize("fehlt", ["temperature_2m", "weather_code"])
def test_ac7_regel_gilt_mit_dem_wert_des_ersatzmodells(
        wetterdienst, monkeypatch, tmp_path, fehlt):
    haupt = om.OpenMeteoProvider().select_model(_ORT.latitude, _ORT.longitude)[0]
    voll = _wetter([(61, 1.0, -10.0), (61, 1.0, 3.0)])
    luecke = copy.deepcopy(voll)
    luecke["hourly"][fehlt] = [None, None]
    endpunkt = next(m["endpoint"] for m in om.REGIONAL_MODELS if m["id"] == haupt)
    wetterdienst(voll, {endpunkt: luecke})
    _verfuegbarkeit(monkeypatch, tmp_path, {haupt: [fehlt]})

    reihe = om.OpenMeteoProvider().fetch_forecast(_ORT, enrich_ensemble=False)

    assert reihe.meta.fallback_metrics == [fehlt], "Vorbedingung: Ersatzmodell hat gefuellt"
    assert [(dp.t2m_c, dp.wmo_code, dp.precip_type) for dp in reihe.data] == [
        (-10.0, 71, SNOW), (3.0, 61, RAIN)]


# --- AC-8: alle vier Kanaele, Trip und Orte -----------------------------------

def _tag(abruf, code: int, temperatur: float) -> NormalizedTimeseries:
    return abruf([(1, 0.0, temperatur)] * 8 + [(code, 1.2, temperatur)] * 8
                 + [(1, 0.0, temperatur)] * 8)


def _falsch(art: PrecipType) -> PrecipType:
    return RAIN if art == SNOW else SNOW


@pytest.mark.parametrize("code,temperatur,art,symbole,falsche", FAELLE)
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_trip_mail_wort_und_symbol(abruf, code, temperatur, art, symbole, falsche, lang):
    from app.metric_catalog import build_default_display_config
    from output.renderers.email import render_email
    from output.renderers.email.helpers import dp_to_row
    from output.tokens.dto import TokenLine

    punkte = _tagesfenster(_tag(abruf, code, temperatur))
    dc = build_default_display_config()
    for mc in dc.metrics:
        mc.enabled = mc.metric_id in {"temperature", "precip_type", "sunshine"}
    html, plain = render_email(
        TokenLine(trip_name="Fix 3877", report_type="evening", stage_name="Etappe 1"),
        segments=[_seg_mit(punkte)],
        seg_tables=[[dp_to_row(dp, dc, tz=UTC) for dp in punkte]],
        display_config=dc, tz=UTC, friendly_keys={"sunshine"}, email_format="full", lang=lang)
    tabelle = re.search(r'<table[^>]*data-table="resp"[^>]*>.*?</table>', html, re.S)
    assert tabelle, "Stundentabelle fehlt in der Trip-Mail"
    zellen = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(
        r'<td[^>]*data-label="[^"]*"[^>]*>(.*?)</td>', tabelle.group(0), re.S)]
    assert zellen.count(WORDS[lang][art]) == len(punkte), zellen
    assert WORDS[lang][_falsch(art)] not in zellen, zellen
    assert sum(zellen.count(s) for s in symbole) == len(punkte), zellen
    assert not any(s in zellen for s in falsche), zellen
    zeilen = [z for z in plain.splitlines() if re.match(r"\s+\d\d\s", z)]
    assert len(zeilen) == len(punkte), plain
    assert all(WORDS[lang][art] in z.split() for z in zeilen), zeilen


@pytest.mark.parametrize("code,temperatur,art,symbole,falsche", FAELLE)
def test_ac8_trip_sms_und_premium_sms(abruf, code, temperatur, art, symbole, falsche):
    """SMS und Premium-SMS teilen denselben ``sms_text`` (ADR-0095)."""
    from output.renderers.sms_trip import SMSTripFormatter
    from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

    punkte = _tagesfenster(_tag(abruf, code, temperatur))
    text = SMSTripFormatter().format_sms(
        [_seg_mit(punkte)], stage_name="E1", report_type="evening", tz=UTC,
        ampel=AMPEL_ALLGEMEIN)
    assert f"PT:{SMS_CODE[art]}" in text.split(), text


@pytest.mark.parametrize("code,temperatur,art,symbole,falsche", FAELLE)
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_trip_telegram(abruf, code, temperatur, art, symbole, falsche, lang):
    from output.renderers.narrow import render_telegram_bubbles
    from tests.helpers import telegram_briefing_fixture as fx

    je_stunde = {_stunde(dp): dp.precip_type for dp in _tag(abruf, code, temperatur).data}
    dc = UnifiedWeatherDisplayConfig(trip_id="fix-3877", updated_at=fx.START, metrics=[
        MetricConfig(metric_id=m, enabled=True, bucket="primary", order=i)
        for i, m in enumerate([*fx.METRIC_IDS, "precip_type"])])
    segments = [fx._segment(1, (0.0, 8.4), (8, 12), []),
                fx._segment("Ziel", (8.4, 14.2), (12, 16), [])]
    for seg in segments:
        for dp in seg.timeseries.data:
            dp.precip_type = je_stunde.get(dp.ts.astimezone(fx.TZ).hour)
    tables = [fx._rows(range(8, 13)), fx._rows(range(12, 17))]
    for row in (r for tabelle in tables for r in tabelle):
        row["precip_type"] = je_stunde.get(int(row["time"]))
    text = "\n".join(b.text for b in render_telegram_bubbles(
        segments=segments, seg_tables=tables, dc=dc, report_type="morning",
        tz=fx.TZ, trip_name=fx.TRIP_NAME, lang=lang))
    # "Regen"/"Rain" ist auch der Name der Menge: nur die Zeilen der Art zaehlen.
    art_zeilen = [z for z in text.splitlines()
                  if re.search(r"\bPT\b|Niederschlagsart|Precipitation type", z)]
    assert art_zeilen, text
    assert any(re.search(rf"\b{WORDS[lang][art]}\b", z) for z in art_zeilen), text
    assert not any(re.search(rf"\b{WORDS[lang][_falsch(art)]}\b", z) for z in art_zeilen), text


@pytest.mark.parametrize("code,temperatur,art,symbole,falsche", FAELLE)
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_orte_mail_sms_telegram(abruf, code, temperatur, art, symbole, falsche, lang):
    from output.renderers.email.compare_html import (
        _daily_summary, _fmt_precip_type, _metric_value,
    )
    from services import compare_briefing_aufbau as aufbau
    from tests.helpers.orte_telegram_text import orte_telegram_text

    kontext, ort = _orte_kontext(_tag(abruf, code, temperatur),
                                 ["temp_max_c", "precip_type_dominant"])
    sms, telegram = aufbau.compare_kanaltexte_rendern(kontext, lang=lang)
    assert f"PT:{SMS_CODE[art]}" in sms.split(), sms
    text = orte_telegram_text(telegram)
    assert re.search(rf"\b{WORDS[lang][art]}\b", text), text
    assert not re.search(rf"\b{WORDS[lang][_falsch(art)]}\b", text), text
    wert = _metric_value(ort, "precip_type", _daily_summary(ort))
    assert _fmt_precip_type(wert, lang=lang) == WORDS[lang][art], wert


# --- AC-8: der Satz oben in der Trip-Mail nennt dieselbe Art --------------------

#: Trockene Stunde im Uebergangsbereich; der Testtag reicht von 06 bis 17 Uhr UTC.
TROCKEN = (1, 0.0, 3.0)
FROST, FROST_MITTEL, FROST_STARK = (61, 0.6, -9.0), (63, 3.0, -9.0), (65, 12.0, -9.0)
WARM = (73, 0.6, 8.0)
MILD_REGEN, MILD_SCHNEE, MILD_EISREGEN = (61, 0.6, 3.0), (73, 0.6, 3.0), (66, 0.6, 3.0)
#: Nasse Stunden unter der Nachweisgrenze des Satzes (0,1 mm) tragen eine Art,
#: gehoeren aber nicht zum genannten Zeitraum.
SPUR_REGEN, SPUR_SCHNEE = (61, 0.05, 3.0), (61, 0.05, -9.0)

SATZ_FAELLE = [
    pytest.param({h: FROST for h in range(10, 14)},
                 "leichter Schneefall 10:00–14:00", "light snow 10:00–14:00", id="frost"),
    pytest.param({h: FROST_MITTEL for h in range(10, 14)},
                 "mäßiger Schneefall 10:00–14:00", "moderate snow 10:00–14:00",
                 id="frost-maessig"),
    pytest.param({h: FROST_STARK for h in range(10, 14)},
                 "starker Schneefall 10:00–14:00", "heavy snow 10:00–14:00",
                 id="frost-stark"),
    pytest.param({h: FROST for h in range(12, 18)},
                 "trocken, leichter Schneefall ab 12:00", "dry, light snow from 12:00",
                 id="frost-ab"),
    pytest.param({h: FROST for h in range(6, 10)},
                 "leichter Schneefall bis 9:00, trocken ab 10:00",
                 "light snow until 9:00, dry from 10:00", id="frost-bis"),
    pytest.param({h: WARM for h in range(10, 14)},
                 "leichter Regen 10:00–14:00", "light rain 10:00–14:00", id="waerme"),
    pytest.param({10: MILD_REGEN, 11: MILD_REGEN, 12: MILD_SCHNEE, 13: MILD_SCHNEE},
                 "leichter Niederschlag 10:00–14:00", "light precipitation 10:00–14:00",
                 id="gemischt"),
    pytest.param({10: FROST_MITTEL, 11: (63, 3.0, 3.0)},
                 "mäßiger Niederschlag 10:00–12:00", "moderate precipitation 10:00–12:00",
                 id="gemischt-maessig"),
    pytest.param({10: FROST_STARK, 11: (65, 12.0, 3.0)},
                 "starker Niederschlag 10:00–12:00", "heavy precipitation 10:00–12:00",
                 id="gemischt-stark"),
    pytest.param({10: MILD_EISREGEN, 11: MILD_SCHNEE},
                 "leichter Niederschlag 10:00–12:00", "light precipitation 10:00–12:00",
                 id="eisregen-und-schnee"),
    pytest.param({10: MILD_EISREGEN, 11: MILD_REGEN},
                 "leichter Regen 10:00–12:00", "light rain 10:00–12:00",
                 id="eisregen-und-regen"),
    pytest.param({10: FROST, 11: (None, 0.6, -9.0)},
                 "leichter Schneefall 10:00–12:00", "light snow 10:00–12:00",
                 id="schnee-und-unbekannt"),
    pytest.param({h: (None, 0.6, -9.0) for h in (10, 11)},
                 "leichter Regen 10:00–12:00", "light rain 10:00–12:00", id="unbekannt"),
    pytest.param({7: SPUR_REGEN, 10: FROST, 11: FROST},
                 "leichter Schneefall 10:00–12:00", "light snow 10:00–12:00",
                 id="regenspur-ausserhalb"),
    pytest.param({h: SPUR_SCHNEE for h in range(10, 14)},
                 "leichter Schneefall", "light snow", id="nur-schneespuren"),
]


def _trip_mail_satz(abruf, nass: dict[int, tuple], lang: str, art=None) -> tuple[str, str]:
    """Echter Abruf -> echte Trip-Mail; liefert (Satz im Klartext, HTML-Text)."""
    from app.metric_catalog import build_default_display_config
    from output.renderers.trip_report import TripReportFormatter

    reihe = abruf([nass.get(h, TROCKEN) for h in range(24)])
    punkte = [dp for dp in reihe.data if 6 <= _stunde(dp) < 18]
    for dp in punkte:
        if dp.ts.tzinfo is None:
            dp.ts = dp.ts.replace(tzinfo=timezone.utc)
        if art is not None and _stunde(dp) in nass:
            dp.precip_type = art
    dc = build_default_display_config()
    for mc in dc.metrics:
        mc.enabled = mc.metric_id in {"temperature", "precipitation"}
    bericht = TripReportFormatter().format_email(
        [_seg_mit(punkte)], "Fix 3877", "morning", display_config=dc,
        stage_name="Testetappe", tz=UTC, lang=lang)
    saetze = [z for z in bericht.email_plain.splitlines()
              if z.startswith("Testetappe: ") and "°C, " in z]
    assert len(saetze) == 1, bericht.email_plain
    text = unescape(re.sub(r"<[^>]+>", " ", bericht.email_html))
    return saetze[0].split("°C, ", 1)[1], re.sub(r"\s+", " ", text)


@pytest.mark.parametrize("nass,satz_de,satz_en", SATZ_FAELLE)
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_trip_mail_satz_nennt_die_art(abruf, nass, satz_de, satz_en, lang):
    erwartet = satz_de if lang == "de" else satz_en
    satz, html = _trip_mail_satz(abruf, nass, lang)
    assert satz == erwartet
    assert f"°C, {erwartet}" in html, html[:1500]
    if "Regen" not in satz_de:
        # Als Name der Menge ("Regen ges. 2.4 mm") bleibt das Wort erlaubt,
        # als Art des Niederschlags steht es nirgends in der Mail.
        assert not re.search(r"(leichter|mäßiger|starker) Regen|(light|moderate|heavy) rain",
                             html), html[:1500]


@pytest.mark.parametrize("lang,erwartet", [
    ("de", "leichter Niederschlag 10:00–12:00"), ("en", "light precipitation 10:00–12:00")])
def test_ac8_trip_mail_satz_bei_schneeregen(abruf, lang, erwartet):
    """``MIXED`` liefert nur das GeoSphere-Modell, daher hier gesetzt."""
    satz, html = _trip_mail_satz(
        abruf, {10: MILD_REGEN, 11: MILD_REGEN}, lang, art=PrecipType.MIXED)
    assert satz == erwartet
    assert f"°C, {erwartet}" in html


# --- AC-9: MCP-Wetterausgabe und Vergleichs-API -------------------------------

@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from api.main import app

    return TestClient(app)


def test_ac9_mcp_wetter_nennt_schneecode(wetterdienst, client):
    wetterdienst(_wetter([(61, 1.0, -10.0)] * 24))
    start = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=8, minute=0, second=0, microsecond=0)
    resp = client.get("/api/_internal/mcp/wetter", params={
        "lat": _ORT.latitude, "lon": _ORT.longitude, "von": start.isoformat(),
        "bis": (start + timedelta(hours=2)).isoformat()})
    assert resp.status_code == 200, resp.text
    assert [(s["wmo_code"], s["precip_type"]) for s in resp.json()["stunden"]] == [
        (71, "SNOW")] * 2


def test_ac9_vergleichs_api_nennt_schneecode(wetterdienst, client, monkeypatch):
    import app.loader as loader_mod
    from app.user import SavedLocation

    ort = SavedLocation(id="frostort", name="Frostort", lat=_ORT.latitude,
                        lon=_ORT.longitude, elevation_m=1800)
    monkeypatch.setattr(loader_mod, "load_all_locations", lambda *a, **k: [ort])
    wetterdienst(_wetter([(61, 1.0, -10.0)] * 24))
    morgen = (datetime.now(timezone.utc) + timedelta(days=1)).date()
    resp = client.get("/api/compare", params={
        "location_ids": "frostort", "user_id": "tester-3877",
        "target_date": morgen.isoformat()})
    assert resp.status_code == 200, resp.text
    stunden = resp.json()["locations"][0].get("hourly")
    assert stunden, resp.json()["locations"][0]
    assert {s["wmo_code"] for s in stunden} == {71}


# --- AC-10: Idempotenz und Offline-Datenquelle --------------------------------

def test_ac10_zweiter_lauf_aendert_nichts():
    punkte = [_punkt(t2m_c=t, precip_1h_mm=1.0, wmo_code=c, precip_type=a)
              for t, codes, a in ((-10.0, FROST_CODES, RAIN), (8.0, WAERME_CODES, SNOW))
              for c, _ziel in codes]
    reihe = _anwenden(*punkte)
    einmal = copy.deepcopy(reihe.data)
    assert [dp.wmo_code for dp in einmal] == [z for _q, z in FROST_CODES + WAERME_CODES]
    assert _anwenden(*reihe.data).data == einmal


def test_ac10_offline_quelle_wie_live_quelle(monkeypatch, tmp_path):
    from providers.base import get_provider

    stunden = [(61, -10.0, "RAIN"), (73, 8.0, "SNOW"), (61, 3.0, "RAIN"),
               (66, -10.0, "FREEZING_RAIN")]
    daten = {"data": [{"t2m_c": t, "wmo_code": c, "precip_1h_mm": 1.0, "precip_type": a}
                      for c, t, a in stunden]}
    for name in ("innsbruck", "stubai", "zillertal"):
        Path(tmp_path, f"{name}.json").write_text(json.dumps(daten))
    monkeypatch.setenv("GZ_TEST_FIXTURE_DIR", str(tmp_path))
    reihe = get_provider("openmeteo").fetch_forecast(
        Location(latitude=47.27, longitude=11.40, name="Innsbruck"))
    assert [(dp.wmo_code, dp.precip_type) for dp in reihe.data] == [
        (71, SNOW), (63, RAIN), (61, RAIN), (66, FREEZING)]
