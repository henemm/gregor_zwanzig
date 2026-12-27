"""Issue #4078: Zellformatierung ``fmt_val`` zieht nach ``output.metric_format``.

Spec: ``docs/specs/modules/refactor_4078_fmt_val_metric_format.md``.

- AC-1 (Test 1): Zeichengleichheit gegen die Bestandsaufnahme des alten
  ``output.renderers.email.helpers.fmt_val`` (``tests/fixtures/
  fmt_val_matrix_4078.json``, einmal VOR dem Umbau mit der echten Funktion
  erzeugt). Echte Aufrufe, keine Mocks.
- AC-3/AC-5 (Test 2): genau eine Definition ``def fmt_val`` unter ``src/``, in
  ``src/output/metric_format.py``; ``email/helpers.py`` definiert und
  re-exportiert sie nicht; jeder Import zeigt auf ``output.metric_format``.
- AC-4 (Test 3): Rahmen und Teilfunktionen der Zellformatierung je hoechstens
  50 Zeilen; ``metric_format`` importiert auf Modulebene nichts aus
  ``output.renderers`` (Zirkelimport-Waechter #1365).
- Entscheidung 1: Signatur unveraendert, ``ampel`` keyword-only ohne Default.
"""
from __future__ import annotations

import ast
import copy
import importlib
import inspect
import json
from collections import Counter
from pathlib import Path

import pytest

from app.models import PrecipType, ThunderLevel

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
METRIC_FORMAT = SRC / "output" / "metric_format.py"
HELPERS = SRC / "output" / "renderers" / "email" / "helpers.py"
FIXTURE = REPO / "tests" / "fixtures" / "fmt_val_matrix_4078.json"

_ENUMS = {"ThunderLevel": ThunderLevel, "PrecipType": PrecipType}
# Funktions-Defaults des alten fmt_val; ein fehlender Eintrag im Fall wird NICHT
# uebergeben (so prueft die Matrix die Defaults mit). ampel hat keinen Default,
# Fixture-Konvention: fehlt ampel, gilt die Tabelle "standard".
_KWARGS = ("friendly_keys", "html", "row", "format_modes", "indicator_keys",
           "lang", "html_art")

_DATA = json.loads(FIXTURE.read_text(encoding="utf-8"))
_CASES = _DATA["cases"]
_KEYS = sorted({c["key"] for c in _CASES})


def _dec(v):
    if isinstance(v, dict) and "$enum" in v:
        return _ENUMS[v["$enum"]][v["name"]]
    return v


def _replay(fmt_val, case: dict) -> dict:
    """Einen Fixture-Fall genau so abspielen, wie er erzeugt wurde."""
    kwargs = {"ampel": copy.deepcopy(_DATA["ampel"][case.get("ampel", "standard")])}
    for name in _KWARGS:
        if name not in case:
            continue
        v = case[name]
        if name in ("friendly_keys", "indicator_keys"):
            v = set(v)
        elif name == "row":
            v = copy.deepcopy(_DATA["rows"][v])
        elif name == "format_modes":
            v = dict(v)
        kwargs[name] = v
    try:
        return {"out": fmt_val(case["key"], _dec(case["val"]), **kwargs)}
    except Exception as exc:  # Bestand: auch der Fehlertyp ist Verhalten
        return {"error": type(exc).__name__}


# ---------------------------------------------------------------------------
# Test 1 (AC-1): Zeichengleichheit gegen die Bestandsaufnahme
# ---------------------------------------------------------------------------

def test_fixture_deckt_alle_zweige_ab():
    """Die Matrix enthaelt jeden Schluessel-Zweig des alten Rumpfs, auch einen
    unbekannten Schluessel, und je Zweig mehrere Faelle."""
    zweige = {"precip_type", "thunder", "temp", "felt", "dewpoint", "wind", "gust",
              "precip", "snow_limit", "snow_depth", "cloud", "cloud_low", "cloud_mid",
              "cloud_high", "sunshine", "humidity", "pressure", "pop", "cape",
              "visibility", "freeze_lvl", "wind_dir"}
    anzahl = Counter(c["key"] for c in _CASES)
    fehlend = zweige - set(anzahl)
    assert not fehlend, f"Zweige ohne Fall in der Matrix: {sorted(fehlend)}"
    assert set(anzahl) - zweige, "kein unbekannter Schluessel (Fallback str(val))"
    duenn = {k: n for k, n in anzahl.items() if n < 20}
    assert not duenn, f"zu wenige Faelle je Zweig: {duenn}"


@pytest.mark.parametrize("key", _KEYS)
def test_fmt_val_zeichengleich_wie_bestand(key):
    """GIVEN die Bestandsaufnahme des alten fmt_val WHEN output.metric_format.
    fmt_val mit denselben Eingaben laeuft THEN ist jede Ausgabe Zeichen fuer
    Zeichen gleich (bzw. derselbe Fehlertyp)."""
    from output.metric_format import fmt_val

    faelle = [c for c in _CASES if c["key"] == key]
    abweichungen = []
    for case in faelle:
        soll = {k: case[k] for k in ("out", "error") if k in case}
        ist = _replay(fmt_val, case)
        if ist != soll:
            eingabe = {k: v for k, v in case.items() if k not in ("out", "error")}
            abweichungen.append(f"{eingabe}\n    soll={soll!r}\n    ist ={ist!r}")
    assert not abweichungen, (
        f"{len(abweichungen)}/{len(faelle)} Faelle fuer key={key!r} weichen ab, "
        f"erste 5:\n  " + "\n  ".join(abweichungen[:5]))


def test_fmt_val_signatur_unveraendert():
    """Entscheidung 1: Signatur und Pflicht-Parameter ``ampel`` (keyword-only,
    ohne Default) bleiben gleich."""
    from output.metric_format import fmt_val

    P = inspect.Parameter
    params = inspect.signature(fmt_val).parameters
    ist = [(n, p.kind, p.default) for n, p in params.items()]
    soll = [
        ("key", P.POSITIONAL_OR_KEYWORD, P.empty),
        ("val", P.POSITIONAL_OR_KEYWORD, P.empty),
        ("friendly_keys", P.KEYWORD_ONLY, None),
        ("html", P.KEYWORD_ONLY, False),
        ("row", P.KEYWORD_ONLY, None),
        ("format_modes", P.KEYWORD_ONLY, None),
        ("indicator_keys", P.KEYWORD_ONLY, None),
        ("lang", P.KEYWORD_ONLY, "de"),
        ("ampel", P.KEYWORD_ONLY, P.empty),
        ("html_art", P.KEYWORD_ONLY, "html"),
    ]
    assert ist == soll


# ---------------------------------------------------------------------------
# Test 2 (AC-3, AC-5): eine Definition, kein Re-Export, ein Importpfad
# ---------------------------------------------------------------------------

def _src_baeume():
    for pfad in sorted(SRC.rglob("*.py")):
        yield pfad, ast.parse(pfad.read_text(encoding="utf-8"), filename=str(pfad))


def test_genau_eine_definition_in_metric_format():
    """GIVEN der Quelltext unter src/ WHEN per AST nach ``def fmt_val`` gesucht
    wird THEN gibt es genau eine Definition, in src/output/metric_format.py."""
    funde = [
        f"{pfad.relative_to(REPO)}:{node.lineno}"
        for pfad, baum in _src_baeume()
        for node in ast.walk(baum)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "fmt_val"
    ]
    assert len(funde) == 1 and funde[0].startswith("src/output/metric_format.py:"), (
        f"erwartet genau eine Definition in src/output/metric_format.py, gefunden: {funde}")


def test_helpers_ohne_definition_und_ohne_reexport():
    """email/helpers.py definiert fmt_val nicht und re-exportiert es nicht
    (weder Import noch Modul-Attribut)."""
    baum = ast.parse(HELPERS.read_text(encoding="utf-8"))
    funde = []
    for node in ast.walk(baum):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "fmt_val":
            funde.append(f"def Z. {node.lineno}")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if "fmt_val" in (alias.name, alias.asname):
                    funde.append(f"Import Z. {node.lineno}")
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "fmt_val" for t in node.targets):
            funde.append(f"Zuweisung Z. {node.lineno}")
    assert not funde, f"helpers.py traegt fmt_val noch: {funde}"
    helpers = importlib.import_module("output.renderers.email.helpers")
    assert not hasattr(helpers, "fmt_val"), "helpers.fmt_val ist noch erreichbar"


def test_jeder_import_zeigt_auf_metric_format():
    """AC-5: Trip-Mail, Alarm, Telegram und Compare-Mail rufen dieselbe
    Funktion -- jeder Import von fmt_val unter src/ kommt aus
    output.metric_format; kein Renderer listet es in ``__all__``."""
    falsch = []
    for pfad, baum in _src_baeume():
        rel = str(pfad.relative_to(REPO))
        for node in ast.walk(baum):
            if isinstance(node, ast.ImportFrom) and any(a.name == "fmt_val" for a in node.names):
                if node.level or node.module != "output.metric_format":
                    falsch.append(f"{rel}:{node.lineno} from {'.' * node.level}{node.module}")
            if (isinstance(node, ast.Assign) and rel.startswith("src/output/renderers/")
                    and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets)
                    and isinstance(node.value, (ast.List, ast.Tuple))
                    and any(isinstance(e, ast.Constant) and e.value == "fmt_val"
                            for e in node.value.elts)):
                falsch.append(f"{rel}:{node.lineno} __all__ enthaelt fmt_val")
    assert not falsch, f"fmt_val nicht aus output.metric_format: {falsch}"


# ---------------------------------------------------------------------------
# Test 3 (AC-4): Funktionslaengen und kein Modulebenen-Import aus renderers
# ---------------------------------------------------------------------------

_MAX_ZEILEN = 50
_RAHMEN = ("fmt_val", "_thunder_band", "_ampel_dot_severity")


def test_zellformatierung_funktionen_hoechstens_50_zeilen():
    """GIVEN metric_format.py WHEN die Funktionslaengen per AST gemessen werden
    THEN haben Rahmen (fmt_val), die Handler ``_z_*`` und die mitgezogenen
    Hilfen je hoechstens 50 Zeilen."""
    baum = ast.parse(METRIC_FORMAT.read_text(encoding="utf-8"))
    funktionen = {
        node.name: node.end_lineno - node.lineno + 1
        for node in ast.walk(baum)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and (node.name in _RAHMEN or node.name.startswith("_z_"))
    }
    fehlend = [n for n in _RAHMEN if n not in funktionen]
    assert not fehlend, f"in metric_format.py fehlen: {fehlend}"
    assert any(n.startswith("_z_") for n in funktionen), (
        "keine Teilfunktion _z_* (Spec Entscheidung 4: Handler je Zellart)")
    zu_lang = {n: z for n, z in funktionen.items() if z > _MAX_ZEILEN}
    assert not zu_lang, f"Funktionen ueber {_MAX_ZEILEN} Zeilen: {zu_lang}"


def _modulebene_importe(knoten):
    """Importe auf Modulebene, auch in if/try/with, nicht in def/class."""
    for node in knoten:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        else:
            for feld in ("body", "orelse", "finalbody", "handlers"):
                yield from _modulebene_importe(getattr(node, feld, []) or [])


def test_metric_format_ohne_modulebenen_import_aus_renderers():
    """Zirkelimport-Waechter #1365: metric_format importiert auf Modulebene
    nichts aus output.renderers."""
    baum = ast.parse(METRIC_FORMAT.read_text(encoding="utf-8"))
    funde = []
    for node in _modulebene_importe(baum.body):
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if (node.level == 0 and mod.startswith("output.renderers")) or (
                    node.level > 0 and mod.startswith("renderers")):
                funde.append(f"Z. {node.lineno} from {'.' * node.level}{mod}")
        else:
            funde += [f"Z. {node.lineno} import {a.name}" for a in node.names
                      if a.name.startswith("output.renderers")]
    assert not funde, f"Modulebenen-Import aus output.renderers: {funde}"
