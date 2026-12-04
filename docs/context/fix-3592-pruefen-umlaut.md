# Context: fix-3592-pruefen-umlaut (Issue #3592)

## Request Summary
Deutscher Katalogtext „Amtliche Warnungen aktuell nicht abrufbar — bitte selbst pruefen.“ nutzt Ersatzschreibung statt Umlaut
(Telegram-Orte-Nachricht und Mail). Soll: „prüfen“. Issue verlangt zusätzlich Prüfung von `inbound.json`.

## Related Files
- `src/i18n/messages/de/mail.json:99` `mail.hinweis.warnungen_nicht_abrufbar.text` („pruefen“)
- `src/i18n/messages/de/mail.json:101` `mail.hinweis.warnungen_nicht_abrufbar.detail` („Bitte selbst pruefen.“)
- `src/i18n/messages/de/inbound.json:3` `inbound.antwort.fehler.text` („ausgefuehrt“, „pruefen“)
- `src/i18n/messages/de/inbound.json:13` `inbound.antwort.trip_nicht_gefunden.pruefen` („Bitte pruefen ob …“)
- Verbraucher: `src/output/renderers/email/unavailable_hint.py` (HTML-Box + Plaintext/Telegram-Zeile),
  `src/services/inbound_email_reader.py:453` (Mail-Antwort), `src/services/trip_command_processor.py:1233` (`_m` → Kurzform-Kanäle SMS/Premium-SMS bekommen EN-Text, also kein Umlaut in SMS).

## Existing Patterns
Rest des DE-Katalogs nutzt Umlaute (z. B. `inbound.strecke.geprueft` = „Geprüft“, `alarm.regen.ungeprueft` = „Gewitter ungeprüft“).
SMS-Renderer falten selbst per `utils/ascii_fold.fold_ascii`; der SMS-Pfad dieses Hinweises nutzt das Token „X?“ (Test `test_bl2_warnungen_nicht_abrufbar_sms`), nicht den Text.

## Dependencies / Dependents (Tests mit Wortlaut)
- `tests/unit/test_briefing_hinweise_sprache.py:72` (Literal)
- `tests/tdd/test_3047_runde7_orte_mail.py:26` (Literal)
- Goldens: `tests/golden/vergleichs_mail/{telegram_sms.de.txt,ortsvergleich_3orte.de.txt,ortsvergleich_3orte.de.html}`,
  `tests/golden/amtliche_warnungen/vergleich_mit_warnungen.de.{txt,html}`, `tests/golden/inbound/reader.de.txt`,
  `tests/fixtures/einstellung_gleich_mail/orte_altbestand*.golden.{txt,html}`, `tests/fixtures/renderer_nachzug_3156/ac7_orte_altbestand_*.txt`,
  `tests/fixtures/ein_vokabular_3101/versand_tabelle.golden.json`.
- Mail-Validatoren unter `.claude/hooks` lesen den Text per Katalog (`t(...)`), kein Literal gefunden.

## Existing Specs
Keine eigene Spec für den Hinweis; Bezug Issue #1348 (Hinweis), #2665 (Katalog), Epic #3047.

## Risks
- Renderer-Commit-Gate (Mail-Inhalt): Modus-Matrix-Test + Validator gegen Staging nötig.
- Goldens müssen mitgezogen werden (rein mechanisch, nur Wortänderung).
- EN-Katalog unverändert.

## Analysis

**Type:** Bug (Text). Root Cause sicher: Ersatzschreibung direkt im DE-Katalog (aktueller main):
`src/i18n/messages/de/mail.json:106` (`…text`), `:108` (`…detail`), `src/i18n/messages/de/inbound.json:3`, `:13`.

**Affected Files:**
| Datei | Change |
|---|---|
| `src/i18n/messages/de/mail.json` | MODIFY (2 Werte: „pruefen“ → „prüfen“) |
| `src/i18n/messages/de/inbound.json` | MODIFY (2 Werte: „pruefen“ → „prüfen“; im selben Satz `antwort.fehler.text` auch „ausgefuehrt“ → „ausgeführt“) |
| `tests/unit/test_briefing_hinweise_sprache.py`, `tests/tdd/test_3047_runde7_orte_mail.py` | MODIFY (Literal) |
| Goldens/Fixtures (siehe Context-Liste) | MODIFY (Wortänderung, per Regenerierung/Ersetzung) |
| neuer Test (TDD RED) | CREATE: DE-Hinweis in Telegram-Orte-Ausgabe und Mail-Plaintext enthält „prüfen“, kein „pruefen“ |

**Scope/Risk:** 4 Katalogwerte, Tests/Goldens rein mechanisch; Risiko niedrig. SMS unberührt: Hinweis in SMS ist Token „X?“; Inbound-Antworten auf SMS/Premium-SMS kommen aus dem EN-Katalog (`trip_command_processor._m`, `_KURZFORM_KANAELE`); `trip_nicht_gefunden` geht nur per Mail (`inbound_email_reader.py`).

**Technical Approach:** Katalogwerte ändern, betroffene Goldens per vorhandenem Golden-Regenerierungsweg bzw. gezielter Wortersetzung nachziehen; Renderer-Commit-Gate (Modus-Matrix-Test + Validator) bedienen.

**Nicht im Scope (Nebenbefund #3775):** weitere Ersatzschreibungen im DE-Katalog („fuer“, „geaendert“, „spaeter“, „stuendlich“ …).

**Open Questions:** keine.
