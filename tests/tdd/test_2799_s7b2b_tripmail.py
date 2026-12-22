"""#2799 S7b2b / #3923 (S7b2f2a): Trip-Mail zeigt Nullgrad-/Schneefallgrenze ABSOLUT,
Ton relativ zur hoechsten Stelle (PO 21.12.2026, loest die relative Anzeige ab).

SPEC: docs/specs/modules/feat_2799_s7b2b_tripmail.md (AC-1 bis AC-12).
Kontext: docs/context/feat-2799-s7b2b-tripmail.md.

Bis zur Aktivierung (S7b2f) stehen beide Metriken nicht in ``AMPEL_LESER``.
Die Wirkungstests simulieren die Aktivierung zur Laufzeit:

- ``app.ampel.AMPEL_LESER`` um ``freezing_level``/``snowfall_limit`` erweitert
  (einzige Lesestelle, wie S7b2a),
- fuer die neue Schneefallgrenze-Pille zusaetzlich die Weisse Liste
  ``helpers._PILL_CATALOG_ORDER`` (Eintrag kommt laut Spec erst in S7b2f),
- im Validator ``_AMPEL_SPALTEN`` um beide Metriken.

Mails entstehen ueber den echten Versandweg (``NotificationService`` ->
``TripReportFormatter`` -> ``ampel_mit_bezug(…, bezug_fuer(stage_stats))``),
einzige Naht ist der Transport-Aufzeichner. Vorlage Alpen-Trekking:
Nullgradgrenze unten rot -300 / orange 0 / gelb 300, Schneefallgrenze unten
rot -500 / orange 0 / gelb 300 (relativ zur hoechsten Stelle). Bei 2400 m:
Nullgrad absolut rot <2100, orange <2400, gelb <2700; Schneefall rot <1900,
orange <2400, gelb <2700.

Kein ``Mock()``/``patch()``/``MagicMock``. Import je Testfunktion bzw. Helfer.
"""
from __future__ import annotations

import copy
import re

import pytest
from freezegun import freeze_time

import app.ampel
from tests.tdd.test_2799_s7a1_ampel_ableitung import FOLGE, JETZT_UTC, TZ, _nacht, _segment
from tests.tdd.test_2799_s7a2_ampel_aktivierung import (
    PILLE_STUFE,
    _daten,
    _pillen,
    _spalte,
    _validator_frisch,
)

RELATIV = ("freezing_level", "snowfall_limit")
FZ, SL = "0°Line", "SnowL"
MINUS = "−"
FOLGE_S7B2B = [*FOLGE, "snowfall_limit"]
#: Ton -> Kompakt-Praefix (``compact._severity_prefix``), von Hand.
KOMPAKT_PRAEFIX = {"ampel_yellow": "!", "ampel_orange": "!!", "ampel_red": "!!!"}


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------

def _aktiviert(monkeypatch, *, pille_schneefall: bool = True) -> None:
    """Simulation S7b2f: beide Metriken in ``AMPEL_LESER``; auf Wunsch die
    Schneefallgrenze auch in der Pillen-Weissen-Liste."""
    from output.renderers.email import helpers

    monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))
    if pille_schneefall and "snowfall_limit" not in helpers._PILL_CATALOG_ORDER:
        monkeypatch.setattr(helpers, "_PILL_CATALOG_ORDER",
                            [*helpers._PILL_CATALOG_ORDER, "snowfall_limit"])


def _stats(max_m) -> dict:
    return {"distance_km": 12.0, "ascent_m": 900.0, "descent_m": 100.0, "max_elevation_m": max_m}


def _mail(monkeypatch, *, stats: dict, lang: str = "de", email_format: str = "full",
          stunden: dict | None = None, **wetter) -> dict[str, str]:
    """Abend-Briefing Alpen-Trekking (Mail roh) ueber ``NotificationService``.
    Rueckgabe ``{"html", "plain"}`` bzw. bei ``compact`` ``{"compact"}``."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil
    from tests.tdd.test_einstellung_gleich_mail_validatoren import _sprache_setzen

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    daten = copy.deepcopy(_daten("alpen-trekking", FOLGE_S7B2B, trip_id="s7b2b-tripmail"))
    daten["report_config"]["email_format"] = email_format
    with freeze_time(JETZT_UTC):
        uid = frisches_profil()
        _sprache_setzen(uid, lang)
        trip = load_trip(daten, user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        rc = trip.report_config
        anfrage = TripReportRequest(
            trip=trip, report_type="evening", segment_weather=[_segment(stunden, **wetter)],
            trip_tz=TZ, night_weather=_nacht(stunden, **wetter), stage_name="E1",
            stage_stats=stats, report_config=rc, display_config=trip.display_config,
            send_email=True, send_sms=False, send_telegram=False, send_premium_sms=False,
        )
        ergebnis = NotificationService(user_id=uid).send_trip_report(anfrage)
    assert ergebnis.sent, f"Vorbedingung: Briefing versendet: {ergebnis}"
    mail = mit.sendungen("email")
    assert len(mail) == 1, f"Vorbedingung: genau eine Mail: {mit!r}"
    if email_format == "compact":
        return {"compact": mail[0]["body"]}
    return {"html": mail[0]["body"], "plain": mail[0]["plain_text_body"]}


def _pille(html: str, *anfaenge: str) -> tuple[str, str]:
    """(Text, Ton) der einen Pille, deren Text mit einem der ``anfaenge`` beginnt."""
    treffer = [(t, PILLE_STUFE.get(bg, f"? {bg}")) for t, bg in _pillen(html).items()
               if t.startswith(anfaenge)]
    assert len(treffer) == 1, f"genau eine Pille {anfaenge} erwartet: {_pillen(html)}"
    return treffer[0]


def _keine_pille(html: str, *anfaenge: str) -> None:
    treffer = [t for t in _pillen(html) if t.startswith(anfaenge)]
    assert not treffer, f"keine Pille {anfaenge} erwartet: {treffer}"


def _zeilen(text: str, *stichworte: str) -> list[str]:
    return [z.strip() for z in text.splitlines() if any(s in z for s in stichworte)]


def _ton(stufe: str) -> str:
    return "neutral" if stufe == "neutral" else f"ampel_{stufe}"


# Fixture-Wetter: Nullgrad 2800 m (gruen bei 2400), Schneefall 2000 m (orange).
_FZ_GRUEN = {"freezing_level_m": 2800}


# ---------------------------------------------------------------------------
# #3923 (S7b2f2a, PO 21.12.2026): Pille zeigt die Grenze ABSOLUT in m ueber Meer,
# Ton relativ zur hoechsten Stelle (E2 der Gesamt-Spec abgeloest).
# ---------------------------------------------------------------------------

def _ampel_2400() -> dict:
    from app.ampel import ampel_mit_bezug, resolve_ampel

    return ampel_mit_bezug(resolve_ampel({"ampel": {"template": "alpen-trekking"}}), 2400)


#: Nullgrad 2310 m ueber den Tag, 2550 m um 15:00 (Hoechstwert); Bezug 2400 m.
_FZ_SPANNE = {"stunden": {15: {"freezing_level_m": 2550}}, "freezing_level_m": 2310}
FZ_DE = "0°-Linie 2.310–2.550 m · Max 15:00"


def test_ac1_nullgrad_absolut_ton_relativ_stunde_des_hoechstwerts(monkeypatch):
    """AC-1: absolute Spanne, Stunde des Hoechstwerts, Ton = schaerfster Wert
    (2310 m < 2400 m -> orange), kein Abstandstext."""
    from output.renderers.email.helpers import _pille_ampelton

    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400), **_FZ_SPANNE)
    text, ton = _pille(aus["html"], "0°-Linie")
    assert text == FZ_DE, text
    soll = _pille_ampelton("freezing_level", [2310.0, 2550.0], ampel=_ampel_2400())
    assert ton == soll == "ampel_orange", f"Ton {ton}, erwartet {soll}"
    assert "Stelle" not in text and "über" not in text and "unter" not in text, text

    klar = _zeilen(aus["plain"], "0°-Linie", "0-Linie")
    assert any("2.310–2.550 m" in z and "Stelle" not in z for z in klar), f"Klartext: {klar}"

    kompakt = _mail(monkeypatch, stats=_stats(2400), email_format="compact", **_FZ_SPANNE)["compact"]
    kz = [z for z in _zeilen(kompakt, "Linie") if "2.310" in z]
    assert len(kz) == 1 and kz[0].startswith("!! ") and not kz[0].startswith("!!! "), (
        f"Kompakt-Pille Nullgradgrenze absolut mit Praefix '!!': {_zeilen(kompakt, 'Linie')}")


def test_ac1_ton_aus_schaerfstem_wert_nicht_aus_hoechstwert(monkeypatch):
    """AC-1 (Mutation 1/7): 2310 m (orange) und 2800 m (gruen) -> orange, Stunde
    des Hoechstwerts 2800 m."""
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400), freezing_level_m=2310,
                stunden={9: {"freezing_level_m": 2800}})
    text, ton = _pille(aus["html"], "0°-Linie")
    assert text == "0°-Linie 2.310–2.800 m · Max 09:00", text
    assert ton == "ampel_orange", ton


def test_ac2_englisch_gleiche_spanne_gleicher_ton_kein_above_below(monkeypatch):
    """AC-2: EN-Pille mit derselben Spanne und demselben Ton wie DE."""
    _aktiviert(monkeypatch)
    de_text, de_ton = _pille(_mail(monkeypatch, stats=_stats(2400), **_FZ_SPANNE)["html"], "0°-Linie")
    aus = _mail(monkeypatch, stats=_stats(2400), lang="en", **_FZ_SPANNE)
    text, ton = _pille(aus["html"], "Freezing level")
    m = re.fullmatch(r"Freezing level (\S+) m · Max 15:00", text)
    assert m, text
    assert m.group(1) == de_text.split(" ")[1], (m.group(1), de_text)
    assert ton == de_ton == "ampel_orange", (ton, de_ton)
    assert "above" not in text and "below" not in text, text


@pytest.mark.parametrize("lang, anfang", [("de", "0°-Linie"), ("en", "Freezing level")])
def test_ac3_ohne_bezug_absolut_neutral_ohne_hinweis_und_stern(monkeypatch, lang, anfang):
    """AC-3: ohne ``bezug_m`` dieselbe absolute Spanne, neutral, kein Hinweis."""
    from output.renderers.email.helpers import _PILL_NEUTRAL_TONE

    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats={}, lang=lang, **_FZ_SPANNE)
    text, ton = _pille(aus["html"], anfang)
    assert re.fullmatch(rf"{anfang} 2\.310–2\.550 m · Max 15:00", text), text
    assert ton == "neutral", ton
    assert _PILL_NEUTRAL_TONE == "neutral", "Vorbedingung: neutraler Ton der Pillen"
    for verboten in ("keine Höhe bekannt", "no elevation known", "nicht bewertet", "*"):
        assert verboten not in text, f"{verboten!r} in {text!r}"
    assert {s for _t, s in _spalte(aus["html"], FZ).values()} == {"ungetoent"}


# ---------------------------------------------------------------------------
# AC-4: Schneefallgrenze-Pille absolut
# ---------------------------------------------------------------------------

_SL_SPANNE = {"stunden": {10: {"snowfall_limit_m": 2100}}, "snowfall_limit_m": 1800}


@pytest.mark.parametrize("lang, soll", [
    ("de", "Schneefallgrenze 1.800–2.100 m · Max 10:00"),
    ("en", "Snow line 1.800–2.100 m · Max 10:00"),
])
def test_ac4_pille_schneefallgrenze_absolut(monkeypatch, lang, soll):
    """AC-4: Spanne absolut, Ton = schaerfster Wert (1800 m < 1900 m -> rot)."""
    from output.renderers.email.helpers import _pille_ampelton

    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400), lang=lang, **_SL_SPANNE, **_FZ_GRUEN)
    text, ton = _pille(aus["html"], soll.split(" ")[0])
    assert text == soll, text
    assert ton == _pille_ampelton("snowfall_limit", [1800.0, 2100.0], ampel=_ampel_2400()) \
        == "ampel_red", ton

    kompakt = _mail(monkeypatch, stats=_stats(2400), lang=lang, email_format="compact",
                    **_SL_SPANNE, **_FZ_GRUEN)["compact"]
    name = "Schneefallgrenze" if lang == "de" else "Snow line"
    kz = _zeilen(kompakt, name)
    assert len(kz) == 1 and kz[0].startswith("!!! "), f"Kompakt-Pille mit Praefix '!!!': {kz}"


@pytest.mark.parametrize("lang, anfang", [("de", "Schneefallgrenze"), ("en", "Snow line")])
def test_ac4_ohne_bezug_neutral_ohne_hinweis(monkeypatch, lang, anfang):
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats={}, lang=lang, **_SL_SPANNE, **_FZ_GRUEN)
    text, ton = _pille(aus["html"], anfang)
    assert re.fullmatch(rf"{anfang} 1\.800–2\.100 m · Max 10:00", text), text
    assert ton == "neutral", ton
    assert "Höhe bekannt" not in text and "elevation" not in text and "*" not in text, text


def test_ac4_ton_gleich_pille_ampelton_und_text_absolut(monkeypatch):
    from output.renderers.email.helpers import _pill_for_metric, _pille_ampelton

    _aktiviert(monkeypatch)
    ampel = _ampel_2400()
    dps = _segment(snowfall_limit_m=2280).timeseries.data
    pille = _pill_for_metric("snowfall_limit", dps, tz=TZ, lang="de", ampel=ampel)
    assert pille is not None, "Schneefallgrenze-Pille fehlt"
    assert re.fullmatch(r"Schneefallgrenze 2\.280 m · Max \d\d:00", pille[0]), pille[0]
    assert pille[1] == _pille_ampelton("snowfall_limit", [2280.0], ampel=ampel) == "ampel_orange"


def test_ac4_schneefallgrenze_null_keine_pille_zelle_strich(monkeypatch):
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400), snowfall_limit_m=0, **_FZ_GRUEN)
    _keine_pille(aus["html"], "Schneefallgrenze")
    assert {t for t, _s in _spalte(aus["html"], SL).values()} == {"–"}, _spalte(aus["html"], SL)
    # Gegenprobe Testaufbau: mit Wert entsteht die Pille.
    mit_wert = _mail(monkeypatch, stats=_stats(2400), snowfall_limit_m=2280, **_FZ_GRUEN)
    _pille(mit_wert["html"], "Schneefallgrenze")


def test_ac4_inaktiv_keine_schneefallgrenze_pille(monkeypatch):
    from output.renderers.email.helpers import _pill_for_metric

    ampel = _ampel_2400()
    dps = _segment(snowfall_limit_m=2280).timeseries.data
    assert _pill_for_metric("snowfall_limit", dps, tz=TZ, lang="de", ampel=ampel) is None
    aus = _mail(monkeypatch, stats=_stats(2400), snowfall_limit_m=2280)
    _keine_pille(aus["html"], "Schneefallgrenze")


def test_ac1_ton_aus_ungerundeter_hoehe(monkeypatch):
    """Ton aus den ungerundeten Grenzen: 2400 < orange-Grenze 2400,4 -> orange,
    Text absolut."""
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400.4), freezing_level_m=2400)
    text, ton = _pille(aus["html"], "0°-Linie")
    assert re.fullmatch(r"0°-Linie 2\.400 m · Max \d\d:00", text), text
    assert ton == "ampel_orange", f"Ton aus ungerundeten Grenzen erwartet: {ton}"


# ---------------------------------------------------------------------------
# AC-7: Katalog ohne die relativen Pillen-Schluessel, mit neuem Schluessel
# ---------------------------------------------------------------------------

ENTFALLEN = ("mail.pille.freezing_level_bezug", "mail.pille.freezing_level_hinweis",
             "mail.pille.snowfall_limit_bezug", "mail.pille.snowfall_limit_hinweis")


def test_ac7_katalog_ohne_relative_pillen_schluessel_mit_neuem_schluessel():
    """AC-7: ueber die echte Katalog-API geladen -- die vier Schluessel sind in
    beiden Sprachen weg, ``mail.pille.schneefallgrenze`` ist in beiden da."""
    from i18n.catalog import get_catalog

    kat = get_catalog()
    for lang in ("de", "en"):
        fehlen_nicht = [k for k in ENTFALLEN if k in kat.texte[lang]]
        assert not fehlen_nicht, f"{lang}: Schluessel noch im Katalog: {fehlen_nicht}"
        assert "mail.pille.schneefallgrenze" in kat.texte[lang], f"{lang}: neuer Schluessel fehlt"
    assert "{wert}" in kat.texte["de"]["mail.pille.schneefallgrenze"] \
        and "{zeit}" in kat.texte["de"]["mail.pille.schneefallgrenze"]
    assert kat.texte["en"]["mail.pille.schneefallgrenze"].startswith("Snow line ")
    mail_de = {k for k in kat.texte["de"] if k.startswith("mail.pille.")}
    mail_en = {k for k in kat.texte["en"] if k.startswith("mail.pille.")}
    assert mail_de == mail_en, f"Paritaet mail.pille.*: {mail_de ^ mail_en}"


# ---------------------------------------------------------------------------
# AC-8: ohne Aktivierung unveraendert
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("stats", [_stats(2400), {}], ids=["mit-kennzahlen", "ohne"])
def test_ac8_ohne_aktivierung_bestandspille_und_keine_schneefallgrenze(monkeypatch, stats):
    aus = _mail(monkeypatch, stats=stats, freezing_level_m=2300)
    text, ton = _pille(aus["html"], "0°-Linie")
    assert re.fullmatch(r"0°-Linie 2\.300 m · Max \d\d:00", text), text
    assert ton == "neutral", ton
    _keine_pille(aus["html"], "Schneefallgrenze")
    assert {s for _t, s in _spalte(aus["html"], FZ).values()} == {"ungetoent"}
    kompakt = _mail(monkeypatch, stats=stats, email_format="compact",
                    freezing_level_m=2300)["compact"]
    assert not any(z.startswith("!") for z in _zeilen(kompakt, "Linie")), _zeilen(kompakt, "Linie")


# ---------------------------------------------------------------------------
# AC-9 .. AC-12: Validator
# ---------------------------------------------------------------------------

def _validator(monkeypatch):
    mod = _validator_frisch()
    monkeypatch.setattr(mod, "_AMPEL_SPALTEN", tuple(mod._AMPEL_SPALTEN) + RELATIV)
    return mod


def _soll(mod, bezug_etappen) -> dict:
    grenzen = mod._soll_modul().ampel_grenzen({"ampel": {"template": "alpen-trekking"}})
    return {"ampel": grenzen, "etappen": (), "bezug_etappen": list(bezug_etappen)}


def _befunde(fehler: list[str], *spalten: str) -> list[str]:
    return [f for f in fehler if any(f"'{s}'" in f for s in spalten)]


def _ohne_kachel(html: str) -> str:
    """Kennzahlen-Kachel "Max Höhe" unkenntlich (Bezugsquelle HTML entfernt)."""
    neu = html.replace("Max Höhe", "Etwas").replace("Max H&ouml;he", "Etwas")
    assert neu != html, "Testaufbau: Kachel Max Höhe in der Mail"
    return neu


def _ohne_max_klartext(plain: str) -> str:
    neu = re.sub(r"max\.\s*\d+\s*m", "", plain)
    assert neu != plain, "Testaufbau: 'max. N m' im Klartext"
    return neu


def _ohne_bezugspillen(html: str) -> str:
    neu = re.sub(r"(0°-Linie|Schneefallgrenze)[^<]*", "", html)
    assert neu != html, "Testaufbau: Pillen in der Mail"
    return neu


def _mail_2300(monkeypatch) -> dict[str, str]:
    _aktiviert(monkeypatch)
    return _mail(monkeypatch, stats=_stats(2400), freezing_level_m=2300)


@pytest.mark.parametrize("quelle", ["kachel", "klartext", pytest.param("pille", marks=pytest.mark.skip(
    reason="S7b2f2d (#3926): Bezug aus relativer Pille entfaellt mit der Absolutanzeige"))])
def test_ac9_korrekte_mail_besteht_ohne_befund(monkeypatch, quelle):
    aus = _mail_2300(monkeypatch)
    mod = _validator(monkeypatch)
    html, plain = aus["html"], aus["plain"]
    if quelle in ("klartext", "pille"):
        html = _ohne_kachel(html)
    if quelle == "pille":
        plain = _ohne_max_klartext(plain)
    fehler = mod._soll_ampel(html, plain, _soll(mod, [2400]), "de")
    assert not fehler, f"Bezugsquelle {quelle}: {fehler}"


def test_ac10_falsch_getoente_relative_spalte_ist_befund(monkeypatch):
    aus = _mail_2300(monkeypatch)
    mod = _validator(monkeypatch)
    falsch = re.sub(r'(<td\b[^>]*?)background:#[0-9a-fA-F]{6};?([^>]*data-label="0°Line")',
                    r"\1\2", aus["html"])
    assert falsch != aus["html"], "Testaufbau: getoente 0°Line-Zellen"
    fehler = mod._soll_ampel(falsch, aus["plain"], _soll(mod, [2400]), "de")
    assert _befunde(fehler, FZ), f"entfaerbte statt orange 0°Line-Zelle nicht gemeldet: {fehler}"


def test_ac10_gruen_statt_orange_ist_befund(monkeypatch):
    """AC-10: 0°Line-Zellen in der GRUENEN Ampelfarbe des Renderers statt orange."""
    from output.renderers.email.design_tokens import tone_css

    gruen = tone_css("green")[0]
    aus = _mail_2300(monkeypatch)
    mod = _validator(monkeypatch)
    falsch = re.sub(r'(<td\b[^>]*?background:)#[0-9a-fA-F]{6}(;?[^>]*data-label="0°Line")',
                    rf"\g<1>{gruen}\2", aus["html"])
    assert falsch != aus["html"], "Testaufbau: getoente 0°Line-Zellen"
    stufen = {s for _t, s in _spalte(falsch, FZ).values()}
    assert stufen == {f"? {gruen}"}, f"Testaufbau: Zellen gruen (Renderer-Farbe {gruen}): {stufen}"
    fehler = mod._soll_ampel(falsch, aus["plain"], _soll(mod, [2400]), "de")
    assert _befunde(fehler, FZ), f"gruen statt orange 0°Line-Zelle nicht gemeldet: {fehler}"


def test_ac11_bezug_nicht_in_etappen_ist_befund(monkeypatch):
    aus = _mail_2300(monkeypatch)
    mod = _validator(monkeypatch)
    fehler = mod._soll_ampel(aus["html"], aus["plain"], _soll(mod, [2500, 1800]), "de")
    assert any("Bezug" in f for f in fehler), f"Bezug 2400 nicht in {{2500, 1800}}: {fehler}"


def test_ac11_kachel_bezug_nicht_in_etappen_ohne_pillen_ist_befund(monkeypatch):
    """Adversary F002: ohne Bezugspillen meldet nur die Gegenprobe des
    Mail-Bezugs (Kachel „Max Höhe" 2400) gegen ``bezug_etappen``."""
    aus = _mail_2300(monkeypatch)
    mod = _validator(monkeypatch)
    html = _ohne_bezugspillen(aus["html"])
    fehler = mod._soll_ampel(html, aus["plain"], _soll(mod, [2500, 1800]), "de")
    assert not any("Pille" in f for f in fehler), f"Testaufbau: keine Pillen-Befunde: {fehler}"
    assert any(f.startswith("SOLL: Bezug 2400 m der Mail nicht in den Etappen-Maximalhoehen")
               for f in fehler), f"Mail-Bezug 2400 nicht in {{2500, 1800}}: {fehler}"


def test_ac11_hinweis_ohne_bezug_keine_rohen_grenzen(monkeypatch):
    """Adversary F003: ohne Bezug gelten fuer relative Spalten keine Grenzen.
    Roh als absolute Grenzen gelesen (oben gelb 300 / orange 800 / rot 1500)
    waere die ungefaerbte 0°Line-Zelle 2300 m rot -- das darf kein Befund sein."""
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats={}, freezing_level_m=2300)
    mod = _validator(monkeypatch)
    soll = _soll(mod, [2400])
    for mid in RELATIV:
        soll["ampel"][mid] = {"upper": {"yellow": 300, "orange": 800, "red": 1500}, "lower": {}}
    assert {s for _t, s in _spalte(aus["html"], FZ).values()} == {"ungetoent"}
    fehler = mod._soll_ampel(aus["html"], aus["plain"], soll, "de")
    assert not _befunde(fehler, FZ, SL), fehler


def test_ac11_gefaerbt_ohne_quelle_und_ohne_hinweis_ist_befund(monkeypatch):
    aus = _mail_2300(monkeypatch)
    mod = _validator(monkeypatch)
    html = _ohne_bezugspillen(_ohne_kachel(aus["html"]))
    fehler = mod._soll_ampel(html, _ohne_max_klartext(aus["plain"]), _soll(mod, [2400]), "de")
    assert any("Bezug" in f for f in fehler), f"gefaerbte relative Spalte ohne Bezugsquelle: {fehler}"


@pytest.mark.skip(reason="S7b2f2d (#3926): Validator liest den Bezug noch aus der relativen Pille; folgt der Absolutanzeige")
def test_ac11_hinweis_mit_ungefaerbten_spalten_besteht(monkeypatch):
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats={}, freezing_level_m=2300)
    assert "keine Höhe bekannt" in aus["html"], "Vorbedingung: Hinweis in der Mail"
    mod = _validator(monkeypatch)
    fehler = mod._soll_ampel(aus["html"], aus["plain"], _soll(mod, [2400]), "de")
    assert not _befunde(fehler, FZ, SL) and not any("Bezug" in f for f in fehler), fehler


def _trip_zwei_etappen() -> dict:
    from tests.tdd._einstellung_gleich_mail_trip_fixtures import trip_json

    daten = trip_json(["temperature", "freezing_level"], display={"ampel": {"template": "alpen-trekking"}})
    for st, hoehen in zip(daten["stages"], ([1800, 2400, 2100], [2000, 2650, 2200])):
        st["waypoints"] = [{"id": f"{st['id']}-{i}", "name": f"P{i}", "lat": 47.2 + i * 0.01,
                            "lon": 11.4 + i * 0.01, "elevation_m": h} for i, h in enumerate(hoehen)]
    daten["stages"] = daten["stages"][:2]
    return daten


def test_ac12_trip_soll_liefert_bezug_je_etappe():
    mod = _validator_frisch()
    soll = mod._soll_modul().trip_soll(_trip_zwei_etappen())
    assert sorted(soll.get("bezug_etappen") or []) == [2400, 2650], soll.get("bezug_etappen")


@pytest.mark.parametrize("text", [
    "0°-Linie +250 m über höchster Stelle (2650 m) · 10:00",
    "Schneefallgrenze -120 m unter höchster Stelle (2280 m) · 06:00",
    f"Schneefallgrenze {MINUS}120 m unter höchster Stelle (2280 m) · 06:00",
    "0°-Linie +130 m über höchster Stelle (2780 m) · 10:00",  # eigener Bezug 2650
    "0°-Linie +250 m über höchster Stelle (2651 m) · 10:00",  # Toleranz 1 m
])
def test_ac12_pillen_check_besteht(text):
    mod = _validator_frisch()
    assert mod.pruefe_bezug_pille(text, [2400, 2650], "de") is None, text


def test_ac12_pillen_check_englisch_besteht():
    mod = _validator_frisch()
    assert mod.pruefe_bezug_pille(
        f"Snow line {MINUS}120 m below highest point (2280 m) · 06:00", [2400], "en") is None


@pytest.mark.parametrize("text", [
    "0°-Linie +250 m über höchster Stelle (2652 m) · 10:00",   # 2 m daneben
    f"Schneefallgrenze {MINUS}120 m unter höchster Stelle (2282 m) · 06:00",
])
def test_ac12_pillen_check_findet_abweichung(text):
    mod = _validator_frisch()
    befund = mod.pruefe_bezug_pille(text, [2400, 2650], "de")
    assert befund, f"Abweichung um 2 m nicht gemeldet: {text}"


@pytest.mark.skip(reason="S7b2f2d (#3926): Validator liest den Bezug noch aus der relativen Pille; folgt der Absolutanzeige")
def test_ac12_falsche_pille_in_echter_mail_ist_befund(monkeypatch):
    aus = _mail_2300(monkeypatch)
    mod = _validator(monkeypatch)
    falsch = aus["html"].replace("höchster Stelle (2300 m)", "höchster Stelle (2302 m)")
    assert falsch != aus["html"], "Testaufbau: Nullgrad-Pille in der Mail"
    fehler = mod._soll_ampel(falsch, aus["plain"], _soll(mod, [2400]), "de")
    assert any("Pille" in f or "Bezug" in f for f in fehler), fehler


# ---------------------------------------------------------------------------
# Adversary-Mutationsprobe: ``messwerte`` / ``NULL_KEIN_WERT`` (Entscheid 4)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("wert", [0, -50])
def test_nullgrad_null_und_negativ_bleibt_pille_in_mail(monkeypatch, wert):
    """Mutation F001: nur die Schneefallgrenze kennt „<= 0 = kein Wert";
    eine Nullgradgrenze von 0 bzw. -50 m ist ein echter Wert (rot bei 2400 m),
    absolut angezeigt (Minus ASCII oder U+2212)."""
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400), freezing_level_m=wert)
    text, ton = _pille(aus["html"], "0°-Linie")
    assert re.fullmatch(rf"0°-Linie [-{MINUS}]?{abs(wert)} m · Max \d\d:00", text), (
        f"Nullgradgrenze {wert} m muss als Wert in der Pille stehen: {text!r}")
    assert ton == "ampel_red", f"Nullgradgrenze {wert} m bei 2400 m ist rot: {ton}"


def test_schneefall_fehlende_stunden_fallen_weg_ohne_absturz(monkeypatch):
    """Mutation F002: fehlende Werte (``None``) neben vorhandenen fallen weg."""
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400), stunden={6: {"snowfall_limit_m": 2280}},
                snowfall_limit_m=None, **_FZ_GRUEN)
    text, ton = _pille(aus["html"], "Schneefallgrenze")
    assert text == "Schneefallgrenze 2.280 m · Max 06:00", text
    assert ton == "ampel_orange", ton


@pytest.mark.parametrize("wert, pille", [(1, True), (0, False)])
def test_schneefall_grenzwert_ein_meter_bleibt_null_faellt_weg(monkeypatch, wert, pille):
    """Mutation F003: Grenze ist ``<= 0`` -- 1 m bleibt ein Wert, 0 nicht."""
    _aktiviert(monkeypatch)
    aus = _mail(monkeypatch, stats=_stats(2400), snowfall_limit_m=wert, **_FZ_GRUEN)
    if pille:
        text, _ton = _pille(aus["html"], "Schneefallgrenze")
        assert text.startswith("Schneefallgrenze 1 m · Max "), text
    else:
        _keine_pille(aus["html"], "Schneefallgrenze")


def test_messwerte_direkt_null_kein_wert_nur_schneefallgrenze():
    """F001-F003 am Ort der Regel: ``messwerte`` mit echten Datenpunkten."""
    from output.metric_format import messwerte

    def pkt(h, **w):
        return _segment(**w).timeseries.data[h]

    fz = [pkt(6, freezing_level_m=0), pkt(7, freezing_level_m=-50), pkt(8, freezing_level_m=None)]
    assert [w for w, _ts in messwerte("freezing_level", fz)] == [0, -50]
    sl = [pkt(6, snowfall_limit_m=None), pkt(7, snowfall_limit_m=2280),
          pkt(8, snowfall_limit_m=None), pkt(9, snowfall_limit_m=1),
          pkt(10, snowfall_limit_m=0), pkt(11, snowfall_limit_m=-20)]
    paare = messwerte("snowfall_limit", sl)
    assert [w for w, _ts in paare] == [2280, 1]
    assert [ts for _w, ts in paare] == [sl[1].ts, sl[3].ts]
