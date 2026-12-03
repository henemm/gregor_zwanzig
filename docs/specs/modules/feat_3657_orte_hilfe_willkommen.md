---
entity_id: feat_3657_orte_hilfe_willkommen
type: feature
created: 2026-12-03
updated: 2026-12-03
status: draft
version: "1.0"
workflow: feat-3657-orte-hilfe-willkommen
tags: [frontend, i18n, orte, bereichsname, hilfe, willkommen, epic-2791, s6]
---

# Hilfetexte und Willkommen-Text: „Orte-Abo“ statt „Ortsvergleich“ (#3657)

## Approval

- [ ] Approved

Freigabe-Grundlage: PO-Entscheidung ADR-0124 Nr. 10 („Der Bereich heißt einheitlich ‚Orte‘ (EN ‚Locations‘) … ‚Ortsvergleich‘ entfällt als Name in der Oberfläche“); Glossar `docs/reference/i18n_glossar.md` („Orte“, „Orte-Abo“); Vorgänger-Scheibe #3639 (PR #3649).

## Purpose

Nach #3639 heißt der Bereich in Menü, Liste und Anlegen „Orte“. Die Hilfeseite und der Willkommen-Text der Startseite sagen noch „Ortsvergleich“ bzw. „location comparison“. Diese Scheibe stellt genau diese drei Texte (je DE/EN) auf „Orte-Abo“ / „locations subscription“ um, ohne mehrere Orte vorauszusetzen.

## Source

- **File:** Kataloge `frontend/src/lib/i18n/messages/{de,en}/hilfe.json` und `{de,en}/home.json`; Glossar `docs/reference/i18n_glossar.md`
- **Identifier:** `hilfe.briefing.morgens`, `hilfe.briefing.abends`, `onboarding.willkommen.text`

> **Schicht-Hinweis:** Nur Katalogwerte im Frontend (`frontend/src/...`) und Glossar. Schlüsselnamen, Komponenten und Route bleiben (ADR-0107 Nr. 6). Keine Python-, Go- oder Mail-Wirkung.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Orte-Teilung (ADR-0097):** keine Komponente neu oder geändert.
> - **Mandantentrennung:** keine Datenbewegung.
> - **Kanäle (ADR-0095):** kein Briefing- oder Alarm-Inhalt betroffen; nur Anzeigetexte in der Oberfläche.
> - **DE/EN (ADR-0104):** jeder Wert in beiden Katalogen.

## Estimated Scope

- **LoC:** < 100 ohne Fixtures (6 Katalogwerte, 3 Test-Einträge, 1 neuer Test, 1 Glossarzeile)
- **Files:** 9
- **Effort:** low

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/i18n/messages/de/hilfe.json` | MODIFY | 2 Werte (`hilfe.briefing.morgens`, `.abends`) |
| `frontend/src/lib/i18n/messages/en/hilfe.json` | MODIFY | 2 Werte |
| `frontend/src/lib/i18n/messages/de/home.json` | MODIFY | `onboarding.willkommen.text` |
| `frontend/src/lib/i18n/messages/en/home.json` | MODIFY | `onboarding.willkommen.text` |
| `frontend/src/lib/i18n/__tests__/orte_hilfe_willkommen_3657.test.ts` | CREATE | neuer Test mit festen Literalen und SSR-Render |
| `frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts` | MODIFY | `GEAENDERT`: 3 Einträge mit bewusst neuem Wert |
| `frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts` | MODIFY | Gegenprobe auf einen Schlüssel umstellen, der den alten Namen noch trägt |
| `frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html` | MODIFY | DE-Render neu erzeugt |
| `frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html` | MODIFY | DE-Render neu erzeugt |
| `docs/reference/i18n_glossar.md` | MODIFY | Zeile „Ortsvergleich“: Hilfe/Willkommen umgestellt |

Die Golden-Fixture `fixtures/de_katalog_vor_i18n.json` bleibt unverändert. Keine Datei unter `tests/golden/` betroffen, keine Golden-Freigabe nach #1996 nötig.

**Out of Scope:** alle übrigen Restnamen (`home.cockpit.nebenher.*`, `home.planung.*`, `vergleich.hub.nicht_gefunden`, `onboarding.leer.beschreibung` sowie `onboarding.checkliste.trip_oder_vergleich`, `start.was.*`, `funktionen.*`, `fehler.*`, `versand.naechstes.beendet.vergleich`, `wetter.gesperrt.grund`) gehören zu #3734.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| Katalog-Mechanik `$t` | bestehend | Anzeige der Texte |
| `routes/hilfe/+page.svelte` | Komponente (unverändert) | rendert die Hilfe-Schlüssel |
| Willkommen-Karte (`EmptyKachel.svelte`/Startseite) | Komponente (unverändert) | rendert den Willkommen-Text |
| Prüfstand `routes/__tests__/onboardingSsr.ts` | Test-Hilfe | SSR-Render der echten Komponente |
| #3639 / PR #3649 | Vorgänger | Muster und Glossar-Stand |

## Implementation Details

Neue Werte (feste Sollwortlaute):

| Schlüssel | DE | EN |
|---|---|---|
| `hilfe.briefing.morgens` | Morgens kommt ein Briefing mit dem Wetter für die Etappe des Tages bzw. für dein Orte-Abo (Standard: 07:00 Uhr). | In the morning, a briefing arrives with the weather for the day's stage or for your locations subscription (default: 07:00). |
| `hilfe.briefing.abends` | … Die Zeiten stehen im Reiter Zustellung deines Trips bzw. Orte-Abos. (Satzanfang unverändert) | … The times are set in the Delivery tab of your trip or locations subscription. (Satzanfang unverändert) |
| `onboarding.willkommen.text` | Gregor schickt dir morgens und abends ein Briefing zu deinen Trips und Orte-Abos und meldet Alarme, wenn sich das Wetter ändert. Du kannst einen Trip oder ein Orte-Abo anlegen und vorab eine Testmail an deine bestätigte Adresse senden. | Gregor sends you a briefing every morning and evening for your trips and locations subscriptions and reports alerts when the weather changes. You can create a trip or a locations subscription and send a test email to your verified address beforehand. |

Vorgehen: Test zuerst rot, dann Kataloge, dann Bestandsprüfstände nachziehen. Der Wortlaut von `hilfe.briefing.abends` vor „Die Zeiten …“ bleibt wie im Katalog; die Umsetzung ersetzt nur den Schluss. Formulierung mit „Orte-Abo“ statt „deine Orte“ vermeidet die Mehrzahl-Falle (ADR-0124 Nr. 10).

Bestandsprüfstände:
- `deutsch_unveraendert.test.ts`: die drei Schlüssel in `GEAENDERT` mit dem neuen Wert eintragen (`hilfe.briefing.abends` steht dort bereits aus #2794 mit altem Wert und wird überschrieben).
- `hilfe.de.html` und `onboarding.de.html` aus dem echten Render neu erzeugen; übriger DE-Text bleibt byte-gleich.
- `glossar_konformitaet_de_en.test.ts` (ca. Zeile 104 und 145): Gegenprobe von `hilfe.briefing.morgens` auf `onboarding.checkliste.trip_oder_vergleich` umstellen, der den alten Namen noch trägt.
- Glossar: Zeile „Ortsvergleich“ nennt „Reste: Hilfe- und Erklärtexte“; nachziehen, dass Hilfe und Willkommen umgestellt sind.

## Expected Behavior

- **Input:** Nutzer öffnet die Hilfeseite oder die Startseite mit Willkommen-Karte in DE oder EN.
- **Output:** Briefing-Abschnitt der Hilfe und Willkommen-Text sprechen von „Orte-Abo“ bzw. „locations subscription“; „Ortsvergleich“/„comparison“ kommt dort nicht mehr vor.
- **Side effects:** keine.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `frontend/src/lib/i18n/__tests__/orte_hilfe_willkommen_3657.test.ts` (feste Literale, nicht aus dem Katalog gelesen; SSR der echten Komponenten; kein Mock):

- [ ] `ac1_hilfe_gerendert`: GIVEN Hilfeseite WHEN SSR in DE und EN THEN Briefing-Abschnitt enthält „Orte-Abo“ bzw. „locations subscription“, kein „Ortsvergleich“/„comparison“.
- [ ] `ac2_willkommen_gerendert`: GIVEN Willkommen-Karte WHEN SSR in DE und EN THEN Text nennt „Orte-Abos“/„Orte-Abo“ bzw. „locations subscriptions“/„a locations subscription“, kein alter Name.
- [ ] `ac3_katalog_literale`: GIVEN die drei Schlüssel WHEN Katalog DE/EN gelesen THEN Wert gleich Sollwortlaut (byte-genau) und kein Wert passt auf `/vergleich|comparison/i`.
- [ ] Bestandstests angepasst und grün: `deutsch_unveraendert`, `hilfe_zweisprachig`, `onboarding_zweisprachig`, `glossar_konformitaet_de_en`.

## Acceptance Criteria

- **AC-1:** Given die Hilfeseite in deutscher bzw. englischer Oberfläche / When der Abschnitt zum Briefing gerendert wird / Then nennt er „Orte-Abo“ bzw. „locations subscription“ (morgens und abends) und enthält weder „Ortsvergleich“ noch „comparison“.
  - Test: echter SSR-Render der Hilfeseite in DE und EN, Prüfung auf die festen Literale und Abwesenheit des alten Namens.

- **AC-2:** Given die Willkommen-Karte der Startseite in deutscher bzw. englischer Oberfläche / When sie gerendert wird / Then nennt der Text „Orte-Abos“ und „ein Orte-Abo“ bzw. „locations subscriptions“ und „a locations subscription“ und enthält keinen alten Namen („Ortsvergleich“, „comparison“).
  - Test: echter SSR-Render der Willkommen-Karte (Prüfstand `onboardingSsr.ts`) in DE und EN.

- **AC-3:** Given die Kataloge DE und EN / When die Schlüssel `hilfe.briefing.morgens`, `hilfe.briefing.abends` und `onboarding.willkommen.text` gelesen werden / Then entsprechen sie byte-genau dem Sollwortlaut dieser Spec und kein Text setzt mehrere Orte voraus (der Sollwortlaut nennt das Abo in der Einzahl „Orte-Abo“ / „locations subscription“ bzw. in der Mehrzahl nur „Orte-Abos“ als mehrere Abos, nie „deine Orte“ oder „alle Orte“; geprüft über den byte-genauen Literalvergleich).
  - Test: Vergleich gegen feste Literale im neuen Test (nicht aus dem Katalog abgeleitet) plus Abwesenheit von „vergleich“/„comparison“.

- **AC-4:** Given die Bestandsprüfstände (Deutsch-unverändert-Golden, DE-Fixtures, Glossar-Konformität) / When die Frontend-Tests laufen / Then sind alle grün, die drei Änderungen stehen bewusst in `GEAENDERT`, `hilfe.de.html` und `onboarding.de.html` sind neu erzeugt, die Glossar-Gegenprobe prüft `onboarding.checkliste.trip_oder_vergleich`, und der übrige deutsche Text bleibt byte-gleich.
  - Test: Läufe von `deutsch_unveraendert`, `hilfe_zweisprachig`, `onboarding_zweisprachig` und `glossar_konformitaet_de_en`.

- **AC-5:** Given das Glossar `docs/reference/i18n_glossar.md` / When die Zeile „Ortsvergleich“ gelesen wird / Then nennt sie Hilfe- und Willkommen-Texte als umgestellt und führt sie nicht mehr als Rest.
  - Test: Dokumentations-Prüfung (`# doc-compliance-test`) auf die aktualisierte Zeile; Nutzerverhalten ist durch AC-1 bis AC-3 belegt.

## Known Limitations

- Weitere Texte mit altem Namen bleiben bewusst bestehen und sind in #3734 erfasst (siehe Out of Scope).
- `onboarding.checkliste.trip_oder_vergleich` und weitere Schlüssel sind als Nebenbefund an #3734 gemeldet (Kommentar vom 2026-12-03).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine (setzt ADR-0124 Nr. 10 um)
- **Rationale:** reine Umsetzung einer bestehenden PO-Entscheidung auf drei Anzeigetexte; keine neue Entscheidungsfläche.

## Definition of Done

- [ ] AC-1 bis AC-3 durch den neuen Test belegt, vorher rot
- [ ] Bestandsprüfstände (GEAENDERT, zwei DE-Fixtures, Glossar-Test-Gegenprobe) nachgezogen, Frontend-Suite grün (AC-4)
- [ ] Glossar-Zeile „Ortsvergleich“ nachgezogen (AC-5)
- [ ] Adversary VERIFIED mit Mutations-Gegenprobe
- [ ] PR mit 6 CI-Checks grün, Staging-Abnahme, Prod-Deploy mit Selftest-Exit 0

## Changelog

- 2026-12-03: Erstfassung (Issue #3657, Rest aus #3639, Epic #2791 S6).
