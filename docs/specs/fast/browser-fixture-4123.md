---
entity_id: browser_fixture_4123
type: fast
created: 2026-12-28
status: draft
supersedes: []
---

# Mini-Spec: Ein gemeinsamer Browser je Testlauf (#4123)

**Issue #4123**, erster Schritt des Epics #4125; Anlass henemm-infra#1019
(MacBook-WindowServer: je Browserstart bleibt ~1 Mach-Port liegen, Vorrat
~305.000). Mehrteilig: dieser PR liefert Fixture, Zähler und Ratsche; die
Umstellung der Bestandstests folgt in weiteren PRs (Closes-Schlüsselwort
erst im letzten).

## Ist

Rund 24 Python-Testdateien unter `tests/` (`tests/tdd/*`, `tests/test_*waechter.py`,
`tests/test_validator_server.py`, `tests/visual/*`) starten über
`sync_playwright()` / `chromium.launch()` einen eigenen Browser je Test oder
Modul. Es gibt keinen Zähler und keine Prüfung gegen neue Browserstarts.
Frontend (`@playwright/test`): ein Browser je Worker durch den Runner; ein
loses Hilfsskript (`frontend/_bug320_before_screenshot.mjs`) liegt außerhalb
der Testsuite. Hooks und Skripte (`.claude/hooks`, `scripts/`) sind
Einzelprozesse mit je einem Start und nicht Teil dieses Auftrags.

## Soll (dieser PR)

1. **Gemeinsame Fixture** (`tests/helpers/browser_pool.py`, in `tests/conftest.py`
   eingebunden): `browser` (Chromium) und `browser_fuer(name)` liefern je
   Testlauf bzw. xdist-Worker und Browserart genau einen Browser
   (Modul-Scope, siehe Abweichung); `browser_kontext` (je Test) gibt einen frischen Kontext
   und schließt ihn danach.
2. **Zähler:** jeder `BrowserType.launch`-Aufruf im Testprozess wird gezählt
   (Wrapper, der unverändert durchreicht) mit Browserart und aufrufender
   Datei; `pytest_terminal_summary` druckt „Browserstarts: chromium=N …“, mit
   `BROWSER_START_MAX=<n>` scheitert der Lauf, wenn eine Browserart mehr als
   n-mal gestartet wurde.
3. **Ratsche** (`tests/test_browser_start_ratsche.py`): Testdateien mit
   direktem Browserstart (`.launch(`, `sync_playwright`) stehen in
   `tests/browser_start_ausnahmen.txt`; eine neue Datei außerhalb der Liste
   scheitert, eine Datei auf der Liste ohne Browserstart scheitert ebenfalls
   (Liste kann nur schrumpfen). Ausgangsstand: alle heutigen Dateien.

## Abweichung vom Entwurf (28.12., Befund aus CI bei der Umstellung)

Die Fixtures gelten je **Testdatei** (Modul-Scope), nicht je Lauf: Ein
gestartetes Sync-Playwright hält im Haupt-Thread eine laufende asyncio-Schleife
offen. Solange sie lebt, scheitert im selben Prozess jedes `asyncio.run` und
jedes andere `sync_playwright()` (CI-Lauf mit Session-Scope: 66 Tests rot,
darunter `test_core_auth_host_header` und alle Validator-Tests aus
`.claude/hooks`). Mit Modul-Scope endet Playwright mit der Testdatei.
Folge: je Testdatei ein Browser statt je Test (CI-Zähler vorher 84 Starts).

- **AC-6:** Given eine Testdatei mit `browser` und danach eine Datei mit `asyncio.run` und eigenem `sync_playwright()`, When beide im selben Prozess laufen, Then sind alle grün.

## Nicht in diesem PR

Umstellung der Bestandstests (Folge-PRs, je ≤5 Dateien, Liste schrumpft; Reihenfolge nach den meisten gemessenen Browserstarts zuerst, Leitstand t7v 28.12.; Vorab-Näherung nach Startstellen: test_issue_675, _692, test_bundle_d_785, test_bug305, _727, test_794 …; maßgeblich ist der Zähler aus diesem PR),
Frontend-Hilfsskript, Hooks/Skripte, Nachmessung am MacBook (Infra).

## Acceptance Criteria

- **AC-1:** Given zwei Tests im selben Lauf, die `browser` anfordern, When beide laufen, Then ist es dasselbe Browser-Objekt und der Zähler zeigt genau einen Chromium-Start.
- **AC-2:** Given ein Test mit `browser_kontext`, When er endet, Then ist sein Kontext geschlossen und der nächste Test bekommt einen neuen, leeren Kontext (keine Cookies/Seiten vom Vorgänger).
- **AC-3:** Given ein Testlauf mit Browserstarts, When er endet, Then nennt die Abschlusszeile die Zahl der Starts je Browserart, und bei `BROWSER_START_MAX=1` scheitert der Lauf, sobald eine Art öfter gestartet wurde.
- **AC-4:** Given eine neue Testdatei mit direktem `chromium.launch()` außerhalb der Ausnahmeliste, When die Ratsche läuft, Then scheitert sie mit Dateinamen; ebenso wenn eine gelistete Datei keinen direkten Start mehr enthält.
- **AC-5:** Given der Ausgangsstand, When die Ratsche läuft, Then ist sie grün und die Liste enthält genau die heutigen Dateien mit direktem Browserstart unter `tests/`.

## Scope

Neu: `tests/helpers/browser_pool.py`, `tests/test_browser_start_ratsche.py`,
`tests/test_browser_pool.py`, `tests/browser_start_ausnahmen.txt`; geändert:
`tests/conftest.py` (Einbindung, Terminal-Summary). Kein App-Code, keine neuen
Abhängigkeiten, keine Datenformate, keine Berechtigungen.

## Definition of Done

Alle neuen Tests grün (zuerst rot), betroffene Bestandstests unverändert grün,
PR mit allen CI-Checks grün gemerged, Zwischenstand als Kommentar im Issue,
Folge-PRs (Umstellung in Blöcken bis Liste leer) bleiben offen unter #4123.

## Test Plan

Verhalten in `tests/test_browser_pool.py` (gleiche Instanz, Kontext-Isolation,
Zähler, `BROWSER_START_MAX` über Unterprozess-Lauf mit echtem Chromium);
Ratsche in `tests/test_browser_start_ratsche.py` mit temporärer Testdatei für
beide Richtungen. Browser-Läufe nur auf dem iMac und in CI.
