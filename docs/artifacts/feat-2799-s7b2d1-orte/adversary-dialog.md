# Adversary Dialog — feat-2799-s7b2d1-orte
Spec: docs/specs/modules/feat_2799_s7b2d1_orte.md
Datum: 2026-12-03 20:09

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
**Adversary:** Fix-Loop-Diff geprueft: alle 5 Aufrufstellen von `_bezug_aktiv(metric_id, ampel=...)` und `_bezug_zelle(loc_result, metric_id, lang, ampel=...)` lesen sich korrekt (Reihenfolge metric_id/lang nicht vertauscht, richtige Ampel: `ampel_ort` in Klartext und Kompakt, `ampel` in Telegram/Plain). Test-Lauf: 120 passed (tests/tdd/test_2799_s7b2d1_orte.py, tests/tdd/test_profil_ampel_kette.py, tests/golden/test_orte_kompakt_golden.py), 0 failed. Mutationen (je per String-Ersetzung, md5 danach identisch):
- Telegram Stufe Index [1] -> [0]: rot
- plain lang -> 'de': rot (EN-Telegram-Test)
- Klartext lang -> 'de': rot
- Kompakt lang -> 'de': rot
- Kompakt bezug aus / Klartext bezug aus / plain bezug aus: je rot
- Kompakt ampel -> None: rot
- SMS `snowfall_limit_hourly` tiefst=True -> False: rot (test_sms_sl_tiefstwert_je_stunde_bei_mehreren_messpunkten)
- Telegram-Stufenaufruf lang -> 'de': GRUEN, aber aequivalent (Stufe ist sprachunabhaengig, kein Finding).
**Implementierer:** keine Rueckmeldung noetig.

### Runde 2
**Adversary:** Code Reference: src/output/renderers/comparison.py:719 (`_bezug_zelle` keyword-only ampel), src/output/renderers/comparison.py:294 (Klartext), src/output/renderers/comparison.py:963 (Telegram-Stufe aus demselben Treffer, AC-10), src/output/renderers/email/compact_compare.py:117 (Kompakt, AC-3/AC-4/AC-6), src/output/renderers/orte_sms.py:159 (SMS-Tiefstwert, AC-5/AC-9). Alle ACs gelten weiterhin: die zugehoerigen Tests laufen gruen, relevante Mutationen werden rot. Projektregel Ampel-keyword-only (test_profil_ampel_kette) gruen.
**Implementierer:** keine Rueckmeldung noetig.

## Herkunft der Vorbedingungen

Die Vorbedingungen stammen aus der Spec (docs/specs/modules/feat_2799_s7b2d1_orte.md) und den Testfixtures in tests/tdd/test_2799_s7b2d1_orte.py (Ortshoehe, Stundenwerte, gepatchtes AMPEL_LESER); keine Vorbedingung stammt aus Produktivdaten.

## Verdict

## Confirmations

Confirmation:
  AC: Input
  Code reference: src/output/renderers/comparison.py:294
  Evidence: ampel_ort je Ort mit bezug_m, Fixtures im Test
  Status: CONFIRMED

Confirmation:
  AC: Output
  Code reference: src/output/renderers/email/compact_compare.py:117
  Evidence: relativer Text in Klartext/Telegram/Kompakt
  Status: CONFIRMED

Confirmation:
  AC: Side effects
  Code reference: src/output/renderers/comparison.py:719
  Evidence: reine Funktionen, keine Schreibzugriffe
  Status: CONFIRMED

Confirmation:
  AC: AC-1
  Code reference: src/output/renderers/comparison.py:294
  Evidence: Klartext DE/EN, Mutation lang->'de' rot
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/output/renderers/comparison.py:963
  Evidence: Telegram Text+Stufe, Mutation Index rot
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/output/renderers/email/compact_compare.py:118
  Evidence: ASCII-Faltung, Mutation rot
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/output/renderers/email/compact_compare.py:117
  Evidence: Budgettests gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/output/renderers/orte_sms.py:159
  Evidence: Tiefstwert-Mutation rot
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/output/renderers/comparison.py:719
  Evidence: Hinweis ohne Hoehe, Tests gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/output/renderers/comparison.py:768
  Evidence: je Ort eigene Aussage, Tests gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-8
  Code reference: src/output/renderers/comparison.py:294
  Evidence: ohne Patch byte-gleich, Goldens gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-9
  Code reference: src/output/renderers/comparison.py:719
  Evidence: Aggregat-Rueckfall, Tests gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-10
  Code reference: src/output/renderers/comparison.py:963
  Evidence: Stufe aus demselben Treffer, Paritaetstest gruen
  Status: CONFIRMED

Tests: 120 passed, 0 failed

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:377f772ddd10126f7125d4f432c49dfeaccce4ac9052e7b048bead3c758102c9  src/output/renderers/comparison.py
- sha256:c1d84a5bb2d1931a5e6d17505eaea084bac7c6186f194d3f94d20cb95f1bfcdf  src/output/renderers/email/compact_compare.py
- sha256:da8266da0a302fab93655220791dbd468c079e4ee64a43fc66806901e5377e09  src/output/renderers/orte_sms.py

## Prüfbasis

- base: 22da4d0953496f3481ffb55c988a371b59507ef4
- blob:4e3afd920ad44d858682311453570c63827ad608  src/output/renderers/comparison.py
- blob:0a2f38b8b81e327d4f9177fa940a5ed6caea32d0  src/output/renderers/email/compact_compare.py
- blob:c06d5ca15ab8d5b6a83f3485b106de8720582212  src/output/renderers/orte_sms.py
- fp:9a810fb239db7039e1521c5908693a17eb3d86335df448798ffcec900a987b9a  src/output/renderers/comparison.py
- fp:eb6084fffc34f53290a8e61f906fdb77470ba5120230390f4d33ad2de056b522  src/output/renderers/email/compact_compare.py
- fp:d04e7ac5466b5f57bd851adc3d80d0ba00623e80eac8ff7631e56e983ffadcb9  src/output/renderers/orte_sms.py

## Geprüfte Dateien

- sha256:377f772ddd10126f7125d4f432c49dfeaccce4ac9052e7b048bead3c758102c9  src/output/renderers/comparison.py
- sha256:c1d84a5bb2d1931a5e6d17505eaea084bac7c6186f194d3f94d20cb95f1bfcdf  src/output/renderers/email/compact_compare.py
- sha256:da8266da0a302fab93655220791dbd468c079e4ee64a43fc66806901e5377e09  src/output/renderers/orte_sms.py

## Prüfbasis

- base: 22da4d0953496f3481ffb55c988a371b59507ef4
- blob:4e3afd920ad44d858682311453570c63827ad608  src/output/renderers/comparison.py
- blob:0a2f38b8b81e327d4f9177fa940a5ed6caea32d0  src/output/renderers/email/compact_compare.py
- blob:c06d5ca15ab8d5b6a83f3485b106de8720582212  src/output/renderers/orte_sms.py
- fp:9a810fb239db7039e1521c5908693a17eb3d86335df448798ffcec900a987b9a  src/output/renderers/comparison.py
- fp:eb6084fffc34f53290a8e61f906fdb77470ba5120230390f4d33ad2de056b522  src/output/renderers/email/compact_compare.py
- fp:d04e7ac5466b5f57bd851adc3d80d0ba00623e80eac8ff7631e56e983ffadcb9  src/output/renderers/orte_sms.py
