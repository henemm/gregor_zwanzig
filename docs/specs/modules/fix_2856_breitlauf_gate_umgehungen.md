---
entity_id: fix_2856_breitlauf_gate_umgehungen
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: approved
workflow: fix-2856-breitlauf-gate
version: "1.0"
tags: [gate, tooling]
---

# Breitlauf-Gate: Umgehungen schliessen

## Approval

- [x] Approved (reines Tooling, Tech-Lead-Freigabe nach CLAUDE.md-Rollen)

## Purpose

`broad_test_run_gate.py` (#1477) liess breite Testlaeufe durch, wenn irgendwo ein `.py`-Wort
stand (Wert einer unbekannten Option, Verzeichnis plus Datei), erkannte `python -mpytest`,
`${IFS}` und Runner-Flags vor pytest nicht und lief ohne Plugin gar nicht (Absturz, also
weder Schutz noch pruefbare Tests in CI/Cloud) (#2856).

## Source

- **File:** `.claude/hooks/broad_test_run_gate.py`
- **Identifier:** `_VALUE_OPTIONS`, `_names_concrete_test_files`, `_is_pytest_token`, `_pytest_invocations`, `_args_after`, `main`

> Schicht-Hinweis: reines Tooling, kein Produktivcode.

## Acceptance Criteria

**AC-1:** Given ein Testaufruf, in dem jedes Positionsargument eine Testdatei oder Node-ID ist / When das Gate prueft / Then ist der Aufruf frei, auch mit Wert-Optionen in Leerzeichen-Form und Umleitungen wie `2>&1`.

**AC-2:** Given ein Verzeichnis oder ein Nicht-Testdatei-Argument neben einer Testdatei, oder ein `.py`-Wert einer Wert-Option als einziges Argument / When das Gate prueft / Then blockiert es mit Exit 2.

**AC-3:** Given `python -mpytest`, `py.test`, `${IFS}`, eine angeklebte Expansion oder Runner-Flags vor dem Testaufruf / When das Gate prueft / Then wird der Aufruf erkannt und ohne benannte Dateien blockiert.

**AC-4:** Given `--env-file` oder `PYTEST_ADDOPTS` im Kommando eines Testaufrufs / When das Gate prueft / Then blockiert es, weil die Argumente nicht pruefbar sind.

**AC-5:** Given eine neue Option mit Wert im Parser (Kern, Plugin, conftest) / When der Drift-Test laeuft / Then wird er rot, bis die Option in `_VALUE_OPTIONS` steht; ein Schalter in der Liste macht ihn ebenfalls rot.

**AC-6:** Given kein installiertes Plugin / When der Hook aufgerufen wird / Then liest er stdin selbst und entscheidet wie mit Plugin.

## Adversary-Runde 1 (2026-11-29)

Verdict BROKEN, alle relevanten Funde behoben und als Testfall verankert: Flags mit Wert vor dem
Aufruf (`uv run --python 3.12 --frozen …`, `python -X dev -m …`), Shell mit gebuendelten Flags
(`bash -lc`, `zsh -ic`, `bash --login -c`), `ssh`/`su -c`/`script -c`/`watch`, Globs im Pfadteil
(`tests/*.py`), gebuendelte Kurzflags mit Wert (`-xk foo`, Regression), Paketname hinter `--with`.

## Bekannte Grenzen

- Heredoc-Inhalte werden mitgeprueft (vorbestehend; `import pytest` in einem Heredoc blockt).
- Reine Textvorkommen ausserhalb von Such-Kommandos blocken (`pip install pytest`, `echo pytest`), vorbestehend, fail-closed.
- Node-IDs mit Leerzeichen und `-c`/`-o` mit eigener `addopts` (bewusst).
