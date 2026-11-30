---
entity_id: fix_3576_legende_risiko
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: draft
version: "1.0"
workflow: fix-3576-legende-risiko
tags: [i18n, mail, html, adr-0104, epic-3047]
---

# Legenden-Präfix „Risk“/„RISK“ in deutschen HTML-Mails lokalisieren (#3576)

## Approval

- [ ] Approved

## Purpose

Deutsche HTML-Mails zeigen über der Farblegende noch das englische Wort „Risk“ (Ortsvergleich) bzw. „RISK“ (Trip-Briefing). Der Präfix soll in Deutsch „Risiko“/„RISIKO“ lauten und in Englisch byte-gleich bleiben (ADR-0104, Epic #3047, abgespalten aus #3074).

## Source

- **File:** `src/output/renderers/email/compare_html.py` (Zeile ~1739), `src/output/renderers/email/html.py` (Zeile ~1541)
- **Identifier:** Legenden-Präfix im Ortsvergleich-HTML-Renderer bzw. im Trip-Briefing-HTML-Renderer (feste Literale `Risk` / `RISK`)

> **Schicht:** Python-Core (`src/output/renderers/email/`). Kein Frontend, keine Go-API.
> **Trip/Ortsvergleich-Teilung:** beide Renderer-Pendants werden gleichzeitig und gleichartig angepasst; kein neuer Baustein.
> **Mandantentrennung:** keine Nutzerdaten bewegt; Sprache kommt wie bisher aus `lang` des Nutzers.
> **Kanäle:** nur HTML-Mail betroffen. SMS, Telegram, Premium-SMS und Klartext-Mail bleiben unverändert (Klartext-Legende hat kein Präfix).

## Estimated Scope

- **LoC:** ca. +2/-2 Quellcode, dazu neue Testdatei (~60) und Golden-Nachzug (Daten)
- **Files:** 2 Quelldateien, 1 neue Testdatei, ggf. 1 bestehender Test, DE-Goldens (ca. 22 Dateien in 5 Verzeichnissen, reine Daten) samt `FREIGABE.json`; Golden-Nachzug als eigener Commit
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `mail.tabelle.risiko` (`src/i18n/messages/{de,en}/mail.json`) | Katalogschlüssel | Vorhandener Wert „Risiko“/„Risk“, bereits im Tabellenkopf genutzt; kein neuer Schlüssel |
| `t()` (`src/i18n`) | Funktion | Katalog-Lookup nach `lang` |
| `tests/golden/**`, `FREIGABE.json` | Golden-Referenzen | DE-Goldens regenerieren, Freigabe-Art „fachlich“ |
| Renderer-Commit-Gate | Gate | Modus-Matrix-Test und Mail-Validator müssen frisch grün sein |
| `docs/reference/gates_und_ratschen.md` (Golden-Freigabe) | Regel | Vorgehen für Freigabe per `freigabe.py --art fachlich --beleg '#3576'` |

## Implementation Details

- `compare_html.py`: Literal `Risk` im Legenden-Präfix durch `t("mail.tabelle.risiko", lang)` ersetzen. Groß-/Kleinschreibung bleibt wie im Katalog; das CSS `text-transform:uppercase` macht daraus Großbuchstaben. EN bleibt „Risk“ (byte-gleich), DE „Risiko“.
- `html.py`: Literal `RISK` durch `t("mail.tabelle.risiko", lang).upper()` ersetzen. EN bleibt „RISK“ (byte-gleich), DE „RISIKO“.
- Keine Layout-Änderung: der Präfix ist ein Inline-Span, Zeilenumbruch ist erlaubt.
- Golden-Nachzug: DE-Goldens (`email/*.txt` ohne `.en`, `trip_briefing_aufbau/*`, `compare_briefing_aufbau/*`, `vergleichs_mail/*.de.html`, `amtliche_warnungen/*.de.html`) werden regeneriert. Vor der Freigabe wird dem PO eine Vorschauseite vorher/nachher gezeigt; danach `freigabe.py --art fachlich --beleg '#3576'`. EN-Goldens bleiben unverändert.
- Byte-vergleichende Fixtures unter `tests/fixtures/` und `tests/tdd/test_issue_911_mail_details.py` (AC-11 sucht „RISK“) werden nur angepasst, soweit sie bei DE-Render rot werden.
- Keine Gate-Konfiguration wird geändert.

## Expected Behavior

- **Input:** HTML-Mail (Trip-Briefing oder Ortsvergleich) wird für einen Nutzer mit `language=de` bzw. `language=en` gerendert.
- **Output:** DE: Legenden-Präfix „RISIKO“ (Trip) bzw. „Risiko“ (Vergleich, per CSS groß dargestellt). EN: unverändert „RISK“ bzw. „Risk“.
- **Side effects:** keine; nur DE-Goldens ändern sich.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_issue_3576_legende_risiko.py`, Prüfung am echt gerenderten Mail-HTML (kein Mock/Patch):

- [ ] Trip-Briefing DE gerendert: Legenden-Präfix enthält „RISIKO“, nicht „RISK“ (rot vor dem Fix).
- [ ] Ortsvergleich DE gerendert: Legenden-Präfix enthält „Risiko“, nicht „Risk“ (rot vor dem Fix).
- [ ] Trip-Briefing EN und Ortsvergleich EN: Legenden-Präfix „RISK“ bzw. „Risk“ wie bisher; EN-Goldens bleiben byte-gleich grün.
- [ ] Klartext-Teil der DE-Mail enthält weder „Risk“- noch neuen Präfix-Text in der Legende; Golden-Diff zeigt keine Klartext-Änderung.
- [ ] Bestehende Golden-, i18n-Paritäts- und #911-Tests grün (AC-11 ggf. sprachabhängig angepasst).

## Scope

**In:** Legenden-Präfix der HTML-Trip-Mail und der HTML-Vergleichs-Mail sprachabhängig aus dem Katalog (`mail.tabelle.risiko`); Nachzug der dadurch geänderten DE-Goldens/Fixtures; Testanpassung #911 AC-11.

**Out:** SMS, Telegram, Premium-SMS, Klartext-Mail, Tabellenkopf (bereits lokalisiert), neue Katalogschlüssel, Layout-/Farbänderungen.

## Definition of Done

- AC-1 bis AC-5 durch automatisierte Tests belegt, Kern-Testschicht grün.
- EN-Goldens byte-gleich; DE-Goldens fachlich freigegeben (PO-Vorschau vorher/nachher, Beleg #3576).
- Staging-Mail (DE) über den Mail-Validator geprüft, Prod-Deploy mit Selftest-Exit 0.

## Acceptance Criteria

- **AC-1:** Given ein Nutzer mit Sprache Deutsch und ein Trip-Briefing / When die HTML-Mail gerendert wird / Then steht über der Farblegende der Präfix „RISIKO“ und nirgends in der Legende das englische „RISK“.
  - Test: Trip-Briefing mit `lang=de` rendern und im gerenderten HTML den Legenden-Präfix prüfen; Nutzersicht der zugestellten Mail.

- **AC-2:** Given ein Nutzer mit Sprache Deutsch und ein Ortsvergleich / When die HTML-Mail gerendert wird / Then steht über der Farblegende der Präfix „Risiko“ (per Darstellung in Großbuchstaben) und nirgends das englische „Risk“.
  - Test: Ortsvergleich-Mail mit `lang=de` rendern und den Legenden-Präfix im HTML prüfen.

- **AC-3:** Given ein Nutzer mit Sprache Englisch / When Trip-Briefing und Ortsvergleich als HTML-Mail gerendert werden / Then bleibt die Ausgabe byte-gleich zu vorher („RISK“ bzw. „Risk“) und die EN-Goldens sind unverändert.
  - Test: EN-Mails rendern und gegen die unveränderten EN-Goldens byte-vergleichen.

- **AC-4:** Given die Änderung ist umgesetzt / When SMS, Telegram, Premium-SMS und der Klartext-Teil der Mail gerendert werden / Then ist deren Ausgabe unverändert; nur der HTML-Legenden-Präfix der DE-Mails unterscheidet sich.
  - Test: bestehende Kanal- und Klartext-Goldens laufen unverändert grün; Golden-Diff enthält nur HTML-Präfix-Zeilen.

- **AC-5:** Given die DE-Goldens wurden wegen des neuen Präfixes regeneriert / When die Freigabe im Manifest `FREIGABE.json` vermerkt wird / Then steht dort die Freigabe-Art „fachlich“ mit Beleg „#3576“, nachdem dem PO die Vorschau vorher/nachher gezeigt wurde.
  - Test: bestehender Wächter `tests/test_golden_freigabe.py` läuft grün (er wird rot, sobald eine geänderte Golden ohne passenden Vermerk im Repo liegt); Beleg der PO-Freigabe im Issue-Kommentar.

## Known Limitations

- „RISIKO“ ist breiter als „RISK“; wegen Inline-Span mit erlaubtem Zeilenumbruch unkritisch.
- Weitere englische Reste in Mails außerhalb des Legenden-Präfixes sind nicht Teil dieses Tickets (siehe #3074 und Epic #3047).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (folgt ADR-0104)
- **Rationale:** Nutzertexte kommen nur über den Katalog; der Fix nutzt den bestehenden Schlüssel und ändert keine Entscheidung.

## Changelog

- 2026-11-29: Initial spec created
