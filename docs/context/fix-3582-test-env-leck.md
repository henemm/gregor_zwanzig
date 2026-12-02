# Context: fix-3582-test-env-leck (Issue #3582)

## Request Summary
Im lokalen Offline-Volllauf (`-n 2 --dist loadgroup`) wackeln vier Tests, die isoliert grün sind:
Inbound-Golden-Fall `weitere` (de/None/en) und die Live-Optin-Tests aus `test_issue_1014_live_optin.py`.

## Root Cause (belegt)
### A — Golden `weitere`: Umgebungs-Leck beim Einsammeln
- Abweichung an Byte 4542 von `tests/golden/inbound/weitere.de.txt`: `.` statt `:` nach
  „Spalten-Konfiguration ist nur im Trip-Editor möglich“.
- `src/services/trip_command_processor.py:2953-2959` wählt `antwort.spalten.text_host`
  („…möglich:\n{host}“, `src/i18n/messages/de/inbound.json:63`), sobald
  `resolve_public_host(Settings())` einen Host liefert, also wenn `GZ_PUBLIC_HOST` in `os.environ` steht.
- Acht Testdateien schreiben beim **Import** (= beim Einsammeln, auch wenn per Marker deselektiert)
  .env-Werte dauerhaft per `os.environ.setdefault` / `load_dotenv` nach `os.environ`:
  - `tests/tdd/test_issue_1007_heute_voll_briefing.py:70` (`/home/hem/gregor_zwanzig/.env`)
  - `tests/tdd/test_issue_1009_1019_inbound_robustness.py:115` (dto.; Skip-Gate `_EMAIL_CREDS_PRESENT` Z.118 liest Env beim Import)
  - `tests/tdd/test_issue_1012_no_data_guard.py:106-107` (Worktree-.env + Haupt-.env)
  - `tests/tdd/test_issue_1113_partial_outage_guard.py:97-98` (dto.)
  - `tests/tdd/test_issue_1147_resend_recipient_invariant.py:71`
  - `tests/tdd/test_issue_576_token_values.py`, `tests/tdd/test_issue_577_atoms_values.py:18-23` (`.claude/validator.env`)
  - `tests/e2e/test_e2e_friendly_format_config.py:30` (`load_dotenv`)
- Auf dem Server enthält `/home/hem/gregor_zwanzig/.env` `GZ_PUBLIC_HOST` (und Prod-Telegram-Werte).
  Landet eine dieser Dateien im selben xdist-Worker vor dem Golden-Test, kippt der Text. Isoliert kein Leck → grün.
  CI hat keine .env → grün. Auf diesem Mac (imacm4) fehlen die Server-Pfade, daher hier nicht direkt nachstellbar.
- Gleiche Fehlerklasse wurde in #1196 („Klasse B“) für `load_dotenv` auf Modulebene schon behoben
  (`tests/conftest.py:25-70`, Fixture `dotenv_env`); diese acht Dateien sind übrig geblieben.

### B — Live-Optin: Zeitlimit
- `tests/tdd/test_issue_1014_live_optin.py:130-140` startet Subprozess-pytest über 6 Live-Dateien mit
  `timeout=240`, `:189-203` mit `timeout=60`; der globale pytest-timeout ist 30 s (`pyproject.toml:72`) → unter Last Abbruch.
- `test_with_optin_gate_returns_true_and_sources_env` (`:161`) läuft nur auf dem Server; der Vorbelegungs-Wächter in
  `tests/tdd/_telegram_live_fixture.py:170-176` bricht ab, wenn geleakte Prod-Telegram-Werte (Klasse A) in `os.environ` stehen.
  Im Volllauf also ebenfalls eine Folge von A.

## Related Files
- `tests/conftest.py` (Plugin-Registrierung `pytest_plugins = ["_loopback_port_guard"]`, Fixture `dotenv_env`)
- `tests/_loopback_port_guard.py` (Vorbild für ein eigenes pytest-Plugin-Modul)
- die acht Dateien oben, `tests/tdd/test_issue_1014_live_optin.py`
- `docs/reference/gates_und_ratschen.md:383` (Timeout-Anhebung nur per `@pytest.mark.timeout(N)` mit Begründung)

## Existing Patterns
- Env-Änderungen in Tests nur mit Rückbau (`monkeypatch`, `pytest.MonkeyPatch()` + `undo()`).
- Plugin-Module unter `tests/_*.py`, registriert über `pytest_plugins`.

## Lösungsrichtung (für /20-analyse)
Zentraler Wächter statt acht Einzel-Edits: Hookwrapper um das Einsammeln jedes Testmoduls merkt sich die
Env-Differenz, setzt `os.environ` sofort zurück und wendet die Werte nur während der Tests **dieses** Moduls
wieder an (modul-scoped autouse, `MonkeyPatch.undo()` am Modulende). Die acht Dateien bleiben unverändert,
künftige Leck-Dateien sind automatisch abgedeckt. Plus `@pytest.mark.timeout` für die zwei Subprozess-Tests.

## Risks
- Skip-Gates, die beim Import Env lesen (1009/1019), sehen die Werte weiterhin → Verhalten unverändert.
- conftest selbst setzt beim Import `GZ_CORE_SHARED_SECRET` (`tests/conftest.py:111`) — liegt vor dem Modul-Einsammeln, nicht betroffen.
- xdist: jeder Worker sammelt selbst ein → Wächter wirkt je Prozess.

## Analysis

**Type:** Bugfix (Testsuite, kein Produktcode)

### Affected Files (Change Type)
| Datei | Änderung |
|---|---|
| `tests/_env_sammel_waechter.py` | CREATE — Test-Plugin: Wrapper um `pytest_make_collect_report` (nur `pytest.Module`), Env-Differenz vor/nach Import festhalten (neu, geändert, gelöscht; Schlüssel `collector.nodeid`), in `finally` gezielt zurücksetzen (kein `clear()`); autouse-Fixture `scope="module"` wendet die Differenz per `pytest.MonkeyPatch()` nur für dieses Modul an, `undo()` am Ende (~60 LoC) |
| `tests/conftest.py:22` | MODIFY — `pytest_plugins` um `"_env_sammel_waechter"` ergänzen |
| `tests/tdd/test_issue_1014_live_optin.py` | MODIFY — `@pytest.mark.timeout(300)` an `:130` (Subprozess 240 s), `@pytest.mark.timeout(90)` an `:189` (Subprozess 60 s), je mit Begründung |
| `tests/tdd/test_env_sammel_waechter.py` | CREATE — RED-Test: echter Subprozess-Testlauf in `tmp_path` mit Sonden-Modulen, Positivkontrolle ohne Plugin (~70 LoC) |

Die acht Leck-Dateien bleiben unverändert.

### Scope / Risk
4 Dateien, ~140 LoC. Risiko niedrig bis mittel (Test-Infrastruktur, wirkt auf jeden Testlauf). Version 9.2.0: Modul-Import liegt verlässlich im Fenster von `pytest_make_collect_report` (`_pytest/python.py:580-589`, `_pytest/runner.py:388ff`). conftest-/Fixture-Env-Setzungen (`tests/conftest.py:88-95,111,687,1055`) liegen außerhalb des Fensters, nicht betroffen. Import-zeitliche Skip-Gates (1009:118, 1147:584) sehen die Werte weiter. String-`skipif` in den acht Dateien: keine.
Restrisiko: ein Test hängt unbeabsichtigt von einem Leck-Wert eines Fremdmoduls ab; zeigt der Offline-Volllauf in Phase 6.

### Technical Approach
Variante A (zentraler Wächter). Verworfen: B = acht Dateien einzeln umbauen (9 Dateien, 120–200 LoC, künftige Lecks ungeschützt, Skip-Gates/Modulkonstanten 576/577 brauchen Sonderbehandlung); C = nur Timeout-Marker (löst Golden nicht).

### RED-Test-Fälle
1. Modul setzt beim Import `GZ_LECK_SONDE` → im eigenen Modul sichtbar, im Folgemodul nicht (mit Plugin); ohne Plugin Folgemodul rot (Positivkontrolle).
2. Import-zeitliches `skipif` auf der Sonde sieht den Wert.
3. Vorhandener Schlüssel, beim Import geändert → Folgemodul sieht Ausgangswert.
4. `--collect-only` hinterlässt nichts.

### Open Questions
Keine (keine Produktfrage).
