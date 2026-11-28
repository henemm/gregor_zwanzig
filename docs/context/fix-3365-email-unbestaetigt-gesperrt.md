# Context: fix-3365-email-unbestaetigt-gesperrt

Issue #3365 — Reiter Zustellung: Briefing-E-Mail bei unbestätigter Adresse bedienbar, Versand weist sie ab.
Track: feature, Score 1 (Scope Low, Blast Radius Medium, Unsicherheit Low).

## Request Summary

Bei `email_verified: false` liefert `kanalStatus()` die E-Mail-Zeile als **bedienbar** (Warnpunkt, „unbestätigt“).
Der Versand (Python, Resend-Allowlist) weist Empfänger ohne `email_verified_at` aber ab — für Briefings UND Alarme.
Die Oberfläche verspricht also eine Zustellung, die nie kommt. #1510 AC-4 (freigegeben) verlangt: gesperrt.

## Ursache (belegt)

- `frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts:192-196` — Kommentar „Unbestaetigte Adresse
  wird beliefert (Bestandsverhalten)“, `bedienbar('email','warn', …)` bei `!p.email_verified`.
- `src/output/channels/email.py:240-300` `_load_resend_allowlist`: nur Adressen mit gesetztem `email_verified_at`;
  angewendet im primären Resend-Pfad (`:767`) und im Ersatz-Postausgang (`:497`). Gilt für jeden Mailversand
  (Briefing, Alarm, Test) → Sperre muss Briefing **und** Alarme betreffen (das tut `gesperrt()` bereits).

## Related Files

| Datei | Rolle |
|---|---|
| `frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts` | `kanalStatus()` — einzige Quelle für bedienbar/gesperrt (Spec #3202/#3440); Muster: SMS-unbestätigt-Zweig `:217-228` (`gesperrt(... ton:'warn', statusText 'unbestätigt', verb:'bestaetigen')`) |
| `frontend/src/lib/i18n/messages/{de,en}/zustellung.json` | neuer Grund-Schlüssel `zustellung.grund.email_unbestaetigt` nötig (DE „Adresse noch nicht bestätigt.“ = Wortlaut von `test_schicken.grund.email_unbestaetigt`) |
| `frontend/src/lib/components/molecules/testSchickenModell.ts:96-113` | Sonderzweig `emailUnbestaetigt()` (ADR-0092, „Sperre nur im Menü, nicht in der Zustellung“) — wird nach dem Fix toter Code, weil `briefingGesperrt` dann true ist; Grund/Verb kommen dann aus `kanalStatus` (gleicher Wortlaut ⇒ Menü-Verhalten unverändert) |
| `frontend/src/lib/components/shared/zustellung-tab/__tests__/zustellungModell.test.ts:178-194` | RED-Fall `email_unbestaetigt_briefing_nicht_bedienbar (route|vergleich)` steht als `todo` — Abschluss-Kriterium: ohne `todo`, unabgeschwächt grün |
| `frontend/src/lib/components/molecules/__tests__/test_schicken_modell.test.ts:196` | sichert ALTES Verhalten (`briefingGesperrt === false`) — muss auf das neue Verhalten umgestellt werden (#3440 hatte die Zustellung nur aus dem Scope ausgeklammert, keine PO-Entscheidung) |
| `frontend/src/lib/components/shared/zustellung-tab/ZustellungTab.svelte` | rendert Zeile/Schalter/Hinweis/Konto-Link aus `KanalStatus` — keine Änderung erwartet |
| `frontend/src/lib/components/shared/alarme-tab/alertChannelVorbelegung.test.ts` | weiterer Verwender von `kanalStatus` — prüfen, ob unbestätigt-Fixtures betroffen |

## Existing Patterns

- SMS unbestätigt: gesperrt mit Warnpunkt, Statustext „unbestätigt“, Grund „Nummer noch nicht bestätigt.“, Konto-Link
  „Im Konto bestätigen →“. E-Mail unbestätigt soll exakt diesem Muster folgen (Kanal-Parität, ADR-0095).
- `zaehler()` / `dringlichkeitZelle()` werten `verbunden` aus — gesperrte Kanäle zählen automatisch nicht.
- Gespeicherter Abo-Stand wird NICHT verändert (kein Replace; nur Anzeige/Bedienbarkeit) — Read-Modify-Write bleibt.

## Dependencies / Dependents

- Trip und Ortsvergleich nutzen denselben Code (`context="route"|"vergleich"`) — ein Fix wirkt in beiden.
- Test-Schicken-Menü (#3440) leitet Sperren aus `kanalStatus` ab.
- Backend unverändert: Go liefert `email_verified` (`internal/handler/auth.go:1211`), Python sperrt bereits.

## Existing Specs / ADRs

- `docs/specs/modules/fix_1510_versand_ziel_dedupe.md` AC-4 (E-Mail nur bei `email_verified: true` anklickbar).
- `docs/specs/modules/rework_3020_testtabelle.md:338-349` (todo-Fall → #3365).
- `docs/specs/modules/feat_2795_s3b_teil1_zustellung.md` AC-14/AC-16, `feat_3202_kanalzeile_mockup.md`, `feat_3440_test_schicken_menue.md` AC-5.
- ADR-0092 (Testmail nur an bestätigte Adresse), ADR-0066 (Login erfordert bestätigte Adresse — unbestätigt tritt
  v. a. nach Adresswechsel auf), ADR-0095 (Kanal-Parität), ADR-0104 (DE/EN über Katalog).

## Risks

- Bestandsnutzer mit unbestätigter Adresse und eingeschaltetem E-Mail-Briefing sehen danach evtl. die Warnbox
  „keine Briefing-Kanäle“ — korrekt, weil heute schon nichts ankommt.
- Bestehender Test (`test_schicken_modell.test.ts:196`) kodiert das alte Verhalten — bewusste Umstellung, kein Abschwächen.
- i18n-Paritätstests verlangen den neuen Schlüssel in DE und EN.

## Analysis

**Type:** Bugfix (Ursache belegt, siehe oben; Score 1 ⇒ Context + Analyse in einem Durchgang, keine parallelen Agenten nötig).

### Affected Files (Change Type)

| Datei | Change | Inhalt |
|---|---|---|
| `frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts` | MODIFY | `kanalStatus()`: `!p.email_verified` ⇒ `gesperrt('email', { ton:'warn', statusText:'unbestätigt', ziel, grund, sperre: ohnePunkt(grund), verb:'bestaetigen' })`; Kommentar „wird beliefert“ ersetzen (~10 LoC) |
| `frontend/src/lib/i18n/messages/de/zustellung.json` | MODIFY | `zustellung.grund.email_unbestaetigt`: „Adresse noch nicht bestätigt.“ |
| `frontend/src/lib/i18n/messages/en/zustellung.json` | MODIFY | `zustellung.grund.email_unbestaetigt`: „Address not confirmed yet.“ |
| `frontend/src/lib/components/molecules/testSchickenModell.ts` | MODIFY | toten Sonderzweig `emailUnbestaetigt()` entfernen (Sperre kommt nun aus `kanalStatus`, Wortlaut identisch) |
| `frontend/src/lib/components/shared/zustellung-tab/__tests__/zustellungModell.test.ts` | MODIFY | `todo` am Fall `email_unbestaetigt_briefing_nicht_bedienbar` entfernen; ergänzend Statustext/Konto-Verb/Alarm-Sperre prüfen |
| `frontend/src/lib/components/molecules/__tests__/test_schicken_modell.test.ts` | MODIFY | Zeile 196: Erwartung auf `briefingGesperrt === true` umstellen (Menü-Erwartungen bleiben wörtlich gleich) |

### Scope / Risk

~6 Dateien, < 40 LoC, nur Frontend-Anzeige-Modell. Risiko niedrig: Backend sperrt bereits; gespeicherter Abo-Stand bleibt unverändert.
Trip und Ortsvergleich gleichzeitig (ein Code).

### Technical Approach

1. RED: `todo` am vorhandenen Fall entfernen ⇒ rot; zusätzlich Fall: Alarme-Schalter gesperrt, Konto-Link „Im Konto bestätigen →“, Statustext „unbestätigt“, Grund „Adresse noch nicht bestätigt.“; Gegenprobe bestätigt = bedienbar.
2. GREEN: E-Mail-Zweig an SMS-unbestätigt-Muster angleichen, Katalogschlüssel DE/EN, toten Menü-Sonderzweig entfernen.
3. E2E auf Staging: Prüfkonto mit unbestätigter Adresse ⇒ Reiter Zustellung in Trip und Orten zeigt E-Mail gesperrt; Konto mit bestätigter Adresse bedienbar.

### Dependencies

Verwender von `kanalStatus`: `ZustellungTab.svelte`, `testSchickenModell.ts`, `alertChannelVorbelegung.test.ts` (nur bestätigte Fixtures). Kein Backend, kein Datenmodell.

### Open Questions

Keine. #1510 AC-4 ist freigegeben und verlangt die Sperre; #3440 hatte die Zustellung nur aus dem Scope ausgeklammert (keine PO-Entscheidung dagegen).
