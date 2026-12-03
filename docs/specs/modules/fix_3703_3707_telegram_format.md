---
entity_id: fix_3703_3707_telegram_format
type: bugfix
created: 2026-12-03
updated: 2026-12-03
status: draft
version: "1.0"
workflow: fix-3703-3707-telegram-format
issues: [3703, 3707]
tags: [telegram, format, i18n, kanal-paritaet]
---

# Telegram-Darstellung: Sprache der Hinweise (#3703) und Zahlformat "-0°C" / "131 °" (#3707)

## Approval

- [ ] Approved

## Purpose

Zwei Darstellungsfehler der Telegram-Nachrichten werden behoben (Epic #3047, Refs #3404): Hinweise erscheinen bei englischen Konten auf Deutsch, und Zahlen zeigen "-0°C" sowie "131 °" statt "0°C" und "131°". Die Zahlform wird zentral korrigiert, damit E-Mail, Telegram und Befehlsantworten gleich aussehen (Kanal-Parität, ADR-0095).

## Source

- **File:** `src/output/renderers/narrow.py`, `src/output/metric_format.py`
- **Identifier:** `render_official_alerts_unavailable_plain` / `render_outlook_state_plain` (Aufrufe ohne `lang`), `format_value`, `_NO_SPACE_UNITS`

Schicht: ausschliesslich Python-Core (`src/output/`, `src/services/`) und der Mail-Validator unter `.claude/hooks/`. Kein Frontend, keine Go-API.

Kanäle: E-Mail (HTML und Klartext), Telegram, Befehlsantworten sind betroffen. SMS und Premium-SMS bleiben unverändert (eigenes Protokollformat, keine Gradzeichen-Darstellung). Mandantentrennung und Trip/Vergleich-Teilung: nicht berührt.

## Estimated Scope

- **LoC:** Produktivcode ca. 30, Tests und Fixtures 80-150 (mechanisch)
- **Files:** ca. 8 Produktivdateien, ca. 22 Test- und Fixture-Dateien
- **Effort:** medium

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| src/output/renderers/narrow.py | MODIFY | `lang=lang` an Nicht-abrufbar-Hinweis (:937) und Ausblick-Hinweis (:1097) |
| src/output/metric_format.py | MODIFY | -0-Normalisierung in `format_value`, `"°"` in `_NO_SPACE_UNITS`, exportierter Rundungs-Helfer ohne -0 |
| src/services/trip_command_processor.py | MODIFY | Temperatur-Rundung über Helfer (:2127, :2492-2493, :2645-2646) |
| src/output/renderers/email/outlook.py | MODIFY | Temperatur-Rundung über Helfer (:252-253) |
| src/output/renderers/email/compare_html.py | MODIFY | Temperatur-Rundung über Helfer (:192) |
| src/output/renderers/comparison.py, src/output/renderers/email/compact_compare.py | MODIFY | nur Kommentare zur Gradform |
| .claude/hooks/email_spec_validator.py | MODIFY | Windrichtungs-Regex `^\d+°$` |
| tests/tdd/test_3703_3707_telegram_format.py | CREATE | Kern-Tests AC-1 bis AC-6 |
| tests/** und tests/fixtures/** mit "NNN °" | MODIFY | Erwartung auf "NNN°" (ohne slf-Fremddaten) |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/email/unavailable_hint.py` | module | Hinweistext mit Parameter `lang` (Default "de") |
| `src/output/renderers/email/outlook_state_hint.py` | module | Ausblick-Hinweis mit Parameter `lang` |
| `src/output/metric_format.py` | module | zentrale Wert-Formatierung, rund 30 Aufrufer |
| `src/output/renderers/email/helpers.py` (:1690) | module | bestehendes Muster zur Vermeidung von "-0" (#3015) |
| `src/output/renderers/compact_summary.py` (:339) | module | bestehendes "-0"-Muster |
| `.claude/hooks/email_spec_validator.py` | hook | Mail-Validator, Regex für Windrichtung |
| Katalog (`t(key, lang)`) | module | Nutzertexte nur über Katalog (ADR-0104) |
| `src/output/renderers/narrow.py` | module | Telegram-Trip-Renderer, Hinweis-Aufrufe ohne `lang` (:937, :1097) |
| `src/output/renderers/comparison.py` | module | Orte-Formatierer über `format_value` (Kommentar :82) |
| `src/output/renderers/email/compact_compare.py` | module | ASCII-Faltung der Gradzahl (Kommentar :120) |
| `src/services/trip_command_processor.py` | module | Befehlsantworten mit eigener Temperatur-Rundung |
| `src/output/renderers/email/outlook.py` | module | Mail-Ausblick mit eigener Temperatur-Rundung |
| `src/output/renderers/email/compare_html.py` | module | Mail-Orte-HTML mit eigener Temperatur-Rundung (:192) |

## Implementation Details

**#3703:** In `narrow.py` an den Stellen :937 und :1097 `lang=lang` übergeben. Beide Funktionen kennen `lang`, der Renderer hat es bereits; alle anderen Aufrufer (comparison, plain, compact) tun das schon.

**#3707 zentral (`metric_format.py`):** Nach der Rundung wird negative Null zu "0" normalisiert (z. B. -0.3 und -0.5 ergeben "0", -0.6 bleibt "-1"). Die Einheit "°" wird in `_NO_SPACE_UNITS` aufgenommen, damit die Rohform "131°" lautet. Die Einfach-Darstellung (Himmelsrichtung) bleibt unverändert.

**Nebenstellen mit eigener Rundung:** Ein kleiner exportierter Rundungs-Helfer ohne "-0" wird an `email/outlook.py` (:252-253), `email/compare_html.py` (:192) und `trip_command_processor.py` (:2127, :2492-2493, :2645-2646) angeschlossen. Danach grep auf `:.0f`/`:.1f` bei Temperaturen als Restkontrolle.

**Mitziehen:** Regex in `email_spec_validator.py` :718 von `^\d+ °$` auf `^\d+°$` (Kommentar :675-676 anpassen); Kommentare in `comparison.py` :82 und `compact_compare.py` :120 (Verhalten bleibt gleich). Tests und Fixtures mit "NNN °" auf "NNN°" umstellen, inklusive Golden `compare_mail_structure_golden.json`; `tests/fixtures/slf/*` (Fremddaten) bleibt unberührt.

Testdatei neu: `tests/tdd/test_3703_3707_telegram_format.py`.

## Expected Behavior

- **Input:** Telegram-Trip-Nachricht eines EN-Kontos mit Hinweiszuständen; Temperaturwerte zwischen -1 und 0; Windrichtung als Gradzahl.
- **Output:** Hinweise im Katalogtext der Kontosprache; "0°C" statt "-0°C"; "131°" in allen Kanälen.
- **Side effects:** Mail-Inhalt ändert sich minimal (Leerzeichen entfällt), daher müssen Mail-Validatoren und Renderer-Commit-Gate frisch grün laufen.

## Test Plan

### Automated Tests (TDD RED, Kern-Schicht, deterministisch, kein Mock)
- [ ] Telegram-Trip EN mit `official_alerts_unavailable=True` enthält den englischen Katalogtext, keinen deutschen
- [ ] Telegram-Trip EN mit Ausblick-Zustand UNAVAILABLE enthält englischen Hinweis; DE bleibt deutsch
- [ ] `format_value('temperature', v)` für -0.3, -0.5 liefert "0°C", für -0.6 "-1°C"
- [ ] `format_value('wind_direction', 131)` liefert "131°"; Einfach-Form unverändert
- [ ] Orte-Telegram, Mail-HTML und Mail-Klartext zeigen dieselbe Form "131°"
- [ ] Befehlsantworten, Mail-Ausblick und Vergleichs-HTML geben für -0.3 kein "-0" aus
- [ ] Regel-Validator `email_spec_validator` akzeptiert "131°"

## Acceptance Criteria

- **AC-1:** Given ein Konto mit Sprache Englisch und ein Trip-Segment mit official_alerts_unavailable=True / When die Telegram-Trip-Nachricht gerendert wird / Then steht der Hinweis auf Englisch (Katalogtext "en") in der Nachricht und kein deutscher Text; bei einem deutschen Konto bleibt er deutsch
  - Test: Telegram-Trip-Nachricht mit dem echten narrow-Renderer für EN und DE rendern und den Hinweistext prüfen

- **AC-2:** Given ein Konto mit Sprache Englisch und der Ausblick-Zustand UNAVAILABLE im Telegram-Trip / When die Nachricht gerendert wird / Then ist der Ausblick-Hinweis (narrow.py:1097) auf Englisch
  - Test: Telegram-Trip mit Ausblick-Zustand UNAVAILABLE für EN rendern, kein deutscher Hinweis darf vorkommen

- **AC-3:** Given ein Temperaturwert knapp unter 0 wie -0.3 oder -0.5 / When er über format_value ausgegeben wird / Then lautet die Ausgabe "0°C" und nie "-0°C"; -0.6 bleibt "-1°C"
  - Test: format_value direkt und über die Orte-Telegram-Nachricht mit diesen drei Werten aufrufen

- **AC-4:** Given eine Windrichtung in Roh-Darstellung (131 Grad) / When Telegram-Orte, Mail-HTML und Mail-Klartext gerendert werden / Then lautet die Anzeige in allen drei Kanälen "131°" ohne Leerzeichen; die Einfach-Darstellung zeigt weiter die Himmelsrichtung
  - Test: denselben Orte-Vergleich in allen drei Kanälen rendern und die Windrichtungs-Zelle vergleichen

- **AC-5:** Given Temperaturen wie -0.3 in den Nebenstellen (Befehlsantworten des trip_command_processor, Mail-Ausblick outlook.py, compare_html.py:192) / When die Texte erzeugt werden / Then erscheint dort kein "-0"
  - Test: jede Nebenstelle mit -0.3 ausführen und prüfen, dass "-0" nicht im Ergebnis vorkommt

- **AC-6:** Given der Mail-Validator email_spec_validator und das Renderer-Gate / When sie gegen eine Mail mit "131°" laufen / Then akzeptiert der Validator die Form und die Mail-Validatoren samt Renderer-Gate bleiben grün (Kern-Schicht: Validator-Regex deterministisch gegen gerenderte Mail; Live-Lauf gegen echt zugestellte Staging-Mail in `/e2e-verify`)
  - Test: Validator-Regex gegen "131°" prüfen (positiv) und "131 °" (negativ); Mail-Validator-Läufe gegen Staging-Mail bestehen

## Definition of Done

- AC-1 bis AC-5 durch Kern-Tests am echten Renderer bzw. an `format_value` und den Nebenstellen belegt, DE und EN, Kern-Schicht grün
- AC-6: Validator-Regex akzeptiert "131°"; Renderer-Gate (Modus-Matrix, Mail-Validator gegen echt zugestellte Staging-Mail) frisch grün
- Staging-E2E: Telegram-Trip EN zeigt englischen Hinweis, Telegram-Orte zeigt "0°C"/"131°"
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe, alle 6 CI-Checks grün, Produktion ausgeliefert, Selftest grün

## Known Limitations

- Out of Scope: Legacy-Adapter `adapters/trip_result.py`, `cli.py:118`, Fremddaten in `tests/fixtures/slf/*` und eine allgemeine Umstellung weiterer Formatierer.
- Die Himmelsrichtung der Einfach-Darstellung ist nicht betroffen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Setzt ADR-0095 (Kanal-Parität) und ADR-0104 (Katalog, Zweisprachigkeit) um, keine neue Entscheidung.

## Changelog

- 2026-12-03: Initial spec created
