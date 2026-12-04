# Adversary Dialog — feat-2799-s7b2e-ausblick
Spec: docs/specs/modules/feat_2799_s7b2e_ausblick.md
Datum: 2026-12-04 05:29

## Checkliste
- [x] **Input:** Trip mit mehreren künftigen Etappen unterschiedlicher höchster Stelle, Ausblick-Spalten Nullgrad- und/oder Schneefallgrenze, zur Laufzeit gepatchtes `AMPEL_LESER`; bzw. Orts-Vergleich mit Ortshöhen.
- [x] **Output:** je Etappe eine Ausblick-Zeile, deren Nullgrad-/Schneefallgrenze-Zelle relativ zur höchsten Stelle dieser Etappe lautet (DE „+300 m über höchster Stelle (2100 m)“, „−300 m …“; Orte „über Ortshöhe“) und nach dieser Etappe getönt ist; in HTML, Klartext, Kompakt und Telegram gleich. Etappe ohne Höhe: absolute neutrale Zelle. Ohne Patch: Ausgabe byte-gleich.
- [x] **Side effects:** keine, keine Datenmigration, keine neuen Alarme.
- [x] **AC-1:** Given ein Trip mit zwei künftigen Etappen mit höchster Stelle 1800 m und 2400 m, in beiden Etappen derselbe Rohwert der Nullgradgrenze 2100 m, und `AMPEL_LESER` zur Laufzeit um die beiden Metriken erweitert / When der Mehrtages-Ausblick als HTML erzeugt wird / Then zeigt die Etappe mit 1800 m „+300 m über höchster Stelle (2100 m)“, die Etappe mit 2400 m „−300 m über höchster Stelle (2100 m)“ in der Form des Katalogs mit U+2212, und die beiden Zellen tragen verschiedene Hintergrundfarben (`cell_bg`)
- [x] **AC-2:** Given dieselbe Konstellation wie AC-1 / When der Ausblick in Klartext, Kompakt und Telegram erzeugt wird, jeweils in DE und EN / Then steht in jedem Kanal je Etappe derselbe relative Text (EN „above highest point“-Form des Katalogs), Kompakt in ASCII-Zelle mit U+2212, Telegram als Zelle ohne Tönung, und die Aussage je Etappe ist in allen vier Kanälen gleich
- [x] **AC-3:** Given eine Etappe mit weniger als 2 Wegpunkten (keine höchste Stelle) bei aktivem `AMPEL_LESER` / When der Ausblick erzeugt wird / Then zeigt die Zelle den absoluten Wert „2100 m“ wie bisher, ohne Tönung und ohne Fehler, und eine zweite Etappe mit Höhe im selben Ausblick bleibt davon unberührt relativ
- [x] **AC-4:** Given ein Orts-Vergleich mit einem Ort der Höhe 1800 m, Ausblick mit Nullgradgrenze, aktives `AMPEL_LESER` / When der Ausblick im Kontext „vergleich“ erzeugt wird / Then zeigt die Zelle dieselbe Zellform mit Kontext Ortshöhe („+300 m über Ortshöhe (2100 m)“), erzeugt vom selben Code `_outlook_row` wie beim Trip
- [x] **AC-5:** Given `trend_zeile` wird von einem Bestandsaufrufer ohne `bezug_m` aufgerufen, auch bei aktivem `AMPEL_LESER` / When die Zeile erzeugt wird / Then bleibt die Zelle neutral und absolut, ohne Fehler
- [x] **AC-6:** Given `AMPEL_LESER` ohne Nullgradgrenze und Schneefallgrenze (Stand bis S7b2f) / When Trip-Ausblick (zwei Etappen, 1800 m und 2400 m) und Orte-Ausblick in allen vier Kanälen erzeugt werden / Then ist die Ausgabe byte-gleich zum Stand vor S7b2e, ohne Tönung und mit absolutem Text, und alle bestehenden Goldens bleiben unverändert grün
- [x] **AC-7:** Given der Stellenschlüssel `"ausblick"` in `AMPEL_BESTANDSAUSNAHMEN` / When die Ratschen der Ampel-Stellen laufen / Then kennen alle drei Ratschen die Stelle `"ausblick"` ohne Ausnahmemetrik, und `faerbt_an("ausblick", "freezing_level")` ist bis zur Aktivierung falsch und nach dem Laufzeit-Patch wahr

## Dialog

### Runde 1
**Adversary:**
Testlauf (Named Files, Ausgaben in docs/artifacts/feat-2799-s7b2e-ausblick/adversary-tests-tdd.txt und adversary-golden.txt): 7 tdd-Dateien 241 passed, 10 Golden-Dateien 85 passed, 0 failed.

Confirmation AC-1:
  Code reference: src/output/renderers/email/outlook.py:886
  Code reference: src/output/renderers/email/outlook.py:890
  Code reference: src/services/trip_report_scheduler.py:458
  Code reference: src/services/trip_report_scheduler.py:3199
  Evidence: Ueberschreiben von text/html/ascii mit fmt_bezug_wert(raw, round(bezug_m)) hinter Gate; Bezug je Etappe aus bezug_fuer(_compute_stage_stats(stage)), Ampel mit Bezug in trend_zeile. Test ueber echten _build_stage_trend + echten Formatter, Text und cell_bg je Zeile exakt.
  Status: CONFIRMED
Confirmation AC-2:
  Code reference: src/output/renderers/email/outlook.py:886
  Code reference: src/output/renderers/email/outlook.py:894
  Evidence: eine Zellbildung speist cells (Telegram/Klartext), cells_html, cells_ascii (Kompakt); Mutationen M10/M11 (ascii bzw. text nicht ueberschrieben) rot.
  Status: CONFIRMED
Confirmation AC-3:
  Code reference: src/output/renderers/email/outlook.py:888-889
  Code reference: src/services/trip_report_scheduler.py:3199
  Evidence: Mutation 5 und 13 rot; Etappe mit 1 Wegpunkt bleibt "2100 m" neutral (_compute_stage_stats -> {}). Teil "Schneefallgrenze 0 zeigt weiterhin –" siehe F001 (behoben; Spec-Wortlaut sollte "0 m" sagen).
  Status: CONFIRMED
Confirmation AC-4:
  Code reference: src/output/renderers/email/outlook.py:892
  Evidence: Kontext etappe/ort; Mutation 3 und 12 rot.
  Status: CONFIRMED
Confirmation AC-5:
  Code reference: src/services/trip_report_scheduler.py:423
  Code reference: src/services/trip_report_scheduler.py:458
  Evidence: Default bezug_m=None; ohne bezug_m kein "bezug_m" in ampel -> absolut, neutral; Test mit Gegenprobe gruen.
  Status: CONFIRMED
Confirmation AC-6:
  Code reference: src/app/ampel.py:376
  Code reference: src/output/renderers/email/outlook.py:887
  Evidence: faerbt_an("ausblick", ..) als Gate; Mutation 1 (Gate -> True) rot im Byte-gleich-Test; Goldens unveraendert gruen.
  Status: CONFIRMED
Confirmation AC-7:
  Code reference: src/app/ampel.py:376
  Evidence: Mutation 14 (Stelle entfernt) rot; faerbt_an ohne/mit Patch geprueft.
  Status: CONFIRMED

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/output/renderers/email/outlook.py:464 (_metric_column_bg, Fix) in Verbindung mit src/output/renderers/email/outlook.py:886-889 (Beschreibung des Befunds vor dem Fix)
  Description: Bei aktivem Gate und Schneefallgrenze 0 bleibt der Text "0 m" (Wächter NULL_KEIN_WERT, korrekt), die Zelle wird aber ueber _metric_column_bg nach dem Rohwert 0 gefaerbt. Probe (Etappe 1800 m, Rohwert 0): cells=['0 m'], cell_bg='background:#f7d3e2;' (rot). Die Hauptpfad-Regel (metric_format.messwerte, S7b2b Entscheid 4) behandelt <= 0 als "kein Wert", also neutral.
  Spec requirement: Punkt 5 / AC-3 -- Schneefallgrenze 0 ist "kein Wert"; keine Aussage ohne Wert
  Conflict: Text sagt "kein Wert", Farbe sagt "rot": Text und Farbe widersprechen sich fuer denselben Rohwert; AC-3-Text ("zeigt weiterhin –") stimmt nicht mit der Realitaet ("0 m"); der Test test_ausblick_schneefallgrenze_null_bleibt_strich prueft cell_bg nur fuer den None-Fall, nicht fuer 0.
  Remediation: _metric_column_bg: bei metric_id in NULL_KEIN_WERT und raw <= 0 -> "" (vor Aktivierung wirkungslos, byte-gleich); Test um cell_bg=="" fuer 0 ergaenzen; Spec-Wortlaut Punkt 5/AC-3 auf "bleibt absolut ('0 m')" korrigieren. Alternativ als Pflichtpunkt in S7b2f festschreiben (dann Gate dort vor Aktivierung).

Finding:
  ID: F002
  Severity: LOW
  Category: anti_pattern
  Code reference: src/output/renderers/email/outlook.py:894
  Description: Mutation 4 (html.escape weglassen: "html": _rel) wird von keinem Test gefangen. Der Katalogtext enthaelt keine HTML-Sonderzeichen, die Mutation ist praktisch (heute) aequivalent.
  Spec requirement: Test Plan Mutation (4) "HTML-Escape weglassen, AC-1 rot"
  Conflict: Die Spec erwartet rot; es bleibt gruen.
  Remediation: Test mit Katalogtext/Sprache, der <,>,& enthaelt, oder Unit-Test auf die Zelle mit eingeschobenem Sonderzeichen; sonst Spec-Erwartung streichen (aequivalente Mutation).

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/email/outlook.py:891 (round(ampel["bezug_m"]))
  Description: Mutation 6 (Rundung des Bezugs weglassen) bleibt gruen: alle Fixtures haben ganzzahlige Hoehen; fmt_bezug_wert rundet rel selbst. Aenderung nur bei nicht ganzzahligem Bezug und Rohwert (z. B. 2100,4 / 1800,6: 299 statt 300). Waypoint.elevation_m ist int, Ort-elevation_m kann float sein.
  Spec requirement: Test Plan Mutation (6) "Rundung des Bezugs weglassen, AC-1 rot"
  Conflict: Erwartet rot, bleibt gruen.
  Remediation: Test Ort mit elevation_m=1800.6 und Rohwert 2100.4 ("+300"), oder Erwartung in Spec streichen.

Mutationsergebnisse Runde 1 (je String-Ersetzung, Sicherung im Scratchpad, danach diff identisch): M1 Gate-Entfernen gefangen (byte-gleich-Test); M2 bezug_fuer(stage) gefangen (AC-3 ohne-Hoehe); M3 Kontext vertauscht gefangen (AC-1/AC-4); M4 Escape weglassen NICHT gefangen (F002); M5 raw-None-Waechter entfernt gefangen (Schneefall-Test); M6 Rundung NICHT gefangen (F003); M7 Bezug der ersten Etappe fuer alle gefangen (AC-1); M8 NULL_KEIN_WERT-Zusatzwaechter entfernt gefangen (test_..._null_bleibt_strich).
**Implementierer:**

### Runde 2
**Adversary:**
Zusatzproben am Wirkort: M9 ampel_mit_bezug in trend_zeile entfernt gefangen; M10 cells_ascii nicht ueberschrieben gefangen; M11 cells (Text/Telegram) nicht ueberschrieben gefangen; M12 Kontext fest "etappe" gefangen; M13 `"bezug_m" in ampel` entfernt gefangen (AC-3/AC-5); M14 Stelle "ausblick" entfernt gefangen; M15 `raw <= 0` -> `raw < 0` gefangen. Alle Dateien nach jeder Mutation per diff gegen Sicherung identisch.
Wirkort: einziger Erzeuger des Mehrtages-Ausblicks ist trend_zeile (src/services/trip_report_scheduler.py:3194, einziger Aufrufer); die Tests laufen ueber den echten _build_stage_trend und echten Formatter, nicht nur ueber die Funktion in outlook.py. Orte: compare_html._outlook_row-Aufrufer unveraendert (Bezug aus S7b2d); placements_view_service ohne Bezug bleibt absolut (gewollt).
Weitere Probe: Einfach-Modus kollidiert nicht (STELLEN_FORMEN kennt weder freezing_level noch snowfall_limit). Bezug 0 (Meereshoehe) gueltig ("bezug_m" in ampel). _compute_stage_stats(stage) wird jetzt immer aufgerufen (auch inaktiv); max(elevation_m) kann nur bei elevation_m=None werfen, Waypoint.elevation_m ist int und der Hauptpfad ruft dieselbe Funktion (kein neues Risiko).
Bewertung der Abweichung Punkt 5: der Zusatzwaechter ist im Sinn der Spec (keine relative Form ohne Wert; dieselbe Regel wie messwerte); die Spec-Aussage "bleibt –" ist faktisch falsch (heute "0 m") und gehoert korrigiert. Der Tint-Widerspruch (F001) ist KEIN Defekt der heutigen Ausgabe (inaktiv, byte-gleich), aber ein Defekt dieser Scheibe: sie fuehrt das Gate "ausblick" und die Zellbildung ein, der Text-Waechter steht hier, der gleiche Waechter fuer die Farbe fehlt -- ein Einzeiler in _metric_column_bg, der inaktiv wirkungslos ist. Empfehlung: in S7b2e nachziehen; mindestens harter Pflichtpunkt in S7b2f.
**Implementierer:**

### Runde 3 (Nachpruefung nach Fix)
**Adversary:**
Fix F001 (Nachpruefung):
  Code reference: src/output/renderers/email/outlook.py:464
  Code reference: src/output/renderers/email/outlook.py:886
  Code reference: src/services/trip_report_scheduler.py:3199
  Code reference: src/app/ampel.py:376
  Beschreibung: `_metric_column_bg`: NULL_KEIN_WERT und raw <= 0 -> "". Bezug im Ausblick aus bezug_fuer(_compute_stage_stats(stage)), Stelle "ausblick" in AMPEL_BESTANDSAUSNAHMEN.
Testlauf Run 3 (`adversary-run3-tests.txt`, 7 tdd + 10 Golden-Dateien einzeln benannt, ohne -q): 328 passed, 0 failed.
Mutationen: M16 (Waechter in _metric_column_bg entfernt) gefangen (test_ausblick_schneefallgrenze_null_ungetoent_bei_aktivem_gate); M8 (Zusatzwaechter in _outlook_row entfernt) gefangen (test_ausblick_schneefallgrenze_null_bleibt_strich); M6 (Rundung des Bezugs weggelassen) jetzt gefangen (test_ausblick_orte_bezug_gerundet_nicht_ganzzahlige_ortshoehe). Alle drei: Datei diff-identisch zur Sicherung zurueck.
F001: BEHOBEN. F003: BEHOBEN (Test faengt M6). F002: als aequivalente Mutation akzeptiert (Tech-Lead-Entscheid; Katalogtext ohne HTML-Sonderzeichen). Offene Spec-Textkorrektur (Punkt 5/AC-3 "–" vs. "0 m") bleibt Hinweis, kein Code-Defekt.
**Implementierer:**

## Herkunft der Vorbedingungen

Testdaten: echte Fixtures in tests/tdd/test_2799_s7b2e_ausblick.py (Wegpunkthoehen 1800/2400 m von Hand, Rohwerte 2100/1500 m von Hand, Vorher-Stand tests/fixtures/s7b2e_ausblick_vorher.json aus dem Stand vor S7b2e). Erwartete Texte stehen von Hand im Test, nicht aus dem Pruefling abgeleitet.

## Verdict

VERDICT: VERIFIED -- 7/7 ACs bestaetigt, 328 passed, F001/F003 behoben, F002 aequivalent akzeptiert, Mutationen M1-M3, M5-M16 gefangen (M4 aequivalent).

## Geprüfte Dateien

- sha256:c1cc16b532fabc71111bf5bac417bec9a1875ed714079968c0e41c8448cb6cb3  src/output/renderers/email/outlook.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:d9d533ce50862feb01a71dcf746f9c92dd4ac597  src/output/renderers/email/outlook.py
- fp:6e036a4acb87bf67aa49a1f2fd9bf2545a6d6f61da5f98ffa9b15abebcb32459  src/output/renderers/email/outlook.py

## Geprüfte Dateien

- sha256:c1cc16b532fabc71111bf5bac417bec9a1875ed714079968c0e41c8448cb6cb3  src/output/renderers/email/outlook.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:d9d533ce50862feb01a71dcf746f9c92dd4ac597  src/output/renderers/email/outlook.py
- fp:6e036a4acb87bf67aa49a1f2fd9bf2545a6d6f61da5f98ffa9b15abebcb32459  src/output/renderers/email/outlook.py

## Geprüfte Dateien

- sha256:44ae74242d1f4ec09fbbecf3c35bb49411a9fd6779622c457635e67a12717eb7  src/app/ampel.py
- sha256:c1cc16b532fabc71111bf5bac417bec9a1875ed714079968c0e41c8448cb6cb3  src/output/renderers/email/outlook.py
- sha256:112ee6b1ededc79fe02501d6aedffcdb7b9f02f4b9e9ac93673a848aab136b14  src/services/trip_report_scheduler.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:1d4e14da882a1b9b822ec22f79887ed7cc89f421  src/app/ampel.py
- blob:d9d533ce50862feb01a71dcf746f9c92dd4ac597  src/output/renderers/email/outlook.py
- blob:4506e4a5addbdc00add5ef0a6ab28ec3ae945471  src/services/trip_report_scheduler.py
- fp:90de264656d9cf99502092c2ea8498578f146c30d7fe0f315c4004212d47ca7f  src/app/ampel.py
- fp:6e036a4acb87bf67aa49a1f2fd9bf2545a6d6f61da5f98ffa9b15abebcb32459  src/output/renderers/email/outlook.py
- fp:78d92e69f07e2a99ec9cf8eea8386c0716817553d9224ab8abbed3012552cbdc  src/services/trip_report_scheduler.py
