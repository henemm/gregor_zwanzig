# Adversary Dialog — browser-fixture-4123
Spec: docs/specs/fast/browser-fixture-4123.md
Datum: 2026-12-28 13:05

## Checkliste
- [x] **AC-1:** Given zwei Tests im selben Lauf, die `browser` anfordern, When beide laufen, Then ist es dasselbe Browser-Objekt und der Zähler zeigt genau einen Chromium-Start. — Beleg: 39 passed
- [x] **AC-2:** Given ein Test mit `browser_kontext`, When er endet, Then ist sein Kontext geschlossen und der nächste Test bekommt einen neuen, leeren Kontext (keine Cookies/Seiten vom Vorgänger). — Beleg: 39 passed
- [x] **AC-3:** Given ein Testlauf mit Browserstarts, When er endet, Then nennt die Abschlusszeile die Zahl der Starts je Browserart, und bei `BROWSER_START_MAX=1` scheitert der Lauf, sobald eine Art öfter gestartet wurde. — Beleg: 39 passed
- [x] **AC-4:** Given eine neue Testdatei mit direktem `chromium.launch()` außerhalb der Ausnahmeliste, When die Ratsche läuft, Then scheitert sie mit Dateinamen; ebenso wenn eine gelistete Datei keinen direkten Start mehr enthält. — Beleg: 39 passed
- [x] **AC-5:** Given der Ausgangsstand, When die Ratsche läuft, Then ist sie grün und die Liste enthält genau die heutigen Dateien mit direktem Browserstart unter `tests/`. — Beleg: 39 passed

## Dialog

### Runde 1
**Adversary:** (1) Fordert im Hauptprozess irgendein Test eine Pool-Fixture an? (2) Faellt der neue Unterprozess-Test rot ohne Einbindung? (3) Gruen im Lauf?
**Implementierer:** (1) grep `def test_...(browser|browser_kontext|browser_fuer)` ueber tests/: einziger Treffer tests/test_browser_start_ratsche.py:89 (String-Inhalt einer Fixture-Datei, kein Test); Dateien mit browser_kontext/browser_fuer: conftest, Pool-Tests, Ratsche, Helper. (2) Mutation: pytest_plugins-Eintrag "tests.helpers.browser_pool" in tests/conftest.py per String-Ersetzung entfernt (Sicherung im Scratchpad): test_fixture_ueber_tests_conftest_eingebunden FAILED. Original wiederhergestellt, `diff` leer (RESTORED), Test danach wieder gruen; git diff --stat conftest unveraendert 7+/1-. (3) Lauf der 5 Dateien: 39 passed, 0 failed, 0 skipped, Abschluss "Browserstarts: chromium=13".
Code reference: tests/test_browser_pool.py:163
Code reference: tests/conftest.py:24

### Runde 2
**Adversary:** Frischer Beweis je AC, kein reiner Verweis auf das alte Protokoll.
**Implementierer:** AC-1: test_zwei_tests_teilen_einen_browser_und_zaehler_zeigt_einen_start (tests/test_browser_pool.py:64) im 39er-Lauf gruen; zusaetzlich der Einbindungstest erwartet `{"chromium": 1}`. AC-2: test_kontext_wird_geschlossen_und_naechster_ist_leer (:96) gruen. AC-3: test_abschlusszeile_zaehlt_starts_je_art_mit_datei (:116) und test_grenze_eins_laesst_lauf_mit_zwei_starts_scheitern (:126) gruen; echte Abschlusszeile "Browserstarts: chromium=13" im Lauf sichtbar. AC-4: test_neue_datei_mit_launch_ausserhalb_der_liste_scheitert und test_gelistete_datei_ohne_start_scheitert (tests/test_browser_start_ratsche.py:75,86) gruen. AC-5: test_ausgangsstand_ist_gruen_und_liste_vollstaendig (:68) gruen. Mutationsbelege der Vorrunden (adversary-dialog.md Runde 1/2) unveraendert gueltig.
Code reference: tests/test_browser_start_ratsche.py:68
Code reference: tests/helpers/browser_pool.py:129
Code reference: tests/browser_start_ausnahmen.txt:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Einbindungstest faellt bei entfernter Einbindung rot, kein Hauptprozess-Test nutzt Pool-Fixtures, 39 passed, Original wiederhergestellt.

## Geprüfte Dateien

- sha256:fab71a5311dce7af54894c57292045bd4ad24b8109a6350aa4a78147b661f7af  tests/browser_start_ausnahmen.txt
- sha256:7e9146c5a46aab568b962c656d7d777d0a9b7de684ad76b9f8913a52a85220c2  tests/conftest.py
- sha256:2f367525c21de5c9f1c3c5358f57478df1599f8334c71938fa83ede23556dd8c  tests/helpers/browser_pool.py
- sha256:d9df78c5e450ca4a8d31dffeee789b401dd223aba9ada96d0a6ccfd3de1da9d4  tests/test_browser_pool.py
- sha256:f1148d3d5adf04f32c2911c857da91a3f358abcff9f6cd149afeba7d699c8d9d  tests/test_browser_start_ratsche.py

## Prüfbasis

- base: dcf93e2381954e850165d2a273042fa9e8226f94
- blob:b36aacbbbd47eb7650ef001588d877f9fa38b0b6  tests/browser_start_ausnahmen.txt
- blob:efcce4ede6636fd3b7988a01cd30105b9fa6649f  tests/conftest.py
- blob:94359041675e70cf36c0a57a1746b01ccb2ec5a2  tests/helpers/browser_pool.py
- blob:c14745b92f5761ab0044efb45d475b18654b55ac  tests/test_browser_pool.py
- blob:4f60f6a80419310556db9696c717a3e83164f962  tests/test_browser_start_ratsche.py
- fp:c01c594c9e16a53a3f410745efa6e2012009cb72bb3f193b3661de2040cce440  tests/browser_start_ausnahmen.txt
- fp:98dd957d8689505571398e684714cf0c66bbb78a83cc8af338ca70c615addce5  tests/conftest.py
- fp:23ba3a031a005a8416ecec7bf239be41f18492be46c0df2fff23b8e5b13c71db  tests/helpers/browser_pool.py
- fp:936038898652d2e272d136cbcad1e2fe85dd4031d751fc993d368555e866c9b0  tests/test_browser_pool.py
- fp:2bc94d657b91dd7171a6b1b3be3ea3eca587fe0da7bfb50df88ce00790f012cb  tests/test_browser_start_ratsche.py
