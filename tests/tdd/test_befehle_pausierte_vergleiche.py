"""TDD RED — Bug #2615: Wetterbefehle bei pausierten Ortsvergleichen.

SPEC: docs/specs/modules/fix_2615_befehle_pausierte_vergleiche.md
AC-1 .. AC-9 (Pausierte bei heute/morgen/report ausblenden, Rückfrage-Namen
paarweise eindeutig, gekürzter Name im Antwort-Parser auflösbar).

Kern-Schicht: echte Dateien unter der per conftest umgeleiteten Datenwurzel,
echte Reader (`InboundTelegramReader`, `InboundSmsReader`), echter
`TripCommandProcessor`. Gepatcht wird nur der Transport. Die Helfer stammen
aus dem Bestand (`test_eingangsauswahl_trip_und_vergleich.py`).
"""
from __future__ import annotations

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

from app.loader import get_briefings_dir  # noqa: E402
from tests.tdd.test_eingangsauswahl_trip_und_vergleich import (  # noqa: E402
    _nutzer_mit_tier,
    _preset,
    _preset_dict,
    _read,
    _trip,
    _trip_obj,
    _via_premium_sms,
    _via_telegram,
)

_ZIELLOSE_KANAELE = {"telegram": _via_telegram, "premium_sms": _via_premium_sms}


@pytest.fixture
def user_ids():
    import shutil

    created: list[str] = []

    def _new() -> str:
        uid = f"tdd-2615-{uuid.uuid4().hex[:8]}"
        created.append(uid)
        return uid

    yield _new
    for uid in created:
        shutil.rmtree(get_briefings_dir(uid).parent, ignore_errors=True)


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


def _eins_aktiv_fuenf_pausiert() -> list[dict]:
    aktiv = _preset_dict("Aktiv-Runde")
    pausiert = [
        _preset_dict(f"Pausiert-{i}", paused_at="2026-10-01T08:00:00Z") for i in range(5)
    ]
    return [aktiv, *pausiert]


# ---------------------------------------------------------------------------
# AC-1: Ein aktiver + fünf pausierte, kein Trip -> heute/morgen/report eindeutig
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("schluessel", ["heute", "morgen", "report"])
@pytest.mark.parametrize("kanal", ["telegram", "premium_sms"])
def test_ac1_aktiver_vergleich_wird_trotz_pausierter_eindeutig(schluessel, kanal):
    from services.trip_selection import resolve_command_target

    presets = _eins_aktiv_fuenf_pausiert()
    erg = resolve_command_target(schluessel, [], presets, _now(), all_locations={}, channel=kanal)
    assert erg.kind == "vergleich", f"Rückfrage statt Ziel: {erg.text!r}"
    assert erg.target["name"] == "Aktiv-Runde"
    assert erg.text is None


@pytest.mark.parametrize("befehl", ["heute", "morgen", "report"])
@pytest.mark.parametrize("kanal", ["telegram", "premium_sms"])
def test_ac1_befehl_ueber_echten_eingang_fragt_nicht_nach(monkeypatch, user_ids, befehl, kanal):
    uid = user_ids()
    _nutzer_mit_tier(uid)
    _preset(uid, "Aktiv-Runde")
    for i in range(5):
        _preset(uid, f"Pausiert-{i}", paused_at="2026-10-01T08:00:00Z", schedule="manual")

    sent, calls = _ZIELLOSE_KANAELE[kanal](monkeypatch, uid, befehl)

    assert len(calls) == 1, f"process() muss laufen, Antworten: {sent!r}"
    assert not any("Mehrdeutig" in s or "Ambiguous" in s for s in sent), sent


# ---------------------------------------------------------------------------
# AC-2: pause/weiter bleiben mehrdeutig, Rückfrage nennt alle sechs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("schluessel", ["pause", "weiter"])
def test_ac2_pause_weiter_nennen_alle_sechs_vergleiche(schluessel):
    from services.trip_selection import resolve_command_target

    presets = _eins_aktiv_fuenf_pausiert()
    erg = resolve_command_target(schluessel, [], presets, _now(), all_locations={}, channel="telegram")
    assert erg.kind is None and erg.text
    for p in presets:
        assert p["name"] in erg.text, (p["name"], erg.text)


# ---------------------------------------------------------------------------
# AC-3: Trip + nur pausierte -> Trip; Trip + aktiv -> Rückfrage
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("schluessel", ["heute", "morgen", "report"])
def test_ac3_trip_plus_nur_pausierte_ist_eindeutig_trip(schluessel):
    from services.trip_selection import resolve_command_target

    trip = _trip_obj("Korsika", 0)
    presets = [_preset_dict(f"P{i}", paused_at="2026-10-01T08:00:00Z") for i in range(3)]
    erg = resolve_command_target(schluessel, [trip], presets, _now(), all_locations={}, channel="telegram")
    assert erg.kind == "route" and erg.target is trip, erg.text


@pytest.mark.parametrize("schluessel", ["heute", "morgen", "report"])
def test_ac3_trip_plus_aktiver_vergleich_fragt_weiter_nach(schluessel):
    from services.trip_selection import resolve_command_target

    trip = _trip_obj("Korsika", 0)
    presets = [_preset_dict("Aktiv"), _preset_dict("P1", paused_at="2026-10-01T08:00:00Z")]
    erg = resolve_command_target(schluessel, [trip], presets, _now(), all_locations={}, channel="telegram")
    assert erg.kind is None and erg.text
    assert "Korsika" in erg.text and "Aktiv" in erg.text
    assert "P1" not in erg.text, "Pausierte erscheinen nicht in der Liste"


# ---------------------------------------------------------------------------
# AC-4: Nur pausierte -> bisheriges Verhalten
# ---------------------------------------------------------------------------

def test_ac4_ein_pausierter_vergleich_bleibt_eindeutig():
    from services.trip_selection import resolve_command_target

    p = _preset_dict("Nur-Pause", paused_at="2026-10-01T08:00:00Z")
    erg = resolve_command_target("heute", [], [p], _now(), all_locations={}, channel="telegram")
    assert erg.kind == "vergleich" and erg.target is p


def test_ac4_mehrere_pausierte_fragen_mit_allen_namen_nach():
    from services.trip_selection import resolve_command_target

    presets = [_preset_dict(f"Pause-{i}", schedule="manual") for i in range(3)]
    erg = resolve_command_target("heute", [], presets, _now(), all_locations={}, channel="telegram")
    assert erg.kind is None and erg.text
    for p in presets:
        assert p["name"] in erg.text


# ---------------------------------------------------------------------------
# AC-5: Pausen-Definition = is_silenced; archiviert bleibt unsichtbar
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pausiert", [
    {"paused_at": "2026-10-01T08:00:00Z"},
    {"schedule": "manual"},
])
def test_ac5_beide_pausen_varianten_werden_bei_heute_ausgeblendet(pausiert):
    from services.trip_selection import resolve_command_target

    presets = [
        _preset_dict("Aktiv"),
        _preset_dict("Pause", **pausiert),
        _preset_dict("Archiv", archived_at="2026-09-01T08:00:00Z"),
    ]
    erg = resolve_command_target("heute", [], presets, _now(), all_locations={}, channel="telegram")
    assert erg.kind == "vergleich" and erg.target["name"] == "Aktiv", erg.text


def test_ac5_archivierter_ist_nie_adressierbar():
    from services.trip_selection import resolve_command_target

    presets = [_preset_dict("Archiv", archived_at="2026-09-01T08:00:00Z")]
    erg = resolve_command_target("heute", [], presets, _now(), all_locations={}, channel="telegram")
    assert erg.kind is None and "Archiv" not in (erg.text or "")


# ---------------------------------------------------------------------------
# AC-6: Direktaufruf ohne neuen Parameter bleibt unverändert
# ---------------------------------------------------------------------------

def test_ac6_resolve_active_target_ohne_parameter_zaehlt_pausierte_mit():
    from services.trip_selection import resolve_active_target

    presets = _eins_aktiv_fuenf_pausiert()
    erg = resolve_active_target([], presets, _now(), all_locations={}, channel="telegram")
    assert erg.kind is None and erg.text
    for p in presets:
        assert p["name"] in erg.text


# ---------------------------------------------------------------------------
# AC-7: Premium-SMS-Rückfrage mit paarweise eindeutigen, gekürzten Namen
# ---------------------------------------------------------------------------

def _angezeigte_namen(text: str) -> list[str]:
    import re

    rumpf = text.split(": ", 1)[1].rsplit(". ", 1)[0]
    return [m.group(1).strip() for m in re.finditer(r"(?:^|, )(.+?) \((?:locations|route|Trip)\)", rumpf)]


def test_ac7_gekuerzte_namen_sind_paarweise_verschieden_und_passen_in_160():
    from services.trip_selection import _rueckfrage_text

    kandidaten = [
        ("vergleich", "Alpenrunde Nord"),
        ("vergleich", "Alpenrunde Süd"),
        ("vergleich", "Brenner"),
        ("vergleich", "Chiemsee"),
    ]
    text = _rueckfrage_text(kandidaten, "premium_sms")
    namen = _angezeigte_namen(text)
    assert len(namen) == 4, text
    assert len({n.lower() for n in namen}) == 4, f"nicht unterscheidbar: {text!r}"
    assert all(len(n) >= 4 for n in namen), text
    # #3200: Budget ist das Premium-Limit 153 (CHANNEL_LIMITS), nicht 160.
    assert len(text) <= 153, (len(text), text)


def test_ac7_gleiche_vier_zeichen_anfaenge_mit_umlauten():
    from services.trip_selection import _rueckfrage_text

    kandidaten = [
        ("vergleich", "Zillertal Nord"),
        ("vergleich", "Zillertal Süd"),
        ("vergleich", "Zillergrund"),
    ]
    text = _rueckfrage_text(kandidaten, "premium_sms")
    namen = _angezeigte_namen(text)
    assert len(namen) == 3, text
    assert len({n.lower() for n in namen}) == 3, f"nicht unterscheidbar: {text!r}"
    assert len(text) <= 153, text


def test_ac7_telegram_bleibt_bei_vollen_namen():
    from services.trip_selection import _rueckfrage_text

    text = _rueckfrage_text(
        [("vergleich", "Zillertal Nord"), ("vergleich", "Zillertal Süd")], "telegram",
    )
    assert "Zillertal Nord" in text and "Zillertal Süd" in text


# #3200 F001: die Grenze 153 exakt bewachen (153 passt, 154 nicht). Die
# ungekuerzte englische Fassung (Telegram-Pfad, lang="en") hat dieselbe Form
# wie die Premium-Rueckfrage mit voller Laenge und belegt die Ausgangslaenge
# unabhaengig vom Budget.
_GRENZE_153 = [
    ("vergleich", "Karwendel Hoehenwege"),
    ("vergleich", "Chiemsee Runden"),
    ("vergleich", "Dolomiten Hoch"),
]
_GRENZE_154 = [
    ("vergleich", "Karwendel Hoehenwege"),
    ("vergleich", "Chiemsee Runden"),
    ("vergleich", "Dolomiten Hoehe"),
]


def test_3200_rueckfrage_mit_genau_153_zeichen_behaelt_volle_namen():
    from services.trip_selection import _rueckfrage_text

    voll = _rueckfrage_text(_GRENZE_153, "telegram", "en")
    assert len(voll) == 153, (len(voll), voll)
    text = _rueckfrage_text(_GRENZE_153, "premium_sms")
    assert text == voll, f"153 Zeichen passen ins Budget, trotzdem gekuerzt: {text!r}"
    assert _angezeigte_namen(text) == [n for _, n in _GRENZE_153], text


def test_3200_rueckfrage_mit_154_zeichen_wird_auf_naechste_eindeutige_laenge_gekuerzt():
    from services.trip_selection import _rueckfrage_text

    voll = _rueckfrage_text(_GRENZE_154, "telegram", "en")
    assert len(voll) == 154, (len(voll), voll)
    text = _rueckfrage_text(_GRENZE_154, "premium_sms")
    assert len(text) == 152, (len(text), text)
    assert _angezeigte_namen(text) == [
        "Karwendel Hoehenweg", "Chiemsee Runden", "Dolomiten Hoehe"], text
    assert "e.g. 'Karwendel Hoehenweg pause'." in text, text


# #3200 F002 / AC-3: passt keine eindeutige Laenge in 153, nimmt der Fallback
# die KUERZESTE eindeutige Laenge (hier 6: "Hoehe0".."Hoehe9"; bei 5 waeren
# alle gleich "Hoehe"), nicht die laengste.
def test_3200_fallback_nimmt_kuerzeste_eindeutige_laenge_wenn_nichts_in_153_passt():
    from services.trip_selection import _rueckfrage_text

    kandidaten = [("vergleich", f"Hoehe{i} Nordroute") for i in range(10)]
    text = _rueckfrage_text(kandidaten, "premium_sms")
    namen = _angezeigte_namen(text)
    assert namen == [f"Hoehe{i}" for i in range(10)], text
    assert len(text) > 153, (len(text), text)  # Eindeutigkeit vor Laenge


# ---------------------------------------------------------------------------
# AC-8: Antwort-Parser löst eindeutiges Präfix (>= 4 Zeichen) auf
# ---------------------------------------------------------------------------

def test_ac8_match_leading_name_eindeutiges_praefix_trifft():
    from services.trip_command_processor import match_leading_name

    presets = [_preset_dict("München Nord"), _preset_dict("Hamburg Hafen")]
    treffer = match_leading_name("Muen pause", [], presets)
    assert treffer is not None, "gekürzter Rückfrage-Name wird nicht gefunden"
    prefix, rest, kind, ziel = treffer
    assert (prefix, rest, kind) == ("Muen", "pause", "vergleich")
    assert ziel["name"] == "München Nord"


def test_ac8_match_leading_name_mehrdeutiges_praefix_waehlt_keinen():
    from services.trip_command_processor import match_leading_name

    presets = [_preset_dict("München Nord"), _preset_dict("München Süd")]
    treffer = match_leading_name("Muen pause", [], presets)
    assert treffer is not None
    assert treffer[2] is None and treffer[3] is None


def test_ac8_match_leading_name_praefix_unter_vier_zeichen_loest_nichts_auf():
    from services.trip_command_processor import match_leading_name

    presets = [_preset_dict("München Nord")]
    assert match_leading_name("Mue pause", [], presets) is None


def test_ac8_match_leading_name_exakt_schlaegt_praefix():
    from services.trip_command_processor import match_leading_name

    presets = [_preset_dict("Muen"), _preset_dict("München Nord")]
    treffer = match_leading_name("Muen pause", [], presets)
    assert treffer is not None and treffer[3]["name"] == "Muen"


def test_ac8_praefix_braucht_gueltigen_befehl_im_rest():
    from services.trip_command_processor import match_leading_name

    presets = [_preset_dict("München Nord")]
    assert match_leading_name("Muen blabla", [], presets) is None


def test_ac8_find_compare_preset_praefix(user_ids):
    from services.trip_command_processor import TripCommandProcessor

    uid = user_ids()
    p = _preset(uid, "München Nord")
    _preset(uid, "Hamburg Hafen")
    proc = TripCommandProcessor()
    assert (proc._find_compare_preset("Muen", uid) or {}).get("id") == p["id"]
    assert proc._find_compare_preset("Mue", uid) is None


def test_ac8_find_compare_preset_mehrdeutiges_praefix_ist_none(user_ids):
    from services.trip_command_processor import TripCommandProcessor

    uid = user_ids()
    _preset(uid, "München Nord")
    _preset(uid, "München Süd")
    assert TripCommandProcessor()._find_compare_preset("Muen", uid) is None


def test_ac8_roundtrip_rueckfrage_dann_gekuerzte_antwort_pausiert_richtigen(
    monkeypatch, user_ids,
):
    """Bug aus Nutzersicht: Premium-SMS-Rückfrage kürzt die Namen, die
    Antwort mit genau diesem Namen muss den richtigen Vergleich pausieren.
    #3133: Premium-Antworten werden hart auf 153 Zeichen gekürzt (``~``);
    das Szenario hält die Rückfrage darunter (kurze, früh eindeutige Namen
    der pausierten Presets), damit sie vollständig ankommt."""
    uid = user_ids()
    _nutzer_mit_tier(uid)
    _trip(uid, "Korsika", start_offset_days=-1)
    ziel = _preset(uid, "Hamburg Hafenrunde Nordseekueste")
    andere = _preset(uid, "München Nord Isarauen Wanderung")
    _preset(uid, "Zp", paused_at="2026-10-01T08:00:00Z", schedule="manual")

    sent1, calls1 = _via_premium_sms(monkeypatch, uid, "pause")
    assert calls1 == [] and len(sent1) == 1
    text = sent1[0]
    # #3200: Die Kürzlänge richtet sich nach dem Premium-Budget 153, daher kommt
    # die Rückfrage samt Beispiel-Hinweis vollständig an (kein ``~`` mehr).
    assert len(text) <= 153, text
    assert "~" not in text and text.endswith(" pause'."), (
        f"Rückfrage samt Antwort-Hinweis muss vollständig ankommen: {text!r}"
    )
    liste = text.split(". Reply", 1)[0]
    assert "~" not in liste and liste.count("(locations)") == 3, (
        f"Kandidatenliste muss vollständig (ohne Kürzungs-~) ankommen: {text!r}"
    )
    namen = _angezeigte_namen(text)
    kurz = next(n for n in namen if n.lower().startswith("hamb"))
    assert len(kurz) < len("Hamburg Hafenrunde Nordseekueste"), (
        f"Testvoraussetzung: Name muss gekürzt sein: {text!r}"
    )

    _via_premium_sms(monkeypatch, uid, f"{kurz} pause")

    assert _read(uid, ziel["id"])["schedule"] == "manual", f"Antwort auf {text!r} löste nichts auf"
    assert _read(uid, andere["id"])["schedule"] != "manual"


# ---------------------------------------------------------------------------
# AC-9: Zwei Nutzer, getrennte Preset-Listen
# ---------------------------------------------------------------------------

def test_ac9_pausen_eines_nutzers_beeinflussen_den_anderen_nicht(monkeypatch, user_ids):
    ua, ub = user_ids(), user_ids()
    _nutzer_mit_tier(ua)
    _nutzer_mit_tier(ub)
    for i in range(3):
        _preset(ua, f"A-Pause-{i}", paused_at="2026-10-01T08:00:00Z", schedule="manual")
    _preset(ub, "B-Aktiv")
    for i in range(2):
        _preset(ub, f"B-Pause-{i}", paused_at="2026-10-01T08:00:00Z", schedule="manual")

    sent_a, calls_a = _via_premium_sms(monkeypatch, ua, "heute")
    calls_a = list(calls_a)
    sent_b, calls_b = _via_premium_sms(monkeypatch, ub, "heute")

    assert calls_a == [] and sent_a and "Ambiguous" in sent_a[0], sent_a
    assert all("B-" not in s for s in sent_a)
    assert len(calls_b) == 1, f"B muss eindeutig auf B-Aktiv zeigen: {sent_b!r}"
    assert not any("Ambiguous" in s for s in sent_b)


# ---------------------------------------------------------------------------
# Adversary-Nachträge (Fix-Loop 1): Kürzung, Trip-Vorrang, gefalteter Treffer
# ---------------------------------------------------------------------------

def test_ac7_kuerzung_bleibt_eindeutig_wenn_160_zeichen_nicht_reichen():
    """F001: Acht Namen mit gleichem Anfang ``Zillertal `` passen selbst auf
    vier Zeichen gekürzt nicht in 160 Zeichen. Eindeutigkeit hat Vorrang:
    jeder angezeigte Name muss sich (gefaltet) von allen anderen unterscheiden,
    sonst kann der Nutzer mit keinem davon antworten."""
    from services.trip_command_processor import _norm_gefaltet
    from services.trip_selection import _rueckfrage_text

    namen_voll = [
        "Zillertal Nord", "Zillertal Süd", "Zillertal Ost", "Zillertal West",
        "Zillertal Mitte", "Zillertal Höhe", "Zillertal Ährental", "Zillertal Ötz",
    ]
    text = _rueckfrage_text([("vergleich", n) for n in namen_voll], "premium_sms")
    namen = _angezeigte_namen(text)
    assert len(namen) == 8, text
    gefaltet = [_norm_gefaltet(n) for n in namen]
    assert len(set(gefaltet)) == 8, f"gekürzte Namen kollidieren: {text!r}"
    assert all(len(n) >= 4 for n in namen), text
    # Jeder angezeigte Name muss genau einen Kandidaten bezeichnen.
    for kurz in gefaltet:
        passt = [n for n in namen_voll if _norm_gefaltet(n).startswith(kurz)]
        assert len(passt) == 1, (kurz, passt, text)


@pytest.mark.parametrize("kanal", ["telegram", "premium_sms"])
def test_ac8_exakter_trip_name_schlaegt_vergleichs_praefix_im_eingang(
    monkeypatch, user_ids, kanal,
):
    """F002: Trip ``Korsika`` + Ortsvergleich ``Korsika Nordkueste``. Der
    Befehl ``Korsika pause`` meint exakt den Trip -- das Vergleichs-Präfix
    darf keine Mehrdeutigkeits-Rückfrage auslösen und nichts pausieren."""
    uid = user_ids()
    _nutzer_mit_tier(uid)
    _trip(uid, "Korsika", start_offset_days=-1)
    vergleich = _preset(uid, "Korsika Nordkueste")

    sent, calls = _ZIELLOSE_KANAELE[kanal](monkeypatch, uid, "Korsika pause")

    assert len(calls) == 1, f"process() muss laufen, Antworten: {sent!r}"
    assert not any("Mehrdeutig" in s or "Ambiguous" in s for s in sent), sent
    assert _read(uid, vergleich["id"])["schedule"] == "daily", (
        "Vergleich wurde statt des Trips pausiert"
    )


def test_ac8_exakter_trip_name_resolve_vergleich_bleibt_im_trip_pfad(user_ids):
    """F002 auf Ebene ``_resolve_vergleich``: exakter Trip-Treffer ⇒ ``None``
    (Trip-Pfad läuft weiter), keine Rückfrage."""
    from services.trip_command_processor import InboundMessage, TripCommandProcessor

    uid = user_ids()
    _trip(uid, "Korsika", start_offset_days=-1)
    _preset(uid, "Korsika Nordkueste")
    msg = InboundMessage(
        trip_name="Korsika", body="### pause", sender="test", channel="telegram",
        received_at=_now(), user_id=uid,
    )
    assert TripCommandProcessor()._resolve_vergleich(msg) is None


def test_ac8_gefalteter_exakter_vergleichsname_schlaegt_laengeren_praefix(user_ids):
    """F003: Vergleiche ``Zürich`` und ``Zürich Nord``. Die gefaltete Antwort
    ``Zuerich`` (so zeigt die Premium-SMS-Rückfrage den Namen) trifft exakt
    ``Zürich`` -- nicht mehrdeutig, obwohl sie auch Präfix von ``Zürich Nord``
    ist."""
    from services.trip_command_processor import TripCommandProcessor

    uid = user_ids()
    ziel = _preset(uid, "Zürich")
    _preset(uid, "Zürich Nord")
    treffer = TripCommandProcessor()._find_compare_preset("Zuerich", uid)
    assert treffer is not None, "gefalteter exakter Name wurde als mehrdeutig verworfen"
    assert treffer["id"] == ziel["id"]
