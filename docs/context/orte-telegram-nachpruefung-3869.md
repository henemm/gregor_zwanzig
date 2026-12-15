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

## Stand nach TDD RED (2026-12-15), verbindlich für die Umsetzung

Tests: `tests/tdd/test_3869_telegram_orte_nachpruefung.py` (82: 65 rot, 17 Wächter grün), Helfer `tests/tdd/_3869_orte_telegram_helfer.py`, Commit 726a9449f.

### Entscheidungen zu Spec-Lücken (Tech Lead)
1. B1: zuerst kleinste Tabellenzahl, dann so gleichmäßig wie möglich.
2. B3: heißen Regen % und Regen mm im Ausblick beide „Regen“, behalten sie auch als Ampelpunkt „Regen %“ / „Regen mm“. Test ergänzen.
3. B3: sind alle Ampelgrenzen einer Größe geleert (keine Stufe), steht das Stufenwort statt „–“; der Wert geht nicht verloren. Test ergänzen.
4. B5: die Legende nennt nur Spalten, die mindestens ein Ort zeigt. Test ergänzen.
5. B5: die Ampelzeile der Legende steht immer und im Wortlaut (47 Zeichen); die Grenze 44 gilt für die Kürzelzeilen.
6. B6: Reihenfolge im Block: weitere Werte, „ohne Wert“, Hinweise, Quellen.
7. B6: nur im Ausblick gewählt und dort ohne Wert: „(Ausblick)“. Test ergänzen.
8. B6: ohne jeden Ausblick am Ort zählen dessen Größen nicht einzeln als fehlend.
9. B7: Windrichtung roh behält „°“ in der Zelle („109°“, wie Vorschau).
10. AC-11: 4096 gilt roh und in Telegram-Zählung (UTF-16).

### Alt-Tests umstellen (durch Lesen ermittelt)
- `test_3840_telegram_orte_lesbar.py`: ac1, ac2, ac3, ac4 (beide), ac6, ac7 Trip/Orte, ac10, ac11 EN, ac12, entscheid_a/_b/_symbolwerte/_kappungshinweis, r2_1 Orte, r2_3, f003, f005, f007, r3_2; f006 und r2_2 prüfen
- `test_3756_orte_telegram_ohne_wert.py::test_ac2`, `test_3710_telegram_orte_steckbrief.py::test_ac5`, `test_3047_runde7_orte_kanaele.py::test_k7_*`, `test_3589_tg_ausblick_gewitter_en.py` (ac1, ac3, f003), `test_3574_telegram_orte_validator.py`
- Goldens `compare_briefing_aufbau/versand_langform.telegram.txt`, `trip_briefing_aufbau/*.telegram.txt`
- Helfer `tests/helpers/orte_telegram_text.py` (kennt nur eine Stundentabelle), `tests/helpers/metrik_listen_scan.py`, `tests/test_output_timezone_guard.py`

### Prüfer der zugestellten Nachricht
`.claude/hooks/_telegram_pruefung_orte.py` schreibt das alte Format fest (Ausblick im Block, `HH ↳`, 7 sichtbare Werte, „ohne Wert“ nach Zeilennamen) und lehnt sonst auch AC-14 ab. Die Hauptsitzung stellt ihn auf die Spec um (wie schon in #3840), nicht der Developer-Agent (dessen Rolle schließt Hooks aus); er muss gleich streng bleiben.

### Schluss (Vorgabe der Sitzung wEG)
PO-Auswahl nur privat in `~/.cache/gz3869`, nie ins Repo; Prod-Vergleich nur lesen. Sechs Konfigurationen über Staging zustellen, rendern, B1 bis B9 je mit Bild abhaken (`werkzeug/lauf.py`: Pfade auf eigenes Scratchpad). Danach die Leitung wAQ (Agent gzleitung) per `herdr agent prompt` benachrichtigen und den eigenen Bereich schließen.

### Umfang (PO-Entscheidung 2026-12-15)
Henning hat für #3869 einmalig bis 450 Zeilen App-Code und rund zehn Dateien freigegeben (ein Durchgang statt zwei Teile). Mehr braucht eine neue Freigabe.

### Ergänzende Entscheidungen (Tech Lead)
11. B6: fehlt nur eine Auswertung einer Größe (z. B. Tiefstwert), während eine andere einen Wert hat, gilt die Größe nicht als „ohne Wert“.
12. B4: Vermerke unter dem Ausblick werden nicht hart umbrochen.

### Stand Nachrichten-Prüfer (Hauptsitzung)
Noch nicht geändert: Änderungen an den Prüfwerkzeugen brauchen Hennings getipptes `override` (1 h gültig), angefragt am 2026-12-15. Plan: neue Datei `_telegram_pruefung_orte_tabellen.py` neben dem Prüfer (Stundentabellen ≤ 32 breit, Zeitspalte, jedes Kürzel einmal, keine Einheit in Zellen, Vermerke gebündelt; Ausblick sichtbar, fett, nie im Block; Legende im Kopf mit genau den gezeigten Kürzeln; eine Zeile „ohne Wert“ mit vollen Namen aus `TELEGRAM_WERT_LABELS`, Zusätze nur wenn sie stimmen; Fortsetzung zum Ort davor; 4096 in UTF-16). Im Prüfer selbst: Platzregel „erste sieben plus jeder Wert mit Ampelpunkt“, Folge je Bereich, 🟢-Verbot nur außerhalb der Tabellen, Vortag-Zeile erlaubt. Danach Tests `test_3574_telegram_orte_validator.py` und `test_3710_telegram_orte_validator.py` samt neuer Fälschungsfälle.

## Stand nach Umsetzung (2026-12-15)

- App-Code +434/450, neue Tests 82/82 grün; Endlauf 1595 grün, 61 rot (`green-targeted.txt`).
- Alle 61 Roten hängen laut Developer-Agent am Prüfcode in `.claude/hooks/` (nicht einzeln belegt, nach der Umstellung nachlaufen lassen).
- Der Umfang im Prüfcode wächst um eine dritte Datei: `_kanal_parser.py::parse_compare_telegram` bricht an der Ausblick-Überschrift ab und verliert die jetzt danach stehenden „Weiteren Werte“.
- Für den Adversary: fester Ausblick ohne eigene Auswahl (bis 56 Zeichen breit, jetzt sichtbar), ein einzelner Abschnitt über 4096 Zeichen, gelockerte Sprachwächter (`tests/helpers/deutsche_fragmente.py`).
- Adversary VERIFIED (5 LOW); F001 bis F004 werden als Tests ergänzt.
- Zusatz der Leitung (wAQ): Leerzeichen im Gewittervermerk („4 Uhr(mittel · 7 Uhr)“) in diesem Durchgang beheben, im Handybild-Beleg zeigen, andere Kanäle prüfen und im Issue vermerken. Danach Nachprüfung der Änderung durch denselben Adversary.
- PO-Entscheidung 2026-12-15: Gate-Grenze einmalig auf 650, weil das Gate den Prüfer mitzählt; App-Code (`src`) bleibt unter 450.
- Leerzeichen-Befund: Orte-Ausblickvermerk und Trip-Ausblick mit Auswahl betroffen (behoben); fester Trip-Ausblick betroffen, bleibt wegen AC-12; Mail nicht betroffen; SMS, Premium-SMS und Kurzform bewusst ohne Leerzeichen (`sms_format.md`).

## Übergabe an /60-validate (2026-12-15, 15:00 MEZ)

- Commit f161dd695 enthält die Umsetzung; Volllauf davor 30819 grün, Adversary VERIFIED (3 Runden). Noch nicht committet: dieses Dokument und das neu gestempelte Briefing. `.claude/gate-events.jsonl` und `.claude/herdr_plan_pane.log` nie mitliefern.
- AC-14 trägt jetzt das Label „(nachgelagert)“. Deshalb wurde die Spec über `phase3_spec` mit neuem Briefing automatisch neu freigegeben.
- OFFEN, zuerst erledigen: Die GREEN-Freigabe ging dabei verloren, `auto-green` meldete `human`, weil der Testnachweis älter als 30 Minuten war. Die Phasen wurden trotzdem bis `phase7_validate` weitergeschaltet. Nachholen: benannte Dateien aus `green-targeted.txt` frisch laufen lassen, Artefakt neu registrieren, `auto-green`; `status` muss „GREEN Approved: Yes“ zeigen.
- AC-14 auf Staging: sechs Konfigurationen aus `~/.cache/gz3869` (privat) mit `werkzeug/lauf.py` (Pfad `S` auf das eigene Scratchpad setzen), DE und EN nicht direkt hintereinander (60 s Pause), Orte-Prüfer je Zustellung. Steht dort ein HINWEIS, die Stundenspalten gegen die Mail desselben Versands halten. Ein mehrstufiges Gewitter mit dem Prüfer direkt belegen.
- Handybilder nur mit erfundenen Orten ins Issue, B1 bis B9 einzeln, dazu der Gewittervermerk „4 Uhr (mittel · 7 Uhr)“.
- Im Issue vermerken: fester Trip-Ausblick in Telegram zeigt weiter „Uhr(“ (AC-12), Mail nicht betroffen, SMS/Premium-SMS/Kurzform gewollt ohne Leerzeichen.
- Nach Abschluss Leitung wAQ (Agent gzleitung) per `herdr agent prompt` benachrichtigen, eigenen Bereich zeitversetzt schließen.
