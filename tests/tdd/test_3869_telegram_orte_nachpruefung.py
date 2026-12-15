"""TDD RED -- #3869: Orte-Telegram, neun Befunde der Nachprüfung (B1 bis B9).

SPEC: docs/specs/modules/telegram_orte_nachpruefung_3869.md (AC-1 bis AC-13;
AC-14 ist die Live-Prüfung auf Staging und steht nicht hier).

Kern-Schicht, deterministisch, ohne Netz, KEIN Mock()/patch()/MagicMock: echte DTOs,
echter Einstieg ``compare_kanaltexte_rendern`` bzw. Versandpfad. Orakel ist die
HTML-Mail desselben Abos (Werte, Ampelpunkte, Reihenfolge) oder der Wortlaut der
Spec, nie der Telegram-Code. Helfer und Leser: ``_3869_orte_telegram_helfer``.

Mit "Wächter" gekennzeichnete Tests sichern Unverändertes und sind schon vor der
Umsetzung grün.
"""
from __future__ import annotations

import itertools
import re
from datetime import datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from tests.tdd import _3869_orte_telegram_helfer as H
from tests.tdd._3710_steckbrief_helfer import erwartete_zellen, html_fehler
from tests.tdd.test_3840_telegram_orte_lesbar import golden_umgebung  # noqa: F401

SPRACHEN = ["de", "en"]
TITEL_STUNDEN = {"de": "<b>Stundenverlauf</b> (Ortszeit)", "en": "<b>Hourly view</b> (local time)"}
TITEL_AUSBLICK = {"de": "<b>3-Tages-Ausblick</b>", "en": "<b>3-day outlook</b>"}
WEITERE = {"de": "Weitere Werte", "en": "More values"}
OHNE_WERT = {"de": "ohne Wert: ", "en": "no value: "}
KAPPUNG = ("vollständig per E-Mail", "full view by email", "Telegram-Limit", "Telegram limit")
STUFENWOERTER = ("schwach", "mäßig", "stark")


def _zeilen(auswahl: list[str], einfach: bool = False) -> list[dict]:
    return [H.zeile(m, einfach=H.STELLEN if einfach else ()) for m in auswahl]


def _titel_stelle(nachricht: str, titel: str) -> int:
    """Index des Textteils, dessen LETZTE Zeile ``titel`` ist und auf den direkt eine
    Tabelle folgt; sichtbar, also außerhalb des aufklappbaren Blocks."""
    teile = H.teile(nachricht)
    for i, t in enumerate(teile):
        if t.art == "text" and not t.im_block and t.zeilen[-1] == titel:
            return i
    raise AssertionError(f"sichtbare Überschrift {titel!r} (letzte Zeile vor ihrer Tabelle) "
                         f"fehlt:\n{nachricht}")


# ═══════════════════════════ AC-1: Stundentabellen teilen ════════════════════


def _beste_aufteilung(zeit: list[str], spalten: list[tuple[str, list[str]]]) -> tuple[int, int]:
    """(kleinste Tabellenzahl, kleinster Unterschied der Spaltenzahlen dabei) über alle
    Aufteilungen in fester Reihenfolge, bei denen jede Tabelle in 32 Zeichen passt."""
    zeitbreite = max(H.breite(z) for z in ["Zt", *zeit])
    breiten = [max(H.breite(x) for x in [kopf, *zellen]) for kopf, zellen in spalten]
    for n in range(1, len(breiten) + 1):
        unterschiede = []
        for schnitte in itertools.combinations(range(1, len(breiten)), n - 1):
            grenzen = [0, *schnitte, len(breiten)]
            stuecke = [breiten[a:b] for a, b in zip(grenzen, grenzen[1:])]
            if all(zeitbreite + sum(x + 1 for x in st) <= H.BREITE for st in stuecke):
                laengen = [len(st) for st in stuecke]
                unterschiede.append(max(laengen) - min(laengen))
        if unterschiede:
            return n, min(unterschiede)
    raise AssertionError("eine einzelne Spalte passt nicht in 32 Zeichen")


def _pruefe_stundentabellen(nachrichten, mail, auswahl, lang: str = "de") -> None:
    """Alle Stundentabellen eines Ortes gegen die Mail desselben Abos."""
    stunden, werte = mail
    soll = [(H.KUERZEL[m], werte[m]) for m in auswahl if m in werte]
    tabs = H.stundentabellen(nachrichten, lang)
    assert tabs, f"keine Stundentabelle gefunden:\n{nachrichten}"
    gelesen = [H.lies_stunden(t) for t in tabs]
    koepfe = [k for _zeit, spalten in gelesen for k in spalten]
    assert koepfe == [k for k, _w in soll], (
        f"AC-1: jede Größe mit Wert genau einmal und in der Folge der Auswahl erwartet:\n"
        f"ist:  {koepfe}\nsoll: {[k for k, _w in soll]}")
    for tabelle, (zeit, spalten) in zip(tabs, gelesen):
        assert zeit == stunden, f"AC-1: jede Tabelle beginnt mit allen Stunden {stunden}: {zeit}"
        zu_breit = [z for z in tabelle if H.breite(z) > H.BREITE]
        assert not zu_breit, f"AC-1: Zeilen breiter als 32 Zeichen: {zu_breit}"
        for kuerzel, zellen in spalten.items():
            assert zellen == dict(soll)[kuerzel], (
                f"AC-1: Spalte {kuerzel} weicht von der Mail ab:\nist:  {zellen}\n"
                f"soll: {dict(soll)[kuerzel]}")
    groessen = [len(spalten) for _z, spalten in gelesen]
    anzahl, unterschied = _beste_aufteilung(stunden, soll)
    assert len(tabs) == anzahl, f"AC-1: kleinste Tabellenzahl {anzahl} erwartet, war {len(tabs)}"
    assert max(groessen) - min(groessen) == unterschied, (
        f"AC-1: Spalten nicht so gleichmäßig wie möglich verteilt: {groessen}")
    text = "\n".join(nachrichten) if isinstance(nachrichten, list) else nachrichten
    assert not [h for h in KAPPUNG if h in text], f"AC-1: Kappungshinweis steht noch da:\n{text}"


def _regenart(h: int) -> dict:
    """Wechselnde Niederschlagsart; die längste ist ein Zellentext mit Leerzeichen."""
    from app.models import PrecipType as P

    return {"precip_type": {12: P.SNOW, 13: P.MIXED, 14: P.FREEZING_RAIN}.get(h, P.RAIN)}


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_ac1_siebzehn_groessen_alle_spalten_mit_den_werten_der_mail(lang, einfach):
    """AC-1: 17 Größen, DE/EN, Roh/Einfach: jede Spalte der Mail steht genau einmal in
    einer der wenigsten möglichen Tabellen, mit denselben Werten je Stunde."""
    roh = H.abo(_zeilen(H.SIEBZEHN_STUNDEN, einfach))
    result = H.ergebnis(H.ort(hourly=H.stunden(je=_regenart)))
    mail = H.mail_stunden(H.mail_html(roh, result=result, lang=lang), H.SIEBZEHN_STUNDEN, lang)[0]
    _pruefe_stundentabellen(H.telegram(roh, result=result, lang=lang)[1:], mail,
                            H.SIEBZEHN_STUNDEN, lang)


@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_ac1_alle_waehlbaren_groessen_bei_frost(einfach):
    """AC-1: alle 22 wählbaren Größen mit zweistelligen Minusgraden, je Ort eigene
    Werte (keine Zelle aus dem Nachbarort), umgekehrte Reihenfolge der Auswahl."""
    auswahl = list(reversed(H.ALLE_STUNDEN))
    roh = H.abo(_zeilen(auswahl, einfach))
    result = H.ergebnis(H.ort("Nordheim", 0, hourly=H.stunden(versatz=-18)),
                        H.ort("Waldhof", 1, hourly=H.stunden(versatz=-11, uv_index=1.0)))
    mail = H.mail_stunden(H.mail_html(roh, result=result), auswahl)
    tg = H.telegram(roh, result=result)
    trenn = next(i for i, n in enumerate(tg) if H.klartext(n).startswith("📍 Waldhof"))
    _pruefe_stundentabellen(tg[1:trenn], mail[0], auswahl)
    _pruefe_stundentabellen(tg[trenn:], mail[1], auswahl)


def test_ac1_spalte_mit_einem_einzigen_wert_bleibt_ohne_wert_entfaellt():
    """AC-1: eine Größe mit Wert in nur einer Stunde bleibt als Spalte (auch als
    letzte von vielen), eine ganz ohne Wert entfällt."""
    auswahl = [m for m in H.SIEBZEHN_STUNDEN if m != "temperature"] + ["pressure", "snow_depth"]
    punkte = H.ohne(H.stunden(je=lambda h: {} if h == 14 else {"snow_depth_cm": None}), "pressure")
    result = H.ergebnis(H.ort(hourly=punkte))
    roh = H.abo(_zeilen(auswahl))
    stunden, werte = H.mail_stunden(H.mail_html(roh, result=result), auswahl)[0]
    assert set(werte.pop("pressure")) == {"–"}, "Vorbedingung: Luftdruck ohne Wert"
    assert werte["snow_depth"].count("–") == len(stunden) - 1, "Vorbedingung: ein Schneewert"
    _pruefe_stundentabellen(H.telegram(roh, result=result)[1:], (stunden, werte), auswahl)


# ═══════════════════════════ AC-2: Ausblick sichtbar ═════════════════════════


def _pruefe_block(nachricht: str) -> None:
    teile = H.teile(nachricht)
    assert nachricht.count("<blockquote") <= 1, (
        f"AC-2: höchstens ein aufklappbarer Block erwartet:\n{nachricht}")
    assert not [t for t in teile if t.art == "pre" and t.im_block], (
        f"AC-2: Tabelle im aufklappbaren Block:\n{nachricht}")
    assert not any(t.im_block for t in teile[:-1]), (
        f"AC-2: der aufklappbare Block muss zuletzt stehen:\n{nachricht}")


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac2_ausblick_mit_ueberschrift_sichtbar_und_aufbau_von_oben(lang):
    """AC-2: fette Überschrift direkt über der sichtbaren Ausblick-Tabelle, höchstens ein
    Block ohne Tabelle am Ende; Reihenfolge Name, Werte, Stundenverlauf, Vortag, Ausblick."""
    from tests.helpers.telegram_briefing_fixture import _day_comparison

    tg = H.telegram(H.abo(H.SIEBZEHN_STUNDEN + ["sunshine"]), lang=lang,
                    vortag={"ort-0": _day_comparison()})
    assert len(tg) == 2, f"AC-2: Kopf und eine Ort-Nachricht erwartet, waren {len(tg)}"
    msg = tg[1]
    _pruefe_block(msg)
    teile = H.teile(msg)
    i_stunden = _titel_stelle(msg, TITEL_STUNDEN[lang])
    i_ausblick = _titel_stelle(msg, TITEL_AUSBLICK[lang])
    assert teile[i_ausblick + 1].art == "pre" and not teile[i_ausblick + 1].im_block
    assert teile[i_ausblick + 1].zeilen[0].split() == H.TAGE[lang], (
        f"AC-2: unter der Überschrift steht nicht die Ausblick-Tabelle:\n{msg}")
    assert i_stunden < i_ausblick, f"AC-2: Ausblick muss unter dem Stundenverlauf stehen:\n{msg}"
    vortag = {"de": "Ggü. Vortag: ", "en": "vs. yesterday: "}[lang]
    assert any(H.klartext(z).startswith(vortag) for z in teile[i_ausblick].zeilen[:-1]), (
        f"AC-2: Vortag-Zeile muss zwischen Stundenverlauf und Ausblick stehen:\n{msg}")
    assert msg.count(TITEL_AUSBLICK[lang][3:-4]) == 1, f"AC-2: Überschrift doppelt:\n{msg}"


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac2_ausblick_ohne_daten_zustand_sichtbar_unter_der_ueberschrift(lang):
    """AC-2: ohne Ausblick-Daten steht der Zustandstext sichtbar direkt unter der fetten
    Überschrift, nicht im aufklappbaren Block."""
    from output.renderers.email.outlook_state_hint import OutlookState, render_outlook_state_plain

    result = H.ergebnis(H.ort(outlook=[]))
    msg = H.telegram(H.abo(H.SIEBZEHN_STUNDEN), result=result, lang=lang)[1]
    _pruefe_block(msg)
    zustand = render_outlook_state_plain(OutlookState.UNAVAILABLE, lang=lang)
    zeilen = [z for t in H.teile(msg) if t.art == "text" and not t.im_block for z in t.zeilen]
    assert TITEL_AUSBLICK[lang] in zeilen, f"AC-2: fette Überschrift nicht sichtbar:\n{msg}"
    assert H.klartext(zeilen[zeilen.index(TITEL_AUSBLICK[lang]) + 1]) == zustand, (
        f"AC-2: Zustandstext {zustand!r} muss sichtbar unter der Überschrift stehen:\n{msg}")


def test_ac2_ausblick_aus_keine_ueberschrift():
    """AC-2 (Wächter): bei abgewähltem Ausblick steht weder Überschrift noch Tabelle."""
    roh = H.abo([H.zeile(m, outlook=False) for m in ("wind", "gust")])
    msg = H.telegram(roh)[1]
    assert "3-Tages-Ausblick" not in msg and not H.ausblicktabellen(msg), msg


# ═══════════════════════════ AC-3: Ampelpunkte (Entwurf A) ═══════════════════

WINDIG = ["temperature", "wind", "wind_direction", "gust", "uv_index"]
AMPEL_ENG = {"metrics": {"wind": H.grenzen(20, 30, 40), "gust": H.grenzen(20, 30, 40)}}
AMPEL_WEIT = {"metrics": {"wind": H.grenzen(5, 60, 100), "gust": H.grenzen(60, 80, 100)}}


def _windig():
    def je(h):
        return {"wind10m_kmh": (10.0, 25.0, 35.0, 50.0)[h % 4], "gust_kmh": (50.0, 35.0, 10.0)[h % 3]}

    def je_tag(d, _h):
        return {"wind10m_kmh": (10.0, 25.0, 50.0)[d], "gust_kmh": (35.0, 50.0, 10.0)[d]}

    return H.ergebnis(H.ort(hourly=H.stunden(je=je), outlook=H.ausblick(je=je_tag)))


def _punkte(werte) -> set[str]:
    return {c for w in werte for c in w if c in H.PUNKTE}


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac3_ampelpunkte_in_beiden_tabellen_wie_in_der_mail(lang):
    """AC-3: Wind und Böen auf Einfach zeigen je Stunde und Tag den Punkt der HTML-Mail
    desselben Abos, unter zwei Ampeln verschieden; Windrichtung klebt am Punkt, die
    Zeilen stehen im Ausblick am Platz der Auswahl und ohne Einheit."""
    farben_je_ampel = []
    for ampel in (AMPEL_ENG, AMPEL_WEIT):
        roh = H.abo(_zeilen(WINDIG, einfach=True), ampel=ampel)
        mail = H.mail_html(roh, result=_windig(), lang=lang)
        msg = H.telegram(roh, result=_windig(), lang=lang)[1]
        stunden = H.mail_stunden(mail, WINDIG, lang)[0]
        _pruefe_stundentabellen(msg, stunden, WINDIG, lang)
        soll = H.soll_ausblick(H.mail_ausblick(mail, WINDIG, lang)[0], lang)
        assert [n for n, _w in soll][1:4] == [H.AUSBLICK_NAME[lang][m][0] for m in WINDIG[1:4]]
        assert H.ist_ausblick(msg, soll, lang) == soll, (
            f"AC-3 ({lang}): Ausblick weicht von den Punkten der Mail ab:\n{msg}")
        farben_je_ampel.append((_punkte(stunden[1]["wind"] + stunden[1]["gust"]),
                                _punkte(w for _n, ws in soll for w in ws)))
        woerter = STUFENWOERTER if lang == "de" else ("light", "moderate", "strong")
        tabellen = "\n".join(z for t in H.tabellen(msg) for z in t)
        assert not [w for w in woerter if w in tabellen], f"AC-3: Stufenwort in Tabelle:\n{tabellen}"
    assert farben_je_ampel[0] == (set(H.PUNKTE), set(H.PUNKTE)), (
        f"Vorbedingung: alle vier Farben in beiden Tabellen: {farben_je_ampel[0]}")
    assert farben_je_ampel[1] != farben_je_ampel[0], "Vorbedingung: zweite Ampel färbt anders"


@pytest.mark.parametrize("mid", ["precipitation", "rain_probability"])
def test_ac3_auch_regen_und_regenwahrscheinlichkeit_als_punkt(mid):
    """AC-3: jede Größe, die in der Mail bei Einfach ein Punkt ist, wird einer (keine
    eigene Liste nur für Wind und Böen); Rohgrößen daneben behalten Zahl und Einheit."""
    auswahl = ["wind", mid, "humidity"]
    roh = H.abo([H.zeile(m, einfach=H.STELLEN if m == mid else ()) for m in auswahl])
    je_tag = [{"precip_1h_mm": x, "pop_pct": p} for x, p in ((0.0, 5), (0.3, 45), (3.0, 95))]
    result = H.ergebnis(H.ort(outlook=H.ausblick(je=lambda d, _h: je_tag[d])))
    mail = H.mail_html(roh, result=result)
    msg = H.telegram(roh, result=result)[1]
    _pruefe_stundentabellen(msg, H.mail_stunden(mail, auswahl)[0], auswahl)
    soll = H.soll_ausblick(H.mail_ausblick(mail, auswahl)[0])
    assert len(_punkte(soll[1][1])) == 3, f"Vorbedingung: drei Stufen im Ausblick: {soll}"
    assert H.ist_ausblick(msg, soll) == soll, f"AC-3: Ausblick falsch:\n{msg}"


@pytest.mark.parametrize("lang,zeile", [
    ("de", "Sonne: Mi wechselhaft · Do wechselhaft · Fr wechselhaft"),
    ("en", "Sun: Wed changeable · Thu changeable · Fri changeable")])
def test_ac3_symbole_bleiben_und_lange_woerter_stehen_sichtbar_unter_der_tabelle(lang, zeile):
    """AC-3/B3: Wolken bleiben auf Einfach ein Symbol in der Tabelle; das Sonnenwort
    steht sichtbar zwischen Ausblick-Tabelle und aufklappbarem Block."""
    auswahl = ["wind", "cloud_total", "sunshine", "humidity"]
    roh = H.abo(_zeilen(auswahl, einfach=True))
    msg = H.telegram(roh, lang=lang)[1]
    mail = H.mail_ausblick(H.mail_html(roh, lang=lang), auswahl, lang)[0]
    soll = H.soll_ausblick({m: w for m, w in mail.items() if m != "sunshine"}, lang)
    assert H.ist_ausblick(msg, soll, lang) == soll, f"B3: Ausblick-Tabelle falsch:\n{msg}"
    teile = H.teile(msg)
    danach = teile[_titel_stelle(msg, TITEL_AUSBLICK[lang]) + 2]
    assert danach.art == "text" and not danach.im_block and zeile in danach.zeilen, (
        f"B3: {zeile!r} muss sichtbar unter der Ausblick-Tabelle stehen:\n{msg}")


# ═══════════════════════════ AC-4: breite Werte im Ausblick ══════════════════


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac4_zweistellige_minusgrade_bleiben_an_ihrem_platz(lang):
    """AC-4: drei Wintertage mit "-12/-10" und "-19/-17": Temperatur und gefühlte
    Temperatur bleiben an ihrem Platz in der Tabelle, ungekürzt, höchstens 32 breit."""
    auswahl = ["wind", "temperature", "uv_index", "wind_chill", "pressure", "fresh_snow"]
    result = H.ergebnis(H.ort(outlook=H.ausblick(
        je=lambda d, h: {"t2m_c": -12.0 - d + 2 * (h > 12), "wind_chill_c": -19.0 - d + 2 * (h > 12)})))
    roh = H.abo(_zeilen(auswahl))
    mail = H.mail_ausblick(H.mail_html(roh, result=result, lang=lang), auswahl, lang)[0]
    assert mail["temperature"] == ["-12/-10", "-13/-11", "-14/-12"], f"Vorbedingung: {mail}"
    # Seit #3872 einzeilig, dafür bei Platzmangel mit Kurznamen.
    soll = [(H.AUSBLICK_KURZ[lang].get(n, n), w) for n, w in H.soll_ausblick(mail, lang)]
    msg = H.telegram(roh, result=result, lang=lang)[1]
    assert H.ist_ausblick(msg, soll, lang) == soll, (
        f"AC-4 ({lang}): Werte oder Reihenfolge falsch, soll {soll}:\n{msg}")
    for z in H.ausblicktabellen(msg, lang)[0]:
        assert H.breite(z) <= H.BREITE and "…" not in z, f"AC-4: Zeile zu breit/gekürzt: {z!r}"


# ═══════════════════════════ AC-5: Vermerke bündeln ══════════════════════════


def _gewitter(hagel: bool = False) -> dict:
    from app.models import ThunderLevel

    return dict(thunder_level=ThunderLevel.LOW, thunder_level_signals=["cape"], cape_jkg=900.0,
                hail_flag=True if hagel else None)


def _vermerke(nachricht: str, lang: str) -> tuple[list[str], list[str]]:
    """(``↳``-Zeilen nach der letzten Stundentabelle, nach der Ausblick-Tabelle), nach
    der Lage im Text gelesen; ob sie sichtbar stehen, prüft ``_sichtbar_gebuendelt``."""
    stunden, tage, ziel = [], [], None
    for t in H.teile(nachricht):
        if t.art == "pre":
            ziel = stunden if t.zeilen[0].split()[:1] == [H.ZEIT[lang]] else tage
        elif ziel is not None:
            ziel += [H.klartext(z) for z in t.zeilen if "↳" in z]
    return stunden, tage


def _sichtbar_gebuendelt(nachricht: str) -> None:
    assert not [z for z in H.block_zeilen(nachricht) if "↳" in z], (
        f"AC-5: Vermerk im aufklappbaren Block:\n{nachricht}")


STUNDEN_FAELLE = {
    # Fall: (Gewitterstunden, Reihe von/bis, DE, EN); Stunden > 23 = Folgetag
    "durchgehend": (range(9, 24), (6, 23), "09–23 Uhr", "09:00–23:00"),
    "luecke": ([9, 10, 11, 14, 15, 16], (6, 23), "09–11, 14–16 Uhr", "09:00–11:00, 14:00–16:00"),
    "einzeln": ([9], (6, 23), "09 Uhr", "09:00"),
    "mitternacht": (range(22, 26), (20, 28), "22–01 Uhr", "22:00–01:00"),
}


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", STUNDEN_FAELLE)
def test_ac5_gleiche_stundenvermerke_in_genau_einer_zeile(fall, lang):
    """AC-5: gleicher Vermerk durchgehend, mit Lücke, einzeln und über Mitternacht ergibt
    genau eine Zeile im Wortlaut der Spec, sichtbar unter dem Stundenverlauf."""
    stunden, (von, bis), de, en = STUNDEN_FAELLE[fall]
    result = H.ergebnis(H.ort(hourly=H.stunden(
        von, bis, je=lambda h: _gewitter() if h in stunden else {})))
    msg = H.telegram(H.abo(["wind", "thunder", "uv_index"]), result=result, lang=lang)[1]
    soll = f"{de} ↳ ⚡ leicht · CAPE" if lang == "de" else f"{en} ↳ ⚡ light · CAPE"
    assert _vermerke(msg, lang)[0] == [soll], f"AC-5 ({fall}, {lang}): soll {soll!r}:\n{msg}"
    _sichtbar_gebuendelt(msg)


def test_ac5_verschiedene_stundenvermerke_getrennt_und_jede_stunde_einmal():
    """AC-5: Hagel nur um 12 Uhr und mittlere Stufe ab 17 Uhr bleiben eigene Zeilen; jede
    Stunde mit Vermerk ist durch genau einen Bereich mit IHREM Text abgedeckt."""
    from app.models import ThunderLevel

    def je(h):
        if h < 9:
            return {}
        stufe = {"thunder_level": ThunderLevel.MED} if h >= 17 else {}
        return {**_gewitter(hagel=h == 12), **stufe}

    auswahl = ["wind", "thunder", "uv_index"]
    roh, result = H.abo(auswahl), H.ergebnis(H.ort(hourly=H.stunden(je=je)))
    msg = H.telegram(roh, result=result)[1]
    zellen = H.mail_gewitter(H.mail_html(roh, result=result), auswahl)[0]
    soll = {f"{h:02d}": f"⚡ {z.lstrip('⚡')}" for h, z in zip(range(6, 24), zellen) if " · " in z}
    assert len(soll) == 15 and len(set(soll.values())) == 3, f"Vorbedingung: {soll}"
    zeilen = _vermerke(msg, "de")[0]
    assert len(zeilen) == 3, f"AC-5: je verschiedenem Vermerk eine Zeile erwartet: {zeilen}"
    ist: dict[str, str] = {}
    for z in zeilen:
        bereiche, text = re.fullmatch(r"([\d–, ]+) Uhr ↳ (.+)", z).groups()
        for b in bereiche.split(", "):
            von, _, bis = b.partition("–")
            for h in range(int(von), int(bis or von) + 1):
                assert f"{h:02d}" not in ist, f"AC-5: Stunde {h} doppelt abgedeckt: {zeilen}"
                ist[f"{h:02d}"] = text
    assert ist == soll, f"AC-5: Abdeckung falsch:\nist:  {ist}\nsoll: {soll}"


TAGES_FAELLE = {
    # Fall: Beginn der Gewitterstunden je Tag (None = kein Gewitter), DE, EN
    "drei_tage": ((4, 4, 4), ["Mi–Fr ↳ ⚡ leicht · 4 Uhr · CAPE"],
                  ["Wed–Fri ↳ ⚡ light · 4:00 · CAPE"]),
    "luecke": ((4, None, 4), ["Mi, Fr ↳ ⚡ leicht · 4 Uhr · CAPE"],
               ["Wed, Fri ↳ ⚡ light · 4:00 · CAPE"]),
    "einzeln": ((None, 4, None), ["Do ↳ ⚡ leicht · 4 Uhr · CAPE"],
                ["Thu ↳ ⚡ light · 4:00 · CAPE"]),
    "verschieden": ((4, 10, 4), ["Mi, Fr ↳ ⚡ leicht · 4 Uhr · CAPE", "Do ↳ ⚡ leicht · 10 Uhr · CAPE"],
                    ["Wed, Fri ↳ ⚡ light · 4:00 · CAPE", "Thu ↳ ⚡ light · 10:00 · CAPE"]),
}


def _gewittertage(beginn: tuple):
    return H.ausblick(je=lambda d, h: _gewitter() if beginn[d] is not None and h >= beginn[d] else {})


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", TAGES_FAELLE)
def test_ac5_gleiche_tagesvermerke_gebuendelt_orte_und_trip(fall, lang):
    """AC-5: gleicher Vermerk an drei Tagen, mit Lücke, an einem Tag und verschieden, bei
    Orten sichtbar unter dem Ausblick und im Trip-Ausblick mit Auswahl genauso."""
    beginn, de, en = TAGES_FAELLE[fall]
    soll = de if lang == "de" else en
    auswahl = ["wind", "thunder", "uv_index"]
    punkte = _gewittertage(beginn)
    msg = H.telegram(H.abo(auswahl), result=H.ergebnis(H.ort(outlook=punkte)), lang=lang)[1]
    assert sorted(_vermerke(msg, lang)[1]) == sorted(soll), f"AC-5 ({fall}, {lang}) Orte:\n{msg}"
    _sichtbar_gebuendelt(msg)
    trip, _mail = _trip_ausblick(punkte, auswahl, lang)
    ist = [H.klartext(z) for t in H.teile(trip) if t.art == "text" for z in t.zeilen if "↳" in z]
    assert sorted(ist) == sorted(soll), f"AC-5 ({fall}, {lang}) Trip:\n{trip}"


# ═══════════════════════════ AC-6: Legende ═══════════════════════════════════

LEGENDE_AUSWAHL = ["wind_chill", "wind", "wind_direction", "gust", "rain_probability",
                   "precipitation", "thunder", "cloud_total", "uv_index", "humidity", "dewpoint"]
LEGENDE = {
    "de": """Kürzel im Stundenverlauf
TF gefühlte Temperatur °C
W Wind km/h mit Richtung · G Böen km/h
PR Regenwahrscheinlichkeit % · R Regen mm
TH Gewitter · CT Wolken % · UV UV-Index
HU Luftfeuchte % · DP Taupunkt °C
🟢 unkritisch · 🟡 Achtung · 🟠 Warnung · 🔴 Gefahr""",
    "en": """Abbreviations in the hourly view
TF feels-like temperature °C
W wind km/h with direction · G gusts km/h
PR chance of rain % · R rain mm
TH thunderstorm · CT cloud % · UV UV index
HU humidity % · DP dew point °C
🟢 no concern · 🟡 caution · 🟠 warning · 🔴 danger""",
}
#: Legenden-Eintrag je Größe: (Text, Einheit).
EINTRAG = {
    "de": {
        "temperature": ("T Temperatur", "°C"), "wind_chill": ("TF gefühlte Temperatur", "°C"),
        "wind": ("W Wind", "km/h"), "gust": ("G Böen", "km/h"),
        "rain_probability": ("PR Regenwahrscheinlichkeit", "%"), "precipitation": ("R Regen", "mm"),
        "thunder": ("TH Gewitter", ""), "cloud_total": ("CT Wolken", "%"),
        "uv_index": ("UV UV-Index", ""), "cloud_low": ("CL tiefe Wolken", "%"),
        "cloud_mid": ("CM mittelhohe Wolken", "%"), "cloud_high": ("CH hohe Wolken", "%"),
        "humidity": ("HU Luftfeuchte", "%"), "precip_type": ("PT Niederschlagsart", ""),
        "dewpoint": ("DP Taupunkt", "°C"), "visibility": ("VS Sichtweite", "km"),
        "snowfall_limit": ("SL Schneefallgrenze", "m"), "freezing_level": ("FZ Nullgradgrenze", "m"),
        "pressure": ("HP Luftdruck", "hPa"), "snow_depth": ("SD Schneehöhe", "cm"),
        "fresh_snow": ("NS24+ Neuschnee", "cm"),
    },
    "en": {
        "temperature": ("T temperature", "°C"), "wind_chill": ("TF feels-like temperature", "°C"),
        "wind": ("W wind", "km/h"), "gust": ("G gusts", "km/h"),
        "rain_probability": ("PR chance of rain", "%"), "precipitation": ("R rain", "mm"),
        "thunder": ("TH thunderstorm", ""), "cloud_total": ("CT cloud", "%"),
        "uv_index": ("UV UV index", ""), "cloud_low": ("CL low clouds", "%"),
        "cloud_mid": ("CM mid-level clouds", "%"), "cloud_high": ("CH high clouds", "%"),
        "humidity": ("HU humidity", "%"), "precip_type": ("PT precipitation type", ""),
        "dewpoint": ("DP dew point", "°C"), "visibility": ("VS visibility", "km"),
        "snowfall_limit": ("SL snow line", "m"), "freezing_level": ("FZ freezing level", "m"),
        "pressure": ("HP air pressure", "hPa"), "snow_depth": ("SD snow depth", "cm"),
        "fresh_snow": ("NS24+ fresh snow", "cm"),
    },
}


def _legende(tg: list[str], lang: str = "de") -> list[str]:
    """Zeilen der Legende; sie steht genau einmal, aufklappbar, nur in der Kopfnachricht."""
    titel = LEGENDE[lang].split("\n")[0]
    assert "\n".join(tg).count(titel) == 1, f"AC-6: Legende {titel!r} genau einmal erwartet:\n{tg[0]}"
    assert tg[0].count("<blockquote expandable>") == 1, f"AC-6: ein Block im Kopf erwartet:\n{tg[0]}"
    zeilen = H.block_zeilen(tg[0])
    assert zeilen[0] == titel, f"AC-6: Legende muss im aufklappbaren Block des Kopfs stehen:\n{tg[0]}"
    return zeilen


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac6_legende_woertlich_wie_freigegeben(lang):
    """AC-6: die Auswahl der freigegebenen Vorschau ergibt deren Legende Zeile für Zeile."""
    tg = H.telegram(H.abo(_zeilen(LEGENDE_AUSWAHL)), lang=lang,
                    result=H.ergebnis(H.ort("Nordheim", 0), H.ort("Waldhof", 1)))
    assert _legende(tg, lang) == LEGENDE[lang].split("\n"), f"AC-6 ({lang}):\n{tg[0]}"


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("einfach", [False, True], ids=["roh", "einfach"])
def test_ac6_jedes_kuerzel_erklaert_ueber_alle_waehlbaren_groessen(lang, einfach):
    """AC-6: für alle wählbaren Stundengrößen erklärt die Legende genau die Kürzel der
    Tabellenköpfe in deren Folge, auf Einfach ohne Einheit; Zellen ohne ° und %."""
    auswahl = H.ALLE_STUNDEN
    tg = H.telegram(H.abo(_zeilen(auswahl, einfach)), lang=lang)
    zeilen = _legende(tg, lang)
    assert all(len(z) <= 44 for z in zeilen[:-1]), f"AC-6: Legendenzeile über 44 Zeichen: {zeilen}"
    soll = []
    for mid in (m for m in auswahl if m != "wind_direction"):
        text, einheit = EINTRAG[lang][mid]
        teile = [text, "" if einfach and mid in H.EINFACH_STUNDEN else einheit]
        teile += [{"de": "mit Richtung", "en": "with direction"}[lang]] if mid == "wind" else []
        soll.append(" ".join(t for t in teile if t))
    assert [e for z in zeilen[1:-1] for e in z.split(" · ")] == soll, f"AC-6 ({lang}):\n{tg[0]}"
    tabs = H.stundentabellen(tg[1:], lang)
    assert [k for t in tabs for k in t[0].split()[1:]] == [s.split()[0] for s in soll], (
        f"AC-6: Kürzel der Tabellenköpfe und Legende weichen ab: {[t[0] for t in tabs]}")
    zellen = "\n".join(z for t in tabs for z in t[1:])
    assert "°" not in zellen and "%" not in zellen, f"AC-6: Einheit in Stundenzellen:\n{zellen}"


def test_ac6_nur_gewaehlte_groessen_und_richtung_nur_bei_wahl():
    """AC-6: ohne gewählte Windrichtung fehlt "mit Richtung"; eine Größe, die nur der
    zweite Ort liefert, ist trotzdem erklärt; Abgewähltes steht nicht in der Legende."""
    roh = H.abo([H.zeile("uv_index"), H.zeile("wind"), H.zeile("gust", einfach=("hourly",)),
                 H.zeile("visibility"), H.zeile("humidity", hourly=False)])
    result = H.ergebnis(H.ort("Nordheim", 0, hourly=H.ohne(H.stunden(), "visibility")),
                        H.ort("Waldhof", 1))
    zeilen = _legende(H.telegram(roh, result=result))
    assert zeilen[1:-1] == ["UV UV-Index · W Wind km/h · G Böen", "VS Sichtweite km"], (
        f"AC-6: Legende falsch: {zeilen}")


def test_ac6_ohne_stundenverlauf_keine_legende_mit_stundenverlauf_schon():
    """AC-6: keine Legende bei ausgeschaltetem Stundenverlauf, leerer Stundenauswahl oder
    wenn kein Ort Stundendaten hat; Gegenprobe: ein Ort mit Daten genügt."""
    an = H.abo(["wind", "gust"])
    aus = H.abo(["wind", "gust"], hourly_enabled=False)
    leer = H.abo([H.zeile(m, hourly=False) for m in ("wind", "gust")])
    ohne_daten = H.ort("Waldhof", 1, hourly=[])
    _legende(H.telegram(an, result=H.ergebnis(ohne_daten, H.ort())))
    for name, roh, result in (("ausgeschaltet", aus, None), ("leere Auswahl", leer, None),
                              ("keine Daten", an, H.ergebnis(ohne_daten))):
        kopf = H.telegram(roh, result=result)[0]
        assert "<blockquote" not in kopf and "Kürzel" not in kopf, f"AC-6 ({name}):\n{kopf}"


# ═══════════════════════════ AC-7: eine Zeile "ohne Wert" ════════════════════


def _ohne_wert(nachricht: str, lang: str = "de") -> list[str]:
    """Alle "ohne Wert"-Zeilen; sie dürfen nur im aufklappbaren Block stehen."""
    treffer = [z for z in H.block_zeilen(nachricht) if z.startswith(OHNE_WERT[lang])]
    assert H.klartext(nachricht).count(OHNE_WERT[lang]) == len(treffer), (
        f"AC-7: 'ohne Wert' außerhalb des aufklappbaren Blocks:\n{nachricht}")
    return treffer


@pytest.mark.parametrize("lang,soll", [
    ("de", "ohne Wert: Sichtweite, Niederschlagsart (heute)"),
    ("en", "no value: Visibility, Precipitation type (today)")])
def test_ac7_eine_zeile_ohne_wert_mit_vollen_namen(lang, soll):
    """AC-7: Sichtweite fehlt überall, Niederschlagsart nur heute: genau eine Zeile im
    Block, nach den weiteren Werten, jede Größe einmal."""
    auswahl = ["wind", "gust", "visibility", "precip_type", "humidity", "dewpoint", "cloud_low",
               "cloud_mid", "cloud_high", "pressure"]
    result = H.ergebnis(H.ort(hourly=H.ohne(H.stunden(), "visibility", "precip_type"),
                              outlook=H.ohne(H.ausblick(), "visibility")))
    msg = H.telegram(H.abo(_zeilen(auswahl)), result=result, lang=lang)[1]
    assert _ohne_wert(msg, lang) == [soll], f"AC-7 ({lang}): soll {soll!r}:\n{msg}"
    block = H.block_zeilen(msg)
    assert block[0] == WEITERE[lang] and block.index(soll) > 1, f"AC-7: Lage im Block: {block}"


SICHT_FAELLE = {
    # Fall: (Orte der Sicht-Zeile, heute da, Ausblick da, Soll)
    "fehlt_heute": ({}, False, True, "Sichtweite (heute)"),
    "fehlt_im_ausblick": ({}, True, False, "Sichtweite (Ausblick)"),
    "fehlt_ueberall": ({}, False, False, "Sichtweite"),
    "nur_werte_gewaehlt": ({"hourly": False, "outlook": False}, False, True, "Sichtweite"),
    "nur_stunden_gewaehlt": ({"telegram": False, "outlook": False}, False, True, "Sichtweite"),
    "werte_und_ausblick": ({"hourly": False}, False, True, "Sichtweite (heute)"),
    "stunden_und_ausblick": ({"telegram": False}, False, True, "Sichtweite (heute)"),
    "werte_und_stunden": ({"outlook": False}, False, False, "Sichtweite"),
    "nichts_fehlt": ({}, True, True, None),
}


@pytest.mark.parametrize("fall", SICHT_FAELLE)
def test_ac7_jede_kombination_der_drei_quellen(fall):
    """AC-7: Werte, Stundenverlauf und Ausblick in jeder Kombination: höchstens eine
    Zeile, die Größe einmal mit vollem Namen und dem richtigen Zusatz ("nichts_fehlt"
    und "nur_stunden_gewaehlt" sind Wächter)."""
    orte, heute, danach, soll = SICHT_FAELLE[fall]
    roh = H.abo([H.zeile("wind"), H.zeile("visibility", **orte), H.zeile("gust")])
    result = H.ergebnis(H.ort(
        hourly=H.stunden() if heute else H.ohne(H.stunden(), "visibility"),
        outlook=H.ausblick() if danach else H.ohne(H.ausblick(), "visibility")))
    msg = H.telegram(roh, result=result)[1]
    assert _ohne_wert(msg) == ([f"ohne Wert: {soll}"] if soll else []), f"AC-7 ({fall}):\n{msg}"


def test_ac7_min_und_max_einer_groesse_einmal_genannt():
    """AC-7: fehlen Tief und Hoch derselben Größe und ihre Stundenspalte, steht die Größe
    einmal in der Zeile (Zusammenführung über die Katalog-Kennung)."""
    result = H.ergebnis(H.ort(wind_chill_min=None, wind_chill_max=None,
                              hourly=H.ohne(H.stunden(), "wind_chill")))
    msg = H.telegram(H.abo(["wind", "wind_chill"]), result=result)[1]
    assert _ohne_wert(msg) == ["ohne Wert: Gefühlte Temperatur (heute)"], f"AC-7:\n{msg}"


def test_ac7_ort_ganz_ohne_ausblick_zaehlt_nicht_als_fehlende_groessen():
    """AC-7 (Wächter): hat ein Ort gar keinen Ausblick, sagt das der Zustandstext; die
    Größen stehen nicht einzeln als "(Ausblick)" in der Zeile."""
    msg = H.telegram(H.abo(["wind", "gust"]), result=H.ergebnis(H.ort(outlook=[])))[1]
    assert OHNE_WERT["de"] not in msg, f"AC-7: Größen trotz Zustandstext genannt:\n{msg}"


def test_ac7_nie_eingestellt_nennt_fehlende_tageswerte_nicht():
    """AC-7 (Wächter): ohne gespeicherte Auswahl bleiben fehlende Tageswerte ungenannt
    (Windrichtung und tiefe Wolken stehen in der Standardliste, fehlen heute und haben
    einen Ausblick-Wert)."""
    from tests.tdd._telegram_orte_fixtures import preset

    voll = H.klartext(H.telegram(preset([]), result=H.ergebnis(H.ort()))[1])
    result = H.ergebnis(H.ort(wind_direction_avg=None, cloud_low_avg=None))
    msg = H.telegram(preset([]), result=result)[1]
    text = H.klartext(msg)
    for name in ("Windrichtung", "Wolken tief"):
        assert name in voll and name not in text, f"Vorbedingung: {name} fehlt nur hier:\n{msg}"
    assert OHNE_WERT["de"] not in text, f"AC-7: fehlende Tageswerte genannt:\n{msg}"


# ═══════════════════════════ AC-8: Einheiten am Namen, Trip gleich ═══════════


def _trip_ausblick(punkte: list, auswahl: list[str], lang: str = "de", *, einfach=(),
                   ampel: dict | None = None) -> tuple[str, dict[str, list[str]]]:
    """(Ausblick-Nachricht des Trip-Telegrams, Zellen seiner HTML-Mail-Tabelle) aus dem
    echten Trip-Zeilenbau (``context="route"``)."""
    from app.ampel import resolve_ampel
    from i18n.format import fmt_weekday
    from output.renderers.email.outlook import build_outlook_row, render_outlook_table
    from services.weather_metrics import summarize_points
    from tests.helpers.telegram_briefing_fixture import build_texts
    from zoneinfo import ZoneInfo

    aufgeloest = resolve_ampel({"display_config": {"ampel": ampel} if ampel else {}})
    rows = []
    for d in range(3):
        tag = H.ZIELTAG + timedelta(days=d + 1)
        am_tag = punkte[8 * d:8 * d + 8]
        rows.append({**build_outlook_row(
            summarize_points(am_tag), am_tag, fmt_weekday(tag, lang), ZoneInfo("Europe/Vienna"),
            metrics=auswahl, outlook_metric_formats={m: True for m in einfach} or None,
            lang=lang, context="route", ampel=aufgeloest), "date": tag, "name": f"E{d}"})
    titel = TITEL_AUSBLICK[lang][3:-4]
    texte = [b for b in build_texts(lang=lang, multi_day_trend=rows, outlook_metrics=auswahl)
             if H.klartext(b).startswith(titel)]
    assert len(texte) == 1, f"Vorbedingung: genau eine Ausblick-Nachricht im Trip: {texte}"
    mail = render_outlook_table(rows, show_acc=False, metrics=auswahl, lang=lang, ampel=aufgeloest)
    return texte[0], H.mail_ausblick(mail, auswahl, lang)[0]


@pytest.mark.parametrize("lang,namen", [
    ("de", ["Temperatur °", "Schnee cm", "Neuschnee cm", "0°-Grenze m", "SF-Grenze m",
            "Druck hPa", "Wind km/h"]),
    ("en", ["Temp °", "Snow cm", "New snow cm", "0° level m", "Snow line m", "Press hPa",
            "Wind km/h"])])
def test_ac8_einheiten_am_zeilennamen_orte_und_trip_gleich(lang, namen):
    """AC-8: die bisher fehlenden Größen stehen als Tabellenzeilen mit Einheit am Namen und
    reinen Zahlen in den Zellen, bei Orten und im Trip dieselbe Tabelle."""
    auswahl = ["temperature", "snow_depth", "fresh_snow", "freezing_level", "snowfall_limit",
               "pressure", "wind"]
    punkte = H.ausblick(je=lambda d, h: {"snow_depth_cm": 40.0 + d, "pressure_msl_hpa": 990.0 + d,
                                        "freezing_level_m": 900 + 100 * d})
    roh, result = H.abo(_zeilen(auswahl)), H.ergebnis(H.ort(outlook=punkte))
    soll = H.soll_ausblick(
        H.mail_ausblick(H.mail_html(roh, result=result, lang=lang), auswahl, lang)[0], lang)
    assert [n for n, _w in soll] == namen
    assert all(re.fullmatch(r"-?\d+(/-?\d+)?", w) for _n, ws in soll for w in ws), soll
    msg = H.telegram(roh, result=result, lang=lang)[1]
    assert H.ist_ausblick(msg, soll, lang) == soll, f"AC-8 ({lang}) Orte, soll {soll}:\n{msg}"
    trip, _mail = _trip_ausblick(punkte, auswahl, lang)
    assert H.ausblicktabellen(trip, lang) == H.ausblicktabellen(msg, lang), (
        f"AC-8 ({lang}): Trip und Orte verschieden:\n{trip}\n\n{msg}")


def test_ac8_trip_ausblick_einfach_mit_ampelpunkten_der_trip_mail():
    """AC-3/AC-8 (Trip): auf Einfach zeigt auch der Trip-Ausblick mit Auswahl die Punkte
    seiner HTML-Mail, an ihrem Platz und ohne Einheit im Namen."""
    auswahl = ["temperature", "wind", "wind_direction", "gust"]
    punkte = _windig().locations[0].outlook_hourly_data
    trip, mail = _trip_ausblick(punkte, auswahl, einfach=("wind", "gust"), ampel=AMPEL_ENG)
    soll = H.soll_ausblick(mail)
    assert _punkte(w for _n, ws in soll for w in ws) == set(H.PUNKTE), f"Vorbedingung: {soll}"
    assert H.ist_ausblick(trip, soll) == soll, f"AC-3 (Trip): soll {soll}:\n{trip}"


# ═══════════════════════════ AC-9: Warnzeit ══════════════════════════════════

WIEN = timezone(timedelta(hours=1))


def _warnung(von: tuple, bis: tuple):
    """Gewitterwarnung; ``von``/``bis`` = (Tag, Stunde, Minute) im Dezember 2026, MEZ."""
    from services.official_alerts.models import OfficialAlert

    return OfficialAlert(
        source="geosphere", hazard="thunderstorm", level=3, label="Gewitter", region_label="Osttirol",
        valid_from=datetime(2026, 12, von[0], von[1], von[2], tzinfo=WIEN),
        valid_to=datetime(2026, 12, bis[0], bis[1], bis[2], tzinfo=WIEN))


WARNZEITEN = {
    # Fall: (Warnung, Telegram DE, Telegram EN, Mail DE)
    "mehrtaegig": (((13, 10, 0), (15, 12, 0)), "So 13.12. 10:00 – Di 15.12. 12:00",
                   "Sun 13 Dec 10:00 – Tue 15 Dec 12:00", "So 13.12. · 10:00 – Di 15.12. 12:00"),
    "eintaegig": (((15, 10, 0), (15, 18, 0)), "Di 15.12. · 10:00–18:00",
                  "Tue 15 Dec · 10:00–18:00", "Di 15.12. · 10:00–18:00"),
    "ganztaegig": (((15, 0, 0), (15, 23, 59)), "Di 15.12. · ganztägig",
                   "Tue 15 Dec · all day", "Di 15.12. · ganztägig"),
}


def _warn_telegramme(warnung, lang: str) -> dict[str, str]:
    """Dieselbe Warnung in den drei Telegram-Nachrichten (Orte, Trip, Einzelwarnung)."""
    from app.ampel import resolve_ampel
    from output.renderers.alert.official_alerts import (
        build_official_alert_notices, render_official_alert_telegram,
    )
    from output.renderers.narrow import render_telegram_bubbles_mit_ampel
    from tests.helpers.telegram_briefing_fixture import _display_config, _rows, _segment

    dc = _display_config()
    trip = render_telegram_bubbles_mit_ampel(
        segments=[_segment(1, (0.0, 8.4), (7, 12), [warnung])], seg_tables=[_rows(range(7, 13))],
        dc=dc, ampel=resolve_ampel(dc), report_type="morning", tz=WIEN, trip_name="GR20", lang=lang)
    return {
        "Orte": H.telegram(H.abo(["wind"]), lang=lang,
                           result=H.ergebnis(H.ort(official_alerts=[warnung])))[1],
        "Trip": "\n\n".join(b.text for b in trip),
        "Einzelwarnung": render_official_alert_telegram(
            build_official_alert_notices(None, [(warnung, [])], lang=lang), prefix="Testregion",
            source_label="GeoSphere", tz=WIEN, lang=lang),
    }


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", WARNZEITEN)
def test_ac9_warnzeit_in_allen_telegram_nachrichten(fall, lang):
    """AC-9: über mehrere Tage ohne Punkt zwischen Datum und Uhrzeit, in Orte-, Trip- und
    Einzelwarnungs-Telegram; eintägig und ganztägig unverändert (Wächter)."""
    (von, bis), de, en, _mail = WARNZEITEN[fall]
    soll = de if lang == "de" else en
    for name, text in _warn_telegramme(_warnung(von, bis), lang).items():
        assert soll in H.klartext(text), f"AC-9 ({name}, {lang}): {soll!r} fehlt:\n{text}"


@pytest.mark.parametrize("fall", WARNZEITEN)
def test_ac9_mail_schreibt_die_zeit_wie_bisher(fall):
    """AC-9 (Wächter): Orte-Mail (HTML) und eigenständige Warn-Mail (Text) behalten ihre
    Form der Warnzeit."""
    from output.renderers.alert.official_alerts import (
        build_official_alert_notices, render_official_alert_mail_plain,
    )

    (von, bis), _de, _en, soll = WARNZEITEN[fall]
    warnung = _warnung(von, bis)
    einzel = render_official_alert_mail_plain(
        build_official_alert_notices(None, [(warnung, [])]), source_label="GeoSphere",
        stand_at="08:00", tz=WIEN)
    assert soll in einzel, f"AC-9: Warn-Mail ohne {soll!r}:\n{einzel}"
    orte = H.klartext(H.mail_html(H.abo(["wind"]),
                                  result=H.ergebnis(H.ort(official_alerts=[warnung]))))
    assert soll in orte, f"AC-9: Orte-Mail ohne {soll!r}"


# ═══════════════════════════ AC-10: Auffälliges immer sichtbar ═══════════════

#: 17 Wertzeilen in Abo-Folge: Platz 8 Neuschnee, 10 Böen, 11 Niederschlag, 12 Regenwahrsch.
SIEBZEHN_WERTE = [
    ("wind_direction", "avg"), ("humidity", "avg"), ("dewpoint", "avg"), ("pressure", "avg"),
    ("cloud_low", "avg"), ("cloud_mid", "avg"), ("cloud_high", "avg"), ("fresh_snow", "sum"),
    ("wind", "max"), ("gust", "max"), ("precipitation", "sum"), ("rain_probability", "max"),
    ("precip_type", "max"), ("snowfall_limit", "min"), ("freezing_level", "min"),
    ("temperature", "max"), ("temperature", "min"),
]
RUHIG = dict(gust_max=20.0, precip_sum_mm=0.2, pop_max_pct=10, wind_max=10.0, snow_new_cm=0.5,
             temp_max=8.0, temp_min=3.0)


def _werte_abo(paare):
    mids = list(dict.fromkeys(m for m, _a in paare))
    return H.abo([H.zeile(m, hourly=False, outlook=False) for m in mids], aktiv=paare)


def _wertzeilen(nachricht: str, roh: dict, loc) -> tuple[list[str], list[str], list[str]]:
    """(Soll "Label Wert" in Abo-Folge, sichtbare Wertzeilen, Zeilen im Block)."""
    soll = erwartete_zellen(loc, roh)
    return soll, H.sichtbare_zeilen(nachricht)[1:], H.block_zeilen(nachricht)


def _ist_zeile(zeile: str, soll: str, punkt: str = "") -> bool:
    return zeile.endswith(" " + soll) and zeile.startswith(punkt) and (
        bool(punkt) or zeile[0] not in "🟡🟠🔴")


def test_ac10_gelb_und_rot_ab_platz_acht_sofort_sichtbar():
    """AC-10: Platz 8 unauffällig, Platz 10 gelb, Platz 12 rot: sichtbar sind die ersten
    sieben plus Platz 10 und 12 in Abo-Folge, der Rest steht im Block, nichts doppelt."""
    roh = _werte_abo(SIEBZEHN_WERTE)
    loc = H.ort(**{**RUHIG, "gust_max": 35.0, "pop_max_pct": 90})
    soll, sichtbar, block = _wertzeilen(H.telegram(roh, result=H.ergebnis(loc))[1], roh, loc)
    assert len(soll) == 17, f"Vorbedingung: 17 Werte erwartet: {soll}"
    vorn = soll[:7] + [soll[9], soll[11]]
    assert len(sichtbar) == 9, f"AC-10: neun sichtbare Werte erwartet {vorn}, waren {sichtbar}"
    for i, (z, s) in enumerate(zip(sichtbar, vorn)):
        assert _ist_zeile(z, s, {7: "🟡", 8: "🔴"}.get(i, "")), f"AC-10: {z!r} statt {s!r}: {sichtbar}"
    rest = [s for i, s in enumerate(soll) if i >= 7 and i not in (9, 11)]
    assert block[0] == "Weitere Werte" and len(block) == 1 + len(rest), f"AC-10: Block {block}"
    assert all(_ist_zeile(z, s) for z, s in zip(block[1:], rest)), f"AC-10: Block {block}, soll {rest}"


def test_ac10_orange_zaehlt_und_ohne_rest_entfaellt_die_ueberschrift():
    """AC-10: sind alle weiteren Werte auffällig (gelb, orange, rot), stehen alle sichtbar
    und "Weitere Werte" samt Block entfällt."""
    paare = SIEBZEHN_WERTE[:7] + SIEBZEHN_WERTE[9:12]
    roh = _werte_abo(paare)
    loc = H.ort(**{**RUHIG, "gust_max": 35.0, "precip_sum_mm": 6.0, "pop_max_pct": 90})
    msg = H.telegram(roh, result=H.ergebnis(loc))[1]
    soll, sichtbar, block = _wertzeilen(msg, roh, loc)
    assert len(soll) == 10, f"Vorbedingung: zehn Werte erwartet: {soll}"
    assert len(sichtbar) == 10 and all(
        _ist_zeile(z, s, {7: "🟡", 8: "🟠", 9: "🔴"}.get(i, ""))
        for i, (z, s) in enumerate(zip(sichtbar, soll))), f"AC-10: {sichtbar}, soll {soll}"
    assert block == [] and "<blockquote" not in msg, f"AC-10: leerer Rest zeigt Block: {block}"


def test_ac10_ohne_auffaellige_bleiben_sieben_sichtbar():
    """AC-10 (Wächter): ohne auffällige weitere Werte genau die ersten sieben sichtbar."""
    roh, loc = _werte_abo(SIEBZEHN_WERTE), H.ort(**RUHIG)
    soll, sichtbar, block = _wertzeilen(H.telegram(roh, result=H.ergebnis(loc))[1], roh, loc)
    assert len(sichtbar) == 7 and all(map(_ist_zeile, sichtbar, soll[:7])), sichtbar
    assert block[0] == "Weitere Werte" and len(block) == 11, block
    assert all(map(_ist_zeile, block[1:], soll[7:])), block


# ═══════════════════════════ AC-11: überlange Ort-Nachricht ══════════════════

FORTSETZUNG = {"de": "(Fortsetzung)", "en": "(continued)"}


def _utf16(text: str) -> int:
    """Länge, wie Telegram sie zählt (UTF-16-Einheiten, Emoji = 2)."""
    return len(text.encode("utf-16-le")) // 2


@pytest.mark.parametrize("lang,einfach", [("de", False), ("de", True), ("en", False)],
                         ids=["de_roh", "de_einfach", "en_roh"])
def test_ac11_ueberlange_nachricht_wird_fortgesetzt_und_verliert_nichts(lang, einfach):
    """AC-11: alle Größen, 24 Stunden, Warnungen, Ersatzmodell: Fortsetzungen mit Kopf,
    jede Nachricht höchstens 4096 Zeichen und gültiges HTML, zusammen jeder Wert."""
    from output.renderers.fallback_notice import build_fallback_lines
    from output.renderers.alert.official_alerts import official_alert_source_label
    from tests.tdd.test_compare_briefing_aufbau import _vertretungs_meta

    auswahl = H.ALLE_STUNDEN + ["sunshine"]
    roh = H.abo(_zeilen(auswahl, einfach))
    # Regen % und Regen mm beide als Punkt hießen im Ausblick beide "Regen".
    for z in roh["display_config"]["placements"]["rows"]:
        if z["metric_id"] == "rain_probability":
            z["formats"]["outlook"] = "raw"
    warnungen = [_warnung((13 + i, 10, 0), (15 + i, 12, 0)) for i in range(3)]
    ortsname = "Oberes Kälbertal <Süd> & Umgebung"
    loc = H.ort(ortsname, 0, forecast_meta=_vertretungs_meta(), official_alerts=warnungen,
                hourly=H.stunden(0, 23, je=lambda h: _gewitter(hagel=h % 2 == 0)))
    result = H.ergebnis(loc, H.ort("Waldhof", 1, hourly=H.stunden(8, 9)))
    tg = H.telegram(roh, result=result, lang=lang)
    koepfe = [H.klartext(n).split("\n")[0] for n in tg[1:]]
    waldhof = koepfe.index("📍 Waldhof")
    eigene = tg[1:1 + waldhof]
    assert len(eigene) >= 2, f"AC-11: Fortsetzung erwartet, Nachrichten: {koepfe}"
    assert koepfe == [f"📍 {ortsname}"] + [f"📍 {ortsname} {FORTSETZUNG[lang]}"] * (
        len(eigene) - 1) + ["📍 Waldhof"], f"AC-11: Köpfe falsch: {koepfe}"
    fortsetzung = {"de": "<b>📍 Oberes Kälbertal &lt;Süd&gt; &amp; Umgebung (Fortsetzung)</b>",
                   "en": "<b>📍 Oberes Kälbertal &lt;Süd&gt; &amp; Umgebung (continued)</b>"}[lang]
    assert {n.split("\n")[0] for n in eigene[1:]} == {fortsetzung}, f"AC-11: Kopfzeile: {eigene[1:]}"
    for n in tg:
        assert len(n) <= 4096 and _utf16(H.klartext(n)) <= 4096, f"AC-11: {len(n)} Zeichen"
        assert html_fehler(n) == [], f"AC-11: ungültiges HTML {html_fehler(n)}:\n{n}"
        assert n.count("<blockquote") <= 1, f"AC-11: mehrere Blöcke in einer Nachricht:\n{n}"

    mail = H.mail_html(roh, result=result, lang=lang)
    _pruefe_stundentabellen(eigene, H.mail_stunden(mail, auswahl[:-1], lang)[0], auswahl, lang)
    blick = H.mail_ausblick(mail, auswahl, lang)[0]
    if einfach:
        blick.pop("sunshine")  # Wort, steht unter der Tabelle (B3)
    soll = H.soll_ausblick(blick, lang)
    assert len(soll) == len({n for n, _w in soll}), f"Vorbedingung: Namen eindeutig: {soll}"
    assert H.ist_ausblick(eigene, soll, lang) == soll, "AC-11: Ausblick unvollständig"
    mit_titel = [n for n in eigene if TITEL_AUSBLICK[lang] in n]
    assert len(mit_titel) == 1 and H.ausblicktabellen(mit_titel[0], lang), (
        "AC-11: Überschrift und Tabelle des Ausblicks getrennt")

    alles = "\n".join(H.klartext(n) for n in eigene)
    zeilen = re.sub(r" · \d{1,2}(?: Uhr|:00)$", "", alles, flags=re.M).split("\n")
    for zelle in erwartete_zellen(loc, roh, lang=lang):
        treffer = [z for z in zeilen if z.endswith(" " + zelle)]
        assert len(treffer) == 1, f"AC-11: Wert {zelle!r} {len(treffer)}-mal:\n{alles}"
    for w in warnungen:
        assert f"{w.valid_from:%d}" in alles and f"{w.valid_to:%d}" in alles
    assert alles.count(official_alert_source_label("geosphere", lang=lang)) >= 1
    for z in build_fallback_lines(loc.forecast_meta, lang=lang):
        assert alles.count(z) == 1, f"AC-11: Hinweis {z!r} fehlt oder doppelt"


# ═══════════════════════════ AC-12: Unverändertes (Wächter) ══════════════════


@pytest.mark.parametrize("stil", ["langform", "kurzform"])
def test_ac12_waechter_orte_mail_sms_kurzform_golden(golden_umgebung, stil):  # noqa: F811
    """AC-12 (Wächter): Betreff, Mail, SMS und Telegram-Kurzform der Orte byte-gleich zu
    den bestehenden Goldens."""
    a = golden_umgebung
    roh = a._preset_ablegen(a.NUTZER_A, "cp-aufbau-golden", ["loc-ibk", "loc-bz"],
                            telegram_style="kurzform" if stil == "kurzform" else None)
    ist = a._versand(a.NUTZER_A, roh)
    for kanal in ("subject", "email_html", "email_text", "sms") + (
            ("telegram",) if stil == "kurzform" else ()):
        soll = a._golden_pfad(stil, kanal).read_text(encoding="utf-8")
        assert a._ohne_uhr(ist[kanal]) == soll, f"AC-12: {kanal} ({stil}) verändert"


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac12_waechter_trip_goldens(lang):
    """AC-12 (Wächter): Trip-Telegram mit festem Ausblick und Stundentabellen je Segment
    sowie Trip-Mail, SMS, Premium-SMS und Kurzform byte-gleich zu den Goldens."""
    from tests.helpers.telegram_briefing_fixture import build_texts, golden_path, join_bubbles
    from tests.tdd._3712_trip_fixture import kanaele, referenz

    assert join_bubbles(build_texts(lang=lang)) == golden_path(lang).read_text(encoding="utf-8")
    alt, neu = referenz()["kanaele"][lang], kanaele(lang)
    for kanal in ("sms", "premium_sms", "telegram_kurzform", "email_plain", "email_html"):
        assert neu[kanal] == alt[kanal], f"AC-12: {kanal} ({lang}) verändert"


# ═══════════════════════════ AC-13: zwei Nutzer, Vorschau = Versand ══════════

NUTZER = {
    # Nutzer: (Ort, Auswahl, Ampel, Versatz der Temperaturen)
    "nachpruefung-3869-a": (("loc-3869-a", "Sonnalpe", 47.27, 11.39),
                            ["wind", "temperature", "uv_index"], AMPEL_ENG, 20),
    "nachpruefung-3869-b": (("loc-3869-b", "Frostkar", 46.50, 11.35),
                            ["humidity", "wind", "dewpoint"], AMPEL_WEIT, -20),
}


@pytest.fixture
def zwei_nutzer(tmp_path, monkeypatch):
    """Zwei Nutzer mit getrennten Datenverzeichnissen. Einzige Naht ist der Wetterlauf
    (echte Subklasse): beide haben denselben Wind, nur die eigene Ampel trennt die Punkte."""
    import dataclasses

    import services.comparison_engine as ce_mod
    import services.scheduler_dispatch_service as sds_mod
    from app.user import ComparisonResult
    from tests.tdd.test_3840_telegram_orte_lesbar import _datenroot, _nutzer_anlegen
    from tests.tdd.test_compare_briefing_aufbau import _preset_ablegen

    root = _datenroot(tmp_path, monkeypatch)
    versatz = {o[0]: v for o, _a, _m, v in NUTZER.values()}
    wind = _windig().locations[0]

    class Engine(ce_mod.ComparisonEngine):  # echte Subklasse, kein Mock
        @staticmethod
        def run(*args, **kwargs):
            orte = kwargs["locations"] if kwargs.get("locations") is not None else args[0]
            out = []
            for loc in orte:
                def mit_versatz(punkte, v=versatz[loc.id]):
                    return [dataclasses.replace(p, t2m_c=p.t2m_c + v, dewpoint_c=p.dewpoint_c + v)
                            for p in punkte]
                out.append(dataclasses.replace(
                    H.ort(), location=loc, hourly_data=mit_versatz(wind.hourly_data),
                    outlook_hourly_data=mit_versatz(wind.outlook_hourly_data)))
            return ComparisonResult(locations=out, time_window=(6, 23), target_date=H.ZIELTAG,
                                    created_at=datetime(2026, 12, 15, 5, 0))

    monkeypatch.setattr(ce_mod, "ComparisonEngine", Engine)
    monkeypatch.setattr(sds_mod, "_write_compare_alert_snapshots", lambda *a, **k: None)
    presets = {}
    for uid, (ort_, auswahl, ampel, _v) in NUTZER.items():
        _nutzer_anlegen(root, uid, [ort_])
        dc = H.abo(_zeilen(auswahl, einfach=True), ampel=ampel)["display_config"]
        presets[uid] = _preset_ablegen(uid, f"cp-{uid}", [ort_[0]], name=f"Abo {ort_[1]}",
                                       extra={"display_config": dc})
    return presets


def test_ac13_zwei_nutzer_eigene_legende_punkte_werte_vorschau_gleich_versand(zwei_nutzer):
    """AC-13: je Nutzer stammen Legende, Stundenverlauf, Punkte und Ausblick aus der eigenen
    Auswahl, Ampel und Wetterlage (Orakel: seine zugestellte Mail); Vorschau = Versand."""
    from services.compare_briefing_aufbau import compare_briefing_bauen, order_locations_by_ids
    from tests.tdd.test_compare_briefing_aufbau import _orte, _versand

    punkte = {}
    for uid, (ort_, auswahl, _ampel, _v) in NUTZER.items():
        roh = zwei_nutzer[uid]
        with freeze_time(H.JETZT):
            versand = _versand(uid, roh, target_date=H.ZIELTAG)
            vorschau = compare_briefing_bauen(
                roh, order_locations_by_ids(_orte(uid), roh["location_ids"]), H.ZIELTAG, uid)
        assert "\n\n".join(vorschau["telegram"]) == versand["telegram"], (
            f"AC-13 {uid}: Vorschau und Versand verschieden")
        mail, tg = versand["email_html"], vorschau["telegram"]
        stunden = H.mail_stunden(mail, auswahl)[0]
        _pruefe_stundentabellen(tg[1:], stunden, auswahl)
        soll = H.soll_ausblick(H.mail_ausblick(mail, auswahl)[0])
        assert H.ist_ausblick(tg[1:], soll) == soll, f"AC-13 {uid}: Ausblick falsch:\n{tg[1]}"
        kuerzel = [e.split()[0] for z in _legende(tg)[1:-1] for e in z.split(" · ")]
        assert kuerzel == [H.KUERZEL[m] for m in auswahl], f"AC-13 {uid}: Legende {kuerzel}"
        fremd = next(o[1] for u, (o, *_r) in NUTZER.items() if u != uid)
        assert fremd not in versand["telegram"] and ort_[1] in versand["telegram"]
        punkte[uid] = stunden[1]["wind"]
    a, b = punkte.values()
    assert a != b, "Vorbedingung: gleicher Wind, verschiedene Ampeln, verschiedene Punkte"
