"""#3924 (S7b2f2b): Trip-Telegram und SMS/Premium-SMS zeigen Nullgrad- und
Schneefallgrenze absolut in Metern ueber Meer.

SPEC: docs/specs/fast/feat-3924-telegram-sms-absolut.md (AC-1 bis AC-6, AC-8).
Loest die relative Anzeige aus #2799 S7b2c ab (PO-Entscheid 21.12.2026).
Wertwahl seit #3934 (docs/specs/fast/feat-3934-eine-zahl-je-grenze.md): schaerfster
Stundenwert ab gelb, sonst der kleinste; Tageswert nur ohne Stundenwerte.

Bis zur Aktivierung (#3926) stehen beide Metriken nicht in ``AMPEL_LESER``;
die Wirkungstests simulieren sie zur Laufzeit (``monkeypatch.setattr`` auf
``app.ampel.AMPEL_LESER``, wie S7b2a/S7b2b). Alle Ausgaben entstehen ueber den
echten Versandweg (``NotificationService`` -> ``TripReportFormatter`` ->
``SMSTripFormatter``/``render_telegram_bubbles_mit_ampel``); einzige Naht ist
der Transport-Aufzeichner. Vorlage Alpen-Trekking: Nullgradgrenze unten gelb
300 / orange 0 / rot -300 relativ zur hoechsten Stelle; bei 2400 m also gelb
<2700, orange <2400, rot <2100. Schneefall-Stundenwerte ohne eigene Angabe: 2000 m
(``_punkt``). Erwartete Texte stehen von Hand im Test.

Kein ``Mock()``/``patch()``/``MagicMock``. Import je Testfunktion bzw. Helfer.
"""
from __future__ import annotations

import copy
import dataclasses
import re

import pytest
from freezegun import freeze_time

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import FOLGE, JETZT_UTC, TZ, _nacht, _segment
from tests.tdd.test_2799_s7a2_ampel_aktivierung import _daten

RELATIV = ("freezing_level", "snowfall_limit")
#: Reste der abgeloesten relativen Anzeige, in keinem Kanal erlaubt.
ABSTANDSTEXTE = ("höchster Stelle", "highest point", "keine Höhe bekannt", "no elevation known")
FOLGE_MIT_SL = [*FOLGE, "snowfall_limit"]
GSM7_ERWEITERUNG = set("[]{}\\^~|€")


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch) -> None:
    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))


def _lauf(monkeypatch, *, hoehe: float | None, lang: str = "de", folge=FOLGE_MIT_SL,
          fz_aggr: int = 2650, sl_aggr: int | None = 2280, stunden: dict | None = None,
          vorlage: str = "alpen-trekking", zweites_sl: int | None = None,
          zweites_fz: int | None = None,
          fenster: tuple[int, int] | None = None, umbau=None, **wetter) -> dict[str, str]:
    """Abend-Briefing Alpen-Trekking ueber ``NotificationService`` (SMS,
    Premium-SMS, Telegram). ``hoehe`` None -> ``stage_stats`` ohne Bezugshoehe.
    ``zweites_sl``/``zweites_fz``: zweiter Etappenabschnitt mit diesem Tageswert
    der Schneefall- bzw. Nullgradgrenze. ``fenster``: am Trip eingestelltes
    Tagesfenster (Start, Ende). ``umbau``: Funktion Abschnittsliste -> Abschnitts-
    liste (#3934, z. B. ausgefallene Abschnitte). Rueckgabe ``{"sms", "premium_sms", "telegram", "fuss"}``
    (Telegram: alle Bubbles, Leerraum normalisiert wegen Zeilenumbruch;
    ``fuss``: Tagesfuss-Zeile woertlich, "" wenn keine)."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil
    from tests.tdd.test_einstellung_gleich_mail_validatoren import _sprache_setzen

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    daten = copy.deepcopy(_daten(vorlage, folge, trip_id="s7b2c-tgsms"))
    if fenster is not None:
        daten["report_config"].update(day_window_start_hour=fenster[0],
                                      day_window_end_hour=fenster[1])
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
        abschnitte = [seg]
        if zweites_sl is not None or zweites_fz is not None:
            zwei = copy.deepcopy(seg)
            zwei.segment = dataclasses.replace(zwei.segment, segment_id=2)
            if zweites_sl is not None:
                zwei.aggregated.snowfall_limit_m = zweites_sl
            if zweites_fz is not None:
                zwei.aggregated.freezing_level_m = zweites_fz
            abschnitte.append(zwei)
        if umbau is not None:
            abschnitte = umbau(abschnitte)
        anfrage = TripReportRequest(
            trip=trip, report_type="evening", segment_weather=abschnitte, trip_tz=TZ,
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
    from tests.helpers.telegram_uebersicht import alte_sicht, datenhinweise

    # Tagesfuss = Zeile im Block "Hinweise zu den Daten" (ohne Kappungshinweis).
    fuss = [z for z in datenhinweise(aus["telegram"].split("\n=====\n"))
            if not z.startswith("…")]
    assert len(fuss) <= 1, f"hoechstens eine Tagesfuss-Zeile: {fuss!r}"
    aus["fuss"] = fuss[0] if fuss else ""

    # #3712: erste Nachricht in der frueheren Kurzuebersicht-Form gelesen
    # (Achtung-Block wiederholt nur Wertzeilen aus "Auf einen Blick").
    aus["telegram"] = " ".join(alte_sicht(aus["telegram"]).split())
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
    # Schneefallgrenze ist gewaehlt und hat einen Wert (SL2280 oben), steht ohne
    # Aktivierung aber nicht im Tagesfuss.
    assert mit_bezug["fuss"] == "0°C-Grenze 2650 m", f"Bestands-Tagesfuss: {mit_bezug['fuss']!r}"
    assert "höchster Stelle" not in tg and "keine Höhe bekannt" not in tg, tg


def _ohne_token(zeile: str, kuerzel: str) -> bool:
    return re.search(rf"(?<!\S){kuerzel}", zeile) is None


def _keine_relative_anzeige(aus: dict[str, str]) -> None:
    for kanal in ("sms", "premium_sms"):
        assert "*" not in aus[kanal], f"{kanal} mit Hinweisstern: {aus[kanal]!r}"
        assert not re.search(r"(?<!\S)(?:FZ|SL)[+-]\d", aus[kanal]), f"{kanal}: {aus[kanal]!r}"
    for text in ABSTANDSTEXTE:
        assert text not in aus["telegram"], f"Abstandstext {text!r}: {aus['telegram']!r}"


# ---------------------------------------------------------------------------
# AC-2: FZ absolut mit Stunde, DE = EN, Premium identisch
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac2_fz_absolut_mit_stunde_in_sms_und_premium_sms(monkeypatch, lang):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, lang=lang, stunden=_stunde_fz(14), **_GRUEN)
    for kanal in ("sms", "premium_sms"):
        assert _token(aus[kanal], "FZ") == "FZ2650@14", aus[kanal]
    _keine_relative_anzeige(aus)


def test_ac2_gruener_wert_bleibt_sichtbar_ohne_null_form(monkeypatch):
    _aktiviert(monkeypatch)
    sms = _lauf(monkeypatch, hoehe=2400, fz_aggr=2800, **_GRUEN)["sms"]
    assert re.fullmatch(r"FZ2800@\d+", _token(sms, "FZ")), sms


def test_ac2_ganze_sms_gleich_dem_heutigen_stand(monkeypatch):
    """Stimmen Tages- und Stundenwert ueberein und ist tief schlecht, aendert
    der Schalter an der SMS nichts: gleicher Text, gleiche Laenge, kein Zeichen ausserhalb von GSM-7."""
    wetter = {"stunden": _stunde_fz(14), "snowfall_limit_m": 2280, **_GRUEN}
    heute = _lauf(monkeypatch, hoehe=2400, **wetter)
    _aktiviert(monkeypatch)
    aktiv = _lauf(monkeypatch, hoehe=2400, **wetter)
    for kanal in ("sms", "premium_sms"):
        assert aktiv[kanal] == heute[kanal], kanal
        assert aktiv[kanal].isascii() and not (set(aktiv[kanal]) & GSM7_ERWEITERUNG)


# ---------------------------------------------------------------------------
# AC-3: SL = kleinster positiver Stundenwert, sonst Tageswert, sonst kein Token (#3934)
# ---------------------------------------------------------------------------

#: Basis 2700 m, um 10 Uhr 2280 m, um 11 Uhr 2600 m, um 5 Uhr "kein Wert".
_SL_STUNDEN = {10: {"snowfall_limit_m": 2280}, 11: {"snowfall_limit_m": 2600},
               5: {"snowfall_limit_m": 0}}


@pytest.mark.parametrize("hoehe", [2400, None], ids=["mit-hoehe", "ohne-hoehe"])
@pytest.mark.parametrize("sl_aggr, basis, stunden, soll", [
    (2280, None, None, "SL2280"),
    # Stundenwerte gehen vor, ob sie tiefer oder hoeher liegen (#3934).
    (2280, 2700, {10: {"snowfall_limit_m": 2200}}, "SL2200"),
    (2280, 2700, {10: {"snowfall_limit_m": 2350}}, "SL2350"),
    # Tageswert 0/negativ/fehlt heisst "kein Wert": kleinster positiver Stundenwert.
    (0, 2700, _SL_STUNDEN, "SL2280"),
    (-50, 2700, _SL_STUNDEN, "SL2280"),
    (None, 2700, _SL_STUNDEN, "SL2280"),
], ids=["nur-tageswert", "stunde-tiefer", "stunde-hoeher", "tageswert-0", "tageswert-negativ",
        "tageswert-fehlt"])
def test_ac3_sl_absolut_kleinster_positiver_stundenwert_sonst_tageswert(
        monkeypatch, hoehe, sl_aggr, basis, stunden, soll):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=hoehe, sl_aggr=sl_aggr, snowfall_limit_m=basis,
                stunden=stunden, **_GRUEN)
    for kanal in ("sms", "premium_sms"):
        assert _token(aus[kanal], "SL") == soll, aus[kanal]
    assert aus["fuss"] == f"0°C-Grenze 2800 m · Schneefallgrenze {soll[2:]} m", aus["fuss"]


@pytest.mark.parametrize("sl_aggr, basis, stunden", [
    (0, None, None), (0, 0, None), (None, None, None),
    (-50, 0, {10: {"snowfall_limit_m": -50}}),
], ids=["0-ohne-stunden", "alles-0", "keine-daten", "alles-nicht-positiv"])
def test_ac3_ac4_sl_ohne_positiven_wert_entfaellt_in_allen_kanaelen(
        monkeypatch, sl_aggr, basis, stunden):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, sl_aggr=sl_aggr, snowfall_limit_m=basis,
                stunden=stunden, **_GRUEN)
    for kanal in ("sms", "premium_sms"):
        assert _ohne_token(aus[kanal], "SL"), aus[kanal]
    assert aus["fuss"] == "0°C-Grenze 2800 m", aus["fuss"]


def test_ac3_dto_traegt_stundenreihe_der_schneefallgrenze():
    from output.tokens.dto import DailyForecast, HourlyValue

    tag = DailyForecast(snowfall_limit_m=2500.0,
                        snowfall_limit_hourly=(HourlyValue(10, 2280.0),))
    assert tag.snowfall_limit_hourly == (HourlyValue(10, 2280.0),)
    assert DailyForecast().snowfall_limit_hourly == (), "Standard leer"


# ---------------------------------------------------------------------------
# AC-4: Telegram-Tagesfuss absolut, Nullgrad vor Schneefall, nur bei Auswahl
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, nullgrad, schneefall", [
    ("de", "0°C-Grenze 2650 m", "Schneefallgrenze 2280 m"),
    ("en", "Freezing level 2650 m", "Snow line 2280 m"),
])
def test_ac4_tagesfuss_absolut_exakt_und_nur_bei_auswahl(monkeypatch, lang, nullgrad, schneefall):
    _aktiviert(monkeypatch)

    def lauf(folge):
        aus = _lauf(monkeypatch, hoehe=2400, lang=lang, folge=folge,
                    freezing_level_m=2650, snowfall_limit_m=2280)
        _keine_relative_anzeige(aus)
        return aus["fuss"]

    # Exakt: je genau einmal, Nullgradgrenze zuerst, sonst nichts.
    assert lauf(FOLGE_MIT_SL) == f"{nullgrad} · {schneefall}"
    assert lauf(FOLGE) == nullgrad, "Schneefallgrenze nicht gewaehlt -> kein Teil"
    ohne_fz = [m for m in FOLGE_MIT_SL if m != "freezing_level"]
    assert lauf(ohne_fz) == schneefall, "Nullgradgrenze nicht gewaehlt -> kein Teil"


def test_ac4_stufe_folgt_weiter_der_hoehe_zahl_bleibt_absolut(monkeypatch):
    """2300 m bei hoechster Stelle 2400 m: Stufe orange, Zahl absolut."""
    from app.ampel import ampel_mit_bezug, ampel_stufe, resolve_ampel

    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, fz_aggr=2300, freezing_level_m=2300)
    for kanal in ("sms", "premium_sms"):
        assert re.fullmatch(r"FZ2300@\d+", _token(aus[kanal], "FZ")), aus[kanal]
    assert aus["fuss"] == "0°C-Grenze 2300 m · Schneefallgrenze 2000 m", aus["fuss"]
    ampel = ampel_mit_bezug(resolve_ampel({"ampel": {"template": "alpen-trekking"}}), 2400)
    assert ampel_stufe(ampel, "freezing_level", 2300) == "orange"


def test_ac4_nullgradgrenze_auf_meereshoehe_ist_ein_echter_wert(monkeypatch):
    """0 m heisst nur bei der Schneefallgrenze "kein Wert" (``NULL_KEIN_WERT``,
    ADR-0127); die Nullgradgrenze 0 m steht wie heute in SMS und Telegram."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, fz_aggr=0, freezing_level_m=0)
    assert re.fullmatch(r"FZ0@\d+", _token(aus["sms"], "FZ")), aus["sms"]
    assert aus["fuss"] == "0°C-Grenze 0 m · Schneefallgrenze 2000 m", aus["fuss"]


def test_ac4_gebrochene_werte_als_ganze_meter(monkeypatch):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2399.6, freezing_level_m=2650.4, sl_aggr=2279.6,
                snowfall_limit_m=2279.6)
    for kanal in ("sms", "premium_sms"):
        assert re.fullmatch(r"FZ2650@\d+", _token(aus[kanal], "FZ")), aus[kanal]
        assert _token(aus[kanal], "SL") == "SL2280", aus[kanal]
    assert aus["fuss"] == "0°C-Grenze 2650 m · Schneefallgrenze 2280 m", aus["fuss"]


# ---------------------------------------------------------------------------
# AC-5: ohne bekannte Hoehe wortgleich wie mit
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, fuss", [
    ("de", "0°C-Grenze 2650 m · Schneefallgrenze 2280 m"),
    ("en", "Freezing level 2650 m · Snow line 2280 m"),
])
def test_ac5_ohne_hoehe_wortgleich_wie_mit_hoehe(monkeypatch, lang, fuss):
    _aktiviert(monkeypatch)
    laeufe = [_lauf(monkeypatch, hoehe=hoehe, lang=lang, stunden=_stunde_fz(14),
                    snowfall_limit_m=2280, **_GRUEN) for hoehe in (2400, None)]
    for aus in laeufe:
        for kanal in ("sms", "premium_sms"):
            assert _token(aus[kanal], "FZ") == "FZ2650@14", aus[kanal]
            assert _token(aus[kanal], "SL") == "SL2280", aus[kanal]
        assert aus["fuss"] == fuss, aus["fuss"]
        _keine_relative_anzeige(aus)
    for kanal in ("sms", "premium_sms", "fuss"):
        assert laeufe[0][kanal] == laeufe[1][kanal], f"{kanal}: Hoehe aendert den Text"


# ---------------------------------------------------------------------------
# AC-6: Telegram-Zahl = SMS-Zahl, beide Grenzen (Wertwahl #3934)
# ---------------------------------------------------------------------------

def _zahlen(aus: dict[str, str]) -> tuple[tuple[int, int], tuple[int, int]]:
    """((FZ, SL) aus der SMS, (FZ, SL) aus dem Telegram-Fuss)."""
    treffer = [re.fullmatch(r"(?:FZ|SL)(\d+)(?:@\d+)?", _token(aus["sms"], k))
               for k in ("FZ", "SL")]
    assert all(treffer), f"SMS-Token nicht absolut: {aus['sms']!r}"
    sms = tuple(int(m.group(1)) for m in treffer)
    fuss = re.fullmatch(r"0°C-Grenze (\d+) m · Schneefallgrenze (\d+) m", aus["fuss"])
    assert fuss, f"Fuss nicht absolut: {aus['fuss']!r}"
    return sms, tuple(int(z) for z in fuss.groups())


@pytest.mark.parametrize("hoehe, fz, sl", [(2400, "3300@9", 2900), (None, "2500@12", 2200)],
                         ids=["mit-hoehe", "ohne-hoehe"])
def test_ac6_eine_zahl_in_sms_und_telegram_vorlage_skitouren(monkeypatch, hoehe, fz, sl):
    """Vorlage Skitouren (obere Grenzen, #3934): mit Hoehe nennen beide Kanaele
    den schaerfsten Wert (3300 m um 9 Uhr, 2900 m um 10 Uhr, beide orange), ohne
    Hoehe den Tiefstwert; nie den ersten (2800 m) oder den Mittelwert (2870 m).
    1900 m um 2 Uhr und 4500 m um 3 Uhr liegen ausserhalb des Tagesfensters."""
    _aktiviert(monkeypatch)
    stunden = {2: {"freezing_level_m": 1900}, 3: {"freezing_level_m": 4500},
               9: {"freezing_level_m": 3300},
               12: {"freezing_level_m": 2500},
               10: {"snowfall_limit_m": 2900}, 11: {"snowfall_limit_m": 2200}}
    aus = _lauf(monkeypatch, hoehe=hoehe, vorlage="skitouren", stunden=stunden,
                fz_aggr=2870, sl_aggr=2200, freezing_level_m=2800, snowfall_limit_m=2300)
    for kanal in ("sms", "premium_sms"):
        assert _token(aus[kanal], "FZ") == f"FZ{fz}", aus[kanal]
        assert _token(aus[kanal], "SL") == f"SL{sl}", aus[kanal]
    zahlen = (int(fz.partition("@")[0]), sl)
    assert _zahlen(aus) == (zahlen, zahlen), aus["fuss"]


def test_ac6_gruene_stunden_ebenfalls_tiefstwert(monkeypatch):
    """Alle Stunden gruen: Tiefstwert 2750 m um 6 Uhr, nicht die frueheste Stunde."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, fz_aggr=2990, stunden={6: {"freezing_level_m": 2750}},
                freezing_level_m=3000)
    assert _token(aus["sms"], "FZ") == "FZ2750@6", aus["sms"]
    assert _zahlen(aus) == ((2750, 2000), (2750, 2000)), aus["fuss"]


@pytest.mark.parametrize("erstes, zweites, basis, soll", [
    (2500, 2280, None, 2280),  # kleinster Tageswert, nicht der des ersten Abschnitts
    (2280, 2500, None, 2280),
    (2500, 2280, 2600, 2350),  # Stundenwerte gehen vor (#3934)
    (2280, 2500, 2600, 2350),
    (0, 2280, 2600, 2350),
], ids=["zweiter-tiefer", "erster-tiefer", "stunden-vor-zweitem", "stunden-vor-erstem",
        "erster-0"])
def test_ac6_schneefallgrenze_zwei_abschnitte_gleiche_zahl(
        monkeypatch, erstes, zweites, basis, soll):
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, sl_aggr=erstes, zweites_sl=zweites,
                snowfall_limit_m=basis,
                stunden=basis and {10: {"snowfall_limit_m": 2350}}, **_GRUEN)
    assert _zahlen(aus) == ((2800, soll), (2800, soll)), (aus["sms"], aus["fuss"])


@pytest.mark.parametrize("erstes, zweites, soll", [
    (2400, 2100, 2100), (2100, 2400, 2100), (2400, 0, 0),
], ids=["zweiter-tiefer", "erster-tiefer", "zweiter-0-ist-ein-wert"])
def test_ac6_nullgrad_rueckfall_kleinster_tageswert_aller_abschnitte(
        monkeypatch, erstes, zweites, soll):
    """Ohne Stundenwerte zaehlt der kleinste Tageswert aller Abschnitte, nicht
    der des ersten (Tiefstwert-Prinzip, Tech-Lead-Entscheid #3924)."""
    _aktiviert(monkeypatch)
    aus = _lauf(monkeypatch, hoehe=2400, fz_aggr=erstes, zweites_fz=zweites,
                freezing_level_m=None)
    assert aus["fuss"] == f"0°C-Grenze {soll} m · Schneefallgrenze 2000 m", aus["fuss"]


@pytest.mark.parametrize("draussen", [5, 17], ids=["vor-dem-fenster", "nach-dem-fenster"])
def test_ac6_eingestelltes_tagesfenster_gilt_in_sms_und_telegram(monkeypatch, draussen):
    """Fenster 6 bis 15 Uhr am Trip: tiefere Werte um 5 bzw. 17 Uhr (im
    Standardfenster 4 bis 19 enthalten) zaehlen in keinem Kanal."""
    _aktiviert(monkeypatch)
    stunden = {draussen: {"freezing_level_m": 2100, "snowfall_limit_m": 1800},
               12: {"freezing_level_m": 2500}, 10: {"snowfall_limit_m": 2350}}
    aus = _lauf(monkeypatch, hoehe=2400, fenster=(6, 15), stunden=stunden, sl_aggr=0,
                freezing_level_m=2800, snowfall_limit_m=2600)
    assert _token(aus["sms"], "FZ") == "FZ2500@12", aus["sms"]
    assert _zahlen(aus) == ((2500, 2350), (2500, 2350)), (aus["sms"], aus["fuss"])


@pytest.mark.parametrize("tageswert, stundenwerte, soll", [
    (None, [0, -5], None), (0, [0, 2100, 1900], (1900, 2)), (-50, [], None),
    (2280, [1900], (1900, 0)), (2280, [0, -5], (2280, None)), (2280.6, [], (2281, None)),
])
def test_ac3_regel_schneefallgrenze_werte_bis_0_sind_kein_wert(tageswert, stundenwerte, soll):
    """Direkt an der Regel, weil die Kanaele Stundenwerte <= 0 schon vorher
    aussortieren: (gerundete Zahl, Position in ``stundenwerte``); Position
    ``None`` beim Tageswert (#3934). Ampel ohne Bezugshoehe."""
    from app.ampel import ampel_mit_bezug, resolve_ampel
    from output.metric_format import tagesgrenze_m

    ampel = ampel_mit_bezug(resolve_ampel({"ampel": {"template": "alpen-trekking"}}), None)

    assert tagesgrenze_m("snowfall_limit", [tageswert], stundenwerte, ampel=ampel) == soll


# ---------------------------------------------------------------------------
# Bestand S7b2c (nicht Teil von #3924): Kurzuebersicht absolut, @h nur an relativ gelb oder schlechter
# ---------------------------------------------------------------------------

def _fz_zeile(tg: str) -> str:
    treffer = re.findall(r"(?<!\S)FZ \d+(?:@\d\d)?(?!\S)", tg)
    assert treffer, f"Vorbedingung: Kurzuebersicht-Zeile FZ: {tg!r}"
    return treffer[0]


def test_bestand_kurzuebersicht_absolut_stunde_nur_bei_orange(monkeypatch):
    _aktiviert(monkeypatch)
    orange = _lauf(monkeypatch, hoehe=2400, fz_aggr=2300, freezing_level_m=2300)["telegram"]
    gruen = _lauf(monkeypatch, hoehe=2400, fz_aggr=2800, freezing_level_m=2800)["telegram"]
    assert re.fullmatch(r"FZ 2300@\d\d", _fz_zeile(orange)), _fz_zeile(orange)
    assert _fz_zeile(gruen) == "FZ 2800", _fz_zeile(gruen)


# ---------------------------------------------------------------------------
# AC-1: Orte-Kompakt (teilt build_token_line) ohne Patch byte-gleich
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_orte_kompakt_ohne_patch_byte_gleich(lang):
    from tests.golden.test_orte_kompakt_golden import _datei, render_kompakt
    from tests.helpers.vergleichs_mail_fixture import golden_pfad

    soll = golden_pfad(_datei(lang)).read_text(encoding="utf-8")
    assert render_kompakt(lang).encode("utf-8") == soll.encode("utf-8")


# ---------------------------------------------------------------------------
# AC-8: Textkatalog
# ---------------------------------------------------------------------------

def test_ac8_katalog_ohne_relative_fuss_schluessel_mit_schneefallgrenze():
    from i18n.catalog import get_catalog

    texte = get_catalog().texte
    for lang, soll in (("de", "Schneefallgrenze {hoehe} m"), ("en", "Snow line {hoehe} m")):
        reste = [k for k in texte[lang] if k.startswith("telegram.fuss.") and k.endswith("_bezug")]
        assert not reste, f"{lang}: Schluessel noch im Katalog: {reste}"
        assert texte[lang].get("telegram.fuss.schneefallgrenze") == soll, lang
    de, en = ({k for k in texte[lang] if k.startswith("telegram.")} for lang in ("de", "en"))
    assert de == en, f"Paritaet telegram.*: {de ^ en}"
