---
entity_id: env_sammel_waechter_3582
type: bugfix
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: fix-3582-test-env-leck
issue: 3582
tags: [testsuite, pytest-plugin, env-leck]
---

# Env-Sammel-Wächter (Testsuite, Issue #3582)

## Approval

- [ ] Approved

## Purpose

Testmodule, die beim Einsammeln (Import) Umgebungsvariablen setzen (z. B. per `.env`-Laden), verändern dauerhaft `os.environ` und lassen so fremde Tests im selben Prozess wackeln (Inbound-Golden „weitere“, Live-Optin-Test). Ein zentrales pytest-Plugin begrenzt solche Werte auf das jeweilige Modul; zusätzlich bekommen zwei Subprozess-Tests ein ausreichendes Zeitlimit.

## Source

- **File:** `tests/_env_sammel_waechter.py`
- **Identifier:** Hookwrapper `pytest_make_collect_report` (nur `pytest.Module`) und modul-scoped autouse-Fixture

Schicht: ausschließlich Testinfrastruktur (`tests/`), kein Produktcode in `api/`, `src/`, `internal/` oder `frontend/`.

Querschnitts-Prüfpunkte: Trip/Ortsvergleich-Teilung, Mandantentrennung und Kanäle sind nicht betroffen (reine Testinfrastruktur, keine Nutzerdaten, kein Briefing- oder Alarm-Inhalt).

## Estimated Scope

- **LoC:** ~140
- **Files:** 4
- **Effort:** low

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `tests/_env_sammel_waechter.py` | CREATE | Plugin: Env-Differenz (neu, geändert, gelöscht) beim Modul-Import festhalten, sofort zurücksetzen, nur während der Tests dieses Moduls wieder anwenden |
| `tests/conftest.py` | MODIFY | `pytest_plugins` um `"_env_sammel_waechter"` ergänzen |
| `tests/tdd/test_issue_1014_live_optin.py` | MODIFY | `@pytest.mark.timeout(300)` und `@pytest.mark.timeout(90)` mit Begründungskommentar |
| `tests/tdd/test_env_sammel_waechter.py` | CREATE | Tests mit echtem Subprozess-pytest in `tmp_path` |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `tests/_loopback_port_guard.py` | module | Vorbild für ein Plugin-Modul unter `tests/_*.py`, Registrierung via `pytest_plugins` |
| `tests/conftest.py` (`dotenv_env`, #1196) | module | Gleiche Fehlerklasse, früher für `load_dotenv` auf Modulebene behoben |
| pytest 9.2.0 / pytest-timeout | extern | Hook `pytest_make_collect_report`, Marker `timeout` |
| `docs/reference/gates_und_ratschen.md` | doc | Regel: Timeout-Anhebung nur per Marker mit Begründung |

## Implementation Details

Ansatz (Variante A, zentraler Wächter): Ein Hookwrapper um `pytest_make_collect_report` merkt sich für jedes `pytest.Module` den Zustand von `os.environ` vor dem Import und vergleicht danach. Die Differenz wird je Modul (Schlüssel `collector.nodeid`) abgelegt: neue Schlüssel, geänderte Schlüssel mit Ausgangswert, gelöschte Schlüssel mit Ausgangswert. In einem `finally` wird gezielt auf den Ausgangszustand zurückgesetzt (kein `os.environ.clear()`), auch bei Importfehlern.

Eine autouse-Fixture mit `scope="module"` wendet die abgelegte Differenz per `pytest.MonkeyPatch()` an und ruft am Modulende `undo()`. So sehen Tests des Moduls ihre Werte, andere Module nicht.

Import-zeitliche Skip-Bedingungen (`skipif` mit Bool aus `os.environ`) werden während des Imports ausgewertet und bleiben unverändert. Die acht bekannten Leck-Dateien (1007, 1009/1019, 1012, 1113, 1147, 576, 577, `test_e2e_friendly_format_config`) bleiben unverändert; künftige Leck-Dateien sind automatisch abgedeckt. Verworfen: Einzelumbau der acht Dateien (mehr Dateien, künftige Lecks ungeschützt) und reiner Timeout-Marker (löst das Golden-Problem nicht).

Zeitlimit: Die zwei Subprozess-Tests in `test_issue_1014_live_optin.py` (innerer Timeout 240 s bzw. 60 s) erhalten Marker 300 s bzw. 90 s. Der globale 30-s-Timeout in `pyproject.toml` bleibt.

## Expected Behavior

- **Input:** Testlauf (voll, selektiert oder `--collect-only`) mit Modulen, die beim Import `os.environ` ändern.
- **Output:** Jedes Modul sieht seine Import-Env-Werte nur in den eigenen Tests; nach dem Modul gilt wieder der Ausgangszustand.
- **Side effects:** Keine. Produktcode unverändert.

## Acceptance Criteria

- **AC-1:** Given ein Testmodul setzt beim Einsammeln eine Umgebungsvariable / When das Modul und danach ein anderes Modul laufen / Then sieht das Modul die Variable in seinen eigenen Tests, das nachfolgende andere Modul sieht sie nicht.
  - Test: Subprozess-Lauf mit zwei Sondenmodulen; mit Plugin grün, ohne Plugin (Positivkontrolle) sieht das Folgemodul die Variable.

- **AC-2:** Given eine Variable existiert beim Import schon bzw. wird vom Modul beim Import gelöscht / When das Modul geändert oder gelöscht hat und ein anderes Modul danach läuft / Then sieht das andere Modul den ursprünglichen Wert wieder bzw. die gelöschte Variable wieder vorhanden.
  - Test: Subprozess-Lauf mit vorbelegter Sondenvariable; Folgemodul prüft Ausgangswert und Wiederkehr der gelöschten Variable.

- **AC-3:** Given ein Modul wertet beim Import ein `skipif` mit einem Bool aus `os.environ` aus / When die Bedingung die beim Import gesetzte Variable liest / Then sieht die Bedingung den gesetzten Wert unverändert und der Test wird entsprechend übersprungen bzw. ausgeführt.
  - Test: Subprozess-Lauf mit Sondenmodul, dessen `skipif` von der Sonde abhängt; Ergebnis „übersprungen“ bzw. „bestanden“ wie ohne Plugin.

- **AC-4:** Given ein Modul ändert beim Import die Umgebung / When nur eingesammelt wird (`--collect-only`) oder der Import mit einem Fehler abbricht / Then bleibt die Umgebung des Prozesses unverändert, auch nach dem Importfehler.
  - Test: Subprozess-Lauf mit `--collect-only` und einem Sondenmodul mit Importfehler; ein abschließender Hook prüft, dass keine Sondenvariable verblieben ist.

- **AC-5:** Given ein anderes Modul mit `.env`-Laden wurde vorher eingesammelt und setzt `GZ_PUBLIC_HOST` / When der Inbound-Golden-Fall „weitere“ läuft / Then entspricht die Antwort der Golden-Datei (Satzende mit Punkt, kein Host-Zusatz), unabhängig von der Einsammel-Reihenfolge.
  - Test: Subprozess-Lauf mit Sondenmodul, das `GZ_PUBLIC_HOST` beim Import setzt, gefolgt vom echten Golden-Fall `weitere`; Golden-Fall bleibt grün.

- **AC-6:** Given die beiden Subprozess-Tests in `tests/tdd/test_issue_1014_live_optin.py` haben innere Timeouts von 240 s bzw. 60 s / When der Offline-Volllauf unter Last läuft / Then liegt ihr pytest-Zeitlimit mit Begründungskommentar bei 300 s bzw. 90 s, also über dem inneren Timeout, und der globale 30-s-Timeout bleibt für alle anderen Tests bestehen.
  - Test: pytest-Marker beider Tests per Collection-API ausgelesen (Wert größer als innerer Timeout); globaler Timeout in der Projektkonfiguration unverändert 30.

## Scope

In Scope: zentraler Einsammel-Wächter als Test-Plugin, seine Registrierung, zwei Zeitlimit-Marker, ein Testmodul.
Out of Scope: die acht Testdateien, die beim Import `.env` laden (bleiben unverändert), Produktcode, Gate-Config.

## Test Plan

- `tests/tdd/test_env_sammel_waechter.py`: echter Subprozess-Testlauf in `tmp_path` mit Sondenmodulen (AC-1 bis AC-4), Positivkontrolle ohne Plugin (Folgemodul rot); Marker-Prüfung über die Sammel-API für AC-6.
- Gezielter Lauf: `tests/golden/test_inbound_golden.py` zusammen mit einem Sondenmodul, das `GZ_PUBLIC_HOST` beim Import setzt (AC-5), sowie `tests/tdd/test_issue_1014_live_optin.py`.
- Phase 6: sicherer Offline-Volllauf (`-n 2 --dist loadgroup`) grün.

## Definition of Done

- Alle AC-Tests grün, Positivkontrolle belegt das Leck ohne Plugin.
- Sicherer Offline-Volllauf grün; CI (6 Checks) grün.
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe.

## Known Limitations

- Ein Test, der unbeabsichtigt von einem Leck-Wert eines Fremdmoduls abhängt, wird jetzt rot; der Offline-Volllauf (Phase 6) zeigt das.
- Env-Setzungen in conftest und Fixtures liegen außerhalb des Einsammel-Fensters und sind nicht betroffen.
- Auf dem Entwicklungs-Mac fehlen die Server-`.env`-Pfade, das Original-Leck ist dort nur über Sondenmodule nachstellbar.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Testinfrastruktur ohne Wirkung auf Kanäle, Provider, Datenmodell, Auth oder Deploy-Strategie; setzt das bestehende Muster aus #1196 fort.

## Changelog

- 2026-12-01: Initial spec created (Issue #3582)
