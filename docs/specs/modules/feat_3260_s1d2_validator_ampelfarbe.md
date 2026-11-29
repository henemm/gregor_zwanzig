---
entity_id: feat_3260_s1d2_validator_ampelfarbe
type: feature
created: 2026-11-28
updated: 2026-11-28
status: approved
version: "1.0"
tags: [issue-3260, adr-0106, adr-0127, mail-validatoren, ampelfarbe, schritt-1]
workflow: feat-3260-s1d2-validator-ampelfarbe
---

# Schritt 1, Scheibe D2: Mail-Validator prüft die Ampelfarbe im Orts-Vergleich

## Approval

- [x] Approved
- PO-Freigabe 2026-11-21, Issue #3260 (Auftrag „Alles, ohne Rückfrage“; E1–E5, T1–T9, Pflicht-Nachtrag P1–P3). Diese Scheiben-Spec übernimmt und verfeinert den Farb-Teil der Epic-AC-1.4, den die Vorgänger-Scheibe D1 (`feat_3260_s1d_validator_eine_form`) ausdrücklich ausgenommen hat.

## Purpose

Der Orte-Validator (`email_spec_validator.py`) prüft heute die Ampelfarbe nur dort, wo die Zelle zusätzlich eine Zahl trägt. Ein reiner Ampelpunkt (Einfach) wird in der Orte-Übersicht still übersprungen, im Orte-Stundenverlauf (HTML) wird die Farbe gar nicht geprüft. Eine Mail mit falscher Punktfarbe besteht deshalb. Nach dieser Scheibe vergleicht der Validator die Stufenfarbe jedes Ampelpunkts in Orte-Übersicht und Orte-Stundenverlauf mit der Stufe, die die Abo-Ampel (ADR-0106) für den Messwert verlangt. Der Messwert kommt aus der Zahl der Zelle oder aus einer übergebenen Rohwert-Datei (`--ampel-werte`). Ein Ampelpunkt ohne Vergleichswert ist ein Befund, nie ein stilles Bestehen. Der Staging-Lauf setzt für Orts-Vergleiche die Roh-Form, damit prüfbare Zahlen in der Mail stehen.

## Source

- `.claude/hooks/_soll_aus_konfiguration.py`: `ampel_grenzen` (:902), `ampel_stufe` (:920), `ampel_erlaubt` (:933), `ampel_farbe` (:1177), `ampel_abweichung` (:1238), `zellform` (:187), `_ORTE_AMPEL` (:1014), `orte_soll` (:1058).
- `.claude/hooks/email_spec_validator.py`: `_soll_ampel_orte` (:1613-1629), `_soll_darstellung_stunden`, CLI ab :2040 (`--windrichtung` als Vorbild).
- `.claude/hooks/briefing_mail_validator.py`: `_soll_ampel` (:1228-1278), `ampel_werte_parsen` (:1202), `_AMPEL_SPALTEN` (:1143) als Vorbild.
- `.claude/tools/staging_mail_pruefen.py`: `mit_form_roh` (:275), `_bereite_trip` (:291-298), `_bereite_compare` (:301).
- `src/web/.../compare_html.py:168-173` (`_sev_mit_richtung`): Wind-Zelle wird bei zusammengeführter Windrichtung auf die höhere Stufe gehoben.
- Kontext und Analyse: `docs/context/feat-3260-s1d2-validator-ampelfarbe.md`.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY (~+45) | `ampel_zellbefund(...)` (Reihenfolge: Zahl der Zelle, dann Rohwert, sonst Befund „Farbe nicht pruefbar“; Symbol und „–“ ausgenommen); verallgemeinerter Parser `ampel_werte_parsen` (Größen plus Zusatzschlüssel); `orte_soll()["stunden_ampel"]` als Zuordnung Spaltenlabel zu Metrik-ID |
| `.claude/hooks/email_spec_validator.py` | MODIFY (~+70) | `_soll_ampel_orte` ohne Überspringen des Ampelpunkts; neu `_soll_ampel_stunden`; CLI `--ampel-werte` (Exit 2 bei ungültig oder ohne `--konfig`); Durchreichen bis `pruefe_soll` |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY (~±10) | `ampel_werte_parsen` als dünner Wrapper auf den gemeinsamen Parser, Signatur und Fehler unverändert |
| `.claude/tools/staging_mail_pruefen.py` | MODIFY (~+15) | `_bereite_compare` setzt per Read-Modify-Write `mit_form_roh` (Stellen `email`, `hourly`); `setze_placements` kennt `kind` (`route` oder `vergleich`) |
| `tests/tdd/test_validator_ampelfarbe_orte.py` | CREATE | echte Renderer, Zellverfälschung, Rohwerte aus Fixture-Datenpunkten |
| Bestandstests | MODIFY | `test_validator_genau_eine_form.py`, `test_einstellung_gleich_mail_validatoren.py`, `test_staging_mail_pruefweg.py`; auf Verträglichkeit geprüft: `test_3047_runde7_orte_*`, `test_3097_stundenverlauf_darstellung.py`, `test_feat_3228_windrichtung_validatoren.py`, `test_compare_mail_gate_nachweis.py`, `test_2799_s7a2_ampel_aktivierung.py` |

### Estimated Changes

- Files: 4 Hook-/Tool-Dateien plus 1 neue Testdatei plus umgeschriebene Bestandstests.
- LoC: Hook-/Tool-Code ca. +140 (Grenze ±250), Tests ca. +200.
- Keine Produktänderung (`src/`), kein Katalog-Umbau.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_3260_s1d_validator_eine_form` (D1) | Spec | Formen je Stelle, `zellform`, Orte-Stundenverlauf-Prüfung, benannte Ausnahme AC-10 |
| ADR-0106 | ADR | Abo-Ampel, Grenzen und Rückfallkette (`ampel_grenzen`) |
| ADR-0127 (Nr. 4/5) | ADR | Ratsche: keine neuen Produktimporte im Prüfcode |
| #3237 | Issue | Trip-Vorbild `--ampel-werte` |
| #3228 | Issue | `--windrichtung`, prüft die genaue Richtungsstufe weiter |
| #3232 | Issue | „Nie still überspringen“ (AC-7) |
| #3503 | Issue | Testläufe schreiben nicht ins Gate-Log |

## Implementation Details

1. **Gemeinsamer Zellbefund:** `ampel_zellbefund` in `_soll_aus_konfiguration.py` bestimmt den Vergleichswert in fester Reihenfolge: Zahl der Zelle, sonst Rohwert aus `--ampel-werte`, sonst Befund „Farbe nicht pruefbar“. Zellen mit Symbol oder „–“ (kein Messwert) sind ausgenommen. Die Stufe kommt aus `ampel_stufe` über `ampel_grenzen`, die Ist-Farbe aus `ampel_farbe`. Keine neuen Produktimporte.
2. **Rohwert-Schema Orte:** `roh[Metrik-ID]["uebersicht"][Ort-Nr-1]` für die Übersicht, `roh[Metrik-ID]["<Ort-Nr>"][Stunde]` für den Stundenverlauf. Der Parser prüft früh (Bereich, Typ, Schlüssel) und liefert bei Ungültigem Exit 2; ebenso ohne `--konfig`. Der Trip-Wrapper behält Signatur und Fehlertexte.
3. **Orte-Übersicht:** `_soll_ampel_orte` prüft jede Ampel-Zelle, auch den reinen Punkt. Ein Punkt ohne Zahl und ohne Rohwert ist ein Befund.
4. **Orte-Stundenverlauf (HTML):** neu `_soll_ampel_stunden` prüft je Ort und Spalte die Punktfarbe, meldet je Ort×Spalte die erste Abweichung. Spalte zu Metrik über `orte_soll()["stunden_ampel"]`.
5. **Wind mit Kompass:** Zeigt die Wind-Zelle eine Windrichtung (Kompass), hebt der Renderer die Zelle auf die höhere Stufe (`_sev_mit_richtung`). Das Soll behandelt die Windstufe als Untergrenze (Farbe mindestens Windstufe, sonst Befund); die genaue Richtungsstufe prüft weiter `--windrichtung`. Die Zelle wird nicht still ausgenommen.
6. **Staging-Lauf:** `_bereite_compare` lädt die Placements, setzt `mit_form_roh` für `email` und `hourly` (Read-Modify-Write, bestehende Einträge bleiben) und schreibt über `PUT /api/briefings/<id>/placements?kind=vergleich` zurück.
7. **Echte Renderer-Abweichung** (z. B. Trip-Gewitterpunkt, S1b F002) wird nicht durch Aufweichen des Soll gelöst, sondern als benannte Ausnahme mit Issue-Nummer geführt (Muster D1 AC-10).

## Expected Behavior

- **Input:** zugestellte oder in-process erzeugte Orte-Mail, Konfiguration per `--konfig`, optional Rohwerte per `--ampel-werte`.
- **Output:** Validator grün, wenn jeder Ampelpunkt die Farbe der verlangten Stufe zeigt; sonst rot mit Meldung zu Ort, Spalte, Ist- und Soll-Stufe, oder „Farbe nicht pruefbar“.
- **Side effects:** keine Datenänderung durch den Validator. Der Staging-Lauf ändert die Placements des Test-Briefings nur per Read-Modify-Write. Bisher grüne Orte-Einfach-Mails ohne Rohwert werden mit `--konfig` rot (gewollt).

## Acceptance Criteria

- **AC-1:** Given eine Orte-Mail im Modus Einfach mit Ampelpunkten in der Orte-Übersicht und eine Konfiguration mit Ampel für Wind, Böen und Niederschlag / When ein Punkt eine andere Stufenfarbe zeigt, als der Wert nach der Abo-Ampel verlangt / Then meldet der Validator mit `--konfig` und Rohwerten einen Fehler mit Ort, Metrik und Soll-Stufe.
  - Test: echte Compare-Mail Einfach erzeugen, die Füllfarbe eines Punkts in der Übersicht auf eine falsche Stufe setzen, Validator wird rot; unverändert grün.
- **AC-2:** Given der Orte-Stundenverlauf (HTML) einer Einfach-Mail mit Ampelpunkten / When ein Punkt in einer Stundenzelle die falsche Stufenfarbe zeigt / Then meldet der Validator je Ort und Spalte die erste Abweichung als Fehler.
  - Test: echte Compare-Mail mit Stundenverlauf, Punktfarbe in einer Stundenzelle verfälschen, Validator rot mit Ort, Spalte und Stunde; unverändert grün.
- **AC-3:** Given ein Ampelpunkt ohne Zahl und ohne Eintrag in den Rohwerten / When der Validator mit `--konfig` läuft / Then meldet er den Befund „Farbe nicht pruefbar“ und besteht nicht still.
  - Test: Einfach-Mail ohne `--ampel-werte` prüfen, Befund „Farbe nicht pruefbar“ je Ampelpunkt; mit passenden Rohwerten verschwindet der Befund.
- **AC-4:** Given eine ungültige `--ampel-werte`-Angabe (kein JSON, Wert außerhalb des Bereichs, unbekannte Größe) oder `--ampel-werte` ohne `--konfig` / When der Validator startet / Then endet er mit Exit-Code 2 und einer klaren Fehlermeldung, noch bevor eine Mail geprüft wird.
  - Test: CLI-Aufruf als Unterprozess mit drei ungültigen Varianten, Exit-Code 2 je Variante; gültiger Aufruf liefert Exit 0 oder 1 je nach Mail.
- **AC-5:** Given der Trip-Validator mit seinem bestehenden Parser `ampel_werte_parsen` / When er nach der Verallgemeinerung auf den gemeinsamen Parser gestützt wird / Then verhalten sich Signatur, Ergebnis und Fehlertexte für gültige und ungültige Eingaben wie vorher.
  - Test: bestehende Tests in `test_2799_s7a2_ampel_aktivierung.py` bleiben unverändert grün; zusätzlich Gleichheit der Ergebnisse für gültige und ungültige Beispiele.
- **AC-6:** Given eine Wind-Zelle im Orte-Stundenverlauf, die einen Kompass zeigt und vom Renderer auf die höhere Richtungsstufe gehoben wurde / When der Validator die Farbe prüft / Then gilt die Windstufe als Untergrenze: eine Farbe unterhalb der Windstufe ist ein Fehler, eine höhere Stufe besteht, und die genaue Richtungsstufe prüft weiter `--windrichtung`.
  - Test: echte Compare-Mail mit Windrichtung; Punktfarbe unter die Windstufe setzen, Validator rot; unveränderte, angehobene Farbe bleibt grün.
- **AC-7:** Given ein Staging-Lauf für einen Orts-Vergleich mit `staging_mail_pruefen.py` / When das Test-Briefing vorbereitet wird / Then setzt der Lauf für E-Mail und Stundenverlauf die Roh-Form per Read-Modify-Write, bestehende Placements bleiben erhalten, und die Mail enthält prüfbare Zahlen statt reiner Ampelpunkte.
  - Test: vorbereitetes Placement-Objekt vor und nach `_bereite_compare` vergleichen: Roh-Form gesetzt, fremde Einträge unverändert; der Aufruf nutzt `kind=vergleich`.
- **AC-8:** Given eine korrekte, vom echten Renderer erzeugte Orte-Mail in Roh und in Einfach mit passenden Rohwerten / When der Validator mit `--konfig` und `--ampel-werte` läuft / Then bleibt er grün, und die Prüfung läuft mit dem echten Renderer ohne Mock.
  - Test: Compare-Mail Roh und Einfach in-process mit isoliertem Log-Verzeichnis (#3503), Rohwerte aus den Fixture-Datenpunkten, Validator grün.
- **AC-9:** Given Nutzer A mit Einfach und Nutzer B mit Roh, je mit eigener Konfiguration, Mail und Rohwerten / When jede Mail gegen ihre eigene Konfiguration geprüft wird / Then bestehen beide, und die Mail von B gegen das Soll von A schlägt fehl.
  - Test: zwei Nutzer, zwei Mails, Kreuzprüfung rot.
- **AC-10:** Given der Prüfcode der Validatoren nach dieser Scheibe / When die Produktimporte gezählt werden / Then entsteht kein neuer Import aus dem Produkt, und die Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` bleibt grün, ohne dass die Ausnahmeliste wächst.
  - Test: Ratsche grün; Vergleich der Importzahl vor und nach der Änderung zeigt keine Zunahme.
- **AC-11:** Given der Renderer weicht an einer Stelle nachweislich von der Abo-Ampel ab / When das Validator-Soll festgelegt wird / Then bleibt das Soll unverändert, die Abweichung steht als benannte Ausnahme mit Issue-Nummer im Prüfcode, und ein Test lässt nur sinkende Ausnahmezahlen zu.
  - Test: Zähltest über die benannten Ausnahmen mit Issue-Nummer; eine zusätzliche Ausnahme lässt den Test scheitern.

## Definition of Done

- Neue Kern-Tests rot vor, grün nach der Änderung (rot nachgewiesen aus Nutzersicht: falsche Punktfarbe besteht heute); umgeschriebene Bestandstests und die D1-Tests grün; Ratsche grün.
- Validator besteht an echter Staging-Mail per `/e2e-verify` mit `--konfig` (Orts-Vergleich mit Stundenverlauf, DE und EN); Renderer-Abweichungen sind als benannte Ausnahme mit Issue geführt.
- Keine Schritte, die eine menschliche Sperre (override) verlangen, wenn ein anderer Weg genügt; keine Änderung an der wirksamen Gate-Konfiguration.

## Nicht in dieser Scheibe

- **D2b:** Ampelfarbe im 3-Tages-Ausblick (Trip und Orte) und in der Trip-Nachttabelle. Tageswerte bzw. Nacht ohne Stunde brauchen ein eigenes Rohwert-Schema; zusammen mit D2 würde das LoC-Limit von ±250 überschritten.
- **D3:** Prüfkatalog-Feld „erwartete Form“ (#3047), Renderer-Gate und Modus-Matrix für `compare_html`.
- Weitere offene Punkte aus Epic-Schritt 1, die nicht in dieser Scheibe liegen, bleiben unter #3260 geführt.
- Umbau der Trip-Prüfung `_soll_ampel` auf den gemeinsamen Helfer (Variante B der Analyse, Regressionsrisiko); der Trip bekommt nur den Parser-Wrapper.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN Einfach-Mail mit falscher Punktfarbe in der Übersicht WHEN Validator mit `--konfig` THEN rot (heute grün).
- [ ] Test 2: GIVEN Einfach-Mail mit falscher Punktfarbe im Stundenverlauf WHEN Validator THEN rot mit Ort und Spalte.
- [ ] Test 3: GIVEN Ampelpunkt ohne Zahl und ohne Rohwert WHEN Validator THEN Befund „Farbe nicht pruefbar“.
- [ ] Test 4: GIVEN ungültige `--ampel-werte` oder ohne `--konfig` WHEN CLI THEN Exit 2.
- [ ] Test 5: GIVEN Wind mit Kompass WHEN Farbe unter Windstufe THEN rot, angehobene Farbe grün.
- [ ] Test 6: GIVEN `_bereite_compare` WHEN Placements vorbereitet THEN Roh-Form gesetzt, Fremdeinträge unverändert, `kind=vergleich`.
- [ ] Test 7: GIVEN Trip-Parser nach Umbau WHEN alte Beispiele THEN gleiche Ergebnisse und Fehlertexte.
- [ ] Test 8: GIVEN korrekte Mail Roh und Einfach, zwei Nutzer WHEN Validator THEN grün, Kreuzprüfung rot.

Neu: `tests/tdd/test_validator_ampelfarbe_orte.py` mit echten Renderern (`sende_orte_mail`), keine Mocks, in-process, isoliertes Log-Verzeichnis. Nachweis gegen echte Staging-Mails per `/e2e-verify`.

## Known Limitations

- Ampelfarbe im 3-Tages-Ausblick und in der Trip-Nachttabelle wird weiter nicht geprüft (D2b).
- Orte-Einfach-Mails ohne Rohwerte werden mit `--konfig` rot (gewollt, „nie still überspringen“); der Staging-Lauf umgeht das über die Roh-Form.
- Risiken: Hook-Code (Risiko hoch, mindestens 2 Adversary-Runden); strengere Prüfung kann bisher grüne Staging-Läufe rot machen, dann gilt die benannte Ausnahme mit Issue statt Aufweichen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0106 (Ampel-Grenzen) und ADR-0127 (Umsetzung, keine neue Entscheidung)
- **Rationale:** Der Prüfcode vergleicht die Farbe gegen die handgeschriebene Soll-Logik der Abo-Ampel, ohne das Produkt zu importieren; keine Entscheidungsfläche ändert sich.

## Changelog

- 2026-11-28: Erstfassung (Workflow feat-3260-s1d2-validator-ampelfarbe).
