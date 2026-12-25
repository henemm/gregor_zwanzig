"""Alarm-Mail-Prüfer an Farbgrenze, Mitternacht, Einzel-Karte „Temp“, kaputten Daten (#3954).

Spec: docs/specs/fast/fix-3954-alarm-farbgrenze.md (AC-1..AC-8).

Die Mails entstehen aus dem ECHTEN Produktpfad (Loader -> ``ampel_alarm._ereignis`` ->
``to_alert_message`` -> ``render_channel_texts`` -> ``build_mime_message``, Bausteine aus
``tests/helpers/gen_deviation_alert_fixtures.py``); das Produkt ist das Orakel für das
Farbpaar. Der Prüfer läuft als Prozess mit ``--eml`` aus einer Hook-Kopie
(``validator_lauf``). Struktur der Stundenzeilen und Aktivierung prüfen die Prüfer-Funktionen
direkt, die Aktivierung gegen Lader + ``alarmfaehige_felder`` als Orakel. Kein Mock-Theater.
"""
from __future__ import annotations

import copy
import email
import importlib.util
import json
from dataclasses import replace
from email import policy
from pathlib import Path

import pytest

from tests.helpers import gen_deviation_alert_fixtures as gen
from tests.helpers.mail_lang_fixture import _setze_text, validator_lauf

NAME = "deviation_alert_mail_validator"
ROOT = Path(__file__).resolve().parents[1]
PRUEFER = ROOT / ".claude" / "hooks" / f"{NAME}.py"
FARBWORT = {"de": {"green": "grün", "yellow": "gelb", "orange": "orange", "red": "rot"},
            "en": {"green": "green", "yellow": "yellow", "orange": "orange", "red": "red"}}


def _pruefer():
    spec = importlib.util.spec_from_file_location(f"{NAME}_3954", PRUEFER)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _konfig(vorlage: str, metriken: list) -> dict:
    konfig = gen.trip_konfig("t3954", gust_form="raw", precip_form="raw")
    konfig["id"], konfig["name"] = "testtour-3954", "Testtour"
    dc = konfig["display_config"]
    dc["trip_id"], dc["ampel"] = konfig["id"], {"template": vorlage}
    dc["metrics"] = [{"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
                     for i, m in enumerate(metriken)]
    dc["placements"]["rows"] = [{"metric_id": m, "formats": {"email": "raw", "telegram": "raw"}}
                                for m in metriken]
    konfig["alert_rules"] = []
    return konfig


def _produkt_mail(konfig: dict, feld_name: str, alt: float, neu: float, lang: str):
    """(MIME-Bytes, Farbpaar des Produkts) für EIN Ampel-Ereignis aus Rohwerten."""
    from app.ampel import resolve_ampel
    from app.loader import load_trip_from_dict
    from output.renderers.alert.project import to_alert_message
    from services import ampel_alarm
    from services.alert_channel_texts import render_channel_texts
    from services.notification_service import _alert_format_modes, _alert_indicator_keys

    trip = load_trip_from_dict(copy.deepcopy(konfig))
    ampel = resolve_ampel(trip)
    basis = gen._segment(gen.GUST_ALT, gen.PREC_ALT, gen.TEMP_ALT)
    seg_alt = replace(basis, aggregated=replace(basis.aggregated, **{feld_name: alt}))
    seg_neu = replace(basis, aggregated=replace(basis.aggregated, **{feld_name: neu}))
    feld = gen._feld(feld_name)
    ab = ampel_alarm._ALARM_AB_RANG[ampel["metrics"][feld.catalog_id]["alarm_ab"]]
    ch = ampel_alarm._ereignis(feld, ampel, ab, ampel_alarm._werte(seg_alt, feld, None),
                               ampel_alarm._werte(seg_neu, feld, None), "2")
    assert ch is not None, f"Vorbedingung: das Produkt meldet {feld_name} {alt} → {neu}"
    msg = to_alert_message(
        [ch], [seg_neu], trip.name, tz=gen.TZ, stand_at=gen.STAND, now_utc=gen.NOW_UTC,
        stage_number=2, anchor_segments=[seg_alt],
        format_modes=_alert_format_modes(trip.display_config),
        indicator_keys=_alert_indicator_keys(trip.display_config), ampel=ampel)
    texte = render_channel_texts(msg, lang=lang)
    an = "test-3954@henemm.com" if lang == "de" else "test-3954+en@henemm.com"
    roh = gen._mime(f"t3954_{lang}", subject=texte.subject, html=texte.html, plain=texte.plain,
                    lang=lang, to=an)
    return roh, (ch.stufe_von, ch.stufe_bis)


def _lauf(tmp_path, eml: bytes, konfig: dict, lang: str):
    pfad = tmp_path / "konfig.json"
    pfad.write_text(json.dumps(konfig, ensure_ascii=False), encoding="utf-8")
    lauf, _ = validator_lauf(tmp_path, NAME, eml, "--konfig", str(pfad), "--kontext", "trip",
                             "--lang", lang)
    return lauf, lauf.stdout + lauf.stderr


def _farbpaar_ersetzen(eml: bytes, lang: str, alt: tuple, neu: tuple) -> bytes:
    """Farbpaar der Karte (``farbe → farbe``) in HTML und Text ersetzen."""
    w = FARBWORT[lang]
    vorher, nachher = f"{w[alt[0]]} → {w[alt[1]]}", f"{w[neu[0]]} → {w[neu[1]]}"
    msg = email.message_from_bytes(eml, policy=policy.compat32)
    for part in msg.walk():
        if part.get_content_type() in ("text/html", "text/plain"):
            text = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
            assert vorher in text, f"Vorbedingung: Farbpaar {vorher!r} steht in der Mail"
            _setze_text(part, text.replace(vorher, nachher), part.get_content_charset() or "utf-8")
    return msg.as_bytes()


# (Vorlage, Metrik-Auswahl, Feld, alt, neu roh, Produkt-Farbpaar)
GRENZFAELLE = {
    "nacht_wandern": ("wandern", ["temperature"], "temp_night_min_c", -4.0, 0.0,
                      ("orange", "yellow")),
    "nacht_skitouren_4_6": ("skitouren", ["temperature"], "temp_night_min_c", -3.0, 4.6,
                            ("green", "orange")),
    "schneehoehe_wintersport": ("wintersport", ["snow_depth"], "snow_depth_cm", 45.0, 9.0,
                                ("green", "orange")),
    "nacht_alpen_minus_8_9": ("alpen-trekking", ["temperature"], "temp_night_min_c", 3.0, -8.9,
                              ("green", "orange")),
}


# --------------------------------------------------------------------------- AC-1, AC-2
@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", list(GRENZFAELLE))
def test_ac1_ac2_produkt_farbpaar_an_der_grenze_wird_angenommen(tmp_path, fall, lang):
    vorlage, metriken, feld, alt, neu, paar = GRENZFAELLE[fall]
    konfig = _konfig(vorlage, metriken)
    eml, produkt = _produkt_mail(konfig, feld, alt, neu, lang)
    assert produkt == paar, f"Orakel: das Produkt liefert {produkt} statt {paar}"
    lauf, out = _lauf(tmp_path, eml, konfig, lang)
    assert lauf.returncode == 0, out
    assert "E2E bestanden" in out


# --------------------------------------------------------------------------- AC-3
# (Fall, gefälschtes Farbpaar, erwartete Soll-Farbe des angezeigten Werts)
UNMOEGLICH = [
    ("nacht_wandern", ("orange", "green"), ("orange", "yellow")),
    ("nacht_skitouren_4_6", ("green", "yellow"), None),
    ("nacht_skitouren_4_6", ("green", "red"), None),
    ("schneehoehe_wintersport", ("green", "yellow"), None),
    ("schneehoehe_wintersport", ("green", "red"), None),
    ("nacht_alpen_minus_8_9", ("green", "yellow"), None),
]


@pytest.mark.parametrize("fall,falsch,soll", UNMOEGLICH,
                         ids=[f"{f}-{a}_{b}" for f, (a, b), _ in UNMOEGLICH])
def test_ac3_unmoegliches_farbpaar_bleibt_fehler(tmp_path, fall, falsch, soll):
    vorlage, metriken, feld, alt, neu, paar = GRENZFAELLE[fall]
    konfig = _konfig(vorlage, metriken)
    eml, _ = _produkt_mail(konfig, feld, alt, neu, "de")
    lauf, out = _lauf(tmp_path, _farbpaar_ersetzen(eml, "de", paar, falsch), konfig, "de")
    assert lauf.returncode == 1, out
    zeilen = [z for z in out.splitlines() if "Soll-Farbe" in z]
    assert zeilen, f"keine Soll-Farbe genannt: {out}"
    if soll is not None:
        w = FARBWORT["de"]
        assert any(f"Soll-Farbe {w[soll[0]]} → {w[soll[1]]}" in z for z in zeilen), out


# --------------------------------------------------------------------------- AC-4, AC-5
def _ev(zeiten: list[str], notiz=None) -> dict:
    return {"zeilen": [(z, ["40", "52"]) for z in zeiten], "kopf": True, "notiz": notiz}


@pytest.mark.parametrize("zeiten", [
    ["22:00", "23:00", "00:00", "01:00"],
    ["21:00", "22:00", "23:00", "00:00", "01:00", "02:00"],
    ["23:00", "00:00"],
], ids=["vier", "sechs_ohne_kappung", "zwei"])
def test_ac4_mitternacht_ist_kein_fehler(zeiten):
    fehler = _pruefer()._struktur_fehler(_ev(zeiten), "Böen")
    assert not [f for f in fehler if "aufsteigend" in f or "Kappungs" in f], fehler


@pytest.mark.parametrize("zeiten", [
    ["10:00", "08:00", "09:00"],
    ["22:00", "23:00", "00:00", "22:30"],
    ["22:00", "00:00", "23:00", "01:00"],
    ["08:00", "09:00", "09:00", "10:00"],
    ["23:00", "00:00", "23:00"],
], ids=["rueckschritt", "nach_ruecksprung_ueber_erste", "zwei_ruecksprung", "doppelt",
        "doppelt_ueber_mitternacht"])
def test_ac5_echte_unordnung_bleibt_fehler(zeiten):
    fehler = _pruefer()._struktur_fehler(_ev(zeiten), "Böen")
    assert any("nicht zeitlich aufsteigend" in f for f in fehler), fehler


def test_ac4_gekappte_reihe_mit_ungleichen_schritten_braucht_weiter_hinweis():
    fehler = _pruefer()._struktur_fehler(
        _ev(["21:00", "22:00", "00:00", "01:00", "02:00", "03:00"]), "Böen")
    assert any("Kappungs-Hinweiszeile fehlt" in f for f in fehler), fehler


# --------------------------------------------------------------------------- AC-6
# (Feld, alt, neu, Produkt-Farbpaar): Tagestief wie in der Abnahme von #3953, Tageshöchst
# als Gegenstück (die Seite kommt aus dem Alarm-Satz, nicht fest aus dem Label „Temp“).
TEMP_KARTE = {"tagestief": ("temp_min_c", 6.0, -9.0, ("green", "orange")),
              "tageshoechst": ("temp_max_c", 20.0, 31.0, ("green", "orange"))}


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("seite", list(TEMP_KARTE))
def test_ac6_einzel_karte_temp_wird_erkannt(tmp_path, seite, lang):
    feld, alt, neu, paar = TEMP_KARTE[seite]
    konfig = _konfig("alpen-trekking", ["temperature"])
    eml, produkt = _produkt_mail(konfig, feld, alt, neu, lang)
    assert produkt == paar
    klartext = next(p.get_payload(decode=True).decode("utf-8")
                    for p in email.message_from_bytes(eml).walk()
                    if p.get_content_type() == "text/plain")
    assert "Temp · °C: " in klartext, "Vorbedingung: Einzel-Karte „Temp“ in der Mail"
    lauf, out = _lauf(tmp_path, eml, konfig, lang)
    assert lauf.returncode == 0, out
    assert "Pflichtzeile" not in out and "ohne bekannte Metrik" not in out, out


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("seite", list(TEMP_KARTE))
def test_ac6_falsche_farbe_auf_der_temp_karte_bleibt_fehler(tmp_path, seite, lang):
    feld, alt, neu, paar = TEMP_KARTE[seite]
    konfig = _konfig("alpen-trekking", ["temperature"])
    eml, _ = _produkt_mail(konfig, feld, alt, neu, lang)
    lauf, out = _lauf(tmp_path, _farbpaar_ersetzen(eml, lang, paar, ("green", "red")),
                      konfig, lang)
    assert lauf.returncode == 1, out
    assert "Soll-Farbe" in out, out


# --------------------------------------------------------------------------- AC-7
METRIK_LISTEN = {
    "doppelt_aus_an": [{"metric_id": "temperature", "enabled": False},
                       {"metric_id": "temperature", "enabled": True}],
    "doppelt_an_aus": [{"metric_id": "temperature", "enabled": True},
                       {"metric_id": "temperature", "enabled": False}],
    "nur_gespreizte_zeichenkette": [{"0": "w", "1": "i", "2": "n", "3": "d"}],
    "nur_leere_ids": [{"metric_id": ""}, {"metric_id": None}],
    "ungueltig_und_gueltig": [{"0": "w"}, 5, "gust"],
    "nacht_aus_temperatur_an": [{"metric_id": "temperature", "enabled": True},
                                {"metric_id": "temperature_night", "enabled": False}],
}


@pytest.mark.parametrize("fall", list(METRIK_LISTEN))
def test_ac7_aktivierung_wie_der_lader(fall):
    from app.ampel import resolve_ampel
    from app.loader import load_trip_from_dict
    from services.ampel_alarm import alarmfaehige_felder

    konfig = _konfig("alpen-trekking", [])
    konfig["display_config"]["metrics"] = copy.deepcopy(METRIK_LISTEN[fall])
    konfig["display_config"]["placements"]["rows"] = []
    trip = load_trip_from_dict(copy.deepcopy(konfig))
    produkt = {(f.catalog_id, f.seite) for f, _ab in alarmfaehige_felder(
        resolve_ampel(trip), trip.display_config, False)}
    v = _pruefer()
    pruefer = {(mid, seite) for mid, seite in v._TRIP_AKTIV
               if not v._regel_fehler(mid, mid, seite, konfig, "trip")}
    assert pruefer == produkt, f"Prüfer {sorted(pruefer)} != Produkt {sorted(produkt)}"


# --------------------------------------------------------------------------- Adversary
# F001-F005: Farbpaar des Produkts (``ampel_alarm._bewertung``, Hysterese) aus Rohwerten als
# Orakel; der Prüfer sieht nur den angezeigten (gerundeten) Wert und muss genau dieses Paar
# annehmen (``_soll_farben`` gibt das Ist zurück) bzw. ein unmögliches ablehnen.
def _produkt_farben(ampel: dict, catalog_id: str, seite: str, ref: dict, neu: dict) -> tuple:
    """Farbpaar des Produkts; ``ref``/``neu`` = {Seite: Rohwert}."""
    from services import ampel_alarm

    feld = next(f for f in ampel_alarm.AMPEL_FELDER
                if f.catalog_id == catalog_id and f.seite == seite)
    bewertung = ampel_alarm._bewertung(ampel, feld, {s: (w, None) for s, w in ref.items()},
                                       {s: (w, None) for s, w in neu.items()})
    assert bewertung is not None, "Vorbedingung: das Produkt bewertet die Werte"
    (_r, rang_ref), (_n, rang_neu), _feld, _stunde = bewertung
    return ampel_alarm._FARBE_JE_RANG[rang_ref], ampel_alarm._FARBE_JE_RANG[rang_neu]


def _trip_ampel(konfig: dict) -> dict:
    from app.ampel import resolve_ampel
    from app.loader import load_trip_from_dict

    return resolve_ampel(load_trip_from_dict(copy.deepcopy(konfig)))


def _abo_boeen(oben: dict) -> dict:
    konfig = _konfig("alpen-trekking", ["gust"])
    konfig["display_config"]["ampel"]["metrics"] = {"gust": {"upper": oben, "alarm_ab": "orange"}}
    return konfig


def _angenommen(konfig, mid, seite, kontext, angezeigt, paar) -> bool:
    return _pruefer()._soll_farben(konfig, mid, seite, kontext, angezeigt, paar)[1] == paar


def test_f001_farbe_nur_im_inneren_des_rundungsbereichs():
    """Abo-Schwellen orange 50,9 / rot 51,2 (Puffer geklammert 0,15): orange nur für roh
    51,05..51,35 -- weder Bereichsende (50,5/51,5) noch angezeigter Wert 51 trifft es,
    nur die Knickstellen Schwelle ± Puffer."""
    konfig = _abo_boeen({"yellow": 35, "orange": 50.9, "red": 51.2})
    paar = _produkt_farben(_trip_ampel(konfig), "gust", "oben", {"oben": 30.0}, {"oben": 51.2})
    assert paar == ("green", "orange")
    assert _angenommen(konfig, "gust", "oben", "trip", (30.0, 51.0), paar)


def test_f002_puffer_geklammert_auf_halben_schwellenabstand():
    """Enge Abo-Schwellen gelb 49 / orange 50 / rot 52: Puffer 3 wird auf 0,5 geklammert,
    roh 50,6 (angezeigt 51) ist orange. Ohne Klammer wäre orange erst ab 53 möglich."""
    konfig = _abo_boeen({"yellow": 49, "orange": 50, "red": 52})
    paar = _produkt_farben(_trip_ampel(konfig), "gust", "oben", {"oben": 30.0}, {"oben": 50.6})
    assert paar == ("green", "orange")
    assert _angenommen(konfig, "gust", "oben", "trip", (30.0, 51.0), paar)


def test_f003_relative_grenze_im_vergleich_an_schwelle_minus_puffer():
    """Nullgradgrenze, Vorlage alpen-trekking (unten −300/0/+300 zur Ortshöhe, Puffer 50),
    Ortshöhe 2000: 2500 → 1960 ist grün → gelb (orange erst ab 1950), 2500 → 1950 orange.
    Der Orts-Vergleich kennt die Ortshöhe nicht; das Paar muss trotzdem passen."""
    from app.ampel import ampel_mit_bezug, resolve_ampel

    konfig = {"id": "testvergleich-3954", "name": "Testvergleich", "profil": "allgemein",
              "location_ids": ["ort-1"], "display_config": {"ampel": {"template": "alpen-trekking"}}}
    ampel = ampel_mit_bezug(resolve_ampel(konfig), 2000)
    for neu, soll in ((1960.0, ("green", "yellow")), (1950.0, ("green", "orange"))):
        beide = ("oben", "unten")
        paar = _produkt_farben(ampel, "freezing_level", "beide", dict.fromkeys(beide, 2500.0),
                               dict.fromkeys(beide, neu))
        assert paar == soll
        assert _angenommen(konfig, "freezing_level", "beide", "vergleich", (2500.0, neu), paar)


def test_f004_puffer_und_nachkommastellen_wie_das_produkt():
    """Paritaet der abgeschriebenen Tabellen mit ``AMPEL_FELDER`` und ``get_decimals``."""
    from app.metric_catalog import get_decimals
    from services.ampel_alarm import AMPEL_FELDER

    v = _pruefer()
    assert v._PUFFER == {f.catalog_id: f.puffer for f in AMPEL_FELDER if f.puffer > 0}
    for mid in {f.catalog_id for f in AMPEL_FELDER}:
        assert v._STELLEN.get(mid, 0) == get_decimals(mid), mid


def test_f004_niederschlag_eine_nachkommastelle_an_der_farbgrenze():
    """alpen-trekking Niederschlag oben 1/5/15, Puffer 0,5: gelb → orange ab roh 5,5.
    Angezeigt 5,5 (roh 5,52) passt; angezeigt 5,4 (roh 5,35..5,45) kann nie orange sein --
    mit ganzzahligem Rundungsbereich (5,4 ± 0,5) würde der Prüfer es fälschlich annehmen."""
    konfig = _konfig("alpen-trekking", ["precipitation"])
    ampel = _trip_ampel(konfig)
    paar = _produkt_farben(ampel, "precipitation", "oben", {"oben": 2.2}, {"oben": 5.52})
    assert paar == ("yellow", "orange")
    assert _angenommen(konfig, "precipitation", "oben", "trip", (2.2, 5.5), paar)
    for roh in (5.35, 5.4, 5.45):
        assert _produkt_farben(ampel, "precipitation", "oben", {"oben": 2.2},
                               {"oben": roh}) == ("yellow", "yellow")
    assert not _angenommen(konfig, "precipitation", "oben", "trip", (2.2, 5.4), paar)


@pytest.mark.parametrize("vorlage", ["alpen-trekking", "skitouren", "wandern", "allgemein"])
@pytest.mark.parametrize("mid", ["freezing_level", "snowfall_limit"])
def test_f005_beide_mit_stundenreihe_bekannte_grenze_folgenlos(vorlage, mid):
    """Bekannte Grenze: bei Seite "beide" mit Stundenreihe bewertet das Produkt oben die
    höchste, unten die tiefste Stunde; die Mail zeigt nur die Werte der maßgeblichen Seite,
    der Prüfer setzt sie für beide Seiten ein. Folgenlos, solange jede Vorlage die relative
    Grenze nur auf EINER Seite führt -- dann bestimmt allein diese Seite das Paar. Der Test
    belegt beides gegen das Produkt (Höhe 2000, Stunden 1800..3200 bzw. 1500..2600)."""
    from app.ampel import ampel_mit_bezug, schwellen_aus_ampel

    konfig = _konfig(vorlage, [mid])
    ampel = ampel_mit_bezug(_trip_ampel(konfig), 2000)
    schwellen = schwellen_aus_ampel(ampel, mid)
    seiten = {"oben" if k in ("yellow", "orange", "red") else "unten" for k in schwellen}
    assert len(seiten) == 1, f"{vorlage}/{mid}: Grenzen auf beiden Seiten {schwellen}"
    seite = seiten.pop()
    ref, neu = {"oben": 3200.0, "unten": 1800.0}, {"oben": 2600.0, "unten": 1500.0}
    paar = _produkt_farben(ampel, mid, "beide", ref, neu)
    konfig["stages"] = [{"waypoints": [{"elevation_m": 2000}]}]
    assert _angenommen(konfig, mid, "beide", "trip", (ref[seite], neu[seite]), paar)
