# doc-compliance-test
"""
Backend-Test-Hygiene-Compliance-Gate (Issue #765).

Dieser Test prüft die TEST-ARTEFAKTE selbst — nicht Produkt-Verhalten. Er ist
nach der dokumentierten CLAUDE.md-Ausnahme als `# doc-compliance-test` markiert
und verhindert Regress des Backend-Datei-Inhalt-Anti-Patterns: Backend-Tests,
die echten Produkt-Quelltext (`.py`/`.go` unter `src/`/`api/`/`internal/`/`cmd/`)
via `read_text()` oder grep/rg-Subprozess lesen und auf Code-Strings asserten
statt auf tatsächliches Verhalten.

RED (vor Sweep): die 14 #765-Offender lesen Produkt-`.py`/`.go`-Quelltext.
GREEN (nach Sweep): kein Produkt-Quelltext-Read mehr (Source-Asserts entfernt,
auf echtes Verhalten umgestellt, oder Datei gelöscht).

CLAUDE.md: "Dateiinhalt-Checks sind VERBOTEN" + Ausnahme für Workflow-/Test-
Artefakt-Compliance-Tests (`# doc-compliance-test`).

Bypass-Schutz (AC-4): Die Markierung `# doc-compliance-test` rechtfertigt nur
Reads von Doku/Tooling/Workflow-/Runtime-Daten — NIEMALS von Produkt-`.py`/`.go`.
Auch ein als Compliance markierter Test wird geflaggt, wenn er Produkt-Quelltext
liest. Deshalb nimmt das Gate NUR sich selbst und das #754-Vorbild aus.

Erkennung via echter Pfad-Auflösung (nicht naiver Datei-Namen-Substring):
String-Literale, relative Pfade und `pathlib`-Joins werden gegen die Repo-Root
aufgelöst und gegen `.exists()` + Produkt-Root + `.py`/`.go`-Endung geprüft.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
_TESTS = _REPO / "tests"

# Produkt-Quelltext-Wurzeln (relativ zur Repo-Root). Nur Reads von Dateien
# UNTER diesen Pfaden mit Endung .py/.go gelten als Verstoß.
_PRODUCT_ROOTS = ("src", "api", "internal", "cmd")
_PRODUCT_SUFFIXES = (".py", ".go")

# Diese Dateien sind selbst Compliance-Gates (lesen Test-Artefakte / Pfade als
# Daten, nicht Produkt-Quelltext) und werden vom Scan ausgenommen.
_SELF_EXEMPT = {
    "test_765_backend_hygiene_compliance.py",
    "test_754_755_test_hygiene_compliance.py",
    # #1208 AC-3 (PO-Freigabe 2026-07-11): Struktur-Gate liest Produkt-Quelltext
    # als DATEN fuer eine AST-Strukturregel (kein Verhaltensnachweis) — gleiche
    # Werkzeug-Klasse wie die beiden Gates oben. Spec:
    # docs/specs/modules/report_config_resolver.md
    "test_report_config_scheduler_structure.py",
    # #1207 AC-2: AST-Strukturregel auf dispatch_orchestrator.py (Produkt-Quelltext
    # als DATEN, kein Verhaltensnachweis; # doc-compliance-test) — gleiche
    # Werkzeug-Klasse wie test_report_config_scheduler_structure.py.
    # Spec: docs/specs/modules/dispatch_orchestrator.md
    "test_dispatch_orchestrator.py",
    # #1406 Scheibe B AC-7: Paritaets-Waechter liest die drei Vergleichs-Renderer
    # als DATEN fuer eine AST-Strukturregel (importiert der Vergleich die
    # Trip-Orchestrierung?) — kein Verhaltensnachweis auf Code-Strings, gleiche
    # Werkzeug-Klasse wie die beiden Gates darueber; # doc-compliance-test.
    # Spec: docs/specs/modules/feat_1406b_stundenverlauf_katalog.md
    "test_compare_hourly_trip_parity.py",
    # --- #1466 AP4 (2026-08-02) ---------------------------------------------
    # #1342: Drift-Waechter api_contract.md <-> Go. Liest router.go und die
    # Model-Structs als DATEN fuer eine Inventar-Regel (steht jede registrierte
    # Route / jedes json-Tag in der Doku?) — kein Verhaltensnachweis auf
    # Code-Strings. Traegt # doc-compliance-test seit seiner Einfuehrung;
    # gleiche Werkzeug-Klasse wie die Gates darueber.
    "test_api_contract_drift.py",
    # #1337: Inventar-Drift-Waechter Python <-> Go. Liest
    # internal/egress/inventory.go als DATEN, um die Go-Hostliste gegen die
    # per echtem Import geladene Python-Liste zu stellen. Ein Go-Inventar ist
    # aus Python nur als Text erreichbar (kein Go-Toolchain-Aufruf im
    # Kernlauf); geprueft wird Deckungsgleichheit zweier Listen, nicht das
    # Vorkommen eines Code-Strings. Spec: docs/specs/modules/egress_guard_go.md
    "test_egress_inventory_drift.py",
    # #1364: user_id-Muster-Paritaet Python <-> Go. Liest
    # internal/handler/passkey.go als DATEN, um das Go-Registrierungsmuster
    # gegen app.loader.VALID_USER_ID_RE zu stellen (Go aus Python nur als
    # Text erreichbar) — gleiche Werkzeug-Klasse wie
    # test_egress_inventory_drift.py; # doc-compliance-test.
    "test_user_id_pattern_parity.py",
    # #2163 S2 AC-13..15: Drift-Ratsche .env.tpl. Liest
    # internal/config/config.go als DATEN (envconfig-Struct-Tags), um die
    # Secret-Liste abzuleiten (Go aus Python nur als Text erreichbar) —
    # gleiche Werkzeug-Klasse wie test_user_id_pattern_parity.py;
    # # doc-compliance-test. Spec: docs/specs/modules/auth_haertung_python_2163.md
    "test_env_tpl_secret_drift.py",
    # #1412 S2a: Empfaenger-Regelwerk-Paritaet Python <-> Go. Zwei
    # Strukturregeln auf Quelltext-als-Daten — die Konstantenmengen aus
    # internal/mail/sender.go (Go aus Python nur als Text erreichbar) und eine
    # AST-Verzweigungsratsche auf der Guard-Region in
    # src/output/channels/email.py. Der Verhaltensteil desselben Laeufers ruft
    # den echten Guard auf (Sentinel statt SMTP) und haengt an keinem
    # Dateiinhalt. Spec: docs/specs/modules/fix_1412_s2a_regelwerk_paritaet.md
    "test_mail_recipient_parity.py",
    # #1435 E5 AC-8: Doku-Konsistenz-Waechter liest die Kommentare in
    # internal/model/trip.go und src/services/weather_change_detection.py als
    # DATEN, um zu pruefen, dass sie den tatsaechlichen Generierungs-
    # Mechanismus (Katalog-ID -> AlertMetric-Zuordnung als Single Source of
    # Truth) korrekt beschreiben — kein Verhaltensnachweis auf Code-Strings,
    # gleiche Werkzeug-Klasse wie test_api_contract_drift.py /
    # test_egress_inventory_drift.py; # doc-compliance-test.
    # Spec: docs/specs/modules/fix_1435_e5_alert_mapping_unify.md
    "test_alert_metric_mapping_parity.py",
    # #1717 S3 AC-11 (Tech-Lead-Freigabe 2026-08-11): Frist-Drift-Waechter der
    # gelernten Premium-SMS-Rueckadresse. Liest internal/model/premium_sms.go
    # als DATEN, um die Go-Konstante PremiumSmsReplyTTL gegen das per echtem
    # Import geladene PREMIUM_SMS_REPLY_TTL (src/output/channels/premium_sms.py)
    # zu stellen — eine Go-Konstante ist aus Python nur als Text erreichbar
    # (kein Go-Toolchain-Aufruf im Kernlauf). Geprueft wird Deckungsgleichheit
    # zweier Fristen, nicht das Vorkommen eines Code-Strings; gleiche
    # Werkzeug-Klasse wie test_egress_inventory_drift.py, traegt
    # # doc-compliance-test seit seiner Einfuehrung.
    # Berechtigung endet mit der Doppelung: sobald die Frist nur noch an EINER
    # Stelle deklariert ist (Go-Ableitung oder Python-Sendepfad faellt weg),
    # gehoert dieser Eintrag wieder raus.
    # Spec: docs/specs/modules/feat_1717_s3_premium_sms_ui.md
    "test_premium_sms_ttl_drift.py",
    # #1848 Scheibe C AC-5 (Tech-Lead-Freigabe 2026-08-19): Kommentar-Waechter
    # liest die Kommentare in src/app/metric_catalog.py als DATEN, um per AST
    # zu pruefen, ob die dort genannten Funktionsnamen im Code tatsaechlich
    # aufloesbar sind — kein Verhaltensnachweis auf Code-Strings, gleiche
    # Werkzeug-Klasse wie test_alert_metric_mapping_parity.py (#1435 E5 AC-8),
    # der ebenfalls Kommentare in Produkt-Python gegen den echten Mechanismus
    # stellt. Nachweisbarer Fang: der Test fand den toten Namen
    # `_collect_hiking_window_dps()`, der 4x in Kommentaren stand und auf
    # keine existierende Funktion zeigte (korrekt ist
    # `build_day_window_points()`, seit #3091).
    # Pruefdatum: 2026-11-17 — kein weiterer nachweisbarer Fang bis dahin =>
    # Eintrag zurueckbauen (Regel-Budget, CLAUDE.md "Backlog & Nebenbefunde").
    # Spec: docs/specs/modules/feat_1848_c_waechter_gehzeit_trip_exklusiv.md
    "test_gehzeit_metriken_bleiben_trip_exklusiv.py",
    # #2151 Scheibe A AC-8..AC-11: AST-Struktur-Waechter gegen stille
    # user_id-Default-Rueckfaelle ("default") in api/, src/ (Ratsche) und den
    # Inbound-Readern. Liest Produkt-Quelltext als DATEN fuer eine
    # AST-Strukturregel, kein Verhaltensnachweis auf Code-Strings; gleiche
    # Werkzeug-Klasse wie test_report_config_scheduler_structure.py;
    # # doc-compliance-test.
    # Spec: docs/specs/modules/fix_2151_default_fallbacks_scheibe_a.md
    "test_user_id_default_guard.py",
    # #2674 (Epic #2644, ADR-0104 Nr. 8): i18n-Ratsche Python. Liest Produkt-
    # Quelltext als DATEN fuer eine AST-Strukturregel (String-Literale mit
    # Umlaut/Signalwort ausserhalb von t()/Docstrings/# i18n-log), kein
    # Verhaltensnachweis auf Code-Strings; gleiche Werkzeug-Klasse wie die
    # Ratschen Frontend (S4) und Go (G5); # doc-compliance-test.
    # Pruefdatum 2027-01-28 (gates_und_ratschen.md, Regel-Budget).
    # Spec: docs/specs/modules/i18n_p11_api_meldungen_ratsche_2674.md
    "test_i18n_keine_hartkodierten_nutzertexte_python.py",
    # #2794 S3a AC-23: Drift-Waechter Python <-> Go fuer die Namen der 7
    # Systemvorlagen. Liest internal/handler/metric_preset.go als DATEN (Liste
    # systemVorlagenNamen) und vergleicht sie mit WEATHER_TEMPLATES aus dem
    # echten Import; das Duplikat-Verhalten selbst pruefen die Go-Handler-Tests.
    # Gleiche Werkzeug-Klasse wie test_premium_sms_ttl_drift.py; # doc-compliance-test.
    # Berechtigung endet mit der Doppelung (Go-Liste aus Python abgeleitet).
    # Spec: docs/specs/modules/feat_2794_s3a_reiter_wetter.md
    "test_systemvorlagen_namen_drift.py",
}
# #1408 F005 / #1469: `test_validator_log_unique_filenames.py` stand hier als
# ausdruecklicher FEHLALARM-Eintrag, weil `_collect_listed_product_paths()`
# jedes Listen-/Tupel-Literal erntete. Seit die Heuristik nur homogene
# Pfadlisten erntet, ist die Datei ohne Ausnahme konform — Eintrag entfernt,
# damit ein echter Quelltext-Zugriff dort wieder gefangen wird
# (Regressionstests: tests/unit/test_hygiene_gate_path_harvest.py).


def _iter_test_files() -> list[Path]:
    return sorted(
        p
        for p in _TESTS.rglob("*.py")
        if p.is_file() and p.name not in _SELF_EXEMPT
    )


def _resolve_product_path(raw: str) -> Path | None:
    """Löst einen rohen Pfad-String gegen die Repo-Root auf.

    Erkennt absolute, repo-relative und `../..`-relative Pfade. Gibt den
    aufgelösten Pfad zurück, wenn er ein existierender Produkt-`.py`/`.go`
    unter einer Produkt-Wurzel ist — sonst None.
    """
    raw = raw.strip().strip("/")
    if not raw:
        return None
    if not raw.endswith(_PRODUCT_SUFFIXES):
        return None
    # Normalisiere `./` und `../` weg — wir prüfen ohnehin gegen Root.
    parts = [
        seg
        for seg in raw.replace("\\", "/").split("/")
        if seg not in ("", ".", "..")
    ]
    if not parts:
        return None
    # Pfad muss unter einer Produkt-Wurzel beginnen ODER eine Produkt-Wurzel
    # als Teilsegment enthalten (z.B. aus parents[2] / "src" / ...).
    if parts[0] not in _PRODUCT_ROOTS:
        idx = next(
            (i for i, seg in enumerate(parts) if seg in _PRODUCT_ROOTS), None
        )
        if idx is None:
            return None
        parts = parts[idx:]
    candidate = _REPO.joinpath(*parts)
    if candidate.exists() and candidate.is_file():
        return candidate
    return None


# --- AST-basierte Sammlung von Pfad-Strings je Modul -----------------------

def _collect_string_constants(tree: ast.AST) -> list[str]:
    """Alle String-Konstanten im Modul (für Join-Rekonstruktion)."""
    out: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append(node.value)
    return out


def _flatten_path_expr(node: ast.AST) -> list[str] | None:
    """Löst einen `a / "b" / "c"`-BinOp- oder `Path("src/...")`-Ausdruck auf.

    Gibt die String-Segment-Liste zurück (Variablen-/Attribut-Wurzeln werden
    ignoriert, nur String-Segmente zählen) oder None, wenn keine Segmente.
    """
    segments: list[str] = []

    def walk(n: ast.AST) -> None:
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            walk(n.left)
            walk(n.right)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            for piece in n.value.replace("\\", "/").split("/"):
                if piece:
                    segments.append(piece)
        elif isinstance(n, ast.Call):
            # z.B. Path("src/...") — String-Argumente einsammeln.
            for arg in getattr(n, "args", []):
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    for piece in arg.value.replace("\\", "/").split("/"):
                        if piece:
                            segments.append(piece)
        # Name-/Attribute-Wurzeln (REPO, Path(__file__).parents[2]...) ignoriert.

    walk(node)
    return segments or None


def _module_path_assignments(tree: ast.AST) -> dict:
    """Map: Variablenname -> aufgelöster Pfad-Segment-String.

    Erfasst `FOO = REPO / "src" / "..."`-Zuweisungen, damit ein späterer
    `FOO.read_text()` auf den Pfad zurückgeführt werden kann.
    """
    assignments: dict = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            segs = _flatten_path_expr(node.value)
            if segs:
                joined = "/".join(segs)
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assignments[target.id] = joined
    return assignments


def _collect_listed_product_paths(tree: ast.AST) -> set[str]:
    """Produkt-Pfade aus HOMOGENEN Pfadlisten (z.B. `FILES = [REPO/"src/...", ...]`).

    Deckt das `for f in FILES: f.read_text()`-Muster ab, bei dem das
    read_text-Ziel eine Schleifenvariable ist und nicht direkt auflösbar.

    Geerntet wird ein List-/Tuple-Literal nur, wenn JEDES Element zu einem
    existierenden Produkt-Pfad auflöst (#1469): Gemischte Literale — etwa
    parametrize-Fälle, die Produktpfade als reine Namensdaten neben anderen
    Werten führen — sind keine Dateilisten und lösten vorher Fehlalarme aus,
    sobald irgendwo in der Datei ein nicht auflösbares read_text()-Ziel stand.
    """
    listed: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.List, ast.Tuple)) or not node.elts:
            continue
        resolved_elts: list[Path] = []
        for elt in node.elts:
            segs = _flatten_path_expr(elt)
            resolved = _resolve_product_path("/".join(segs)) if segs else None
            if resolved is None:
                resolved_elts = []
                break
            resolved_elts.append(resolved)
        for resolved in resolved_elts:
            listed.add(str(resolved.relative_to(_REPO)))
    return listed


def _read_text_targets(tree: ast.AST, assignments: dict) -> tuple[set[str], bool]:
    """Produkt-Pfade aus `<expr>.read_text(...)` + Flag für nicht-auflösbare Ziele.

    Rückgabe: (aufgelöste Produkt-Pfade, hat_unaufgelöstes_read_text_ziel).
    Letzteres signalisiert ein `for f in FILES: f.read_text()`-Muster, dessen
    Pfade aus den List-Literalen rekonstruiert werden müssen.
    """
    hits: set[str] = set()
    unresolved = False
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "read_text"
        ):
            continue
        target = node.func.value
        # 1) target ist eine Modul-Variable mit aufgelöstem Pfad.
        if isinstance(target, ast.Name) and target.id in assignments:
            resolved = _resolve_product_path(assignments[target.id])
            if resolved:
                hits.add(str(resolved.relative_to(_REPO)))
                continue
        # 2) target ist ein inline Path-Join / Path("...")-Ausdruck.
        segs = _flatten_path_expr(target)
        if segs:
            resolved = _resolve_product_path("/".join(segs))
            if resolved:
                hits.add(str(resolved.relative_to(_REPO)))
                continue
        # 3) target ist eine Schleifenvariable / nicht direkt auflösbar.
        unresolved = True
    return hits, unresolved


def _find_product_reads(path: Path) -> list[str]:
    """Findet alle Produkt-`.py`/`.go`-Quelltext-Reads in einer Test-Datei.

    Deckt ab:
      1) `<expr>.read_text(...)` — Ziel-Expr wird zu Pfad aufgelöst
         (Path-Join, String-Literal, oder Modul-Variable).
      2) grep/rg `--include=*.py|*.go` / `--glob=*.py|*.go` Subprozesse, die
         einen Produkt-Pfad-String als Argument tragen.

    Gibt die Liste der gelesenen Produkt-Pfade (relativ zur Repo-Root) zurück.
    """
    src = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []

    assignments = _module_path_assignments(tree)
    hits, has_unresolved_read = _read_text_targets(tree, assignments)

    # `for f in FILES: f.read_text()` — Pfade aus List-/Tuple-Literalen, wenn
    # mind. ein read_text-Ziel eine nicht-auflösbare Schleifenvariable war.
    if has_unresolved_read:
        hits |= _collect_listed_product_paths(tree)

    # grep/rg-Subprozesse auf Produkt-Quelltext: nur, wenn der Scan einen
    # Produkt-`.py`/`.go`-Glob auf eine konkrete Produkt-Datei richtet.
    has_source_glob = bool(
        re.search(
            r"""--include=['"*]?\*\.(py|go)\b|--glob=['"*]?\*\.(py|go)\b""",
            src,
        )
    )
    if has_source_glob:
        for literal in _collect_string_constants(tree):
            resolved = _resolve_product_path(literal)
            if resolved:
                hits.add(str(resolved.relative_to(_REPO)))

    return sorted(hits)


# Vorab-Scan, damit die Parametrisierung jede Test-Datei einzeln prüft.
_ALL_TEST_FILES = [str(p.relative_to(_REPO)) for p in _iter_test_files()]


@pytest.mark.parametrize("rel_path", _ALL_TEST_FILES)
def test_765_no_product_source_read(rel_path: str) -> None:
    """Jede Test-Datei: kein read_text()/grep auf Produkt-`.py`/`.go`-Quelltext."""
    path = _REPO / rel_path
    if not path.exists():
        return  # Datei gelöscht → konform.
    reads = _find_product_reads(path)
    assert not reads, (
        f"{rel_path} liest Produkt-Quelltext {reads!r} via read_text()/grep "
        f"und assertet auf Code-Strings statt Verhalten "
        f"(CLAUDE.md: Dateiinhalt-Checks sind VERBOTEN). Source-Asserts "
        f"entfernen (behaviorale behalten), auf echten Verhaltenstest "
        f"umstellen, oder Datei löschen (wenn anderswo gedeckt)."
    )
