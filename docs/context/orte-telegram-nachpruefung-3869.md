# Context: orte-telegram-nachpruefung-3869

## Request Summary
Nachprüfung #3840: Ist die Orts-Nachricht (Telegram, Langform) auf dem Handy wirklich lesbar und vollständig? Belege aus echt zugestellten Staging-Nachrichten, Bild in iPhone-Breite, Schwachstellenliste, Korrekturen mit Vorschau Heute/Entwurf.

## Related Files
| Datei | Relevanz |
|---|---|
| src/output/renderers/comparison.py (`render_compare_telegram`, `_telegram_stundenverlauf`, `_telegram_ausblick`) | Aufbau der Ort-Nachricht |
| src/output/renderers/narrow.py (`_tabelle_gekappt`, `_ausblick_gedreht`, `_TG_TABLE_WIDTH`=32, `_TG_PROSE_WIDTH`=56) | Tabellen |
| src/output/renderers/telegram_blocks.py | HTML-Bausteine (`<pre>`, aufklappbar) |
| src/services/compare_briefing_aufbau.py | Kanaltexte Vorschau/Versand |
| .claude/tools/staging_kanal_pruefen.py | Staging-Versand + Mitschrift |
| docs/reference/telegram_format.md, docs/specs/modules/telegram_orte_lesbar_3840.md | Soll |

## Existing Specs
ADR-0095 (Kanalparität), ADR-0134 (Nachricht je Ort), ADR-0042 (Namensform), #3705 (Kürzel in Tabellen).

## Risks
- Geteilter Code mit Trip-Telegram (Ausblick, Kappung).
- Hypothese: `<pre>` im aufklappbaren Zitat wird evtl. nicht als Monospace zugestellt (Screenshot in #3840 bricht wie Proportionalschrift um).
- Hypothese: Wortwerte (Einfach) sprengen die 32 Zeichen, viele gekappte Stundenspalten.
- Öffentliches Repo: PO-Orte und -Konfiguration nie veröffentlichen, Bilder nur mit erfundenen Daten.

## Analysis

### Type
Bug (Nachprüfung #3840). Ergebnis: **nicht vollständig gelöst**.

### Messweg
- 6 Konfigurationen echt über Staging zugestellt (15.12.2026, Stand a3d2c17ff): 17 Werte DE/EN (erfundene Orte), Gewitterlage (Rohwerte), Bergorte mit Warnung und langem Namen, 1 Ort, 8 Orte Standardvorlage. Zu drei davon die Mail derselben Konfiguration.
- `entities` der Telegram-Antwort gelesen: `pre` liegt innerhalb `expandable_blockquote`.
- Darstellung aus dem offenen Telegram-iOS-Quelltext nachgebildet (Menlo 13 pt in `<pre>`, Zitat 14 pt, zugeklappt ab 3 Zeilen, `pre` teilt das Zitat in mehrere Blöcke) und auf macOS mit echtem Menlo/Apple-Emoji gerendert. Kein Foto eines echten iPhones.

### Befunde
| Nr | Befund | Ursache |
|---|---|---|
| B1 | Stundenverlauf unvollständig: 5 von 10 Spalten mit Wert fehlen (DE), 7 in EN (sogar Regen), 7 bei Gewitterlage, 8 bei Standardvorlage; Gewitter fehlt bei der 17-Werte-Auswahl. Verstoß ADR-0095 | `_tabelle_gekappt` verwirft statt zu teilen; Wortwerte brauchen bis 22 Zeichen |
| B2 | Überschrift „3-Tages-Ausblick“ zugeklappt unsichtbar, Tabelle steht namenlos da, danach zweites Zitat | `<pre>` im `<blockquote expandable>` |
| B3 | Wind/Böen fehlen in der Ausblick-Tabelle, stehen zugeklappt darunter, Reihenfolge der Auswahl verletzt | Wortwerte werden ausgelagert (`_ausblick_gedreht`) |
| B4 | Bis 15 gleiche Zeilen „HH ↳ ⚡leicht · CAPE“ | `_stunden_matrix` je Stunde ein Vermerk |
| B5 | Kürzel PR/TH/CT/SD/HU/DP ohne Erklärung und Einheit; freigegeben war „R%“, zugestellt „PR“ | keine Legende (Mail hat eine) |
| B6 | „ohne Wert“ doppelt: „Sicht min, …, Sichtweite“ und „Sicht“ | drei Quellen ohne Abgleich |
| B7 | Einheiten uneinheitlich: „Temperatur 0/7“ ohne °, „3 cm 3 cm 3 cm“, Nullgradgrenze/Luftdruck als Fließtext mit Umbruch in „2086 / m“ | `ausblick_einheit` fehlt |
| B8 | Warnzeit „So 13.12. · 10:00 – Di 15.12. 12:00“ | `_format_validity` |
| B9 | Ab Platz 8 stehen auffällige Werte (gelb bis rot) zugeklappt, z. B. UV 12 rot | Aufteilung nur nach Platz |

Ohne Befund: 32 Zeichen passen (ab 375 pt, auch quer), Spalten mit Emoji fluchten, Tage getrennt, Warnquelle beschriftet, keine Nachricht über 4096 Zeichen.

### Affected Files
| File | Change | Description |
|---|---|---|
| src/output/renderers/comparison.py | MODIFY | Tabellen teilen statt kappen, Ausblick aus dem Zitat, Vermerke bündeln, ohne Wert einmal, Legende im Kopf |
| src/output/renderers/narrow.py | MODIFY | Ausblick-Zeilen (auch Trip) |
| src/app/metric_catalog.py | MODIFY | fehlende Ausblick-Einheiten |
| src/i18n/messages/{de,en}/*.json | MODIFY | Legende, Kurznamen |
| src/output/renderers/alert/official_alerts.py | MODIFY | Warnzeit |

### Scope
5 bis 6 Dateien, ca. 200 Zeilen App-Code. Risiko: mittel (geteilter Ausblick mit Trip).

### Alternativen
A: „Einfach“ als Ampelpunkt wie in der Mail. B: „Einfach“ als Wort, unterscheidet „stark“/„sehr stark“. Beide zeigen alle Spalten. Kippt: ADR-0134 (Ausblick im aufklappbaren Teil), Kappungshinweis aus #3840.

### PO-Entscheidung 2026-12-15
- [x] Entwurf A (Ampelpunkt in beiden Tabellen), B verworfen.
- [x] B9: Werte ab Gelb immer sichtbar, in Nutzer-Reihenfolge, zusätzlich zu den ersten sieben.
