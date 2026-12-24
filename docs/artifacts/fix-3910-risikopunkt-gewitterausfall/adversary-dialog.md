# Adversary Dialog — fix-3910-risikopunkt-gewitterausfall
Spec: docs/specs/fast/fix-3910-risikopunkt-gewitterausfall.md
Datum: 2026-12-18 20:02

## Checkliste
- [x] **AC-1:** Given die Gewitterquelle ist für den ganzen Tag ausgefallen (jede Stunde trägt `thunder_gap`) und das übrige Wetter ist ruhig / When die Trip-Mail als HTML erzeugt wird / Then zeigt der Risiko-Punkt jeder Stunde mit `?` die Farbe `#5c5a52` und keine Stunde der Stundentabelle einen grünen Risiko-Punkt.
- [x] **AC-2:** Given die Gewitterquelle ist ausgefallen und eine Stunde hat Böen über der roten Schwelle / When die Trip-Mail als HTML erzeugt wird / Then behält diese Stunde ihren roten Risiko-Punkt, nur die ruhigen Stunden werden grau.
- [x] **AC-3:** Given ein Teilausfall (#3909), bei dem nur einzelne Stunden `thunder_gap` tragen und das Wetter ruhig ist / When die Trip-Mail als HTML erzeugt wird / Then sind genau diese Stunden grau und alle Stunden mit echtem Gewitterwert behalten ihren bisherigen Punkt.
- [x] **AC-4:** Given kein Ausfall, aber Gewitter ist abgewählt oder kein Wert vorhanden (Ort außerhalb des Gitters, Stunde hinter der Modellreichweite, also ohne `thunder_gap`) / When die Trip-Mail als HTML erzeugt wird / Then sind die Risiko-Punkte ruhiger Stunden grün wie bisher.
- [x] **AC-5:** Given derselbe Ausfall wie in AC-1 / When Text-Mail, Kompakt-Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then sind sie unverändert gegenüber dem Stand vor dem Fix (die Etappen-Bewertung bleibt dieselbe).

## Dialog

### Runde 1
**Adversary:** Tests: 19 passed (test_risikopunkt_gewitterausfall_3910.py), plus 28 passed (test_thunder_risk_dot_and_tint.py, test_issue_898_901_mail_layout.py). Mutationen je per String-Ersetzung mit externer Sicherung, danach per cmp identisch wiederhergestellt:
M1 `_risk == "ok"` entfernt -> rot (AC-2). M2 `_thunder_gap` durch True -> rot (Kontrolle/AC-4). M3 dito -> rot. M4 Ring weg -> rot (AC-1). M5 Ringdeckung 0.18->0.5 -> rot. M6 Ring nicht durchgereicht -> rot. M7 Zweig deaktiviert -> rot (AC-1).
M8 `_risk in ("ok","yellow")` (Gelb+Luecke wuerde grau) -> **KEIN Test rot**.
Code reference: src/output/renderers/email/html.py:618
Finding F001: Severity LOW, Category edge_case. Spec "Gelb/Orange/Rot bleiben unveraendert" ist nur fuer Rot (AC-2, Sturm) geprueft; Gelb/Orange mit `_thunder_gap` nicht. Remediation: Test mit Boeen im Gelb-/Orange-Bereich und Ausfall, Punkt bleibt gelb/orange.
Weitere Pfade: alle HTML-Tabellen (Etappe, Nacht, Ausblick, Folgetage; html.py:676, 992, 1046, 1099) laufen durch `_render_html_table`; kein zweiter Risiko-Punkt-Pfad. `_risk_dot` hat nur einen Aufrufer (html.py:623). Orte-Mail hat keine Risiko-Spalte (Out of scope). Tagesaggregat-Zeilen setzen `_thunder_gap` per any() (trip_report.py:739): Zeile grau, sobald eine Stunde Luecke hat und der Rest ok ist; konsistent mit Spec, nicht explizit getestet.
**Implementierer:** (nicht beteiligt)

### Runde 2
**Adversary:** Wirkungsort geprueft: Test geht ueber echte Renderer `trip_formate` und liest die Punktfarbe aus dem fertigen HTML (letzte Zelle je Zeile), nicht am Helfer. AC-5: Golden-Fixture vorher.json (Stand vor Fix) fuer 6 Kanaele x 2 Faelle, gleicher Ausfall wie AC-1; Diff beruehrt nur html.py, andere Kanaele koennen nicht abweichen. Testdaten/Pruefling stimmen ueberein (Etappenstunden 07-13 Ortszeit, Assertion auf Vollstaendigkeit). Kein monkeypatch. Keine weiteren Findings.
**Implementierer:** (nicht beteiligt)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED (mit F001 LOW, Testluecke Gelb/Orange)

## Nachtrag Orchestrator: F001 behoben

Testlücke Gelb/Orange geschlossen: `test_ac2_gelb_und_orange_bleiben_bei_ausfall[yellow|orange]` (Böen in Bandmitte aus `schwellen_aus_ampel`). Mutationen `_risk in ("ok","yellow")` und `_risk in ("ok","watch")` werden jetzt je rot; html.py danach per `cmp` identisch. Gezielter Lauf: 21 passed.
Code reference: src/output/renderers/email/html.py:618

## Geprüfte Dateien

- sha256:6e71b8e7cf29ffa32c3ffda6d934673db41e265d99d963e807bff654fbb12a00  src/output/renderers/email/html.py

## Prüfbasis

- base: 8a6b32f613035f07f6b5254363ec07f5720541f1
- blob:cfd131369604637607d93cac1835415b16c10fb0  src/output/renderers/email/html.py
- fp:a22f14769767b8b69ab707635a1e73b18697d4b01975baf0c89c99d06fa941f4  src/output/renderers/email/html.py
