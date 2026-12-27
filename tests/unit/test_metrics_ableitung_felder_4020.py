"""Issue #4020 Scheibe B2: Ableitungsregeln der Kind-Metriken aus ``GET /api/metrics`` (ADR-0127 Nr. 3).

Das Frontend hielt die sechs Kind→Elter-Paare als eigene Kopie (``DERIVED_METRIC_RULES`` in
``metricsEditor.ts``). Nach B2 liefert die API je Metrik-Eintrag ``abgeleitet_von`` (Elter-ID) und
``ableitung_rang`` (Position des Paars in ``metric_catalog.ABGELEITETE_GROESSEN``), das Frontend liest
die Regeln von dort, und die Kopie samt zwei toten Funktionen entfällt.

Spec: ``docs/specs/modules/ausnahmeliste_frontend_scheibe_b2.md`` (AC-1, AC-5).

Gezielter Lauf::

    uv run pytest tests/unit/test_metrics_ableitung_felder_4020.py -q
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from api.routers.config import get_metrics
from app.metric_catalog import ABGELEITETE_GROESSEN

REPO = Path(__file__).resolve().parents[2]
FRONTEND = REPO / "frontend"
VERTRAG = REPO / "docs" / "reference" / "api_contract.md"

KINDER = {kind: (elter, rang) for rang, (kind, elter) in enumerate(ABGELEITETE_GROESSEN)}


def _eintraege() -> list[dict]:
    """Die echte Antwort von ``GET /api/metrics`` (Python-Core), wie sie über die Leitung geht."""
    antwort = json.loads(json.dumps(get_metrics()))
    return [e for liste in antwort.values() for e in liste]


# ------------------------------------------------------------------ AC-1

def test_katalog_tabelle_hat_sechs_kinder_und_alle_stehen_in_der_antwort():
    assert len(ABGELEITETE_GROESSEN) == 6
    ids = {e["id"] for e in _eintraege()}
    fehlend = sorted(set(KINDER) - ids)
    assert not fehlend, f"Kind-Metriken fehlen in /api/metrics: {fehlend}"
    eltern = {elter for elter, _ in KINDER.values()}
    assert eltern <= ids, f"Eltern fehlen in /api/metrics: {sorted(eltern - ids)}"


def test_jedes_kind_traegt_elter_und_rang_aus_der_tabelle():
    """AC-1: genau die sechs Kinder tragen ``abgeleitet_von`` (Elter-ID) und ``ableitung_rang`` (Position)."""
    ist = {
        e["id"]: (e.get("abgeleitet_von", "<fehlt>"), e.get("ableitung_rang", "<fehlt>"))
        for e in _eintraege() if e["id"] in KINDER
    }
    assert ist == KINDER


def test_alle_uebrigen_metriken_tragen_beide_felder_als_null():
    """AC-1: Felder sind vorhanden (nicht nur weggelassen) und ``null`` bei jeder Nicht-Kind-Metrik."""
    falsch = {}
    for e in _eintraege():
        if e["id"] in KINDER:
            continue
        if "abgeleitet_von" not in e or "ableitung_rang" not in e:
            falsch[e["id"]] = "Feld fehlt"
        elif e["abgeleitet_von"] is not None or e["ableitung_rang"] is not None:
            falsch[e["id"]] = (e["abgeleitet_von"], e["ableitung_rang"])
    assert not falsch, f"Nicht-Kinder mit Ableitungsfeldern: {falsch}"


def test_rang_ergibt_die_tabellenfolge_nicht_die_katalogfolge():
    """Die Ableitungsfolge weicht von der Katalogfolge ab; nur ``ableitung_rang`` trägt sie (Spec §Neues API-Feld)."""
    kinder = [e for e in _eintraege() if e["id"] in KINDER]
    katalogfolge = [e["id"] for e in kinder]
    tabellenfolge = [kind for kind, _ in ABGELEITETE_GROESSEN]
    assert katalogfolge != tabellenfolge, "Vorbedingung: Katalog- und Tabellenfolge unterscheiden sich"
    assert all(isinstance(e.get("ableitung_rang"), int) for e in kinder), "ableitung_rang fehlt oder ist keine Zahl"
    nach_rang = [e["id"] for e in sorted(kinder, key=lambda e: e["ableitung_rang"])]
    assert nach_rang == tabellenfolge


def test_vertrag_beschreibt_beide_felder():  # doc-compliance-test
    """AC-1: der Abschnitt ``GET /api/metrics`` in api_contract.md nennt beide Feldnamen."""
    text = VERTRAG.read_text(encoding="utf-8")
    start = text.index("### GET /api/metrics")
    naechster = re.search(r"^### ", text[start + 4:], flags=re.MULTILINE)
    abschnitt = text[start: start + 4 + naechster.start()] if naechster else text[start:]
    for feld in ("abgeleitet_von", "ableitung_rang"):
        assert f"metrics[].{feld}" in abschnitt, f"api_contract.md, Abschnitt GET /api/metrics: {feld} fehlt"


# ------------------------------------------------------------------ AC-5

_ALTE_NAMEN = ("DERIVED_METRIC_RULES", "deriveMissingChildMetrics", "moveWithDerivedChildren")
_NICHT_DURCHSUCHEN = {"node_modules", ".svelte-kit", "build", "dist", "test-results", "playwright-report"}
_ENDUNGEN = {".ts", ".js", ".mjs", ".svelte", ".json", ".md"}


def test_frontend_kennt_die_alten_ableitungsnamen_nicht_mehr():  # doc-compliance-test
    """AC-5: Suche über ``frontend/`` ohne Treffer (Konstante und tote Funktionen samt Verweisen entfallen)."""
    treffer = []
    for pfad in FRONTEND.rglob("*"):
        if not pfad.is_file() or pfad.suffix not in _ENDUNGEN:
            continue
        if _NICHT_DURCHSUCHEN & set(pfad.relative_to(FRONTEND).parts):
            continue
        for nr, zeile in enumerate(pfad.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if any(name in zeile for name in _ALTE_NAMEN):
                treffer.append(f"{pfad.relative_to(REPO)}:{nr}")
    assert not treffer, "Alte Ableitungsnamen im Frontend:\n" + "\n".join(treffer)
