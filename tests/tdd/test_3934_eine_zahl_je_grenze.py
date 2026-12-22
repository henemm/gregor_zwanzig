"""#3934 (S7b2f2c2): Nullgrad- und Schneefallgrenze nennen in jedem Kanal
dieselbe Zahl, bei Trips und bei Orten (ADR-0095).

SPEC: docs/specs/fast/feat-3934-eine-zahl-je-grenze.md (AC-2 bis AC-8; AC-1:
Bestandstests "ohne Patch" und Goldens).

Regel: der schaerfste Stundenwert des Tagesfensters, wenn er auf ganze Meter
gerundet gelb oder schlechter ist, sonst der kleinste (Gleichstand: frueheste
Stunde); ohne Stundenwerte der kleinste Tageswert. Schneefallgrenze: nur Werte
> 0. Ohne Bezugshoehe der kleinste Stundenwert ohne Stufe.

Grenzen bei 2400 m (relativ gespeichert, von Hand umgerechnet):
- Skitouren (hoch ist schlecht): Nullgrad gelb ab 2700, orange ab 3200, rot ab
  3900; Schneefall gelb ab 2400, orange ab 2700, rot ab 3200.
- Alpen-Trekking (tief ist schlecht): beide gelb < 2700, orange < 2400;
  rot Nullgrad < 2100, Schneefall < 1900.

Bis #3926 stehen beide Metriken nicht in ``AMPEL_LESER``; ``_aktiviert`` setzt
sie zur Laufzeit. Trips laufen ueber ``NotificationService`` (Helfer aus S7b2c),
Orte ueber die echten Orte-Renderer (Helfer aus S7b2d1/S7b2d2). Erwartete
Zahlen stehen von Hand im Test. Kein ``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import copy
import dataclasses
import re

import pytest

from tests.tdd import test_2799_s7b2c_telegram_sms as trip
from tests.tdd import test_2799_s7b2d1_orte as orte
from tests.tdd import test_2799_s7b2d2_orte_html as orte_html
from tests.tdd.test_2799_s7b2c_telegram_sms import _aktiviert, _lauf

SKI, ALPEN = "skitouren", "alpen-trekking"
PUNKT = {"yellow": "🟡", "orange": "🟠", "red": "🔴", None: None}


def _fz(je_stunde: dict) -> dict:
    return {h: {"freezing_level_m": w} for h, w in je_stunde.items()}


def _sl(je_stunde: dict) -> dict:
    return {h: {"snowfall_limit_m": w} for h, w in je_stunde.items()}


def _pruefe_trip(aus: dict, *, fz: str, sl: int) -> None:
    """SMS, Premium-SMS und Telegram-Fuss: ``fz`` = "3300@9", ``sl`` in Metern."""
    for kanal in ("sms", "premium_sms"):
        assert trip._token(aus[kanal], "FZ") == f"FZ{fz}", (kanal, aus[kanal])
        assert trip._token(aus[kanal], "SL") == f"SL{sl}", (kanal, aus[kanal])
    soll = f"0°C-Grenze {fz.partition('@')[0]} m · Schneefallgrenze {sl} m"
    assert aus["fuss"] == soll, aus["fuss"]


def _pruefe_ort(ort, vorlage: str, *, fz: str, fz_stufe: str | None,
                sl: int, sl_stufe: str | None) -> None:
    """Alle Orte-Kanaele eines Ortes: Mail (HTML mit Toenung, Klartext,
    Kompakt), Telegram mit Ampelpunkt, SMS und Premium-SMS."""
    name, result = ort.location.name, orte._ergebnis(ort)
    ampel = {"template": vorlage}
    preset = orte_html._preset([ort], ampel)
    html, plain = orte_html._mail(ort, ampel=ampel)
    tg = orte._telegram(result, preset=preset)
    kompakt = orte._kompakt(result, preset=preset)
    zahl = {"freezing_level": fz.partition("@")[0], "snowfall_limit": str(sl)}
    stufe = {"freezing_level": fz_stufe, "snowfall_limit": sl_stufe}

    # SMS zuerst: dort weicht die Zahl heute ab.
    for premium in (False, True):
        teil = orte._sms_ortsteil(orte._sms(result, premium=premium, preset=preset), 1)
        assert orte._token(teil, "FZ") == f"FZ{fz}", (premium, teil)
        assert orte._token(teil, "SL") == f"SL{sl}", (premium, teil)
    for metrik in orte.RELATIV:
        text = f"{zahl[metrik]} m"
        assert orte_html._zeile(html, "de", metrik) == [(text, stufe[metrik])], metrik
        assert orte._klartext_zelle(plain, name, "de", metrik) == text, plain
        zelle = f"{orte.LABEL[('de', metrik)]} {text}"
        assert orte._telegram_punkt(tg, name, zelle) == PUNKT[stufe[metrik]], tg
    assert orte._kompakt_zellen(orte._kompakt_zeile(kompakt, name)) == (
        f"{zahl['freezing_level']} m", f"{sl} m"), kompakt
    orte._ohne_abstandstext(html, plain, tg, kompakt)


# ---------------------------------------------------------------------------
# AC-2: Trip, Vorlage Skitouren, Warnstufe -> schaerfster Stundenwert
# ---------------------------------------------------------------------------

def test_ac2_trip_skitouren_sms_premium_telegram_nennen_den_schaerfsten_wert(monkeypatch):
    """Nullgrad 3300 m um 9 Uhr (orange), 2500 m um 12 Uhr, sonst 2800 m.
    Schneefall 2750 m um 10 Uhr (orange), 2200 m um 11 Uhr, sonst 2300 m."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, vorlage=SKI, fz_aggr=2500, sl_aggr=2200,
                stunden={**_fz({9: 3300, 12: 2500}), **_sl({10: 2750, 11: 2200})},
                freezing_level_m=2800, snowfall_limit_m=2300)
    _pruefe_trip(aus, fz="3300@9", sl=2750)


def test_ac2_gleichstand_der_schaerfsten_stunden_nennt_die_frueheste(monkeypatch):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, vorlage=SKI, fz_aggr=2500, sl_aggr=2300,
                stunden=_fz({9: 3300, 12: 2500, 14: 3300}),
                freezing_level_m=2800, snowfall_limit_m=2300)
    _pruefe_trip(aus, fz="3300@9", sl=2300)


@pytest.mark.parametrize("draussen", [5, 17], ids=["vor-dem-fenster", "nach-dem-fenster"])
def test_ac2_schaerferer_wert_ausserhalb_des_tagesfensters_zaehlt_nicht(monkeypatch, draussen):
    """Tagesfenster 6 bis 15 Uhr: 4000 m (rot) davor bzw. danach zaehlt nicht."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, vorlage=SKI, fenster=(6, 15), fz_aggr=2500,
                sl_aggr=2300, freezing_level_m=2800, snowfall_limit_m=2300,
                stunden={**_fz({9: 3300, 12: 2500}),
                         draussen: {"freezing_level_m": 4000, "snowfall_limit_m": 3500}})
    _pruefe_trip(aus, fz="3300@9", sl=2300)


# ---------------------------------------------------------------------------
# AC-3: Ort, Vorlage Skitouren, Warnstufe
# ---------------------------------------------------------------------------

#: Derselbe Verlauf wie AC-2 in den Ortsstunden 08..16 Uhr.
FZ_AC2 = {h: 2800 for h in range(8, 17)} | {9: 3300, 12: 2500}
SL_AC2 = {h: 2300 for h in range(8, 17)} | {10: 2750, 11: 2200}


def test_ac3_ort_skitouren_alle_kanaele_nennen_den_schaerfsten_wert(monkeypatch):
    _aktiviert(monkeypatch)
    _pruefe_ort(orte._ort("Grat", 2400, fz=FZ_AC2, sl=SL_AC2), SKI,
                fz="3300@9", fz_stufe="orange", sl=2750, sl_stufe="orange")


# ---------------------------------------------------------------------------
# AC-4: Schneefallgrenze vor der Gehzeit, Alpen-Trekking
# ---------------------------------------------------------------------------

def test_ac4_schneefallgrenze_vor_der_gehzeit_ueberall_dieselbe_zahl(monkeypatch):
    """1200 m um 5 Uhr (Tagesfenster ab 4 Uhr, Gehzeit spaeter), Tageswert der
    Gehzeit 2280 m; 900 m um 2 Uhr liegt ausserhalb des Tagesfensters."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, vorlage=ALPEN, sl_aggr=2280,
                stunden=_sl({2: 900, 5: 1200}), freezing_level_m=2800, snowfall_limit_m=2280)
    blick = re.search(r"(?<!\S)SL (\d+)-(\d+)@05(?!\S)", aus["telegram"])
    assert blick and blick.groups() == ("1200", "2280"), (
        f"Vorbedingung: kritisches Ende 1200 m um 5 Uhr: {aus['telegram']!r}")
    _pruefe_trip(aus, fz="2800@4", sl=1200)


# ---------------------------------------------------------------------------
# Ausgefallene Etappenabschnitte: Fuss, SMS und Uebersicht aus denselben Stunden
# ---------------------------------------------------------------------------

def _zwei_abschnitte(*ausgefallen: int):
    """Umbau fuer ``_lauf``: Abschnitt 1 von 8 bis 10 Uhr, Abschnitt 2 von 10 bis
    12 Uhr; ``ausgefallen`` (1/2) wie im Abruf: ``has_error``, keine Daten."""
    from app.models import SegmentWeatherSummary
    from tests.tdd.test_2799_s7a1_ampel_ableitung import DAY, _utc

    def umbau(abschnitte: list) -> list:
        out = []
        for nr, (von, bis) in enumerate(((8, 10), (10, 12)), start=1):
            sd = copy.deepcopy(abschnitte[0])
            sd.segment = dataclasses.replace(
                sd.segment, segment_id=nr, start_time=_utc(DAY, von), end_time=_utc(DAY, bis))
            if nr in ausgefallen:
                sd.has_error, sd.error_message = True, "Zeitüberschreitung"
                sd.timeseries, sd.aggregated = None, SegmentWeatherSummary()
            out.append(sd)
        return out
    return umbau


@pytest.mark.parametrize("ausgefallen, fz, sl", [
    ((1,), "2300@11", 1800),    # Abschnitt 2 ab 10 Uhr: 5 Uhr hat keine Daten
    ((2,), "2000@5", 1200),     # Abschnitt 1 ab Fensterstart: 11 Uhr fehlt
    ((1, 2), "2800@12", 2280),  # nur die Nacht am Ziel ab Ankunft 12 Uhr
], ids=["erster", "letzter", "alle"])
def test_ausgefallener_abschnitt_alle_kanaele_dieselbe_zahl(monkeypatch, ausgefallen, fz, sl):
    """Beide Grenzen: 5 Uhr 2000/1200 m, 11 Uhr 2300/1800 m, sonst 2800/2280 m."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, umbau=_zwei_abschnitte(*ausgefallen),
                stunden={5: {"freezing_level_m": 2000, "snowfall_limit_m": 1200},
                         11: {"freezing_level_m": 2300, "snowfall_limit_m": 1800}},
                freezing_level_m=2800, snowfall_limit_m=2280)
    # Uebersicht "FZ 2300-2800@11": die Zahl ist ihr unteres Ende.
    for kuerzel, zahl in (("FZ", fz.partition("@")[0]), ("SL", str(sl))):
        blick = re.findall(rf"(?<!\S){kuerzel} (\d+)", aus["telegram"])
        assert blick[:1] == [zahl], (kuerzel, blick, aus["telegram"])
    trip_fuss = aus["fuss"].split(" · ")
    assert f"0°C-Grenze {fz.partition('@')[0]} m" in trip_fuss, aus["fuss"]
    assert f"Schneefallgrenze {sl} m" in trip_fuss, aus["fuss"]
    for kanal in ("sms", "premium_sms"):
        assert trip._token(aus[kanal], "FZ") == f"FZ{fz}", aus[kanal]
        assert trip._token(aus[kanal], "SL") == f"SL{sl}", aus[kanal]


# ---------------------------------------------------------------------------
# AC-1: Schalter AUS, Stellen, an denen neue und alte Regel auseinandergehen
# ---------------------------------------------------------------------------

def test_ac1_ohne_schalter_sms_behaelt_sl0_und_stunde_des_rohen_tiefstwerts(monkeypatch):
    """Tageswert 0 bleibt ``SL0``; 2500,4 m um 10 und 2499,6 m um 13 Uhr: heute
    zaehlt der ungerundete Tiefstwert, also 13 Uhr."""
    aus = _lauf(monkeypatch, hoehe=2400, sl_aggr=0, stunden=_fz({10: 2500.4, 13: 2499.6}),
                freezing_level_m=2800, snowfall_limit_m=2280)
    for kanal in ("sms", "premium_sms"):
        assert trip._token(aus[kanal], "SL") == "SL0", aus[kanal]
        assert trip._token(aus[kanal], "FZ") == "FZ2500@13", aus[kanal]


def test_fz_ohne_stundenwerte_nullform_bei_schalter_an(monkeypatch):
    """Der Fuss nennt den Tageswert, ``FZ`` bleibt ``FZ-`` (Known Limitations)."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, fz_aggr=2650, freezing_level_m=None,
                snowfall_limit_m=2280)
    assert aus["fuss"] == "0°C-Grenze 2650 m · Schneefallgrenze 2280 m", aus["fuss"]
    for kanal in ("sms", "premium_sms"):
        assert trip._token(aus[kanal], "FZ") == "FZ-", aus[kanal]


def test_fz_ohne_stundenwerte_mit_datenluecke_fragezeichen_bei_schalter_an(monkeypatch):
    from output.tokens.builder import build_token_line
    from output.tokens.dto import DailyForecast, MetricSpec, NormalizedForecast

    _aktiviert(monkeypatch)
    zeile = build_token_line(
        NormalizedForecast(days=(DailyForecast(has_data_gap=True),)),
        [MetricSpec(symbol="FZ")], report_type="evening", stage_name="E1",
        ampel=orte._ampel_ort(2400))
    assert [t.value for t in zeile.tokens if t.symbol == "FZ"] == ["?"], zeile


# ---------------------------------------------------------------------------
# AC-5: gruener Tag -> kleinster Stundenwert, frueheste Stunde
# ---------------------------------------------------------------------------

#: Vorlage -> (Nullgrad-Basis, -Tief, Schneefall-Basis, -Tief), alles gruen.
GRUEN = {ALPEN: (3000, 2750, 2950, 2720), SKI: (2650, 2500, 2380, 2200)}


@pytest.mark.parametrize("vorlage", [ALPEN, SKI])
def test_ac5_gruener_tag_trip_kleinster_stundenwert_frueheste_stunde(monkeypatch, vorlage):
    """Tiefstwert um 10 und 13 Uhr gleich -> 10 Uhr. Der Tageswert der
    Schneefallgrenze liegt hoeher und zaehlt neben Stundenwerten nicht."""
    _aktiviert(monkeypatch)
    fz_basis, fz_tief, sl_basis, sl_tief = GRUEN[vorlage]
    tief = {"freezing_level_m": fz_tief, "snowfall_limit_m": sl_tief}
    aus = _lauf(monkeypatch, hoehe=2400, vorlage=vorlage, fz_aggr=fz_basis, sl_aggr=sl_basis,
                stunden={10: tief, 13: tief},
                freezing_level_m=fz_basis, snowfall_limit_m=sl_basis)
    _pruefe_trip(aus, fz=f"{fz_tief}@10", sl=sl_tief)


@pytest.mark.parametrize("vorlage", [ALPEN, SKI])
def test_ac5_gruener_tag_ort_kleinster_stundenwert_ohne_farbe(monkeypatch, vorlage):
    _aktiviert(monkeypatch)
    fz_basis, fz_tief, sl_basis, sl_tief = GRUEN[vorlage]
    stunden = range(8, 17)
    ort = orte._ort("Grat", 2400, fz={h: fz_basis for h in stunden} | {10: fz_tief, 13: fz_tief},
                    sl={h: sl_basis for h in stunden} | {10: sl_tief, 13: sl_tief})
    _pruefe_ort(ort, vorlage, fz=f"{fz_tief}@10", fz_stufe=None, sl=sl_tief, sl_stufe=None)


# ---------------------------------------------------------------------------
# Rundung: die Stufe gehoert zur gezeigten, gerundeten Zahl
# ---------------------------------------------------------------------------

#: Hoechste Stelle 2400,4 m -> Nullgrad gelb ab 2700,4. 2700,45 m ist roh gelb,
#: gezeigt wuerden 2700 m, und die sind gruen -> Tiefstwert.
KNAPP_GELB = {9: 2700.45, 12: 2500}
#: Bei 2400 m orange ab 3200: 3199,6 m wird als 3200 m gezeigt und ist orange.
KNAPP_ORANGE = {9: 3199.6, 12: 2500}
#: Erst runden, dann waehlen: 2699,6 m ist roh gruen, zaehlt aber als 2700 m
#: (gelb) und geht dem tieferen gruenen Wert vor; nicht in der ersten Stunde.
ROH_GRUEN_GERUNDET_GELB = {10: 2699.6, 12: 2500}
#: 2500,4 und 2499,6 m sind beide 2500 m: Gleichstand, frueheste Stunde.
GLEICHSTAND_NACH_RUNDUNG = {10: 2500.4, 13: 2499.6}


@pytest.mark.parametrize("hoehe, verlauf, fz, stufe", [
    (2400.4, KNAPP_GELB, "2500@12", None),
    (2400, KNAPP_ORANGE, "3200@9", "orange"),
    (2400, ROH_GRUEN_GERUNDET_GELB, "2700@10", "yellow"),
    (2400, GLEICHSTAND_NACH_RUNDUNG, "2500@10", None),
], ids=["gerundet-gruen", "gerundet-orange", "roh-gruen-gerundet-gelb", "gleichstand-gerundet"])
def test_rundung_trip_und_ort_zahl_und_stufe_gehoeren_zusammen(
        monkeypatch, hoehe, verlauf, fz, stufe):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=hoehe, vorlage=SKI, fz_aggr=2500, sl_aggr=2300,
                stunden=_fz(verlauf), freezing_level_m=2600, snowfall_limit_m=2300)
    _pruefe_trip(aus, fz=fz, sl=2300)
    ort = orte._ort("Grat", hoehe, fz={h: 2600 for h in range(8, 17)} | verlauf,
                    sl={h: 2300 for h in range(8, 17)})
    _pruefe_ort(ort, SKI, fz=fz, fz_stufe=stufe, sl=2300, sl_stufe=None)


# ---------------------------------------------------------------------------
# AC-6: ohne bekannte Hoehe
# ---------------------------------------------------------------------------

def test_ac6_trip_ohne_hoehe_kleinster_stundenwert_ohne_hinweis(monkeypatch):
    """Verlauf wie AC-2, keine Hoehe: Tiefstwerte. Der Tageswert der
    Schneefallgrenze (2280 m) zaehlt neben Stundenwerten nicht."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=None, vorlage=SKI, fz_aggr=2500, sl_aggr=2280,
                stunden={**_fz({9: 3300, 12: 2500}), **_sl({10: 2750, 11: 2200})},
                freezing_level_m=2800, snowfall_limit_m=2300)
    trip._keine_relative_anzeige(aus)
    _pruefe_trip(aus, fz="2500@12", sl=2200)


def test_ac6_ort_ohne_hoehe_kleinster_stundenwert_ohne_stufe(monkeypatch):
    from output.renderers.comparison import _bezug_zelle

    _aktiviert(monkeypatch)
    ort = orte._ort("Ohne", None, fz=FZ_AC2, sl=SL_AC2)
    ampel = orte._ampel_ort(None, {"ampel": {"template": SKI}})
    assert _bezug_zelle(ort, "freezing_level", "de", ampel=ampel) == ("2500 m", None)
    assert _bezug_zelle(ort, "snowfall_limit", "de", ampel=ampel) == ("2200 m", None)
    _pruefe_ort(ort, SKI, fz="2500@12", fz_stufe=None, sl=2200, sl_stufe=None)


# ---------------------------------------------------------------------------
# AC-7: ohne Stundenwerte bzw. nur Werte <= 0
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("kanal", ["fuss", "sms", "premium_sms"])
@pytest.mark.parametrize("erstes, zweites", [(0, 2280), (2280, 0), (2280, 2500)],
                         ids=["0-und-2280", "2280-und-0", "2280-und-2500"])
def test_ac7_trip_ohne_stundenwerte_kleinster_positiver_tageswert(
        monkeypatch, erstes, zweites, kanal):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, sl_aggr=erstes, zweites_sl=zweites,
                freezing_level_m=2800, snowfall_limit_m=None)
    if kanal == "fuss":
        assert aus["fuss"] == "0°C-Grenze 2800 m · Schneefallgrenze 2280 m", aus["fuss"]
    else:
        assert re.findall(r"(?<!\S)SL\S*", aus[kanal]) == ["SL2280"], aus[kanal]


def test_ac7_ort_ohne_stundenwerte_tageswert_mit_stufe(monkeypatch):
    """Tageswert 2280 m bei 2400 m: orange (Vorlage Alpen-Trekking)."""
    _aktiviert(monkeypatch)
    ort = orte._ort("Grat", 2400, sl=None, fz={h: 2800 for h in range(8, 17)})
    ort.snowfall_limit_m = 2280
    _pruefe_ort(ort, ALPEN, fz="2800@8", fz_stufe=None, sl=2280, sl_stufe="orange")


def test_ac7_schneefallgrenze_nur_bis_0_entfaellt_in_allen_kanaelen(monkeypatch):
    from output.metric_format import NO_VALUE

    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, sl_aggr=-50, stunden=_sl({10: -50}),
                freezing_level_m=2800, snowfall_limit_m=0)
    assert aus["fuss"] == "0°C-Grenze 2800 m", aus["fuss"]
    for kanal in ("sms", "premium_sms"):
        assert trip._ohne_token(aus[kanal], "SL"), aus[kanal]

    ort = orte._ort("Grat", 2400, sl={h: 0 for h in range(8, 17)} | {13: -50})
    result = orte._ergebnis(ort)
    html, plain = orte_html._mail(ort)
    assert orte_html._zeile(html, "de", "snowfall_limit") == [(NO_VALUE, None)]
    assert orte._klartext_zelle(plain, "Grat", "de", "snowfall_limit") == NO_VALUE
    tg = orte._telegram(result)  # nur im Sammelsatz "Ohne Wert: ...", keine Wertzeile
    assert not [z for z in orte._telegram_zellen(tg, "Grat") if z.startswith("Schneefall")], tg
    for premium in (False, True):
        sms = orte._sms(result, premium=premium)
        assert trip._ohne_token(orte._sms_ortsteil(sms, 1), "SL"), sms


# ---------------------------------------------------------------------------
# AC-8: zwei Nutzer, gleiche Ortskennung, verschiedene Hoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("folge", ["ABA", "BAB"])
def test_ac8_zwei_nutzer_zahl_und_stufe_folgen_nur_der_eigenen_hoehe(monkeypatch, folge):
    """Nutzer A: 2400 m -> 3300 m orange. Nutzer B: 3200 m (gelb erst ab
    3500 m) -> Tiefstwert 2500 m, gruen. Schneefall bei beiden gruen 2300 m."""
    _aktiviert(monkeypatch)
    sl = {h: 2300 for h in range(8, 17)}
    hoehen = {"A": 2400, "B": 3200}
    soll = {"A": ("3300@9", "orange"), "B": ("2500@12", None)}
    for nutzer in folge:
        ort = orte._ort("Hof", hoehen[nutzer], fz=FZ_AC2, sl=sl, ort_id="gemeinsam")
        fz, stufe = soll[nutzer]
        _pruefe_ort(ort, SKI, fz=fz, fz_stufe=stufe, sl=2300, sl_stufe=None)
