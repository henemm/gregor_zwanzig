# Adversary Dialog — orte-telegram-nachpruefung-3869
Spec: docs/specs/modules/telegram_orte_nachpruefung_3869.md
Datum: 2026-12-15 11:15

## Checkliste
- [x] **Input:** Orte-Abo mit Auswahl für Telegram-Werte, Stundenverlauf und Ausblick, Darstellung je Größe (Roh oder Einfach), Wetterdaten des Nutzers. — Beweis: eigene Zufallsläufe der Prüfung über den echten Renderer
- [x] **Output:** Kopfnachricht mit Legende, danach je Ort eine Nachricht, in der jede gewählte Größe entweder einen Wert hat oder einmal unter „ohne Wert“ steht. — Beweis: 600 Zufallskonfigurationen ohne Abweichung
- [x] **Side effects:** Keine neuen Berechtigungen, Abhängigkeiten oder Speicherfelder. Der Trip-Ausblick in Telegram mit Auswahl ändert sich mit (Ampelpunkte, gebündelte Vermerke, Einheiten). — Beweis: keine neuen Abhängigkeiten oder Speicherfelder; Trip-Ausblick ändert sich wie vorgesehen
- [x] **AC-1:** Given ein Orte-Abo mit 17 Größen im Stundenverlauf, in Deutsch oder Englisch, Roh oder Einfach / When die Telegram-Nachricht gebaut wird / Then steht jede Größe, die in mindestens einer Stunde einen Wert hat, als Spalte in genau einer Stundentabelle, jede Tabelle beginnt mit der Zeitspalte, die Spalten folgen der Auswahl, keine Tabellenzeile ist breiter als 32 Zeichen und kein Hinweis „vollständig per E-Mail“ erscheint. — Beweis: 300 Zufallsläufe gegen die Mail-Zellen; M14, M17, M18, M46 rot
- [x] **AC-2:** Given ein Orte-Abo mit eingeschaltetem Ausblick / When die Nachricht zugestellt wird / Then steht die fette Überschrift „3-Tages-Ausblick“ mit ihrer Tabelle sichtbar außerhalb des aufklappbaren Blocks, und jede Ort-Nachricht enthält höchstens einen aufklappbaren Block, in dem keine Tabelle liegt. — Beweis: M45 bis M47, X1, X11 rot
- [x] **AC-3:** Given Wind und Böen stehen auf „Einfach“ / When Stundenverlauf und Ausblick gebaut werden / Then zeigen beide Tabellen dafür je Stunde und Tag einen Ampelpunkt in derselben Stufe wie die HTML-Mail desselben Abos, die Zeilen Wind und Böen stehen im Ausblick an ihrem Platz der Auswahl und kein Stufenwort wie „mäßig“ steht in den Tabellen. — Beweis: M15, M24, M29 bis M31, M33 bis M36 rot
- [x] **AC-4:** Given ein Ausblick mit zweistelligen Minusgraden wie „-12/-10“ / When die Tabelle gebaut wird / Then bleiben Temperatur und gefühlte Temperatur an ihrem Platz in der Tabelle, kein Wert wird gekürzt und keine Zeile ist breiter als 32 Zeichen. — Beweis: M20, M22 rot; Zufallsläufe mit Extremwerten
- [x] **AC-5:** Given eine Gewitterlage mit gleichem Vermerk in 15 aufeinanderfolgenden Stunden und an drei Tagen / When die Nachricht gebaut wird / Then steht unter dem Stundenverlauf genau eine Zeile „09–23 Uhr ↳ ⚡ leicht · CAPE“ und unter dem Ausblick genau eine Zeile „Mi–Fr ↳ …“; unterschiedliche Vermerke bleiben getrennt und jede Stunde mit Vermerk ist durch genau einen Bereich abgedeckt. — Beweis: M16, M19, M43, J08, J09 rot
- [x] **AC-6:** Given ein Orte-Abo mit sichtbarem Stundenverlauf / When das Briefing gebaut wird / Then enthält nur die Kopfnachricht genau eine aufklappbare Legende mit dem freigegebenen Wortlaut für genau die gewählten Spalten, jedes Kürzel im Tabellenkopf ist dort erklärt, und in den Stundenzellen steht kein „°“ und kein „%“; ohne Stundenverlauf gibt es keine Legende. — Beweis: M06, M07, M12, M13, J01 bis J04 rot
- [x] **AC-7:** Given die Sichtweite fehlt überall und die Niederschlagsart fehlt heute, hat aber im Ausblick einen Wert / When die Nachricht gebaut wird / Then steht genau eine Zeile „ohne Wert: Sichtweite, Niederschlagsart (heute)“ im aufklappbaren Block und keine Größe wird doppelt genannt. — Beweis: M09, M10, M41, M42, M49, J05, J06 rot
- [x] **AC-8:** Given ein Ausblick mit Temperatur, Schneehöhe, Nullgradgrenze und Luftdruck in Rohwerten / When die Tabelle gebaut wird / Then stehen sie als Tabellenzeilen „Temperatur °“, „Schnee cm“, „0°-Grenze m“ und „Druck hPa“ mit reinen Zahlen in den Zellen, bei Orten und beim Trip gleich. — Beweis: U1 bis U5, M23, M32 rot
- [x] **AC-9:** Given eine amtliche Warnung von So 13.12. 10:00 bis Di 15.12. 12:00 / When sie in einer Telegram-Nachricht erscheint / Then lautet die Zeit „So 13.12. 10:00 – Di 15.12. 12:00“, eintägige und ganztägige Zeiten bleiben unverändert, und die Mail schreibt die Zeit wie bisher. — Beweis: M25 bis M28 rot
- [x] **AC-10:** Given ein Abo mit 17 Werten, bei dem Platz 8 unauffällig, Platz 10 gelb und Platz 12 rot ist / When die Nachricht gebaut wird / Then sind die ersten sieben Werte sowie Platz 10 und 12 in dieser Reihenfolge sofort sichtbar und nur die übrigen stehen unter „Weitere Werte“; keiner steht doppelt oder fehlt. — Beweis: M01, M02, X12 rot
- [x] **AC-11:** Given eine Ort-Nachricht mit so vielen Werten, Stunden und Warnungen, dass sie 4096 Zeichen überschreitet / When sie gebaut wird / Then folgt der Rest in einer weiteren Nachricht mit „📍 Name (Fortsetzung)“, jede Nachricht hat höchstens 4096 Zeichen und gültiges HTML, und zusammen enthalten sie jeden Wert. — Beweis: M03, M04, M05, J07 rot
- [x] **AC-12:** Given E-Mail, SMS, Premium-SMS, Telegram-Kurzform, der feste Trip-Ausblick und die Trip-Stundentabellen / When dieselben Briefings vor und nach der Änderung gebaut werden / Then sind ihre Ausgaben Zeichen für Zeichen gleich. — Beweis: Goldens für Mail, SMS, Premium-SMS und Kurzform unverändert grün
- [x] **AC-13:** Given zwei Nutzer mit verschiedenen Orten, Auswahlen und Ampel-Einstellungen / When Vorschau und Versand für beide gebaut werden / Then enthalten Legende, Stundenverlauf, Ampelpunkte und Ausblick nur Auswahl und Werte des jeweiligen Nutzers, und Vorschau und Versand liefern denselben Text. — Beweis: zwei Nutzer über Versandweg und Vorschau, gleicher Text
- [ ] **AC-14 (nachgelagert):** Given die sechs Konfigurationen der Nachprüfung / When sie nach der Auslieferung auf Staging erneut echt zugestellt und in iPhone-Breite gerendert werden / Then ist jeder der neun Befunde B1 bis B9 an einem Bild als behoben belegt, keine Tabellenzeile bricht um und der Beleg mit erfundenen Orten steht im Issue. — NACHGELAGERT (Staging nach Auslieferung)

## Dialog

### Runde 1
**Adversary:** Belege, dass die Umsetzung alle Kriterien erfüllt und nichts Bestehendes bricht. Behauptungen aus Dokumenten zählen nicht.
**Implementierer:** Eigene Läufe des Prüfers: drei neue Testdateien 182 grün, 23 Alt-Dateien 621 grün, weitere 261 Dateien in fünf Läufen grün (`adversary_run1.txt` bis `adversary_run3e.txt`). Die früher genannten 61 Roten treten nicht mehr auf.

### Runde 2
**Adversary:** Zeige, dass die Tests die Zusicherung dort prüfen, wo sie wirkt, und dass zufällige Eingaben nichts verlieren.
**Implementierer:** 600 Zufallskonfigurationen (Stundenverlauf 300, Ausblick 240, Prüfwerkzeug 62) ohne Abweichung. 51 Verfälschungen im Renderer, 25 an Katalogtexten und Einheiten, 34 am Prüfwerkzeug (an einer Kopie). Überlebende Verfälschungen stehen unter Befunde.

### Runde 3
**Adversary:** Nach dem Urteil kam eine Zeile dazu (Leerzeichen vor der Klammer im Gewittervermerk). Verändert sie andere Texte, Breite oder Bündelung, und bewachen die neuen Tests zu F001 bis F004 etwas?
**Implementierer:** Orte-Ausblick DE und EN richtig, fester Trip-Ausblick und Mail unverändert; Läufe 717 und 164 grün (`adversary_run4.txt`, `adversary_run5.txt`). Die früher überlebenden Verfälschungen M11, M21, M37, M38, M44, X9, V02 und V05 sind jetzt rot, ebenso zwei Verfälschungen der neuen Zeile. Nicht direkt belegt: Prüfwerkzeug mit mehrstufigem Gewitter (folgt auf Staging).

## Befunde

- F001 (LOW bis MEDIUM): Prüfwerkzeug, Grenze der Legendenzeile und „genau eine Ausblicktabelle“ ohne Fälschungstest.
- F002 (LOW): Test zu „nie eingestellt“ nutzte Größen, die dort nie erscheinen.
- F003 (LOW): Fettdruck der Fortsetzungs-Kopfzeile nicht gepinnt.
- F004 (LOW): Entscheidungen 6 und 12 nur durch Alt-Tests bewacht.
- F005 (LOW): Legende ohne Ampel nur bei direktem Aufruf ohne Preset denkbar, im Betrieb nicht erreichbar; keine Änderung.
- Beobachtung (vorbestehend): Gewittervermerk „4 Uhr(mittel · 7 Uhr)“ ohne Leerzeichen.

F001 bis F004 sind durch Tests geschlossen (Runde 3). Die Beobachtung zum Leerzeichen ist behoben.

## Code-Referenzen

Code reference: src/output/renderers/narrow.py:966
Code reference: src/output/renderers/narrow.py:1003
Code reference: src/output/renderers/narrow.py:1107
Code reference: src/output/renderers/narrow.py:1172
Code reference: src/output/renderers/comparison.py:907
Code reference: src/output/renderers/comparison.py:920
Code reference: src/output/renderers/comparison.py:953
Code reference: src/output/renderers/comparison.py:975
Code reference: src/output/renderers/comparison.py:1038
Code reference: src/output/renderers/comparison.py:1128
Code reference: src/output/renderers/email/compare_html.py:1249
Code reference: src/output/renderers/email/outlook.py:906
Code reference: src/output/renderers/compare_outlook_metric_ids.py:371
Code reference: src/output/renderers/telegram_blocks.py:75
Code reference: src/output/renderers/channel_layout.py:93
Code reference: src/output/renderers/alert/official_alerts.py:1075
Code reference: src/app/metric_catalog.py:1056
Code reference: src/services/placements_view_service.py:967
Code reference: .claude/hooks/_kanal_parser.py:601
Code reference: .claude/hooks/_telegram_pruefung_orte.py:351
Code reference: .claude/hooks/_telegram_pruefung_orte_tabellen.py:279

## Herkunft der Vorbedingungen

Testdaten aus echten Datenobjekten und dem echten Renderer, erfundene Orte; keine Mocks.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:ed3f88737f9a02ed303e2087a938a1fde5fda0116c6bce2946659cd687cee57a  .claude/hooks/_kanal_parser.py
- sha256:6ddcb4e898308e61a327decc93360d8f572e3e27e400c925aab7f6f79f5e3db7  .claude/hooks/_telegram_pruefung_orte.py
- sha256:eb14acaae3f935a12212d6cfe037dc20b867ce0a715c7f49b1734fa06def756a  .claude/hooks/_telegram_pruefung_orte_tabellen.py
- sha256:2d243d9632db92541ad798f3d1de5f83ae08f31fa33012ee2bad34f271367135  src/app/metric_catalog.py
- sha256:5b50534aaa5d7194d058d1241667b338836dd73582f293367e08e4be101c80e0  src/output/renderers/alert/official_alerts.py
- sha256:0f0183278d813f63057466fb66683071f57c7428af832c0b86dca9af906e35a6  src/output/renderers/channel_layout.py
- sha256:b2e3eb531788d2576f4590abcb801614c8131a8b6838c08f7b59796a579ec568  src/output/renderers/compare_outlook_metric_ids.py
- sha256:d351b1a1b6c24c7099fe65409c5dae3821d1a42041b360c5ce2d9b7a3856ab6f  src/output/renderers/comparison.py
- sha256:bca22692ee80898aedf34ea190bb3441ec6d5e847488390125828e9eb9f0fd43  src/output/renderers/email/compare_html.py
- sha256:a5f7bdeeb74994cbe86628ac29aa894480c3909e9e1fb8a4c72b1753396d5d8c  src/output/renderers/email/outlook.py
- sha256:34f68634a878474a2eb8cb83fe604470c997eac51244f9eb29f44f8566029d5c  src/output/renderers/narrow.py
- sha256:e2d8f72180fdd8b4f4be378ef77f38d630c9d612946851ed0fa605052022b996  src/output/renderers/telegram_blocks.py
- sha256:994e2b54337bffc321f13b355b78e832b1098affe828e3059f3e5273d37299df  src/services/placements_view_service.py

## Prüfbasis

- base: a3d2c17ff5318f957e2d2d2e80132b51e5832c12
- blob:95a7c738d73bb7ca98bd481cf6709bcdd54ec48a  .claude/hooks/_kanal_parser.py
- blob:7d536d19a6adce969704b0bfd6d5f5449513d05e  .claude/hooks/_telegram_pruefung_orte.py
- blob:a30282b012504b87ce856a41d5dde15dd4319875  .claude/hooks/_telegram_pruefung_orte_tabellen.py
- blob:0b70a73aebbd3d09f03c54275b7cd49e022dcd6f  src/app/metric_catalog.py
- blob:e4717fc7d5f118e88d73341b94abe64759d360d7  src/output/renderers/alert/official_alerts.py
- blob:4af20edc9c49d8355f5c15ee0a6a4a7daa758fb0  src/output/renderers/channel_layout.py
- blob:9462b95f29c46bc9aa18fea11fa60f7d594bd44d  src/output/renderers/compare_outlook_metric_ids.py
- blob:e4b5ad30753bab908ad9ca5caf19b8f0803660e2  src/output/renderers/comparison.py
- blob:5c87533ca1e84c434ee80a5e39e8b7eacf01c3dd  src/output/renderers/email/compare_html.py
- blob:d0e213298c579275141ef2ed3d0311bb9b7b4a30  src/output/renderers/email/outlook.py
- blob:1e9269fe60a2ff55fae48be5630a41756ab91eb0  src/output/renderers/narrow.py
- blob:88033d627833a85f8d7e03f697a4cc6fe719451b  src/output/renderers/telegram_blocks.py
- blob:e17e913594639797d5bd874c6d436bf19eb108ea  src/services/placements_view_service.py
- fp:a729a63926e1e9405471d28614c5959af481bd1a5f92843135f1fa749c51bd8b  .claude/hooks/_kanal_parser.py
- fp:ae1c816ff39d25f8f49f70b49753acd81453a68b298c481247c72e657a483f0b  .claude/hooks/_telegram_pruefung_orte.py
- fp:da4c2a97ee6cb69801337be8d97cc3da29cea96688b32f8e4621cf57d54e1484  .claude/hooks/_telegram_pruefung_orte_tabellen.py
- fp:1af84dc4b2a7c057c21b49ec3acd615cfbaed842d7cb1ce324566fc26a0b8562  src/app/metric_catalog.py
- fp:34f26ad647e510ffa5cc31c87cfa8bc9cd2d76363921e7a97b0663b80c67ee93  src/output/renderers/alert/official_alerts.py
- fp:38b13a8456e35202aa919fc6d540db4018090dd657219634d01bd49aaf9e01d2  src/output/renderers/channel_layout.py
- fp:6d72eb397460489c5a8d512b964b419bd908f497ac1bb639774e6ab18215a02b  src/output/renderers/compare_outlook_metric_ids.py
- fp:234a9a27e7cb6264028a7572b6f247c3bc93fc5ae4c76091407dbd40ebd6eda3  src/output/renderers/comparison.py
- fp:77d3a4d932db936add6585654aa8826eb8d2338f292a00ee85912a592c191812  src/output/renderers/email/compare_html.py
- fp:b920b96194a65feaa0f675bafd7bd20c9acd6e12e8920e1281ee607ae86ff535  src/output/renderers/email/outlook.py
- fp:e1da4b26f20152120fb87abd03bf2187d027fbbba44723bca846980a0b33b5fc  src/output/renderers/narrow.py
- fp:27240c439936548d6e812e2a5ba60c50dc6cdbfea8e722c883f04a62bb1da566  src/output/renderers/telegram_blocks.py
- fp:e9230ef3e19c9ca3205cbe7c04fa7e4ff3dfb26429d27e9247860226d50cb85e  src/services/placements_view_service.py
