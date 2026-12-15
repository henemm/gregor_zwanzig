---
entity_id: telegram_orte_nachpruefung_3869
type: bugfix
created: 2026-12-15
updated: 2026-12-15
status: implemented
workflow: orte-telegram-nachpruefung-3869
supersedes: []
version: "1.0"
tags: [telegram, orte, ausblick, stundenverlauf, ampelpunkt, kanal-paritaet, "#3869", "#3840"]
---

# Orte-Telegram: neun Befunde der Nachprüfung beheben (#3869)

## Approval

- [ ] Approved

## Purpose

Die Nachprüfung von #3840 hat an echt zugestellten Orte-Nachrichten neun Schwachstellen gefunden (B1 bis B9): Stundenspalten fehlen, der Ausblick ist eingeklappt und ohne Überschrift, Kürzel sind unerklärt, auffällige Werte sind versteckt. Diese Spec behebt alle neun nach Entwurf A (PO-Entscheidung 2026-12-15) und legt fest, wie die Behebung am Ende belegt wird.

## Source

- **File:** `src/output/renderers/comparison.py`, `src/output/renderers/narrow.py`
- **Identifier:** `_telegram_kopf`, `_telegram_ort_nachricht`, `_telegram_stundenverlauf`, `_stunden_matrix`, `_telegram_wertzeilen`, `_telegram_ausblick` (comparison.py); `_tabelle_gekappt`, `_gedreht_eintraege`, `_ausblick_gedreht`, `ausblick_telegram` (narrow.py)

Schicht: Python-Core. Kein Go- und kein Frontend-Code, kein Datenschema.

## Scope

- **In:** Orte-Telegram Langform (Versand und Vorschau, ein Pfad über `compare_kanaltexte_rendern`). Über geteilte Bausteine auch der Trip-Ausblick in Telegram mit Ausblick-Auswahl (B3, B4, B7) und die mehrtägige Warnzeit in allen Telegram-Nachrichten (B8).
- **Out:** E-Mail, SMS, Premium-SMS, Telegram-Kurzform, fester Trip-Ausblick ohne Auswahl, Trip-Stundentabellen je Segment. Ihre Ausgabe bleibt byte-identisch.

## Estimated Scope

- **LoC:** ca. 200 bis 250 App-Code, dazu Tests und Goldens
- **Files:** comparison.py, narrow.py, telegram_blocks.py, metric_catalog.py, official_alerts.py, evtl. der geteilte Zellenbau des Ausblicks (Ampelstufe je Zelle), dazu Katalogtexte DE/EN. Das sind mehr als fünf Dateien; eine Aufteilung brächte einen halb behobenen Zwischenstand beim Nutzer, deshalb ein Durchgang.
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `email.compare_html.hour_cell_texts` / `_visible_hour_metrics` / `_should_merge_wind_dir` | function | Spalten und Werte des Stundenverlaufs wie in der Mail |
| `metric_format.darstellung` | function | Form und Ampelstufe einer „Einfach“-Zelle, eine Quelle für Mail und Telegram |
| `narrow.ausblick_telegram` | function | gedrehter Ausblick, geteilt Trip und Orte |
| `telegram_blocks` | module | `pre_tabelle`, `aufklappbar`, `AMPEL_PUNKT`, Escaping |
| `metric_catalog` (`ausblick_einheit`, `display_unit`) | data | Einheit am Zeilennamen |
| i18n-Katalog | data | neue Texte DE und EN |
| ADR-0095, ADR-0134, ADR-0042, ADR-0104 | decision | Kanalparität, Nachricht je Ort, Namensform, Zweisprachigkeit |

## Implementation Details

**Aufbau der Ort-Nachricht, von oben:** Name, Warnungen, sichtbare Werte, `Stundenverlauf (Ortszeit)` mit ein bis mehreren Tabellen und gebündelten Vermerken, Vortag-Zeile, fette Überschrift `3-Tages-Ausblick` mit Tabelle und Zeilen darunter, zuletzt genau ein aufklappbarer Block (weitere Werte, „ohne Wert“, Hinweise, Quellen). Im aufklappbaren Block steht keine Tabelle mehr.

**B1 Tabellen teilen statt kappen.** Passen die Spalten nicht in 32 Zeichen, entstehen mehrere Tabellen mit je eigener Zeitspalte: die kleinste Anzahl, bei der jede passt, Spalten gleichmäßig verteilt, Reihenfolge der Auswahl. `_tabelle_gekappt` und der Hinweis `allgemein.telegram_limit.stundenverlauf.*` entfallen.

**B2 Ausblick sichtbar.** Überschrift fett, Tabelle außerhalb des aufklappbaren Blocks. Der Zustandstext „Ausblick nicht verfügbar“ steht ebenfalls sichtbar unter der Überschrift.

**B3 Entwurf A.** Werte, die in der HTML-Mail bei „Einfach“ ein Ampelpunkt sind, erscheinen in Stundenverlauf und Ausblick als 🟢 🟡 🟠 🔴. Form und Stufe kommen aus `darstellung`, keine eigene Kennungsliste und keine zweite Schwellenlogik. Die Windrichtung folgt ohne Leerzeichen (`🟡SW`). Zeilen mit Ampelpunkt tragen keine Einheit im Namen. Größen, die in der Mail bei „Einfach“ ein Symbol oder Wort sind, bleiben es; lange Wörter (Sonne: „wechselhaft“) stehen sichtbar unter der Tabelle.

**Breite Werte im Ausblick.** Eine Zelle darf bis 7 Zeichen breit sein (`-12/-10`). Passt ein Zeilenname nicht vor seine Werte, steht er in einer eigenen Tabellenzeile und die Werte in der nächsten. So bleibt die Größe in der Tabelle und an ihrem Platz. Breitere Wortwerte stehen unter der Tabelle.

**B4 Vermerke bündeln.** Gleiche Vermerke werden zusammengefasst. Stunden: `09–23 Uhr ↳ ⚡ leicht · CAPE`, einzeln `09 Uhr ↳ …`, mit Lücke `09–11, 14–16 Uhr ↳ …`; EN `09:00–23:00 ↳ …`. Tage: `Mi–Fr ↳ ⚡ leicht · 4 Uhr · CAPE`, mit Lücke `Mi, Fr ↳ …`. „Zusammenhängend“ folgt der Reihenfolge der Daten, auch über Mitternacht. Verschiedene Vermerke bleiben getrennt.

**B5 Legende in der Kopfnachricht**, aufklappbar, einmal je Briefing, nur wenn mindestens ein Ort einen Stundenverlauf zeigt, nur gewählte Größen in Spaltenreihenfolge, auf höchstens 44 Zeichen je Zeile gepackt. Wortlaut laut Vorschau:

```
Kürzel im Stundenverlauf
TF gefühlte Temperatur °C
W Wind km/h mit Richtung · G Böen km/h
PR Regenwahrscheinlichkeit % · R Regen mm
TH Gewitter · CT Wolken % · UV UV-Index
HU Luftfeuchte % · DP Taupunkt °C
🟢 unkritisch · 🟡 Achtung · 🟠 Warnung · 🔴 Gefahr
```

EN:

```
Abbreviations in the hourly view
TF feels-like temperature °C
W wind km/h with direction · G gusts km/h
PR chance of rain % · R rain mm
TH thunderstorm · CT cloud % · UV UV index
HU humidity % · DP dew point °C
🟢 no concern · 🟡 caution · 🟠 warning · 🔴 danger
```

Größen auf „Einfach“ stehen ohne Einheit („W Wind mit Richtung“), „mit Richtung“ nur bei gewählter Windrichtung. Übrige Größen: `T Temperatur °C`, `CL tiefe Wolken %`, `CM mittelhohe Wolken %`, `CH hohe Wolken %`, `VS Sichtweite km`, `PT Niederschlagsart`, `SL Schneefallgrenze m`, `FZ Nullgradgrenze m`, `HP Luftdruck hPa`, `SD Schneehöhe cm`, `NS24+ Neuschnee cm`; EN entsprechend aus den Katalognamen, klein geschrieben. In den Stundenzellen entfallen dafür alle Einheiten (`7` statt `7°`, `8` statt `8%`).

**B6 Eine Zeile „ohne Wert“** am Ende des aufklappbaren Blocks. Die drei Quellen (Werte, Stundenverlauf, Ausblick) werden über die Katalog-Kennung zusammengeführt, jede Größe einmal mit vollem Namen. Fehlt sie nur heute und hat im Ausblick einen Wert: `(heute)` / `(today)`; fehlt sie nur im Ausblick: `(Ausblick)` / `(outlook)`. Ohne gespeicherte Auswahl bleiben die fehlenden Tageswerte wie bisher ungenannt (#3047 B-L4). Im Trip bleibt die Zeile unter der Ausblick-Tabelle.

**B7 Einheiten am Namen** auch für die bisher fehlenden Größen: `Temperatur °`, `Schnee cm`, `Neuschnee cm`, `0°-Grenze m`, `SF-Grenze m`, `Druck hPa`; EN `Temp °`, `Snow cm`, `New snow cm`, `0° level m`, `Snow line m`, `Press hPa`. Keine Einheit in der Zelle.

**B8 Warnzeit** über mehrere Tage in Telegram: `So 13.12. 10:00 – Di 15.12. 12:00`. Eintägige und ganztägige Warnungen bleiben. Da `_format_validity` auch die Mail speist, wählt der Telegram-Aufruf die Form ausdrücklich; der Standard bleibt für die Mail unverändert.

**B9 Auffällige Werte immer sichtbar.** Sichtbar sind die ersten sieben Werte und zusätzlich jeder spätere Wert mit Stufe Gelb, Orange oder Rot, in der Reihenfolge der Auswahl. Nur der Rest steht unter „Weitere Werte“; bleibt keiner, entfällt diese Überschrift.

**Länge.** Überschreitet eine Ort-Nachricht 4096 Zeichen, folgt der Rest als weitere Nachricht mit dem Kopf `📍 {Name} (Fortsetzung)` / `(continued)`. Geteilt wird nur zwischen Abschnitten oder Tabellen, nie innerhalb. Nichts wird abgeschnitten.

**Schluss-Nachweis.** Die sechs Konfigurationen der Nachprüfung werden nach der Auslieferung auf Staging erneut zugestellt, mit `docs/artifacts/orte-telegram-nachpruefung-3869/render_ios.py` gerendert und je Befund mit Bild abgehakt. Findet sich dabei eine neue Schwachstelle, geht sie zurück in die Umsetzung. Die Auswahl des PO wird nur gelesen und bleibt außerhalb des öffentlichen Repos; veröffentlichte Bilder zeigen nur erfundene Orte.

## Expected Behavior

- **Input:** Orte-Abo mit Auswahl für Telegram-Werte, Stundenverlauf und Ausblick, Darstellung je Größe (Roh oder Einfach), Wetterdaten des Nutzers.
- **Output:** Kopfnachricht mit Legende, danach je Ort eine Nachricht, in der jede gewählte Größe entweder einen Wert hat oder einmal unter „ohne Wert“ steht.
- **Side effects:** Keine neuen Berechtigungen, Abhängigkeiten oder Speicherfelder. Der Trip-Ausblick in Telegram mit Auswahl ändert sich mit (Ampelpunkte, gebündelte Vermerke, Einheiten).

## Acceptance Criteria

- **AC-1:** Given ein Orte-Abo mit 17 Größen im Stundenverlauf, in Deutsch oder Englisch, Roh oder Einfach / When die Telegram-Nachricht gebaut wird / Then steht jede Größe, die in mindestens einer Stunde einen Wert hat, als Spalte in genau einer Stundentabelle, jede Tabelle beginnt mit der Zeitspalte, die Spalten folgen der Auswahl, keine Tabellenzeile ist breiter als 32 Zeichen und kein Hinweis „vollständig per E-Mail“ erscheint.
  - Test: Nachricht mit echten DTOs rendern, Spaltenköpfe aller Tabellen gegen die sichtbaren Spalten der Mail abgleichen, Breite messen (Emoji zählt doppelt).

- **AC-2:** Given ein Orte-Abo mit eingeschaltetem Ausblick / When die Nachricht zugestellt wird / Then steht die fette Überschrift „3-Tages-Ausblick“ mit ihrer Tabelle sichtbar außerhalb des aufklappbaren Blocks, und jede Ort-Nachricht enthält höchstens einen aufklappbaren Block, in dem keine Tabelle liegt.
  - Test: HTML der Nachricht parsen; Lage von Überschrift, `<pre>` und `<blockquote expandable>` prüfen, auch für den Zustand ohne Ausblick-Daten.

- **AC-3:** Given Wind und Böen stehen auf „Einfach“ / When Stundenverlauf und Ausblick gebaut werden / Then zeigen beide Tabellen dafür je Stunde und Tag einen Ampelpunkt in derselben Stufe wie die HTML-Mail desselben Abos, die Zeilen Wind und Böen stehen im Ausblick an ihrem Platz der Auswahl und kein Stufenwort wie „mäßig“ steht in den Tabellen.
  - Test: Stufen je Zelle gegen die Ampelpunkte der HTML-Mail vergleichen, mit zwei verschiedenen Ampel-Einstellungen, damit alle vier Farben vorkommen.

- **AC-4:** Given ein Ausblick mit zweistelligen Minusgraden wie „-12/-10“ / When die Tabelle gebaut wird / Then bleiben Temperatur und gefühlte Temperatur an ihrem Platz in der Tabelle, kein Wert wird gekürzt und keine Zeile ist breiter als 32 Zeichen.
  - Test: Ausblick mit drei Wintertagen rendern, Werte und Reihenfolge der Zeilen prüfen, DE und EN.

- **AC-5:** Given eine Gewitterlage mit gleichem Vermerk in 15 aufeinanderfolgenden Stunden und an drei Tagen / When die Nachricht gebaut wird / Then steht unter dem Stundenverlauf genau eine Zeile „09–23 Uhr ↳ ⚡ leicht · CAPE“ und unter dem Ausblick genau eine Zeile „Mi–Fr ↳ …“; unterschiedliche Vermerke bleiben getrennt und jede Stunde mit Vermerk ist durch genau einen Bereich abgedeckt.
  - Test: Durchgehende, unterbrochene, einzelne und über Mitternacht laufende Vermerke rendern.

- **AC-6:** Given ein Orte-Abo mit sichtbarem Stundenverlauf / When das Briefing gebaut wird / Then enthält nur die Kopfnachricht genau eine aufklappbare Legende mit dem freigegebenen Wortlaut für genau die gewählten Spalten, jedes Kürzel im Tabellenkopf ist dort erklärt, und in den Stundenzellen steht kein „°“ und kein „%“; ohne Stundenverlauf gibt es keine Legende.
  - Test: Kürzel der Tabellenköpfe gegen die Legende abgleichen, über alle wählbaren Stundengrößen, DE und EN; Fall mit ausgeschaltetem Stundenverlauf.

- **AC-7:** Given die Sichtweite fehlt überall und die Niederschlagsart fehlt heute, hat aber im Ausblick einen Wert / When die Nachricht gebaut wird / Then steht genau eine Zeile „ohne Wert: Sichtweite, Niederschlagsart (heute)“ im aufklappbaren Block und keine Größe wird doppelt genannt.
  - Test: Fehlende Werte in jeder Kombination aus Werten, Stundenverlauf und Ausblick rendern; Fall „nie eingestellt“ nennt fehlende Tageswerte weiterhin nicht.

- **AC-8:** Given ein Ausblick mit Temperatur, Schneehöhe, Nullgradgrenze und Luftdruck in Rohwerten / When die Tabelle gebaut wird / Then stehen sie als Tabellenzeilen „Temperatur °“, „Schnee cm“, „0°-Grenze m“ und „Druck hPa“ mit reinen Zahlen in den Zellen, bei Orten und beim Trip gleich.
  - Test: Ausblick für beide Kontexte aus denselben Daten rendern und Zeilen vergleichen, DE und EN.

- **AC-9:** Given eine amtliche Warnung von So 13.12. 10:00 bis Di 15.12. 12:00 / When sie in einer Telegram-Nachricht erscheint / Then lautet die Zeit „So 13.12. 10:00 – Di 15.12. 12:00“, eintägige und ganztägige Zeiten bleiben unverändert, und die Mail schreibt die Zeit wie bisher.
  - Test: Orte-Telegram, Trip-Telegram und Einzelwarnung per Telegram gegen den Wortlaut prüfen; Mail-Ausgabe gegen den bisherigen Text.

- **AC-10:** Given ein Abo mit 17 Werten, bei dem Platz 8 unauffällig, Platz 10 gelb und Platz 12 rot ist / When die Nachricht gebaut wird / Then sind die ersten sieben Werte sowie Platz 10 und 12 in dieser Reihenfolge sofort sichtbar und nur die übrigen stehen unter „Weitere Werte“; keiner steht doppelt oder fehlt.
  - Test: Werte mit gezielten Stufen rendern; Fälle ohne auffällige und mit ausschließlich auffälligen weiteren Werten.

- **AC-11:** Given eine Ort-Nachricht mit so vielen Werten, Stunden und Warnungen, dass sie 4096 Zeichen überschreitet / When sie gebaut wird / Then folgt der Rest in einer weiteren Nachricht mit „📍 Name (Fortsetzung)“, jede Nachricht hat höchstens 4096 Zeichen und gültiges HTML, und zusammen enthalten sie jeden Wert.
  - Test: Größte wählbare Konfiguration mit 24 Stunden rendern und Inhalte aller Nachrichten gegen die ungeteilte Fassung abgleichen.

- **AC-12:** Given E-Mail, SMS, Premium-SMS, Telegram-Kurzform, der feste Trip-Ausblick und die Trip-Stundentabellen / When dieselben Briefings vor und nach der Änderung gebaut werden / Then sind ihre Ausgaben Zeichen für Zeichen gleich.
  - Test: Bestehende Goldens dieser Ausgaben bleiben unverändert grün.

- **AC-13:** Given zwei Nutzer mit verschiedenen Orten, Auswahlen und Ampel-Einstellungen / When Vorschau und Versand für beide gebaut werden / Then enthalten Legende, Stundenverlauf, Ampelpunkte und Ausblick nur Auswahl und Werte des jeweiligen Nutzers, und Vorschau und Versand liefern denselben Text.
  - Test: Zwei Nutzer mit getrennten Datenverzeichnissen über `compare_kanaltexte_rendern` und den Versandpfad.

- **AC-14 (nachgelagert):** Given die sechs Konfigurationen der Nachprüfung / When sie nach der Auslieferung auf Staging erneut echt zugestellt und in iPhone-Breite gerendert werden / Then ist jeder der neun Befunde B1 bis B9 an einem Bild als behoben belegt, keine Tabellenzeile bricht um und der Beleg mit erfundenen Orten steht im Issue.
  - Test: Live-Prüfung mit dem Prüfwerkzeug aus `docs/artifacts/orte-telegram-nachpruefung-3869/`, Abhakliste B1 bis B9 mit Bild.

## Test Plan

- **Kern-Schicht:** neue Datei `tests/tdd/test_3869_telegram_orte_nachpruefung.py` für AC-1 bis AC-13 mit echten DTOs und echten Renderern, ohne Mocks. Bestehende Tests, die Kappung, Vermerk je Stunde oder Ausblick im aufklappbaren Block festschreiben (`test_3840_*`, `test_3756_*`, `test_telegram_metric_notice.py` u. a.), werden auf das neue Soll umgestellt.
- **Goldens:** Orte-Langform und Trip-Telegram mit Ausblick-Auswahl neu, Freigabe über `tests/golden/FREIGABE.json`.
- **Live:** AC-14 auf Staging.

## Definition of Done

- AC-1 bis AC-13 durch erst rote, dann grüne Tests belegt, Kern-Schicht und alle CI-Checks grün.
- Goldens neu erzeugt und freigegeben; Mail, SMS, Premium-SMS und Kurzform unverändert.
- Nachtrag in ADR-0134 und `docs/reference/telegram_format.md` aktualisiert.
- AC-14 auf Staging belegt: Abhakliste B1 bis B9 mit Bild im Issue, kein Befund offen.
- Danach Produktion mit Selftest, Issue geschlossen.

## Known Limitations

- „stark“ und „sehr stark“ können denselben Ampelpunkt haben (vom PO in Kauf genommen).
- Die Darstellung wird nach dem offenen Quelltext von Telegram für iOS nachgebildet, nicht auf einem echten iPhone fotografiert.
- Zwei oder drei Stundentabellen machen die Nachricht länger; dafür fehlt kein Wert.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0134, Nachtrag: Der Ausblick steht sichtbar statt im aufklappbaren Teil; Werte ab Gelb sind zusätzlich zu den ersten sieben sichtbar; die Kopfnachricht trägt die Legende; eine überlange Ort-Nachricht wird fortgesetzt statt gekürzt.
- **Verworfen:** Alternative B (Stufenwort statt Punkt in der Tabelle, Wind und Böen unter dem Ausblick), PO 2026-12-15.

## Changelog

- 2026-12-15: Erste Fassung nach PO-Entscheidung Entwurf A und „Werte ab Gelb immer sichtbar“.
