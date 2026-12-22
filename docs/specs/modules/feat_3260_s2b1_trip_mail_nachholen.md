---
entity_id: feat_3260_s2b1_trip_mail_nachholen
type: module
created: 2026-11-30
updated: 2026-11-30
status: draft
supersedes: [fix_1662_versandfehler_nachliefern (AC-8)]
version: "1.0"
workflow: feat-3260-s2b-mail-nachholen
tags: [trip, zustellbilanz, nachholen, kanal-paritaet, issue-3260]
---

# Trip-Briefing: gescheiterte Mail nachholen (Issue #3260, Schritt 2, Scheibe S2b1)

## Approval

- [x] Approved

PO-Freigabe 2026-11-21, Issue #3260 (Auftrag autark) + PO-Entscheid Variante C 2026-11-30 im Issue-Kommentar.

## Purpose

Scheitert beim geplanten Trip-Briefing nur die Mail, während Telegram, SMS oder Premium-SMS zugestellt haben, wird später NUR die Mail nachgeschickt (mit „Nachgeliefert"-Hinweis). Heute geht die Mail in diesem Fall verloren (`fix_1662_versandfehler_nachliefern` AC-8). Der PO hat das am 2026-11-30 bewusst umgekehrt (Variante C, Kanal-Parität nach ADR-0095).

## Source

- **File:** `src/services/trip_report_scheduler.py`
- **Identifier:** `TripReportSchedulerService._send_trip_report_outcome`, `_process_pending_markers`, neuer Helfer zum Schreiben des Mail-only-Vermerks
- **Weitere Stellen:** `src/services/pending_briefings.py` (Feld `channels`), `src/services/notification_service.py` (`send_trip_report`)

## Estimated Scope

- **LoC:** ca. 90-110 Prod-LoC (Limit ±250 inklusive Tests)
- **Files:** 3 Prod-Dateien, 1 geänderte und 1 neue Testdatei, Doku
- **Effort:** medium bis high (Versandpfad, Risiko Doppelversand)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/pending_briefings.py` | MODIFY | Additives Feld `channels` am Vermerk (fehlt = alle Kanäle), Konstante `MAIL_ONLY = ["email"]`, Helfer `is_mail_only(entry)`. |
| `src/services/notification_service.py` | MODIFY | `send_trip_report` (:1067-1085) trägt bei Mail-Fehler plus Teilerfolg `"email"` in `failed_channels` ein, Code `email_send_failed` (Parität zu `send_compare_report` :1728). |
| `src/services/trip_report_scheduler.py` | MODIFY | (a) Mail-Vermerk schreiben NACH `_clear_dispatch_error_marker` (:2094); (b) Nachhol-Zweig (:1066-1085) mit `restrict_to_channel="email"` und Mail-only-Modus; (c) Seiteneffekte im Mail-Modus unterdrücken; (d) erneutes Scheitern hält den Vermerk; (e) Mail inzwischen aus ⇒ Vermerk neutral verwerfen. |
| `tests/tdd/test_briefing_anchor_survives_dispatch_failure.py` | MODIFY | :1338-1380 (`test_email_fehler_reisst_sms_und_telegram_nicht_mehr_mit`) und :1553-1592 (`test_gescheiterte_email_neben_gelungener_sms_bleibt_in_der_diagnose`) auf die neue Regel umschreiben. |
| `tests/tdd/test_feat_3260_s2b1_trip_mail_nachholen.py` | CREATE | Neue Tests aller ACs, echte Transport-Nähte. |
| `docs/specs/modules/fix_1662_versandfehler_nachliefern.md`, `docs/adr/0018-*.md`, `docs/adr/0086-*.md` | MODIFY | Doku-Nachzug (siehe unten). |

### Out of Scope (Folgescheibe S2b2)

Das Mail-Nachholen für den Orts-Vergleich (`src/services/scheduler_dispatch_service.py`: Vermerk nach dem Clear, Ausnahme `sent` ⇒ drop im Nachhol-Urteil, Gruppen-Vertreter, `_send_catchup` mit `restrict_to_channel="email"`) ist ausdrücklich NICHT Teil dieser Scheibe. Es folgt als Scheibe S2b2 direkt danach, ebenso die Doku-Stellen `feat_2587_compare_briefing_nachholen` (:47, :228), `feat_3260_s2a_orte_zustellbilanz` AC-8 und `docs/reference/api_contract.md:1012`. Der Zwischenstand ist unter Known Limitations beschrieben.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `fix_1662_versandfehler_nachliefern` | Spec | Vorbild Versandfehler-Vermerk und Nachholer; AC-8 wird abgelöst |
| `feat_2587_compare_briefing_nachholen` | Spec | Geteilte Vermerk-Ablage `pending_briefings` (Trip + Orte) |
| `feat_3260_s2a_orte_zustellbilanz` | Spec | Parität: `email` in `failed_channels`, Code `email_send_failed` |
| `src/services/pending_briefings.py` | Modul | Vermerk-Ablage mit Lock und Read-Modify-Write |
| `src/services/user_tier.py` (`resolve_restricted_channel_flags`) | Modul | Kanal-Einschränkung `"email"` auf nur Mail |
| `src/services/send_outcomes.py` (`outcome_from_result`) | Modul | Erfolg = mindestens ein Kanal zugestellt |
| `src/services/briefing_log.py` | Modul | Versand-Historie nur mit zugestellten Kanälen |
| ADR-0018, ADR-0086, ADR-0095 | ADR | Nachhol-Regel, Erfolg heißt Zustellung, Kanal-Parität |

Kanäle: E-Mail (nachgeholt), Telegram, SMS, Premium-SMS (bleiben im Mail-Nachholen unberührt, kein Doppelversand).

## Implementation Details

1. **Vermerk-Feld:** `pending_briefings.py` bekommt `channels` als optionales Feld. `is_mail_only(entry)` ist wahr, wenn `entry.get("channels") == ["email"]`. Fehlt das Feld (Bestand), gilt „alle Kanäle". Schreiben bleibt Read-Modify-Write mit Merge, ein Vermerk je Trip (Schlüssel `trip_id`, Upsert).
2. **`notification_service.send_trip_report`:** Bei Mail-Fehler und mindestens einem zugestellten anderen Kanal wird `"email"` in `failed_channels` aufgenommen (Code `email_send_failed`), weiterhin ohne Ausnahme. Scheitern alle Kanäle, bleibt es bei der bisherigen Ausnahme.
3. **Mail-Vermerk schreiben:** In `_send_trip_report_outcome` bei Ausgang `sent`, `email in failed_channels` und nicht `on_demand`: kleine eigene Funktion schreibt den Vermerk mit `channels: ["email"]`. Reihenfolge ist zwingend: ERST `_clear_dispatch_error_marker` (:2094), DANN der Mail-Vermerk, sonst räumt der Erfolgs-Clear ihn im selben Lauf wieder.
4. **Nachhol-Zweig** (`_process_pending_markers`, dispatch_error-Zweig ab :1066): Ist der Vermerk Mail-only, wird `_send_trip_report_outcome(..., restrict_to_channel="email", catchup_prefix=prefix, mail_only_catchup=True)` aufgerufen. Der Hinweistext kommt unverändert aus `dispatch_error_hint`. Vor dem Versand prüft der Zweig, ob Mail für den Trip noch aktiv ist; sonst wird der Vermerk verworfen.
5. **Mail-Modus über eigenen Parameter `mail_only_catchup`** an `_send_trip_report_outcome`, NICHT über `on_demand=True` (das würde zugleich den Fehler-Vermerk unterdrücken). Im Mail-Modus entfallen: `_anchor_and_reset` (:2136, Anker und Alarm-Gedächtnis), `record_official_alerts_reported`/`settle` (:2116), `mark_first_briefing` (:2079), Radar-Throttle-Eintrag und `_clear_dispatch_error_marker`. Die Versand-Historie (`_append_briefing_log`) erhält genau einen Eintrag nur mit Kanal `email`.
6. **Erneutes Scheitern:** Scheitert die Mail im Nachholen erneut, wird der Mail-only-Vermerk neu geschrieben (`created_at` erhalten, `attempts` plus 1). Verfall über den Zieltag (`briefing_target_day_is_current`) begrenzt die Versuche. Ist die reguläre Stunde fällig (`due_trip_ids_now`), wird wie bisher gewartet.
7. **Kollisionen:** Voller Fehlschlag (alle Kanäle) ersetzt einen Mail-only-Vermerk durch einen vollen Vermerk. Regulärer Vollerfolg räumt ihn (die Mail kam ohnehin an).
8. Funktionen bleiben ≤50 LoC; die Seiteneffekt-Steuerung geschieht über einen kleinen Helfer, nicht durch weitere Verzweigungen im langen Hauptpfad.

## Expected Behavior

- **Input:** Geplantes Trip-Briefing (nicht on_demand), Mail scheitert, mindestens ein anderer Kanal stellt zu.
- **Output:** Briefing gilt als zugestellt; später genau eine Nachhol-Mail mit „Nachgeliefert"-Hinweis.
- **Side effects:** Ein Vermerk in `data/users/<user_id>/pending_briefings.json` mit `channels: ["email"]`; Go `BriefingHealth` zählt ihn als offen (sachlich richtig, Go ignoriert das Feld). Im Mail-Nachholen keine Anker-, Alarm-, Warnungs-, Radar- oder first_briefing-Wirkung.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_feat_3260_s2b1_trip_mail_nachholen.py`: echte Transport-Nähte (Mail-/SMS-/Telegram-Transport austauschbar), kein Mock-Theater, kein Dateiinhalt-Check.

- [ ] GIVEN Mail scheitert, Telegram stellt zu WHEN geplantes Briefing läuft THEN Ausgang sent und Mail-only-Vermerk liegt vor.
- [ ] GIVEN Mail-only-Vermerk WHEN Nachholer läuft THEN genau ein Mail-Versand mit Hinweis, kein Telegram-/SMS-/Premium-SMS-Versand, Vermerk weg.
- [ ] GIVEN Mail-Nachholen WHEN Lauf endet THEN Anker, Alarm-Gedächtnis, amtliche Warnungen, first_briefing und Radar-Throttle unverändert, Historie hat einen Eintrag nur `email`.
- [ ] GIVEN Mail scheitert beim Nachholen erneut THEN Vermerk bleibt mit altem `created_at`, Verfall über Zieltag.
- [ ] GIVEN Bestandsvermerk ohne `channels` THEN Nachholer sendet an alle Kanäle wie bisher.
- [ ] GIVEN voller Fehlschlag, regulärer Vollerfolg, fällige reguläre Stunde THEN Vermerk ersetzt, geräumt bzw. Warten.
- [ ] GIVEN Mail inzwischen abgeschaltet THEN Vermerk verworfen, nichts versendet.
- [ ] GIVEN Mail-Fehler plus Teilerfolg THEN `failed_channels` enthält `email`, Code `email_send_failed`.
- [ ] GIVEN zwei Nutzer THEN Vermerk und Nachholen von A berühren B nicht.
- [ ] GIVEN alle Kanäle scheitern bzw. Mail einziger Kanal THEN voller Vermerk wie bisher.

Umgeschriebene Alt-Tests in `tests/tdd/test_briefing_anchor_survives_dispatch_failure.py` (:1338-1380, :1553-1592): bisher „kein Vermerk bei Mail-Fehler neben SMS", künftig „Mail-only-Vermerk liegt vor, SMS und Telegram gehen weiterhin hinaus, Diagnose-Spur bleibt".

## Acceptance Criteria

- **AC-1:** Given ein geplantes Trip-Briefing (nicht on_demand), bei dem die Mail scheitert und Telegram oder SMS zustellen / When der Versandlauf endet / Then gilt das Briefing als zugestellt und ein Mail-only-Vermerk mit `channels: ["email"]` liegt vor, der trotz Erfolgs-Räumung im selben Lauf bestehen bleibt.
  - Test: Mail-Transport scheitern lassen, Telegram zustellen, danach Vermerk des Nutzers lesen und Ausgang prüfen.

- **AC-2:** Given ein Mail-only-Vermerk für einen Trip / When der Nachhollauf läuft / Then wird nur die Mail mit „Nachgeliefert"-Hinweis versendet, Telegram, SMS und Premium-SMS werden nicht erneut angesprochen, und der Vermerk ist danach weg.
  - Test: Transport-Nähte aller vier Kanäle zählen, nach dem Lauf Vermerk-Datei prüfen.

- **AC-3:** Given ein Mail-Nachholen läuft / When die Mail zugestellt ist / Then erfolgt kein Anker- oder Alarm-Gedächtnis-Reset, kein erneutes Erfassen oder Abschließen amtlicher Warnungen, kein first_briefing und kein Radar-Throttle-Eintrag, und die Versand-Historie erhält genau einen Eintrag nur mit Kanal email.
  - Test: Zustand von Anker, Alarm-Gedächtnis, Warnungs-Stand, Throttle und Historie vor und nach dem Nachholen vergleichen.

- **AC-4:** Given die Mail scheitert beim Nachholen erneut / When der Lauf endet / Then bleibt der Mail-only-Vermerk mit erhaltenem `created_at` bestehen und verfällt wie bisher über den Zieltag, ohne Endlosschleife.
  - Test: Zwei Nachholläufe mit scheiterndem Transport, danach Vermerk und Verfall am Folgetag prüfen.

- **AC-5:** Given ein Bestandsvermerk ohne Feld `channels` / When der Nachhollauf läuft / Then verhält er sich wie bisher und versendet an alle Kanäle, und das additive Feld wird per Read-Modify-Write ergänzt, ohne andere Einträge zu verändern.
  - Test: Vermerk ohne `channels` anlegen, Nachholen auslösen, Versand aller Kanäle prüfen.

- **AC-6:** Given ein Mail-only-Vermerk liegt vor / When ein voller Fehlschlag, ein regulärer Vollerfolg oder eine fällige reguläre Stunde eintritt / Then ersetzt der volle Fehlschlag den Vermerk durch einen vollen Vermerk, der Vollerfolg räumt ihn, und bei fälliger Stunde wird wie bisher gewartet.
  - Test: Drei Szenarien nacheinander gegen denselben Trip, jeweils Vermerk-Zustand prüfen.

- **AC-7:** Given ein Mail-only-Vermerk, die Mail ist für den Trip oder Nutzer inzwischen abgeschaltet / When der Nachhollauf läuft / Then wird der Vermerk neutral verworfen und nichts versendet.
  - Test: Mail-Kanal nach Vermerk-Anlage abschalten, Nachholen auslösen, Vermerk und Transporte prüfen.

- **AC-8:** Given Mail scheitert und ein anderer Kanal stellt zu / When das Ergebnis des Trip-Versands ausgewertet wird / Then führt `failed_channels` den Kanal `email` mit Code `email_send_failed`, in Parität zum Orts-Briefing.
  - Test: Ergebnis von `send_trip_report` mit scheiterndem Mail-Transport und zustellendem Telegram lesen.

- **AC-9:** Given zwei verschiedene Nutzer mit je einem Trip / When bei Nutzer A ein Mail-only-Vermerk entsteht und nachgeholt wird / Then bleiben Vermerke, Versand und Historie von Nutzer B unberührt.
  - Test: Zwei Nutzerverzeichnisse, Vermerk und Nachholen bei A, Zustand von B vorher/nachher vergleichen.

- **AC-10:** Given alle Kanäle scheitern oder die Mail ist der einzige Kanal und scheitert / When der Versandlauf endet / Then entsteht wie bisher ein voller Vermerk (ohne Kanal-Einschränkung) und kein Mail-only-Vermerk.
  - Test: Beide Konstellationen laufen lassen, Vermerk-Inhalt auf fehlendes `channels` prüfen.

## Definition of Done

- Neue Kern-Tests in `tests/tdd/test_feat_3260_s2b1_trip_mail_nachholen.py` (AC-1 bis AC-10) rot vor, grün nach der Änderung; umgeschriebene Tests in `tests/tdd/test_briefing_anchor_survives_dispatch_failure.py` und die übrigen Trip-Nachhol-Tests grün; `tests/test_success_status_guard.py` grün.
- Doku-Nachzug erledigt (fix_1662 AC-8 als abgelöst markiert, ADR-0018-Nachtrag, ADR-0086-Abgrenzung), `tests/test_adr_index_drift.py` grün.
- Nachweis auf Staging per `/e2e-verify`: Trip-Briefing mit E-Mail und Telegram verschickt, beide zugestellt (keine Regression im Normalfall).

## Known Limitations

- Zwischenstand nach S2b1: Der Trip holt eine gescheiterte Mail nach, der Orts-Vergleich erst nach S2b2 (Folgescheibe, direkt im Anschluss). Bis dahin gilt für Orte der Stand aus Scheibe A (Diagnose-Spur, `failed_channels`, kein Nachholen bei Teilerfolg).
- Wetter wird beim Nachholen neu geholt (wie beim bestehenden Nachholer); die Nachhol-Mail kann daher neuere Werte enthalten.
- Kollision Teilausfall + Mail-Fehler (regulärer Lauf, Bezug AC-6/Side effects): der volle Teilausfall-Vermerk hat Vorrang vor dem Mail-only-Vermerk (er erreicht bei der Nachlieferung alle Kanäle inkl. Mail). Test: `test_f004_teilausfall_und_mail_fehler_voller_vermerk_hat_vorrang`.

## Doku-Nachzug

- `fix_1662_versandfehler_nachliefern.md`: AC-8 (:320), Approval (:17-19), Invariante (:253) und Known Limitation (:393) durchstreichen mit „Abgelöst durch #3260 S2b1".
- ADR-0018: neuer Abschnitt `## Nachtrag 2026-11-30 (#3260 S2b)`.
- ADR-0086: ein Abgrenzungssatz (die Regel „Teilerfolg ohne Nachholen" gilt für Alarme, nicht für Briefing-Mails).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0018 (Nachtrag), ADR-0086 (Abgrenzungssatz); kein neues ADR
- **Rationale:** PO-Entscheid Variante C ergänzt die Nachhol-Regel aus ADR-0018 um den Teilerfolgs-Fall, gestützt auf Kanal-Parität (ADR-0095); eine Revision der Entscheidung wird als Nachtrag mit „Abgelöst durch" dokumentiert, nicht still geändert.

## Changelog

- 2026-11-30: Initial spec created (Scheibe S2b1: Feld `channels` + Trip; Orte folgen in S2b2)

## Nachtrag 2026-11-30 (#3260 S2b2)

- **Known Limitation „Zwischenstand nach S2b1“ (Orts-Vergleich erst nach S2b2) ist erledigt.** Der Orts-Vergleich holt eine gescheiterte Mail seit S2b2 ebenfalls nach, nach derselben Regel wie hier (Spec `docs/specs/modules/feat_3260_s2b2_orte_mail_nachholen.md`, Pendant zu diesem Trip-Vorgehen).
- Der Abschnitt „Out of Scope (Folgescheibe S2b2)“ bleibt als Historie stehen.
