"""#3926 (S7b2f2d): Nullgrad- und Schneefallgrenze tragen ihre Ampelfarbe, in
allen Kanaelen, gemessen an der hoechsten Stelle der Etappe bzw. der Ortshoehe.

SPEC: docs/specs/fast/feat-3926-schalter-grenzen.md (AC-1 bis AC-8, AC-11).
AC-9 decken die Goldens, AC-10 die Staging-Pruefung.

Anders als die Vorarbeit (S7b2a bis #3934) simuliert hier NICHTS die
Aktivierung: ``AMPEL_LESER``, Kachelliste und Validator-Spalten wirken, wie sie
ausgeliefert werden. Trips laufen ueber den echten ``NotificationService`` (Mail,
Telegram, SMS und Premium-SMS aus EINEM Briefing), Orte ueber die echten
Orte-Renderer, der Ausblick ueber den echten Zeitplaner-Zeilenbau, geprueft wird
mit den echten Mail-Validatoren (``validate_message``) gegen die Konfiguration.

Grenzen bei 2400 m, von Hand (relativ gespeichert):
- Alpen-Trekking (tief ist schlecht): beide gelb < 2700, orange < 2400; rot
  Nullgrad < 2100, Schneefall < 1900.
- Skitouren (hoch ist schlecht): Nullgrad gelb ab 2700, orange ab 3200, rot ab
  3900; Schneefall gelb ab 2400, orange ab 2700, rot ab 3200.

Kritische Stunde ist 9 Uhr. Das andere Ende der Spanne liegt um 14 Uhr
(Nullgrad) bzw. 15 Uhr (Schneefall), das Tagesfenster beginnt um 4 Uhr: weder
"Stunde des Hoechstwerts" (Alpen) noch "Stunde des Tiefstwerts" (Skitouren) noch
"erste Stunde" ergibt 9 Uhr. Erwartete Texte stehen von Hand im Test.

Kein ``Mock()``/``patch()``/``MagicMock``.
"""
from __future__ import annotations

import copy
import email
import html as _html
import re

import pytest
from freezegun import freeze_time

from tests.tdd import test_2799_s7b2b_tripmail as tripmail
from tests.tdd import test_2799_s7b2d1_orte as orte
from tests.tdd import test_2799_s7b2d2_orte_html as orte_html
from tests.tdd import test_2799_s7b2e_ausblick as ausblick
from tests.tdd.test_2799_s7a1_ampel_ableitung import JETZT_UTC, TZ, ZELLE_BG, _nacht, _segment
from tests.tdd.test_2799_s7a2_ampel_aktivierung import (
    _daten, _orte_stunden, _spalte, _validator_frisch,
)

ALPEN, SKI = "alpen-trekking", "skitouren"
FZ, SL = "freezing_level", "snowfall_limit"
SPALTE = {FZ: "0°Line", SL: "SnowL"}
KACHEL = {("de", FZ): "0°-Linie", ("de", SL): "Schneefallgrenze",
          ("en", FZ): "Freezing level", ("en", SL): "Snow line"}
SYMBOL = {FZ: "🏔️", SL: "🌨️"}
PUNKT = {"yellow": "🟡", "orange": "🟠", "red": "🔴", None: None}
#: Reste der relativen Anzeige und der frueheren Hinweistexte, nirgends erlaubt.
ABSTANDSTEXT = re.compile(
    r"h(?:ö|oe)chster Stelle|highest point|Ortsh(?:ö|oe)he|location elevation"
    r"|keine H(?:ö|oe)he bekannt|no elevation known|nicht bewertet|not rated")


def _verlauf(basis_fz, basis_sl, fz: dict, sl: dict) -> dict:
    """Wetter fuer ``_briefing``: Grundwert je Grenze, abweichende Stunden."""
    stunden: dict[int, dict] = {}
    for feld, je in (("freezing_level_m", fz), ("snowfall_limit_m", sl)):
        for h, wert in je.items():
            stunden.setdefault(h, {})[feld] = wert
    return {"stunden": stunden, "freezing_level_m": basis_fz, "snowfall_limit_m": basis_sl}


#: Verlauf der Spec (AC-1): Nullgrad 2350-2800 m, Schneefall 1850-2300 m.
V_ALPEN = _verlauf(2600, 2000, {9: 2350, 14: 2800}, {9: 1850, 15: 2300})
#: Skitouren: Hoechstwerte 3300 und 2750 m um 9 Uhr (beide orange).
V_SKI = _verlauf(2600, 2300, {9: 3300, 14: 2500}, {9: 2750, 15: 2200})
#: Bei 2400 m alles gruen (Alpen-Trekking: ab 2700 m).
V_GRUEN = _verlauf(2900, 2800, {9: 2750, 14: 3000}, {9: 2720, 15: 2950})


# ---------------------------------------------------------------------------
# Helfer: ein Briefing, alle Kanaele
# ---------------------------------------------------------------------------

def _briefing(monkeypatch, *, hoehe: float | None, vorlage: str = ALPEN, lang: str = "de",
              email_format: str = "full", stunden: dict, tageswert_sl: int = 2000, **wetter) -> dict:
    """EIN Abend-Briefing in alle vier Kanaele. ``hoehe``: hoechste Stelle aller
    Etappen (Wegpunkte der Konfiguration UND Kennzahlen der Etappe), ``None`` =
    ohne Hoehe. Die Tageswerte (Nullgrad 2650 m, Schneefall 2000 m) stimmen nie
    mit dem erwarteten Stundenwert ueberein.

    Rueckgabe: ``html``/``plain`` bzw. ``compact``, ``telegram`` (erste
    Nachricht, HTML-Zeilen), ``alles`` (alle Nachrichten), ``sms``,
    ``premium_sms``, ``daten`` (Trip-Konfiguration), ``betreff``."""
    from app.loader import load_trip
    from services.notification_service import NotificationService, TripReportRequest
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd._einstellung_auslieferung_fixtures import TRANSPORT_ENV, frisches_profil
    from tests.tdd.test_einstellung_gleich_mail_validatoren import _sprache_setzen

    for k, v in TRANSPORT_ENV.items():
        monkeypatch.setenv(k, v)
    mit = aufzeichner_installieren(monkeypatch)
    with freeze_time(JETZT_UTC):
        daten = copy.deepcopy(_daten(vorlage, tripmail.FOLGE_S7B2B, trip_id="s3926"))
        daten["report_config"]["email_format"] = email_format
        for etappe in daten["stages"]:
            for punkt in etappe["waypoints"]:
                punkt["elevation_m"] = hoehe
        uid = frisches_profil()
        _sprache_setzen(uid, lang)
        trip = load_trip(copy.deepcopy(daten), user_id=uid)
        assert trip is not None, "Vorbedingung: Trip-JSON laedt"
        seg = _segment(stunden, **wetter)
        seg.aggregated.freezing_level_m, seg.aggregated.snowfall_limit_m = 2650, tageswert_sl
        stats = {"distance_km": 12.0, "ascent_m": 900.0, "descent_m": 100.0}
        if hoehe is not None:
            stats["max_elevation_m"] = hoehe
        ergebnis = NotificationService(user_id=uid).send_trip_report(TripReportRequest(
            trip=trip, report_type="evening", segment_weather=[seg], trip_tz=TZ,
            night_weather=_nacht(stunden, **wetter), stage_name="Etappe 1", stage_stats=stats,
            report_config=trip.report_config, display_config=trip.display_config,
            send_email=True, send_sms=True, send_telegram=True, send_premium_sms=True))
    assert ergebnis.sent, f"Vorbedingung: Briefing versendet: {ergebnis}"
    (mail,), tg = mit.sendungen("email"), [s["body"] for s in mit.sendungen("telegram")]
    aus = {"telegram": tg[0].split("\n"), "alles": "\n".join(tg), "daten": daten,
           "betreff": mail["subject"], "lang": lang,
           **{k: "\n".join(s["body"] for s in mit.sendungen(k)) for k in ("sms", "premium_sms")}}
    assert aus["sms"] and aus["premium_sms"], f"Vorbedingung: beide SMS-Kanaele: {mit!r}"
    if email_format == "compact":
        return {**aus, "compact": mail["body"]}
    return {**aus, "html": mail["body"], "plain": mail["plain_text_body"]}


def _abschnitt(zeilen: list[str], kopf: str) -> list[str]:
    """Zeilen unter ``<b>kopf</b>`` der ersten Telegram-Nachricht bis zur Leerzeile."""
    if f"<b>{kopf}</b>" not in zeilen:
        return []
    out = []
    for z in zeilen[zeilen.index(f"<b>{kopf}</b>") + 1:]:
        if not z.strip() or z.startswith("<blockquote"):
            break
        out.append(z)
    return out


def _grenzzeilen(zeilen: list[str]) -> list[str]:
    """Telegram-Zeilen der beiden Grenzen, Nullgrad zuerst."""
    schneefall = ("Schneefallgrenze", "Snow line")
    namen = ("Nullgradgrenze", "Freezing level", *schneefall)
    return sorted((z for z in zeilen if any(n in z for n in namen)),
                  key=lambda z: any(n in z for n in schneefall))


def _blick(aus: dict) -> list[str]:
    kopf = {"de": "Auf einen Blick", "en": "At a glance"}[aus["lang"]]
    return _grenzzeilen(_abschnitt(aus["telegram"], kopf))


def _achtung(aus: dict) -> list[str]:
    return _grenzzeilen(_abschnitt(aus["telegram"], {"de": "Achtung", "en": "Heads-up"}[aus["lang"]]))


def _fuss(aus: dict) -> str:
    """Datenhinweis (erste Zeile des aufklappbaren Blocks)."""
    from tests.helpers.telegram_uebersicht import datenhinweise

    zeilen = datenhinweise(["\n".join(aus["telegram"])])
    return zeilen[0] if zeilen else ""


def _stunde_kachel(text: str) -> int | None:
    m = re.search(r" m · (\d\d):00$", text)
    return int(m.group(1)) if m else None


def _stunde_telegram(zeile: str) -> int | None:
    m = re.search(r" · (\d{1,2})(?: Uhr|:00)$", zeile)
    return int(m.group(1)) if m else None


def _kachel(aus: dict, metrik: str) -> tuple[str, str]:
    return tripmail._pille(aus["html"], KACHEL[(aus["lang"], metrik)] + " ")


def _klartextzeile(aus: dict, metrik: str, teil: str = "plain") -> str:
    """Die eine Kachelzeile der Grenze im Klartext bzw. in der Kompakt-Mail."""
    name = KACHEL[(aus["lang"], metrik)]
    if teil == "compact":
        name = name.replace("°", "")
    treffer = [z.strip() for z in aus[teil].splitlines()
               if re.match(rf"\s*(?:!+ )?{re.escape(name)} -?\d", z)]
    assert len(treffer) == 1, f"genau eine {teil}-Kachelzeile {name!r}: {treffer}"
    return treffer[0]


def _ohne_abstandstext(*texte: str) -> None:
    for text in texte:
        treffer = ABSTANDSTEXT.search(_html.unescape(text))
        assert treffer is None, f"Rest der relativen Anzeige: {treffer.group(0)!r}"


# ---------------------------------------------------------------------------
# AC-1: Trip-Mail, beide Kacheln und Stundenspalten
# ---------------------------------------------------------------------------

SOLL_KACHEL = {
    ("de", FZ): "0°-Linie 2.350–2.800 m · 09:00",
    ("de", SL): "Schneefallgrenze 1.850–2.300 m · 09:00",
    ("en", FZ): "Freezing level 2.350–2.800 m · 09:00",
    ("en", SL): "Snow line 1.850–2.300 m · 09:00",
}


@pytest.mark.parametrize("metrik, ton", [(FZ, "ampel_orange"), (SL, "ampel_red")])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_kachel_html_und_klartext_exakt_mit_kritischer_stunde(monkeypatch, lang, metrik, ton):
    aus = _briefing(monkeypatch, hoehe=2400, lang=lang, **V_ALPEN)
    soll = SOLL_KACHEL[(lang, metrik)]
    assert _kachel(aus, metrik) == (soll, ton)
    assert _klartextzeile(aus, metrik) == soll
    _ohne_abstandstext(aus["html"], aus["plain"])


@pytest.mark.parametrize("metrik, soll_de, soll_en", [
    (FZ, "!! 0-Linie 2.350-2.800 m - 09:00", "!! Freezing level 2.350-2.800 m - 09:00"),
    (SL, "!!! Schneefallgrenze 1.850-2.300 m - 09:00", "!!! Snow line 1.850-2.300 m - 09:00"),
])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_kachel_kompakt_exakt_mit_stufe(monkeypatch, lang, metrik, soll_de, soll_en):
    """Kompakt-Mail (ASCII): ``!!`` = orange, ``!!!`` = rot."""
    aus = _briefing(monkeypatch, hoehe=2400, lang=lang, email_format="compact", **V_ALPEN)
    assert _klartextzeile(aus, metrik, "compact") == {"de": soll_de, "en": soll_en}[lang]
    _ohne_abstandstext(aus["compact"])


def test_ac1_neue_kachel_steht_an_der_stelle_der_auswahl(monkeypatch):
    """Kachelfolge = Folge der Auswahl des Nutzers; dort steht die
    Schneefallgrenze zuletzt, die Nullgradgrenze ist die Kachel davor."""
    aus = _briefing(monkeypatch, hoehe=2400, **V_ALPEN)
    namen = list(tripmail._pillen(aus["html"]))
    assert namen[-2:] == [SOLL_KACHEL[("de", FZ)], SOLL_KACHEL[("de", SL)]], namen


def test_ac1_stundenspalten_beider_grenzen_gefaerbt(monkeypatch):
    aus = _briefing(monkeypatch, hoehe=2400, **V_ALPEN)
    fz, sl = (_spalte(aus["html"], SPALTE[m]) for m in (FZ, SL))
    assert fz["09"] == ("2350", "orange"), fz
    assert sl["09"] == ("1850", "red"), sl
    assert {z for h, z in fz.items() if h != "09"} == {("2600", "yellow")}, fz
    assert {z for h, z in sl.items() if h != "09"} == {("2000", "orange")}, sl


# ---------------------------------------------------------------------------
# AC-2: Trip-Telegram
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, zeilen, fuss", [
    ("de", ["🟠 🏔️ <b>Nullgradgrenze 2350 – 2800 m</b> · 9 Uhr",
            "🔴 🌨️ <b>Schneefallgrenze 1850 – 2300 m</b> · 9 Uhr"],
     "0°C-Grenze 2350 m · Schneefallgrenze 1850 m"),
    ("en", ["🟠 🏔️ <b>Freezing level 2350 – 2800 m</b> · 9:00",
            "🔴 🌨️ <b>Snow line 1850 – 2300 m</b> · 9:00"],
     "Freezing level 2350 m · Snow line 1850 m"),
], ids=["de", "en"])
def test_ac2_telegram_ampelpunkt_achtung_und_datenhinweis_exakt(monkeypatch, lang, zeilen, fuss):
    aus = _briefing(monkeypatch, hoehe=2400, lang=lang, **V_ALPEN)
    assert _blick(aus) == zeilen
    assert _achtung(aus) == [f"{z} · Segment 1" for z in zeilen]
    assert _fuss(aus) == fuss
    _ohne_abstandstext(aus["alles"])


# ---------------------------------------------------------------------------
# AC-11: dieselbe Uhrzeit in Kachel und Telegram
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("vorlage, hoehe, wetter, stunde_fz, stunde_sl", [
    (ALPEN, 2400, V_ALPEN, 9, 9),
    (SKI, 2400, V_SKI, 9, 9),
    (ALPEN, 2400, V_GRUEN, None, None),
    (ALPEN, None, V_ALPEN, None, None),
    (SKI, None, V_SKI, None, None),
    # Gleichstand: derselbe schaerfste Wert um 9 und 13 Uhr -> 9 Uhr.
    (ALPEN, 2400, _verlauf(2600, 2000, {9: 2350, 13: 2350, 14: 2800},
                           {9: 1850, 13: 1850, 15: 2300}), 9, 9),
    (SKI, 2400, _verlauf(2600, 2300, {9: 3300, 13: 3300, 14: 2500},
                         {9: 2750, 13: 2750, 15: 2200}), 9, 9),
    # Jede Grenze fuer sich: eigene Stunde bzw. nur eine kritisch; gelb zaehlt.
    (ALPEN, 2400, _verlauf(2900, 2800, {11: 2690, 14: 3000}, {7: 2300, 15: 2950}), 11, 7),
    (ALPEN, 2400, _verlauf(2900, 2800, {9: 2750, 14: 3000}, {7: 2300, 15: 2950}), None, 7),
], ids=["alpen", "skitouren", "unkritisch", "ohne-hoehe-alpen", "ohne-hoehe-skitouren",
        "gleichstand-alpen", "gleichstand-skitouren", "verschiedene-stunden", "nur-schneefall"])
def test_ac11_kachel_und_telegram_nennen_dieselbe_kritische_stunde(
        monkeypatch, vorlage, hoehe, wetter, stunde_fz, stunde_sl):
    aus = _briefing(monkeypatch, hoehe=hoehe, vorlage=vorlage, **wetter)
    blick = _blick(aus)
    assert len(blick) == 2, f"Vorbedingung: beide Grenzen in 'Auf einen Blick': {blick}"
    for metrik, zeile, soll in zip((FZ, SL), blick, (stunde_fz, stunde_sl)):
        text, _ton = _kachel(aus, metrik)
        assert "Max" not in text, text
        assert (_stunde_kachel(text), _stunde_telegram(zeile)) == (soll, soll), (text, zeile)
        assert _stunde_kachel(_klartextzeile(aus, metrik)) == soll, aus["plain"]
        if soll is None:
            assert text.endswith(" m") and zeile.endswith(" m"), (text, zeile)


@pytest.mark.parametrize("wetter, fz, sl", [
    (V_GRUEN, "0°-Linie 2.750–3.000 m", "Schneefallgrenze 2.720–2.950 m"),
    (_verlauf(2900, 2800, {}, {}), "0°-Linie 2.900 m", "Schneefallgrenze 2.800 m"),
], ids=["spanne", "einzelwert"])
def test_ac11_unkritischer_tag_kachel_exakt_ohne_uhrzeit_und_warnfarbe(
        monkeypatch, wetter, fz, sl):
    aus = _briefing(monkeypatch, hoehe=2400, **wetter)
    for metrik, soll in ((FZ, fz), (SL, sl)):
        text, ton = _kachel(aus, metrik)
        assert text == soll
        assert ton not in ("ampel_yellow", "ampel_orange", "ampel_red"), (text, ton)
        assert _klartextzeile(aus, metrik) == soll


def test_schneefall_null_ist_kein_wert_und_kein_telegram_alarm(monkeypatch):
    """Schneefallgrenze 0 heisst "kein Wert" (``NULL_KEIN_WERT``): eine solche
    Stunde an einem unkritischen Tag loest in Telegram weder einen Ampelpunkt
    noch eine Zeile unter "Achtung" aus, die Kachel bleibt gruen."""
    aus = _briefing(monkeypatch, hoehe=1800, stunden={10: {"snowfall_limit_m": 0}},
                    freezing_level_m=2800, snowfall_limit_m=2900)
    assert _kachel(aus, SL) == ("Schneefallgrenze 2.900 m", "ampel_green")
    assert _achtung(aus) == [], _achtung(aus)
    assert not any(punkt in z for z in _blick(aus) for punkt in "🟡🟠🔴"), _blick(aus)


def test_schneefall_null_zelle_der_trip_mail_ungefaerbt_nullgrad_null_rot(monkeypatch):
    """Die Zelle "–" (Schneefallgrenze 0) ist ungefaerbt; Gegenprobe: eine
    Nullgradgrenze von 0 m ist ein echter Wert und bleibt rot."""
    aus = _briefing(monkeypatch, hoehe=1800,
                    stunden={10: {"snowfall_limit_m": 0}, 11: {"freezing_level_m": 0}},
                    freezing_level_m=2800, snowfall_limit_m=2900)
    assert _spalte(aus["html"], SPALTE[SL])["10"] == ("–", "ungetoent")
    assert _spalte(aus["html"], SPALTE[FZ])["11"] == ("0", "red")


def test_nullgrad_null_ist_in_telegram_ein_echter_wert(monkeypatch):
    """Anders als die Schneefallgrenze: 0 m um 11 Uhr wird genannt und ist rot."""
    aus = _briefing(monkeypatch, hoehe=1800, stunden={11: {"freezing_level_m": 0}},
                    freezing_level_m=2800, snowfall_limit_m=2900)
    zeile = "🔴 🏔️ <b>Nullgradgrenze 0 – 2800 m</b> · 11 Uhr"
    assert _blick(aus)[0] == zeile, _blick(aus)
    assert _achtung(aus) == [f"{zeile} · Segment 1"], _achtung(aus)


def test_schneefall_null_verdeckt_die_kritische_stunde_nicht(monkeypatch):
    """0 um 10 Uhr, 2300 m um 12 Uhr, sonst 2900 m bei 2400 m: Telegram und
    Kachel nennen 2300 m um 12 Uhr als kritisch, nie die Stunde ohne Wert."""
    aus = _briefing(monkeypatch, hoehe=2400, freezing_level_m=2800, snowfall_limit_m=2900,
                    stunden={10: {"snowfall_limit_m": 0}, 12: {"snowfall_limit_m": 2300}})
    zeile = "🟠 🌨️ <b>Schneefallgrenze 2300 – 2900 m</b> · 12 Uhr"
    assert zeile in _blick(aus), _blick(aus)
    assert _achtung(aus) == [f"{zeile} · Segment 1"], _achtung(aus)
    text, ton = _kachel(aus, SL)
    assert (text, ton) == ("Schneefallgrenze 2.300–2.900 m · 12:00", "ampel_orange")
    assert _stunde_kachel(text) == _stunde_telegram(zeile) == 12
    assert _spalte(aus["html"], SPALTE[SL])["12"] == ("2300", "orange")


#: Sicherung ueber alle Stellen: (Verlauf Schneefall, Grundwert, erwartete Zahl).
NULL_LAGEN = pytest.mark.parametrize("je_stunde, basis, zahl", [
    ({10: 0, 12: 2300}, 2900, 2300), ({}, 0, None)], ids=["eine-stunde-0", "alle-stunden-0"])


@NULL_LAGEN
def test_schneefall_null_trip_alle_stellen(monkeypatch, je_stunde, basis, zahl):
    """2400 m, Tageswert 0 (Minimum samt 0): jede Stelle nennt die echte
    kritische Stunde bzw. gar keine Grenze; 0 faerbt nie."""
    wetter = dict(hoehe=2400, tageswert_sl=0, freezing_level_m=2800, snowfall_limit_m=basis,
                  stunden={h: {"snowfall_limit_m": w} for h, w in je_stunde.items()})
    aus = _briefing(monkeypatch, **wetter)
    kompakt = _briefing(monkeypatch, email_format="compact", **wetter)["compact"]
    text = "Schneefallgrenze 2.300–2.900 m · 12:00"
    kacheln = [t for t in tripmail._pillen(aus["html"]) if t.startswith("Schneefallgrenze")]
    assert kacheln == ([text] if zahl else [])
    assert (f"  {text}" in aus["plain"].splitlines()) is bool(zahl)
    assert [z.strip() for z in kompakt.splitlines() if "Schneefallgrenze" in z] == (
        ["!! Schneefallgrenze 2.300-2.900 m - 12:00"] if zahl else [])
    getoent = {h: z for h, z in _spalte(aus["html"], SPALTE[SL]).items() if z[1] != "ungetoent"}
    assert getoent == ({"12": ("2300", "orange")} if zahl else {})
    assert _blick(aus)[1:] == (["🟠 🌨️ <b>Schneefallgrenze 2300 – 2900 m</b> · 12 Uhr"] if zahl
                               else ["🌨️ Schneefallgrenze –"])
    assert _fuss(aus) == "0°C-Grenze 2800 m" + (" · Schneefallgrenze 2300 m" if zahl else "")
    for kanal in ("sms", "premium_sms"):
        assert re.findall(r"(?<!\S)SL\d\S*", aus[kanal]) == (["SL2300"] if zahl else []), aus[kanal]


def _orte_stundentabelle(ort) -> dict[str, dict]:
    from app.profile import ActivityProfile
    from output.renderers.comparison import render_compare_email

    with freeze_time(orte_html.JETZT_UTC):
        html, _plain = render_compare_email(
            orte._ergebnis(ort), profile=ActivityProfile.WANDERN, enabled_metrics=["temp_max"],
            hourly_metrics=["t2m_c", "freezing_level_m", "snowfall_limit_m"], hourly_enabled=True,
            outlook_enabled=False, preset_name="S3926", lang="de",
            preset=orte_html._preset([ort], {"template": ALPEN}))
    return {z["Zeit"][0]: z for z in _orte_stunden(html)}


@NULL_LAGEN
def test_schneefall_null_orte_alle_stellen_nullgrad_null_rot(je_stunde, basis, zahl):
    """Wie im Trip; Gegenprobe: Nullgradgrenze 0 m um 11 Uhr bleibt ein echter
    Wert, wird in jedem Kanal genannt und ist rot."""
    sl = {h: basis for h in STUNDEN} | je_stunde
    ort = _ort("Grat", 2400, sl=sl, fz=FZ_ORT | {11: 0})
    aus = _orte_ausgaben([ort])
    _pruefe_ort(aus, 0, "Grat", FZ, 0, "red")
    if zahl:
        _pruefe_ort(aus, 0, "Grat", SL, zahl, "orange")
    else:
        assert orte_html._zeile(aus["html"], "de", SL)[0] == ("–", None)
        assert orte._klartext_zelle(aus["plain"], "Grat", "de", SL) == "–"
        assert (None, "ohne Wert: Schneefallgrenze") in orte._telegram_wertzeilen(
            aus["telegram"], "Grat")
        assert orte._kompakt_zellen(orte._kompakt_zeile(aus["kompakt"], "Grat"))[1] == "-"
    for kanal in ("sms", "premium_sms"):
        teil = orte._sms_ortsteil(aus[kanal], 1)
        assert orte._token(teil, "FZ") == "FZ0@11", teil
        assert re.findall(r"(?<!\S)SL\S*", teil) == ([f"SL{zahl}"] if zahl else []), teil
    stunden = _orte_stundentabelle(ort)
    getoent = {h: z["SnowL"] for h, z in stunden.items() if z["SnowL"][1] != "ungetoent"}
    assert getoent == ({"12": ("2300", "orange")} if zahl else {})
    assert stunden["11"]["0°Line"] == ("0", "red")


# ---------------------------------------------------------------------------
# AC-3: drei Orte, dieselbe Zahl, eigene Stufe
# ---------------------------------------------------------------------------

STUNDEN = range(8, 17)
FZ_ORT = {h: 2600 for h in STUNDEN} | {9: 2350, 14: 2800}
SL_ORT = {h: 2000 for h in STUNDEN} | {9: 1850, 15: 2300}
#: (Ort, Hoehe, Stufe Nullgrad 2350 m, Stufe Schneefall 1850 m), Alpen-Trekking.
DREI_ORTE = [("Talort", 1200, None, None), ("Huette", 2100, "yellow", "orange"),
             ("Gipfel", 2600, "orange", "red")]


def _ort(name: str, hoehe: float | None, *, fz=FZ_ORT, sl=SL_ORT, ort_id: str | None = None):
    return orte._ort(name, hoehe, fz=fz, sl=sl, ort_id=ort_id)


def _orte_ausgaben(ort_liste, vorlage: str = ALPEN, lang: str = "de") -> dict:
    ampel = {"template": vorlage}
    result, preset = orte._ergebnis(*ort_liste), orte_html._preset(ort_liste, ampel)
    html, plain = orte_html._mail(*ort_liste, lang=lang, ampel=ampel)
    return {"html": html, "plain": plain, "lang": lang,
            "telegram": orte._telegram(result, lang, preset=preset),
            "kompakt": orte._kompakt(result, lang, preset=preset),
            "sms": orte._sms(result, preset=preset),
            "premium_sms": orte._sms(result, preset=preset, premium=True)}


def _pruefe_ort(aus: dict, spalte: int, name: str, metrik: str, zahl: int, stufe) -> None:
    """Zahl in jedem Kanal, Stufe in HTML und Telegram."""
    lang, text = aus["lang"], f"{zahl} m"
    assert orte_html._zeile(aus["html"], lang, metrik)[spalte] == (text, stufe), (name, metrik)
    assert orte._klartext_zelle(aus["plain"], name, lang, metrik) == text
    zelle = f"{orte.LABEL[(lang, metrik)]} {text}"
    assert orte._telegram_punkt(aus["telegram"], name, zelle) == PUNKT[stufe], (name, metrik)
    kompakt = orte._kompakt_zellen(orte._kompakt_zeile(aus["kompakt"], name))
    assert kompakt[0 if metrik == FZ else 1] == text, aus["kompakt"]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_drei_orte_gleiche_zahl_stufe_nach_eigener_hoehe(lang):
    aus = _orte_ausgaben([_ort(n, h) for n, h, _f, _s in DREI_ORTE], lang=lang)
    for i, (name, _hoehe, stufe_fz, stufe_sl) in enumerate(DREI_ORTE):
        _pruefe_ort(aus, i, name, FZ, 2350, stufe_fz)
        _pruefe_ort(aus, i, name, SL, 1850, stufe_sl)
    _ohne_abstandstext(aus["html"], aus["plain"], aus["telegram"], aus["kompakt"])


@pytest.mark.parametrize("folge", ["ABA", "BAB"])
def test_ac3_zwei_nutzer_gleiche_ortskennung_vermischen_sich_nicht(folge):
    """Nutzer A: 2100 m, Nutzer B: 2600 m, derselbe Ort (Kennung und Name)."""
    nutzer = {"A": (2100, "yellow", "orange"), "B": (2600, "orange", "red")}
    for wer in folge:
        hoehe, stufe_fz, stufe_sl = nutzer[wer]
        aus = _orte_ausgaben([_ort("Hof", hoehe, ort_id="gemeinsam")])
        _pruefe_ort(aus, 0, "Hof", FZ, 2350, stufe_fz)
        _pruefe_ort(aus, 0, "Hof", SL, 1850, stufe_sl)


# ---------------------------------------------------------------------------
# AC-4: ohne bekannte Hoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang, fz, sl, label", [
    ("de", "0°-Linie 2.350–2.800 m", "Schneefallgrenze 1.850–2.300 m",
     ("Nullgradgrenze", "Schneefallgrenze")),
    ("en", "Freezing level 2.350–2.800 m", "Snow line 1.850–2.300 m",
     ("Freezing level", "Snow line")),
], ids=["de", "en"])
def test_ac4_trip_ohne_hoehe_alle_kanaele_ungefaerbt_ohne_hinweis(monkeypatch, lang, fz, sl, label):
    aus = _briefing(monkeypatch, hoehe=None, lang=lang, **V_ALPEN)
    for metrik, soll in ((FZ, fz), (SL, sl)):
        assert _kachel(aus, metrik) == (soll, "neutral")
        assert _klartextzeile(aus, metrik) == soll
        assert {s for _t, s in _spalte(aus["html"], SPALTE[metrik]).values()} == {"ungetoent"}
    assert _blick(aus) == [f"🏔️ {label[0]} 2350 – 2800 m", f"🌨️ {label[1]} 1850 – 2300 m"]
    assert _achtung(aus) == []
    for kanal in ("sms", "premium_sms"):
        assert orte._token(aus[kanal], "FZ") == "FZ2350@9", aus[kanal]
        assert orte._token(aus[kanal], "SL") == "SL1850", aus[kanal]
        assert "*" not in aus[kanal]
    _ohne_abstandstext(aus["html"], aus["plain"], aus["alles"])


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_ort_ohne_hoehe_alle_kanaele_ungefaerbt_ohne_hinweis(lang):
    aus = _orte_ausgaben([_ort("Ohne", None)], lang=lang)
    _pruefe_ort(aus, 0, "Ohne", FZ, 2350, None)
    _pruefe_ort(aus, 0, "Ohne", SL, 1850, None)
    for kanal in ("sms", "premium_sms"):
        teil = orte._sms_ortsteil(aus[kanal], 1)
        assert orte._token(teil, "FZ") == "FZ2350@9" and orte._token(teil, "SL") == "SL1850", teil
        assert "*" not in teil
    _ohne_abstandstext(aus["html"], aus["plain"], aus["telegram"], aus["kompakt"])


# ---------------------------------------------------------------------------
# AC-5: Trip und Ort, gleiche Hoehe, Vorlage und Verlauf
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("vorlage, wetter, fz, sl, stufe_fz, stufe_sl", [
    (ALPEN, V_ALPEN, 2350, 1850, "orange", "red"),
    (SKI, V_SKI, 3300, 2750, "orange", "orange"),
], ids=["alpen", "skitouren"])
def test_ac5_trip_und_ort_alle_kanaele_dieselbe_zahl_und_stufe(
        monkeypatch, vorlage, wetter, fz, sl, stufe_fz, stufe_sl):
    def je_stunde(feld: str) -> dict:
        return {h: wetter["stunden"].get(h, {}).get(feld, wetter[feld]) for h in STUNDEN}

    trip = _briefing(monkeypatch, hoehe=2400, vorlage=vorlage, **wetter)
    ort = _orte_ausgaben([_ort("Grat", 2400, fz=je_stunde("freezing_level_m"),
                               sl=je_stunde("snowfall_limit_m"))], vorlage)

    for kanal in ("sms", "premium_sms"):
        for quelle in (trip[kanal], orte._sms_ortsteil(ort[kanal], 1)):
            assert orte._token(quelle, "FZ") == f"FZ{fz}@9", (kanal, quelle)
            assert orte._token(quelle, "SL") == f"SL{sl}", (kanal, quelle)
    assert _fuss(trip) == f"0°C-Grenze {fz} m · Schneefallgrenze {sl} m"
    for i, (metrik, zahl, stufe) in enumerate(((FZ, fz, stufe_fz), (SL, sl, stufe_sl))):
        _pruefe_ort(ort, 0, "Grat", metrik, zahl, stufe)
        text, ton = _kachel(trip, metrik)
        assert f"{zahl:,}".replace(",", ".") in text and ton == f"ampel_{stufe}", (text, ton)
        assert _spalte(trip["html"], SPALTE[metrik])["09"] == (str(zahl), stufe)
        zeile = _blick(trip)[i]
        assert zeile.startswith(f"{PUNKT[stufe]} {SYMBOL[metrik]} <b>") and str(zahl) in zeile


# ---------------------------------------------------------------------------
# AC-6: Mehrtages-Ausblick, jede Etappe gegen ihre eigene Hoehe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac6_ausblick_gleiche_zahl_zwei_stufen_in_einer_mail(lang):
    """Nullgrad 2100 m, Schneefall 1500 m in beiden Etappen. Vorlage allgemein:
    bei 1800 m gruen bzw. orange (1500 = Grenze zu rot), bei 2400 m orange bzw. rot."""
    trip = ausblick._trip((1200, 1800), (1500, 2400))
    bericht = ausblick._bericht(trip, ausblick._ausblick(trip, lang), lang)
    assert ausblick._html_zeilen(bericht.email_html) == [
        [("2100 m", None), ("1500 m", "orange")],
        [("2100 m", "orange"), ("1500 m", "red")]]
    assert ausblick._klartext_zeilen(bericht.email_plain) == [["2100 m", "1500 m"]] * 2


# ---------------------------------------------------------------------------
# AC-7: Trip-Validator gegen die echte Mail und die Konfiguration
# ---------------------------------------------------------------------------

def _trip_pruefen(aus: dict, *, html: str | None = None, plain: str | None = None,
                  daten: dict | None = None) -> tuple[bool, list[str]]:
    """``validate_message`` mit Soll aus der Trip-Konfiguration (wie ``--konfig``)."""
    from output.channels.email import build_mime_message

    msg = email.message_from_bytes(build_mime_message(
        subject=aus["betreff"], body=html or aus["html"], from_addr="gregor@example.invalid",
        to_header="gregor-test@henemm.com", reply_to=None, html=True,
        plain_text_body=plain or aus["plain"], mail_type="trip-briefing", mail_format="full",
        lang=aus["lang"]).as_bytes())
    mod = _validator_frisch()
    with freeze_time(JETZT_UTC):
        soll = mod._soll_modul().soll_aus_daten(daten or aus["daten"], aus["lang"])
        return mod.validate_message(msg, soll=soll)


def _saubere_mail(monkeypatch, *, hoehe: float | None = 2400, lang: str = "de") -> dict:
    """Echte Mail; Vorbedingung jeder Verfaelschung: unverfaelscht kein Befund."""
    aus = _briefing(monkeypatch, hoehe=hoehe, lang=lang, **V_ALPEN)
    ok, fehler = _trip_pruefen(aus)
    assert ok and fehler == [], f"Vorbedingung: unverfaelschte Mail ohne Befund: {fehler}"
    return aus


def _mit_etappenhoehen(daten: dict, *hoehen: float) -> dict:
    """Kopie der Trip-Konfiguration mit eigener Hoehe je Etappe."""
    daten = copy.deepcopy(daten)
    assert len(daten["stages"]) == len(hoehen), "Testaufbau: eine Hoehe je Etappe"
    for hoehe, etappe in zip(hoehen, daten["stages"]):
        for punkt in etappe["waypoints"]:
            punkt["elevation_m"] = hoehe
    return daten


def _zelle_toenen(html: str, spalte: str, stunde: str, stufe: str | None) -> str:
    """Toenung EINER Stundenzelle setzen (``None`` = entfernen), sonst nichts."""
    for tr in re.finditer(r"<tr\b[^>]*>.*?</tr>", html, re.DOTALL):
        zeit = re.search(r"<td\b[^>]*>(.*?)</td>", tr.group(), re.DOTALL)
        zelle = re.search(rf'<td style="([^"]*)" data-label="{re.escape(spalte)}">', tr.group())
        if not zeit or not zelle or re.sub(r"<[^>]+>", "", zeit.group(1)).strip() != stunde:
            continue
        stil = re.sub(r"background:[^;\"]*;?", "", zelle.group(1))
        neu = stil if stufe is None else f"background:{ZELLE_BG[stufe]};{stil}"
        a, b = tr.start() + zelle.start(1), tr.start() + zelle.end(1)
        return html[:a] + neu + html[b:]
    raise AssertionError(f"Testaufbau: Zelle {spalte} {stunde} Uhr in der Mail")


def _kachel_umschreiben(text: str, name: str, neu: str) -> str:
    """Kacheltext ``name …`` in HTML bzw. Klartext durch ``neu`` ersetzen."""
    aus, anzahl = re.subn(rf"{re.escape(name)} -?\d[^<\n]*", neu, text)
    assert anzahl == 1, f"Testaufbau: genau eine Kachel {name!r}: {anzahl}"
    return aus


@pytest.mark.parametrize("hoehe", [2400, None], ids=["mit-hoehe", "ohne-hoehe"])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac7_trip_korrekte_mail_ohne_befund(monkeypatch, lang, hoehe):
    """Mit Hoehe muss die Mail gefaerbt sein, sonst sagt "kein Befund" nichts.
    ZUSICHERUNG ohne Hoehe: schon vor #3926 ohne Befund, muss so bleiben."""
    aus = _saubere_mail(monkeypatch, hoehe=hoehe, lang=lang)
    soll = {FZ: "orange", SL: "red"} if hoehe else {FZ: "ungetoent", SL: "ungetoent"}
    assert {m: _spalte(aus["html"], SPALTE[m])["09"][1] for m in (FZ, SL)} == soll


@pytest.mark.parametrize("metrik, stufe", [
    (FZ, "red"), (FZ, "yellow"), (FZ, None), (SL, "orange"), (SL, None)])
def test_ac7_trip_falsche_farbe_ist_befund(monkeypatch, metrik, stufe):
    """9 Uhr: Nullgrad 2350 m ist orange, Schneefall 1850 m ist rot."""
    aus = _saubere_mail(monkeypatch)
    html = _zelle_toenen(aus["html"], SPALTE[metrik], "09", stufe)
    ok, fehler = _trip_pruefen(aus, html=html)
    assert not ok and any(SPALTE[metrik] in f for f in fehler), (
        f"{metrik} {stufe or 'ungetoent'} um 9 Uhr nicht gemeldet: {fehler}")


@pytest.mark.parametrize("metrik", [FZ, SL])
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac7_trip_farbe_trotz_unbekannter_hoehe_ist_befund(monkeypatch, lang, metrik):
    aus = _saubere_mail(monkeypatch, hoehe=None, lang=lang)
    html = _zelle_toenen(aus["html"], SPALTE[metrik], "09", "orange")
    ok, fehler = _trip_pruefen(aus, html=html)
    assert not ok and any(SPALTE[metrik] in f for f in fehler), fehler


@pytest.mark.parametrize("lang, metrik, alt", [
    ("de", FZ, "0°-Linie −50 m unter höchster Stelle (2350 m) · 09:00"),
    ("de", SL, "Schneefallgrenze −550 m unter höchster Stelle (1850 m) · 09:00"),
    ("en", FZ, "Freezing level −50 m below highest point (2350 m) · 09:00"),
    ("en", SL, "Snow line −550 m below highest point (1850 m) · 09:00"),
], ids=["de-fz", "de-sl", "en-fz", "en-sl"])
def test_ac7_trip_alte_relative_form_ist_befund(monkeypatch, lang, metrik, alt):
    """Rechnerisch stimmige Altform (2400 m - 50 m = 2350 m): die Form selbst
    ist der Fehler, nicht die Zahl."""
    aus = _saubere_mail(monkeypatch, lang=lang)
    html, plain = (_kachel_umschreiben(aus[teil], KACHEL[(lang, metrik)], alt)
                   for teil in ("html", "plain"))
    ok, fehler = _trip_pruefen(aus, html=html, plain=plain)
    assert not ok and fehler, f"relative Altform {alt!r} nicht gemeldet"


def test_ac7_trip_hoehe_der_mail_passt_zu_keiner_etappe_ist_befund(monkeypatch):
    """Die Mail nennt "Max Höhe" 2400 m, die Konfiguration kennt nur 1800 und
    2500 m: der Soll-Bezug kommt aus der Konfiguration, nie aus der Mail."""
    aus = _saubere_mail(monkeypatch)
    ok, fehler = _trip_pruefen(aus, daten=_mit_etappenhoehen(aus["daten"], 1800, 2500, 1800))
    assert not ok and any("2400" in f for f in fehler), fehler


@pytest.mark.parametrize("hoehen", [(2400, 3000, 1800), (1800, 3000, 2400)],
                         ids=["erste-etappe", "letzte-etappe"])
def test_ac7_trip_bezug_ist_die_zugeordnete_etappe(monkeypatch, hoehen):
    """Die Mail gehoert zur Etappe mit 2400 m: weder die hoechste (3000 m, 2350 m
    waeren rot) noch die niedrigste (1800 m, gruen) noch fest die erste oder
    letzte Etappe ist der Bezug. Korrekte Mail ohne Befund."""
    aus = _saubere_mail(monkeypatch)
    assert _spalte(aus["html"], SPALTE[FZ])["09"] == ("2350", "orange")
    ok, fehler = _trip_pruefen(aus, daten=_mit_etappenhoehen(aus["daten"], *hoehen))
    assert ok and fehler == [], fehler


@pytest.mark.parametrize("hoehe, passt", [(2398, False), (2399, True), (2401, True), (2402, False)])
def test_ac7_trip_etappenzuordnung_toleranz_ein_meter(monkeypatch, hoehe, passt):
    """Mail 2400 m: 1 m Abweichung (Rundung) gehoert noch zur Etappe, 2 m nicht."""
    aus = _saubere_mail(monkeypatch)
    ok, fehler = _trip_pruefen(aus, daten=_mit_etappenhoehen(aus["daten"], hoehe, hoehe, hoehe))
    if passt:
        assert ok and fehler == [], fehler
    else:
        assert not ok and any("2400" in f and str(hoehe) in f for f in fehler), fehler


# ---------------------------------------------------------------------------
# AC-7: Orte-Validator
# ---------------------------------------------------------------------------

def _orte_mail(lang: str = "de"):
    """(Orte, HTML, Klartext): Gipfel 2600 m (Nullgrad 2350 m orange, Schneefall
    1850 m rot) und ein Ort ohne Hoehe; Vorlage allgemein, dieselben Stufen.
    Vorbedingung jeder Verfaelschung: unverfaelscht kein Befund."""
    paar = _ort("Gipfel", 2600, ort_id="s3926-g"), _ort("Ohne", None, ort_id="s3926-o")
    html, plain = orte_html._mail(*paar, lang=lang)
    ok, fehler, _w = orte_html._pruefe(html, plain, lang, orte_html._konfig(paar))
    assert ok and fehler == [], f"Vorbedingung: unverfaelschte Mail ohne Befund: {fehler}"
    return paar, html, plain


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac7_orte_korrekte_mail_ohne_befund(lang):
    _paar, html, _plain = _orte_mail(lang)
    assert orte_html._zeile(html, lang, FZ) == [("2350 m", "orange"), ("2350 m", None)]
    assert orte_html._zeile(html, lang, SL) == [("1850 m", "red"), ("1850 m", None)]


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("metrik, spalte, stufe", [
    (FZ, 0, "yellow"), (FZ, 0, None), (SL, 0, "orange"), (SL, 0, None),
    (FZ, 1, "orange"), (SL, 1, "red"),
], ids=["fz-gelb", "fz-ungetoent", "sl-orange", "sl-ungetoent", "fz-ohne-hoehe", "sl-ohne-hoehe"])
def test_ac7_orte_falsche_farbe_und_farbe_ohne_hoehe_ist_befund(lang, metrik, spalte, stufe):
    """Spalte 0: Gipfel (falsche Stufe), Spalte 1: Ort ohne Hoehe (getoent). Die
    richtige Zahl wird mitgesetzt, damit nur die Farbe der Fehler ist."""
    paar, html, plain = _orte_mail(lang)
    label = orte.LABEL[(lang, metrik)]
    falsch = orte_html._zelle_umschreiben(
        html, label, spalte, text={FZ: "2350 m", SL: "1850 m"}[metrik],
        bg=ZELLE_BG[stufe] if stufe else "transparent")
    ok, fehler, _w = orte_html._pruefe(falsch, plain, lang, orte_html._konfig(paar))
    assert not ok and any(label in f for f in fehler), fehler


@pytest.mark.parametrize("lang, spalte, alt", [
    ("de", 0, "−250 m unter Ortshöhe (2350 m)"),
    ("en", 0, "−250 m below location elevation (2350 m)"),
    ("de", 1, "keine Höhe bekannt, nicht bewertet"),
    ("en", 1, "no elevation known, not rated"),
], ids=["de-relativ", "en-relativ", "de-hinweis", "en-hinweis"])
def test_ac7_orte_alte_relative_form_ist_befund(lang, spalte, alt):
    """Rechnerisch stimmige Altform samt richtiger Farbe: die Form ist der Fehler,
    mit und ohne Konfiguration."""
    paar, html, plain = _orte_mail(lang)
    label = orte.LABEL[(lang, FZ)]
    falsch = orte_html._zelle_umschreiben(
        html, label, spalte, text=alt, bg="transparent" if spalte else ZELLE_BG["orange"])
    for konfig in (orte_html._konfig(paar), None):
        ok, fehler, _w = orte_html._pruefe(falsch, plain, lang, konfig)
        assert not ok and any(label in f for f in fehler), (konfig is not None, fehler)


def test_ac7_orte_farbe_gilt_gegen_die_hoehe_der_konfiguration():
    """Andere Ortshoehe in der Konfiguration (2100 m): 2350 m waere dort gelb,
    die Mail ist orange -> Befund."""
    paar, html, plain = _orte_mail()
    konfig = {**orte_html._konfig(paar), "ortshoehen": {"Gipfel": 2100}}
    ok, fehler, _w = orte_html._pruefe(html, plain, "de", konfig)
    assert not ok and any("Nullgradgrenze" in f for f in fehler), fehler


def test_ac7_orte_ohne_ortsangabe_hinweis_nicht_pruefbar_statt_befund():
    paar, html, plain = _orte_mail()
    ok, fehler, warnungen = orte_html._pruefe(
        html, plain, "de", orte_html._konfig(paar, hoehen=False))
    assert ok and fehler == [], fehler
    for label in ("Nullgradgrenze", "Schneefallgrenze"):
        assert any(label in w and re.search(r"nicht pr(?:ü|ue)fbar", w) for w in warnungen), warnungen


# ---------------------------------------------------------------------------
# AC-8: keine Reste der relativen Anzeige
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("modul, name", [
    ("app.ampel", "bezug_rel_sms"),
    ("output.renderers.email.helpers", "fmt_bezug_wert"),
    ("output.renderers.email.helpers", "fmt_bezug_hinweis"),
])
def test_ac8_helfer_der_relativen_anzeige_sind_entfernt(modul, name):
    import importlib

    assert not hasattr(importlib.import_module(modul), name), f"{modul}.{name} gibt es noch"


@pytest.mark.parametrize("name", ["_bezug_aus_pille", "pruefe_bezug_pille", "bezug_aus_zelle"])
def test_ac8_validator_helfer_der_relativen_anzeige_sind_entfernt(name):
    trip, orte_v = _validator_frisch(), orte_html._validator()
    for mod in (trip, orte_v, trip._soll_modul()):
        assert not hasattr(mod, name), f"{mod.__name__}.{name} gibt es noch"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_katalog_ohne_bezugstexte(lang):
    from i18n.catalog import get_catalog

    reste = [k for k in get_catalog().texte[lang] if k.startswith("geteilt.bezug.")]
    assert not reste, f"{lang}: Schluessel noch im Katalog: {reste}"
