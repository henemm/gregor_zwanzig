"""Issue #3903: ausgefallene Gewitterdaten stehen sichtbar am Wert und als Satz darunter.

Spec: docs/specs/modules/feat_3903_gewitter_ausfall_sichtbar.md (AC-1 bis AC-14)

Geprueft werden die fertigen Ausgaben der echten Renderer, je Stelle getrennt (Wert,
Stundenverlauf, Ausblick) und der Satz nach Wortlaut, Ort und Anzahl. Das Merkmal
selbst kommt in `test_merkmal_*`, AC-10 und AC-11 aus dem echten Abruf gegen lokale
HTTP-Dienste (`tests/helpers/gewitterquellen.py`).

Die Referenz zu AC-10 (`tests/fixtures/gewitter_ausfall_3903/vorher.json`) entstand mit
dem Code VOR #3903. Neuaufnahme (nur bewusst!):
``uv run python -m tests.unit.test_gewitter_ausfall_sichtbar_3903 --force``
"""
from __future__ import annotations

import hashlib
import html as _html
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
from freezegun import freeze_time

from app.models import ThunderLevel
from tests.helpers.briefing_html_sprache_fixture import sichtbarer_text
from tests.helpers.gewitterquellen import (
    AUSFALL, BERLIN, FEHLT, KEIN_AUSFALL, KORSIKA, NEW_YORK, OHNE_WERT, ascii_form, ausgaenge,
    fr_datei, gewitterdienste, journal, merkmal_von, orte_formate, trip_etappe, trip_formate,
    trip_reihe, vorhersage,
)

pytestmark = pytest.mark.timeout(60)

REPO = Path(__file__).resolve().parents[2]
REFERENZ = REPO / "tests" / "fixtures" / "gewitter_ausfall_3903" / "vorher.json"
MED, HIGH = ThunderLevel.MED, ThunderLevel.HIGH
FOLGETAGE_SATZ = {
    "de": "Gewitterdaten lückenhaft: {} ohne Daten, "
          "Einschätzung dort nur aus der Grundvorhersage",
    "en": "Thunderstorm data incomplete: {} without data, "
          "assessment there based on the general forecast only",
}
SATZANFANG = re.compile(r"Gewitterdaten|Thunderstorm data")
TRIP = ("html", "text", "kompakt", "telegram")
ORTE = ("html", "text", "kompakt", "telegram")
ALLE_TAGE = ("Fr", "Sa", "So")
BEIDE = {"Innsbruck": KEIN_AUSFALL, "Seefeld": AUSFALL}
GESUND = {"Innsbruck": KEIN_AUSFALL, "Seefeld": KEIN_AUSFALL}


# ---------------------------------------------------------------------------
# Lesen der fertigen Ausgaben
# ---------------------------------------------------------------------------

def _ganz(ausgabe) -> str:
    """Eine Ausgabe als Text, so wie der Nutzer sie liest (Telegram: alle Nachrichten)."""
    if isinstance(ausgabe, list):
        return _html.unescape(re.sub(r"<[^>]+>", "", "\n".join(ausgabe)))
    return sichtbarer_text(ausgabe) if "</" in ausgabe else ausgabe


def _zeilen(ausgabe) -> list[str]:
    return [z.strip() for z in _ganz(ausgabe).splitlines() if z.strip()]


def _tabellen(html: str) -> list[list[list[str]]]:
    """Innerste HTML-Tabellen als Zellentexte; ein Ampelpunkt steht als `●` mit Farbe."""
    def zelle(roh: str) -> str:
        roh = re.sub(r"<span[^>]*border-radius:50%;background:(#\w+)[^>]*></span>", r"●\1", roh)
        return _html.unescape(re.sub(r"<[^>]+>", "", roh)).strip()

    return [[[zelle(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", zeile, re.S)]
             for zeile in re.findall(r"<tr[^>]*>(.*?)</tr>", tabelle, re.S)]
            for tabelle in re.findall(r"<table(?:(?!<table).)*?</table>", html, re.S)]


def _spalte(tabelle: list[list[str]]) -> dict[str, str]:
    """Gewitterspalte je Zeile, Schluessel ist die erste Zelle (Stunde oder Tag)."""
    nr = tabelle[0].index("Thdr")
    return {zeile[0]: zeile[nr] for zeile in tabelle[1:]}


def _html_spalten(html: str) -> tuple[list[dict], list[dict]]:
    """(Stundentabellen, Ausblicktabellen) mit Gewitterspalte."""
    spalten = [t for t in _tabellen(html) if t and "Thdr" in t[0]]
    stunden = [_spalte(t) for t in spalten if t[0][0] in ("Zeit", "Time")]
    ausblick = [_spalte(t) for t in spalten if t[0][0] in ("Tag", "Day")]
    assert stunden and ausblick, "keine Gewitterspalte gefunden"
    return stunden, ausblick


def _ohne_zeichen(zelle: str) -> str:
    """Ausblickszelle ohne vorangestelltes Gewittersymbol (`⚡`, in der Kompakt-Mail `T`)."""
    return re.sub(r"^(?:⚡|T(?=[-?a-z]))", "", zelle)


def _ausblick_text(text: str) -> dict[str, str]:
    """`{Tag: Gewitterzelle}` aus den `Fr  Temp … Thdr …`-Zeilen (Klartext, Kompakt)."""
    funde = re.findall(
        r"^(\w{2,3})\b[^\n|]*?Thdr (.+?)(?=  |\n|$)", text, re.M)
    assert funde, "keine Ausblickzeile mit Gewitter gefunden"
    return {tag: _ohne_zeichen(zelle) for tag, zelle in funde}


def _klartext_stunden(text: str) -> list[dict]:
    """Gewitterspalte jeder Stundentabelle der Trip-Klartextmail."""
    tabellen, spalte = [], None
    for zeile in text.splitlines():
        zellen = re.split(r"\s{2,}", zeile.strip())
        if "Thdr" in zellen and zellen[0] in ("Zeit", "Time"):
            spalte = zellen.index("Thdr")
            tabellen.append({})
        elif spalte is not None and re.fullmatch(r"\d\d", zellen[0]):
            tabellen[-1][zellen[0]] = zellen[spalte]
        elif spalte is not None and not zeile.strip():
            spalte = None
    return tabellen


def _pre(nachricht: str) -> list[list[str]]:
    """Alle `<pre>`-Tabellen einer Telegram-Nachricht, Zeilen in Zellen zerlegt."""
    return [[_html.unescape(z).split() for z in block.strip().splitlines()]
            for block in re.findall(r"<pre>(.*?)</pre>", nachricht, re.S)]


def _telegram_stunden(nachricht: str) -> list[dict]:
    return [{z[0]: z[t[0].index("TH")] for z in t[1:]} for t in _pre(nachricht) if "TH" in t[0]]


def _telegram_ausblick(nachricht: str) -> dict[str, str]:
    for tabelle in _pre(nachricht):
        zeile = next((z for z in tabelle if z[0] in ("Gewitter", "Thunder")), None)
        if zeile:
            return dict(zip(tabelle[0], zeile[1:], strict=True))
    raise AssertionError("keine Gewitterzeile im Ausblick")


def _wertzeile(zeilen: list[str]) -> str:
    """Die eine Wertzeile „Gewitter …“, ohne Ampelpunkt und Symbol."""
    treffer = [z for z in zeilen if re.search(r"(?i)\b(?:kein gewitter|gewitter|no thunderstorm|"
                                              r"thunderstorm)\b", z) and not SATZANFANG.search(z)]
    assert treffer, f"keine Gewitterzeile in {zeilen!r}"
    return re.sub(r"^(?:[🟡🟠🔴⚡!]+ )*", "", treffer[0])


def _blick(telegram: list[str]) -> list[str]:
    """Zeilen unter „Auf einen Blick“ (erste Nachricht), ohne aufklappbaren Block."""
    sichtbar = re.sub(r"<blockquote expandable>.*?</blockquote>", "", telegram[0], flags=re.S)
    zeilen = _zeilen([sichtbar])
    start = next(i for i, z in enumerate(zeilen) if z in ("Auf einen Blick", "At a glance"))
    return zeilen[start + 1:]


def trip_stellen(name: str, ausgaben: dict) -> dict:
    """`wert`, `stunden` (Liste von Tabellen) und `ausblick` einer Trip-Ausgabe."""
    ausgabe = ausgaben[name]
    if name == "telegram":
        return {"wert": _wertzeile(_blick(ausgabe)),
                "stunden": [t for n in ausgabe[1:] for t in _telegram_stunden(n)],
                "ausblick": _telegram_ausblick("\n".join(ausgabe))}
    zeilen = _zeilen(ausgabe)
    start = next(i for i, z in enumerate(zeilen) if re.search("Metriken-|Metrics overview", z))
    wert = _wertzeile(zeilen[start + 1:start + 13])
    if name == "html":
        stunden, ausblick = _html_spalten(ausgabe)
        assert len(ausblick) == 1
        return {"wert": wert, "stunden": stunden, "ausblick": ausblick[0]}
    stunden = _klartext_stunden(ausgabe)
    assert bool(stunden) == (name == "text"), "Aufbau: nur die Kompakt-Mail ist ohne Stunden"
    return {"wert": wert, "stunden": stunden, "ausblick": _ausblick_text(ausgabe)}


def _ort_teil(name: str, ausgabe, ort: str) -> str | list[str]:
    """Der Teil einer Orte-Ausgabe, der nur diesem Ort gehoert (roh): Nachricht,
    Kompakt-Zeilen bzw. Stunden- und Ausblickabschnitt der Mail."""
    if name == "telegram":
        treffer = [n for n in ausgabe[1:] if n.startswith(f"<b>📍 {ort}</b>")]
        assert len(treffer) == 1
        return treffer[0]
    if name == "kompakt":
        return re.search(rf"^{ort}: .*\n(?:  .*\n)*", ausgabe, re.M).group()
    if name == "text":
        rest = ausgabe.split("\nSTUNDENVERLAUF\n" if "\nSTUNDENVERLAUF\n" in ausgabe
                             else "\nHOURLY VIEW\n")[-1]
        return re.search(rf"^{ort} \(.*?(?=\n\n)", rest, re.M | re.S).group()
    teile = re.split(r">(?:ORT|LOCATION)</span>", ausgabe)
    treffer = [t for t in teile[1:] if f">{ort}</span>" in t[:400]]
    assert len(treffer) == 1
    return treffer[0]


def _ort_wert(name: str, ausgabe, ort: str) -> str:
    """Gewitterwert dieses Orts in der Uebersicht (ohne Beschriftung)."""
    if name == "html":
        uebersicht = next(t for t in _tabellen(ausgabe) if t[0][0] in ("Metrik", "Metric"))
        zeile = next(z for z in uebersicht if z[0] in ("Gewitter", "Thunderstorm"))
        return zeile[uebersicht[0].index(ort)]
    if name == "text":
        block = re.search(rf"^{ort}\n(?:   .*\n)+", ausgabe, re.M).group()
        return re.search(r"(?:Gewitter|Thunderstorm): (.*)", block)[1]
    teil = _ort_teil(name, ausgabe, ort)
    if name == "kompakt":
        return re.search(r" TH (.*)", teil.splitlines()[0])[1]
    return re.sub(r"^(?:Gewitter|Thunderstorm) ", "", _wertzeile(_zeilen([teil])))


def orte_stellen(name: str, ausgaben: dict, ort: str) -> dict:
    """`wert`, `stunden` und `ausblick` eines Orts."""
    teil = _ort_teil(name, ausgaben[name], ort)
    aus = {"wert": _ort_wert(name, ausgaben[name], ort)}
    if name == "telegram":
        return {**aus, "stunden": _telegram_stunden(teil), "ausblick": _telegram_ausblick(teil)}
    if name == "html":
        stunden, ausblick = _html_spalten(teil)
        assert len(ausblick) == 1
        return {**aus, "stunden": stunden, "ausblick": ausblick[0]}
    if name == "text":
        stunden = [dict(re.findall(r"^   (\d\d:00) .*Thdr (.+)$", teil, re.M))]
        assert len(stunden[0]) == 9
        return {**aus, "stunden": stunden, "ausblick": _ausblick_text(teil)}
    tage = re.findall(r"(?:: |\| )(\w{2,3}) [^|\n]*?Thdr ([^|\n]+?)(?= \||\n|$)", teil)
    return {**aus, "stunden": [], "ausblick": {t: _ohne_zeichen(z) for t, z in tage}}


def _saetze(ausgabe) -> list[str]:
    """Jede Zeile, die von fehlenden Gewitterdaten spricht, in voller Laenge."""
    return [z for z in _zeilen(ausgabe) if SATZANFANG.search(z)]


def _satz(name: str, text: str, ort: str = "") -> str:
    """Erwartete Zeile je Ausgabe (Kompakt: ASCII mit `!! `, ohne Ortsnamen)."""
    if name == "kompakt":
        return "!! " + ascii_form(text)
    return f"⚠️ {ort}: {text}" if ort and name != "telegram" else f"⚠️ {text}"


def _stunden_alle(stellen: dict, soll: str) -> bool:
    return all(set(t.values()) == {soll} and len(t) >= 6 for t in stellen["stunden"])


@pytest.fixture(scope="module")
def trip_ausfall() -> dict:
    """Quelle auf allen Tagen ausgefallen, Grundvorhersage ruhig."""
    return trip_formate(AUSFALL, folge=ALLE_TAGE)


@pytest.fixture(scope="module")
def orte_ausfall() -> dict:
    return orte_formate(BEIDE)


# ---------------------------------------------------------------------------
# Merkmal: geteilte Regel und echte Anreicherung
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("wert, luecke, suffix, soll", [
    ("-", False, "", "-"), ("–", False, "", "–"), ("M@14", False, "+HL", "M@14+HL"),
    ("-", False, "+HL", "-+HL"),
    ("-", True, "", "?"), ("–", True, "", "?"), ("?", True, "", "?"),
    ("-", True, "+HL", "?+HL"), ("?", True, "+HL", "?+HL"),
    ("M@14", True, "", "M@14?"), ("M@14(H@16)", True, "+HL", "M@14(H@16)+HL?"),
    ("mittel @14", True, "", "mittel @14?"),
])
def test_geteilte_regel_mit_luecke(wert, luecke, suffix, soll):
    """AC-8 (Regel): leer wird `?` vor dem Suffix, ein Fund behaelt seinen Wert und
    bekommt `?` ganz am Ende, nie `-?` oder `??`."""
    from app.thunder_scale import mit_luecke

    assert mit_luecke(wert, luecke, suffix) == soll


def _nach_abruf(monkeypatch, ort, *, ab_h: int = 3, **dienste):
    from providers.thunder_enrichment import enrich_thunder

    reihe = vorhersage(ab_h=ab_h)
    with gewitterdienste(monkeypatch, **dienste):
        enrich_thunder(reihe, ort)
    return reihe


def _tagesmerkmal(punkte) -> bool:
    from services.weather_metrics import summarize_points

    return getattr(summarize_points(punkte), "thunder_gap", False)


@pytest.mark.parametrize("ort", [BERLIN, KORSIKA], ids=["berlin", "korsika"])
def test_merkmal_echter_ausfall_steht_an_jedem_punkt(monkeypatch, ort):
    """AC-1 bis AC-6 (Herkunft): alle Quellen tot ⇒ die echte Anreicherung setzt
    `thunder_gap` an jedem Punkt, die echte Verdichtung uebernimmt es ins Tagesmerkmal."""
    reihe = _nach_abruf(monkeypatch, ort)
    assert reihe.meta.thunder_unavailable is True
    assert [getattr(dp, "thunder_gap", False) for dp in reihe.data] == [True] * 3
    assert _tagesmerkmal(reihe.data) is True


def test_merkmal_leere_vertretung_steht_an_jedem_punkt(monkeypatch):
    """AC-1 bis AC-6 (Herkunft): Hauptquelle tot, Vertretung ohne einen Wert (der
    zweite Weg in den Ausfall)."""
    from tests.helpers.gewitterquellen import ABRUZZEN

    reihe = _nach_abruf(monkeypatch, BERLIN, eu=42.0, eu_gebiet=(ABRUZZEN,))
    assert reihe.meta.thunder_unavailable is True
    assert [getattr(dp, "thunder_gap", False) for dp in reihe.data] == [True] * 3


def test_tagesmerkmal_ein_punkt_genuegt():
    """Implementation Details: das Tagesmerkmal ist „irgendein Punkt traegt es“."""
    punkte = trip_etappe().timeseries.data
    punkte[4].thunder_gap = True
    assert _tagesmerkmal(punkte) is True
    assert not _tagesmerkmal(trip_etappe().timeseries.data)


@pytest.mark.parametrize("segmente, soll", [
    ((KEIN_AUSFALL, AUSFALL), True), ((AUSFALL, KEIN_AUSFALL), True),
    ((KEIN_AUSFALL, KEIN_AUSFALL), False)], ids=["letztes", "erstes", "keines"])
def test_tagesmerkmal_uebersteht_die_etappen_verdichtung(segmente, soll):
    """Ein Segment mit Luecke genuegt, damit die Zusammenfassung der ganzen Etappe (Quelle
    der Ausblickzeile) das Merkmal traegt, unabhaengig von der Reihenfolge."""
    from services.weather_metrics import aggregate_stage

    etappe = aggregate_stage([trip_etappe(m) for m in segmente])
    assert bool(etappe.thunder_gap) is soll


@pytest.mark.parametrize("dienste", [dict(de=0.0), dict(de=42.0), dict(eu=42.0)],
                         ids=["ruhig", "gewitter", "vertretung"])
def test_merkmal_fehlt_wenn_eine_quelle_liefert(monkeypatch, dienste):
    """AC-10 (Regressionsschutz, heute gruen): wer Werte bekommt, traegt kein Merkmal."""
    reihe = _nach_abruf(monkeypatch, BERLIN, **dienste)
    assert merkmal_von(reihe) == KEIN_AUSFALL
    assert not _tagesmerkmal(reihe.data)


# ---------------------------------------------------------------------------
# AC-1, AC-2: Orte
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("stelle", ["wert", "stunden", "ausblick"])
def test_ac1_orte_telegram_fragezeichen(orte_ausfall, stelle):
    """AC-1: `?` am Wert, in jeder Stunde und an jedem Ausblickstag."""
    stellen = orte_stellen("telegram", orte_ausfall, "Seefeld")
    if stelle == "wert":
        assert stellen["wert"] == "?"
    elif stelle == "stunden":
        assert len(stellen["stunden"]) == 1 and _stunden_alle(stellen, "?")
    else:
        assert stellen["ausblick"] == dict.fromkeys(ALLE_TAGE, "?")


def test_ac1_orte_telegram_satz_direkt_unter_den_werten(orte_ausfall):
    """AC-1: der Satz steht genau einmal, ohne Ortsnamen, zwischen der letzten Wertzeile
    und dem Stundenverlauf; kein aufklappbarer Block spricht davon."""
    nachricht = _ort_teil("telegram", orte_ausfall["telegram"], "Seefeld")
    satz = f"⚠️ {FEHLT['de']}"
    assert _saetze(orte_ausfall["telegram"]) == [satz]
    zeilen = _zeilen([nachricht])
    stelle = zeilen.index(satz)
    assert zeilen[stelle - 1].startswith("⚡ Gewitter")
    assert zeilen[stelle + 1].startswith("Stundenverlauf")
    for block in re.findall(r"<blockquote.*?</blockquote>", nachricht, re.S):
        assert "Gewitterdaten" not in block


@pytest.mark.parametrize("name, stelle", [
    ("html", "wert"), ("html", "stunden"), ("html", "ausblick"),
    ("text", "wert"), ("text", "stunden"), ("text", "ausblick"),
    ("kompakt", "wert"), ("kompakt", "ausblick")])
def test_ac2_orte_mail_fragezeichen(orte_ausfall, name, stelle):
    """AC-2: `?` an jeder Stelle jeder Mailform. Im HTML schliesst `?` als GANZE Zelle
    den gruenen Punkt der Uebersicht aus (er laese sich als `●` mit Farbe)."""
    stellen = orte_stellen(name, orte_ausfall, "Seefeld")
    if stelle == "stunden":
        assert stellen["stunden"] and _stunden_alle(stellen, "?")
    else:
        assert stellen[stelle] == ("?" if stelle == "wert" else dict.fromkeys(ALLE_TAGE, "?"))


@pytest.mark.parametrize("name", ["html", "text"])
def test_ac2_orte_mail_satz_unter_der_uebersicht(orte_ausfall, name):
    """AC-2: genau einmal, mit Ortsname, nach der Uebersicht und vor dem Stundenverlauf."""
    satz = _satz(name, FEHLT["de"], "Seefeld")
    assert _saetze(orte_ausfall[name]) == [satz]
    zeilen = _zeilen(orte_ausfall[name])
    beginn = zeilen.index("STUNDEN" if name == "html" else "STUNDENVERLAUF")
    assert zeilen[beginn - 1] == satz


def test_ac2_orte_kompakt_satz_unter_der_wertezeile(orte_ausfall):
    """AC-2: eingerueckte `!! `-Zeile ohne Ortsnamen zwischen Werte- und Ausblickzeile,
    reines ASCII, unter 2048 Byte."""
    text = orte_ausfall["kompakt"]
    zeilen = _ort_teil("kompakt", text, "Seefeld").splitlines()
    assert zeilen[1] == "  " + _satz("kompakt", FEHLT["de"])
    assert zeilen[2].startswith("  3-Tages-Ausblick: ") and len(zeilen) == 3
    assert len(_saetze(text)) == 1
    assert text.isascii() and len(text.encode()) < 2048


def test_ac2_orte_kompakt_kuerzung_laesst_keinen_satz_ohne_ort():
    """AC-2: bei vielen Orten kuerzt die Kompakt-Mail nur ganze Ortsbloecke; je
    gezeigtem Ort genau ein Satz, weiter unter 2048 Byte."""
    text = orte_formate({f"Ort{n:02d}": AUSFALL for n in range(20)})["kompakt"]
    gezeigt = re.findall(r"^Ort\d\d: ", text, re.M)
    assert 0 < len(gezeigt) < 20, "Aufbau: es wurde nicht gekuerzt"
    assert len(_saetze(text)) == len(gezeigt)
    assert len(text.encode()) < 2048


# ---------------------------------------------------------------------------
# AC-3 bis AC-6: Trip, berichtete Etappe
# ---------------------------------------------------------------------------

# `html` = AC-3, `text` = AC-4, `kompakt` = AC-5, `telegram` = AC-6

@pytest.mark.parametrize("name", TRIP)
def test_ac3_bis_ac6_trip_wert(trip_ausfall, name):
    """AC-3 bis AC-6: der Tageswert zeigt `Gewitter ?` statt „kein Gewitter“."""
    assert trip_stellen(name, trip_ausfall)["wert"] == "Gewitter ?"


@pytest.mark.parametrize("name", ["html", "text", "telegram"])
def test_ac3_ac4_ac6_trip_stundenverlauf(trip_ausfall, name):
    """AC-3, AC-4, AC-6: jede Stunde zeigt `?`, in der Mail auch die Nacht am Ziel
    (die Kompakt-Mail hat keinen Stundenverlauf)."""
    stellen = trip_stellen(name, trip_ausfall)
    # HTML fuehrt Etappe und Nacht je einmal fuer Desktop und Handy.
    assert len(stellen["stunden"]) == {"html": 4, "text": 2, "telegram": 1}[name]
    assert _stunden_alle(stellen, "?"), stellen["stunden"]


@pytest.mark.parametrize("name", TRIP)
def test_ac3_bis_ac6_trip_ausblick(trip_ausfall, name):
    """AC-3 bis AC-6: alle drei Ausblickstage zeigen `?`."""
    assert trip_stellen(name, trip_ausfall)["ausblick"] == dict.fromkeys(ALLE_TAGE, "?")


def _zeile_nach_den_werten(name: str, ausgabe) -> str:
    """Erste Zeile nach der letzten Wertzeile (in der Fixture die Sonnenstunden)."""
    if name == "telegram":
        zeilen = _blick(ausgabe)
    else:
        zeilen = _zeilen(ausgabe)
        zeilen = zeilen[next(i for i, z in enumerate(zeilen) if "Metriken-" in z):]
    letzte = next(i for i, z in enumerate(zeilen) if "Sonne" in z)
    return next(iter(zeilen[letzte + 1:]), "")


@pytest.mark.parametrize("name", TRIP)
def test_ac3_bis_ac6_trip_satz_direkt_unter_den_werten(trip_ausfall, name):
    """AC-3 bis AC-6: genau einmal in der ganzen Ausgabe und direkt unter der letzten
    Wertzeile, also weder im Mailfuss noch im Block „Hinweise zu den Daten“."""
    satz = _satz(name, FEHLT["de"])
    assert _saetze(trip_ausfall[name]) == [satz]
    assert _zeile_nach_den_werten(name, trip_ausfall[name]) == satz


def _fussblock(telegram: list[str]) -> str:
    """Aufklappbarer Block der ersten Trip-Nachricht; darin die Tages-Fusszeile."""
    return re.search(r"<blockquote expandable>.*?</blockquote>", telegram[0], re.S).group()


def _fuss_gewitter(telegram: list[str]) -> str:
    """Gewitterteil der Tages-Fusszeile, ohne Symbol."""
    return re.search(r"⚡ ([^·<\n]+?)(?= ·|<|\n|$)", _fussblock(telegram))[1]


def test_ac6_trip_telegram_fusszeile_behauptet_kein_gewitterfrei(trip_ausfall):
    """AC-6: auch die Tages-Fusszeile im aufklappbaren Block zeigt `⚡ ?` statt `⚡ kein`."""
    block = _fussblock(trip_ausfall["telegram"])
    assert "⚡ ?" in block and "⚡ kein" not in block


def test_ac8_trip_telegram_fusszeile_mit_fund_traegt_das_zeichen():
    """AC-8 an der Fusszeile: der gefundene Wert steht dort wie ohne Ausfall, plus `?`."""
    mit = _fuss_gewitter(trip_formate(AUSFALL, gewitter={11: MED})["telegram"])
    ohne = _fuss_gewitter(trip_formate(gewitter={11: MED})["telegram"])
    assert (mit, ohne) == ("mittel?", "mittel")


@pytest.fixture(scope="module")
def trip_nur_nacht() -> dict:
    """Nur die Reihe der Nacht am Ziel ist ausgefallen, die Etappe selbst gesund."""
    return trip_formate(KEIN_AUSFALL, nacht=AUSFALL)


@pytest.mark.parametrize("name", TRIP)
def test_ac3_bis_ac6_ausfall_nur_in_der_nacht(trip_nur_nacht, name):
    """Das Tagesfenster reicht nach der Ankunft in die Nachtreihe: fehlen nur deren Daten,
    zeigt der Tageswert `?` und der Satz steht genau einmal unter den Werten. In den
    Mailtabellen tragen die Nachtstunden `?`, die Stunden der Etappe und der Ausblick
    bleiben wie ohne Ausfall."""
    stellen = trip_stellen(name, trip_nur_nacht)
    bestand = trip_stellen(name, trip_formate())
    assert stellen["wert"] == "Gewitter ?"
    satz = _satz(name, FEHLT["de"])
    assert _saetze(trip_nur_nacht[name]) == [satz]
    assert _zeile_nach_den_werten(name, trip_nur_nacht[name]) == satz
    assert stellen["ausblick"] == bestand["ausblick"]
    nacht = [t for t in stellen["stunden"] if "22" in t]
    assert len(nacht) == {"html": 2, "text": 1, "kompakt": 0, "telegram": 0}[name]
    assert all(set(t.values()) == {"?"} for t in nacht)
    assert ([t for t in stellen["stunden"] if "22" not in t]
            == [t for t in bestand["stunden"] if "22" not in t])


def test_ac6_ausfall_nur_in_der_nacht_steht_in_der_telegram_fusszeile(trip_nur_nacht):
    """AC-6: die Fusszeile liest dasselbe Tagesfenster wie der Wert darueber."""
    assert _fuss_gewitter(trip_nur_nacht["telegram"]) == "?"


# Ankunft 19 Uhr Ortszeit, die letzte Stunde des Tagesfensters: dort treffen Etappe und
# Nacht am Ziel zusammen und werden zu EINEM Punkt. Seit #3909 (AC-11) ist er Luecke nur,
# wenn ALLE beteiligten Punkte Luecke tragen; belegt die gesunde Nacht ihn, kein `?`.
ANKUNFT_19_UHR = 18  # UTC


def _tag_und_nacht(name: str, stellen: dict) -> tuple[list, list]:
    """Stundentabellen der Etappe und der Nacht (an der 2-Uhr-Zeile erkannt), mit
    geprueften Anzahlen: HTML je Desktop und Handy, Telegram ohne Nacht, Kompakt ohne beide."""
    nacht = [t for t in stellen["stunden"] if "02" in t]
    tag = [t for t in stellen["stunden"] if "02" not in t]
    assert (len(tag), len(nacht)) == {"html": (2, 2), "text": (1, 1), "kompakt": (0, 0),
                                      "telegram": (1, 0)}[name]
    return tag, nacht


@pytest.mark.parametrize("name", TRIP)
@pytest.mark.parametrize("gewitter", [{}, {18: MED}], ids=["ruhig", "fund_bei_ankunft"])
def test_ankunft_am_fensterende_nur_nacht_ausgefallen(name, gewitter):
    """Das Tagesfenster ist ganz aus der gesunden Etappe belegt: der Tageswert bleibt wie
    ohne Ausfall, ohne `?`. Der Satz steht genau einmal, die Nachtstunden zeigen `?`."""
    kw = dict(gewitter=gewitter, ankunft_utc=ANKUNFT_19_UHR)
    ausgaben = trip_formate(KEIN_AUSFALL, nacht=AUSFALL, **kw)
    stellen, bestand = (trip_stellen(name, a) for a in (ausgaben, trip_formate(**kw)))
    assert stellen["wert"] == bestand["wert"] and "?" not in stellen["wert"]
    assert ("mittel" if gewitter else "kein") in stellen["wert"]
    if name == "telegram":
        assert _fuss_gewitter(ausgaben[name]) == ("mittel" if gewitter else "kein")
    assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"])]
    tag, nacht = _tag_und_nacht(name, stellen)
    assert all(set(t.values()) == {"?"} for t in nacht)
    assert all("?" not in t.values() for t in tag)


@pytest.mark.parametrize("name", TRIP)
def test_ankunft_am_fensterende_nur_etappe_ausgefallen(name):
    """Gegenfall: die Etappe ist ausgefallen, die Nacht gesund ⇒ Tageswert `?`, ein Satz,
    Nachtstunden ohne `?`. Die Ankunftsstunde belegt die gesunde Nacht (#3909 AC-11):
    dort kein `?`, alle anderen Etappenstunden `?`."""
    ausgaben = trip_formate(AUSFALL, nacht=KEIN_AUSFALL, ankunft_utc=ANKUNFT_19_UHR)
    stellen = trip_stellen(name, ausgaben)
    assert stellen["wert"] == "Gewitter ?"
    assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"])]
    tag, nacht = _tag_und_nacht(name, stellen)
    assert all({w for s, w in t.items() if s[:2] != "19"} == {"?"} for t in tag)
    assert all("?" not in w for t in tag for s, w in t.items() if s[:2] == "19")
    assert all("?" not in t.values() for t in nacht)


@pytest.mark.parametrize("etappe, nacht", [(KEIN_AUSFALL, AUSFALL), (AUSFALL, KEIN_AUSFALL)],
                         ids=["nur_nacht", "nur_etappe"])
def test_verschmolzene_ankunftsstunde_traegt_das_merkmal_der_etappe(etappe, nacht):
    """Dieselbe Lage am Punkt selbst: seit #3909 (AC-11) ist die verschmolzene Stunde nur
    Luecke, wenn Etappe UND Nacht ausgefallen sind; hier ist immer eine Seite gesund."""
    from output.renderers.day_window import build_day_window_points
    from tests.helpers.briefing_html_sprache_fixture import TZ

    punkte = build_day_window_points(
        [trip_etappe(etappe, ankunft_utc=ANKUNFT_19_UHR)], trip_reihe({}, nacht, nacht=True), TZ)
    ankunft = [dp for dp in punkte if dp.ts.hour == ANKUNFT_19_UHR]
    assert len(ankunft) == 1 and ankunft[0] is punkte[-1]
    assert ankunft[0].thunder_gap is (etappe.punkte and nacht.punkte)


def _pille(html: str, text: str) -> tuple[str, str, str]:
    """(Rahmen, Hintergrund, Schrift) der Pille mit genau diesem Text."""
    treffer = re.findall(r'<span style="([^"]*)">' + re.escape(text) + "</span>", html)
    assert len(treffer) == 1, f"Pille {text!r}: {len(treffer)} Treffer"
    return tuple(re.search(rf"(?:^|;){feld}([^;]*)", treffer[0])[1].strip()
                 for feld in ("border:1px solid", "background:", "color:"))


def test_ac3_pille_ohne_wert_ist_nicht_gruen(trip_ausfall):
    """Entscheidung 5 (Toenung): die Pille `Gewitter ?` traegt den neutralen Ton einer
    Groesse ohne Ampel, keine Ampelfarbe; ohne Ausfall bleibt „kein Gewitter“ gruen."""
    from output.renderers.email.helpers import pill_html

    def ton(name: str) -> tuple[str, str, str]:
        return _pille(pill_html("x", name), "x")

    gesund = trip_formate()["html"]
    ausfall = _pille(trip_ausfall["html"], "Gewitter ?")
    assert _pille(gesund, "kein Gewitter") == ton("ampel_green")
    assert ausfall == ton("neutral")
    assert ausfall not in [ton(f"ampel_{f}") for f in ("green", "yellow", "orange", "red")]


def _validator():
    pfad = REPO / ".claude" / "hooks" / "briefing_mail_validator.py"
    spec = importlib.util.spec_from_file_location("bmv3903", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", ["berichtete_etappe", "folge_etappen"])
def test_ac5_trip_kompakt_bleibt_gueltig(fall, lang):
    """AC-5: ASCII, unter 2048 Byte und vom echten Kompakt-Validator angenommen, auch mit
    dem Folge-Etappen-Satz. Rot, solange der `!! `-Satz fehlt."""
    from output.channels.email import build_mime_message

    merkmal = AUSFALL if fall == "berichtete_etappe" else KEIN_AUSFALL
    text = trip_formate(merkmal, folge=ALLE_TAGE, lang=lang)["kompakt"]
    assert text.isascii() and len(text.encode()) < 2048
    mail = build_mime_message(
        subject="Testtrip", body=text, from_addr="gregor_zwanzig@henemm.com",
        to_header="gregor-test@henemm.com", reply_to=None, html=False, plain_text_body=None,
        mail_type="trip-briefing", mail_format="compact", lang=lang)
    assert _validator()._validate_compact(mail, 2048, lang) == (True, [])
    assert [z[:3] for z in _saetze(text)] == ["!! "]


# ---------------------------------------------------------------------------
# AC-7: nur Folge-Etappen betroffen
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", TRIP)
@pytest.mark.parametrize("tage", [("Sa",), ("Fr", "Sa")], ids=["sa", "fr_sa"])
def test_ac7_nur_betroffene_folgetage(name, tage):
    """AC-7: `?` nur in den Ausblickszellen der betroffenen Tage, ein Satz mit deren
    Kuerzeln direkt unter den Werten; Wert und Stunden wie ohne Ausfall."""
    mit, ohne = trip_formate(folge=tage), trip_formate()
    stellen, bestand = trip_stellen(name, mit), trip_stellen(name, ohne)
    assert stellen["ausblick"] == {t: "?" if t in tage else bestand["ausblick"][t]
                                   for t in ALLE_TAGE}
    assert (stellen["wert"], stellen["stunden"]) == (bestand["wert"], bestand["stunden"])
    satz = _satz(name, FOLGETAGE_SATZ["de"].format(", ".join(tage)))
    assert _saetze(mit[name]) == [satz]
    assert _zeile_nach_den_werten(name, mit[name]) == satz


@pytest.mark.parametrize("name", TRIP)
def test_ac7_berichtete_etappe_hat_vorrang(name):
    """AC-7/Implementation Details: ist auch die berichtete Etappe betroffen, steht nur
    deren Satz; gesunde Folgetage bleiben ohne `?`."""
    ausgaben = trip_formate(AUSFALL, folge=("Sa",))
    bestand = trip_stellen(name, trip_formate())["ausblick"]
    assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"])]
    assert trip_stellen(name, ausgaben)["ausblick"] == {**bestand, "Sa": "?"}


# ---------------------------------------------------------------------------
# AC-8: gefundener Wert bleibt
# ---------------------------------------------------------------------------

def _wert_mit_zeichen(mit: str, ohne: str) -> bool:
    """Der Bestandswert, dahinter genau ein `?`."""
    return mit == ohne + "?" and not ohne.endswith(("-", "–", "?"))


@pytest.mark.parametrize("name", TRIP)
def test_ac8_trip_gefundener_wert_bleibt(name):
    """AC-8: Gewitter um 12 Uhr Ortszeit und am Samstag um 14 Uhr, Quelle ausgefallen:
    derselbe Wert wie ohne Ausfall plus `?`; leere Stunden und Tage zeigen `?`."""
    kw = dict(gewitter={11: MED}, folge_gewitter={"Sa": ((14, 2.0),)})
    ausgaben = trip_formate(AUSFALL, folge=ALLE_TAGE, **kw)
    mit, ohne = trip_stellen(name, ausgaben), trip_stellen(name, trip_formate(**kw))
    assert "mittel" in ohne["wert"] and _wert_mit_zeichen(mit["wert"], ohne["wert"])
    assert "mittel" in ohne["ausblick"]["Sa"]
    assert _wert_mit_zeichen(mit["ausblick"]["Sa"], ohne["ausblick"]["Sa"])
    assert (mit["ausblick"]["Fr"], mit["ausblick"]["So"]) == ("?", "?")
    etappen = [t for t in zip(mit["stunden"], ohne["stunden"], strict=True) if "12" in t[0]]
    assert bool(etappen) == (name != "kompakt")
    for tabelle, bestand in etappen:
        assert _wert_mit_zeichen(tabelle.pop("12"), bestand.pop("12"))
        assert set(tabelle.values()) == {"?"}
    assert not re.search(r"[-–?]\?", _ganz(ausgaben[name]))


@pytest.mark.parametrize("name", ORTE)
def test_ac8_orte_gefundener_wert_bleibt(name):
    """AC-8: dasselbe im Orte-Bericht (13 Uhr Ortszeit am Berichtstag und im Ausblick)."""
    fund = {"Seefeld": {12: MED}}
    ausgaben = orte_formate(BEIDE, gewitter=fund)
    mit = orte_stellen(name, ausgaben, "Seefeld")
    ohne = orte_stellen(name, orte_formate(GESUND, gewitter=fund), "Seefeld")
    assert _wert_mit_zeichen(mit["wert"], ohne["wert"])
    for tag in ALLE_TAGE:
        assert _wert_mit_zeichen(mit["ausblick"][tag], ohne["ausblick"][tag]), tag
    for tabelle, bestand in zip(mit["stunden"], ohne["stunden"], strict=True):
        stunde = next(s for s in tabelle if s.startswith("13"))
        assert _wert_mit_zeichen(tabelle.pop(stunde), bestand.pop(stunde))
        assert set(tabelle.values()) == {"?"}
    assert not re.search(r"[-–?]\?", _ganz(ausgaben[name]))


# ---------------------------------------------------------------------------
# Kein Gewitterwert (`None`) statt „kein Gewitter“ (`NONE`)
# ---------------------------------------------------------------------------

def test_totalausfall_hinterlaesst_stunden_ohne_gewitterwert(monkeypatch, tmp_path):
    """Herkunft des Zustands: Open-Meteo tot, Grundvorhersage von Météo-France, alle
    Gewitterquellen tot ⇒ jede Stunde ohne Gewitterwert UND markiert."""
    from tests.tdd.test_dwd_direct_fallback import _total_outage_seam

    with freeze_time("2026-12-16T13:20:00+00:00", tick=True), \
            gewitterdienste(monkeypatch) as dienste, \
            _total_outage_seam(monkeypatch, tmp_path) as (anbieter, _om, _diag):
        dienste.fr.grund = fr_datei(5.0)
        reihe = anbieter.fetch_forecast(KORSIKA, enrich_ensemble=False, enrich_snow=False)
    assert {dp.thunder_level for dp in reihe.data} == {None}
    assert merkmal_von(reihe) == AUSFALL


@pytest.mark.parametrize("name", ORTE)
def test_orte_ausfall_ohne_gewitterwert(name):
    """AC-1/AC-2 bei `None`: `?` am Wert, in jeder Stunde und im Ausblick; in Telegram
    bleibt die Spalte `TH` stehen. Satz genau einmal."""
    ausgaben = orte_formate(BEIDE, gewitter={"Seefeld": OHNE_WERT})
    stellen = orte_stellen(name, ausgaben, "Seefeld")
    assert stellen["wert"] == "?"
    assert len(stellen["stunden"]) == (0 if name == "kompakt" else 1)
    assert _stunden_alle(stellen, "?")
    assert stellen["ausblick"] == dict.fromkeys(ALLE_TAGE, "?")
    assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"], "Seefeld")]


@pytest.mark.parametrize("name", ORTE)
def test_orte_ohne_gewitterwert_und_ohne_ausfall(name):
    """AC-10 bei `None`: ausserhalb des Gitters fehlt der Wert ohne Ausfall ⇒ kein `?`,
    kein Satz; in Telegram entfallen Wertzeile und Spalte `TH` wie bisher."""
    ausgaben = orte_formate(GESUND, gewitter={"Seefeld": OHNE_WERT})
    assert _saetze(ausgaben[name]) == []
    if name == "telegram":
        teil = _ort_teil(name, ausgaben[name], "Seefeld")
        assert "?" not in _ganz([teil]) and "⚡" not in teil
        assert _telegram_stunden(teil) == []
        assert _telegram_ausblick(teil) == dict.fromkeys(ALLE_TAGE, "–")
    else:
        assert "?" not in json.dumps(orte_stellen(name, ausgaben, "Seefeld"))


@pytest.mark.parametrize("name", TRIP)
@pytest.mark.parametrize("stelle", ["wert", "stunden", "ausblick", "satz"])
def test_trip_ausfall_ohne_gewitterwert(name, stelle):
    """AC-3 bis AC-6 bei `None`: `?` am Wert, in jeder Stunde samt Nacht und im Ausblick,
    Satz genau einmal."""
    ausgaben = trip_formate(AUSFALL, folge=ALLE_TAGE, ohne_wert=True)
    stellen = trip_stellen(name, ausgaben)
    if stelle == "wert":
        assert stellen["wert"] == "Gewitter ?"
    elif stelle == "stunden":
        assert len(stellen["stunden"]) == {"html": 4, "text": 2, "kompakt": 0,
                                           "telegram": 1}[name]
        assert _stunden_alle(stellen, "?")
    elif stelle == "ausblick":
        assert stellen["ausblick"] == dict.fromkeys(ALLE_TAGE, "?")
    else:
        assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"])]


@pytest.mark.parametrize("name", TRIP)
@pytest.mark.parametrize("form", [
    {"format_mode": "raw"}, {"format_mode": "symbol"}, {"format_mode": "simplified"},
    {"format_mode": None, "use_friendly_format": True},
    {"format_mode": None, "use_friendly_format": False},
], ids=["roh", "symbol", "vereinfacht", "altbestand_einfach", "altbestand_roh"])
def test_trip_ausfall_ohne_gewitterwert_in_jeder_anzeigeform(name, form):
    """AC-3 bis AC-6 bei `None`: keine Anzeigeform von Gewitter verschluckt das `?`."""
    ausgaben = trip_formate(AUSFALL, folge=ALLE_TAGE, ohne_wert=True, form=form)
    stellen = trip_stellen(name, ausgaben)
    assert stellen["wert"] == "Gewitter ?"
    assert bool(stellen["stunden"]) == (name != "kompakt") and _stunden_alle(stellen, "?")
    assert stellen["ausblick"] == dict.fromkeys(ALLE_TAGE, "?")


def test_trip_telegram_andere_groesse_ohne_wert_bleibt_strich():
    """Nur Gewitter bekommt das `?`: die Schneefallgrenze ohne Wert zeigt weiter `–`."""
    zeilen = _blick(trip_formate(AUSFALL, ohne_wert=True)["telegram"])
    assert [z for z in zeilen if z.endswith(("–", "?"))] == [
        "⚡ Gewitter ?", "🌨️ Schneefallgrenze –"]


@pytest.mark.parametrize("name", ORTE)
@pytest.mark.parametrize("einfach", [True, False], ids=["einfach", "roh"])
@pytest.mark.parametrize("stufen", [{}, OHNE_WERT], ids=["kein_gewitter", "kein_wert"])
def test_orte_ausfall_in_jeder_anzeigeform(name, einfach, stufen):
    """AC-1/AC-2: dasselbe bei den Orten, auch im Einfach-Zweig des Stundenverlaufs;
    Telegram nennt Gewitter dann nicht unter „ohne Wert“."""
    ausgaben = orte_formate(BEIDE, gewitter={"Seefeld": stufen}, einfach=einfach)
    stellen = orte_stellen(name, ausgaben, "Seefeld")
    assert stellen["wert"] == "?"
    assert bool(stellen["stunden"]) == (name != "kompakt") and _stunden_alle(stellen, "?")
    assert stellen["ausblick"] == dict.fromkeys(ALLE_TAGE, "?")
    assert "ohne Wert" not in _ganz(ausgaben[name])


@pytest.mark.parametrize("name", TRIP)
def test_trip_ohne_gewitterwert_und_ohne_ausfall(name):
    """AC-10 bei `None`: ohne Ausfall weder `?` noch Satz."""
    ausgaben = trip_formate(ohne_wert=True)
    assert "?" not in json.dumps(trip_stellen(name, ausgaben))
    assert _saetze(ausgaben[name]) == []


# ---------------------------------------------------------------------------
# AC-9: ein Ort betroffen, der andere gesund
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ORTE)
@pytest.mark.parametrize("folge", [("Innsbruck", "Seefeld"), ("Seefeld", "Innsbruck")],
                         ids=["gesund_zuerst", "ausfall_zuerst"])
def test_ac9_gesunder_ort_bleibt_zeichengleich(name, folge):
    """AC-9 (Regressionsschutz, heute gruen): der gesunde Ort sieht aus wie im
    Normalbetrieb, auch wenn der ausgefallene vor ihm steht."""
    mit = orte_formate({ort: BEIDE[ort] for ort in folge})[name]
    ohne = orte_formate({ort: KEIN_AUSFALL for ort in folge})[name]
    assert _ort_teil(name, mit, "Innsbruck") == _ort_teil(name, ohne, "Innsbruck")
    assert _ort_wert(name, mit, "Innsbruck") == _ort_wert(name, ohne, "Innsbruck")


@pytest.mark.parametrize("name", ORTE)
def test_ac9_nur_der_betroffene_ort_ist_gekennzeichnet(orte_ausfall, name):
    """AC-9: `?` und Satz nur bei Seefeld."""
    gesund = orte_stellen(name, orte_ausfall, "Innsbruck")
    betroffen = orte_stellen(name, orte_ausfall, "Seefeld")
    assert "?" not in json.dumps(gesund)
    assert betroffen["wert"] == "?" and set(betroffen["ausblick"].values()) == {"?"}
    assert _saetze(orte_ausfall[name]) == [_satz(name, FEHLT["de"], "Seefeld")]


# ---------------------------------------------------------------------------
# AC-10: ohne Ausfall zeichengleich
# ---------------------------------------------------------------------------

_ALLE_BEREICHE = ("werte", "stunden", "ausblick")
_FUND_TRIP = dict(gewitter={11: MED, 12: HIGH}, folge_gewitter={"Sa": ((14, 2.0), (16, 3.0))})
_FUND_ORTE = {"Seefeld": {12: MED, 13: HIGH}}


def _fall(name: str, lang: str, merkmal=KEIN_AUSFALL, folge: tuple = ()) -> dict:
    """Die sechs Referenzfaelle; `merkmal`/`folge` nur fuer die Gegenproben."""
    art, lage = name.split("_")
    if art == "trip":
        return trip_formate(merkmal, folge=folge, lang=lang, abgewaehlt=lage == "abgewaehlt",
                            **(_FUND_TRIP if lage == "gewitter" else {}))
    return orte_formate({"Innsbruck": KEIN_AUSFALL, "Seefeld": merkmal}, lang=lang,
                        gewitter=_FUND_ORTE if lage == "gewitter" else None,
                        ohne_gewitter_in=_ALLE_BEREICHE if lage == "abgewaehlt" else ())


FAELLE = [f"{art}_{lage}" for art in ("trip", "orte")
          for lage in ("ruhig", "gewitter", "abgewaehlt")]


def _abdruck(ausgaben: dict) -> dict:
    """HTML als Pruefsumme (je rund 100 KB), alles andere im Wortlaut."""
    texte = {n: "\n\n".join(a) if isinstance(a, list) else a for n, a in ausgaben.items()}
    return {n: hashlib.sha256(a.encode()).hexdigest() if n == "html" else a
            for n, a in texte.items()}


def _referenz(fall: str, lang: str) -> dict:
    return json.loads(REFERENZ.read_text(encoding="utf-8"))[f"{fall}.{lang}"]


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("fall", FAELLE)
def test_ac10_ohne_ausfall_zeichengleich(fall, lang):
    """AC-10 (Regressionsschutz, heute gruen): jede Ausgabe ist zeichengleich zur
    Aufnahme vor #3903."""
    assert _abdruck(_fall(fall, lang)) == _referenz(fall, lang)


@pytest.mark.parametrize("fall", ["trip_abgewaehlt", "orte_abgewaehlt"])
def test_ac10_abgewaehltes_gewitter_ohne_satz(fall):
    """AC-10: Ausfall bei abgewaehltem Gewitter ⇒ zeichengleich zum Bericht ohne Ausfall,
    der bisherige Satz entfaellt (heute steht er noch da)."""
    assert _abdruck(_fall(fall, "de", AUSFALL, ALLE_TAGE)) == _referenz(fall, "de")


def test_ac10_orte_gewitter_nur_im_ausblick_behaelt_den_satz():
    """AC-10, Gegenprobe („nur wenn Gewitter im Bericht gezeigt wird“): der Ausblick
    zeigt Gewitter, also gehoert der Satz dazu, obwohl Werte und Stunden ihn nicht tragen."""
    ausgaben = orte_formate(BEIDE, ohne_gewitter_in=("werte", "stunden"))
    for name in ORTE:
        assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"], "Seefeld")], name


@pytest.mark.parametrize("name", ORTE)
def test_ac10_orte_gewitter_nur_im_stundenverlauf_behaelt_den_satz(name):
    """AC-10, zweite Gegenprobe: nur der Stundenverlauf zeigt Gewitter. Die Kompakt-Mail
    hat keinen Stundenverlauf, zeigt also kein Gewitter und bekommt keinen Satz."""
    ausgabe = orte_formate(BEIDE, ohne_gewitter_in=("werte", "ausblick"))[name]
    soll = [] if name == "kompakt" else [_satz(name, FEHLT["de"], "Seefeld")]
    assert _saetze(ausgabe) == soll


# #3908: Verlaengerung bis +120 h -- "hinter der Reichweite" liegt erst jenseits davon.
@pytest.mark.parametrize("ort, ab_h", [(NEW_YORK, 3), (BERLIN, 130), (KORSIKA, 130)],
                         ids=["ausserhalb_des_gitters", "jenseits_dwd", "jenseits_fr"])
def test_ac10_kein_wert_ist_kein_ausfall(monkeypatch, ort, ab_h):
    """AC-10 (Regressionsschutz, heute gruen): ausserhalb des Gitters oder hinter der
    Reichweite liefert der echte Abruf nichts, das ist kein Ausfall (ADR-0140/0141)."""
    reihe = _nach_abruf(monkeypatch, ort, ab_h=ab_h, eu=7.0)
    assert {dp.lightning_potential_lpi_jkg for dp in reihe.data} == {None}, "Aufbau: Werte da"
    merkmal = merkmal_von(reihe)
    assert merkmal == KEIN_AUSFALL
    for fall in ("trip_ruhig", "orte_ruhig"):
        assert _abdruck(_fall(fall, "de", merkmal)) == _referenz(fall, "de")


# ---------------------------------------------------------------------------
# AC-11: Météo-France ist Hauptanbieter
# ---------------------------------------------------------------------------

@pytest.fixture
def _feste_uhr():
    """Das Lauf-Raster (3 h) von Météo-France haengt an der Uhr."""
    with freeze_time("2026-12-16T13:20:00+00:00", tick=True):
        yield


def _meteofrance_direkt(monkeypatch, *, blitz, hagel):
    """Grundvorhersage und Gewitter von `fr_direct` selbst, ohne Zwischenspeicher."""
    from providers import meteofrance
    from providers.base import get_provider
    from providers.thunder_window_cache import ThunderWindowCache

    monkeypatch.setattr(meteofrance, "get_shared_thunder_window_cache", ThunderWindowCache)
    with gewitterdienste(monkeypatch, fr=blitz) as dienste:
        dienste.fr.grund = fr_datei(5.0)
        dienste.fr.hagel = hagel
        reihe = get_provider("fr_direct").fetch_forecast(KORSIKA)
    assert len(reihe.data) == 24 and reihe.data[0].t2m_c is not None
    return reihe


def _ausfallzeilen() -> list[str]:
    return [z["path"] for z in journal()
            if z["path"].startswith("thunder") and z["outcome"] == "unavailable"]


def test_ac11_blitzdaten_ausgefallen(monkeypatch, _feste_uhr):
    """AC-11: Blitzdaten nur 404, Hagel antwortet ⇒ Merkmal an Reihe und Punkten, Journal
    `unavailable`, Bericht mit `?` und Satz."""
    reihe = _meteofrance_direkt(monkeypatch, blitz=None, hagel=fr_datei(0.0))
    assert {dp.hail_potential_mf for dp in reihe.data} == {0.0}, "Aufbau: Hagel antwortet"
    merkmal = merkmal_von(reihe)
    assert merkmal == AUSFALL
    assert _ausfallzeilen()
    ausgaben = trip_formate(merkmal)
    for name in TRIP:
        assert trip_stellen(name, ausgaben)["wert"] == "Gewitter ?", name
        assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"])], name


@pytest.mark.parametrize("hagel", [404, fr_datei(0.0)], ids=["hagel_tot", "alles_da"])
def test_ac11_nur_hagel_ausgefallen_ist_kein_ausfall(monkeypatch, _feste_uhr, hagel):
    """AC-11 (Regressionsschutz, heute gruen): Blitzdaten da ⇒ nichts markiert."""
    reihe = _meteofrance_direkt(monkeypatch, blitz=0.0, hagel=hagel)
    assert {dp.lightning_density_per_km2_3h for dp in reihe.data} == {0.0}
    assert {dp.hail_potential_mf for dp in reihe.data} == ({None} if hagel == 404 else {0.0})
    assert merkmal_von(reihe) == KEIN_AUSFALL
    assert _ausfallzeilen() == []


def test_ac11_vertretung_nimmt_die_markierung_zurueck(monkeypatch, tmp_path, _feste_uhr):
    """AC-11 neben #3892 (Regressionsschutz, heute gruen): Open-Meteo tot, Météo-France
    traegt die Grundvorhersage ohne Blitzdaten, `eu_direct` vertritt ⇒ kein Ausfall,
    im Journal `thunder` allein die Vertretung."""
    from tests.tdd.test_dwd_direct_fallback import _total_outage_seam

    with gewitterdienste(monkeypatch, eu=42.0) as dienste:
        dienste.fr.grund = fr_datei(5.0)
        with _total_outage_seam(monkeypatch, tmp_path) as (anbieter, _om, _diag):
            reihe = anbieter.fetch_forecast(KORSIKA, enrich_ensemble=False, enrich_snow=False)
    assert 42.0 in {dp.lightning_potential_lpi_jkg for dp in reihe.data}
    assert merkmal_von(reihe) == KEIN_AUSFALL
    assert ausgaenge("thunder") == ["fallback"]


# ---------------------------------------------------------------------------
# AC-12: Kurzformen und Alarme
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("gewitter, soll", [({}, "TH:?"), ({11: MED, 12: HIGH}, "TH:M@12(H@13)?")],
                         ids=["ruhig", "fund"])
def test_ac12_kurzformen_bleiben(gewitter, soll):
    """AC-12 (Regressionsschutz, heute gruen): Kurzformen wie in #3888, ohne Satz."""
    ausgaben = trip_formate(AUSFALL, folge=("Fr",), gewitter=gewitter)
    for form in ("sms", "premium_sms", "telegram_kurz"):
        assert [w for w in ausgaben[form].split() if w.startswith("TH:")] == [soll], form
        assert "Gewitterdaten" not in ausgaben[form], form


@pytest.mark.parametrize("vorher, nachher, soll", [
    ({}, {11: HIGH}, [("thunder_level_max", 0.0, 3.0)]),
    ({11: HIGH}, {}, [("thunder_level_max", 3.0, 0.0)]),
    ({11: MED}, {11: MED}, []),
], ids=["verschaerfung", "entwarnung", "gleich"])
@pytest.mark.parametrize("alt, neu", [(KEIN_AUSFALL, AUSFALL), (AUSFALL, KEIN_AUSFALL),
                                      (AUSFALL, AUSFALL), (KEIN_AUSFALL, KEIN_AUSFALL)])
def test_ac12_alarmentscheidung_bleibt(vorher, nachher, soll, alt, neu):
    """AC-12 (Regressionsschutz, heute gruen): die Aenderungserkennung entscheidet mit
    und ohne Ausfall gleich; ein Wechsel des Merkmals allein ist keine Aenderung."""
    from services.weather_change_detection import WeatherChangeDetectionService

    aenderungen = WeatherChangeDetectionService().detect_changes(
        trip_etappe(alt, vorher), trip_etappe(neu, nachher))
    assert [(a.metric, a.old_value, a.new_value) for a in aenderungen
            if not a.metric.endswith("_onset_utc")] == soll


# ---------------------------------------------------------------------------
# AC-13: Englisch
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", TRIP)
@pytest.mark.parametrize("fall", ["berichtete_etappe", "folge_etappe"])
def test_ac13_trip_englisch(name, fall):
    """AC-13: englischer Satz, englische Tageskuerzel, `?` und `⚠️` wie im Deutschen."""
    if fall == "berichtete_etappe":
        ausgaben, satz = trip_formate(AUSFALL, folge=ALLE_TAGE, lang="en"), FEHLT["en"]
    else:
        ausgaben = trip_formate(folge=("Sa",), lang="en")
        satz = FOLGETAGE_SATZ["en"].format("Sat")
    stellen = trip_stellen(name, ausgaben)
    assert _saetze(ausgaben[name]) == [_satz(name, satz)]
    assert stellen["ausblick"]["Sat"] == "?"
    if fall == "berichtete_etappe":
        assert stellen["wert"].endswith("?") and _stunden_alle(stellen, "?")
    assert "Gewitterdaten" not in _ganz(ausgaben[name])


@pytest.mark.parametrize("name", ORTE)
def test_ac13_orte_englisch(name):
    """AC-13: dasselbe im Orte-Bericht."""
    ausgaben = orte_formate(BEIDE, lang="en")
    stellen = orte_stellen(name, ausgaben, "Seefeld")
    assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["en"], "Seefeld")]
    assert stellen["wert"] == "?" and _stunden_alle(stellen, "?")
    assert stellen["ausblick"] == dict.fromkeys(("Fri", "Sat", "Sun"), "?")
    assert "Gewitterdaten" not in _ganz(ausgaben[name])


# ---------------------------------------------------------------------------
# AC-14: Schnappschuss
# ---------------------------------------------------------------------------

def _schnappschuss(merkmal):
    """(Dienst, Datei) nach dem Speichern einer Etappe mit diesem Merkmal."""
    from services.weather_snapshot import WeatherSnapshotService

    dienst = WeatherSnapshotService("tdd-3903")
    etappe = trip_etappe(merkmal, {11: MED})
    dienst.save("trip-3903", [etappe], etappe.segment.start_time.date())
    dateien = list(dienst._snapshots_dir.glob("trip-3903*.json"))
    assert len(dateien) == 1
    return dienst, dateien[0]


@pytest.mark.parametrize("merkmal", [AUSFALL, KEIN_AUSFALL], ids=["ausfall", "gesund"])
def test_ac14_merkmal_wird_nicht_gespeichert(merkmal):
    """AC-14: weder Stundenwerte noch Tagesaggregat tragen `thunder_gap` in die Datei (ein
    zurueckgerollter Stand koennte sie sonst nicht laden). Im gesunden Fall heute gruen,
    dort Regressionsschutz gegen ein mitgespeichertes `false`."""
    dienst, datei = _schnappschuss(merkmal)
    inhalt = datei.read_text(encoding="utf-8")
    assert "thunder_level" in inhalt and "thunder_gap" not in inhalt
    geladen = dienst.load("trip-3903")
    assert geladen[0].aggregated.thunder_level_max == MED
    # Auch die mitgespeicherten Aggregationsregeln kennen das Merkmal nicht, und sie
    # kommen unveraendert zurueck (der Vortag-Vergleich der Orte prueft auf Gleichheit).
    vorher = trip_etappe(merkmal, {12: MED}).aggregated.aggregation_config
    assert "thunder_gap" not in vorher
    assert geladen[0].aggregated.aggregation_config == vorher


def test_ac14_aelterer_stand_laedt_weiter():
    """AC-14 (Regressionsschutz, heute gruen): eine Datei ohne das Feld laedt mit allen
    Stunden, ohne Merkmal."""
    dienst, datei = _schnappschuss(KEIN_AUSFALL)
    assert "thunder_gap" not in datei.read_text(encoding="utf-8")
    punkte = dienst.load("trip-3903")[0].timeseries.data
    assert len(punkte) == len(trip_etappe().timeseries.data)
    assert not any(getattr(dp, "thunder_gap", False) for dp in punkte)


# ---------------------------------------------------------------------------
# Aufnahme der Referenz
# ---------------------------------------------------------------------------

def schreibe_referenz(force: bool = False) -> Path:
    """Ohne `force` bleibt eine vorhandene Aufnahme stehen: eine Referenz, die man bei
    rotem Test nebenbei erneuert, bewacht nichts."""
    if REFERENZ.exists() and not force:
        raise SystemExit(f"{REFERENZ} existiert, Neuaufnahme nur mit --force")
    inhalt = {f"{fall}.{lang}": _abdruck(_fall(fall, lang))
              for fall in FAELLE for lang in ("de", "en")}
    REFERENZ.parent.mkdir(parents=True, exist_ok=True)
    REFERENZ.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
    return REFERENZ


if __name__ == "__main__":
    print(schreibe_referenz("--force" in sys.argv))
