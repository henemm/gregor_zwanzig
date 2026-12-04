---
entity_id: i18n_umlaut_pruefen_3592
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3592-pruefen-umlaut
tags: [i18n, katalog, de, umlaut, mail, telegram, inbound]
---

# Umlaut „prüfen“ in deutschen Katalogtexten (Issue #3592)

## Approval

- [ ] Approved

## Purpose

Deutsche Nutzertexte im Katalog verwenden an vier Stellen die Ersatzschreibung „pruefen“ (und „ausgefuehrt“) statt echter Umlaute. Das wirkt in Telegram-Orte-Nachricht, Mail und Inbound-Antworten unprofessionell; der übrige DE-Katalog nutzt bereits Umlaute.

## Source

- **File:** `src/i18n/messages/de/mail.json`, `src/i18n/messages/de/inbound.json`
- **Identifier:** `mail.hinweis.warnungen_nicht_abrufbar.text`, `mail.hinweis.warnungen_nicht_abrufbar.detail`, `inbound.antwort.fehler.text`, `inbound.antwort.trip_nicht_gefunden.pruefen`

> **Schicht:** Python-Core (`src/i18n/`), Verbraucher `src/output/renderers/email/unavailable_hint.py`, `src/services/inbound_email_reader.py`, `src/services/trip_command_processor.py`. Kein Frontend, keine Go-API.

> **Querschnitt:** Mandantentrennung nicht berührt (keine Nutzerdaten bewegt). Trip/Ortsvergleich: der Hinweis ist bereits geteilt, kein neuer Baustein. Kanäle: E-Mail und Telegram ändern den DE-Text; SMS und Premium-SMS bleiben unverändert (Hinweis in SMS ist das Token „X?“, Inbound-Antworten auf Kurzform-Kanäle kommen aus dem EN-Katalog).

## Estimated Scope

- **LoC:** ca. 4 Katalogwerte plus mechanische Test-/Golden-Anpassungen (Wortersetzung), Neu-Test ca. 60
- **Files:** 2 Katalogdateien, 2 Test-Literale, ca. 12 Goldens/Fixtures, 1 neuer Test
- **Effort:** low

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/i18n/messages/de/mail.json` | MODIFY | 2 Werte: „pruefen“ → „prüfen“ |
| `src/i18n/messages/de/inbound.json` | MODIFY | `fehler.text`: „pruefen“ → „prüfen“ und „ausgefuehrt“ → „ausgeführt“; `trip_nicht_gefunden.pruefen`: „pruefen“ → „prüfen“ |
| `tests/unit/test_briefing_hinweise_sprache.py` | MODIFY | Literal angepasst |
| `tests/tdd/test_3047_runde7_orte_mail.py` | MODIFY | Literal angepasst |
| `tests/golden/vergleichs_mail/telegram_sms.de.txt`, `ortsvergleich_3orte.de.txt`, `ortsvergleich_3orte.de.html` | MODIFY | Wortänderung |
| `tests/golden/amtliche_warnungen/vergleich_mit_warnungen.de.txt`, `.de.html` | MODIFY | Wortänderung |
| `tests/golden/inbound/reader.de.txt` | MODIFY | Wortänderung |
| `tests/fixtures/einstellung_gleich_mail/orte_altbestand*.golden.{txt,html}` | MODIFY | Wortänderung |
| `tests/fixtures/renderer_nachzug_3156/ac7_orte_altbestand_*.txt` | MODIFY | Wortänderung |
| `tests/fixtures/ein_vokabular_3101/versand_tabelle.golden.json` | MODIFY | Wortänderung |
| `tests/unit/test_i18n_umlaut_pruefen_3592.py` | CREATE | Neuer Test (TDD RED) |

## Scope

- **Drin:** vier deutsche Katalogtexte (`mail.hinweis.warnungen_nicht_abrufbar.text`/`.detail`, `inbound.antwort.fehler.text`, `inbound.antwort.trip_nicht_gefunden.pruefen`), die zwei Test-Literale und die Goldens/Fixtures mit diesem Wortlaut, ein neuer Testfile.
- **Nicht drin:** EN-Katalog, SMS-/Premium-SMS-Pfade, Renderer-Code, weitere Ersatzschreibungen im DE-Katalog (Nebenbefund #3775).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/i18n/messages/{de,en}/*.json` | Katalog | Quelle der Texte; EN bleibt unverändert |
| `src/output/renderers/email/unavailable_hint.py` | Modul | Rendert Hinweis als HTML-Box, Plaintext- und Telegram-Zeile |
| `src/services/inbound_email_reader.py` | Modul | Mail-Antwort „Trip nicht gefunden“ |
| `src/services/trip_command_processor.py` | Modul | Fehlerantwort; Kurzform-Kanäle nutzen EN-Katalog |
| `src/utils/ascii_fold.py` (`fold_ascii`) | Funktion | SMS-Renderer falten selbst, daher von der Änderung unberührt |

## Implementation Details

Nur die vier Katalogwerte im DE-Katalog ändern; kein Code ändert sich. Goldens und Fixtures werden per vorhandenem Regenerierungsweg bzw. gezielter Wortersetzung nachgezogen (rein mechanisch, nur diese Wörter). Renderer-Commit-Gate (Mail-Inhalt): Modus-Matrix-Test und Mail-Validator gegen Staging werden regulär bedient. Es werden keine Gate-Konfigurationen geändert.

Out of Scope: weitere Ersatzschreibungen im DE-Katalog („fuer“, „geaendert“, „spaeter“, „stuendlich“ …), siehe Nebenbefund #3775.

## Expected Behavior

- **Input:** Nutzer mit Sprache DE löst einen der vier Texte aus (Warnungen nicht abrufbar, Fehlerantwort, Trip nicht gefunden).
- **Output:** Der Text enthält „prüfen“ bzw. „ausgeführt“; in den vier genannten Texten kommt keine Ersatzschreibung mehr vor. EN-Texte und SMS bleiben wie bisher.
- **Side effects:** keine; Goldens ändern sich nur im genannten Wort.

## Test Plan

### Automated Tests (TDD RED, Kern-Schicht, deterministisch ohne Netz, kein Mock-Theater)

Neue Datei `tests/unit/test_i18n_umlaut_pruefen_3592.py`, ruft die echten Renderer/Katalogpfade mit Echtdaten auf:

- [ ] Test 1: GIVEN Orte-Vergleich DE mit nicht abrufbaren Warnungen / WHEN Telegram-Orte-Nachricht gerendert wird / THEN enthält sie „bitte selbst prüfen“ und kein „pruefen“.
- [ ] Test 2: GIVEN dieselbe Lage / WHEN Mail als Plaintext und als HTML gerendert wird / THEN beide enthalten „prüfen“ (Text und Detail), kein „pruefen“.
- [ ] Test 3: GIVEN eingehende Mail-Anweisung für unbekannten Trip, Nutzer DE / WHEN der Reader die Antwort-Mail erzeugt / THEN steht „prüfen“ in der Antwort.
- [ ] Test 4: GIVEN Fehler bei Ausführung eines Befehls, Nutzer DE / WHEN Fehlerantwort per Mail und per Telegram erzeugt wird / THEN steht „ausgeführt“ und „prüfen“ darin, weder „ausgefuehrt“ noch „pruefen“.
- [ ] Test 5: GIVEN Sprache EN / WHEN dieselben Texte erzeugt werden / THEN sind sie gegenüber dem bisherigen Stand unverändert (EN-Golden).
- [ ] Test 6: GIVEN SMS- und Premium-SMS-Ausgabe der Warnungslage / WHEN gerendert / THEN bleibt das Token „X?“ bzw. der EN-Text bestehen und enthält keinen Umlaut.
- [ ] Test 7: Bestehende Tests (`test_briefing_hinweise_sprache.py`, `test_3047_runde7_orte_mail.py`, Golden-Tests) laufen mit angepasstem Wortlaut grün.

## Acceptance Criteria

- **AC-1:** Given ein Nutzer mit Sprache Deutsch und amtliche Warnungen sind nicht abrufbar / When die Telegram-Orte-Nachricht erzeugt wird / Then steht dort „bitte selbst prüfen“ mit Umlaut und nirgends „pruefen“.
  - Test: Telegram-Orte-Nachricht DE wird real gerendert und auf Wortlaut geprüft.

- **AC-2:** Given ein Nutzer mit Sprache Deutsch und amtliche Warnungen sind nicht abrufbar / When die Orts-Mail als Plaintext und als HTML erzeugt wird / Then enthalten beide Fassungen Hinweis und Detail mit „prüfen“ und kein „pruefen“.
  - Test: Mail wird in beiden Fassungen gerendert; beide Texte werden geprüft.

- **AC-3:** Given ein Nutzer mit Sprache Deutsch schickt per Mail einen Befehl für einen unbekannten Trip / When die Antwort-Mail „Trip nicht gefunden“ erzeugt wird / Then lautet der Hinweis „Bitte prüfen ob …“ mit Umlaut.
  - Test: Der Inbound-Reader erzeugt die Antwort-Mail; deren Text wird geprüft (Golden `reader.de.txt`).

- **AC-4:** Given ein Nutzer mit Sprache Deutsch und ein Befehl scheitert bei der Ausführung / When die Fehlerantwort per Mail oder per Telegram erzeugt wird / Then stehen dort „ausgeführt“ und „prüfen“ mit Umlauten.
  - Test: Fehlerantwort wird über beide Kanäle erzeugt und auf Wortlaut geprüft.

- **AC-5:** Given ein Nutzer mit Sprache Englisch / When derselbe Hinweis, die Fehlerantwort und „Trip nicht gefunden“ erzeugt werden / Then sind die englischen Texte unverändert.
  - Test: EN-Ausgaben werden mit dem bisherigen Wortlaut verglichen.

- **AC-6:** Given eine SMS oder Premium-SMS zur selben Warnungslage / When sie erzeugt wird / Then bleibt sie unverändert (Token „X?“, Antworten aus dem EN-Katalog) und enthält keinen Umlaut.
  - Test: SMS- und Premium-SMS-Ausgabe wird gerendert und mit dem bisherigen Stand verglichen.

## Definition of Done

- Alle ACs durch den neuen Testfile grün belegt; vorher rot nachgewiesen.
- Bestehende Tests mit dem Wortlaut (Literale, Goldens) grün nachgezogen; Renderer-Commit-Gate (Modus-Matrix-Test + Validator) grün.
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe.
- PR mit allen CI-Checks grün gemergt, Staging-Verifikation und Prod-Deploy erfolgreich, Issue #3592 mit Ergebnis-Kommentar geschlossen.

## Known Limitations

- Weitere Ersatzschreibungen im DE-Katalog bleiben bestehen (Nebenbefund #3775).
- Die Umlaut-Texte erscheinen nur im DE-Katalog; Kanäle mit ASCII-Faltung (SMS) bleiben bewusst ASCII.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Textkorrektur im Katalog innerhalb von ADR-0104 (zweisprachig DE/EN, Texte nur über den Katalog); keine Entscheidungsfläche berührt.

## Changelog

- 2026-12-04: Initial spec created
