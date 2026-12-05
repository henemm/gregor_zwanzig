---
entity_id: feat_3260_s2a_orte_zustellbilanz
type: module
created: 2026-11-30
updated: 2026-11-30
status: draft
superseded_by: [feat_3260_s2b2_orte_mail_nachholen (AC-8)]
version: "1.0"
workflow: feat-3260-s2a-orte-zustellbilanz
tags: [orts-vergleich, zustellbilanz, kanal-paritaet, issue-3260]
---

# Orts-Briefing Zustellbilanz (Issue #3260, Schritt 2, Scheibe A)

## Approval

- [ ] Approved

## Purpose

Scheitert beim Orts-Briefing der Mailversand, sollen Telegram, SMS und Premium-SMS trotzdem zugestellt werden. Der Mail-Fehler wird als Fehler genau dieses Kanals vermerkt. Der Versand wird nach Zustellbilanz bewertet, wie beim Trip (#1662). Heute bricht ein Mail-Fehler die ganze Methode ab, und die übrigen Kanäle werden nie versucht.

## Source

- **File:** `src/services/notification_service.py`
- **Identifier:** `NotificationService.send_compare_report` (neuer Helfer `_send_compare_email`)
- **Weitere Stellen:** `src/services/scheduler_dispatch_service.py` (`send_one_compare_preset`, `send_compare_preset`), `api/routers/briefings_send.py` (`_send_vergleich`)

## Estimated Scope

- **LoC:** ca. 150-220 inklusive Tests (Limit ±250)
- **Files:** 4 (3 Quelldateien, 1 Testdatei)
- **Effort:** medium (kritischer Versandpfad, Vorbild Trip bekannt)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/notification_service.py` | MODIFY | Mail-Zweig aus `send_compare_report` in Helfer `_send_compare_email` (höchstens 50 LoC) mit `try`. Fehler festhalten, `failed_channels.append("email")`, Code `email_send_failed`. Original-Exception nur, wenn `sent_channels` leer ist. Überholten Docstring-Absatz ersetzen. |
| `src/services/scheduler_dispatch_service.py` | MODIFY | Bei Teilerfolg (Ausgang `sent`, `email` in `failed_channels`) Diagnose-Spur `record_briefing_dispatch_failure(kind="vergleich")`. `failed_channels` bis in die Handversand-Antwort durchreichen. |
| `api/routers/briefings_send.py` | MODIFY | `_send_vergleich` gibt `failed_channels` in der Antwort mit, wenn nicht leer. |
| `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py` | CREATE | Tests über echte Transport-Nähte, kein Mock-Theater. |

### Out of Scope (Scheibe B, eigener Folge-Workflow)

PO-Entscheid 2026-11-30 (Variante C): Scheitert nur die Mail und ein anderer Kanal hat zugestellt, wird später NUR die Mail nachgeschickt (mit Nachgeliefert-Hinweis), und zwar für Trip und Orte gleich. Dafür braucht der Vermerk in `pending_briefings` ein Kanal-Feld, und der Nachholer sendet nur die Mail. Das revidiert `fix_1662_versandfehler_nachliefern` AC-8 und sprengt zusammen mit dieser Scheibe das LoC-Limit. Es kommt deshalb als Scheibe B (Issue #3260, Schritt 2). Diese Scheibe ändert `pending_briefings.py` und `trip_report_scheduler.py` nicht.

AC-2.1 Teil 3 („die Mail wird nachgeholt") wird hier nur für den Fall „nichts zugestellt" erfüllt (bestehender Nachhol-Vermerk aus `feat_2587`, unverändert). Bei Teilerfolg bleibt der Mail-Ausfall in dieser Scheibe sichtbar (Diagnose-Spur, `failed_channels`), wird aber noch nicht nachgeholt.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2587_compare_briefing_nachholen` | Spec/Modul | Nachhol-Vermerk (`pending_briefings`, `_mark_compare_undelivered`) bei „nichts zugestellt", bleibt unverändert |
| `fix_1662_versandfehler_nachliefern` | Spec/Modul | Vorbild Zustellbilanz im Trip (`send_trip_report`, `email_error`) |
| #2275 Premium-SMS-Kanal | Modul | Premium-SMS im Compare-Pfad (`failed_channels`, `blocked_reason_codes`) |
| `src/services/send_outcomes.py` (`outcome_from_result`) | Modul | Erfolg = mindestens ein Kanal zugestellt |
| `src/services/alert_briefing_anchor.py` (`record_briefing_dispatch_failure`) | Modul | Diagnose-Spur `briefing_health` |
| `src/services/briefing_log.py` (`append_briefing_log`) | Modul | Versand-Historie nur mit zugestellten Kanälen |
| ADR-0095 Kanal-Parität | ADR | Kanäle sind gleichrangig und voneinander unabhängig |

Querschnitt: Der Trip hat dieses Verhalten schon (#1662), diese Scheibe zieht den Orts-Pfad nach. Es ist keine neue UI-Komponente, die Trip/Orte-Teilung ist also gewahrt. Mandantentrennung: Der Test läuft mit zwei Nutzern, `user_id` kommt wie bisher aus dem Aufrufer. Betroffen sind alle vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS); Inhalte ändern sich nicht.

## Implementation Details

1. `_send_compare_email(...)` enthält den bisherigen Mail-Zweig unverändert (Sink-Naht, Kompakt-Mail, HTML-Mail) und gibt keinen Wert zurück. Er wirft weiter wie bisher.
2. `send_compare_report` ruft den Helfer in `try` auf. Bei Erfolg `sent_channels.append("email")`. Bei einer Exception wird sie in `email_error` festgehalten, `failed_channels.append("email")` und `blocked_reason_codes.setdefault("email", "email_send_failed")` gesetzt, und es wird geloggt. Danach laufen Telegram, SMS und Premium-SMS wie bisher.
3. Telegram-`OutputConfigError` wird weiter durchgereicht (Interlock #1288/#1290). Das gilt auch, wenn die Mail vorher gescheitert ist, denn die Fehlkonfiguration darf nicht still verschwinden.
4. Am Ende vor dem `return`: Ist `email_error` gesetzt und `sent_channels` leer, wird `email_error` unverändert geworfen. Dann greift der Fehlerpfad in `send_one_compare_preset` wie bisher (Diagnose-Spur, `_mark_compare_undelivered` nur bei `not on_demand`, Anker-Reset, `raise`). Ist `sent_channels` nicht leer, wird nichts geworfen, und das Ergebnis trägt `email` in `failed_channels`.
5. In `send_one_compare_preset`: Ausgang `sent` und `"email"` in `send_result.failed_channels` ergibt `record_briefing_dispatch_failure(kind="vergleich", entity_id=preset_id, error=...)`. Kein `_mark_compare_undelivered` (kein Nachholen, das ist Scheibe B). Anker-Reset, Versand-Historie und `_clear_compare_dispatch_error` laufen wie bei Erfolg.
6. Handversand: Ein neuer optionaler `failed_channels_sink` (Muster `sent_channels_sink`, #3440) nimmt `send_result.failed_channels` auf. `send_compare_preset` liefert `failed_channels` im Ergebnis, wenn nicht leer. `_send_vergleich` gibt es in der Antwort weiter.
7. Der Docstring-Absatz „Der E-Mail-Pfad propagiert Fehler unverändert ... bleibt deshalb bewusst beim Bestandsverhalten" wird durch die Beschreibung der Zustellbilanz ersetzt.
8. Nach der Änderung prüfen: `tests/test_success_status_guard.py` (verankert Zeilen um `send_compare_report`) und die bestehenden Mail-Störungs-Tests (`test_compare_briefing_nachholen.py`, `test_compare_briefing_anchor_survives_dispatch_failure.py`, `test_telegram_test_mode_guard.py`). Sie sind nur-E-Mail-konfiguriert und bleiben grün, solange „nichts zugestellt ergibt die Original-Exception" gilt.

## Expected Behavior

- **Input:** Orts-Briefing mit mehreren Kanälen, bei dem der Mailversand fehlschlägt.
- **Output:** `NotificationResult` mit den zugestellten Kanälen in `sent_channels`, `email` in `failed_channels` und Code `email_send_failed`. Sind alle Kanäle gescheitert, wird die Original-Exception geworfen.
- **Side effects:** Diagnose-Spur `briefing_health` bei Teilerfolg. Versand-Historie nur mit zugestellten Kanälen. Bei „nichts zugestellt" Nachhol-Vermerk wie bisher.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich mit E-Mail, Telegram, SMS und Premium-SMS und der Mailversand schlägt fehl / When das Briefing versendet wird / Then werden Telegram, SMS und Premium-SMS zugestellt, der Versand gilt als gesendet, und die Mail steht als Kanal-Fehler (`email` in `failed_channels`, Code `email_send_failed`) im Ergebnis.
  - Test: Mail-Sink wirft eine Exception, die drei anderen Sinks nehmen den Text an. Erwartet werden drei zugestellte Kanäle, `email` nur in `failed_channels` und keine Exception.

- **AC-2:** Given ein Orts-Vergleich, bei dem nur E-Mail konfiguriert ist, und der Mailversand schlägt fehl / When das Briefing versendet wird / Then wird die Original-Exception des Mailversands weitergereicht, und der Nachhol-Vermerk (`feat_2587`) entsteht wie bisher.
  - Test: Zeitplan-Versand nur mit E-Mail und kaputtem Mail-Transport. Erwartet wird dieselbe Exception wie bisher und ein offener Vermerk in `pending_briefings`.

- **AC-3:** Given ein Orts-Vergleich mit E-Mail, Telegram und SMS, bei dem die Mail und auch alle übrigen Kanäle scheitern / When das Briefing versendet wird / Then wird die Original-Exception der Mail weitergereicht, nichts gilt als zugestellt, und der Nachhol-Vermerk entsteht.
  - Test: Alle Sinks werfen. Erwartet werden die Mail-Exception, kein Eintrag in der Versand-Historie und ein offener Vermerk.

- **AC-4:** Given zwei Nutzer A und B mit je einem Orts-Vergleich mit E-Mail und Telegram, und bei A scheitert der Mailversand / When beide Briefings versendet werden / Then wird B vollständig zugestellt und bleibt unberührt, A erreicht über Telegram nur die eigenen Empfänger, und kein Kanal sendet an Empfänger des anderen Nutzers.
  - Test: Zwei Nutzerverzeichnisse mit verschiedenen Empfängern und Sinks je Nutzer. Erwartet wird, dass B die Mail erhält und nur die Sinks von A den Text von A bekommen.

- **AC-5:** Given der Orts-Vergleich ist teilweise zugestellt, die Mail ist ausgefallen / When der Versand abgeschlossen ist / Then steht der Mail-Ausfall in der Diagnose-Spur (`briefing_health`, Art `vergleich`), und die Handversand-Antwort listet `email` in `failed_channels` und nicht in `sent_channels`.
  - Test: Handversand-Antwort (`_send_vergleich`) und `briefing_health` nach einem Teilerfolg lesen. Erwartet wird `status` ok, `failed_channels` mit `email`, `sent_channels` ohne `email` und eine Diagnose-Zeile für das Preset.

- **AC-6:** Given der Orts-Vergleich ist teilweise zugestellt, die Mail ist ausgefallen / When die Versand-Historie geschrieben wird / Then enthält der Eintrag nur die tatsächlich zugestellten Kanäle, ohne `email` und ohne Mail-Adresse.
  - Test: Historie nach dem Teilerfolg lesen. Erwartet werden die zugestellten Kanäle und keine Mail-Adresse.

- **AC-7:** Given ein Telegram-Konfigurationsfehler (`OutputConfigError`) bei zugleich kaputter Mail / When das Briefing versendet wird / Then wird der Konfigurationsfehler weiter durchgereicht und verschwindet nicht im Fail-Soft-Netz (Interlock #1288/#1290).
  - Test: Telegram-Naht wirft `OutputConfigError`, Mail-Naht wirft. Erwartet wird `OutputConfigError`.

- **AC-8:** Given der Mailversand ist ausgefallen, aber ein anderer Kanal hat zugestellt (Teilerfolg) / When der Versand abgeschlossen ist / Then entsteht kein neuer Nachhol-Vermerk, weil das kanalgenaue Nachholen nur der Mail Scheibe B ist, und ein früherer offener Vermerk desselben Slots wird wie bei Erfolg geräumt.
  - Test: Nach dem Teilerfolg enthält `pending_briefings` keinen offenen Eintrag für das Preset.

## Definition of Done

- Neue Kern-Tests (AC-1 bis AC-8) rot vor, grün nach der Änderung; bestehende Mail-Störungs-Tests (`test_compare_briefing_nachholen.py`, `test_compare_briefing_anchor_survives_dispatch_failure.py`, `test_telegram_test_mode_guard.py`) und `tests/test_success_status_guard.py` grün; Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` ohne neue Ausnahme.
- Nachweis auf Staging per `/e2e-verify`: Orts-Vergleich mit E-Mail und Telegram verschickt, beide zugestellt (keine Regression im Normalfall).

## Test Plan

- `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py`: echter `send_compare_report`/`send_one_compare_preset` mit Transport-Nähten (`mail_sink`, `telegram_sink`, `sms_sink`, `premium_sms_sink` bzw. Ausgangs-Unterklassen wie in `test_compare_briefing_nachholen.py`), echte `pending_briefings`-, `briefing_health`- und Versand-Historie-Ablage im temporären Nutzerverzeichnis, zwei Nutzer für AC-4. Ein Test je AC, Erwartung von Hand geschrieben, kein `Mock()`/`patch()`.
- Bestandstests unverändert grün (siehe Definition of Done).

## Known Limitations

- Bei Teilerfolg wird die Mail nicht nachgeholt. Das ist Scheibe B (kanalgenaues Mail-Nachholen für Trip und Orte, PO-Entscheid Variante C, revidiert `fix_1662` AC-8). Bis dahin bleibt der Ausfall über Diagnose-Spur und `failed_channels` sichtbar.
- `pending_briefings` hat weiter kein Kanal-Feld.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue in dieser Scheibe (der ADR-/Spec-Nachtrag zu #1662 gehört zu Scheibe B)
- **Rationale:** Diese Scheibe überträgt das bereits entschiedene Trip-Muster (Zustellbilanz, #1662) auf den Orts-Pfad und folgt ADR-0095 (Kanal-Parität). Die revidierende Entscheidung zum Nachholen wird mit Scheibe B dokumentiert.

## Changelog

- 2026-11-30: Initial spec created (Scheibe A, PO-Entscheid 2026-11-30: Variante C, Nachholen als Scheibe B)

## Nachtrag 2026-11-30 (#3260 S2b2)

- **AC-8 und Known Limitation „Bei Teilerfolg wird die Mail nicht nachgeholt“ sind abgelöst durch #3260 S2b2** (Spec `docs/specs/modules/feat_3260_s2b2_orte_mail_nachholen.md`). Bei Teilerfolg (Mail gescheitert, anderer Kanal zugestellt) entsteht jetzt ein Mail-only-Vermerk (`channels: ["email"]` in `pending_briefings.json`), und der stündliche Vorlauf holt nur die Mail mit „Nachgeliefert“-Hinweis nach. Der Wortlaut von AC-8 oben bleibt unverändert als Historie stehen.
- Die Known Limitation „`pending_briefings` hat weiter kein Kanal-Feld“ ist ebenfalls erledigt: das Feld `channels` existiert seit S2b1 (Trip) und wird seit S2b2 auch für den Orts-Vergleich genutzt.
- Die Diagnose-Spur (`briefing_health`, `failed_channels`) aus diesem Workflow bleibt unverändert gültig.
