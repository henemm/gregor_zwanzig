# Context: feat-3260-s2b-mail-nachholen

Issue #3260, Schritt 2, Scheibe B. Vorgänger: Scheibe A (`feat_3260_s2a_orte_zustellbilanz.md`, live 6faf43501).

## Request Summary

PO-Entscheid 2026-11-30 (Variante C, Issue-Kommentar): Scheitert beim Briefing nur die Mail, während
mindestens ein anderer Kanal (Telegram, SMS, Premium-SMS) zugestellt hat, wird später **nur die Mail**
nachgeschickt (mit „Nachgeliefert"-Hinweis), **für Trip und Orte gleich**. Revidiert bewusst
`fix_1662_versandfehler_nachliefern.md` AC-8 („Mail-Ausfall neben funktionierender SMS wird nicht
nachgeliefert"). Dazu Spec- und ADR-Nachtrag. AC-2.1 aus #3260: „… und die Mail wird nachgeholt".

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/pending_briefings.py` (186 Z.) | Geteilte Vermerk-Ablage Trip+Orte (`kind`, `reason=dispatch_error`, RMW, Lock). Braucht ein Kanal-Feld (z. B. `channels: ["email"]`), additiv, Bestand ohne Feld = alle Kanäle. |
| `src/services/trip_report_scheduler.py` | `_send_trip_report_outcome` (~1585–2160): Teilerfolg heute → `_clear_dispatch_error_marker`, kein Vermerk. `_process_pending_markers` (~980–1130): Nachhol-Schleife; `dispatch_error`-Zweig sendet über `_send_trip_report_outcome(..., catchup_prefix=prefix)` an ALLE Kanäle. `_write_pending_marker`/`_mark_briefing_undelivered` (~1133–1187). `restrict_to_channel` existiert bereits (#3440 „Test schicken", #2126), Aufloeser `resolve_restricted_channel_flags`. |
| `src/services/notification_service.py` | `send_trip_report` (~1058–1075): Mail-Fehler bei Teilerfolg → `record_briefing_dispatch_failure`, keine Ausnahme; **trägt `email` heute nicht in `failed_channels`** (prüfen). `send_compare_report` (~1700–1800): seit S2a `email` in `failed_channels`, Code `email_send_failed`. |
| `src/services/scheduler_dispatch_service.py` | `send_one_compare_preset` (763ff., hat `restrict_to_channel`, `failed_channels_sink`); Teilerfolg-Zweig ~1055 (nur Diagnose, „Scheibe B"-Kommentar). `_mark_compare_undelivered` (285), `_clear_compare_dispatch_error` (324, räumt bei Erfolg Vermerke gleicher Slot ODER gleicher Tag), `_catchup_verdict` (`slot_ausgang == "sent"` ⇒ drop!), `_send_catchup` (sendet an alle Kanäle), `process_compare_pending_markers`. |
| `src/services/send_outcomes.py` | `outcome_from_result` – eine Ableitung Trip+Orte. |
| `src/services/briefing_slots.py` | Slot-Store `record_outcome`/`outcome_of` (Orte, #1777): Teilerfolg wird als `sent` gebucht → Nachhol-Verdict „drop". |

## Existing Patterns

- Vermerk-Schreibweise: RMW mit Merge, nur eigener Schlüssel; Go `BriefingHealth` zählt jeden Eintrag (Wirkung auf Cockpit prüfen: Mail-only-Vermerk = „ausstehend"?).
- Nachholen: Verfall über Zieltag (`briefing_target_day_is_current`), regulärer Slot der Stunde ist „letzter Versuch" (Trip: `due_trip_ids_now` ⇒ warten; Orte: `due_keys` ⇒ wait).
- Hinweistext: `pending_briefings.dispatch_error_hint(slot_hour, slot_minute, lang)` (i18n-Katalog).
- Kanal-Einschränkung: `restrict_to_channel` an Trip (`_send_trip_report_outcome`) und Orte (`send_one_compare_preset`) – vorhandene Naht, keine neue nötig.
- Transport-Nähte für Tests: `mail_sink`/`sms_sink`/`telegram_sink` (Orte); Trip-Tests mit echten Transport-Nähten (siehe `tests/tdd/test_briefing_anchor_survives_dispatch_failure.py`, `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py`).

## Dependencies / Dependents

- Go `internal/` liest `pending_briefings.json` (BriefingHealth, Export) – unbekannte Felder werden ignoriert; prüfen, ob Mail-only-Vermerk dort fälschlich als „Briefing fehlt" erscheint.
- Anker/Alarm-Reset: beim Mail-only-Nachholen darf KEIN erneuter Anker-Reset/Versand-Historie-Doppel und kein `first_briefing` entstehen (prüfen: läuft `_anchor_and_reset` im Nachholversand?).
- Slot-Store Orte: Teilerfolg = `sent` – Nachhol-Verdict darf Mail-only-Vermerk nicht verwerfen.
- `_clear_dispatch_error_marker` / `_clear_compare_dispatch_error` laufen bei Teilerfolg und würden den frisch geschriebenen Mail-only-Vermerk sofort wieder räumen (Reihenfolge!).

## Existing Specs / ADRs

- `docs/specs/modules/fix_1662_versandfehler_nachliefern.md` (AC-8 wird revidiert → Nachtrag/`superseded`-Vermerk)
- `docs/specs/modules/feat_2587_compare_briefing_nachholen.md` (Orte-Nachholen)
- `docs/specs/modules/feat_3260_s2a_orte_zustellbilanz.md` (AC-8: „kein neuer Vermerk bei Teilerfolg" – wird durch S2b überholt)
- ADR-0086 (Erfolg heißt Zustellung), ADR-0018, ADR-0095 (Kanal-Parität), ADR-0097 (Code-Teilung Trip/Orte)

## Tests, die Altes festschreiben (umschreiben, nicht umgehen)

- Trip #1662 AC-8 („kein Vermerk bei Teilerfolg") – genaue Testdatei in der Analyse ermitteln.
- `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py` AC-8 (kein neuer Vermerk bei Teilerfolg).

## Risks

- Doppelversand: Nachholer schickt alle Kanäle statt nur Mail → Telegram/SMS doppelt (SMS kostet, Tageslimit).
- Vermerk wird im selben Lauf vom Erfolgs-Clear wieder gelöscht → Mail nie nachgeholt.
- Orte: Slot-Ausgang `sent` ⇒ drop → Mail nie nachgeholt.
- Nachholversand setzt Anker/Alarm-Gedächtnis zurück oder schreibt Versand-Historie doppelt.
- Endlosschleife bei dauerhaft kaputter Mail: Verfall über Zieltag begrenzt; regulärer Slot darf nicht zusätzlich doppeln.
- Mandantentrennung: Vermerk je Nutzer (`data/users/<uid>/`), zwei-Nutzer-Test Pflicht.
- LoC-Limit: Trip + Orte + Spec/ADR – evtl. Schnitt nötig (Trip/Orte teilen Ablage, Schleifen getrennt).

## Analyse-Befunde (Explore-Agenten, 2026-11-30, belegt)

### Trip
- `notification_service.send_trip_report` :1067-1085: Mail-Fehler bei Teilerfolg → nur `record_briefing_dispatch_failure`; `email` steht NICHT in `result.failed_channels` (Orte-Pfad :1728 schon, Code `email_send_failed`).
- `_send_trip_report_outcome` (:1585) hat `restrict_to_channel` → `_resolve_channel_flags` :2188 → `user_tier.resolve_restricted_channel_flags` :112 (`"email"` ⇒ nur Mail-Flag, ignoriert Trip-Konfig — prüfen, ob Mail inzwischen abgeschaltet ist!).
- Nachhol-Schleife `_process_pending_markers` dispatch_error-Zweig (~:1068-1077) ruft OHNE Einschränkung → würde SMS/Telegram doppeln.
- Nebenwirkungen bei Erfolg (nicht on_demand), die beim Mail-Nachholen NICHT wiederholt werden dürfen: `_anchor_and_reset` (:2136, Anker + Alarm-Gedächtnis), `record_official_alerts_reported`/`settle_…` (:2116), `mark_first_briefing` (:2076, an `angefordert`), ThrottleStore radar (:2030), `_append_briefing_log` (:2072, nicht an on_demand). `_clear_dispatch_error_marker` (:2093) läuft bei Teilerfolg → würde vorher geschriebenen Mail-Vermerk löschen; Mail-Vermerk NACH dem Clear schreiben.
- Trip-Vermerk-Schlüssel = trip_id (ein Vermerk je Trip, upsert).
- Alt-Tests: `tests/tdd/test_briefing_anchor_survives_dispatch_failure.py:1338-1380` (`test_email_fehler_reisst_sms_und_telegram_nicht_mehr_mit`, „kein Vermerk") und :1553-1592 (AC-13).

### Orte
- `send_one_compare_preset` (:763): `restrict_to_channel` (:856-866, leer ⇒ channels_unreachable), `catchup_hint`, `failed_channels_sink`. Teilerfolg-Zweig ~:1055-1063 nur Diagnose.
- Nebenwirkungen nach `sent`: `_clear_compare_dispatch_error` (:1066, Preset + dispatch_error + (gleicher Slot ODER gleicher Tag)), `append_briefing_log` (:1069, immer), first_briefing/amtlich/settle (:1085-1100), `_anchor_and_reset` (:1104), `save_compare_preset_status`.
- Slot-Store: Teilerfolg wird als `sent` gebucht (:203-236); `_catchup_verdict` (:378-401) `slot_ausgang=="sent"` ⇒ drop → Mail-Vermerk würde verworfen. Ausnahme für Mail-Vermerk nötig.
- `_compare_marker_groups` gruppiert (preset_id,date), Vertreter = frühester Slot, löscht ALLE Einträge (pid,date) vor dem Senden → Mischung voll/Mail-only verliert oder doppelt.
- `_mark_compare_undelivered` upsert über (kind, preset_id, report_type). `_send_catchup` (:422-452) ohne `restrict_to_channel`. Hinweis geht an Mail+Telegram, nie SMS.
- Alt-Test: `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py:417-453` (AC-8, kein neuer Vermerk).

### Go
- `internal/store/pending_briefings.go` ignoriert unbekannte Felder; `BriefingHealth` zählt jeden Eintrag als offen (Mail-Vermerk = offen, sachlich richtig).

### Doku, die nachzuziehen ist
- `fix_1662_versandfehler_nachliefern.md`: AC-8 (:320), Approval (:17-19), Invariante (:253), Known Limitation (:393) → durchstreichen + „Abgelöst durch #3260 S2b".
- `feat_2587_compare_briefing_nachholen.md` :47, :228; `feat_3260_s2a_orte_zustellbilanz.md` AC-8.
- ADR-0018 :32 → `## Nachtrag 2026-11-30 (#3260 S2b)`; ADR-0086 :45 gilt für Alarme, nur Abgrenzungs-Satz.
- `docs/reference/api_contract.md:1012` („folgt mit Scheibe B").

## Analysis

**Type:** Feature (Verhaltensänderung, revidiert fix_1662 AC-8 per PO-Entscheid 2026-11-30)

**Schnitt (Entscheid Tech Lead, nach Plan-Bewertung):** Variante B, zwei Scheiben.
- **Dieser Workflow = S2b1:** gemeinsames Kanal-Feld + Trip.
- **Folge-Workflow S2b2:** Orte (`scheduler_dispatch_service.py`: Vermerk nach dem Clear, Verdict-Ausnahme `sent`⇒drop für Mail-Vermerke, Gruppen-Vertreter = erstes VOLLES Mitglied, `_send_catchup` mit `restrict_to_channel="email"`, kein `_clear_compare_dispatch_error` im Mail-Modus; Umschreiben S2a-AC-8-Test; Doku feat_2587 :47/:228, s2a-Spec AC-8, api_contract :1012).

| Variante | Prod-Dateien | Prod-LoC (Schätzung) |
|---|---|---|
| A ein Slice Trip+Orte | 4 | 200–260 (an der Grenze) |
| **B1 Feld+Trip** | 3 | 90–110 |
| B2 Orte | 1–2 | 90–120 |

### Affected Files (S2b1)
| Datei | Change |
|---|---|
| `src/services/pending_briefings.py` | MODIFY: additives Feld `channels` (fehlt = alle Kanäle), Helfer `is_mail_only(entry)`, Konstante `MAIL_ONLY = ["email"]` |
| `src/services/notification_service.py` | MODIFY: `send_trip_report` trägt bei Mail-Fehler + Teilerfolg `"email"` in `failed_channels` ein, Code `email_send_failed` (Parität Orte) |
| `src/services/trip_report_scheduler.py` | MODIFY: (a) Mail-Vermerk schreiben NACH `_clear_dispatch_error_marker` bei `sent` ∧ `email ∈ failed_channels` ∧ nicht on_demand (eigene kleine Funktion); (b) Nachhol-Zweig: Mail-Vermerk ⇒ `restrict_to_channel="email"` + Modus `mail_only_catchup`; (c) im Mail-Modus entfallen Anker/Alarm-Reset, amtliche Warnungen record/settle, `mark_first_briefing`, Radar-Throttle, `_clear_dispatch_error_marker`; Versand-Historie bekommt Eintrag `["email"]`; (d) scheitert die Mail erneut ⇒ Mail-Vermerk neu (created_at erhalten, attempts+1) bis Zieltag verfällt; (e) Mail für den Trip inzwischen aus ⇒ Vermerk verwerfen, neutral |
| `tests/tdd/test_briefing_anchor_survives_dispatch_failure.py` | MODIFY: :1338-1380 und :1553-1592 auf neue Regel umschreiben |
| neue Testdatei `tests/tdd/test_feat_3260_s2b1_trip_mail_nachholen.py` | CREATE: ACs inkl. Zwei-Nutzer-Test, echte Transport-Nähte |
| Doku | `fix_1662` (AC-8, Approval, Invariante, Limitation) durchstreichen + „Abgelöst durch #3260 S2b1"; ADR-0018 `## Nachtrag 2026-11-30 (#3260 S2b)`; ADR-0086 Abgrenzungssatz (gilt für Alarme) |

### Scope / Risk
- 3 Prod-Dateien, ca. 90–110 LoC; Risiko hoch (Versandpfad). Hauptrisiken: Doppelversand SMS/Telegram, Vermerk im selben Lauf geräumt, Anker-Reset beim Nachholen, doppelte Historie, Mandantentrennung.
- `_send_trip_report_outcome` ist lang: Seiteneffekt-Steuerung über kleinen Helfer/Flag, nicht `on_demand=True` missbrauchen (das würde den Fehler-Vermerk unterdrücken).

### Technical Approach
- Kollision Trip: ein Vermerk je Trip (upsert). Voller Fehlschlag ersetzt Mail-Vermerk; regulärer Vollerfolg räumt ihn (Nutzer bekommt Mail ohnehin). Fällige reguläre Stunde (`due_trip_ids_now`) ⇒ warten wie bisher.
- Wetter wird beim Nachholen neu geholt (wie bestehender dispatch_error-Nachholer), Hinweis „Nachgeliefert — …" über `dispatch_error_hint`.
- Go ignoriert `channels`; BriefingHealth zählt den Vermerk als offen (sachlich richtig).

### Open Questions
- Keine PO-Frage: Verhalten durch PO-Entscheid 2026-11-30 gedeckt. Zwischenstand nach S2b1: Trip holt Mail nach, Orte noch nicht (S2b2 direkt danach).

## Stand Implementierung (Übergabe 2026-11-30, Phase 6)

- GREEN: 78/78 Zieltests grün (`test_feat_3260_s2b1_trip_mail_nachholen.py`, `test_briefing_anchor_survives_dispatch_failure.py`, `test_adr_index_drift.py`, `test_success_status_guard.py`); Beleg `docs/artifacts/feat-3260-s2b-mail-nachholen/test-green-output.txt` (registriert). Ruff sauber. Prod +96/−14 LoC.
- Tests wurden wegen Test-LoC-Limit 500 verdichtet (418 Z., Summe 457), alle Assertions erhalten; Override-Erhöhung wurde vom Auto-Modus abgelehnt — nicht erneut versuchen.
- NICHTS committet: Commit-Gate verlangt Adversary VERIFIED. Spec/Briefing/Context/Tests sind gestaged, Prod+Doku unstaged.
- `qa_gate.py --run` scheitert: kein `qa_gate.test_command` konfiguriert (kein config.yaml mit qa_gate) — im nächsten Schritt klären (openspec.yaml prüfen).
- Developer-Abweichungen (für Adversary): (1) im Mail-Nachhol-Modus auch Kein-Wetter-Hinweis/Teilausfall-Vermerk unterdrückt (sonst ersetzt Voll-Vermerk den Mail-Vermerk → Doppelversand); (2) `_mail_nachholen` fängt Ausnahme ab (Stundenlauf bricht nicht ab), voller dispatch_error-Nachholer wirft wie bisher; (3) regulärer Teilausfall-Wetter-Vermerk überschreibt Mail-Vermerk (holt alles inkl. Mail nach).
- Batch-Lauf 88 verwandter Dateien: 21 Fehler identisch auf HEAD (Querbeeinflussung), 1 flakey Timing-Test (`test_befehl_antwortzeit.py::test_ac6_…`), solo grün.
- Nächster Schritt: /50-implement Step 6 (autonomy/auto-green) → Step 7/8 Adversary (implementation-validator) → Commit → /60-validate.
