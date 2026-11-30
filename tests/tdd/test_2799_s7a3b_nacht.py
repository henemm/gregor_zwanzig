"""#2799 S7a3b: Ampel-Aktivierung Nacht-Tiefsttemperatur (``temperature_night``).

SPEC: docs/specs/modules/feat_2799_s7a3b_nacht.md (AC-1 bis AC-12; AC-11 ist
Live-E2E gegen Staging und entfaellt hier).
Kontext: docs/context/feat-2799-s7a3b-nacht.md.

Alle Tests laufen ueber den echten Versandweg (``NotificationService``; einzige
Naht ist der Transport-Aufzeichner ``tests/helpers/transport_mitschrift``) bzw.
die echten Compare-Renderer und die echte Alarm-Pipeline und pruefen die
Ausgabe aus Nutzersicht: Pille "Nacht" im Tagesueberblick der Trip-Mail (Text
und Hintergrund = Ampelstufe), Pillenzeile in compact (ASCII-Schwerezeichen
``!``/``!!``/``!!!``) und plain, Token ``N`` in SMS/Premium-SMS, TN-/T-Zeile im
Telegram. Kein ``Mock()``/``patch()``/``MagicMock``; keine Aktivierung per
``monkeypatch``.

Grenzen aus ``src/app/ampel_templates.py`` (nur gelesen), Nacht-Tiefsttemperatur:
  wandern     unten rot <-8, orange <-3, gelb <0
  skitouren   unten rot <-25, orange <-18, gelb <-12; oben gelb >=0, orange >=2, rot >=5

Der Nachtwert ist ``day_window.night_temp_min_c`` (min ``t2m_c`` Ankunft 12:00
bis 06:00); die Fixture setzt ihn ueber die Nachtstunden 22..03 (alle anderen
Stunden 15 °C), Tagesstunden der Etappe bleiben unberuehrt.

Stufen-Erkennung wie S7a1/S7a2: Pillen-Hintergrund ``PILLE_BG`` (von Hand aus
``helpers._PILL_TAG_PALETTE``) -> ``ampel_green``/``ampel_yellow``/
``ampel_orange``/``ampel_red``; compact ueber das Praefix (gelb ``!``, orange
``!!``, rot ``!!!``, ``compact._severity_prefix``).
"""
from __future__ import annotations

import copy
import re

import pytest
from freezegun import freeze_time

from tests.tdd.test_2799_s7a1_ampel_ableitung import (
    _ORTE_DATEIEN,
    JETZT_UTC,
    TZ,
    _golden,
    _nacht,
    _orte_ausgaben,
    _pillen,
    _segment,
    _sms_token,
)
from tests.tdd.test_2799_s7a2_ampel_aktivierung import (
    PILLE_STUFE,
    SOLL_AUSNAHMEN_S7A2,
    _alarm_lauf,
    _alle_metrik_ids,
    _daten,
    _tg_zeile,
)

#: Trip-Auswahl mit Nacht-Tiefsttemperatur (Temperatur dabei: Mail-Normalfall).
FOLGE_NACHT = ["temperature", "temperature_night", "wind"]
#: Ohne Temperatur: Telegram fuehrt dann die feste TN-Zeile (narrow.py).
FOLGE_NUR_NACHT = ["temperature_night", "wind"]
#: Nacht-Tiefsttemperatur abgewaehlt.
FOLGE_OHNE_NACHT = ["temperature", "wind"]

#: Ortsstunden, in denen die Nacht-Fixture den Nachtwert setzt (im Nachtfenster
#: Ankunft 12:00 -> 06:00, ausserhalb der Wanderzeit 08-12 und des Tagesfensters
#: ab 04 Uhr).
NACHTSTUNDEN = (22, 23, 0, 1, 2, 3)

MINUS = "−"  # typografisches Minus der HTML-Pille


# ---------------------------------------------------------------------------
# Trip: echter Versandweg
# ---------------------------------------------------------------------------

def _senden(monkeypatch, vorlage: str, nacht_c: float | None, *, folge=FOLGE_NACHT,
            report_type: str = "evening", lang: str | None = None,
            kompakt: bool = False, trip_id: str = "s7a3b-nacht",
            abgewaehlt: tuple[str, ...] = ()):
    """Ein Briefing ueber ``NotificationService`` fuer einen FRISCHEN Nutzer.

    ``nacht_c``: Nacht-Tiefsttemperatur (``None`` = Datenluecke: Nachtdaten
    ohne Temperatur). Rueckgabe ``(ausgaben, uid, mitschrift)``; ``ausgaben`` je
    Kanal der Text (``html``/``plain`` bzw. ``compact``, ``telegram``, ``sms``,
    ``premium_sms``)."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil
    from tests.tdd.test_einstellung_gleich_mail_validatoren import _sprache_setzen

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    daten = _daten(vorlage, folge, trip_id=trip_id)
    if kompakt:
        daten["report_config"]["email_format"] = "compact"
    # Ausdrueckliche Abwahl, wie der Editor sie speichert: ohne Eintrag leitet
    # der Ladepfad ``temperature_night`` aus ``temperature`` ab (#1484,
    # ``loader._DERIVED_METRIC_RULES``) -- dann waere sie gewaehlt.
    for mid in abgewaehlt:
        daten["display_config"]["metrics"].append(
            {"metric_id": mid, "enabled": False, "bucket": "primary", "order": 99})
    stunden = {} if nacht_c is None else {h: {"t2m_c": float(nacht_c)} for h in NACHTSTUNDEN}
    # Datenluecke: Nachtdaten vorhanden, aber ohne Temperatur im ganzen
    # Nachtfenster -> ``night_temp_min_c`` ist ``None``.
    nacht = _nacht({h: {"t2m_c": None} for h in range(24)}) if nacht_c is None else _nacht(stunden)
    with freeze_time(JETZT_UTC):
        uid = frisches_profil()
        if lang:
            _sprache_setzen(uid, lang)
        trip = load_trip(copy.deepcopy(daten), user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        rc = trip.report_config
        anfrage = TripReportRequest(
            trip=trip, report_type=report_type, segment_weather=[_segment(stunden)],
            trip_tz=TZ, night_weather=nacht,
            stage_name="E1",
            stage_stats={"distance_km": 12.0, "ascent_m": 900.0, "descent_m": 100.0,
                         "max_elevation_m": 1400},
            report_config=rc, display_config=trip.display_config,
            send_email=rc.send_email, send_sms=rc.send_sms,
            send_telegram=rc.send_telegram, send_premium_sms=rc.send_premium_sms,
        )
        ergebnis = NotificationService(user_id=uid).send_trip_report(anfrage)
    assert ergebnis.sent, f"Vorbedingung: Briefing versendet: {ergebnis}"
    mail = mit.sendungen("email")
    assert len(mail) == 1, f"Vorbedingung: genau eine Mail: {mit!r}"
    if kompakt:
        assert mail[0]["mail_format"] == "compact", f"Vorbedingung: Kompaktmail: {mail[0]!r}"
        aus = {"compact": mail[0]["body"]}
    else:
        aus = {"html": mail[0]["body"], "plain": mail[0]["plain_text_body"]}
    for kanal in ("telegram", "sms", "premium_sms"):
        sendungen = mit.sendungen(kanal)
        assert sendungen, f"Vorbedingung: Kanal {kanal} versendet: {mit!r} / {ergebnis}"
        aus[kanal] = "\n=====\n".join(s["body"] for s in sendungen)
    return aus, uid, mit


def _trip(monkeypatch, vorlage: str, nacht_c: float | None, **kw) -> dict[str, str]:
    return _senden(monkeypatch, vorlage, nacht_c, **kw)[0]


# ---------------------------------------------------------------------------
# Leser (Nutzersicht)
# ---------------------------------------------------------------------------

_NACHT_ANFANG = ("Nacht", "Night")


def _nacht_pillen(html: str) -> dict[str, str]:
    """{Pillentext: Stufe} aller Pillen, die mit "Nacht"/"Night" beginnen."""
    return {t: PILLE_STUFE.get(bg, f"? {bg}") for t, bg in _pillen(html).items()
            if t.startswith(_NACHT_ANFANG)}


def _nacht_pille(html: str) -> tuple[str, str]:
    """(Text, Stufe) der einen Nacht-Pille im Tagesueberblick."""
    treffer = _nacht_pillen(html)
    assert len(treffer) == 1, (
        f"Tagesüberblick: genau eine Nacht-Pille erwartet, gefunden {treffer}; "
        f"alle Pillen: {_pillen(html)}")
    return next(iter(treffer.items()))


def _pillenblock(text: str) -> list[str]:
    """Zeilen des Tagesueberblicks (plain ``━━ … ━━`` bzw. compact ``== … ==``)."""
    zeilen = text.splitlines()
    for i, z in enumerate(zeilen):
        if re.match(r"^(━━|==) (Metriken-|Metrics )", z):
            block = []
            for folge in zeilen[i + 1:]:
                if not folge.strip():
                    break
                block.append(folge.strip())
            return block
    return []


def _nacht_zeilen(text: str) -> list[str]:
    """Pillenzeilen (plain/compact) mit "Nacht"/"Night"; ein compact-
    Schwerezeichen-Praefix bleibt stehen (``!! Nacht -4``)."""
    return [z for z in _pillenblock(text) if re.match(r"^(!{1,3} )?(Nacht|Night)\b", z)]


_COMPACT_PRAEFIX = {"": "green_or_neutral", "!": "ampel_yellow", "!!": "ampel_orange",
                    "!!!": "ampel_red"}


def _compact_nacht(text: str) -> tuple[str, str]:
    """(Text ohne Praefix, Stufe) der Nacht-Zeile der Kompaktmail."""
    zeilen = _nacht_zeilen(text)
    assert len(zeilen) == 1, (
        f"Kompaktmail: genau eine Nacht-Zeile im Tagesüberblick erwartet: {zeilen}; "
        f"Block: {_pillenblock(text)}")
    m = re.match(r"^(!{0,3}) ?(.*)$", zeilen[0])
    return m.group(2), _COMPACT_PRAEFIX[m.group(1)]


def _n_beide(aus: dict) -> str:
    """Wertteil des Tokens ``N``; Premium-SMS muss denselben tragen."""
    sms, premium = _sms_token(aus["sms"], "N"), _sms_token(aus["premium_sms"], "N")
    assert sms == premium, f"Premium-SMS N{premium} weicht von SMS N{sms} ab"
    return sms


# ---------------------------------------------------------------------------
# AC-1 Wandern -4 °C: Pille "Nacht −4°" orange in HTML, compact, plain
# ---------------------------------------------------------------------------

def test_ac1_wandern_minus4_pille_orange_html(monkeypatch):
    """AC-1: Vorlage Wandern, Nacht-Tiefsttemperatur -4 °C (orange <-3) ->
    Tagesueberblick der Abendmail traegt die Pille "Nacht −4°" (typografisches
    Minus) in Stufe orange. RED heute: keine Nacht-Pille."""
    aus = _trip(monkeypatch, "wandern", -4)
    text, stufe = _nacht_pille(aus["html"])
    assert (text, stufe) == (f"Nacht {MINUS}4°", "ampel_orange"), (
        f"Nacht-Pille: {text!r} in {stufe} statt 'Nacht −4°' in ampel_orange")


def test_ac1_wandern_minus4_plain_ascii_minus(monkeypatch):
    """AC-1: plain (Textteil der vollen Mail) traegt denselben Text mit
    ASCII-Minus: Zeile "Nacht -4°" im Tagesueberblick, kein U+2212.
    RED heute: keine Nacht-Zeile."""
    aus = _trip(monkeypatch, "wandern", -4)
    zeilen = _nacht_zeilen(aus["plain"])
    assert zeilen == ["Nacht -4°"], (
        f"Plain-Tagesüberblick: {zeilen} statt ['Nacht -4°']; Block {_pillenblock(aus['plain'])}")


def test_ac1_wandern_minus4_compact_gleiche_stufe(monkeypatch):
    """AC-1: Kompaktmail traegt dieselbe Stufe (orange -> Praefix ``!!``) und
    denselben Text in ASCII ("Nacht -4", Gradzeichen faellt in compact wie bei
    allen Pillen weg). RED heute: keine Nacht-Zeile."""
    aus = _trip(monkeypatch, "wandern", -4, kompakt=True)
    text, stufe = _compact_nacht(aus["compact"])
    assert stufe == "ampel_orange", f"Kompakt-Stufe {stufe} statt orange (!!): {text!r}"
    assert re.fullmatch(r"Nacht -4°?", text), f"Kompakt-Text {text!r} statt 'Nacht -4'"
    assert text.isascii(), f"Kompaktmail nicht ASCII: {text!r}"


# ---------------------------------------------------------------------------
# AC-2 Skitouren beidseitig: -15 gelb (unten), +3 orange (oben), -5 gruen
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("nacht_c, text, stufe", [
    (-15, f"Nacht {MINUS}15°", "ampel_yellow"),
    (3, "Nacht 3°", "ampel_orange"),
    (-5, f"Nacht {MINUS}5°", "ampel_green"),
])
def test_ac2_skitouren_beidseitige_toenung(monkeypatch, nacht_c, text, stufe):
    """AC-2: Vorlage Skitouren (unten -25/-18/-12, oben 0/2/5) -> -15 °C gelb
    (untere Seite), +3 °C orange (obere Seite), -5 °C gruen.
    RED heute: keine Nacht-Pille."""
    aus = _trip(monkeypatch, "skitouren", nacht_c, trip_id=f"s7a3b-ski-{nacht_c}")
    ist = _nacht_pille(aus["html"])
    assert ist == (text, stufe), f"Skitouren {nacht_c} °C: {ist} statt {(text, stufe)}"


# ---------------------------------------------------------------------------
# AC-1/AC-6 Paritaet: Pillenzahl == SMS-Token N bei Bruchwerten (Fix-Loop 1, F001)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("nacht_c", [-3.6, -0.4, -2.5])
def test_pille_rundet_wie_sms_token_n(monkeypatch, nacht_c):
    """Kanal-Paritaet (ADR-0095): bei Bruchwerten zeigt die Nacht-Pille
    dieselbe ganze Zahl wie das SMS-/Premium-SMS-Token ``N`` derselben Daten
    (-3,6 -> -4, -0,4 -> 0 ohne Minus, Halbwert -2,5 gleich gerundet)."""
    aus = _trip(monkeypatch, "wandern", nacht_c, trip_id=f"s7a3b-rund-{nacht_c}")
    text, _stufe = _nacht_pille(aus["html"])
    m = re.fullmatch(r"Nacht (−?\d+)°", text)
    assert m, f"Pillentext {text!r}"
    pille = m.group(1).replace(MINUS, "-")
    assert pille == _n_beide(aus), (
        f"{nacht_c} °C: Pille {text!r} weicht von SMS N{_n_beide(aus)} ab")
    assert _nacht_zeilen(aus["plain"]) == [f"Nacht {pille}°"], _nacht_zeilen(aus["plain"])


# ---------------------------------------------------------------------------
# AC-3 Nur Abendbriefing
# ---------------------------------------------------------------------------

def test_ac3_morgen_ohne_nacht_pille_abend_mit(monkeypatch):
    """AC-3: Morgenbriefing mit gewaehlter Metrik und vorhandenem Nachtwert
    zeigt in HTML, plain und compact KEINE Nacht-Pille; das Abendbriefing mit
    denselben Daten zeigt sie. RED heute: Abend ohne Pille (Morgen-Teil heute
    schon gruen)."""
    morgen = _trip(monkeypatch, "wandern", -4, report_type="morning")
    morgen_k = _trip(monkeypatch, "wandern", -4, report_type="morning", kompakt=True)
    fehler = []
    if _nacht_pillen(morgen["html"]):
        fehler.append(f"Morgen HTML: {_nacht_pillen(morgen['html'])}")
    if _nacht_zeilen(morgen["plain"]):
        fehler.append(f"Morgen plain: {_nacht_zeilen(morgen['plain'])}")
    if _nacht_zeilen(morgen_k["compact"]):
        fehler.append(f"Morgen compact: {_nacht_zeilen(morgen_k['compact'])}")
    assert not fehler, "AC-3 Morgenbriefing darf keine Nacht-Pille tragen:\n" + "\n".join(fehler)

    abend = _trip(monkeypatch, "wandern", -4, report_type="evening")
    abend_k = _trip(monkeypatch, "wandern", -4, report_type="evening", kompakt=True)
    assert _nacht_pillen(abend["html"]), (
        f"AC-3: Abendbriefing mit denselben Daten ohne Nacht-Pille: {_pillen(abend['html'])}")
    assert _nacht_zeilen(abend["plain"]), f"Abend plain: {_pillenblock(abend['plain'])}"
    assert _nacht_zeilen(abend_k["compact"]), f"Abend compact: {_pillenblock(abend_k['compact'])}"


# ---------------------------------------------------------------------------
# AC-4 Abgewaehlt / Datenluecke: keine Pille, kein Platzhalter
# ---------------------------------------------------------------------------

def _platzhalter(text: str) -> list[str]:
    return re.findall(r"(?:Nacht|Night)\s*[–\-?]\s*°?(?!\d)", text)


def test_ac4_abgewaehlt_keine_nacht_pille(monkeypatch):
    """AC-4: Nacht-Tiefsttemperatur nicht gewaehlt (Wert -4 °C vorhanden) ->
    keine Nacht-Pille in HTML und plain. Schutztest, gruen erwartet (heute
    gibt es keine Nacht-Pille; muss nach der Aktivierung so bleiben)."""
    aus = _trip(monkeypatch, "wandern", -4, folge=FOLGE_OHNE_NACHT,
                abgewaehlt=("temperature_night",))
    assert not _nacht_pillen(aus["html"]), _nacht_pillen(aus["html"])
    assert not _nacht_zeilen(aus["plain"]), _nacht_zeilen(aus["plain"])


def test_ac4_datenluecke_keine_pille_kein_platzhalter(monkeypatch):
    """AC-4: Metrik gewaehlt, aber kein Nachtwert (Datenluecke) -> keine
    Nacht-Pille und kein Platzhalter wie "Nacht –°" in HTML, plain und
    compact. Schutztest, gruen erwartet (Gegenprobe zur Aktivierung)."""
    aus = _trip(monkeypatch, "wandern", None)
    aus_k = _trip(monkeypatch, "wandern", None, kompakt=True)
    fehler = []
    if _nacht_pillen(aus["html"]):
        fehler.append(f"HTML-Pille: {_nacht_pillen(aus['html'])}")
    for name, text in (("plain", aus["plain"]), ("compact", aus_k["compact"])):
        if _nacht_zeilen(text):
            fehler.append(f"{name}: {_nacht_zeilen(text)}")
        if _platzhalter("\n".join(_pillenblock(text))):
            fehler.append(f"{name} Platzhalter: {_platzhalter(text)}")
    assert not fehler, "AC-4 Datenlücke:\n" + "\n".join(fehler)


# ---------------------------------------------------------------------------
# AC-5 de/en
# ---------------------------------------------------------------------------

def test_ac5_englisch_night_deutsch_nacht(monkeypatch):
    """AC-5: Nutzer mit Sprache en sieht "Night −4°", Nutzer mit de "Nacht −4°",
    beide in Stufe orange (Wandern). RED heute: keine Nacht-Pille."""
    en = _trip(monkeypatch, "wandern", -4, lang="en", trip_id="s7a3b-en")
    de = _trip(monkeypatch, "wandern", -4, lang="de", trip_id="s7a3b-de")
    ist = {"en": _nacht_pillen(en["html"]), "de": _nacht_pillen(de["html"])}
    soll = {"en": {f"Night {MINUS}4°": "ampel_orange"}, "de": {f"Nacht {MINUS}4°": "ampel_orange"}}
    assert ist == soll, f"AC-5 Pillen je Sprache: {ist} statt {soll}"


# ---------------------------------------------------------------------------
# AC-6 SMS/Premium-SMS: N immer mit Zahl
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("vorlage, nacht_c, soll", [
    ("wandern", 5, "5"),        # gruen
    ("wandern", -1, "-1"),      # gelb
    ("wandern", -4, "-4"),      # orange
    ("wandern", -20, "-20"),    # rot
    ("skitouren", 4, "4"),      # orange oben
])
def test_ac6_sms_und_premium_n_immer_mit_zahl(monkeypatch, vorlage, nacht_c, soll):
    """AC-6: Token ``N`` steht in SMS und Premium-SMS bei jeder Stufe mit Zahl
    (``N5``, ``N-1``, ``N-4``, ``N-20``, ``N4``), keine Null-Form ``N-`` bei
    Gruen, keine Stundenmarke ``@h``; SMS und Premium-SMS gleich im N-Teil.
    Schutztest, gruen erwartet (PO-Entscheid 2: SMS-Form unveraendert)."""
    aus = _trip(monkeypatch, vorlage, nacht_c, trip_id=f"s7a3b-sms-{vorlage}-{nacht_c}")
    wert = _n_beide(aus)
    assert wert == soll, f"{vorlage} {nacht_c} °C: N{wert} statt N{soll}: {aus['sms']!r}"
    assert "@" not in wert, wert


def test_ac6_datenluecke_bisherige_form(monkeypatch):
    """AC-6 Gegenprobe Datenluecke: ohne Nachtwert bleibt die bisherige Form
    -- ``sms_trip.py`` faellt fail-soft auf den Gehzeit-Tiefstwert zurueck
    (Fixture 15 °C -> ``N15``), keine Null-Form ``N-``, SMS und Premium-SMS
    gleich. Schutztest, gruen erwartet."""
    aus = _trip(monkeypatch, "wandern", None)
    assert _n_beide(aus) == "15", f"Datenlücke: N{_n_beide(aus)} statt N15: {aus['sms']!r}"


# ---------------------------------------------------------------------------
# AC-7 Telegram unveraendert
# ---------------------------------------------------------------------------

def test_ac7_telegram_tn_zeile_unveraendert(monkeypatch):
    """AC-7: Wandern, -4 °C, ohne Temperatur gewaehlt -> die feste
    Nacht-Zeile (Spec "TN-Zeile"; ihr Kuerzel ist ``compact_label`` "N",
    narrow.py) lautet exakt ``N -4.0`` (Wert, keine Stufenmarke, kein ``@h``).
    Schutztest, gruen erwartet."""
    aus = _trip(monkeypatch, "wandern", -4, folge=FOLGE_NUR_NACHT)
    assert _tg_zeile(aus["telegram"], "N") == "N -4.0", _tg_zeile(aus["telegram"], "N")


def test_ac7_telegram_t_zeile_ohne_nachtmarke(monkeypatch):
    """AC-7: mit Temperatur gewaehlt traegt die T-Zeile die Nacht-Untergrenze
    -4 ohne Marke an der Nacht-Haelfte (kein ``@`` hinter dem Nachtwert).
    Schutztest, gruen erwartet."""
    aus = _trip(monkeypatch, "wandern", -4)
    zeile = _tg_zeile(aus["telegram"], "T")
    assert "-4" in zeile, f"Vorbedingung: Nacht-Untergrenze in der T-Zeile: {zeile!r}"
    assert not re.search(r"-4(\.0)?@", zeile), f"T-Zeile mit Marke am Nachtwert: {zeile!r}"


# ---------------------------------------------------------------------------
# AC-8 Zwei Nutzer, verschiedene Vorlagen
# ---------------------------------------------------------------------------

def test_ac8_zwei_nutzer_wandern_rot_skitouren_gelb(monkeypatch):
    """AC-8: Nutzer A (Wandern) und B (Skitouren), beide -15 °C -> A rot
    (<-8), B gelb (-18..-12); je an die eigenen Empfaenger, keine Kennung
    ``default``. RED heute: keine Nacht-Pille."""
    aus_a, uid_a, mit_a = _senden(monkeypatch, "wandern", -15, trip_id="s7a3b-a")
    aus_b, uid_b, mit_b = _senden(monkeypatch, "skitouren", -15, trip_id="s7a3b-b")
    assert uid_a != uid_b and "default" not in (uid_a, uid_b), (uid_a, uid_b)
    assert mit_a.empfaenger("email") == [f"{uid_a}@example.invalid"], mit_a
    assert mit_b.empfaenger("email") == [f"{uid_b}@example.invalid"], mit_b
    ist = {"A": _nacht_pillen(aus_a["html"]), "B": _nacht_pillen(aus_b["html"])}
    soll = {"A": {f"Nacht {MINUS}15°": "ampel_red"}, "B": {f"Nacht {MINUS}15°": "ampel_yellow"}}
    assert ist == soll, f"AC-8 zwei Nutzer: {ist} statt {soll}"


# ---------------------------------------------------------------------------
# AC-9 Orte-Mail unveraendert
# ---------------------------------------------------------------------------

def test_ac9_orte_mail_unveraendert_ohne_nacht_pille():
    """AC-9: Orte-Vergleichsmail (HTML, plain), Orte-Telegram und Orte-SMS
    byte-gleich zur gesicherten Referenzausgabe (S7a1-Golden) und ohne
    Nacht-Pille. Schutztest, gruen erwartet."""
    aus = _orte_ausgaben()
    assert not _nacht_pillen(aus["html"]), _nacht_pillen(aus["html"])
    for kanal, datei in _ORTE_DATEIEN.items():
        _golden(datei, aus[kanal])


# ---------------------------------------------------------------------------
# AC-10 Kein Alarm durch die Faerbung
# ---------------------------------------------------------------------------

def test_ac10_nachtwert_gelb_auf_orange_loest_keinen_alarm_aus(monkeypatch):
    """AC-10: Wandern (Alarm ab Orange), Nacht-Tiefsttemperatur -1 °C (gelb)
    -> -4 °C (orange): kein Versand in E-Mail, Telegram, SMS, Premium-SMS;
    ``AMPEL_FELDER`` fuehrt die Metrik nicht (Alarm folgt S7c2).
    Schutztest, gruen erwartet."""
    from services.ampel_alarm import AMPEL_FELDER

    assert all(f.catalog_id != "temperature_night" for f in AMPEL_FELDER), AMPEL_FELDER
    alt = dict(gust_max_kmh=20.0, temp_min_c=-1.0)
    neu = dict(alt, temp_min_c=-4.0)
    mit = _alarm_lauf(monkeypatch, "wandern", ("temperature_night", "gust"), alt, neu)
    assert mit.kanaele == [], f"AC-10: kein Alarm für die Nacht-Tiefsttemperatur: {mit!r}"


def test_ac10_gegenprobe_boeen_stufenwechsel_loest_alarm_aus(monkeypatch):
    """AC-10 Gegenprobe: derselbe Aufbau mit Boeen-Sprung 20 -> 80 km/h (rot in
    jeder Vorlage) loest einen Alarm aus. Sonst bliebe der Schutztest oben auch
    gruen, wenn die Alarm-Kette gar nichts sendet."""
    alt = dict(gust_max_kmh=20.0, temp_min_c=-1.0)
    neu = dict(alt, gust_max_kmh=80.0)
    mit = _alarm_lauf(monkeypatch, "wandern", ("temperature_night", "gust"), alt, neu)
    assert mit.kanaele, f"Gegenprobe: Boeen-Stufenwechsel muss alarmieren: {mit!r}"


# ---------------------------------------------------------------------------
# AC-12 Ratsche je Stelle
# ---------------------------------------------------------------------------

def test_ac12_nacht_in_ampel_leser_ohne_bestandsausnahme():
    """AC-12: ``temperature_night`` ist in ``AMPEL_LESER``, ohne neuen Eintrag
    in ``AMPEL_BESTANDSAUSNAHMEN`` (bleibt Stand S7a2). RED heute: fehlt."""
    from app.ampel import AMPEL_BESTANDSAUSNAHMEN, AMPEL_LESER

    assert "temperature_night" in AMPEL_LESER, sorted(AMPEL_LESER)
    assert dict(AMPEL_BESTANDSAUSNAHMEN) == SOLL_AUSNAHMEN_S7A2, sorted(AMPEL_BESTANDSAUSNAHMEN.items())


def test_ac12_pille_faerbt_nacht_und_menge_je_stelle():
    """AC-12: an der Stelle Pille ist die Nacht-Tiefsttemperatur gefaerbt; die
    gefaerbte Menge je Stelle bleibt ``AMPEL_LESER`` minus Bestandsausnahme.
    RED heute: Pille faerbt die Metrik nicht."""
    from app.ampel import AMPEL_LESER, faerbt_an

    assert faerbt_an("pille", "temperature_night"), "Stelle Pille färbt die Nacht nicht"
    for stelle, ausnahme in SOLL_AUSNAHMEN_S7A2.items():
        gefaerbt = {m for m in _alle_metrik_ids() if faerbt_an(stelle, m)}
        assert gefaerbt == set(AMPEL_LESER - ausnahme), (stelle, sorted(gefaerbt))
