# Adversary Dialog — fix-3762-ausblick-grad
Spec: docs/specs/modules/fix_3762_ausblick_einheit_ohne_leerzeichen.md
Datum: 2026-12-04 05:56

## Checkliste
- [x] **Input:** Ausblick-Zelle mit Zahl und Einheit.
- [x] **Output:** `250°`, `4°C`, `60%`; unverändert `15 km/h`, `2 mm`, `12 km`.
- [x] **Side effects:** Mail-Inhalt ändert sich, daher Renderer-Commit-Gate (Modus-Matrix-Test und Validator frisch grün).
- [x] **AC-1:** Given ein Trip mit 3-Tages-Ausblick und Windrichtung, Bewölkung und Regenwahrscheinlichkeit / When die Trip-Mail im Nur-Text- bzw. Kompaktformat erzeugt wird (Deutsch und lang=en) / Then stehen die Werte als `250°`, `70%`, `60%` ohne Leerzeichen vor der Einheit.
- [x] **AC-2:** Given derselbe Trip / When das Trip-Telegram mit 3-Tages-Ausblick erzeugt wird (de und en) / Then enthält der Ausblick `°`, `°C` und `%` ohne Leerzeichen zwischen Zahl und Einheit.
- [x] **AC-3:** Given ein Ortsvergleich mit 3-Tages-Ausblick / When der Orte-Telegram-Steckbrief erzeugt wird (de und en) / Then stehen Grad- und Prozentwerte im Ausblick ohne Leerzeichen, passend zur Orte-Übersicht derselben Nachricht.
- [x] **AC-4:** Given ein Ortsvergleich mit 3-Tages-Ausblick / When die Orte-Mail erzeugt wird (de und en) / Then zeigt die Ausblick-Tabelle `°`, `°C` und `%` ohne Leerzeichen, wie die Vergleichstabelle darüber.
- [x] **AC-5:** Given ein Ausblick mit Wind, Niederschlag und Entfernung / When er in einem der Kanäle erzeugt wird / Then behalten `km/h`, `mm` und `km` ihr Leerzeichen (`15 km/h`, `2 mm`).
- [x] **AC-6:** Given Werte, die auf null abrunden (z. B. -0,3 °C) / When sie im Ausblick erscheinen / Then steht dort `0°C` und niemals `-0`.
- [x] **AC-7:** Given die Regel, welche Einheiten ohne Leerzeichen geschrieben werden / When Übersicht, Vergleichstabelle und Ausblick Zahl plus Einheit zusammensetzen / Then liefern alle denselben Text für denselben Wert, und die Regel existiert nur an einer Stelle (`mit_einheit`).

## Dialog

### Runde 1
**Adversary:** Alle 12 benannten Testdateien gruen (docs/artifacts/fix-3762-ausblick-grad/adversary-run1.txt, 0 FAILED/ERROR). Golden-Diff maschinell geprueft: HEAD-Stand mit Regex `(\d) (°C|°|%)` -> `\1\2` normalisiert ist byte-gleich zum neuen Stand (alle Mail-/Telegram-Goldens, 'OK-pure'); Ausnahmen nur Whitespace (Telegram-Umbruch ac7_trip_altbestand(_ampel)_telegram.txt: Zeile `WDir: 250°  Rain: 48.0 mm  Cloud: 70%  UV: 5  Rain%: 60%` = genau 56 Zeichen, passt in Grenze), Hashes und ein _hinweis-Text. Keine Aenderung ausserhalb Ausblick (km/h, mm unveraendert).
Mutationen (String-Ersetzung, Sicherung im Scratchpad, am Ende cmp identisch): M1 _outlook_text auf alte Form -> rot (AC1-4,6,7, de+en); M2 % raus -> rot; M3 ° raus -> rot; M4 °C raus -> rot; M5 round_text im Ausblick entfernt -> rot (AC-6); M6/M7 _fmt_metric Duplikat/Altform -> rot (AC-7); M8 format_value Altform -> rot (AC-3); M9 leere-Einheit-Zweig entfernt -> rot; M10 mm ohne Leerzeichen -> rot (AC-5); dupliziertes Regel-Literal ohne % in _fmt_metric -> rot. M11 (None-Unit ohne `or ""`) bleibt gruen: aequivalent, mit_einheit faengt None selbst ab, kein Finding. Wirkung an der Nutzerstelle (Trip-Mail/Telegram, Orte-Telegram/-Mail) ist durch die Mutation an der gemeinsamen Zelle belegt.
**Implementierer:** (nicht beteiligt)

### Runde 2
**Adversary:** Nachbohren: Edge Cases leere Einheit (`("5","")->"5"`), None-Unit, km/km/h/mm (AC-5 inkl. direkter _outlook_text-Probe), -0.3 -> `0°C` (Orte-Telegram und -Mail, de/en), Kompaktformat (`70%`, `8C`, `250`), HTML-Trip-Zellen. Zweiter Lauf: docs/artifacts/fix-3762-ausblick-grad/adversary-run2-tail.txt, keine Fehler. Weitere Einheiten-Stellen mit festem Leerzeichen ausserhalb des Scopes (alert/render.py, helpers.py _range_pill) sind laut Spec ausdruecklich Out-of-Scope. Keine Findings.
**Implementierer:** (nicht beteiligt)

## Bestätigungen

Confirmation: AC-1..AC-4 (Trip/Orte, Mail/Telegram, de+en) CONFIRMED - Ausblick-Zelle nutzt mit_einheit
Code reference: src/output/renderers/compare_outlook_metric_ids.py:466

Confirmation: AC-6 (nie -0, 0°C) CONFIRMED - round_text vor mit_einheit
Code reference: src/output/renderers/compare_outlook_metric_ids.py:464

Confirmation: AC-7 (eine Regel, Konstante) CONFIRMED - Einheiten ohne Leerzeichen nur hier
Code reference: src/output/metric_format.py:97

Confirmation: AC-7/AC-5 (Helfer; km/h, mm, km behalten Leerzeichen) CONFIRMED
Code reference: src/output/metric_format.py:161

Confirmation: AC-3/AC-7 (format_value nutzt den Helfer, Übersicht) CONFIRMED
Code reference: src/output/metric_format.py:158

Confirmation: AC-4/AC-7 (Vergleichstabelle _fmt_metric ohne Duplikat der Regel) CONFIRMED
Code reference: src/output/renderers/email/compare_html.py:844

## Herkunft der Vorbedingungen

entfällt, kein default_lang konfiguriert

## Verdict
**VERIFIED**

0 Findings; Mutationen M1-M10 rot, M11 äquivalent (kein Finding). Golden-Diff nur Ausblickszeilen. Offen für Phase 7: Renderer-Gate und Staging-Validatoren.

## Geprüfte Dateien

- sha256:aca53d6d869ec9ef652936ed10c003c4f0562bbee6e6758dbe3319a4d13026a1  src/output/metric_format.py
- sha256:91204c5a84d6ecf1f589f087188edba36abc4b97c58812e3e1e646c0c5e54c16  src/output/renderers/compare_outlook_metric_ids.py
- sha256:1ed8175216efce8523f2e8f9fe27886ffaa25ac0aee6100a260bf10a917a0a8f  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:d7951e8139e74f9044e9a7891eed707a19c3edd8  src/output/metric_format.py
- blob:f445ddf25c83d52b2571bee19bd1586ec13701b7  src/output/renderers/compare_outlook_metric_ids.py
- blob:604a984968820b0608e83bb7b01404ef41ec13e5  src/output/renderers/email/compare_html.py
- fp:9bbaa5cbcf373a9faeefe6a32363166e71e92bee5ae08875e9b1fc82fa278e5d  src/output/metric_format.py
- fp:79347380ffb02862cb2f14fd3d25fd5a0a17a3c16ee36904ea19a284b2fde777  src/output/renderers/compare_outlook_metric_ids.py
- fp:d9da6efdb14bc80fa50b0ca600317b4ec1fbbd4646157b5c731dd0af0da77ce1  src/output/renderers/email/compare_html.py
