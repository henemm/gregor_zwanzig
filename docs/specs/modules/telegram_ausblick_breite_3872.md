---
entity_id: telegram_ausblick_breite_3872
type: bugfix
created: 2026-12-15
updated: 2026-12-15
status: draft
workflow: telegram-ausblick-breite-3872
supersedes: []
version: "1.0"
tags: [telegram, orte, ausblick, breite-werte, kanal-paritaet, "#3872", "#3869"]
---

# Telegram-Ausblick: jede Größe bleibt eine Zeile, auch bei breiten Werten (#3872)

## Approval

- [ ] Approved

## Purpose

Im 3-Tages-Ausblick der Telegram-Nachricht rücken breite Werte (dreimal `-12/-10`) die Zeilennamen in eine eigene Zeile über ihre Werte; die Größe ist dann zweizeilig und die Tabelle schwerer lesbar. Nach dieser Spec bleibt jede Größe eine Zeile mit ihrem Namen, ohne gekürzte Werte und höchstens 32 Zeichen breit.

## Source

- **File:** `src/output/renderers/narrow.py`, `.claude/hooks/_telegram_pruefung_orte_tabellen.py`
- **Identifier:** `_ausblick_namen`, `_ausblick_tabelle`, `_ausblick_gedreht` (narrow.py); `pruefe_ausblick`, `_ausblick_groessen` (Orte-Prüfer)

Schicht: Python-Core und Prüfwerkzeug. Kein Go- und kein Frontend-Code, kein Datenschema.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `narrow._anzeige_breite` | function | Zeichenbreite, Ampelpunkte zählen doppelt |
| `narrow._rechts_tabelle` | function | rechtsbündiger Tabellensatz |
| `telegram.ausblick_zeile.*` (i18n de/en) | data | volle Zeilennamen |
| `telegram.ausblick_zeile_kurz.*` (i18n de/en) | data | neu: Kurznamen für Temperatur und gefühlte Temperatur |
| `telegram_orte_nachpruefung_3869` | spec | Vorgänger; seine Regel „Name in eigener Zeile“ wird abgelöst |
| ADR-0042, ADR-0134, ADR-0104 | decision | Namensform, Nachricht je Ort, Zweisprachigkeit; hier bestätigt, kein neues ADR |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/narrow.py` | MODIFY | Namen ragen in den freien Platz vor dem ersten Wert; Kurzname nur bei Platzmangel; Auffangnetz mit Neuberechnung |
| `src/i18n/messages/de/telegram.json` | MODIFY | `telegram.ausblick_zeile_kurz.{temperature,wind_chill}` = Temp, Gef. |
| `src/i18n/messages/en/telegram.json` | MODIFY | gleiche Schlüssel = Temp, Feels |
| `.claude/hooks/_telegram_pruefung_orte_tabellen.py` | MODIFY | `pruefe_ausblick` meldet Zeile ohne Namen, ohne Wert unter jedem Tag oder mit verschobener Spalte; `_ausblick_groessen` kennt die Kurznamen |
| `tests/tdd/test_3872_telegram_ausblick_breite.py` | CREATE | Tests zu AC-1 bis AC-6 |
| `tests/tdd/_3869_orte_telegram_helfer.py`, `tests/helpers/ausblick_gedreht.py` | MODIFY | Leser dulden die zweizeilige Form nicht mehr (`lies_ausblick`, `namen_einzeilig`, `werte`) |
| `tests/tdd/test_3869_telegram_orte_nachpruefung.py` | MODIFY | `test_zellbreite_sieben_zeichen_in_der_tabelle_acht_darunter` erwartet nicht mehr „Temperatur °“ in eigener Zeile |
| `docs/reference/telegram_format.md`, `docs/reference/mail_validators.md` | MODIFY | beschreiben die einzeilige Form |

### Estimated Changes

- Files: 9 (App-Code: 3, dazu Tests und Doku)
- LoC: rund +60/-20 App-Code, Tests nicht gezählt

## Implementation Details

**Ursache.** `_ausblick_tabelle` gibt jedem Namen nur die Namensspalte `32 − Summe(1 + breiteste Zelle je Tag)`. Bei drei Spalten mit 7 Zeichen bleiben 8; schon „Wind km/h“ (9) passt nicht, obwohl vor der kurzen Zahl „33“ fünf Zeichen frei sind. Jeder zu lange Name bekam eine eigene Zeile.

**Rechenregel** (n Tage, Grenze 32, alle Breiten mit `_anzeige_breite`):

- `Platz1 = 32 − Summe(1 + Breite der Spalten 2..n)`.
- Ein Name passt, wenn `Breite(Name) + 1 + Breite(sein erster Wert) <= Platz1`.
- Das Ende der ersten Tagesspalte ist `min(längster verwendeter Name + 1 + Breite Spalte 1, Platz1)`. Tabellen, die heute schon passen, bleiben damit zeichengleich.
- Die Werte bleiben rechtsbündig unter ihrem Tageskopf.

**Kurzname.** Passt ein Name nicht, steht für genau diese Größe der Kurzname (DE `Temp °`, `Gef. °`; EN `Temp °`, `Feels °`, Einheit angehängt). Die anderen Größen behalten den vollen Namen. EN „Temp °“ und „Feels °“ sind schon die vollen Namen; in EN entsteht kein neuer sichtbarer Text.

**Auffangnetz.** Passt eine Zeile auch mit Kurzname nicht, steht die Größe ungekürzt unter der Tabelle (`Name: Mi w · Do w · Fr w`, vorhandene Form für zu breite Werte), nie zweizeilig und nie gekürzt. Die Tabelle wird dann ohne diese Größe neu gerechnet. Gewitter ist nie betroffen: „Gewitter“ 8 + 1 + 7 = 16 passt bei drei Tagen immer.

**Messung.** Über alle 23 Ausblickgrößen (Extremwerte, Roh und Einfach, DE und EN) liegen nur Temperatur (20) und gefühlte Temperatur (17) in DE über 16; genau 16 brauchen „0°-Grenze m“, „SF-Grenze m“, „Snow line m“ mit vierstelligem Wert. 32 Zeichen passen auf 375 pt (rechnerisch 36), bei 393 pt 39.

**Alternativen (verworfen).** B: Tabelle nach Tagen teilen (jede Größe zweimal, Dreitagesvergleich zerrissen, verstößt gegen „jede Größe bleibt eine Zeile“). C: Grenze auf 36 Zeichen anheben (keine Reserve auf 375 pt, kippt die Grenze 32 aus #1001 AC-9).

**Ablösung.** Die Regel „Name in eigener Zeile, Werte darunter“ aus Spec #3869 (Abschnitt „Breite Werte im Ausblick“, AC-4) entfällt und wird durch diese Spec ersetzt. Ihr Ziel (kein gekürzter Wert, höchstens 32 Zeichen, Größe an ihrem Platz) bleibt.

**Unverändert (byte-identisch):** E-Mail, SMS, Premium-SMS, Telegram-Kurzform, fester Ausblick ohne Auswahl; jeder zeigt dieselben Werte schon heute vollständig.

## Expected Behavior

- **Input:** Ausblick mit Auswahl (Orte-Telegram und Trip-Telegram), beliebige wählbare Größen, Roh oder Einfach, DE oder EN.
- **Output:** je Größe genau eine Tabellenzeile mit Namen und Wert unter jedem Tag, höchstens 32 Zeichen; nur wenn auch der Kurzname nicht reicht, steht die Größe unter der Tabelle.
- **Side effects:** zwei neue Katalogschlüssel; sonst keine neuen Berechtigungen, Abhängigkeiten oder Speicherfelder.

## Acceptance Criteria

- **AC-1:** Given ein Orte-Telegram in Deutsch mit Temperatur, gefühlter Temperatur, Wind und Böen und dreimal `-12/-10` für Temperatur und gefühlte Temperatur / When die Nachricht gebaut wird / Then hat jede dieser vier Größen genau eine Zeile mit ihrem Namen, alle drei Werte stehen ungekürzt und rechtsbündig unter Mi, Do und Fr, und keine Zeile ist breiter als 32 Zeichen. Erwartete Tabelle (Wind 33/41/38, Böen 52/60/57):

  ```
                Mi      Do      Fr
  Temp °   -12/-10 -12/-10 -12/-10
  Gef. °   -12/-10 -12/-10 -12/-10
  Wind km/h     33      41      38
  Böen km/h     52      60      57
  ```

  (Die Einrückung des Blocks um 2 Leerzeichen gehört nicht zur Tabelle; jede der fünf Zeilen ist 32 Zeichen breit.)
  - Test: Orte-Telegram mit echten Tageswerten rendern, die Tabellenzeilen wörtlich vergleichen und die Breite messen.

- **AC-2:** Given normale Werte wie `3/8` / When der Ausblick gebaut wird / Then heißen die Zeilen weiter „Temperatur °“ und „Gefühlt °“, und jede Tabelle, die schon vor der Änderung passte, ist Zeichen für Zeichen gleich; ein Kurzname erscheint nur bei der Größe, der der Platz fehlt.
  - Test: bestehende Ausblick-Tabellen vor und nach der Änderung vergleichen; ein Fall mit breiten Werten nur bei Temperatur zeigt „Temp °“ und lässt den Namen der anderen Größen voll.

- **AC-3:** Given alle wählbaren Ausblickgrößen mit Extremwerten, in Roh und Einfach, in Deutsch und Englisch / When der Ausblick gebaut wird / Then hat jede Größe, deren Werte höchstens 7 Zeichen breit sind, genau eine Tabellenzeile mit Namen (unter der Tabelle stehen wie bisher nur Größen mit breiteren Werten), keine Tabellenzeile ist breiter als 32 Zeichen, und die Werte enden unter dem Tageskopf ihres Tages.
  - Test: Strukturtest über alle wählbaren Größen, Spaltenende jedes Werts gegen das Ende des Tageskopfs prüfen.

- **AC-4:** Given eine Größe, deren Zeile auch mit Kurzname nicht in 32 Zeichen passt / When die Nachricht gebaut wird / Then steht sie ungekürzt als Zeile unter der Tabelle („Name: Mi w · Do w · Fr w“), die übrigen Größen stehen in einer neu gerechneten Tabelle, und nie ist eine Größe zweizeilig oder gekürzt.
  - Test: künstlich breite Zellen erzeugen, Auffangzeile und Neuberechnung der Tabelle prüfen, Gewitter bleibt in der Tabelle.

- **AC-5:** Given ein Trip-Telegram mit Ausblick-Auswahl und dieselben Werte wie in AC-1 / When die Nachricht gebaut wird / Then ist die Ausblick-Tabelle dieselbe wie im Orte-Telegram, und E-Mail, SMS, Premium-SMS, Telegram-Kurzform und fester Ausblick ohne Auswahl sind Zeichen für Zeichen unverändert.
  - Test: Ausblick beider Kontexte aus denselben Daten vergleichen; bestehende Goldens der übrigen Kanäle bleiben unverändert grün.

- **AC-6:** Given eine Orte-Nachricht mit einer Tabellenzeile ohne Namen, ohne Wert unter einem Tag oder mit verschobener Spalte / When der Orte-Prüfer läuft / Then meldet er jede dieser Abweichungen, und die neue Form samt Kurznamen „Temp °“ und „Gef. °“ besteht ohne Meldung.
  - Test: Prüfer gegen je eine fehlerhafte und eine gültige Nachricht laufen lassen, DE und EN.

- **AC-7 (nachgelagert):** Given Orte mit erfundenen Namen und zweistelligen Minusgraden tief und hoch an allen drei Tagen / When die Nachricht auf Staging echt zugestellt wird, in Deutsch und Englisch (mindestens 60 s Pause dazwischen), und in iPhone-Breite 393 und 375 pt, hell und dunkel, gerendert wird / Then bricht keine Tabellenzeile um, jede Größe steht in einer Zeile, und der Orte-Prüfer ist grün.
  - Test: Live-Prüfung mit dem Werkzeug aus `docs/artifacts/orte-telegram-nachpruefung-3869/werkzeug/`; Bilder mit erfundenen Orten im Issue.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1 (AC-1): GIVEN Temperatur, gefühlte Temperatur, Wind, Böen und dreimal `-12/-10` WHEN der Ausblick gebaut wird THEN stimmt die Tabelle wörtlich mit AC-1 überein (heute rot: Namen stehen zweizeilig).
- [ ] Test 2 (AC-2): GIVEN normale Werte WHEN gebaut THEN sind Namen und Tabelle wie vor der Änderung.
- [ ] Test 3 (AC-3): GIVEN alle wählbaren Größen mit Extremwerten, DE und EN, Roh und Einfach WHEN gebaut THEN je Größe eine Zeile, höchstens 32 Zeichen, Werte unter dem Tageskopf.
- [ ] Test 4 (AC-4): GIVEN zu breite Zellen WHEN gebaut THEN steht die Größe unter der Tabelle und die Tabelle ist neu gerechnet.
- [ ] Test 5 (AC-5): GIVEN dieselben Daten WHEN Trip und Orte gebaut THEN gleiche Tabelle; übrige Kanäle byte-identisch.
- [ ] Test 6 (AC-6): GIVEN fehlerhafte und gültige Nachrichten WHEN der Prüfer läuft THEN meldet er genau die fehlerhaften.
- Die Leser in `lies_ausblick`, `namen_einzeilig`, `werte` werden verschärft und scheitern an der zweizeiligen Form; `test_zellbreite_sieben_zeichen_in_der_tabelle_acht_darunter` wird auf das neue Soll umgestellt.

### Live (AC-7)

Staging-Zustellung DE und EN, Rendern 393 und 375 pt, hell und dunkel, Prüfer grün.

## Definition of Done

- AC-1 bis AC-6 durch erst rote, dann grüne Tests belegt, Kern-Schicht und alle CI-Checks grün.
- `docs/reference/telegram_format.md` und `docs/reference/mail_validators.md` aktualisiert.
- AC-7 auf Staging belegt, Bilder im Issue; danach Produktion mit Selftest, Issue geschlossen.

## Known Limitations

- Die Darstellung wird nach dem offenen Quelltext von Telegram für iOS nachgebildet, nicht auf einem echten iPhone fotografiert.
- Entwurf A ist eine Tech-Lead-Entscheidung; der PO hat die Vorschau nicht gesehen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Darstellungsdetail innerhalb geltender Entscheidungen. Bestätigt ADR-0042 (Namensform) und ADR-0134 (Nachricht je Ort). Abgelöst wird nur die Regel „Name in eigener Zeile“ aus Spec #3869 (AC-4).

## Changelog

- 2026-12-15: Erste Fassung nach Analyse #3872 (Lösung A: Name ragt in freien Platz, Kurzname nur bei Platzmangel, Auffangnetz unter der Tabelle).
