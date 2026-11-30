# Context: #3602 Betreiber-Mail bei jeder neuen Nutzer-Anmeldung

## Request Summary

PO-Entscheidung 2026-11-30 (AskUserQuestion): bei **jeder** neuen Kontoanlage eine Mail an die Betreiber-Adresse (eine je Anmeldung, keine Sammelmail). Inhalt: Kennung, E-Mail-Adresse, Anmeldeweg, Sprache, Zeitpunkt. Testkonten ausgenommen. PO-Auftrag: direkt umsetzen.

Anlass: Prod hat am 2026-11-30 nur 4 Konten (default, henning, steffi, validator-issue110); der PO würde externe Anmeldungen heute nicht bemerken.

## Related Files

| Datei | Rolle |
|---|---|
| `internal/mail/tier_change.go` | Vorbild: `BuildTierChangeRequestMail` (deutsch, Plain+HTML, `html.EscapeString`, `Lang: i18n.De`, Kommentar `i18n-log`) |
| `internal/handler/auth.go` ~2168-2210 | Vorbild-Versand: `sendTierChangeMailFn = mail.SendWithFallback` (Testnaht), `sendTierChangeNotification` (PoEmail/SMTPHost leer → nur Log; Fallback-Transport; 15 s Timeout, synchron) |
| `internal/handler/auth.go:111` `RegisterHandlerWithInvites`, ~299 `createUserFn` | Neuanlage Weg 1: Passwort, optional Einladung (`redeemed != nil`) |
| `internal/handler/auth_oauth.go` ~285 `createOAuthUser` (Pfad `AddressFree`) | Neuanlage Weg 2: Google. `linkGoogleAccount`/`takeOverGoogleAccount` sind KEINE Neuanlage |
| `internal/handler/passkey.go` ~658 `s.CreateUser(newUser)` | Neuanlage Weg 3: Passkey |
| `internal/handler/auth_magic.go` ~311 `createMagicLinkUser` | Neuanlage Weg 4: E-Mail-Code |
| `internal/handler/account_unbestaetigt.go` | verdrängt unbestätigte Konten; legt selbst nichts an (Neuanlage danach über Weg 1/3) |
| `internal/model` `IsTestAccount(u)` (`mail.IsTestUser` Alias) | Testkonto-Filter (`is_test_user`, Fixture `tg-live-e2e`) |
| `internal/config/config.go:13` | `DefaultPoEmail = gregor_zwanzig@henemm.com`, `GZ_PO_EMAIL` |
| `internal/mail/sender.go` ~439 `recipientBlocked` | Resend-Guard lässt die PO-Adresse (aus `GZ_PO_EMAIL`/Default) durch (#2147 AC-16) |

## Existing Patterns

- Betreiber-Mails bleiben deutsch (ADR-0104, Spec `docs/specs/modules/i18n_g4_go_mails_2678.md`).
- Versand-Naht als Paketvariable (`sendXxxMailFn`) wird in Handler-Tests ersetzt — das ist die Transportgrenze, kein Mock-Theater.
- Kontomails (`sendAccountNotice`): Versandfehler nie roh/mit Adresse loggen (`mail.MaskAddrForLog`).

## Dependencies / Dependents

- Keine neue Konfiguration, keine neue Dependency, kein Datenmodell-Change.
- Registrierungsantwort (201) und Verifikationsmail dürfen sich nicht ändern; Benachrichtigung muss asynchron sein (Anmeldung nie blockieren).

## Existing Specs

- `docs/specs/modules/i18n_g4_go_mails_2678.md` (Betreiber-Mail bleibt deutsch)
- `docs/specs/modules/adresswechsel_nach_bestaetigung.md` (AC-16 PO-Adresse im Guard)

## Risks

1. **Staging-Empfänger:** `gregor-api-staging` hat kein eigenes `GZ_PO_EMAIL` (geprüft 2026-11-30: weder Unit-Environment noch `/home/hem/gregor_zwanzig_staging/.env`) → Default = echte Betreiber-Adresse. Jede Nicht-Testkonto-Registrierung auf Staging (Validatoren, E2E) würde den PO anschreiben. In der Analyse entscheiden (z. B. Staging-`GZ_PO_EMAIL` auf das Stalwart-Testpostfach `gregor-staging@henemm.com` setzen; betrifft auch Level-Antrag-Mails auf Staging).
2. Doppelmeldung bei Verdrängung unbestätigter Konten — nur eine Mail für die tatsächliche Neuanlage.
3. Fehlerpfad nach `CreateUser` (Rollback bei `ProvisionUserDirs`-Fehler) darf nicht mailen → Aufruf erst nach erfolgreicher Persistenz.
4. Scoping: 4 Neuanlage-Wege + 2 neue Dateien + Tests ≈ 6–7 Dateien / ~220 LoC — an der Grenze; gemeinsamer Helfer hält die Aufrufstellen bei je ~3 LoC.
5. Goroutine im Test: asynchroner Versand muss deterministisch prüfbar sein (Naht schreibt in Kanal/WaitGroup).

## Analysis

**Type:** Feature (neu, erweitert das Muster der Level-Antrag-Betreiber-Mail)

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `internal/mail/new_user.go` | CREATE (~55) | `BuildNewUserMail(userID, email, way, lang string, at time.Time) Mail` — deutsch, Plain+HTML, `html.EscapeString`, `Lang: i18n.De`, `i18n-log`; leere Sprache/Adresse → „nicht gesetzt" |
| `internal/handler/new_user_notice.go` | CREATE (~60) | `notifyNewUser(cfg, u *model.User, way string)`; Naht `sendNewUserMailFn = mail.SendWithFallback`; `newUserNoticeWG sync.WaitGroup`; Testkonto / `PoEmail` leer / `SMTPHost` leer → synchron zurück (nur Log); sonst Goroutine mit 15 s Timeout, Fehlerlog nur maskiert |
| `internal/handler/auth.go` | MODIFY (+~4) | nach `dispatchVerificationMail` (~Z. 319), vor 201: Weg „Passwort" bzw. „Passwort mit Einladung" (`redeemed != nil`) |
| `internal/handler/auth_oauth.go` | MODIFY (+~2) | nach `dispatchVerificationMail` (~Z. 294), nur Pfad `createOAuthUser` (nicht link/takeOver): „Google" |
| `internal/handler/passkey.go` | MODIFY (+~2) | nach `dispatchVerificationMail` (~Z. 671): „Passkey" |
| `internal/handler/auth_magic.go` | MODIFY (+~4) | `resolveMagicLinkAccount` bekommt `cfg` (einziger Aufrufer ~Z. 219), Aufruf im Zweig `AddressFree` nach erfolgreicher Anlage: „E-Mail-Code" |
| `internal/handler/new_user_notice_test.go` | CREATE (~110) | alle Wege über die echten Handler, nur Versandnaht ersetzt |

### Scope / Risk

~7 Dateien, ~240 LoC. Dateilimit (4–5) überschritten, LoC im Limit; Begründung: vier getrennte Anlagestellen mit je 2–4 Zeilen Aufruf, Logik nur in zwei neuen Dateien. Ein Schnitt (Passkey/E-Mail-Code später) würde der PO-Vorgabe „jede Anmeldung" widersprechen → in der Spec als bewusste Ausnahme ausweisen.
Risiko niedrig: Anmeldung/Antwort/Verifikationsmail unverändert; Benachrichtigung asynchron und fail-soft; bestehende Handler-Tests mit leerem `cfg.PoEmail` bleiben still.

### Technical Approach

Variante „C/D" der Bewertung: zwei neue Dateien + vier Aufrufstellen nach erfolgreicher Persistenz (Rollback-Pfade kehren vorher zurück). Verdrängung unbestätigter Konten legt nichts an → keine Doppelmeldung. Tests deterministisch über gepufferten Kanal in der Naht + `newUserNoticeWG.Wait()`, keine Sleeps.

### Dependencies / Betrieb

- Staging: `GZ_PO_EMAIL` fehlt dort → Default = echte Betreiber-Adresse; Playwright-Helfer (`frontend/e2e/helpers.ts:242`), `bundle-i.staging.setup.ts:53`, `scripts/staging_e2e_user_en.py:113` registrieren Nicht-Testkonten. **Vor dem Staging-Deploy** auf dem Server `GZ_PO_EMAIL=gregor-staging@henemm.com` für `gregor-api-staging` setzen (Server-Env, kein Code) und prüfen, dass der Staging-SMTP-Host kein Resend-Host ist (`rawContainsTestMailbox` würde sonst blocken). Positive E2E dann über das Stalwart-Testpostfach.
- Keine neue Dependency, keine neue Config-Variable, kein Datenmodell-Change.

### Open Questions

Keine Produktfragen offen (PO-Entscheidung „Mail je Anmeldung" deckt alle vier Wege).
