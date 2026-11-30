# Context: feat-3260-s2a-orte-zustellbilanz

Issue #3260, Schritt 2 („Orte wie Trip"), Scheibe A. PO-Freigabe 2026-11-21 (Issue #3260, „Alles, ohne Rückfrage").
Pflicht-Nachtrag P1–P3 gilt (Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` darf nicht wachsen).

## Request Summary

Orts-Briefing: Scheitert der Mailversand, müssen Telegram, SMS und Premium-SMS trotzdem zugestellt werden.
Erfolg nach Zustellbilanz wie beim Trip (#1662), Nachholen nach `feat_2587`.

- **AC-2.1:** Given ein Orts-Vergleich mit E-Mail, Telegram und SMS, und der Mailversand schlägt fehl / When das Briefing versendet wird / Then kommen Telegram und SMS an, der Mail-Fehler wird als Fehler dieses Kanals vermerkt und die Mail wird nachgeholt.
- **AC-2.5:** Given zwei Nutzer mit je einem Orts-Vergleich / When bei Nutzer A der Mailversand scheitert / Then bleibt die Zustellung von Nutzer B unberührt, und jeder Kanal sendet nur an die Empfänger des jeweiligen Nutzers.

Überholt laut Auftrag: Docstring „bleibt bewusst beim Bestandsverhalten" in `send_compare_report`.
Befund #3256 Abschnitt 2 (✔): `notification_service.py` Mail ohne `try/except` als erster Kanal.

## Befund am Code bestätigt (main 8710b577d)

`src/services/notification_service.py:1617-1781` `send_compare_report`:
- E-Mail-Zweig (`:1669-1712`) ohne `try`; eine Ausnahme verlässt die Methode sofort → Telegram/SMS/Premium-SMS werden nie versucht.
- Docstring `:1648-1656` begründet das mit „kein Nachhol-Mechanismus" – seit `feat_2587` (`pending_briefings.py`, `_mark_compare_undelivered`) überholt.

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/notification_service.py:1617-1781` | `send_compare_report` – zu ändern (Mail-Zweig in Zustellbilanz) |
| `src/services/notification_service.py:917-1084` | Vorbild `send_trip_report`: `email_error` festhalten, am Ende `raise` nur wenn `sent_channels` leer, sonst `record_briefing_dispatch_failure(kind="route")` |
| `src/services/scheduler_dispatch_service.py:1000-1060` | Aufrufer `send_one_compare_preset`: `except` → `record_briefing_dispatch_failure(kind="vergleich")` + `_mark_compare_undelivered` (nur `not on_demand`) + `_anchor_and_reset()` + `raise`; danach `outcome_from_result` (`channels_unreachable` → Vermerk) |
| `src/services/scheduler_dispatch_service.py:285-360` | `_mark_compare_undelivered`, `_clear_compare_dispatch_error`, `_apply_catchup_hint` |
| `src/services/pending_briefings.py` | geteilte Vermerk-Ablage Trip/Compare (`kind`-Diskriminator), kein Kanal-Feld |
| `src/services/send_outcomes.py:77` | `outcome_from_result` – `sent` sobald ein Kanal zugestellt |
| `src/services/alert_briefing_anchor.py` | `record_briefing_dispatch_failure` (Diagnose-Spur `briefing_health`) |
| `src/services/dispatch_orchestrator.py` | `CompareDispatchStrategy.pre_pass` (Nachhol-Schleife) |

## Existing Patterns

- **Trip #1662 (Punkt 8):** „nach oben durchgereicht wird ein Versandfehler genau dann, wenn NICHTS zugestellt wurde". Bei Teilerfolg **keine** Nachlieferung („wäre eine Dopplung des funktionierenden Kanals"), Ausfall sichtbar über Diagnose-Spur und Fehlen in `sent_channels`.
- Premium-SMS im Compare-Pfad: Fehler → `failed_channels` + `blocked_reason_codes` (#2275).
- Transport-Nähte `mail_sink`/`sms_sink`/`telegram_sink`/`premium_sms_sink` für deterministische Tests (kein Mock-Theater).
- Telegram im Compare-Pfad re-raised `OutputConfigError` (Interlock #1288/#1290), Trip-Mail fängt alles.

## Dependencies / Dependents

- Aufrufer von `send_compare_report`: nur `scheduler_dispatch_service.send_one_compare_preset` (Zeitplan, Handversand `send_compare_preset`, Befehl). Handversand: Antwort `sent_channels` (#3440).
- Diagnose: `briefing_health`/`open_pending_briefings` (Go zählt Vermerke).
- Versand-Historie `append_briefing_log` nur mit zugestellten Kanälen.

## Existing Specs / Tests (Altes festgeschrieben?)

- `docs/specs/modules/feat_2587_compare_briefing_nachholen.md` (status: draft, aber live) – Vermerk nur bei **vollständig** gescheitertem Versand.
- `tests/tdd/test_compare_briefing_nachholen.py` – Störung „email" bei Vergleich mit nur E-Mail? (prüfen, ob Telegram mitkonfiguriert; AC-1 erwartet Vermerk bei „alle Kanäle scheitern").
- `tests/tdd/test_compare_briefing_anchor_survives_dispatch_failure.py:220-260` – erwartet `OutputConfigError` durchgereicht (Settings nur E-Mail, kaputte SMTP-Konfig) → bleibt gültig, solange „nichts zugestellt ⇒ raise".
- Vorbild-Tests Trip: `tests/tdd/test_erfolg_heisst_wirkung_s4b.py`, `tests/tdd/test_briefing_anchor_survives_dispatch_failure.py`.

## Risks / offene Punkte für /20-analyse

1. **Nachholen bei Teilerfolg (Kernfrage):** AC-2.1 sagt „die Mail wird nachgeholt", der Trip (#1662) holt bei Teilerfolg bewusst **nichts** nach; `pending_briefings` kennt keinen Kanal. T3 verlangt „Orte wie Trip". Analyse muss klären: kanalgenaues Nachholen nur der Mail (Vermerk mit Kanal-Feld, Nachholer sendet nur Mail, gilt dann auch für Trip?) oder Trip-Semantik (kein Nachholen bei Teilerfolg) – mit Blick auf Gleichheit Trip/Orte und LoC-Limit.
2. `OutputConfigError` aus dem Mail-Zweig (fehlende SMTP-Konfig) – fangen wie Trip oder durchreichen? Trip fängt; nur wenn nichts zugestellt wird, geht er hoch.
3. Anker-Reset/`mark_first_briefing`/`append_briefing_log` laufen bei Teilerfolg wie bei Erfolg – gewollt (Trip-Gleichheit), prüfen.
4. Handversand (`on_demand`): Antwort muss den Mail-Fehler sichtbar machen (`failed_channels`?), nicht still „gesendet".
5. Zwei-Nutzer-Test (AC-2.5) über echte Transport-Nähte.
6. Ratsche: keine neuen Metrik-Listen – Scheibe berührt nur Versandlogik, Risiko gering.

## Analysis

**Type:** Feature (Bug-Charakter: Kanal-Unabhängigkeit fehlt im Orts-Briefing)

### Affected Files (Change Type)

| Datei | Change | Grund |
|---|---|---|
| `src/services/notification_service.py` | MODIFY | Mail-Zweig von `send_compare_report` in Helfer `_send_compare_email` (≤50 LoC, Funktion ist schon ~165 Zeilen) mit `try`; `email_error` festhalten, `failed_channels.append("email")`, Code `email_send_failed`; am Ende Original-Exception nur, wenn `sent_channels` leer. Docstring „bleibt bewusst beim Bestandsverhalten" ersetzen. Telegram-`OutputConfigError`-Interlock bleibt. |
| `src/services/scheduler_dispatch_service.py` | MODIFY | Teilerfolg (outcome `sent`, `email` in `failed_channels`): Diagnose-Spur `record_briefing_dispatch_failure(kind="vergleich")` wie Trip (`notification_service.py:1067-1074`). |
| `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py` | CREATE | Mail kaputt + Telegram/SMS/Premium ok; nur Mail → Original-Exception; Telegram-Config-Fehler bei kaputter Mail → raise; zwei Nutzer (AC-2.5); alter Vermerk wird bei Teilerfolg geräumt. Über echte Transport-Nähte (`mail_sink` etc. bzw. Ausgangs-Unterklassen wie in `test_compare_briefing_nachholen.py:95-125`). |
| `docs/specs/modules/feat_3260_s2a_orte_zustellbilanz.md` | CREATE | Spec |

Bestehende Mailstörungs-Tests sind alle nur-E-Mail-konfiguriert und bleiben grün, solange „nichts zugestellt ⇒ Original-Exception" gilt (`test_compare_briefing_nachholen.py:1104` match „Mail-Gateway", `test_compare_briefing_anchor_survives_dispatch_failure.py:243/326` `OutputConfigError`). `test_telegram_test_mode_guard.py:315` bleibt. `test_success_status_guard.py` verankert Zeilen um `send_compare_report` – nach Änderung prüfen.

### Scope / Risk

Variante A: 2 Quelldateien ~60-90 LoC + Test ~100 LoC. Risiko mittel (kritischer Versandpfad), durch Trip-Vorbild bekannt. Ratsche unberührt (keine Metrik-Listen).

### Varianten (Plan-Agent, Schätzung)

| Variante | Dateien | LoC | Trip=Orte | AC-2.1 „Mail nachgeholt" wörtlich |
|---|---|---|---|---|
| A Trip-Semantik: Zustellbilanz, kein Nachholen bei Teilerfolg | 2 + Test | 130-190 | ja | nur wenn nichts zugestellt |
| B Mail-Nachholen nur Orte (Kanal-Feld im Vermerk) | 4-5 | 180-260 | nein (T3 verletzt) | ja |
| C Mail-Nachholen Trip + Orte | 5+ | 280-380 | ja | ja, kippt #1662 AC-8 |

### Technical Approach

Variante A (Empfehlung Tech Lead). B/C nur nach PO-Entscheid, dann als eigene Folgescheibe.

### Open Questions

- **Produkt-Zielkonflikt:** AC-2.1 „die Mail wird nachgeholt" vs. PO-Entscheid #1662 (Spec `fix_1662_versandfehler_nachliefern.md` AC-8, Z.393-397: Mail-Ausfall neben funktionierender SMS wird bewusst NICHT nachgeliefert) und T3 „Orte wie Trip". → PO per AskUserQuestion.

### PO-Entscheid 2026-11-30 (AskUserQuestion)

Gewählt: **„Nur die Mail nachholen, Trip und Orte"** (Variante C). Bei Teilerfolg (Mail scheitert, anderer Kanal zugestellt) wird später NUR die Mail nachgeschickt (mit Nachgeliefert-Hinweis), Telegram/SMS nicht wiederholt – für Trip und Orte gleich. Revidiert bewusst `fix_1662` AC-8 / Z.393-397.

**Zuschnitt (Tech Lead):** C sprengt das LoC-Limit (~280-380). Daher zwei Scheiben:
- **Scheibe A (dieser Workflow):** Orts-Zustellbilanz – Mail-Fehler reißt Telegram/SMS/Premium-SMS nicht mehr mit; Mail als Kanal-Fehler (`failed_channels`, Diagnose-Spur); Original-Exception nur wenn nichts zugestellt (Variante A als Fundament, AC-2.1 Teil 1+2, AC-2.5).
- **Scheibe B (Folge-Workflow, Issue #3260 Schritt 2):** kanalgenaues Mail-Nachholen bei Teilerfolg, geteilt für Trip und Orte (Vermerk mit Kanal-Feld, Nachholer nur Mail), ADR-/Spec-Nachtrag zu #1662 (AC-2.1 Teil 3).

## Stand Phase 6b (Übergabe 2026-11-30)

- Implementierung liegt **ungestaged** im Worktree (3 Dateien, +88/-51): `notification_service.py` (Helfer `_send_compare_email`, Zustellbilanz), `scheduler_dispatch_service.py` (`failed_channels_sink`, Diagnose-Spur `vergleich` bei Teilerfolg), `api/routers/briefings_send.py` (`failed_channels` in Antwort). Commit blockt bis Adversary VERIFIED; vorbereitete Nachricht: `feat(#3260): Orts-Briefing Zustellbilanz — Mail-Ausfall reisst andere Kanaele nicht mehr mit`.
- GREEN: 8/8 AC-Tests, 102 passed in Kern-Auswahl (`docs/artifacts/.../test-run-output.txt`), auto-green done. Regression 104 Dateien grün bis auf `test_telegram_origin_guard.py::test_checkout_root_derives_from_channel_module_depth` – scheitert auch isoliert, macOS-Pfadauflösung `/home` → `/System/Volumes/Data/home`, unabhängig von der Änderung.
- `qa_gate.py --run` hat keinen `qa_gate.test_command` konfiguriert → beim 8d ggf. Datei-Modus/Projekt-Doku prüfen.
- Nächster Schritt: Adversary-Dialog (Risiko hoch, 2 Runden) – Gerüst `docs/artifacts/feat-3260-s2a-orte-zustellbilanz/adversary-dialog.md` angelegt; Pflicht-Zitate: die 3 Quelldateien.
- Auffälligkeiten Developer: Diagnose-Spur trägt nur Reason-Code `email_send_failed`; Bestandslog „sent to ***@…“ auch bei Teilerfolg (nicht angefasst).
