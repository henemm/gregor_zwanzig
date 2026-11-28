---
entity_id: fix_3365_email_unbestaetigt_gesperrt
type: bugfix
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
workflow: fix-3365-email-unbestaetigt-gesperrt
tags: [zustellung, email, kanalStatus, "#3365"]
---

# Fix #3365: E-Mail bei unbestätigter Adresse im Reiter Zustellung gesperrt

## Approval

- [ ] Approved

## Purpose

Im Reiter Zustellung (Trip und Ortsvergleich, ein gemeinsamer Code) ist der Kanal E-Mail bei unbestätigter Adresse (`email_verified: false`) heute bedienbar, obwohl der Versand solche Adressen für Briefings und Alarme abweist. Die Oberfläche verspricht damit eine Zustellung, die nie ankommt. Der Fix sperrt die Zeile nach dem Muster „SMS unbestätigt“ (#1510 AC-4, freigegeben).

## Source

- **File:** `frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts`
- **Identifier:** `kanalStatus()` (E-Mail-Zweig, Zeilen ~192-196; Muster: SMS-unbestätigt-Zweig ~217-228)

Ursache (belegt): Der E-Mail-Zweig liefert bei `!p.email_verified` `bedienbar('email','warn', …)` mit dem Kommentar „Unbestaetigte Adresse wird beliefert (Bestandsverhalten)“. Das Backend (`src/output/channels/email.py:240-300`, `_load_resend_allowlist`, angewendet bei `:767` und `:497`) lässt nur Adressen mit gesetztem `email_verified_at` zu, für jeden Mailversand (Briefing, Alarm, Test).

- **Schicht:** ausschließlich Frontend (`frontend/src/...`, SvelteKit). Go-API (`internal/handler/auth.go:1211` liefert `email_verified`) und Python-Core (sperrt bereits) bleiben unverändert.
- **Trip/Ortsvergleich-Teilung:** Ein Code für beide (`context="route"|"vergleich"`); der Fix wirkt automatisch in beiden, keine einseitige Neuanlage.
- **Mandantentrennung:** Keine Nutzerdaten werden bewegt; der Zustand kommt aus dem Profil des eingeloggten Nutzers. Zwei-Nutzer-Gegenprobe siehe AC-6.
- **Kanäle:** Betroffen ist die Bedienbarkeit des Kanals E-Mail für Briefing und Alarm; Telegram, SMS, Premium-SMS bleiben unverändert (Kanal-Parität, ADR-0095).

## Estimated Scope

- **LoC:** ~40 (+/-)
- **Files:** 6
- **Effort:** low

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts` | MODIFY | E-Mail-Zweig: `!p.email_verified` liefert `gesperrt('email', { ton:'warn', statusText:'unbestätigt', ziel, grund, sperre: ohnePunkt(grund), verb:'bestaetigen' })`; Kommentar „wird beliefert“ ersetzen |
| `frontend/src/lib/i18n/messages/de/zustellung.json` | MODIFY | Schlüssel `zustellung.grund.email_unbestaetigt` = „Adresse noch nicht bestätigt.“ |
| `frontend/src/lib/i18n/messages/en/zustellung.json` | MODIFY | Schlüssel `zustellung.grund.email_unbestaetigt` = „Address not confirmed yet.“ |
| `frontend/src/lib/components/molecules/testSchickenModell.ts` | MODIFY | Toten Sonderzweig `emailUnbestaetigt()` (Zeilen ~96-113) entfernen; Sperre, Grund und Verb kommen nun aus `kanalStatus` (gleicher Wortlaut, Menü-Verhalten unverändert) |
| `frontend/src/lib/components/shared/zustellung-tab/__tests__/zustellungModell.test.ts` | MODIFY | `todo` am Fall `email_unbestaetigt_briefing_nicht_bedienbar (route\|vergleich)` entfernen; Fälle für Statustext, Konto-Verb, Alarm-Sperre, Gegenprobe bestätigt ergänzen |
| `frontend/src/lib/components/molecules/__tests__/test_schicken_modell.test.ts` | MODIFY | Zeile ~196: Erwartung von `briefingGesperrt === false` auf `true` umstellen (bewusste Umstellung, #3440 hatte die Zustellung nur ausgeklammert; Menü-Erwartungen bleiben wörtlich gleich) |

Nicht geändert: `ZustellungTab.svelte` (rendert Zeile, Schalter, Hinweis und Konto-Link aus `KanalStatus`), `alertChannelVorbelegung.test.ts` (nur bestätigte Fixtures; nur prüfen).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `ZustellungTab.svelte` | component | Verwender von `kanalStatus`, rendert gesperrte Zeile ohne Änderung |
| `testSchickenModell.ts` | module | Test-Schicken-Menü leitet Sperren aus `kanalStatus` ab (#3440) |
| `alertChannelVorbelegung.test.ts` | test | weiterer Verwender von `kanalStatus`, nur bestätigte Fixtures |
| `zaehler()` / `dringlichkeitZelle()` | functions | werten `verbunden` aus; gesperrte Kanäle zählen automatisch nicht und zeigen „–“ |
| `src/output/channels/email.py` `_load_resend_allowlist` | backend (unverändert) | Grund der Sperre: Versand nur an Adressen mit `email_verified_at` |
| Bezug | docs | #1510 AC-4 (`fix_1510_versand_ziel_dedupe.md`), #3020 R1 (`rework_3020_testtabelle.md:338-349`), #3202, #3440 AC-5, ADR-0092, ADR-0095, ADR-0104, ADR-0066 |

## Implementation Details

1. RED: `todo` am vorhandenen Fall entfernen, Fälle für Statustext, Konto-Verb, Alarm-Sperre, Gegenprobe ergänzen und `test_schicken_modell.test.ts:196` umstellen; alles muss vor dem Fix rot sein.
2. GREEN: E-Mail-Zweig in `kanalStatus()` an das SMS-unbestätigt-Muster angleichen (gekürzte Adresse als Ziel, Warnpunkt, Statustext „unbestätigt“, Grund aus dem Katalog, Konto-Link „Im Konto bestätigen →“ über Verb `bestaetigen`); Katalogschlüssel in DE und EN anlegen; toten Menü-Sonderzweig entfernen.
3. Gespeicherter Abo-Stand wird nicht verändert (nur Anzeige und Bedienbarkeit; Read-Modify-Write bleibt, kein Replace).
4. Fehlende Adresse (kein E-Mail-Ziel) und bestätigte Adresse bleiben unverändert.

## Expected Behavior

- **Input:** Profil mit `email_verified: false` und vorhandener Adresse; Reiter Zustellung in Trip oder Ortsvergleich.
- **Output:** E-Mail-Zeile gesperrt (Warnpunkt, „unbestätigt“, gekürzte Adresse, Grund „Adresse noch nicht bestätigt.“, Link „Im Konto bestätigen →“), Briefing- und Alarm-Schalter nicht bedienbar, Kanal zählt nicht im Tabellenkopf, Dringlichkeit „–“.
- **Side effects:** Bestandsnutzer mit unbestätigter Adresse und eingeschaltetem E-Mail-Briefing sehen ggf. die Warnung „keine Briefing-Kanäle“; korrekt, weil heute schon nichts ankommt.

## Test Plan

### Automated Tests (TDD RED)

- [ ] `zustellungModell.test.ts`: Fall `email_unbestaetigt_briefing_nicht_bedienbar (route|vergleich)` ohne `todo` und unabgeschwächt grün
- [ ] `zustellungModell.test.ts`: GIVEN unbestätigte Adresse WHEN `kanalStatus('email')` THEN Alarm-Schalter gesperrt, Statustext „unbestätigt“, Verb `bestaetigen`, Grund „Adresse noch nicht bestätigt.“ (DE) bzw. „Address not confirmed yet.“ (EN)
- [ ] `zustellungModell.test.ts`: GIVEN bestätigte Adresse THEN bedienbar; GIVEN fehlende Adresse THEN Verhalten wie bisher
- [ ] `zustellungModell.test.ts`: GIVEN unbestätigte Adresse THEN zählt nicht in `zaehler()`, `dringlichkeitZelle()` liefert „–“
- [ ] `test_schicken_modell.test.ts`: `briefingGesperrt === true` bei unbestätigter Adresse; Menü-Texte und -Verben wörtlich wie bisher
- [ ] Zwei-Nutzer-Gegenprobe: Nutzer A (unbestätigt) gesperrt, Nutzer B (bestätigt) bedienbar
- [ ] i18n-Paritätstest: Schlüssel in DE und EN vorhanden
- [ ] Live-E2E auf Staging (Playwright, Prüfkonto, kein Mock): siehe AC-7

Keine Mocks; echte Modellfunktionen mit echten Profil-Fixtures (Test-Politik CLAUDE.md).

## Acceptance Criteria

- **AC-1:** Given ein Nutzer mit E-Mail-Adresse und `email_verified: false` / When er den Reiter Zustellung eines Trips oder Ortsvergleichs öffnet / Then ist die E-Mail-Zeile gesperrt mit Warnpunkt, Statustext „unbestätigt“, gekürzter Adresse als Ziel und dem Grund „Adresse noch nicht bestätigt.“ (EN: „Address not confirmed yet.“)
  - Test: `zustellungModell.test.ts` für `context` route und vergleich; der bisherige todo-Fall `email_unbestaetigt_briefing_nicht_bedienbar` läuft ohne `todo` und unabgeschwächt grün.

- **AC-2:** Given dieselbe unbestätigte Adresse / When der Nutzer versucht, den Briefing- oder den Alarm-Schalter der E-Mail-Zeile zu bedienen / Then sind beide Schalter gesperrt und zeigen den Grund; es erscheint der Link „Im Konto bestätigen →“
  - Test: Modell-Test prüft Sperre von Briefing und Alarm sowie Verb `bestaetigen`; Darstellung des Konto-Links im Reiter.

- **AC-3:** Given ein unbestätigter E-Mail-Kanal / When die Zusammenfassung im Tabellenkopf und die Dringlichkeits-Zelle berechnet werden / Then zählt E-Mail nicht als verbundener Kanal und die Dringlichkeit zeigt „–“
  - Test: `zaehler()`- und `dringlichkeitZelle()`-Fälle mit unbestätigter Adresse.

- **AC-4:** Given ein Nutzer mit bestätigter E-Mail-Adresse oder ganz ohne E-Mail-Adresse / When er den Reiter Zustellung öffnet / Then bleibt das Verhalten unverändert (bestätigt: bedienbar, fehlend: wie bisher) und ein gespeicherter Abo-Stand wird nicht verändert
  - Test: Gegenproben-Fälle im Modell-Test; Abo-Stand vor und nach der Modellberechnung identisch (kein Replace).

- **AC-5:** Given eine unbestätigte Adresse / When der Nutzer das Test-Schicken-Menü öffnet / Then zeigt es dieselbe Sperre mit demselben Wortlaut und Konto-Verb wie bisher, nun aus `kanalStatus` abgeleitet (der tote Sonderzweig `emailUnbestaetigt()` entfällt)
  - Test: `test_schicken_modell.test.ts`: `briefingGesperrt === true` (bewusst umgestellt von `false`), alle übrigen Menü-Erwartungen wörtlich unverändert.

- **AC-6:** Given Nutzer A mit unbestätigter und Nutzer B mit bestätigter Adresse / When jeder seinen Reiter Zustellung öffnet / Then sieht A die E-Mail-Zeile gesperrt und B bedienbar, ohne dass sich die Zustände gegenseitig beeinflussen
  - Test: Zwei-Nutzer-Fall im Modell-Test mit zwei getrennten Profilen; zusätzlich auf Staging mit zwei Konten (AC-7).

- **AC-7:** Given ein Prüfkonto auf Staging mit unbestätigter Adresse / When es den Reiter Zustellung in einem Trip und in einem Ortsvergleich öffnet / Then ist die E-Mail-Zeile in beiden gesperrt (Warnpunkt, „unbestätigt“, Link „Im Konto bestätigen →“), und ein Konto mit bestätigter Adresse sieht sie bedienbar
  - Test: Live-E2E (Playwright) gegen `https://staging.gregor20.henemm.com` mit Prüfkonto-Login, Elementprüfung im echten Browser, kein Mock.

## Definition of Done

- AC-1 bis AC-4 und AC-6 durch Frontend-Kern-Tests (`node --test`) belegt; der vorher als `todo` geführte Fall `email_unbestaetigt_briefing_nicht_bedienbar (route|vergleich)` läuft ohne `todo` und unabgeschwächt grün
- AC-5: bestehende Test-Schicken-Tests grün mit wörtlich unveränderten Menü-Texten; die Umstellung in `test_schicken_modell.test.ts` betrifft nur die Zustellungs-Erwartung
- i18n-Paritätstest grün (Schlüssel DE und EN)
- AC-7 auf Staging im echten Browser belegt (Trip und Ortsvergleich, Konto unbestätigt gesperrt, Konto bestätigt bedienbar)
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe, alle 6 CI-Checks grün, Produktion ausgeliefert, Selftest grün

## Known Limitations

- Nach Adresswechsel (ADR-0066) tritt „unbestätigt“ auf; die Sperre endet erst mit der Bestätigung im Konto. Es gibt keine Umgehung im Reiter.
- Backend-Verhalten (Allowlist) wird nicht geändert; der Fix gleicht nur die Oberfläche an.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der Fix setzt ADR-0092 (Testmail nur an bestätigte Adresse), ADR-0095 (Kanal-Parität) und ADR-0104 (Katalog DE/EN) konsequent um; er stellt eine freigegebene Anforderung (#1510 AC-4) her und trifft keine neue Entscheidung. Die frühere Aussage „Sperre nur im Menü, nicht in der Zustellung“ (ADR-0092) war nur ein Scope-Ausschluss von #3440, keine PO-Entscheidung.

## Changelog

- 2026-11-28: Initial spec created (Issue #3365)
