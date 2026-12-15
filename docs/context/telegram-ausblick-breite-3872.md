# Context: telegram-ausblick-breite-3872

## Request Summary
Im 3-Tages-Ausblick der Orts-Telegram-Nachricht rücken breite Werte (dreimal `-12/-10`) unter ihren Namen. Jede Größe soll eine Zeile bleiben, auch auf 375 pt, ohne gekürzte Werte.

## Related Files
| Datei | Relevanz |
|---|---|
| `src/output/renderers/narrow.py` (`_ausblick_tabelle`, `_ausblick_namen`, `_ausblick_gedreht`) | baut die Tabelle, setzt zu lange Namen in eine eigene Zeile |
| `src/i18n/messages/{de,en}/telegram.json` (`telegram.ausblick_zeile.*`) | Zeilennamen |
| `.claude/hooks/_telegram_pruefung_orte_tabellen.py` (`pruefe_ausblick`) | Orte-Prüfer, kennt bisher nur die Zeilenbreite |
| `tests/tdd/test_3869_telegram_orte_nachpruefung.py`, `tests/tdd/_3869_orte_telegram_helfer.py`, `tests/helpers/ausblick_gedreht.py` | Leser akzeptieren heute die zweizeilige Form |
| `docs/reference/telegram_format.md`, `docs/reference/mail_validators.md` | beschreiben die zweizeilige Form |

## Existing Specs
`docs/specs/modules/telegram_orte_nachpruefung_3869.md` (Abschnitt „Breite Werte im Ausblick“, AC-4), ADR-0042 (Namensform), ADR-0134.

## Analysis

### Type
Bug. Nachgestellt mit dem echten Renderer (Testhelfer #3869, Winterausblick) und im Nachweisbild 2 von #3869.

### Ursache
`_ausblick_tabelle` gibt jedem Namen nur die Namensspalte: `32 − Summe(1 + breiteste Zelle je Tag)`. Bei drei Spalten mit 7 Zeichen bleiben 8. Schon „Wind km/h“ (9) passt nicht, obwohl vor der kurzen Zahl „33“ fünf Zeichen frei sind. Alle zu langen Namen bekommen eine eigene Zeile.

### Messung
- Spannen `tief/hoch` gibt es nur bei Temperatur und gefühlter Temperatur. Alle anderen Größen haben höchstens 4 bis 5 Zeichen je Wert (Wortwerte bis 7, dort ist der Name kurz).
- Name + Leerzeichen + erster Wert haben zusammen mindestens 16 Zeichen Platz. Darüber liegen nur „Temperatur °“ (12 + 1 + 7) und „Gefühlt °“ (9 + 1 + 7).
- Nachgemessen am echten Renderer (alle 23 Ausblickgrößen, Extremwerte, Roh und Einfach, DE und EN): Über 16 liegen nur Temperatur (20) und gefühlte Temperatur (17), beide DE. Genau 16 brauchen „0°-Grenze m“, „SF-Grenze m“, „Snow line m“ mit vierstelligem Wert. „Neuschnee cm“ käme erst ab 1000 cm je Tag darüber (unrealistisch).
- 32 Zeichen passen auf 375 pt (rechnerisch 36), bei 393 pt 39.

### Lösung (gewählt, A)
1. Der Name darf in den freien Platz vor dem ersten Tageswert hineinragen; die Werte bleiben rechtsbündig unter ihrem Tag.
2. Nur wenn das nicht reicht, steht ein Kurzname: `Temp °`, `Gef. °` (EN `Temp °`, `Feels °`).
3. Die Form „Name allein, Werte darunter“ entfällt. Tabellen, die heute schon passen, bleiben Zeichen für Zeichen gleich.
4. Auffangnetz: Passt eine Zeile trotz Kurzname nicht, steht die Größe ungekürzt unter der Tabelle (`Name: Mi w · Do w · Fr w`, vorhandene Form für zu breite Werte), nie zweizeilig und nie gekürzt.
5. Der Orte-Prüfer meldet jede Tabellenzeile ohne Namen oder ohne Wert unter jedem Tag.

### Alternativen
- **B Tabelle nach Tagen teilen** (wie der Stundenverlauf): volle Namen, aber jede Größe zweimal und der Dreitagesvergleich zerrissen. Verstößt gegen „jede Größe bleibt eine Zeile“.
- **C Grenze auf 36 Zeichen anheben:** volle Namen, aber auf 375 pt ohne Reserve; bei etwas größerer Schrift bricht die ganze Tabelle um. Kippt die Grenze 32 aus #1001 AC-9.

### Affected Files
narrow.py, telegram.json (de, en), Orte-Prüfer: rund 60 Zeilen. Dazu Tests und Referenzdoku. Geteilt mit dem Trip-Ausblick mit Auswahl (gleicher Fehler, gleiche Behebung).

### Risiko
Niedrig. Kein Datenschema, keine anderen Kanäle.

## Übergabe an Spec, Tests und Nachweis
- Issue-Kommentar mit Analyse und Vorschau ist gepostet (15.12.2026). Entwurf A ist eine Tech-Lead-Entscheidung, Henning hat sie nicht gesehen.
- Rechenregel: Name + 1 + Breite(erster Wert) <= 32 − Summe(1 + Breite der Spalten 2..n). Ende der ersten Tagesspalte = min(längster Name + 1 + Breite Spalte 1, dieser Platz); heute passende Tabellen bleiben zeichengleich.
- Kurznamen: Katalog `telegram.ausblick_zeile_kurz.{temperature,wind_chill}`, DE Temp/Gef., EN Temp/Feels, Einheit angehängt.
- Strukturtest über alle wählbaren Ausblickgrößen mit Extremwerten, DE und EN: je Größe eine Zeile, höchstens 32 Zeichen, Werte enden unter dem Tageskopf.
- Leser verschärfen, die die zweizeilige Form dulden: `lies_ausblick` (`tests/tdd/_3869_orte_telegram_helfer.py`), `namen_einzeilig` und `werte` (`tests/helpers/ausblick_gedreht.py`). `test_zellbreite_sieben_zeichen_in_der_tabelle_acht_darunter` erwartet „Temperatur °“.
- Orte-Prüfer `pruefe_ausblick`: Zeile ohne Namen oder ohne Wert unter jedem Tag melden; `_ausblick_groessen` muss die Kurznamen kennen.
- Staging-Nachweis (echt zugestellt, 393 und 375 pt, hell und dunkel): Vorlage `docs/artifacts/orte-telegram-nachpruefung-3869/werkzeug/lauf.py`, `render_ios.py` eine Ebene höher. Erfundene Ortsnamen, Koordinaten mit zweistelligen Minusgraden tief und hoch an allen drei Tagen; zwischen DE und EN mindestens 60 s Pause.
- Bilder: `/tmp/claude-1000/s/034238028588/scratchpad/shot.sh` rendert auf dem iMac in `~/gz3872` (Ordner am Ende löschen; iMac-Platte war fast voll).
- Server-Checkout nicht anfassen. Leitung: herdr-Agent gzleitung (wAQ). Nach Abschluss Leitung benachrichtigen und eigenen herdr-Bereich selbst schließen.

## Übergabe RED → Umsetzung (15.12.2026)
- Tests: `tests/tdd/test_3872_telegram_ausblick_breite.py` (Rechenregel als `_soll_tabelle`), Leser verschärft, `test_f005_*` (#3840) und zwei #3869-Tests auf Kurznamen umgestellt. Rotlauf: `docs/artifacts/telegram-ausblick-breite-3872/test-red-output.txt`.
- Auffangnetz: passt etwas auch mit Kurzname nicht, immer nur die EINE Größe mit dem größten Platzbedarf herausnehmen (nie Gewitter), neu rechnen, wiederholen. Sonst fielen bei vier Tagen auch „Wind“ und „Gefühlt“ heraus.
- Wortlaut der Prüfer-Meldungen: „ohne Namen“, „ohne Wert unter Mi, Do, Fr“, „Wert '41' steht nicht unter Do“. Ein „–“ zählt als Wert.
