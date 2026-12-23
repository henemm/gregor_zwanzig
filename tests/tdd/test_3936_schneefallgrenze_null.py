"""#3936: Eine Schneefallgrenze von 0 heisst ueberall "kein Wert" (ADR-0127).

SPEC: docs/specs/fast/fix-3936-schneefallgrenze-null.md (AC-1 bis AC-7).

Geprueft wird an der fertigen Ausgabe: Orte-Mail ueber ``render_compare_email``,
Trip-Ausblick ueber den echten Zeitplaner-Zeilenbau mit Tageswerten aus dem
echten ``SegmentWeatherService`` (nur der Wetteranbieter ist gestellt), alle
Trip-Kanaele ueber den echten ``NotificationService``, der Alarm ueber den
echten ``WeatherChangeDetectionService`` und die Pruefer ueber ihr
``validate_message``. Kachel, Trip-Stundentabelle, Telegram und SMS bei 0 deckt
``test_3926_schalter_grenzen.py``.

Farben von Hand, Vorlage allgemein bei 1800 m: gelb < 2100, orange < 1800,
rot < 1500. 1500 m ist also orange, 2900 m ungefaerbt, 0 m rot.

Bruchwerte: 0,4 m wird als 0 angezeigt und ist deshalb ebenfalls "kein Wert".

Kein ``Mock()``/``patch()``/``MagicMock``, feste Daten statt "heute".
"""
from __future__ import annotations

import dataclasses
import functools
import json
import re
from datetime import date, datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from tests.helpers.vergleichs_mail_fixture import _dp
from tests.tdd import test_2799_s7b2d1_orte as orte
from tests.tdd import test_2799_s7b2d2_orte_html as orte_html
from tests.tdd import test_2799_s7b2e_ausblick as ausblick
from tests.tdd import test_3926_schalter_grenzen as grenzen
from tests.tdd.test_2799_s7a1_ampel_ableitung import ZELLE_BG
from tests.tdd.test_2799_s7a2_ampel_aktivierung import _orte_stunden, _spalte

FZ, SL = "freezing_level", "snowfall_limit"
STUNDEN = range(8, 17)
STRICH = "–"
#: Werte, die gerundet 0 ergeben und damit "kein Wert" sind.
NULLWERTE = pytest.mark.parametrize("null", [0, 0.4], ids=["0", "0.4"])


def _verlauf(basis, **je_stunde) -> dict:
    """Wert je Stunde 8 bis 16; Abweichungen als ``h10=0``."""
    return {h: basis for h in STUNDEN} | {int(k[1:]): w for k, w in je_stunde.items()}


# ---------------------------------------------------------------------------
# Helfer: Orte-Mail
# ---------------------------------------------------------------------------

def _ort(*, sl: dict, fz: dict | None = None, hoehe: float | None = 1800, name: str = "Grat"):
    """Ort mit demselben Verlauf am Zieltag (Stundentabelle) und am Folgetag
    (Ausblick), Stunden in Ortszeit (Europe/Vienna, CET)."""
    fz = fz or _verlauf(2800)
    ort = orte._ort(name, hoehe, fz=fz, sl=sl, ort_id=f"s3936-{name}")
    ort.outlook_hourly_data = [
        _dp(datetime(2026, 10, 30, h - 1, 0), 0, h, freezing_level_m=fz[h], snowfall_limit_m=sl[h])
        for h in STUNDEN]
    return ort


def _orte_mail(ort, teil: str, lang: str = "de", *weitere) -> tuple[str, str]:
    """(HTML, Klartext) der Orte-Mail; ``teil``: "ausblick" oder "stunden"
    (getrennt, weil beide Tabellen dieselben Spaltenkoepfe tragen)."""
    from app.profile import ActivityProfile
    from output.renderers.comparison import render_compare_email

    with freeze_time(orte_html.JETZT_UTC):
        return render_compare_email(
            orte._ergebnis(ort, *weitere), profile=ActivityProfile.WANDERN,
            enabled_metrics=list(orte_html.ZEILEN),
            hourly_metrics=["t2m_c", "freezing_level_m", "snowfall_limit_m"],
            hourly_enabled=teil == "stunden", outlook_enabled=teil == "ausblick",
            outlook_metrics=[FZ, SL], preset_name="S3936", lang=lang,
            preset=orte_html._preset([ort, *weitere]))


def _orte_ausblick(ort) -> tuple[list[tuple[str, str | None]], list[str]]:
    """[(Text, Stufe) Nullgrad, Schneefall] im HTML und [Text, Text] im Klartext."""
    html, plain = _orte_mail(ort, "ausblick")
    (html_zeile,), (text_zeile,) = ausblick._html_zeilen(html), ausblick._klartext_zeilen(plain)
    return html_zeile, text_zeile


def _klartext_stunden(plain: str, kuerzel: str) -> dict[str, str]:
    """{Stunde: Zelltext} der Spalte ``kuerzel`` in den Klartext-Stundenzeilen."""
    zeilen = {}
    for zeile in plain.splitlines():
        m = re.match(rf"\s*(\d\d)(?::00)?\s.*?{re.escape(kuerzel)} (\S+)", zeile)
        if m:
            zeilen[m.group(1)] = m.group(2)
    assert len(zeilen) >= 8, f"Vorbedingung: Stundenzeilen mit {kuerzel}: {plain}"
    return zeilen


# ---------------------------------------------------------------------------
# Helfer: gestellter Wetteranbieter, echte Tageswerte
# ---------------------------------------------------------------------------

class _Anbieter:
    """Netzfreier Wetteranbieter: voller UTC-Tag mit Schneefallgrenze je Stunde
    (ausserhalb von 8 bis 16 Uhr 2900 m)."""

    name = "openmeteo"

    def __init__(self, sl: dict, fz: float = 2800):
        self._sl, self._fz = sl, fz

    def fetch_forecast(self, location, start=None, end=None,
                       enrich_ensemble: bool = True, enrich_snow: bool = True):
        from app.models import ForecastDataPoint, ForecastMeta, NormalizedTimeseries, Provider

        tag = start.replace(hour=0, minute=0, second=0, microsecond=0)
        return NormalizedTimeseries(
            meta=ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0,
                              run=tag, interp="grid_point"),
            data=[ForecastDataPoint(ts=tag + timedelta(hours=h), t2m_c=10.0, wind10m_kmh=10.0,
                                    gust_kmh=20.0, precip_1h_mm=0.0, freezing_level_m=self._fz,
                                    snowfall_limit_m=self._sl.get(h, 2900)) for h in range(24)])


def _abruf(tag: date, sl: dict, fz: float = 2800):
    """``SegmentWeatherData`` 8 bis 17 Uhr UTC aus dem echten Segment-Dienst:
    der Tageswert entsteht dort aus den Stundenwerten."""
    from app.models import GPXPoint, TripSegment
    from services.segment_weather import SegmentWeatherService
    from services.weather_cache import WeatherCacheService

    segment = TripSegment(
        segment_id=1, start_point=GPXPoint(lat=46.6, lon=12.8, elevation_m=1200.0),
        end_point=GPXPoint(lat=46.7, lon=12.9, elevation_m=1800.0),
        start_time=datetime(tag.year, tag.month, tag.day, 8, tzinfo=timezone.utc),
        end_time=datetime(tag.year, tag.month, tag.day, 17, tzinfo=timezone.utc),
        duration_hours=9.0, distance_km=10.0, ascent_m=600.0, descent_m=0.0)
    daten = SegmentWeatherService(
        _Anbieter(sl, fz), cache=WeatherCacheService()).fetch_segment_weather(segment)
    assert not daten.has_error, daten.error_message
    return daten


def _trip_ausblick(sl: dict, fz: float = 2800) -> tuple[list, list, str]:
    """Etappe mit hoechster Stelle 1800 m: Stundenwerte -> Tageswert -> Ausblick
    -> fertiges Briefing. Rueckgabe wie ``_orte_ausblick``, dazu die
    Telegram-Nachricht des Ausblicks."""
    from app.models import OutlookState
    from services.trip_report_scheduler import TripReportSchedulerService

    class _GestelltesWetter(TripReportSchedulerService):
        def _convert_trip_to_segments(self, trip, target_date):
            return [target_date]

        def _fetch_weather(self, segments, provider=None):
            return [_abruf(segments[0], sl, fz)]

        def _enrich_ensemble_for_trip(self, trip, weather_data):
            return None

    trip = ausblick._trip((1200, 1800))
    ergebnis = _GestelltesWetter.nur_ableitung("de")._build_stage_trend(
        trip, ausblick.HEUTE, now_utc=ausblick.JETZT, tz=ausblick.UTC, report_type="evening")
    assert ergebnis.state == OutlookState.FOUND, f"Vorbedingung: Ausblick ({ergebnis.state})"
    bericht = ausblick._bericht(trip, ergebnis.rows, "de")
    (html_zeile,) = ausblick._html_zeilen(bericht.email_html)
    (text_zeile,) = ausblick._klartext_zeilen(bericht.email_plain)
    return html_zeile, text_zeile, ausblick._telegram_bubble(bericht)


# ---------------------------------------------------------------------------
# AC-1 und AC-2: die Stunde ohne Wert verdeckt die kritische Stunde nicht
# ---------------------------------------------------------------------------

@NULLWERTE
def test_ac1_orte_ausblick_nennt_die_echte_schneefallgrenze_orange(null):
    html, plain = _orte_ausblick(_ort(sl=_verlauf(2900, h10=null, h12=1500)))
    assert html[1] == ("1500 m", "orange"), html
    assert plain[1] == "1500 m", plain


@NULLWERTE
def test_ac2_trip_ausblick_aus_stundenwerten_nennt_die_echte_grenze_orange(null):
    html, plain, telegram = _trip_ausblick(_verlauf(2900, h10=null, h12=1500))
    assert html[1] == ("1500 m", "orange"), html
    assert plain[1] == "1500 m", plain
    assert "1500" in telegram, telegram


# ---------------------------------------------------------------------------
# AC-3: ohne jeden Wert steht ein Strich, nie gefaerbt
# ---------------------------------------------------------------------------

@NULLWERTE
def test_ac3_trip_ausblick_ohne_wert_strich_ungefaerbt(null):
    html, plain, _telegram = _trip_ausblick(_verlauf(null))
    assert html[1] == (STRICH, None), html
    assert plain[1] == STRICH, plain


@NULLWERTE
def test_ac3_orte_ausblick_ohne_wert_strich_ungefaerbt(null):
    html, plain = _orte_ausblick(_ort(sl=_verlauf(null)))
    assert html[1] == (STRICH, None), html
    assert plain[1] == STRICH, plain


@NULLWERTE
def test_ac3_orte_stundentabelle_ohne_wert_strich_ungefaerbt(null):
    html, plain = _orte_mail(_ort(sl=_verlauf(null)), "stunden")
    zellen = {z["SnowL"] for z in _orte_stunden(html)}
    assert {text for text, _stufe in zellen} == {STRICH}
    if null == 0:  # Bruchwerte: nur der Text (Spec, Klarstellungen)
        assert {stufe for _text, stufe in zellen} == {"ungetoent"}
    assert set(_klartext_stunden(plain, "SnowL").values()) == {STRICH}


@NULLWERTE
def test_ac3_orte_stundentabelle_nur_die_stunde_ohne_wert_ist_strich(null):
    html, plain = _orte_mail(_ort(sl=_verlauf(2900, h10=null, h12=1500)), "stunden")
    stunden = {z["Zeit"][0]: z["SnowL"] for z in _orte_stunden(html)}
    assert stunden["10"][0] == STRICH, stunden
    if null == 0:  # Bruchwerte: nur der Text (Spec, Klarstellungen)
        assert stunden["10"][1] == "ungetoent", stunden
    assert stunden["12"] == ("1500", "orange"), stunden
    klar = _klartext_stunden(plain, "SnowL")
    assert (klar["10"], klar["12"], klar["13"]) == (STRICH, "1500", "2900"), klar


# ---------------------------------------------------------------------------
# AC-4: die Nullgradgrenze von 0 m bleibt ein echter Wert (Regressionsschutz)
# ---------------------------------------------------------------------------

def test_ac4_nullgrad_null_in_beiden_ausblicken_echter_wert_rot():
    html, plain, _telegram = _trip_ausblick(_verlauf(2900), fz=0)
    assert (html[0], plain[0]) == (("0 m", "red"), "0 m")
    html, plain = _orte_ausblick(_ort(sl=_verlauf(2900), fz=_verlauf(0)))
    assert (html[0], plain[0]) == (("0 m", "red"), "0 m")


def test_ac4_nullgrad_null_in_der_orte_stundentabelle_echter_wert_rot():
    html, plain = _orte_mail(_ort(sl=_verlauf(2900), fz=_verlauf(0)), "stunden")
    assert {z["0°Line"] for z in _orte_stunden(html)} == {("0", "red")}
    assert set(_klartext_stunden(plain, "0°Line").values()) == {"0"}


# ---------------------------------------------------------------------------
# AC-5: Aenderungsalarm
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("frueher, jetzt, gemeldet", [
    (_verlauf(2400), _verlauf(2400, h10=0), []),
    (_verlauf(2400), _verlauf(2400, h10=0.4), []),
    (_verlauf(2400), _verlauf(0), []),
    (_verlauf(2400, h10=0), _verlauf(2400), []),
    (_verlauf(0), _verlauf(2400), []),
    (_verlauf(2400), _verlauf(2100), [("snowfall_limit_m", 2400.0, 2100.0)]),
    (_verlauf(2400, h10=0), _verlauf(2100, h11=0), [("snowfall_limit_m", 2400.0, 2100.0)]),
], ids=["eine-stunde-0", "eine-stunde-0.4", "lauter-0", "frueher-eine-stunde-0",
        "frueher-lauter-0", "echte-aenderung", "echte-aenderung-neben-0"])
def test_ac5_aenderungsalarm_nur_bei_echter_aenderung(frueher, jetzt, gemeldet):
    """Schwelle der Schneefallgrenze: 200 m (Katalog)."""
    from services.weather_change_detection import WeatherChangeDetectionService

    alarm = WeatherChangeDetectionService.from_display_config(ausblick._dc())
    aenderungen = alarm.detect_changes(_abruf(ausblick.HEUTE, frueher), _abruf(ausblick.HEUTE, jetzt))
    assert [(a.metric, a.old_value, a.new_value) for a in aenderungen] == gemeldet


# ---------------------------------------------------------------------------
# AC-6: gerundet, in allen Kanaelen dieselbe Zahl
# ---------------------------------------------------------------------------

def test_ac6_bruchwert_in_allen_trip_kanaelen_gerundet(monkeypatch):
    """Um 9 Uhr 2399,6 m, um 14 Uhr 2899,6 m, sonst 2850 m, hoechste Stelle
    2400 m: beide Enden der Spanne werden gerundet."""
    je_stunde = {9: 2399.6, 14: 2899.6}
    aus = grenzen._briefing(monkeypatch, hoehe=2400,
                            **grenzen._verlauf(2850, 2850, je_stunde, je_stunde))
    for metrik, name in ((FZ, "0°-Linie"), (SL, "Schneefallgrenze")):
        soll = f"{name} 2.400–2.900 m · 09:00"
        assert grenzen._kachel(aus, metrik)[0] == soll
        assert grenzen._klartextzeile(aus, metrik) == soll
        assert _spalte(aus["html"], grenzen.SPALTE[metrik])["09"][0] == "2400", metrik
    assert all("2400 – 2900 m" in z for z in grenzen._blick(aus)), grenzen._blick(aus)
    for kanal in ("sms", "premium_sms"):
        assert orte._token(aus[kanal], "FZ") == "FZ2400@9", aus[kanal]
        assert orte._token(aus[kanal], "SL") == "SL2400", aus[kanal]
    for kanal in ("html", "plain", "alles", "sms", "premium_sms"):
        assert not re.search(r"2\.?399", aus[kanal]), f"abgeschnittene Hoehe in {kanal}"


# ---------------------------------------------------------------------------
# AC-7: die Mail-Pruefer melden einen getoenten Strich
# ---------------------------------------------------------------------------

#: Sprache, Hoehe (``None`` = unbekannt), Farbe: ungetoent nie, getoent immer ein Befund.
LAGEN = pytest.mark.parametrize(
    "lang, hoehe, stufe",
    [("de", 2400, "red"), ("en", 2400, "red"), ("de", None, "red"), ("de", 2400, "yellow")],
    ids=["de", "en", "ohne-hoehe", "gelb"])


@LAGEN
@pytest.mark.parametrize("metrik, kein_wert", [(SL, 0), (FZ, None)], ids=[SL, FZ])
def test_ac7_trip_pruefer_meldet_getoenten_strich(
        monkeypatch, metrik, kein_wert, lang, hoehe, stufe):
    aus = grenzen._briefing(monkeypatch, hoehe=hoehe, lang=lang, freezing_level_m=2850,
                            snowfall_limit_m=2850, stunden={10: {f"{metrik}_m": kein_wert}})
    spalte = grenzen.SPALTE[metrik]
    assert _spalte(aus["html"], spalte)["10"] == (STRICH, "ungetoent")
    assert grenzen._trip_pruefen(aus) == (True, []), "ungetoenter Strich ist kein Befund"

    getoent = grenzen._zelle_toenen(aus["html"], spalte, "10", stufe)
    assert _spalte(getoent, spalte)["10"] == (STRICH, stufe), "Testaufbau: Strich getoent"
    _ok, fehler = grenzen._trip_pruefen(aus, html=getoent)
    treffer = [f for f in fehler if f"'{spalte}'" in f and "10:00" in f]
    assert len(treffer) == 1 and STRICH in treffer[0], f"getoenter Strich nicht gemeldet: {fehler}"


@pytest.mark.parametrize("metrik, kein_wert", [(SL, 0), (FZ, None)], ids=[SL, FZ])
def test_ac7_trip_pruefer_meldet_getoenten_strich_im_zweiten_segment(monkeypatch, metrik, kein_wert):
    """Zwei Etappenteile (8 bis 12 und 12 bis 16 Uhr), der Strich um 14 Uhr
    steht nur in der zweiten Stundentabelle."""
    from services.notification_service import NotificationService

    senden = NotificationService.send_trip_report

    def mit_zweitem_segment(dienst, anfrage):
        (erstes,) = anfrage.segment_weather
        teil = dataclasses.replace(
            erstes.segment, segment_id=2, start_time=erstes.segment.end_time,
            end_time=erstes.segment.end_time + timedelta(hours=4))
        zweites = dataclasses.replace(erstes, segment=teil)
        return senden(dienst, dataclasses.replace(anfrage, segment_weather=[erstes, zweites]))

    monkeypatch.setattr(NotificationService, "send_trip_report", mit_zweitem_segment)
    aus = grenzen._briefing(monkeypatch, hoehe=2400, freezing_level_m=2850, snowfall_limit_m=2850,
                            stunden={14: {f"{metrik}_m": kein_wert}})
    spalte = grenzen.SPALTE[metrik]
    stunden = [[orte_html._text(z) for z in re.findall(r"<tr\b[^>]*>\s*<td\b[^>]*>(.*?)</td>", t, re.DOTALL)]
               for t in re.findall(r"<table\b.*?</table>", aus["html"], re.DOTALL)
               if f'data-label="{spalte}"' in t]
    # Je Segment dieselben Stunden (die Mail traegt jede Tabelle doppelt), zuletzt die Nacht.
    etappen = list(dict.fromkeys(tuple(s) for s in stunden))[:2]
    assert ["14" in s for s in etappen] == [False, True], f"Vorbedingung: 14 Uhr in Tabelle 2: {stunden}"
    assert grenzen._trip_pruefen(aus) == (True, []), "ungetoenter Strich ist kein Befund"

    getoent = grenzen._zelle_toenen(aus["html"], spalte, "14", "red")
    _ok, fehler = grenzen._trip_pruefen(aus, html=getoent)
    treffer = [f for f in fehler if f"'{spalte}'" in f and "14:00" in f]
    assert len(treffer) == 1 and STRICH in treffer[0], f"getoenter Strich nicht gemeldet: {fehler}"


@pytest.mark.parametrize("metrik, kein_wert", [(SL, 0), (FZ, None)], ids=[SL, FZ])
def test_ac7_trip_pruefer_ungetoenter_strich_in_einfacher_darstellung(monkeypatch, metrik, kein_wert):
    """Alle Groessen auf Einfach (Ampelpunkte, Woerter): kein Befund zu den Grenzen."""
    einfach = {m: {"email": "simplified", "telegram": "simplified"}
               for m in grenzen.tripmail.FOLGE_S7B2B}
    monkeypatch.setattr(grenzen, "_daten", functools.partial(grenzen._daten, formate=einfach))
    aus = grenzen._briefing(monkeypatch, hoehe=2400, freezing_level_m=2850, snowfall_limit_m=2850,
                            stunden={10: {f"{metrik}_m": kein_wert}})
    assert "border-radius:50%" in aus["html"].replace(" ", ""), "Vorbedingung: Ampelpunkte"
    assert _spalte(aus["html"], grenzen.SPALTE[metrik])["10"] == (STRICH, "ungetoent")
    _ok, fehler = grenzen._trip_pruefen(aus)
    assert not [f for f in fehler if any(sp in f for sp in grenzen.SPALTE.values())], fehler


def _orte_ohne_wert(metrik: str, hoehe: float | None):
    """Ort ohne jeden Wert der Grenze ``metrik``."""
    ohne = {h: None for h in STUNDEN}
    if metrik == SL:
        return _ort(sl=_verlauf(0), hoehe=hoehe)
    return _ort(sl=_verlauf(2900), fz=ohne, hoehe=hoehe)


def _stunden_konfig(*orte_liste) -> dict:
    konfig = orte_html._konfig(list(orte_liste))
    konfig["preset"]["hourly_enabled"] = True
    return konfig


@LAGEN
@pytest.mark.parametrize("metrik", [SL, FZ])
def test_ac7_orte_pruefer_meldet_getoenten_strich_der_uebersicht(metrik, lang, hoehe, stufe):
    ort = _orte_ohne_wert(metrik, hoehe)
    html, plain = orte_html._mail(ort, lang=lang)
    label, konfig = orte.LABEL[(lang, metrik)], orte_html._konfig([ort])
    assert orte_html._zeile(html, lang, metrik) == [(STRICH, None)]
    assert orte_html._pruefe(html, plain, lang, konfig)[:2] == (True, [])

    getoent = orte_html._zelle_umschreiben(html, label, 0, bg=ZELLE_BG[stufe])
    assert orte_html._zeile(getoent, lang, metrik) == [(STRICH, stufe)], "Testaufbau"
    _ok, fehler, _w = orte_html._pruefe(getoent, plain, lang, konfig)
    assert any(label in f for f in fehler), f"getoenter Strich nicht gemeldet: {fehler}"


def _strich_toenen(html: str, spalte: str, stufe: str = "red", ort_nr: int = 1) -> str:
    """Strich der Spalte in der ersten Zeile der Stundentabelle von Ort ``ort_nr`` toenen."""
    for tab in re.finditer(r"<table\b[^>]*>(?:(?!<table\b).)*?</table>", html, re.DOTALL):
        koepfe = [orte_html._text(k) for k in re.findall(r"<th\b[^>]*>(.*?)</th>", tab.group(), re.DOTALL)]
        if spalte not in koepfe:
            continue
        ort_nr -= 1
        if ort_nr:
            continue
        zellen = list(re.finditer(r'<td\b[^>]*?style="([^"]*)"[^>]*>(.*?)</td>', tab.group(), re.DOTALL))
        zelle = zellen[koepfe.index(spalte)]
        assert orte_html._text(zelle.group(2)) == STRICH, "Testaufbau: Strich in der ersten Zeile"
        stil = f"background:{ZELLE_BG[stufe]};" + re.sub(r"background:[^;\"]*;?", "", zelle.group(1))
        a, b = tab.start() + zelle.start(1), tab.start() + zelle.end(1)
        return html[:a] + stil + html[b:]
    raise AssertionError(f"Testaufbau: Stundentabelle mit Spalte {spalte}")


@LAGEN
@pytest.mark.parametrize("metrik", [SL, FZ])
def test_ac7_orte_pruefer_meldet_getoenten_strich_der_stundentabelle(metrik, lang, hoehe, stufe):
    ort = _orte_ohne_wert(metrik, hoehe)
    html, plain = _orte_mail(ort, "stunden", lang)
    konfig, spalte = _stunden_konfig(ort), grenzen.SPALTE[metrik]
    assert orte_html._pruefe(html, plain, lang, konfig)[:2] == (True, [])

    _ok, fehler, _w = orte_html._pruefe(_strich_toenen(html, spalte, stufe), plain, lang, konfig)
    treffer = [f for f in fehler if f"'{spalte}'" in f]
    assert len(treffer) == 1 and STRICH in treffer[0], f"getoenter Strich nicht gemeldet: {fehler}"


@pytest.mark.parametrize("metrik", [SL, FZ])
def test_ac7_orte_pruefer_meldet_getoenten_strich_im_zweiten_ort(metrik):
    erster = _ort(sl=_verlauf(2900), name="Alm")
    zweiter = _orte_ohne_wert(metrik, 1800)
    html, plain = _orte_mail(erster, "stunden", "de", zweiter)
    konfig, spalte = _stunden_konfig(erster, zweiter), grenzen.SPALTE[metrik]
    assert orte_html._pruefe(html, plain, "de", konfig)[:2] == (True, [])

    getoent = _strich_toenen(html, spalte, ort_nr=2)
    _ok, fehler, _w = orte_html._pruefe(getoent, plain, "de", konfig)
    treffer = [f for f in fehler if f"'{spalte}'" in f]
    assert len(treffer) == 1 and "Ort 2 'Grat'" in treffer[0], f"zweiter Ort nicht gemeldet: {fehler}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac7_orte_pruefer_laesst_getoente_zahlen_neben_ungetoentem_strich_zu(lang):
    """Ort 1800 m, beide Grenzen meist orange, um 10 Uhr ohne Wert: kein Befund."""
    ort = _ort(sl=_verlauf(1500, h10=0), fz=_verlauf(1700, h10=None))
    html, plain = _orte_mail(ort, "stunden", lang)
    deutsch = {z["Zeit"][0]: z for z in _orte_stunden(_orte_mail(ort, "stunden")[0])}
    for spalte, zahl in (("SnowL", "1500"), ("0°Line", "1700")):
        assert deutsch["09"][spalte] == (zahl, "orange"), "Vorbedingung: Zahl getoent"
        assert deutsch["10"][spalte] == (STRICH, "ungetoent"), "Vorbedingung: Strich"
    assert orte_html._pruefe(html, plain, lang, _stunden_konfig(ort))[:2] == (True, [])


# ---------------------------------------------------------------------------
# Tageswerte abseits der Mails (Test Plan)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("werte, soll, stunde", [
    ([0, 1500, 2900], 1500, 9), ([0.4, 1500, 2900], 1500, 9), ([0, 0.4, 0], None, None)],
    ids=["0-neben-echten-werten", "0.4-neben-echten-werten", "lauter-0"])
def test_aggregation_schneefallgrenze_ohne_nullwerte(werte, soll, stunde):
    from app.models import ForecastDataPoint, ForecastMeta, NormalizedTimeseries, Provider
    from app.trip import AggregationConfig, Waypoint
    from services.aggregation import AggregationService, WaypointForecast

    reihe = NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.GEOSPHERE, model="TEST", grid_res_km=1.0),
        data=[ForecastDataPoint(ts=datetime(2026, 7, 10, 8 + i), t2m_c=1.0, snowfall_limit_m=w)
              for i, w in enumerate(werte)])
    punkt = Waypoint(id="G1", name="Gipfel", lat=47.0, lon=11.0, elevation_m=1800)
    tag = AggregationService(AggregationConfig()).aggregate([WaypointForecast(punkt, reihe)])
    assert tag.snowfall_limit.value == soll
    assert getattr(tag.snowfall_limit.source_time, "hour", None) == stunde


@pytest.mark.parametrize("sl, soll", [
    (_verlauf(2900, h10=0, h12=1500), 1500), (_verlauf(0), None)],
    ids=["0-neben-echten-werten", "lauter-0"])
def test_mitgeschriebene_vorhersage_ohne_nullwert(sl, soll):
    """Der echte Abruf schreibt seine Tageswerte in die Diagnosedatei."""
    from app.loader import get_data_root
    from services import forecast_capture

    forecast_capture.reset_capture_state()
    try:
        with freeze_time("2026-07-10T05:00:00+00:00"):
            _abruf(ausblick.HEUTE, sl)
    finally:
        forecast_capture.reset_capture_state()
    datei = get_data_root() / "diagnostics" / "forecast_capture_2026-07-10.jsonl"
    (zeile,) = [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines()]
    assert zeile["werte"]["snowfall_limit_m"] == soll
