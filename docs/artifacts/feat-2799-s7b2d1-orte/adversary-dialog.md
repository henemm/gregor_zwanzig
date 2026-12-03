# Adversary Dialog — feat-2799-s7b2d1-orte
Spec: docs/specs/modules/feat_2799_s7b2d1_orte.md
Datum: 2026-12-03 19:22

## Checkliste
- [x] **Input:** Orts-Vergleich mit bezugsbereinigter Ampel je Ort (`bezug_m` aus Ortshöhe), Stundenwerte für Nullgrad- und Schneefallgrenze; zur Laufzeit gepatchtes `AMPEL_LESER`.
- [x] **Output:** Übersicht in Klartext, Telegram und Kompakt mit relativem Text und absolutem Wert in Klammern; SMS und Premium-SMS mit `FZ+250@14`, `SL-120`; Ort ohne Höhe mit Hinweis bzw. `*`. Ohne Patch: alle Ausgaben byte-gleich.
- [x] **Side effects:** keine, keine Datenmigration, keine neuen Alarme.
- [x] **AC-1:** Given ein Ort mit 1800 m Höhe, Nullgradgrenze über den Tag mit mehreren Stundenwerten, und `AMPEL_LESER` zur Laufzeit um die beiden Metriken erweitert / When die Klartext-Übersicht der Orte-Mail in DE und EN erzeugt wird / Then zeigt die Zelle den schärfsten Stundenwert als „+250 m über Ortshöhe (2050 m)“ bzw. „+250 m above location elevation (2050 m)“ mit U+2212 bei negativen Werten, und Text und Stufe stammen aus demselben Stundenwert
- [x] **AC-2:** Given ein Ort mit Schneefallgrenze 2280 m bei Ortshöhe 2400 m, aktiv, im Telegram-Orte-Briefing mit Preset / When der Telegram-Text in DE und EN erzeugt wird / Then zeigt die Zelle „−120 m unter Ortshöhe (2280 m)“ bzw. „−120 m below location elevation (2280 m)“, und `@h` in der Stundentabelle bleibt nach relativer Stufe gelb oder schlechter über die bereinigte Ampel
- [x] **AC-3:** Given die Kompakt-Mail der Orte, aktiv, Ort mit Schneefallgrenze 120 m unter Ortshöhe / When die Kompakt-Ortszeile erzeugt wird / Then steht dort ASCII-gefaltet `-120` und `ueber Ortshoehe` bzw. `unter Ortshoehe` (EN `above`/`below location elevation`), ohne U+2212 und ohne Umlaut
- [x] **AC-4:** Given Kompakt-Mail mit der Maximalbelegung (viele Orte, beide Grenzen aktiv, lange Ortsnamen) / When das Byte-Budget der Kompakt-Mail geprüft wird / Then bleibt der Text innerhalb des Budgets, die Kürzung entfernt vorhandene Orte nur nach der bestehenden Regel, und die Zelle wächst von etwa 6 auf etwa 31 Zeichen ohne Überlauf
- [x] **AC-5:** Given Orts-SMS und Premium-SMS, Schneefallgrenze mit mehreren Stundenwerten (darunter 0 und ein negativer Wert) bei Ortshöhe 2400 m, aktiv / When die SMS erzeugt wird / Then lautet das Token `SL-120` ohne Stunde, der Wert ist der Tiefstwert je Stunde über die positiven Stunden, der schärfste davon bestimmt das Token, und Premium-SMS trägt dasselbe Token
- [x] **AC-6:** Given ein Ort ohne Höhe (`elevation_m` fehlt), aktiv / When Klartext, Telegram, Kompakt, SMS und Premium-SMS erzeugt werden / Then steht in Klartext, Telegram und Kompakt „keine Höhe bekannt, nicht bewertet“ (EN „no elevation known, not rated“, Kompakt ASCII-gefaltet) und in SMS und Premium-SMS der absolute Wert mit `*` direkt dahinter (`FZ2650*@14`, `SL2280*`), und keine Zelle trägt eine Stufenfarbe
- [x] **AC-7:** Given ein Orts-Briefing mit zwei Orten, einer mit Höhe, einer ohne / When alle Orte-Kanäle erzeugt werden / Then bekommt jeder Ort seine eigene Aussage (relativ bzw. Hinweis), und der Ort ohne Höhe färbt oder verfälscht den Ort mit Höhe nicht
- [x] **AC-8:** Given `AMPEL_LESER` ohne Nullgradgrenze und Schneefallgrenze (Stand bis S7b2f) / When Orte-Klartext, Telegram, Kompakt, SMS und Premium-SMS erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil, auch mit gesetztem `bezug_m` und mit `snowfall_limit_hourly`, und kein Golden wird neu geschrieben (Gesamt-AC-22)
- [x] **AC-9:** Given aktiv, aber keine Stundenwerte für die Grenze vorhanden (nur Tageswert) / When die Übersicht erzeugt wird / Then zeigt sie den relativen Wert aus dem Aggregat (Tageswert), und die Orte-SMS zeigt wie bisher kein `FZ`-Token ohne Stundenwert
- [x] **AC-10:** Given dieselben Messwerte eines Ortes, aktiv / When Klartext, Telegram, Kompakt, SMS und Premium-SMS erzeugt werden / Then zeigen alle Kanäle dieselbe Stufe für Nullgrad- und Schneefallgrenze (ADR-0095), auch wenn das Tagesmittel eine mildere Stufe ergäbe

## Dialog

### Runde 1
**Adversary:** Testlauf aller genannten Dateien (Ausgabe: docs/artifacts/feat-2799-s7b2d1-orte/test-run-1.txt): 245 Tests, alle gruen, Goldens unveraendert. Mutationen (String-Ersetzung, Sicherungskopie im Scratchpad, je zurueckgespielt und per diff identisch geprueft): faerbt_an/AMPEL_RELATIV-Bedingung entfernt, Aggregat statt schaerfster Wert, erster statt schaerfster, Stufe aus anderem Treffer, Bezug nicht gerundet, SL nur_positiv/tiefst gekippt, SL-Reihe entfernt, Hinweis entfernt, Aggregat-Rueckfall entfernt, Telegram-Stufe/-Zelle ohne Helfer, Klartext/Kompakt ohne Helfer, ampel_ort ohne Bezug (Klartext, Kompakt), bezug_m-Pruefung entfernt, Stern entfernt (builder), EN-Hinweis entstellt: ALLE von mindestens einem Test gefangen. Einzige Ueberlebende: _ascii-Faltung in compact_compare.py:126 bzw. :134 einzeln entfernt (Doppelfaltung im Bestand); beide zusammen entfernt: gefangen. Kein Finding (redundanter Bestandsschutz).
Code reference: src/output/renderers/comparison.py:710 (_bezug_aktiv/_bezug_zelle bis :748, Text und Stufe aus demselben schlimmster_index-Treffer; Telegram-Zelle :765, Telegram-Stufe aus Helfer :959-964)
Code reference: src/output/renderers/email/compact_compare.py:114 (Kompakt-Zelle bis :126)
Code reference: src/output/renderers/orte_sms.py:156 (SL-Stundenreihe, eigene Zeile bis :159)
**Implementierer:** keine Rueckmeldung noetig.

### Runde 2
**Adversary:** Randfaelle: ampel stets dict (resolve_ampel), kein None-Pfad in ampel_mit_bezug; Hoehe 0 gueltig (Marker auch bei 0); SL-Aggregat <=0 mit positiven Stundenwerten -> schaerfster positiver Wert (Test SL_MIT_NULL); alle Stundenwerte <=0 -> kein relativer Text (NO_VALUE); zwei Orte (mit/ohne Hoehe) und zwei Nutzer ohne Vermischung; Kompakt-Byte-Budget mit 15 langen Ortsnamen unter COMPACT_MAX_BYTES, Kuerzung nur am Listenende; inaktiv byte-gleich inkl. Hoehe/SL-Stundenreihe und Goldens. Keine Regression bei Aufrufern: _ortszeile nur in compact_compare.py (keyword-only ampel_ort, Aufrufer angepasst). Kein Finding.
Hinweis LOW (kein Finding): Spec AC-5 nennt `SL-120` aus Sicht Ortshoehe 2400; Test deckt das ab.
**Implementierer:** keine Rueckmeldung noetig.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERIFIED. 245 passed, 0 failed; 20 Mutationen, alle gefangen (ausser redundanter Einzel-_ascii-Faltung, Doppelschutz im Bestand).

## Geprüfte Dateien

- sha256:ad21772b2d5ee6a5608448f482b0c4fac1d24c3b8b728b3fd0733b415a55dd3a  src/output/renderers/comparison.py

## Prüfbasis

- base: 22da4d0953496f3481ffb55c988a371b59507ef4
- blob:e2abd4cc392fdfbe058febfaf55c96030f0e5c1d  src/output/renderers/comparison.py
- fp:0c6b555e8c08777910841ec21abcae3eb04bf4eb997bd93e3f03c3d26893dcf5  src/output/renderers/comparison.py

## Geprüfte Dateien

- sha256:ad21772b2d5ee6a5608448f482b0c4fac1d24c3b8b728b3fd0733b415a55dd3a  src/output/renderers/comparison.py
- sha256:e36f4a79a0f6a705f9a94a4d57d2705059ecfa7a5249cb7bcf65b6f17192e7b3  src/output/renderers/email/compact_compare.py
- sha256:da8266da0a302fab93655220791dbd468c079e4ee64a43fc66806901e5377e09  src/output/renderers/orte_sms.py

## Prüfbasis

- base: 22da4d0953496f3481ffb55c988a371b59507ef4
- blob:e2abd4cc392fdfbe058febfaf55c96030f0e5c1d  src/output/renderers/comparison.py
- blob:124f12b6017119215e68c64269c93c00b4990798  src/output/renderers/email/compact_compare.py
- blob:c06d5ca15ab8d5b6a83f3485b106de8720582212  src/output/renderers/orte_sms.py
- fp:0c6b555e8c08777910841ec21abcae3eb04bf4eb997bd93e3f03c3d26893dcf5  src/output/renderers/comparison.py
- fp:43505e86781b372f4b0ec3e38b094d12a3b471af2da7679372029d692d427d6e  src/output/renderers/email/compact_compare.py
- fp:d04e7ac5466b5f57bd851adc3d80d0ba00623e80eac8ff7631e56e983ffadcb9  src/output/renderers/orte_sms.py

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:ad21772b2d5ee6a5608448f482b0c4fac1d24c3b8b728b3fd0733b415a55dd3a  src/output/renderers/comparison.py
- sha256:e36f4a79a0f6a705f9a94a4d57d2705059ecfa7a5249cb7bcf65b6f17192e7b3  src/output/renderers/email/compact_compare.py
- sha256:da8266da0a302fab93655220791dbd468c079e4ee64a43fc66806901e5377e09  src/output/renderers/orte_sms.py

## Prüfbasis

- base: 22da4d0953496f3481ffb55c988a371b59507ef4
- blob:e2abd4cc392fdfbe058febfaf55c96030f0e5c1d  src/output/renderers/comparison.py
- blob:124f12b6017119215e68c64269c93c00b4990798  src/output/renderers/email/compact_compare.py
- blob:c06d5ca15ab8d5b6a83f3485b106de8720582212  src/output/renderers/orte_sms.py
- fp:0c6b555e8c08777910841ec21abcae3eb04bf4eb997bd93e3f03c3d26893dcf5  src/output/renderers/comparison.py
- fp:43505e86781b372f4b0ec3e38b094d12a3b471af2da7679372029d692d427d6e  src/output/renderers/email/compact_compare.py
- fp:d04e7ac5466b5f57bd851adc3d80d0ba00623e80eac8ff7631e56e983ffadcb9  src/output/renderers/orte_sms.py
