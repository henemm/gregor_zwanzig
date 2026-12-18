"""Issue #3910: Risiko-Punkt neutral statt gruen bei ausgefallenen Gewitterdaten.

Spec: docs/specs/fast/fix-3910-risikopunkt-gewitterausfall.md (AC-1 bis AC-5)

Geprueft wird die fertige Trip-Mail der echten Renderer (`trip_formate`, kein Mock):
der Risiko-Punkt steht als letzte Zelle jeder Zeile der Stundentabelle. Die Farben
kommen aus der Renderer-Palette (`_AMPEL_DOT_COLORS`) bzw. dem Design-Token
`G_INK_MUTED`, nicht als Hex-Kopie.

Die Referenz zu AC-5 (`tests/fixtures/risikopunkt_3910/vorher.json`) entstand mit dem
Code VOR #3910. Neuaufnahme (nur bewusst!):
``uv run python -m tests.unit.test_risikopunkt_gewitterausfall_3910 --force``
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from app.ampel import resolve_ampel, schwellen_aus_ampel
from app.metric_catalog import build_default_display_config
from app.models import ThunderLevel
from output.metric_format import _AMPEL_DOT_COLORS
from output.renderers.email.design_tokens import G_INK_MUTED
from tests.helpers.gewitterquellen import (
    AUSFALL, KEIN_AUSFALL, OHNE_WERT, Merkmal, teilausfall, trip_formate, trip_reihe,
)

pytestmark = pytest.mark.timeout(60)

REPO = Path(__file__).resolve().parents[2]
REFERENZ = REPO / "tests" / "fixtures" / "risikopunkt_3910" / "vorher.json"

GRUEN = _AMPEL_DOT_COLORS["green"][0]
ROT = _AMPEL_DOT_COLORS["red"][0]
GRAU = G_INK_MUTED
#: Etappe 6 bis 12 Uhr UTC = 07 bis 13 Uhr Ortszeit (UTC+1).
ETAPPE_ORTSZEIT = set(range(7, 14))
STURM_UTC = 9
KANAELE = ("text", "kompakt", "telegram", "sms", "premium_sms", "telegram_kurz")


def ruhige_reihe(merkmal: Merkmal, *, gewitter: dict | None = None, sturm: bool = False,
                 boeen: float | None = None):
    """Etappe mit ruhigem Wetter (kein Wert ueber Gruen); `sturm`: Boeen weit ueber Rot
    um `STURM_UTC`, `boeen`: diese Boeen um `STURM_UTC`."""
    reihe = trip_reihe(gewitter or {}, merkmal, bis=12)
    for dp in reihe.data:
        dp.gust_kmh, dp.wind10m_kmh, dp.precip_1h_mm, dp.pop_pct = 15.0, 8.0, 0.0, 10
        if sturm and dp.ts.hour == STURM_UTC:
            dp.gust_kmh = 130.0
        if boeen is not None and dp.ts.hour == STURM_UTC:
            dp.gust_kmh = boeen
    return reihe


def risiko_punkte(html: str) -> list[tuple[int, str]]:
    """`(Ortsstunde, Fuellfarbe)` je Zeile einer Stundentabelle (letzte Zelle)."""
    punkte = []
    for zeile in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        zellen = re.findall(r"<td[^>]*>(.*?)</td>", zeile, re.S)
        if not zellen:
            continue
        farbe = re.search(r"background:([^;]+);box-shadow:0 0 0 3px [^;]+;", zellen[-1])
        stunde = re.match(r"\s*(\d{2})", re.sub(r"<[^>]+>", "", zellen[0]))
        if farbe and stunde:
            punkte.append((int(stunde.group(1)), farbe.group(1)))
    return punkte


def etappen_punkte(html: str) -> dict[int, set[str]]:
    """Farben je Ortsstunde der Etappe (die Tabelle steht mehrfach im HTML)."""
    farben: dict[int, set[str]] = {}
    for stunde, farbe in risiko_punkte(html):
        if stunde in ETAPPE_ORTSZEIT:
            farben.setdefault(stunde, set()).add(farbe)
    assert set(farben) == ETAPPE_ORTSZEIT, f"Etappenstunden fehlen: {sorted(farben)}"
    return farben


def ring(html: str, farbe: str) -> set[str]:
    return set(re.findall(rf"background:{re.escape(farbe)};box-shadow:0 0 0 3px ([^;]+);",
                          html))


# ---------------------------------------------------------------------------
# AC-1 bis AC-4: Punktfarbe je Stunde
# ---------------------------------------------------------------------------

def test_kontrolle_ruhige_reihe_ohne_ausfall_ist_gruen():
    """AC-4-Kontrolle: dieselbe ruhige Reihe ohne Ausfall gibt nur gruene Punkte;
    das Grau in AC-1 kommt also allein vom Ausfall."""
    farben = etappen_punkte(trip_formate(KEIN_AUSFALL, reihe=ruhige_reihe(KEIN_AUSFALL))["html"])
    assert all(f == {GRUEN} for f in farben.values()), farben


def test_ac1_ganzer_ausfall_alle_ruhigen_stunden_grau_keine_gruen():
    html = trip_formate(AUSFALL, reihe=ruhige_reihe(AUSFALL))["html"]
    farben = etappen_punkte(html)
    assert all(f == {GRAU} for f in farben.values()), farben
    assert GRUEN not in {f for _, f in risiko_punkte(html)}
    assert ring(html, GRAU) == {"rgba(92,90,82,0.18)"}


def test_ac2_sturmstunde_bleibt_rot_nur_ruhige_grau():
    farben = etappen_punkte(trip_formate(AUSFALL, reihe=ruhige_reihe(AUSFALL, sturm=True))["html"])
    sturm_ort = STURM_UTC + 1
    assert farben[sturm_ort] == {ROT}, farben
    assert all(f == {GRAU} for h, f in farben.items() if h != sturm_ort), farben


def _boeen_mitte(stufe: str) -> float:
    """Boee mitten im Band `stufe` der Ampel, mit der `trip_formate` rendert
    (Grundauswahl ohne Abo-Ampel, wie `trip_report`: `resolve_ampel(dc)`)."""
    schwellen = schwellen_aus_ampel(resolve_ampel(build_default_display_config()), "gust")
    naechste = {"yellow": "orange", "orange": "red"}[stufe]
    return (schwellen[stufe] + schwellen[naechste]) / 2


@pytest.mark.parametrize("stufe", ["yellow", "orange"])
def test_ac2_gelb_und_orange_bleiben_bei_ausfall(stufe):
    """Nur Gruen wird neutral: eine gelbe bzw. orange Boeenstunde behaelt ihre Farbe."""
    reihe = ruhige_reihe(AUSFALL, boeen=_boeen_mitte(stufe))
    farben = etappen_punkte(trip_formate(AUSFALL, reihe=reihe)["html"])
    ort = STURM_UTC + 1
    assert farben[ort] == {_AMPEL_DOT_COLORS[stufe][0]}, farben
    assert all(f == {GRAU} for h, f in farben.items() if h != ort), farben


def test_ac3_teilausfall_nur_diese_stunden_grau():
    luecken_utc = (8, 11)
    merkmal = teilausfall(*luecken_utc)
    farben = etappen_punkte(trip_formate(merkmal, reihe=ruhige_reihe(merkmal))["html"])
    grau = {h + 1 for h in luecken_utc}
    assert {h for h, f in farben.items() if f == {GRAU}} == grau, farben
    assert all(f == {GRUEN} for h, f in farben.items() if h not in grau), farben


def test_ac3_teilausfall_echter_gewitterwert_behaelt_punkt():
    """Echter Gewitterwert in einer Stunde ohne Luecke: Punkt wie ohne Ausfall."""
    gewitter = {10: ThunderLevel.HIGH}
    ohne = etappen_punkte(trip_formate(
        KEIN_AUSFALL, reihe=ruhige_reihe(KEIN_AUSFALL, gewitter=gewitter))["html"])
    merkmal = teilausfall(8)
    mit = etappen_punkte(trip_formate(
        merkmal, reihe=ruhige_reihe(merkmal, gewitter=gewitter))["html"])
    assert ohne[11] != {GRUEN}
    assert mit[11] == ohne[11]
    assert mit[9] == {GRAU}


@pytest.mark.parametrize("art", ["abgewaehlt", "ohne_wert"])
def test_ac4_ohne_ausfall_bleibt_gruen(art):
    gewitter = OHNE_WERT if art == "ohne_wert" else None
    html = trip_formate(KEIN_AUSFALL, reihe=ruhige_reihe(KEIN_AUSFALL, gewitter=gewitter),
                        **{art: True})["html"]
    farben = etappen_punkte(html)
    assert all(f == {GRUEN} for f in farben.values()), farben
    assert GRAU not in {f for _, f in risiko_punkte(html)}


# ---------------------------------------------------------------------------
# AC-5: uebrige Kanaele unveraendert gegenueber dem Stand vor dem Fix
# ---------------------------------------------------------------------------

FAELLE = {"ausfall": False, "ausfall_sturm": True}


def _kanaele(sturm: bool) -> dict:
    ausgaben = trip_formate(AUSFALL, reihe=ruhige_reihe(AUSFALL, sturm=sturm))
    return {k: ausgaben[k] for k in KANAELE}


@pytest.mark.parametrize("fall", FAELLE)
@pytest.mark.parametrize("kanal", KANAELE)
def test_ac5_uebrige_kanaele_unveraendert(fall, kanal):
    vorher = json.loads(REFERENZ.read_text(encoding="utf-8"))[fall]
    assert _kanaele(FAELLE[fall])[kanal] == vorher[kanal]


# ---------------------------------------------------------------------------
# Aufnahme der Referenz
# ---------------------------------------------------------------------------

def schreibe_referenz(force: bool = False) -> Path:
    """Ohne `force` bleibt eine vorhandene Aufnahme stehen: eine Referenz, die man bei
    rotem Test nebenbei erneuert, bewacht nichts."""
    if REFERENZ.exists() and not force:
        raise SystemExit(f"{REFERENZ} existiert, Neuaufnahme nur mit --force")
    inhalt = {fall: _kanaele(sturm) for fall, sturm in FAELLE.items()}
    REFERENZ.parent.mkdir(parents=True, exist_ok=True)
    REFERENZ.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
    return REFERENZ


if __name__ == "__main__":
    print(schreibe_referenz("--force" in sys.argv))
