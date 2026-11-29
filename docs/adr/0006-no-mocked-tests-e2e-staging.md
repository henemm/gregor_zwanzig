# ADR-0006: Keine gemockten Tests; echte E2E-Verifikation gegen Staging

- **Status:** Teilweise abgelöst durch [ADR-0094](0094-zwei-test-schichten-kern-und-live-e2e.md) — abgelöst ist nur Entscheidung Punkt 1 „echte Mails/echte API-Calls in allen Mail-/API-Tests“ (jetzt: deterministischer Kern mit aufgezeichneten Fixtures + Live-E2E-Schicht); Mock-Theater-Verbot, Dateiinhalt-Verbot, Bug-Nachweis aus Nutzersicht und Punkt 2 (E2E gegen Staging, Deploy-Gate) gelten weiter
- **Datum:** 2026-04-26 (E2E-gegen-Staging-Grundsatz, Issue #339)
- **Bezug:** `CLAUDE.md` → „Test-Politik: Zwei Schichten", „E2E-Verifikation & Deploy" (vormals „KEINE MOCKED TESTS", „E2E-Verifikation"); GitHub-Issues #339, #521, #564
- **Ergänzt durch:** [ADR-0054](0054-playwright-e2e-in-ci-ampel-positivliste.md) (schreibt fort), [ADR-0085](0085-ci-auto-deploy-nur-mit-echtem-e2e-verify-nachweis.md) (ergänzt)

## Kontext

Gemockte Tests beweisen, dass Code *gegen das Mock-Verhalten* funktioniert — nicht, dass er gegen
echte E-Mail-Server, echte Wetter-APIs oder die echte laufende App funktioniert. In einem Produkt,
dessen Kern „Briefing wird korrekt gerendert und tatsächlich zugestellt" ist, geben Mocks ein
falsches Sicherheitsgefühl. Ebenso beweist ein lokaler Neustart des Live-Servers nichts über den
deployten Stand (lokale Maschine = Produktion).

## Entscheidung

1. **Keine gemockten Tests** für E-Mail- und API-Verhalten. E-Mail-Tests senden echte Mails (über
   das Stalwart-Test-Postfach) und prüfen den Inhalt per IMAP; API-Tests machen echte API-Calls.
   Auch reine Dateiinhalt-Checks (`assert 'x' in file.read_text()`) sind kein Verhaltensnachweis.
   Mindestens ein Test muss den Bug aus **Nutzerperspektive** reproduzieren (rot vor Fix, grün danach).
   *Ausnahme:* Dokumentations-Compliance-Tests, markiert mit `# doc-compliance-test`.
2. **Echte E2E-Verifikation läuft nach dem Push gegen Staging** (`staging.gregor20.henemm.com`) —
   nie durch lokalen Neustart des Live-Servers. Der Prod-Deploy ist über einen Nachweis mit
   `verified_commit` + `staging_verdict` als **Hard Gate** abgesichert (#521); nach dem Deploy
   verifiziert ein Post-Deploy-Selftest gegen Produktion (#564).
   *Nachtrag #1382 (2026-07-26):* Der Nachweis liegt **commit-benannt** unter
   `.claude/e2e_verified/<sha>.json` — ein Nachweis je Stand, geschrieben und gelesen über
   dieselbe Auflösung. Die frühere einzelne Sammeldatei ist abgekündigt und wird nicht mehr
   gelesen; ein fehlender Nachweis für den Zielstand blockiert, statt auf einen fremden
   zurückzufallen. Dieselbe Bedingung gilt für Deploy-Gate und Post-Deploy-Selftest.

## Verworfene Alternativen

- **Unit-Tests mit Mocks für Mail/API** — verworfen: testen das Mock, nicht das echte Verhalten;
  haben in der Vergangenheit Defekte durchrutschen lassen.
- **Verifikation durch lokalen Live-Server-Neustart** — verworfen: gefährdet die Produktion und
  sagt nichts über den deployten Stand aus.

## Konsequenzen

- **Positiv:** Tests beweisen echtes Verhalten end-to-end; das Deploy-Gate verhindert, dass ein
  unverifizierter oder falscher Commit Produktion erreicht.
- **Negativ / Preis:** Tests sind langsamer und brauchen echte Infrastruktur (Test-Postfach,
  Staging, Credentials); die Verifikationskette ist aufwändiger als ein lokaler Testlauf.
- **Folgepflichten:** Test-Mails gehen nur an `gregor-test@henemm.com`; kein Sammelversand. Der
  jeweils passende Mail-Validator muss vor „E2E bestanden" Exit 0 liefern (siehe
  `docs/reference/mail_validators.md`).
  *Stand: Dauerregel — gilt bei jeder künftigen Änderung, kein offener Auftrag.*
