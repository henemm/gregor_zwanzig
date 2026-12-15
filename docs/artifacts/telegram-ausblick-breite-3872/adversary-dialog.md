# Adversary Dialog — telegram-ausblick-breite-3872
Spec: docs/specs/modules/telegram_ausblick_breite_3872.md
Datum: 2026-12-15 17:04

## Checkliste
- [x] **Input:** Ausblick mit Auswahl (Orte-Telegram und Trip-Telegram), beliebige wählbare Größen, Roh oder Einfach, DE oder EN. — Beweis: 2.400 Zufallsläufe über DE/EN, Roh/Einfach, 2 bis 5 Tage, 1 bis 10 Größen; Orte und Trip nutzen dieselbe Funktion
- [x] **Output:** je Größe genau eine Tabellenzeile mit Namen und Wert unter jedem Tag, höchstens 32 Zeichen; nur wenn auch der Kurzname nicht reicht, steht die Größe unter der Tabelle. — Beweis: Zufallsläufe: keine Zeile über 32 Zeichen, kein Name in eigener Zeile, alle Werte erhalten
- [x] **Side effects:** zwei neue Katalogschlüssel; sonst keine neuen Berechtigungen, Abhängigkeiten oder Speicherfelder. — Beweis: genau zwei neue Katalogschlüssel je Sprache, Katalog-Ratschen grün
- [x] **AC-1:** Given ein Orte-Telegram in Deutsch mit Temperatur, gefühlter Temperatur, Wind und Böen und dreimal `-12/-10` für Temperatur und gefühlte Temperatur / When die Nachricht gebaut wird / Then hat jede dieser vier Größen genau eine Zeile mit ihrem Namen, alle drei Werte stehen ungekürzt und rechtsbündig unter Mi, Do und Fr, und keine Zeile ist breiter als 32 Zeichen. Erwartete Tabelle (Wind 33/41/38, Böen 52/60/57): ``` Mi      Do      Fr Temp °   -12/-10 -12/-10 -12/-10 Gef. °   -12/-10 -12/-10 -12/-10 Wind km/h     33      41      38 Böen km/h     52      60      57 ``` (Die Einrückung des Blocks um 2 Leerzeichen gehört nicht zur Tabelle; jede der fünf Zeilen ist 32 Zeichen breit.) — Beweis: Tabelle wörtlich wie in der Spec, DE und EN
- [x] **AC-2:** Given normale Werte wie `3/8` / When der Ausblick gebaut wird / Then heißen die Zeilen weiter „Temperatur °“ und „Gefühlt °“, und jede Tabelle, die schon vor der Änderung passte, ist Zeichen für Zeichen gleich; ein Kurzname erscheint nur bei der Größe, der der Platz fehlt. — Beweis: 2.100 von 2.100 schon vorher passenden Tabellen byte-identisch zur alten Fassung; schmaler und breiter erster Wert je eigener Test (Runde 2)
- [x] **AC-3:** Given alle wählbaren Ausblickgrößen mit Extremwerten, in Roh und Einfach, in Deutsch und Englisch / When der Ausblick gebaut wird / Then hat jede Größe, deren Werte höchstens 7 Zeichen breit sind, genau eine Tabellenzeile mit Namen (unter der Tabelle stehen wie bisher nur Größen mit breiteren Werten), keine Tabellenzeile ist breiter als 32 Zeichen, und die Werte enden unter dem Tageskopf ihres Tages. — Beweis: 23 Größen mit Extremwerten, DE/EN, Roh/Einfach; Einschränkung F003
- [x] **AC-4:** Given eine Größe, deren Zeile auch mit Kurzname nicht in 32 Zeichen passt / When die Nachricht gebaut wird / Then steht sie ungekürzt als Zeile unter der Tabelle („Name: Mi w · Do w · Fr w“), die übrigen Größen stehen in einer neu gerechneten Tabelle, und nie ist eine Größe zweizeilig oder gekürzt. — Beweis: Verfälschungen N5 und N7 gefangen; breiteste Zeile zuerst heraus, dann neu gerechnet
- [x] **AC-5:** Given ein Trip-Telegram mit Ausblick-Auswahl und dieselben Werte wie in AC-1 / When die Nachricht gebaut wird / Then ist die Ausblick-Tabelle dieselbe wie im Orte-Telegram, und E-Mail, SMS, Premium-SMS, Telegram-Kurzform und fester Ausblick ohne Auswahl sind Zeichen für Zeichen unverändert. — Beweis: Pfadvergleich der vier Vergleichsvorlagen gegen HEAD: nur die Ausblick-Tabelle im Kanal Telegram abweichend
- [x] **AC-6:** Given eine Orte-Nachricht mit einer Tabellenzeile ohne Namen, ohne Wert unter einem Tag oder mit verschobener Spalte / When der Orte-Prüfer läuft / Then meldet er jede dieser Abweichungen, und die neue Form samt Kurznamen „Temp °“ und „Gef. °“ besteht ohne Meldung. — Beweis: 1.236 gültige Tabellen ohne Meldung, 18.552 verfälschte Zeilen alle gemeldet
- [ ] **AC-7 (nachgelagert):** Given Orte mit erfundenen Namen und zweistelligen Minusgraden tief und hoch an allen drei Tagen / When die Nachricht auf Staging echt zugestellt wird, in Deutsch und Englisch (mindestens 60 s Pause dazwischen), und in iPhone-Breite 393 und 375 pt, hell und dunkel, gerendert wird / Then bricht keine Tabellenzeile um, jede Größe steht in einer Zeile, und der Orte-Prüfer ist grün. — NACHGELAGERT

## Dialog

Protokoll von der Hauptsitzung aus den beiden Berichten des Prüf-Agenten übertragen (er konnte die Datei wegen einer Schreibsperre nicht selbst schreiben).

### Runde 1
**Adversary:** Brich die Umsetzung mit eigenen Beweisen: alte gegen neue Fassung des Renderers, zufällige Eingaben, Verfälschungen von Renderer und Prüfwerkzeug, Vergleichsvorlagen gegen HEAD.
**Implementierer:** 2.400 Zufallsläufe alt gegen neu: 2.100 ohne alte Zweizeilenform byte-identisch, 300 mit alter Zweizeilenform jetzt einzeilig, höchstens 32 Zeichen, alle Werte erhalten. 746 gezielte Tests grün (481 + 265). 15 Verfälschungen des Renderers, 13 gefangen; N4 (Gewitter darf herausfallen) ist bei höchstens drei Tagen gleichwertig, N15 (letzter statt erster Wert) war eine Testlücke (F002). Prüfwerkzeug: 8 Verfälschungen im Speicher gefangen, V6 und V9 praktisch gleichwertig, V8 und V11 offen.

### Runde 2
**Adversary:** Bewachen die zwei neuen Tests F002 wirklich, auch je Stelle einzeln? Werden V8 und V11 gefangen? Dürfen F001, F003 und F004 ohne Änderung bleiben?
**Implementierer:** N15 an beiden Stellen einzeln und gemeinsam gefangen, jeweils durch beide neuen Tests. V8 und V11 im Speicher gegen die echte Funktion gefangen (vier Fehlerfälle). Der Prüfer stimmt zu, F001, F003 und F004 nicht zu ändern.

## Befunde

- F001 (LOW): Ab vier Tagen kann die Gewitterzeile ohne Leerzeichen zwischen Name und Wert stehen. Im Betrieb höchstens drei Tage; keine Änderung.
- F002 (LOW): Kein Test mit schmalem erstem und breiten späteren Werten. Behoben durch zwei Tests (Runde 2).
- F003 (LOW): AC-3 und AC-4 widersprechen sich bei unrealistischen Werten ab 10.000 m; die Umsetzung folgt AC-4. Keine Änderung.
- F004 (LOW): Ein unbekannter Tageskopf schaltet die neue Zeilenprüfung ab, weil der feste Ausblick keinen Tageskopf hat. Keine Änderung.

Nicht geprüft: AC-7 (nachgelagert); Verfälschungen des Prüfwerkzeugs per pytest (nur im Speicher).

## Code-Referenzen

Code reference: src/output/renderers/narrow.py:1117
Code reference: src/output/renderers/narrow.py:1129
Code reference: src/output/renderers/narrow.py:1134
Code reference: src/output/renderers/narrow.py:1144
Code reference: .claude/hooks/_telegram_pruefung_orte_tabellen.py:254
Code reference: .claude/hooks/_telegram_pruefung_orte_tabellen.py:297

## Herkunft der Vorbedingungen

Testdaten aus echten Datenobjekten und dem echten Renderer, erfundene Orte, keine Mocks. Kurzname: Bedingung „Name + 1 + erster Wert passt nicht“, belegt durch die AC-1- und AC-2-Tests. Auffangnetz: Bedingung „auch mit Kurzname kein Platz, nicht Gewitter“, belegt durch die AC-4-Tests. Das Prüfwerkzeug liest nur.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:cc2ed1b3ebcc494bc7590f4f3ee7e8c54097ce45fa35b29f9d11ea4219a965e3  .claude/hooks/_telegram_pruefung_orte_tabellen.py
- sha256:3949a71393f5c762dbaee18968cd773bcb2d4b459b9f6813eb69829fe3db7fed  src/output/renderers/narrow.py

## Prüfbasis

- base: 7809caf1520329c890412214251cdca2e0a6ca5e
- blob:3ed795f318e86c877490c4acbe542dff5beb3498  .claude/hooks/_telegram_pruefung_orte_tabellen.py
- blob:e8a31016df2d0519e321d0f5b5883c7192185e87  src/output/renderers/narrow.py
- fp:2fc7aad439a3a2d43b32859af1e1e56dbb204198f4ca6125d8511fe48767c0f5  .claude/hooks/_telegram_pruefung_orte_tabellen.py
- fp:397e8a74c0cdec4cc89efcb067ebb918263c525c003e5160a559b7820d2a5878  src/output/renderers/narrow.py
