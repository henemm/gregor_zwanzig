"""TDD RED -- #3872: im 3-Tages-Ausblick (Telegram) bleibt jede Größe eine Zeile.

SPEC: docs/specs/modules/telegram_ausblick_breite_3872.md (AC-1 bis AC-6; AC-7 ist die
Live-Prüfung auf Staging und steht nicht hier).

Kern-Schicht, ohne Netz, KEIN Mock()/patch(): echte DTOs, echter Einstieg
(``compare_kanaltexte_rendern``, Trip-Nachrichten, ``ausblick_telegram``). Soll-Tabellen
stehen wörtlich da oder entstehen aus den Werten der HTML-Mail desselben Abos und der
Rechenregel der Spec (``_soll_tabelle``), nie aus dem Telegram-Code.

Mit "Wächter" gekennzeichnete Tests sichern Unverändertes und sind schon vor der
Umsetzung grün.
"""
from __future__ import annotations

from collections import Counter
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest

from tests.tdd import _3869_orte_telegram_helfer as H
from tests.tdd.test_3571_kanal_validator import _bestanden, _verstoss
from tests.tdd.test_3574_telegram_orte_validator import _datei
from tests.tdd.test_3869_telegram_orte_nachpruefung import _gewitter, _trip_ausblick
from tests.tdd.test_3869_telegram_orte_validator import NAME, _abo, _ersetze, _pruefe

SPRACHEN = ["de", "en"]
VIER = ["temperature", "wind_chill", "wind", "gust"]
#: Breite Werte (AC-1): dreimal -12/-10 für Temperatur und gefühlte Temperatur.
TABELLE_BREIT = {
    "de": ["              Mi      Do      Fr",
           "Temp °   -12/-10 -12/-10 -12/-10",
           "Gef. °   -12/-10 -12/-10 -12/-10",
           "Wind km/h     33      41      38",
           "Böen km/h     52      60      57"],
    "en": ["             Wed     Thu     Fri",
           "Temp °   -12/-10 -12/-10 -12/-10",
           "Feels °  -12/-10 -12/-10 -12/-10",
           "Wind km/h     33      41      38",
           "Gust km/h     52      60      57"],
}


def _frost(d: int, h: int) -> dict:
    grad = -12.0 if h < 12 else -10.0
    return {"t2m_c": grad, "wind_chill_c": grad, "wind10m_kmh": (33.0, 41.0, 38.0)[d],
            "gust_kmh": (52.0, 60.0, 57.0)[d]}


def _frosttage(**fest) -> list:
    return H.ausblick(je=lambda d, h: {**_frost(d, h), **fest})


def _nachricht(auswahl: list, punkte: list, lang: str = "de", einfach: bool = False) -> str:
    """Ort-Nachricht nur mit Ausblick (ohne Stundenverlauf)."""
    roh = H.abo([H.zeile(m, einfach=H.STELLEN if einfach else (), hourly=False) for m in auswahl])
    tg = H.telegram(roh, result=H.ergebnis(H.ort(NAME, outlook=punkte)), lang=lang)
    assert len(tg) == 2, f"Vorbedingung: Kopf und eine Ort-Nachricht: {tg}"
    return tg[1]


def _tabelle(text: str, lang: str = "de") -> list[str]:
    tabs = H.ausblicktabellen(text, lang)
    assert len(tabs) == 1, f"genau eine Ausblick-Tabelle erwartet:\n{text}"
    return tabs[0]


def _soll_tabelle(zeilen: list[tuple[str, list[str]]], tage: list[str],
                  lang: str = "de") -> list[str]:
    """Rechenregel der Spec, von Hand nachgebaut: Werte rechtsbündig unter dem Tageskopf,
    Namen dürfen in den freien Platz vor dem ersten Wert ragen, Kurzname nur bei der
    Größe, der der Platz fehlt."""
    b = H.breite
    spalten = [max(b(x) for x in s) for s in zip(tage, *(w for _n, w in zeilen))]
    platz1 = H.BREITE - sum(1 + x for x in spalten[1:])
    namen = [n if b(n) + 1 + b(w[0]) <= platz1 else H.AUSBLICK_KURZ[lang].get(n, n)
             for n, w in zeilen]
    ende1 = min(max(map(b, namen)) + 1 + spalten[0], platz1)
    out = []
    for name, werte in zip(["", *namen], [tage, *(w for _n, w in zeilen)]):
        z = name + " " * (ende1 - b(name) - b(werte[0])) + werte[0]
        for w, breite_ in zip(werte[1:], spalten[1:]):
            z += " " * (1 + breite_ - b(w)) + w
        out.append(z)
    return out


# ═══════════════════════════ AC-1: breite Werte, eine Zeile je Größe ═════════


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac1_dreimal_minus_zwoelf_bleibt_je_groesse_eine_zeile(lang):
    """AC-1: Temperatur, gefühlte Temperatur, Wind, Böen mit dreimal -12/-10: genau die
    Tabelle der Spec, jede Zeile höchstens 32 Zeichen, nichts davon unter der Tabelle."""
    msg = _nachricht(VIER, _frosttage(), lang)
    assert _tabelle(msg, lang) == TABELLE_BREIT[lang], msg
    assert {H.breite(z) for z in _tabelle(msg, lang)} == {32}, msg
    assert not [z for z in H.sichtbare_zeilen(msg) if "Mi -12" in z or "Wed -12" in z], msg


# ═══════════════════════════ AC-2: passende Tabellen unverändert ═════════════


def test_ac2_waechter_normale_werte_zeichengleich_mit_vollen_namen():
    """AC-2 (Wächter): mit Werten wie 3/8 ist die Tabelle Zeichen für Zeichen wie bisher."""
    punkte = H.ausblick(je=lambda d, h: {
        "t2m_c": 3.0 if h < 12 else 8.0, "wind_chill_c": 1.0 if h < 12 else 5.0,
        "wind10m_kmh": 33.0, "gust_kmh": 52.0})
    assert _tabelle(_nachricht(VIER, punkte)) == [
        "              Mi  Do  Fr",
        "Temperatur ° 3/8 3/8 3/8",
        "Gefühlt °    1/5 1/5 1/5",
        "Wind km/h     33  33  33",
        "Böen km/h     52  52  52"]


def test_ac2_waechter_voller_name_bis_genau_32_zeichen():
    """AC-2 (Wächter): "-3/-1" ist die breiteste Spanne, bei der "Temperatur °" schon
    bisher passte (12 + 3 x 6 = 30); der volle Name bleibt."""
    punkte = H.ausblick(je=lambda d, h: {"t2m_c": -3.0 if h < 12 else -1.0})
    assert _tabelle(_nachricht(["temperature", "wind"], punkte))[1] == "Temperatur ° -3/-1 -3/-1 -3/-1"


def test_ac2_kurzname_nur_bei_der_groesse_der_platz_fehlt():
    """AC-2: breite Werte nur bei der Temperatur: sie heißt "Temp °", die gefühlte
    Temperatur mit kurzem ersten Wert behält "Gefühlt °" und ragt in den freien Platz."""
    punkte = H.ausblick(je=lambda d, h: {
        "t2m_c": -12.0 if h < 12 else -10.0, "wind_chill_c": 3.0 if h < 12 else 8.0,
        "wind10m_kmh": 33.0})
    assert _tabelle(_nachricht(["temperature", "wind_chill", "wind"], punkte)) == [
        "              Mi      Do      Fr",
        "Temp °   -12/-10 -12/-10 -12/-10",
        "Gefühlt °    3/8     3/8     3/8",
        "Wind km/h     33      33      33"]


def test_ac2_waechter_breiter_wert_nur_am_ersten_tag_zaehlt_je_tag():
    """AC-2 (Wächter): entscheidend ist der Platz der eigenen Zeile: nur am ersten Tag breit, dann
    bleibt für "Temperatur °" genug Platz (12 + 1 + 7 = 20 <= 32 - 2 x 4)."""
    punkte = H.ausblick(je=lambda d, h: {
        "t2m_c": (-12.0 if h < 12 else -10.0) if d == 0 else (3.0 if h < 12 else 8.0),
        "wind_chill_c": 3.0 if h < 12 else 8.0})
    assert _tabelle(_nachricht(["temperature", "wind_chill"], punkte))[1] == (
        "Temperatur ° -12/-10 3/8 3/8")


def test_ac2_schmaler_erster_wert_behaelt_vollen_namen():
    """AC-2: über den Namen entscheidet der ERSTE Tageswert: 3/8 lässt "Temperatur °" Platz
    (12 + 1 + 3 = 16 = 32 - 2 x 8), auch wenn die späteren Tage breit sind."""
    punkte = H.ausblick(je=lambda d, h: {
        **_frost(d, h), **({"t2m_c": 3.0 if h < 12 else 8.0} if d == 0 else {})})
    tabelle = _tabelle(_nachricht(["temperature", "wind"], punkte))
    assert tabelle == [
        "              Mi      Do      Fr",
        "Temperatur ° 3/8 -12/-10 -12/-10",
        "Wind km/h     33      41      38"]
    assert H.breite(tabelle[1]) == 32


def test_ac2_breiter_erster_wert_kuerzt_trotz_schmalem_letzten():
    """AC-2 (Gegenfall): erster Wert breit, letzter schmal: "Temp °". Die gefühlte Temperatur
    ist umgekehrt, hält die letzte Spalte breit und behält "Gefühlt °"."""
    punkte = H.ausblick(je=lambda d, h: {
        "t2m_c": (3.0 if h < 12 else 8.0) if d == 2 else (-12.0 if h < 12 else -10.0),
        "wind_chill_c": (-12.0 if h < 12 else -10.0) if d == 2 else (3.0 if h < 12 else 8.0)})
    assert _tabelle(_nachricht(["temperature", "wind_chill"], punkte)) == [
        "              Mi      Do      Fr",
        "Temp °   -12/-10 -12/-10     3/8",
        "Gefühlt °    3/8     3/8 -12/-10"]


# ═══════════════════════════ AC-3: alle wählbaren Größen ═════════════════════


def _extrem() -> list:
    from app.models import ThunderLevel

    return H.ausblick(je=lambda d, h: dict(
        _frost(d, h), wind10m_kmh=120.0 + d, gust_kmh=180.0 + d, pop_pct=100, precip_1h_mm=15.5,
        cloud_total_pct=100, cloud_low_pct=100, cloud_mid_pct=100, cloud_high_pct=100,
        humidity_pct=100, dewpoint_c=-25.0, uv_index=11.0, visibility_m=60000,
        pressure_msl_hpa=1050.0 + d, freezing_level_m=4500 + d, snowfall_limit_m=4200 + d,
        snow_depth_cm=450.0 + d, snow_new_24h_cm=120.0 + d, thunder_level=ThunderLevel.HIGH))


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_ac3_alle_waehlbaren_groessen_mit_extremwerten(lang, einfach):
    """AC-3: alle 23 Ausblickgrößen mit Extremwerten: jede mit Werten bis 7 Zeichen steht
    in genau einer Tabellenzeile mit Namen, höchstens 32 Zeichen, Werte (aus der HTML-Mail)
    enden unter ihrem Tageskopf; die breiteren stehen vollständig darunter."""
    auswahl = list(H.AUSBLICK_NAME[lang])
    assert len(auswahl) == 23, "Vorbedingung: alle wählbaren Ausblickgrößen"
    punkte = _extrem()
    roh = H.abo([H.zeile(m, einfach=H.STELLEN if einfach else (), hourly=False) for m in auswahl])
    mail = H.mail_ausblick(H.mail_html(roh, result=H.ergebnis(H.ort(NAME, outlook=punkte)), lang=lang),
                           auswahl, lang)[0]
    soll = H.soll_ausblick(mail, lang)
    doppelt = Counter(n for n, _w in soll)
    soll = [(f"{n} {H.AUSBLICK_NAME[lang][m][1]}" if doppelt[n] > 1 else n, w)
            for m, (n, w) in zip(auswahl, soll)]
    schmal = [(n, w) for n, w in soll if max(map(H.breite, w)) <= 7]
    assert len(schmal) >= 21, f"Vorbedingung: fast alle Größen in der Tabelle: {soll}"
    msg = _nachricht(auswahl, punkte, lang, einfach)
    richtung = H.AUSBLICK_NAME[lang]["wind_direction"][0]
    ist = _tabelle(msg, lang)
    if "°" in next(z for z in ist if z.startswith(richtung)):  # Rohform mit Gradzeichen
        schmal = [(n, [f"{x}°" for x in w]) if n == richtung else (n, w) for n, w in schmal]
    assert ist == _soll_tabelle(schmal, H.TAGE[lang], lang), msg
    assert all(H.breite(z) <= 32 and "…" not in z for z in ist), msg
    darunter = "\n".join(H.sichtbare_zeilen(msg))
    for name, werte in soll:
        if max(map(H.breite, werte)) > 7:
            zeile = f"{name}: " + " · ".join(f"{t} {w}" for t, w in zip(H.TAGE[lang], werte))
            assert zeile in darunter, f"{zeile!r} fehlt unter der Tabelle:\n{msg}"


# ═══════════════════════════ AC-4: Auffangnetz ═══════════════════════════════


def test_ac4_groesse_ohne_platz_steht_ungekuerzt_unter_der_tabelle():
    """AC-4: fünfstellige Nullgradgrenze neben -12/-10 (11 + 1 + 5 = 17 > 16, kein
    Kurzname): sie steht unter der Tabelle, alle anderen samt Gewitter bleiben darin."""
    punkte = _frosttage(freezing_level_m=10000, **_gewitter())
    msg = _nachricht(["temperature", "freezing_level", "wind", "thunder"], punkte)
    assert _tabelle(msg) == [
        "              Mi      Do      Fr",
        "Temp °   -12/-10 -12/-10 -12/-10",
        "Wind km/h     33      41      38",
        "Gewitter  leicht  leicht  leicht"], msg
    assert "0°-Grenze: Mi 10000 · Do 10000 · Fr 10000" in H.sichtbare_zeilen(msg), msg


def _viertage(lang: str, auswahl: list[str]) -> str:
    """Ausblick-Rumpf mit vier Tagen (so schmal sind drei Tage nie)."""
    from app.ampel import resolve_ampel
    from i18n.format import fmt_weekday
    from output.renderers.email.outlook import build_outlook_row
    from output.renderers.narrow import ausblick_telegram
    from services.weather_metrics import summarize_points

    ampel = resolve_ampel({"display_config": {}})
    rows = []
    for d in range(1, 5):
        tag = H.ZIELTAG + timedelta(days=d)
        punkte = [H.punkt(tag, h, **{**_frost(0, h), "wind_chill_c": 3.0 if h < 12 else 8.0})
                  for h in range(1, 24, 3)]
        rows.append({**build_outlook_row(
            summarize_points(punkte), punkte, fmt_weekday(tag, lang), ZoneInfo("Europe/Vienna"),
            metrics=auswahl, lang=lang, context="route", ampel=ampel), "date": tag, "name": f"E{d}"})
    return ausblick_telegram(rows, auswahl, lang, ampel=ampel)


def test_ac4_tabelle_wird_ohne_die_breite_groesse_neu_gerechnet():
    """AC-4: bei vier Tagen passt selbst "Temp °" nicht. Nur diese Größe geht unter die
    Tabelle; die Spalten werden danach wieder schmal und alle anderen Zeilen passen."""
    text = _viertage("de", ["wind", "temperature", "wind_chill", "thunder"])
    tabelle, *danach = H.teile(text)
    assert tabelle.art == "pre" and tabelle.zeilen == [
        "           Mi  Do  Fr  Sa",
        "Wind km/h  33  33  33  33",
        "Gefühlt ° 3/8 3/8 3/8 3/8",
        "Gewitter    –   –   –   –"], text
    assert [H.klartext(z) for t in danach for z in t.zeilen] == [
        "Temperatur: Mi -12/-10 · Do -12/-10 · Fr -12/-10", "Sa -12/-10"], text


# ═══════════════════════════ AC-5: Trip gleich Orte ══════════════════════════


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac5_trip_zeigt_dieselbe_tabelle(lang):
    """AC-5: der Trip-Ausblick mit Auswahl zeigt aus denselben Werten dieselbe Tabelle.
    Die übrigen Kanäle bewachen die unveränderten Goldens (``test_ac12_waechter_*``)."""
    trip, _mail = _trip_ausblick(_frosttage(), VIER, lang)
    assert _tabelle(trip, lang) == TABELLE_BREIT[lang], trip


# ═══════════════════════════ AC-6: Orte-Prüfer ═══════════════════════════════


def _mit_tabelle(lang: str) -> tuple[dict, list[str]]:
    """Gültige Nachricht im Soll der Spec: echter Versand, Ausblick-Tabelle wörtlich
    (unabhängig davon, was der Renderer heute baut)."""
    roh = _abo(VIER)
    loc = H.ort(NAME, hourly=H.stunden(8, 10), outlook=_frosttage())
    kopf, msg = H.telegram(roh, result=H.ergebnis(loc), lang=lang)
    ist, soll = "\n".join(_tabelle(msg, lang)), "\n".join(TABELLE_BREIT[lang])
    assert ist in msg, msg
    return roh, [kopf, msg.replace(ist, soll)]


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac6_neue_form_mit_kurznamen_besteht(tmp_path, lang):
    """AC-6: die einzeilige Form samt Kurznamen besteht ohne Meldung."""
    roh, msgs = _mit_tabelle(lang)
    _bestanden(_pruefe(tmp_path, roh, msgs, lang), _datei(msgs))


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac6_strich_an_einem_tag_und_ampelpunkte_bestehen(tmp_path, lang):
    """AC-6 (Wächter): "–" ist ein Wert, Ampelpunkte und Symbole zählen doppelt breit; die
    echte Nachricht mit allem zusammen bekommt keine Falschmeldung."""
    punkte = H.ausblick(je=lambda d, h: {"uv_index": None} if d == 1 else {})
    roh = _abo([H.zeile(m, einfach=H.STELLEN if m in ("wind", "gust", "cloud_total") else ())
                for m in ("temperature", "wind", "wind_direction", "gust", "cloud_total", "uv_index")])
    msgs = H.telegram(roh, result=H.ergebnis(H.ort(NAME, hourly=H.stunden(8, 10), outlook=punkte)),
                      lang=lang)
    tabelle = "\n".join(_tabelle(msgs[1], lang))
    assert "–" in tabelle and set(tabelle) & set(H.PUNKTE), f"Vorbedingung:\n{tabelle}"
    _bestanden(_pruefe(tmp_path, roh, msgs, lang), _datei(msgs))


#: Fall -> (alte Zeile, neue Zeile(n), Meldung) je Sprache
FAELSCHUNGEN = {
    "name_fehlt": {
        "de": ("Temp °   -12/-10", "         -12/-10", "ohne Namen"),
        "en": ("Temp °   -12/-10", "         -12/-10", "ohne Namen")},
    "name_in_eigener_zeile": {
        "de": ("Temp °   -12/-10", "Temperatur °\n         -12/-10", "ohne Wert unter Mi, Do, Fr"),
        "en": ("Temp °   -12/-10", "Temp °\n         -12/-10", "ohne Wert unter Wed, Thu, Fri")},
    "wert_fehlt": {
        "de": ("Wind km/h     33      41      38", "Wind km/h     33              38",
               "ohne Wert unter Do"),
        "en": ("Wind km/h     33      41      38", "Wind km/h     33              38",
               "ohne Wert unter Thu")},
    "letzter_wert_fehlt": {
        "de": ("Wind km/h     33      41      38", "Wind km/h     33      41", "ohne Wert unter Fr"),
        "en": ("Wind km/h     33      41      38", "Wind km/h     33      41", "ohne Wert unter Fri")},
    "spalte_verschoben": {
        "de": ("Wind km/h     33      41      38", "Wind km/h     33     41       38",
               "Wert '41' steht nicht unter Do"),
        "en": ("Wind km/h     33      41      38", "Wind km/h     33     41       38",
               "Wert '41' steht nicht unter Thu")},
}


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", FAELSCHUNGEN)
def test_ac6_zeile_ohne_namen_wert_oder_spalte_faellt_auf(tmp_path, fall, lang):
    """AC-6: EINE gezielte Abweichung in der gültigen Nachricht wird mit ihrer Meldung
    gemeldet."""
    alt, neu, meldung = FAELSCHUNGEN[fall][lang]
    roh, msgs = _mit_tabelle(lang)
    _verstoss(_pruefe(tmp_path, roh, [msgs[0], _ersetze(msgs[1], (alt, neu))], lang),
              nennt=(meldung,))
