---
entity_id: neue_anmeldung_betreiber_mail
type: feature
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: 3602-betreiber-mail-neue-anmeldung
tags: [auth, mail, betreiber, go-api]
---

# Betreiber-Mail bei jeder neuen Nutzer-Anmeldung (#3602)

## Approval

- [ ] Approved

## Purpose

Der Betreiber (PO) bekommt bei jedem neu angelegten Nutzerkonto genau eine Mail an die Betreiber-Adresse (`cfg.PoEmail`, `GZ_PO_EMAIL`). So bemerkt er externe Anmeldungen, die er heute nicht sieht (Prod hat nur 4 Konten). Testkonten sind ausgenommen.

## Source

- **File:** `internal/handler/new_user_notice.go` (neu), `internal/mail/new_user.go` (neu)
- **Identifier:** `notifyNewUser`, `BuildNewUserMail`

> Schicht: Go-API (`internal/`). Kein Frontend, kein Python-Core. Kein Trip/Ortsvergleich-Pendant. Es ist keine Briefing- oder Alarm-Änderung, daher gibt es keine Kanal-Parität. Betreiber-Mail ist nur E-Mail (wie die Level-Antrag-Mail). Mandantentrennung: die Mail trägt nur die Kennung des neu angelegten Kontos aus dem Anlage-Vorgang, nie `"default"`.

## Scope

- **LoC:** ~240
- **Files:** 7 (2 neu Produktion, 4 Aufrufstellen mit je 2-4 Zeilen, 1 Testdatei)
- **Effort:** low-medium

**Scope-Ausnahme (bewusst):** Das Dateilimit von 4-5 wird überschritten. Es gibt vier getrennte Anlagewege (Passwort, Google, Passkey, E-Mail-Code). Der PO verlangt ausdrücklich „jede Anmeldung", ein Schnitt in Teiltickets würde das unterlaufen. Die Logik liegt nur in den zwei neuen Dateien, die Aufrufstellen sind klein. Die LoC bleiben im Limit.

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `internal/mail/new_user.go` | CREATE | `BuildNewUserMail(userID, email, way, lang string, at time.Time) Mail`: deutsch, Plain+HTML, HTML-Escaping, `Lang: i18n.De` |
| `internal/handler/new_user_notice.go` | CREATE | `notifyNewUser(cfg, u, way)`, Versandnaht `sendNewUserMailFn`, `newUserNoticeWG` |
| `internal/handler/auth.go` | MODIFY | Aufruf nach `dispatchVerificationMail`, vor der 201-Antwort: „Passwort" bzw. „Passwort mit Einladung" |
| `internal/handler/auth_oauth.go` | MODIFY | Aufruf nur im Pfad `createOAuthUser`: „Google" |
| `internal/handler/passkey.go` | MODIFY | Aufruf nach erfolgreicher Anlage: „Passkey" |
| `internal/handler/auth_magic.go` | MODIFY | `resolveMagicLinkAccount` erhält `cfg`, Aufruf im Zweig `AddressFree` nach erfolgreicher Anlage: „E-Mail-Code" |
| `internal/handler/new_user_notice_test.go` | CREATE | Go-Handler-Tests über die echten Handler |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `mail.SendWithFallback` | function | Versand mit Fallback-Transport, hinter Naht `sendNewUserMailFn` |
| `mail.MaskAddrForLog` | function | Fehlerlog ohne Klartext-Adresse |
| `model.IsTestAccount` | function | Testkonten ausnehmen |
| `config.Config.PoEmail` / `SMTPHost` | config | Empfänger und Versandfähigkeit (keine neue Variable) |
| `sendTierChangeNotification` (`auth.go`) | Vorbild | Muster Naht, PoEmail/SMTPHost-Prüfung, 15-s-Timeout |
| `BuildTierChangeRequestMail` (`mail/tier_change.go`) | Vorbild | Aufbau deutscher Betreiber-Mail |
| `mail.recipientBlocked` (`sender.go`) | guard | Resend-Guard lässt die PO-Adresse durch (#2147 AC-16) |

Keine neue Dependency, keine neue Config-Variable, kein Datenmodell-Change.

## Implementation Details

**Mail-Inhalt (Deutsch, Betreiber-Text nach ADR-0104, Kommentar `i18n-log`):** Kennung, E-Mail-Adresse, Anmeldeweg, Sprache (leer wird zu „nicht gesetzt"), Zeitpunkt. Betreff: `Gregor 20 — Neue Anmeldung (<Anmeldeweg>)`. Anmeldeweg-Werte: „Passwort", „Passwort mit Einladung", „Google", „Passkey", „E-Mail-Code". Keine Passwörter, Tokens oder Hashes. Leere Adresse wird zu „nicht gesetzt". Werte im HTML mit `html.EscapeString`.

**Versand `notifyNewUser(cfg, u, way)`:**
1. Testkonto (`model.IsTestAccount`) oder `cfg.PoEmail` leer oder `cfg.SMTPHost` leer: sofort zurück, nur Log, keine Mail.
2. Sonst: Goroutine (`newUserNoticeWG.Add/Done`) mit 15 s Timeout, Versand über `sendNewUserMailFn` (Default `mail.SendWithFallback`). Fehler werden nur maskiert geloggt (`MaskAddrForLog`), nie propagiert (fail-soft).
3. Die Anmeldung wartet nie auf den Versand. Statuscode, Antwort und Verifikationsmail bleiben unverändert.

**Aufrufstellen:** immer nach erfolgreicher Persistenz (`CreateUser` und `ProvisionUserDirs` ohne Fehler). Rollback- und Fehlerpfade kehren vorher zurück und mailen daher nicht.
- Passwort: nach `dispatchVerificationMail`, Weg „Passwort mit Einladung", wenn `redeemed != nil`.
- Google: nur `createOAuthUser`. `linkGoogleAccount` und `takeOverGoogleAccount` sind keine Neuanlage und rufen nichts auf. Login bestehender Konten ebenfalls nicht.
- Passkey: nach der Anlage in der Passkey-Registrierung.
- E-Mail-Code: nur Zweig `AddressFree` (neues Konto). Magic-Link-Login bestehender Konten ruft nichts auf.
- Verdrängung unbestätigter Konten (`account_unbestaetigt.go`) legt nichts an. Die anschließende Neuanlage läuft über Weg Passwort oder Passkey und löst genau eine Mail aus.

**Betrieb (kein Code):** Vor dem Staging-Deploy `GZ_PO_EMAIL=gregor-staging@henemm.com` für `gregor-api-staging` im Server-Env setzen. Ohne diese Einstellung gilt der Default und jede Nicht-Testkonto-Registrierung auf Staging (Validatoren, Playwright-Helfer) würde den echten Betreiber anschreiben. Außerdem prüfen, dass der Staging-SMTP-Host kein Resend-Host ist, sonst blockt `rawContainsTestMailbox`. Prod: `GZ_PO_EMAIL`/Default bleibt die Betreiber-Adresse.

## Expected Behavior

- **Input:** erfolgreiche Neuanlage eines Nicht-Testkontos über einen der vier Wege.
- **Output:** genau eine Mail an `cfg.PoEmail` mit den oben genannten Feldern. Die Anmeldeantwort bleibt unverändert.
- **Side effects:** asynchroner SMTP-Versand. Bei fehlender Konfiguration oder Versandfehler nur ein Log-Eintrag.

## Test Plan

### Automated Tests (TDD RED)

Kernschicht: Go-Handler-Tests in `internal/handler/new_user_notice_test.go` über die **echten Handler**. Ersetzt wird nur die Transportgrenze `sendNewUserMailFn` (schreibt in einen gepufferten Kanal). Warten über `newUserNoticeWG.Wait()`, deterministisch ohne Sleeps.

- [ ] Registrierung per Passwort liefert 201 und genau eine Mail mit Weg „Passwort"
- [ ] Registrierung mit Einladung liefert Weg „Passwort mit Einladung"
- [ ] Google-Neuanlage liefert Weg „Google", Google-Login, Verknüpfung und Übernahme bestehender Konten liefern keine Mail
- [ ] Passkey-Registrierung liefert Weg „Passkey"
- [ ] E-Mail-Code mit neuer Adresse liefert Weg „E-Mail-Code", mit bestehendem Konto keine Mail
- [ ] Testkonto: keine Mail
- [ ] `PoEmail` leer oder `SMTPHost` leer: keine Mail, Anmeldung gelingt
- [ ] Versandfehler der Naht: Anmeldung gelingt, Fehlerlog ohne Klartext-Adresse
- [ ] Verdrängung eines unbestätigten Kontos: genau eine Mail
- [ ] Zwei Anmeldungen nacheinander: zwei Mails mit je eigener Kennung
- [ ] Fehlerpfad (Rollback nach `CreateUser`): keine Mail

Live-E2E (nur in `/e2e-verify` auf Staging): Registrierung eines Nicht-Testkontos, die Mail kommt im Stalwart-Postfach `gregor-staging@henemm.com` an. Ein Testkonto löst keine Mail aus.

## Definition of Done

- Alle ACs durch die Go-Handler-Tests in `internal/handler/new_user_notice_test.go` grün nachgewiesen (Kernschicht, ohne Netz), CI mit allen 6 Checks grün.
- Mutations-Gegenprobe des Adversary: jede Verfälschung (Aufruf entfernt, Testkonto-Filter entfernt, falscher Anmeldeweg) wird von einem Test gefangen.
- Staging: `GZ_PO_EMAIL=gregor-staging@henemm.com` für `gregor-api-staging` gesetzt; Registrierung eines Nicht-Testkontos erzeugt genau eine Mail im Stalwart-Postfach, eine Testkonto-Registrierung keine.
- Prod deployt, Selftest Exit 0, Issue #3602 geschlossen.

## Acceptance Criteria

- **AC-1:** Given ein neuer Nutzer ohne Konto und konfigurierter Betreiber-Adresse / When er sich per Passwort registriert / Then bekommt die Betreiber-Adresse genau eine Mail mit Kennung, E-Mail-Adresse, Anmeldeweg „Passwort", Sprache und Zeitpunkt, und der Nutzer erhält unverändert seine Registrierungsantwort.
  - Test: Registrierung über den echten Handler, die Mail wird an der Versandnaht aufgefangen.

- **AC-2:** Given eine Registrierung mit gültiger Einladung / When das Konto angelegt wird / Then lautet der Anmeldeweg in Mail und Betreff „Passwort mit Einladung".
  - Test: Registrierung mit eingelöster Einladung, Betreff und Weg werden geprüft.

- **AC-3:** Given eine Google-Anmeldung mit unbekannter Adresse / When das Konto neu angelegt wird / Then geht genau eine Mail mit Anmeldeweg „Google" raus.
  - Test: Google-Callback über den echten Handler, Mail an der Versandnaht.

- **AC-4:** Given ein bestehendes Konto / When der Nutzer sich per Google oder E-Mail-Code anmeldet oder ein Google-Konto verknüpft bzw. übernommen wird / Then geht keine Mail an die Betreiber-Adresse.
  - Test: jeweilige Handler-Aufrufe mit bestehendem Konto, Kanal bleibt leer.

- **AC-5:** Given ein neuer Nutzer registriert einen Passkey / When das Konto angelegt wird / Then geht genau eine Mail mit Anmeldeweg „Passkey" raus.
  - Test: Passkey-Registrierung über den echten Handler.

- **AC-6:** Given eine unbekannte Adresse / When sich der Nutzer erstmals per E-Mail-Code anmeldet und ein Konto entsteht / Then geht genau eine Mail mit Anmeldeweg „E-Mail-Code" raus.
  - Test: Magic-Link-Anmeldung mit freier Adresse über den echten Handler.

- **AC-7:** Given ein Testkonto (`is_test_user` oder Test-Fixture) / When es neu angelegt wird / Then wird keine Mail an die Betreiber-Adresse versendet.
  - Test: Registrierung eines Testkontos, Kanal an der Versandnaht bleibt leer.

- **AC-8:** Given ein unbestätigtes Konto blockiert eine Adresse / When dieses Konto verdrängt und die Adresse neu registriert wird / Then geht genau eine Mail für die neue Anmeldung raus, keine zweite für die Verdrängung.
  - Test: Registrierung auf eine Adresse mit unbestätigtem Konto, genau eine Mail aufgefangen.

- **AC-9:** Given Betreiber-Adresse oder SMTP-Host sind nicht konfiguriert, oder der Versand schlägt fehl / When sich ein Nutzer registriert / Then gelingt die Anmeldung mit unverändertem Statuscode und Antwort, es wird keine Mail gesendet und der Fehler steht ohne Klartext-Adresse im Log.
  - Test: Registrierung mit leerer `PoEmail`, leerem `SMTPHost` und mit fehlschlagender Naht.

- **AC-10:** Given die Anlage des Kontos schlägt nach dem Schreiben fehl und wird zurückgerollt / When die Registrierung mit Fehler endet / Then wird keine Mail an die Betreiber-Adresse gesendet.
  - Test: Registrierung mit erzwungenem Fehler beim Anlegen der Nutzerverzeichnisse, Kanal bleibt leer.

- **AC-11:** Given zwei Nutzer registrieren sich nacheinander / When beide Konten angelegt sind / Then enthält jede Mail die Kennung und Adresse des jeweils eigenen Kontos, nie die des anderen.
  - Test: zwei Registrierungen nacheinander, beide Mails werden verglichen.

- **AC-12:** Given eine Anmeldung mit Sonderzeichen in der Adresse / When die Mail gebaut wird / Then enthält sie weder Passwörter noch Tokens, und eine leere Sprache erscheint als „nicht gesetzt", HTML-Zeichen sind escaped.
  - Test: Registrierung mit Sonderzeichen und ohne Sprache, Inhalt von Plain- und HTML-Teil wird geprüft.

## Known Limitations

- Eine Mail je Anmeldung, keine Sammelmail oder Zusammenfassung.
- Bei Versandfehler wird nicht wiederholt (fail-soft, nur Log).
- Betreiber-Text ist nur Deutsch (ADR-0104), unabhängig von der Sprache des Nutzers.
- Auf Staging gelten die Betriebsschritte (Server-Env), sonst wird der echte Betreiber angeschrieben. Das betrifft auch Level-Antrag-Mails dort.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Erweitert das bestehende Muster der Level-Antrag-Betreiber-Mail (`sendTierChangeNotification`). Keine neue Entscheidungsfläche (Kanäle, Provider, Datenmodell, Auth-Paradigma bleiben unberührt).

## Changelog

- 2026-11-30: Initial spec created (Issue #3602, PO-Entscheidung 2026-11-30)
