# doc-compliance-test
"""Feldnamen-Waechter: die elf Altfelder kehren nicht in den Backend-Code zurueck (#3277, #4022).

Seit #4023 (Spec docs/specs/fast/fix-4023-sms-threshold.md, AC-6) zusaetzlich das
Metrik-Eintragsfeld ``sms_threshold``: gesperrt als String-Literal (Regel a) und als
Modell-Attribut (Regel b); frei nur im Wert der zentralen Liste ``METRIK_ALTFELDER``
und in befristeten Ausnahmen (``ERLAUBT``).

SPEC: docs/specs/modules/feat_3277_altfelder_entfernen.md, AC-7 (Schritt 5),
AC-9 (Schritt 6), AC-10.

Werkzeug-Klasse (CLAUDE.md-Ausnahme ``# doc-compliance-test``): der Waechter
liest Quelltext als DATEN. Python (``src``, ``api``, ``.claude/hooks``,
``scripts``) per ``ast.walk`` (Tech-Lead-Entscheidung 25.11.: gesperrt ist der Zugriff
auf GESPEICHERTE Altfelder):
(a) String-Literal genau gleich einem der elf Namen (dict-Schluessel,
    ``.get("...")``, Subscript);
(b) Attributzugriff/annotiertes Feld der Modell-Attribute ``show_outlook``,
    ``multi_day_trend_reports``, ``per_channel_layouts``, ``per_report_layouts``;
(c) Funktionsparameter, Schluesselwort-Argumente und lokale Variablen sind
    frei (Renderer-Innenwelt, Werte aus ``placements``/View-Model). Go (``internal``, ``cmd``, ohne ``_test.go``) per Textsuche
nach dem Namen in Anfuehrungszeichen (Schluessel-Literal, JSON-Tag);
Kommentare zaehlen nicht.

Ausnahmen:
* Die EINE zentrale Entfernungsliste (Spec Schritt 1) heisst ``ALTFELDER``;
  String-Literale im Wert ihrer Zuweisung zaehlen nicht. Sie darf im
  Backend nur einmal definiert sein und nennt genau die elf Namen.
* ``ERLAUBT``: (Datei, Name) -> (Grund >= 20 Zeichen, Ablaufdatum). Eine
  abgelaufene Ausnahme macht den Test rot.

Selbstnachweis: synthetischer Quelltext (Verstoss erkannt, erlaubter Eintrag
besteht, Ablauf schlaegt an, zu kurzer Grund wird abgelehnt).
"""
from __future__ import annotations

import ast
import re
from datetime import date
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
PYTHON = (WURZEL / "src", WURZEL / "api", WURZEL / ".claude" / "hooks", WURZEL / "scripts")
GO = (WURZEL / "internal", WURZEL / "cmd")

#: Die zehn Altfelder (Spec #3122 Teil A Nr. 8, ADR-0124 Nr. 6), dazu seit
#: #4022 ``top_ort_letzter_versand`` (geschrieben, nie gelesen; auch als
#: Go-JSON-Tag gesperrt).
ALTFELD_NAMEN = frozenset({
    "channel_layouts", "channel_layouts_per_report", "channel_active_metrics",
    "outlook_metrics", "outlook_metric_formats", "hourly_metrics",
    "hourly_metric_formats", "show_outlook", "multi_day_trend_reports",
    "outlook_enabled", "top_ort_letzter_versand",
})

#: Issue #4023: Altfelder je Metrik-Eintrag (``display_config.metrics[]``).
METRIK_ALTFELD_NAMEN = frozenset({"sms_threshold"})

#: Alle gesperrten gespeicherten Namen (Regel a).
GESPERRT = ALTFELD_NAMEN | METRIK_ALTFELD_NAMEN

#: Modell-Attribute der Altfelder (Regel b): Attributzugriff und Felddefinition
#: sind in jeder Form gesperrt. Die uebrigen Namen sind auch Renderer-interne
#: Parameter (Werte aus ``placements``/View-Model) und fallen nur unter Regel a.
MODELL_NAMEN = frozenset({
    "show_outlook", "multi_day_trend_reports", "per_channel_layouts", "per_report_layouts",
    "sms_threshold",  # #4023: MetricConfig.sms_threshold
})

#: Name der zentralen Entfernungsliste (Spec Schritt 1).
LISTEN_NAME = "ALTFELDER"

#: Name der zentralen Entfernungsliste je Metrik-Eintrag (#4023, Spec Ansatz 2).
METRIK_LISTEN_NAME = "METRIK_ALTFELDER"

_VALIDATOR_GRUND = ("Request-Parameter der Validator-Vorschau ohne Store-Bezug: liest nur den "
                    "Body, baut daraus placements, laedt/schreibt kein Abo (Spec Schritt 6)")
_ABLAUF = date(2027, 2, 23)

_RESOLVER_GRUND = ("Renderer-interner Schluessel: _compare_hourly/_compare_outlook bauen "
                   "CompareRenderOptions(**dict) aus dem View-Model, kein Speicher-Zugriff")

_2792_GRUND = ("verbrauchte Einmal-Migration #2792 berichtet gespeicherte Schwellen nur "
               "(liest, schreibt kein sms_threshold); entfaellt mit dem Skript (#4023)")

_VORBILD_GRUND = ("Vorbild-Skript fuer Datenlauf #3351, liest Bestandsdaten (verbrauchte "
                  "Einmal-Migration #2792, schreibt kein Altfeld)")

#: (Datei relativ zur Wurzel, Name) -> (Begruendung, Ablaufdatum).
ERLAUBT: dict[tuple[str, str], tuple[str, date]] = {
    ("scripts/migrate_2792_profil_ampel.py", "channel_layouts"): (_VORBILD_GRUND, _ABLAUF),
    ("scripts/migrate_2792_profil_ampel.py", "channel_layouts_per_report"):
        (_VORBILD_GRUND, _ABLAUF),
    ("scripts/migrate_2792_profil_ampel.py", "channel_active_metrics"): (_VORBILD_GRUND, _ABLAUF),
    ("scripts/migrate_2792_profil_ampel.py", "sms_threshold"): (_2792_GRUND, _ABLAUF),
    ("api/routers/validator.py", "hourly_metrics"): (_VALIDATOR_GRUND, _ABLAUF),
    ("api/routers/validator.py", "hourly_metric_formats"): (_VALIDATOR_GRUND, _ABLAUF),
    ("src/services/validator_render_service.py", "hourly_metrics"): (_VALIDATOR_GRUND, _ABLAUF),
    ("src/services/validator_render_service.py", "hourly_metric_formats"):
        (_VALIDATOR_GRUND, _ABLAUF),
    ("src/services/report_config_resolver.py", "hourly_metrics"): (_RESOLVER_GRUND, _ABLAUF),
    ("src/services/report_config_resolver.py", "hourly_metric_formats"):
        (_RESOLVER_GRUND, _ABLAUF),
    ("src/services/report_config_resolver.py", "outlook_metrics"): (_RESOLVER_GRUND, _ABLAUF),
    ("src/services/report_config_resolver.py", "outlook_metric_formats"):
        (_RESOLVER_GRUND, _ABLAUF),
}


def _listen_literale(baum: ast.AST) -> set[int]:
    """``id()`` aller String-Literale im Wert einer ``ALTFELDER``- oder
    ``METRIK_ALTFELDER``-Zuweisung."""
    frei: set[int] = set()
    for knoten in ast.walk(baum):
        ziele = []
        if isinstance(knoten, ast.Assign):
            ziele = knoten.targets
        elif isinstance(knoten, ast.AnnAssign):
            ziele = [knoten.target]
        if any(isinstance(z, ast.Name) and z.id in (LISTEN_NAME, METRIK_LISTEN_NAME)
               for z in ziele) and knoten.value:
            frei |= {id(k) for k in ast.walk(knoten.value) if isinstance(k, ast.Constant)}
    return frei


def _namen(baum: ast.AST) -> list[tuple[int, str]]:
    """(Zeile, Name) jeder Stelle, die ein GESPEICHERTES Altfeld anspricht:
    (a) String-Literal genau gleich einem der elf Namen (Schluessel, ``.get``,
    Subscript); (b) Attributzugriff oder annotiertes Feld der Modell-Attribute
    ``MODELL_NAMEN``. Funktionsparameter, Schluesselwort-Argumente und lokale
    Variablen zaehlen nicht (Renderer-Innenwelt, Werte aus der Tabelle)."""
    frei = _listen_literale(baum)
    felder = {id(f) for c in ast.walk(baum) if isinstance(c, ast.ClassDef)
              for f in c.body if isinstance(f, ast.AnnAssign)}
    treffer: list[tuple[int, str]] = []
    for k in ast.walk(baum):
        name = None
        if isinstance(k, ast.Constant) and isinstance(k.value, str) and id(k) not in frei:
            name = k.value if k.value in GESPERRT else None
        elif isinstance(k, ast.Attribute):
            name = k.attr if k.attr in MODELL_NAMEN else None
        elif id(k) in felder and isinstance(k.target, ast.Name):
            name = k.target.id if k.target.id in MODELL_NAMEN else None
        if name:
            treffer.append((getattr(k, "lineno", 0), name))
    return treffer


def _gefiltert(treffer, datei: str, erlaubt, heute: date) -> list[str]:
    out = []
    for zeile, name in treffer:
        ausnahme = erlaubt.get((datei, name))
        if ausnahme is not None and ausnahme[1] >= heute and len(ausnahme[0]) >= 20:
            continue
        out.append(f"{datei}:{zeile}: {name}")
    return out


def verstoesse(quelltext: str, datei: str, erlaubt=None, heute: date | None = None) -> list[str]:
    """Treffer in Python-Quelltext, die keine gueltige Ausnahme decken."""
    erlaubt = ERLAUBT if erlaubt is None else erlaubt
    return _gefiltert(_namen(ast.parse(quelltext)), datei, erlaubt, heute or date.today())


def datei_verstoesse(datei: str) -> list[str]:
    """``verstoesse`` fuer eine Backend-Datei (Pfad relativ zur Wurzel)."""
    return verstoesse((WURZEL / datei).read_text(encoding="utf-8"), datei)


_GO_KOMMENTAR = re.compile(r"//[^\n]*")
_GO_NAME = re.compile(r'"(' + "|".join(sorted(GESPERRT)) + r')[",]')


def go_verstoesse(quelltext: str, datei: str, erlaubt=None, heute: date | None = None) -> list[str]:
    """Treffer in Go-Quelltext: Name in Anfuehrungszeichen (Literal, JSON-Tag)."""
    erlaubt = ERLAUBT if erlaubt is None else erlaubt
    treffer = []
    for nr, zeile in enumerate(quelltext.splitlines(), start=1):
        treffer += [(nr, m.group(1)) for m in _GO_NAME.finditer(_GO_KOMMENTAR.sub("", zeile))]
    return _gefiltert(treffer, datei, erlaubt, heute or date.today())


def _python_dateien():
    for ordner in PYTHON:
        yield from sorted(ordner.rglob("*.py"))


def _go_dateien():
    for ordner in GO:
        yield from sorted(p for p in ordner.rglob("*.go") if not p.name.endswith("_test.go"))


def _rel(pfad: Path) -> str:
    return str(pfad.relative_to(WURZEL))


# ---------------------------------------------------------------------------
# Repo-Pruefung
# ---------------------------------------------------------------------------

def test_ac7_kein_python_backend_code_nennt_ein_altfeld():
    funde = []
    for pfad in _python_dateien():
        funde += verstoesse(pfad.read_text(encoding="utf-8"), _rel(pfad))
    assert not funde, f"{len(funde)} Altfeld-Namen im Backend:\n" + "\n".join(funde)


def test_ac7_kein_go_code_nennt_ein_altfeld():
    funde = []
    for pfad in _go_dateien():
        funde += go_verstoesse(pfad.read_text(encoding="utf-8"), _rel(pfad))
    assert not funde, "Altfeld-Namen im Go-Code:\n" + "\n".join(funde)


def _listen_definitionen(listen_name: str) -> list[tuple[str, set]]:
    definitionen = []
    for pfad in _python_dateien():
        baum = ast.parse(pfad.read_text(encoding="utf-8"))
        for knoten in ast.walk(baum):
            ziele = knoten.targets if isinstance(knoten, ast.Assign) else (
                [knoten.target] if isinstance(knoten, ast.AnnAssign) else [])
            if any(isinstance(z, ast.Name) and z.id == listen_name for z in ziele):
                namen = {k.value for k in ast.walk(knoten.value)
                         if isinstance(k, ast.Constant) and isinstance(k.value, str)}
                definitionen.append((_rel(pfad), namen))
    return definitionen


def test_ac7_zentrale_entfernungsliste_genau_einmal_mit_den_elf_namen():
    definitionen = _listen_definitionen(LISTEN_NAME)
    assert len(definitionen) == 1, definitionen
    assert definitionen[0][1] == ALTFELD_NAMEN, definitionen


def test_4023_ac6_metrik_entfernungsliste_genau_einmal_in_loader():
    definitionen = _listen_definitionen(METRIK_LISTEN_NAME)
    assert definitionen == [("src/app/loader.py", set(METRIK_ALTFELD_NAMEN))], definitionen


def test_ac7_erlaubnisliste_traegt_begruendung_und_ist_nicht_abgelaufen():
    for (datei, name), (grund, ablauf) in ERLAUBT.items():
        assert name in GESPERRT, (datei, name)
        assert (WURZEL / datei).exists(), datei
        assert len(grund) >= 20, (datei, name, grund)
        assert ablauf >= date.today(), f"Ausnahme abgelaufen: {datei} {name} ({ablauf})"


# ---------------------------------------------------------------------------
# Selbstnachweis
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("quelle", [
    "dc.get('show_outlook', True)\n",
    "data = {'multi_day_trend_reports': []}\n",
    "x = rc.show_outlook\n",
    "dc['outlook_enabled']\n",
    "y = trip.display_config.per_channel_layouts\n",
    "class C:\n    multi_day_trend_reports: list = None\n",
    "s = e.get('sms_threshold')\n",
    "out = {'sms_threshold': 1}\n",
    "x = mc.sms_threshold\n",
    "class MetricConfig:\n    sms_threshold: float = None\n",
    "entry['top_ort_letzter_versand'] = top_ort\n",
    "data.get('top_ort_letzter_versand')\n",
])
def test_selbstnachweis_verstoss_wird_erkannt(quelle):
    assert verstoesse(quelle, "src/beispiel.py", erlaubt={}), quelle


def test_selbstnachweis_go_json_tag_wird_erkannt_kommentar_nicht():
    quelle = ('type P struct {\n'
              '\t// outlook_enabled war frueher hier ("outlook_enabled")\n'
              '\tX *bool `json:"outlook_enabled,omitempty"`\n'
              '}\n')
    funde = go_verstoesse(quelle, "internal/model/p.go", erlaubt={})
    assert funde == ["internal/model/p.go:3: outlook_enabled"], funde


def test_selbstnachweis_4023_metrik_liste_ist_frei():
    quelle = "METRIK_ALTFELDER = ('sms_threshold',)\n"
    assert verstoesse(quelle, "src/app/loader.py", erlaubt={}) == []
    assert verstoesse(quelle + "y = e['sms_threshold']\n", "src/app/loader.py", erlaubt={})


def test_selbstnachweis_zentrale_liste_ist_frei():
    quelle = "ALTFELDER = frozenset({'show_outlook', 'outlook_enabled'})\n"
    assert verstoesse(quelle, "src/app/loader.py", erlaubt={}) == []
    assert verstoesse(quelle + "y = d['show_outlook']\n", "src/app/loader.py", erlaubt={})


@pytest.mark.parametrize("quelle", [
    "def f(*, hourly_metrics=None, outlook_enabled=True):\n    pass\n",
    "render(outlook_metrics=[], hourly_metric_formats={})\n",
    "outlook_metrics = view.outlook\n",
    "def g():\n    per_channel_layouts: dict = {}\n    return per_channel_layouts\n",
    "z = opts.outlook_metrics\n",
])
def test_selbstnachweis_renderer_innenwelt_ist_frei(quelle):
    assert verstoesse(quelle, "src/beispiel.py", erlaubt={}) == []


def test_selbstnachweis_erlaubter_eintrag_besteht():
    erlaubt = {("src/beispiel.py", "hourly_metrics"):
               ("Selbstnachweis: befristete Ausnahme", date(2099, 1, 1))}
    assert verstoesse("d.get('hourly_metrics')\n", "src/beispiel.py", erlaubt=erlaubt) == []


def test_selbstnachweis_abgelaufener_eintrag_faellt():
    erlaubt = {("src/beispiel.py", "hourly_metrics"):
               ("Selbstnachweis: abgelaufene Ausnahme", date(2000, 1, 1))}
    assert verstoesse("d.get('hourly_metrics')\n", "src/beispiel.py", erlaubt=erlaubt)


def test_selbstnachweis_zu_kurzer_grund_wird_abgelehnt():
    erlaubt = {("src/beispiel.py", "hourly_metrics"): ("zu kurz", date(2099, 1, 1))}
    assert verstoesse("d.get('hourly_metrics')\n", "src/beispiel.py", erlaubt=erlaubt)


def test_selbstnachweis_andere_namen_und_texte_sind_frei():
    quelle = ("v = rc.outlook_reports\n"
              "'''Doku: show_outlook ist entfallen.'''\n"
              "d.get('placements')\n")
    assert verstoesse(quelle, "src/beispiel.py", erlaubt={}) == []


# ---------------------------------------------------------------------------
# #3829 (Scheibe A von #3260 Schritt 6): gesperrte Funktions-/Modulnamen
# SPEC: docs/specs/modules/feat_3829_winner_score_entfernen.md, AC-4.
# Nur eindeutige Namen; die Alltagswoerter ``score``/``winner`` bleiben frei
# (``winner`` ist in ``sms_trip.py`` eine fachfremde lokale Variable). Dass die
# Antwortfelder fehlen, belegt der Verhaltenstest AC-1.
# ---------------------------------------------------------------------------

#: Entfernte Funktionen/Module, die nicht zurueckkehren duerfen (#3829).
GESPERRTE_NAMEN = frozenset({"calculate_score", "comparison_scoring"})
_GESPERRT_TEXT = re.compile(r"\b(" + "|".join(sorted(GESPERRTE_NAMEN)) + r")\b")


def gesperrte_verstoesse(quelltext: str, datei: str) -> list[str]:
    """Import, Aufruf, Definition oder Attributzugriff eines gesperrten Namens
    (per AST) sowie jede Nennung in Code-Zeilen ausserhalb von Kommentaren."""
    treffer: set[tuple[int, str]] = set()
    for k in ast.walk(ast.parse(quelltext)):
        namen: list[str] = []
        if isinstance(k, ast.ImportFrom):
            namen = [*(k.module or "").split("."), *(a.name for a in k.names)]
        elif isinstance(k, ast.Import):
            namen = [teil for a in k.names for teil in a.name.split(".")]
        elif isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef)):
            namen = [k.name]
        elif isinstance(k, ast.Name):
            namen = [k.id]
        elif isinstance(k, ast.Attribute):
            namen = [k.attr]
        treffer |= {(k.lineno, n) for n in namen if n in GESPERRTE_NAMEN}
    for nr, zeile in enumerate(quelltext.splitlines(), start=1):
        code = zeile.split("#", 1)[0]
        treffer |= {(nr, m.group(1)) for m in _GESPERRT_TEXT.finditer(code)}
    return [f"{datei}:{z}: {n}" for z, n in sorted(treffer)]


def test_ac4_modul_comparison_scoring_existiert_nicht():
    modul = WURZEL / "src" / "services" / "comparison_scoring.py"
    assert not modul.exists(), f"{_rel(modul)} ist tot (kein Aufrufer) und muss entfallen (#3829)"


def test_ac4_kein_backend_code_nennt_calculate_score_oder_das_modul():
    funde = [f for p in _python_dateien()
             for f in gesperrte_verstoesse(p.read_text(encoding="utf-8"), _rel(p))]
    assert not funde, "Entfernte Namen kehren zurueck (#3829):\n" + "\n".join(funde)


@pytest.mark.parametrize("quelle", [
    "from services.comparison_scoring import calculate_score\n",
    "import services.comparison_scoring\n",
    "from services import comparison_scoring\n",
    "s = calculate_score(m)\n",
    "def calculate_score(m):\n    return 0\n",
    "x = mod.calculate_score\n",
    "importlib.import_module('services.comparison_scoring')\n",
])
def test_selbstnachweis_gesperrter_name_wird_erkannt(quelle):
    assert gesperrte_verstoesse(quelle, "src/beispiel.py"), quelle


@pytest.mark.parametrize("quelle", [
    "score = 3\nwinner = 'rain'\n",
    "# calculate_score ist mit #3829 entfallen\n",
    "d['score'] = berechne_wert(x)\n",
])
def test_selbstnachweis_alltagsnamen_und_kommentare_sind_frei(quelle):
    assert gesperrte_verstoesse(quelle, "src/beispiel.py") == [], quelle


def test_selbstnachweis_4022_go_json_tag_top_ort_wird_erkannt():
    """#4022 AC-5: kehrt das Feld als Go-JSON-Tag zurueck, schlaegt der Waechter an."""
    quelle = ('type ComparePreset struct {\n'
              '\tTopOrtLetzterVersand *string `json:"top_ort_letzter_versand,omitempty"`\n'
              '}\n')
    funde = go_verstoesse(quelle, "internal/model/compare_preset.go", erlaubt={})
    assert funde == ["internal/model/compare_preset.go:2: top_ort_letzter_versand"], funde
