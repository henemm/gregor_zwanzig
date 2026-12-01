---
entity_id: fix_3645_legende_gruen
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: fix-3645-legende-gruen
tags: [i18n, mail, html, ampel, ratsche]
---

# Mail-Legende: Grün als „ohne Farbe“ erklären und Ratsche Vorlagen ⇒ Ampel-Leser (#3645)

## Approval

- [ ] Approved

## Purpose

Die Risiko-Legende der HTML-Mails (Trip-Briefing und Ortsvergleich) nennt Grün „unkritisch“, obwohl Zell-Hintergründe bei Grün bewusst ungefärbt bleiben. Die Beschriftung soll beides erklären (ungetönte Zelle und grüner Punkt = unbedenklich). Zusätzlich sichert eine neue Ratsche, dass jede Metrik mit Grenzwerten in einer Ampel-Vorlage auch wirklich von der Ampel gelesen wird oder als begründete Ausnahme benannt ist.

## Source

- **File:** `src/i18n/messages/de/mail.json`, `src/i18n/messages/en/mail.json` (Schlüssel `mail.legende.risk_gruen`)
- **Identifier:** Katalogwert `mail.legende.risk_gruen`; gelesen von `_render_legend` (`src/output/renderers/email/compare_html.py`) und `_RISK_LEGEND_ITEMS` (`src/output/renderers/email/html.py`)

> **Schicht:** Python-Core (Katalog `src/i18n/`, Renderer `src/output/renderers/email/`). Kein Frontend, keine Go-API, kein Renderer-Code geändert.
> **Trip/Ortsvergleich-Teilung:** beide Legenden lesen denselben Schlüssel; eine Katalogänderung wirkt gleichzeitig und gleichartig, kein neuer Baustein.
> **Mandantentrennung:** keine Nutzerdaten bewegt; Sprache kommt wie bisher aus `language` des Nutzers.
> **Kanäle:** nur HTML-Mail betroffen. SMS, Telegram, Premium-SMS und Klartext-Mail (keine Legende) bleiben unverändert.

## Estimated Scope

- **LoC:** ca. +2/-2 Katalog, neue Testdatei (~80), Golden-Nachzug (Daten)
- **Files:** 2 Katalogdateien, 1 neue Testdatei, Goldens mit Legende (DE und EN) samt `FREIGABE.json`; Golden-Nachzug als eigener Commit
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `mail.legende.risk_gruen` | Katalogschlüssel | Einziger geänderter Wert (DE/EN), kein neuer Schlüssel |
| `t()` (`src/i18n`) | Funktion | Katalog-Lookup nach Sprache |
| `app.ampel.AMPEL_LESER`, `AMPEL_ABGELEITET`, `faerbt_an` | Modul | Menge der von der Ampel gelesenen Metriken (Ratsche) |
| `app.ampel_templates.AMPEL_TEMPLATES` | Modul | Vorlagen mit Grenzwerten (Ratsche) |
| `render_compare_html` (compare_html.py) und Trip-HTML-Renderer (html.py) | Funktionen | Echt gerenderte Legenden im Test |
| `tests/golden/**`, `FREIGABE.json` | Golden-Referenzen | Nachzug DE und EN, Freigabe-Art „fachlich“ |
| Renderer-Commit-Gate | Gate | Modus-Matrix-Test und Mail-Validator müssen frisch grün sein |
| #2799 (offen) | Issue | Begründung der befristeten Ausnahmen in der Ratsche (#3650 durch #2799 S7a3b erledigt) |

## Implementation Details

- **Katalog:** `mail.legende.risk_gruen` DE „unkritisch / ohne Farbe“, EN „no concern / uncoloured“. Der grüne Punkt in der Legende bleibt, weil grüne Ampel-Punkte (Gewitter-Spalte „kein Gewitter“, Punkte-Modus für Wind, Böen, Regen, Regenwahrscheinlichkeit) tatsächlich gerendert werden; ein Streichen ließe sie unerklärt.
- **PO-Entscheidung (Issue #3645, 2026-12-01):** Grün bleibt in Trip- und Orts-Mail ohne Zell-Hintergrund; nicht ändern, nicht erneut vorlegen.
- **Neue Testdatei** `tests/tdd/test_3645_legende_vorlagen_ratsche.py` (kein Mock/Patch):
  - Legenden-Test: Trip-HTML (html.py-Renderer) und Orts-Mail (`render_compare_html`) echt rendern, je DE und EN; Legende enthält die neue Beschriftung. Klartext-Teil bleibt ohne Legende und unverändert.
  - Ratsche: Menge der Metriken mit mindestens einem Grenzwert (lower oder upper ungleich None) in irgendeiner Vorlage aus `AMPEL_TEMPLATES` ist Teilmenge von `AMPEL_LESER ∪ AMPEL_ABGELEITET ∪ AUSNAHMEN`.
  - `AUSNAHMEN` ist ein benanntes Dict im Test (Metrik → Begründung): `freezing_level` und `snowfall_limit` → #2799 (Ampel relativ zur Etappen-/Ortshöhe). `temperature_night` (#3650) ist seit #2799 S7a3b in `AMPEL_LESER` und keine Ausnahme mehr.
  - Gegenrichtung: jede Ausnahme hat wirklich Grenzwerte und steht nicht in `AMPEL_LESER` oder `AMPEL_ABGELEITET`; sonst ist die Ausnahme veraltet und der Test rot.
- **Golden-Nachzug:** alle Goldens mit Legende (DE und EN) werden regeneriert, eigener Commit, danach `freigabe.py --art fachlich --beleg '#3645'`.
- Bestehende Tests `tests/unit/test_compare_text_html_bausteine.py` und `tests/test_vergleichs_mail_zweisprachig.py` lesen den Wert über `t()` und bleiben ohne Änderung grün.
- Keine Gate-Konfiguration wird geändert.

## Expected Behavior

- **Input:** HTML-Mail (Trip-Briefing oder Ortsvergleich) wird für einen Nutzer mit `language=de` bzw. `language=en` gerendert.
- **Output:** Die Legende zeigt für den grünen Punkt „unkritisch / ohne Farbe“ (DE) bzw. „no concern / uncoloured“ (EN); gelb, orange und rot unverändert.
- **Side effects:** keine; nur Goldens mit Legende ändern sich.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_3645_legende_vorlagen_ratsche.py`:

- [ ] Trip-HTML DE und EN echt gerendert: Legende enthält die neue Beschriftung, nicht mehr „unkritisch“ allein bzw. „no concern“ allein (rot vor dem Fix).
- [ ] Orts-Mail DE und EN über `render_compare_html`: dieselbe Prüfung (rot vor dem Fix).
- [ ] Klartext-Teil der Mail enthält keine Legende und ist gegenüber vorher unverändert.
- [ ] Ratsche: jede Metrik mit Grenzwert in einer Vorlage liegt in `AMPEL_LESER ∪ AMPEL_ABGELEITET ∪ AUSNAHMEN`.
- [ ] Gegenrichtung: jede Ausnahme hat Grenzwerte und ist nicht in `AMPEL_LESER`/`AMPEL_ABGELEITET`.
- [ ] Bestehende Golden-, i18n-Paritäts-, Legenden- und Mail-Validator-Tests grün.
- [ ] AC-6: Golden-Freigabe-Wächter `tests/test_golden_freigabe.py` grün mit Eintrag Art „fachlich“, Beleg „#3645“.

## Scope

**In:** Katalogwert `mail.legende.risk_gruen` (DE/EN); neue Test-Datei mit Legenden-Test und Ratsche; Golden-Nachzug DE und EN.

**Out:** Zell-Hintergrund für Grün, Renderer-Code, SMS, Telegram, Premium-SMS, Klartext-Mail, Ampel-Logik für Nullgrad-/Schneefallgrenze (#2799), Gate-Konfiguration.

## Definition of Done

- AC-1 bis AC-6 durch automatisierte Tests belegt, Kern-Testschicht grün.
- Goldens fachlich freigegeben (Beleg #3645).
- Staging-Mail über Mail-Validatoren geprüft, Prod-Deploy mit Selftest-Exit 0.

## Acceptance Criteria

- **AC-1:** Given ein Nutzer mit Sprache Deutsch und ein Trip-Briefing / When die HTML-Mail gerendert wird / Then nennt die Risiko-Legende den grünen Punkt „unkritisch / ohne Farbe“.
  - Test: Trip-Briefing mit `language=de` echt rendern und die Legende im HTML prüfen.

- **AC-2:** Given ein Nutzer mit Sprache Deutsch und ein Ortsvergleich / When die HTML-Mail über `render_compare_html` gerendert wird / Then nennt die Risiko-Legende den grünen Punkt „unkritisch / ohne Farbe“.
  - Test: Orts-Mail mit `language=de` rendern und die Legende im HTML prüfen.

- **AC-3:** Given ein Nutzer mit Sprache Englisch / When Trip-Briefing und Ortsvergleich als HTML-Mail gerendert werden / Then nennt die Legende den grünen Punkt „no concern / uncoloured“.
  - Test: beide EN-Mails rendern und die Legende prüfen.

- **AC-4:** Given die Änderung ist umgesetzt / When SMS, Telegram, Premium-SMS und der Klartext-Teil der Mail gerendert werden / Then ist deren Ausgabe unverändert und die Zell-Hintergründe bei Grün bleiben ungefärbt.
  - Test: bestehende Kanal- und Klartext-Goldens laufen unverändert grün; Golden-Diff der HTML-Mails enthält nur die Legendenzeile.

- **AC-5:** Given jemand legt in einer Ampel-Vorlage eine Metrik mit Grenzwert an, die die Ampel nicht liest / When die Ratsche läuft / Then schlägt sie fehl, es sei denn die Metrik steht als begründete Ausnahme (`freezing_level`, `snowfall_limit` → #2799) im Test.
  - Test: Ratsche gegen `AMPEL_TEMPLATES`, `AMPEL_LESER` und `AMPEL_ABGELEITET`; Gegenrichtung prüft, dass jede Ausnahme echte Grenzwerte hat und nicht in den Leser-Mengen steht.

- **AC-6:** Given die Goldens mit Legende wurden für DE und EN regeneriert / When die Freigabe im Manifest `FREIGABE.json` vermerkt wird / Then steht dort die Freigabe-Art „fachlich“ mit Beleg „#3645“.
  - Test: bestehender Wächter `tests/test_golden_freigabe.py` läuft grün (rot, sobald eine geänderte Golden ohne passenden Vermerk im Repo liegt).

## Known Limitations

- Nullgrad-/Schneefallgrenze werden erst mit #2799 von der Ampel gelesen und sind in der Ratsche befristet als Ausnahme geführt.
- Die Legende wird etwas länger; Zeilenumbruch ist erlaubt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (folgt ADR-0104)
- **Rationale:** Nutzertexte kommen nur über den Katalog; geändert wird nur ein Katalogwert, die Ratsche ergänzt die bestehenden Ampel-Ratschen ohne Entscheidungswechsel.

## Changelog

- 2026-12-01: Initial spec created
- 2026-12-01 (TDD RED): `temperature_night` aus den Ausnahmen gestrichen — seit #2799 S7a3b (gemergt vor RED) in `AMPEL_LESER`; Gegenrichtung der Ratsche hat das erkannt.
