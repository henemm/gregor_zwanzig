"""#2799 S7b2c: Trip-Telegram und SMS/Premium-SMS zeigen Nullgrad- und
Schneefallgrenze relativ zur hoechsten Stelle.

SPEC: docs/specs/modules/feat_2799_s7b2c_telegram_sms.md (AC-1 bis AC-9).
Kontext: docs/context/feat-2799-s7b2c-telegram-sms.md.

Bis zur Aktivierung (S7b2f) stehen beide Metriken nicht in ``AMPEL_LESER``;
die Wirkungstests simulieren sie zur Laufzeit (``monkeypatch.setattr`` auf
``app.ampel.AMPEL_LESER``, wie S7b2a/S7b2b). Alle Ausgaben entstehen ueber den
echten Versandweg (``NotificationService`` -> ``TripReportFormatter`` ->
``SMSTripFormatter``/``render_telegram_bubbles_mit_ampel``); einzige Naht ist
der Transport-Aufzeichner. Vorlage Alpen-Trekking: Nullgradgrenze unten gelb
300 / orange 0 / rot -300 relativ zur hoechsten Stelle; bei 2400 m also gelb
<2700, orange <2400, rot <2100. Erwartete Texte stehen von Hand im Test.

Kein ``Mock()``/``patch()``/``MagicMock``. Import je Testfunktion bzw. Helfer.
"""
from __future__ import annotations

import copy
import re

import pytest
from freezegun import freeze_time

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import FOLGE, JETZT_UTC, TZ, _nacht, _segment
from tests.tdd.test_2799_s7a2_ampel_aktivierung import _daten

RELATIV = ("freezing_level", "snowfall_limit")
MINUS = "−"
FOLGE_MIT_SL = [*FOLGE, "snowfall_limit"]
GSM7_ERWEITERUNG = set("[]{}\\^~|€")


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _lauf(monkeypatch, *, hoehe: float | None, lang: str = "de", folge=FOLGE_MIT_SL,
          fz_aggr: int = 2650, sl_aggr: int | None = 2280, stunden: dict | None = None,
          **wetter) -> dict[str, str]:
    """Abend-Briefing Alpen-Trekking ueber ``NotificationService`` (SMS,
    Premium-SMS, Telegram). ``hoehe`` None -> ``stage_stats`` ohne Bezugshoehe.
    Rueckgabe ``{"sms", "premium_sms", "telegram"}`` (Telegram: alle Bubbles,
    Leerraum normalisiert wegen Zeilenumbruch)."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil
    from tests.tdd.test_einstellung_gleich_mail_validatoren import _sprache_setzen

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    daten = copy.deepcopy(_daten("alpen-trekking", folge, trip_id="s7b2c-tgsms"))
    stats = {"distance_km": 12.0, "ascent_m": 900.0, "descent_m": 100.0}
    if hoehe is not None:
        stats["max_elevation_m"] = hoehe
    with freeze_time(JETZT_UTC):
        uid = frisches_profil()
        _sprache_setzen(uid, lang)
        trip = load_trip(daten, user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        rc = trip.report_config
        seg = _segment(stunden, **wetter)
        seg.aggregated.freezing_level_m = fz_aggr
        seg.aggregated.snowfall_limit_m = sl_aggr
        anfrage = TripReportRequest(
            trip=trip, report_type="evening", segment_weather=[seg], trip_tz=TZ,
            night_weather=_nacht(stunden, **wetter), stage_name="E1", stage_stats=stats,
            report_config=rc, display_config=trip.display_config,
            send_email=False, send_sms=True, send_telegram=True, send_premium_sms=True,
        )
        ergebnis = NotificationService(user_id=uid).send_trip_report(anfrage)
    assert ergebnis.sent, f"Vorbedingung: Briefing versendet: {ergebnis}"
    aus = {}
    for kanal in ("sms", "premium_sms", "telegram"):
        sendungen = mit.sendungen(kanal)
        assert sendungen, f"Vorbedingung: Kanal {kanal} versendet: {mit!r}"
        aus[kanal] = "\n=====\n".join(s["body"] for s in sendungen)
    aus["telegram"] = " ".join(aus["telegram"].split())
    return aus


def _token(zeile: str, kuerzel: str) -> str:
    """Token ``{kuerzel}…`` der SMS-Zeile (bis zum naechsten Leerzeichen)."""
    treffer = re.findall(rf"(?<!\S){kuerzel}\S*", zeile)
    assert len(treffer) == 1, f"genau ein Token {kuerzel} erwartet: {zeile!r}"
    return treffer[0]


def _stunde_fz(h: int) -> dict:
    return {h: {"freezing_level_m": 2650}}


# Gruenes Basiswetter: Nullgrad 2800 m (+400, gruen).
_GRUEN = {"freezing_level_m": 2800}


# ---------------------------------------------------------------------------
# AC-1: ohne Patch byte-gleich (Regressionsschutz)
# ---------------------------------------------------------------------------

def test_ac1_ohne_patch_alle_kanaele_unveraendert_mit_und_ohne_bezug(monkeypatch):
    mit_bezug = _lauf(monkeypatch, hoehe=2400, stunden=_stunde_fz(14), **_GRUEN)
    ohne_bezug = _lauf(monkeypatch, hoehe=None, stunden=_stunde_fz(14), **_GRUEN)

    assert mit_bezug == ohne_bezug, "ohne Aktivierung darf die Hoehe keinen Kanal aendern"
    sms = mit_bezug["sms"]
    assert _token(sms, "FZ") == "FZ2650@14", sms
    assert _token(sms, "SL") == "SL2280", sms
    assert "*" not in sms, sms
    assert _token(mit_bezug["premium_sms"], "FZ") == "FZ2650@14", mit_bezug["premium_sms"]
    tg = mit_bezug["telegram"]
    assert "0°C-Grenze 2650 m" in tg, f"Bestands-Tagesfuss: {tg!r}"
    assert "höchster Stelle" not in tg and "keine Höhe bekannt" not in tg, tg


# ---------------------------------------------------------------------------
# AC-2: FZ relativ mit Stunde des schaerfsten Werts, DE = EN, Premium identisch
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac2_fz_relativ_mit_stunde_des_schaerfsten_werts(monkeypatch, lang):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, lang=lang, stunden=_stunde_fz(14), **_GRUEN)
    assert _token(aus["sms"], "FZ") == "FZ+250@14", aus["sms"]
    assert _token(aus["premium_sms"], "FZ") == "FZ+250@14", aus["premium_sms"]


def test_ac2_sms_de_und_en_gleich_und_bei_gruen_immer_ein_wert(monkeypatch):
    _aktiviert(monkeypatch)
    de = _lauf(monkeypatch, hoehe=2400, lang="de", stunden=_stunde_fz(14), **_GRUEN)
    en = _lauf(monkeypatch, hoehe=2400, lang="en", stunden=_stunde_fz(14), **_GRUEN)
    assert de["sms"] == en["sms"] and de["premium_sms"] == en["premium_sms"]
    assert _token(de["sms"], "FZ") == "FZ+250@14", de["sms"]

    gruen = _lauf(monkeypatch, hoehe=2400, fz_aggr=2800, **_GRUEN)
    tok = _token(gruen["sms"], "FZ")
    assert re.fullmatch(r"FZ\+400@\d+", tok), f"gruen: Wert bleibt sichtbar, keine Null-Form: {tok!r}"


# ---------------------------------------------------------------------------
# AC-3: SL relativ aus der Stundenreihe, Werte <= 0 gefiltert, Rueckfall Tageswert
# ---------------------------------------------------------------------------

def test_ac3_sl_schaerfster_stundenwert_ohne_stunde_nullwerte_gefiltert(monkeypatch):
    _aktiviert(monkeypatch)
    stunden = {10: {"snowfall_limit_m": 2280}, 11: {"snowfall_limit_m": 2600},
               5: {"snowfall_limit_m": 0}}
    aus = _lauf(monkeypatch, hoehe=2400, sl_aggr=2500, snowfall_limit_m=2700,
                stunden=stunden, **_GRUEN)
    assert _token(aus["sms"], "SL") == "SL-120", aus["sms"]
    assert _token(aus["premium_sms"], "SL") == "SL-120", aus["premium_sms"]


def test_ac3_sl_ohne_stundenreihe_gilt_der_tageswert(monkeypatch):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, sl_aggr=2280, snowfall_limit_m=None, **_GRUEN)
    assert _token(aus["sms"], "SL") == "SL-120", aus["sms"]


def test_ac3_dto_traegt_stundenreihe_der_schneefallgrenze():
    from output.tokens.dto import DailyForecast, HourlyValue

    tag = DailyForecast(snowfall_limit_m=2500.0,
                        snowfall_limit_hourly=(HourlyValue(10, 2280.0),))
    assert tag.snowfall_limit_hourly == (HourlyValue(10, 2280.0),)
    assert DailyForecast().snowfall_limit_hourly == (), "Standard leer"


# ---------------------------------------------------------------------------
# AC-4: FZ-100, Stufe orange, Telegram-Fuss mit U+2212
# ---------------------------------------------------------------------------

def test_ac4_fz_minus_100_orange_und_telegram_fuss(monkeypatch):
    from app.ampel import ampel_mit_bezug, ampel_stufe, resolve_ampel

    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, fz_aggr=2300, freezing_level_m=2300)
    assert _token(aus["sms"], "FZ").startswith("FZ-100"), aus["sms"]
    assert _token(aus["premium_sms"], "FZ").startswith("FZ-100"), aus["premium_sms"]
    assert f"{MINUS}100 m unter höchster Stelle (2300 m)" in aus["telegram"], aus["telegram"]

    ampel = ampel_mit_bezug(resolve_ampel({"ampel": {"template": "alpen-trekking"}}), 2400)
    assert ampel_stufe(ampel, "freezing_level", 2300) == "orange"


# ---------------------------------------------------------------------------
# AC-5: aktiv ohne bekannte Hoehe -> Marker * (SMS), Hinweis (Telegram)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, hinweis", [
    ("de", "0°C-Grenze keine Höhe bekannt, nicht bewertet"),
    ("en", "Freezing level no elevation known, not rated"),
])
def test_ac5_ohne_hoehe_marker_in_sms_und_hinweis_in_telegram(monkeypatch, lang, hinweis):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=None, lang=lang, stunden=_stunde_fz(14),
                snowfall_limit_m=2280, **_GRUEN)
    for kanal in ("sms", "premium_sms"):
        assert _token(aus[kanal], "FZ") == "FZ2650*@14", aus[kanal]
        assert _token(aus[kanal], "SL") == "SL2280*", aus[kanal]
    assert hinweis in aus["telegram"], aus["telegram"]


# ---------------------------------------------------------------------------
# AC-6: Telegram-Tagesfuss relativ, Schneefallgrenze nur bei Auswahl
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, fz_soll, sl_soll", [
    ("de", "0°C-Grenze +250 m über höchster Stelle (2650 m)",
     f"{MINUS}120 m unter höchster Stelle (2280 m)"),
    ("en", "Freezing level +250 m above highest point (2650 m)",
     f"{MINUS}120 m below highest point (2280 m)"),
])
def test_ac6_tagesfuss_nullgrad_und_schneefallgrenze(monkeypatch, lang, fz_soll, sl_soll):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, lang=lang, freezing_level_m=2650,
                snowfall_limit_m=2280)
    tg = aus["telegram"]
    assert fz_soll in tg, tg
    assert tg.count(sl_soll) == 1, f"Schneefallgrenze-Teil genau einmal: {tg!r}"
    assert "-120 m" not in tg, f"Minus muss U+2212 sein: {tg!r}"

    ohne = _lauf(monkeypatch, hoehe=2400, lang=lang, folge=FOLGE, freezing_level_m=2650,
                 snowfall_limit_m=2280)["telegram"]
    assert fz_soll in ohne, ohne
    assert sl_soll not in ohne, f"Schneefallgrenze nicht gewaehlt -> kein Teil: {ohne!r}"


# ---------------------------------------------------------------------------
# AC-7: Kurzuebersicht absolut, @h nur an relativ gelb oder schlechter
# ---------------------------------------------------------------------------

def _fz_zeile(tg: str) -> str:
    treffer = re.findall(r"(?<!\S)FZ \d+(?:@\d\d)?(?!\S)", tg)
    assert treffer, f"Vorbedingung: Kurzuebersicht-Zeile FZ: {tg!r}"
    return treffer[0]


def test_ac7_kurzuebersicht_absolut_stunde_nur_bei_orange(monkeypatch):
    _aktiviert(monkeypatch)
    orange = _lauf(monkeypatch, hoehe=2400, fz_aggr=2300, freezing_level_m=2300)["telegram"]
    gruen = _lauf(monkeypatch, hoehe=2400, fz_aggr=2800, freezing_level_m=2800)["telegram"]
    assert re.fullmatch(r"FZ 2300@\d\d", _fz_zeile(orange)), _fz_zeile(orange)
    assert _fz_zeile(gruen) == "FZ 2800", _fz_zeile(gruen)


# ---------------------------------------------------------------------------
# AC-8: Orte-Kompakt (teilt build_token_line) ohne Patch byte-gleich
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_orte_kompakt_ohne_patch_byte_gleich(lang):
    from tests.golden.test_orte_kompakt_golden import _datei, render_kompakt
    from tests.helpers.vergleichs_mail_fixture import golden_pfad

    soll = golden_pfad(_datei(lang)).read_text(encoding="utf-8")
    assert render_kompakt(lang).encode("utf-8") == soll.encode("utf-8")


# ---------------------------------------------------------------------------
# AC-9: Marker * eindeutig, GSM-7, Laenge +1 je Marker
# ---------------------------------------------------------------------------

def test_ac9_marker_stern_eindeutig_gsm7_laenge_plus_marker(monkeypatch):
    basis = _lauf(monkeypatch, hoehe=None, stunden=_stunde_fz(14), snowfall_limit_m=2280,
                  **_GRUEN)["sms"]
    _aktiviert(monkeypatch)
    sms = _lauf(monkeypatch, hoehe=None, stunden=_stunde_fz(14), snowfall_limit_m=2280,
                **_GRUEN)["sms"]

    assert sms.count("*") == 2, f"genau ein * je Token FZ und SL: {sms!r}"
    for kuerzel in ("FZ", "SL"):
        tok = _token(sms, kuerzel)
        assert tok.count("*") == 1 and re.fullmatch(rf"{kuerzel}\d+\*(@\d+)?", tok), tok
    assert "!" not in sms and sms.count("?") == basis.count("?"), sms
    assert sms.isascii() and not (set(sms) & GSM7_ERWEITERUNG), f"GSM-7: {sms!r}"
    assert len(sms) == len(basis) + 2, f"{len(sms)} != {len(basis)} + 2 Marker: {sms!r}"
