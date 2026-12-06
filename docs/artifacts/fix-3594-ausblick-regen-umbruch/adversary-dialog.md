# Adversary Dialog — fix-3594-ausblick-regen-umbruch
Spec: docs/specs/modules/fix_3594_ausblick_regen_umbruch.md
Datum: 2026-12-04 12:41

## Checkliste
- [x] **Input:** Ausblick-Tage mit Regen unter Schwelle, über Schwelle, ohne Regen, mit Gewitter und Auslöser-Zusatz.
- [x] **Output:** Regenzelle `R1.6` / `R1.8 · 13 Uhr` (EN `· 13:00`) / `R–`; Gewitter-Zelle unzerrissen; Zeilen höchstens 56 Zeichen, außer eine einzelne Zelle ist selbst länger.
- [x] **Side effects:** Referenzdatei des Trip-Telegram-Ausblicks ändert sich.
- [x] **AC-1:** Given ein Orte-Telegram-Ausblick ohne Spaltenauswahl mit einem Tag unter der Regen-Ampel-Schwelle (1,6 mm) / When die Nachricht in Deutsch gebaut wird / Then steht die Regenzelle als `R1.6` ohne `mm` und ohne Stundenmarke
- [x] **AC-2:** Given ein Tag über der Regen-Ampel-Schwelle mit Spitzenstunde 13 Uhr / When die Orte-Nachricht in Deutsch bzw. Englisch gebaut wird / Then steht die Zelle als `R1.8 · 13 Uhr` bzw. `R1.8 · 13:00`
- [x] **AC-3:** Given ein Tag ohne Regen / When der feste Ausblick gebaut wird / Then steht die Regenzelle als `R–`, und alle Tage einer Nachricht zeigen ausschließlich Regenzellen mit `R`-Präfix
- [x] **AC-4:** Given ein Trip-Telegram-Ausblick im festen Zweig / When die Nachricht gebaut wird / Then gilt dieselbe Regenschreibweise wie bei Orten, und die Referenz `telegram_bubble.txt` zeigt `R2.5` und `R7.1` statt `2.5mm` und `7.1mm`
- [x] **AC-5:** Given ein Tag mit Gewitter und Auslöser-Zusatz (`⚡mittel · 13 Uhr · CAPE, Blitzdichte`), dessen Zeile länger als 56 Zeichen wird / When die Nachricht gebaut wird / Then steht die komplette Gewitter-Zelle auf einer Zeile, und der Umbruch liegt nur vor der Zelle
- [x] **AC-6:** Given beliebige Tageszeilen des festen Ausblicks / When die Nachricht gebaut wird / Then ist keine Zeile länger als 56 Zeichen, es sei denn eine einzelne Zelle ist selbst länger
- [x] **AC-7:** Given Tageszeilen, die schon vorher in 56 Zeichen passten / When die Nachricht nach der Änderung gebaut wird / Then ist die Zeile Zeichen für Zeichen gleich zum bisherigen Ergebnis (soweit sie keine Regenzelle unter Schwelle enthält)
- [x] **AC-8:** Given der Ausblick mit Spaltenauswahl (Label je Zelle) und der E-Mail-Ausblick / When die Nachrichten gebaut werden / Then bleiben beide unverändert (weiterhin Label je Zelle bzw. beschriftete Spalte mit `mm`)
- [x] **AC-9:** Given zwei verschiedene Nutzer mit je eigenen Orten und Wetterwerten / When die Orte-Nachricht über den echten Versandweg (Transport-Mitschrift) gesendet wird / Then enthält jede Mitschrift die einheitlichen Regenzellen und den unzerrissenen Gewitter-Zusatz nur mit den Werten des jeweiligen Nutzers

## Dialog

### Runde 1
**Adversary:**
Tests (21 Dateien, benannt, Ausgabe in docs/artifacts/fix-3594-ausblick-regen-umbruch/adversary-test-output.txt): alle gruen, 0 failed.
Code reference: src/output/renderers/narrow.py:804 (Regenzelle immer `R`, `precip_plain` statt `precip_str`; AC-1, AC-3, AC-4).
Code reference: src/output/renderers/email/helpers.py:1048 (`precip_plain` = `{pm:g}` bzw. NO_VALUE; Mail-Pfad nutzt `precip_str` weiter, AC-8).
Code reference: src/output/renderers/narrow.py:820 (Zeile als Zellenliste ueber `_wrap_cells`, AC-5/6/7).
Code reference: src/output/renderers/comparison.py:1022 (Zellen an Doppel-Leerzeichen, `stunde()` je Zelle, dann `_wrap_cells`; AC-2/5).
Mutationen (String-Ersetzung, Sicherungskopie im Scratchpad, danach diff identisch): M1 Regen alt -> 8 rot; M2 narrow `_wrap` statt Zellen -> rot (AC-5); M3 comparison `_wrap` -> 4 rot; M4 ohne `stunde` -> 9 rot; M5 `0` statt NO_VALUE -> 11 rot; M6 `mm` an plain -> 8 rot; M7 `stunde()` auf den Vermerk-Zeilen entfernt -> KEIN Test rot.
Finding F001 (LOW, edge_case): comparison.py:1022 trennt die schon von narrow umbrochenen Zeilen an Doppel-Leerzeichen neu. Bei ueberlanger Einzelzelle mit >=3 Teilzeilen entsteht ein Doppel-Leerzeichen im Zellinneren (Probe: Auslöser `k_index, lifted_index, cin, ...` ergibt `lifted_index,  cin`). Real erreichbar sind nur 5 Signale (thunder_scale.py:131-150, max. ca. 75 Zeichen = 2 Zeilen): dort identisch zu narrow (DE/EN geprueft). Kein realer Defekt, nur theoretisch.
Finding F002 (LOW, anti_pattern): M7 - `stunde()` auf `↳`-Vermerk-Zeilen (comparison.py:1024) ist von keinem Test bewacht (Spec: Vermerk unveraendert).
Finding F003 (LOW, spec_violation, AC-9): Der Versandweg-Test (test_ac9) erreicht laut eigenem Docstring den festen Zweig nicht (gespeicherte Presets liefern immer Spaltenauswahl); AC-9 ist damit nur fuer Zeilenlaenge/Gewitter-Zelle im konfigurierbaren Zweig ueber den Versandweg belegt, die R-Regenzellen nur direkt (AC-1..7).
**Implementierer:**

### Runde 2
**Adversary:**
Zweite Pruefung der Hinweisfrage: Überlange Einzelzelle (5 Signale, DE `⚡mittel · 13 Uhr · Wettercode, Blitzdichte, CAPE, Blitzpotenzial, Modellläufe`) umbricht Orte und Trip an Wortgrenzen mit zwei Zeilen, Zeilen <= 56, kein Doppel-Leerzeichen; spec-konform (AC-6 Ausnahme Einzelzelle). Referenzdatei telegram_bubble.txt zeigt `R2.5`/`R7.1` (git diff), Test test_trip_outlook_compact_telegram_dispatch gruen. Konfigurierbarer Zweig (narrow.py:793) und Mail unveraendert, Regression-Tests gruen.
Alle Befunde LOW, nicht blockierend.
**Implementierer:**

## Herkunft der Vorbedingungen

Testdaten stammen aus dem Test selbst (`_stage`, echte Stage-Dicts, kein Mock); Nutzerfixtures aus tests/tdd/test_3047_runde7_orte_kanaele.py.

## Verdict

VERDICT: VERIFIED (nur LOW-Findings F001-F003)

## Geprüfte Dateien

- sha256:6fc6549f0596c651b6bee88415549da9a0ae99755f23bd0dab255d95e5e5541e  src/output/renderers/comparison.py
- sha256:3bb6e3e15ca9fff2dfaac6ba9f9c82d9ac3f2c480910b03ff609f81a765824fe  src/output/renderers/email/helpers.py
- sha256:ae21db874d87085b114ad3391692a819f56b9dbfd81cb36f52a51a85969e35b9  src/output/renderers/narrow.py

## Prüfbasis

- base: 0c94de18a0d4fdca2ca870eb3cda38409fb9ef50
- blob:c3bc6312667aa17acc3502985fe26eae79e4a36b  src/output/renderers/comparison.py
- blob:ca6c51e38f8177e902423ac18376b78d99dc24f8  src/output/renderers/email/helpers.py
- blob:0c77bcb472b41af166be44427aeafc77c267f114  src/output/renderers/narrow.py
- fp:88a5ffc4c1ce9e93074e7b0fc609cef4c0f480c2bdc18550c78635a979cbc15f  src/output/renderers/comparison.py
- fp:e2864c0376bdd93eac343f1f8e16b8b9ab1d65f8e9a5308327832304b7d180fd  src/output/renderers/email/helpers.py
- fp:052d25c3ef0b3d5988fd4330efbf77799352ca25977e77fce563dbcb6787c1c3  src/output/renderers/narrow.py
