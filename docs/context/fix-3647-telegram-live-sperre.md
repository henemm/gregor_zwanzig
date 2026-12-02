# Context: fix-3647-telegram-live-sperre (#3647)

## Request Summary

Der Telegram-Live-Nachweis (`.claude/tools/staging_telegram_live.py`, /e2e-verify Schritt 3c)
scheiterte am 01.12.2026 auf Staging 829a2a8 wiederholt (u. a. `test_ac3…`: „morgen: kein neuer
briefing_log-Eintrag“). Laut Issue-Kommentar (Sitzung #2868, `ps`-Beleg PID 344931) liefen zwei
Sitzungen den Live-Lauf **gleichzeitig** gegen denselben Staging-Checkout und denselben
Fixture-Nutzer `tg-live-e2e`: paralleles Read-Modify-Write bzw. Fixture-Reset löscht
`briefing_log`-Einträge des anderen Laufs. Ein Lauf ohne Überlappung war vollständig grün
(passed=10, Exit 0). Ziel: Werkzeug nimmt eine exklusive Sperre; ein zweiter Start bricht sofort
mit Exit 2 „anderer Live-Lauf aktiv“ ab, statt den ersten zu stören.

## Related Files

| Datei | Rolle |
|---|---|
| `.claude/tools/staging_telegram_live.py` (348 Z.) | Werkzeug; `main()` ab Z. 317: Vorprüfung → HEAD → Fingerabdruck zweiter Nutzer → `_pytest_lauf` → Bericht/Nachweis. Exit 2 = Umgebungsfehler (passende Klasse für „anderer Lauf aktiv“). |
| `tests/tdd/test_staging_telegram_live.py` (716 Z.) | Kern-Tests; Harness `_fake_staging()` (echtes git-Repo) + `_fake_uv()` (echtes ausführbares Ersatz-uv) ab Z. 559 — ideal für einen echten Parallel-Lauf-Test ohne Mock. |
| `.claude/commands/e2e-verify.md` Z. 295–315 | Schritt 3c: Exit-Codes dokumentiert, Exit-2-Bedeutung ergänzen. |
| `docs/reference/gates_und_ratschen.md` Z. 118 | Gate-Doku zum Nachweis. |
| `docs/specs/modules/fix_2541_telegram_live_messskript.md` | Bestehende Spec des Werkzeugs (#2541). |
| `tests/tdd/test_issue_686_telegram_functional_live.py`, `tests/tdd/test_telegram_live_zweisprachig.py` | Live-Tests (nicht zu ändern). |

## Existing Patterns

- `fcntl.flock` ist im Projekt etabliert (`src/services/file_lock.py`, `src/services/briefing_slots.py`, `.claude/hooks/hook_utils.py`).
- Werkzeug-Meldungen via `_melde()` (stderr), Schlusszeile `UMGEBUNGSFEHLER` bei Exit 2.

## Dependencies / Dependents

- Aufrufer: nur /e2e-verify Schritt 3c (Sitzungen auf dem Server, als User `hem`, gemeinsamer Checkout `/home/hem/gregor_zwanzig_staging`).
- `staging_gate.py --write-verdict` liest den Nachweis; unverändert.

## Risks / Offene Punkte für die Analyse

- **Ort der Sperrdatei:** muss für alle Sitzungen identisch sein (also am Staging-Checkout, nicht im Worktree des Aufrufers), darf `git status` des Staging-Checkouts / Deploy nicht stören und nicht nach `data/` (Datenbaum-Wächter #2226). Kandidat: `<staging>/.git/gz-telegram-live.lock`.
- `flock` wird bei Prozessende vom Kernel freigegeben → kein Stale-Lock nach Absturz.
- Direkte `pytest -m live`-Aufrufe am Werkzeug vorbei bleiben ungeschützt (außerhalb Scope; der Nachweis entsteht nur über das Werkzeug).
- Verwandt: #3646 (gleiches Fehlerbild, wahrscheinlich gleiche Ursache).

## Analysis

**Type:** Bug (Prüfwerkzeug, kein Produktcode)

**Root Cause (belegt):**
- `src/services/briefing_log.py:118-136` schreibt gesperrt (`exclusive_lock`) und hat **keine** Eintrags-Obergrenze → parallele Anhänge verlieren nichts; der Log selbst ist nicht die Ursache.
- `tests/tdd/_telegram_live_fixture.py:351-359` (`tg_live_datenwurzel_zuruecksetzen_autouse`, #2813): jeder `real_data_root`-Test setzt nach dem Test `data/users/tg-live-e2e` auf den Stand **vor** dem Test zurück. Läuft ein zweiter Live-Lauf überlappend, setzt dessen Rücksetzen den Baum zurück, während Lauf A zwischen `entries_before` und dem Nachzählen steht (`tests/tdd/test_issue_686_telegram_functional_live.py:211-249`, zählt `len(entries)`) → „kein neuer briefing_log-Eintrag“, mal `heute`, mal `morgen`; ebenso Fixture-/Menü-Errors. Deckt sich mit dem `ps`-Beleg (PID 344931) und dem grünen Lauf ohne Überlappung (passed=10).
- Das Werkzeug `staging_telegram_live.py` hat keinerlei Schutz gegen gleichzeitige Läufe.

**Affected Files:**
| Datei | Change |
|---|---|
| `.claude/tools/staging_telegram_live.py` | MODIFY: exklusive, nicht-blockierende Sperre in `main()` (nach Vorprüfung, vor HEAD/Fingerabdruck/Testlauf); belegt → Meldung „anderer Telegram-Live-Lauf aktiv“, Exit 2, Schlusszeile `UMGEBUNGSFEHLER`, kein Nachweis. Docstring Exit 2 ergänzen. |
| `tests/tdd/test_staging_telegram_live.py` | MODIFY: Kern-Test mit echtem zweiten Prozess, der die Sperre hält (Fake-Staging aus `_fake_staging`) → Exit 2, Ersatz-uv **nicht** gestartet, kein Nachweis; nach Freigabe läuft derselbe Aufruf normal (Exit 0). |
| `.claude/commands/e2e-verify.md` | MODIFY: Schritt 3c, Exit 2 um „anderer Live-Lauf aktiv → warten, erneut starten“ ergänzen. |
| `docs/specs/modules/fix_3647_telegram_live_sperre.md` | CREATE: Spec. |

**Technical Approach:** `fcntl.flock(fd, LOCK_EX | LOCK_NB)` auf einen Deskriptor des **Staging-Checkout-Verzeichnisses selbst** (`os.open(staging, O_RDONLY)`): für alle Sitzungen derselbe Ort, keine neue Datei (kein `git status`-Rauschen, nichts unter `data/`, Wächter #2226 unberührt), vom Kernel bei Prozessende freigegeben (kein verwaister Lock nach Absturz/Timeout). `fcntl.flock` ist im Projekt etabliert (`src/services/file_lock.py`). Die Sperre gilt über die ganze Laufzeit von `main()` bis zum Nachweis.

**Scope/Risk:** 3 Dateien Code/Test/Doku + Spec, ~60 LoC. Risiko niedrig-mittel: Werkzeug ist Teil des Prod-Gates, die Änderung fügt nur einen neuen Exit-2-Fall vor dem Testlauf hinzu; bestehende Pfade unverändert.

**Nicht im Scope:** direkte Live-Testaufrufe am Werkzeug vorbei (erzeugen keinen Nachweis); #3646 wird als wahrscheinlich gleiche Ursache referenziert.

**Open Questions:** keine (rein technisch; Verhalten aus Issue-Vorschlag übernommen).
