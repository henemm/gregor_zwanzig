---
entity_id: feat_3260_s1d_validator_eine_form
type: feature
created: 2026-11-28
updated: 2026-11-28
status: approved
version: "1.0"
tags: [issue-3260, adr-0127, mail-validatoren, form-je-stelle, schritt-1]
workflow: feat-3260-s1d-validator-form
---

# Schritt 1, Scheibe D1: Mail-Validatoren erwarten genau eine Form je Stelle

## Approval

- [x] Approved
- PO-Freigabe 2026-11-21, Issue #3260 (Auftrag „Alles, ohne Rückfrage“; E1–E5, T1–T9, Pflicht-Nachtrag P1–P3). Diese Scheiben-Spec übernimmt und verfeinert die Epic-ACs AC-1.3 (Geist) und AC-1.4 (nur der Form-Teil; die Farbe folgt in D2).

## Purpose

Die Mail-Validatoren (`email_spec_validator.py`, `briefing_mail_validator.py`) lassen heute an vielen Stellen zwei Formen gleichzeitig zu: bei Einfach „Wortstufe ODER Ampelpunkt“, bei Gewitter roh „Zahl ODER Wort“. Eine Mail, die an einer Stelle die falsche der beiden Formen zeigt, besteht deshalb. Außerdem prüft kein Validator die Zellformen im Orte-Stundenverlauf. Nach dieser Scheibe kennt das Validator-Soll je Metrik, Stelle, Ausgabeart (HTML/Text) und Modus (Roh/Einfach) genau eine Form, handgeschrieben aus der Soll-Tabelle `feat_3122_was_steht_wo` Teil A Nr. 4. Der Orte-Stundenverlauf wird in HTML und Klartext gegen dieses Soll geprüft.

## Source

- `.claude/hooks/_soll_aus_konfiguration.py`: `zellform` (:184-191), Meldungen (:194-209), `_formen_stunden` (:315-338), `_formen_ausblick` (:341-352), `_orte_einfach` (:742-751), `_orte_formen` (:758-775), `orte_soll` (:954-1003).
- `.claude/hooks/email_spec_validator.py`: `validate_hourly_table` (:1124-1167), `_find_location_hour_table` (:879-914), `_soll_stundenzeilen` (:1695-1707), `_klartext_abschnitte` (:1231-1250), `pruefe_windrichtung_orte` (:1631-1663).
- `.claude/hooks/briefing_mail_validator.py`: Aufrufe des Soll (nur Anpassung, soweit nötig).
- `.claude/agents/implementation-validator.md`: Abschnitt zum Prüfumfang.
- `tests/unit/ein_katalog_ausnahmen.json`: Ausnahmeliste der Ratsche ADR-0127 Nr. 4/5.
- Kontext und Analyse: `docs/context/feat-3260-s1d-validator-form.md`.

## Scope

- **Files:** 5 Hook-/Doku-Dateien plus eine neue Testdatei.
- **Effort:** mittel (Hook-Code, Risiko hoch, 2 Adversary-Runden).
- **Dateien:** `_soll_aus_konfiguration.py`, `email_spec_validator.py`, ggf. `briefing_mail_validator.py`, `implementation-validator.md`, `ein_katalog_ausnahmen.json` (plus Ratsche HOECHSTSTAND, falls sie den Zähler führt), neue Testdatei, umzuschreibende Bestandstests.
- **LoC:** Hook-Code ≤ ~250 (Schätzung 150–190), Tests zusätzlich.
- Keine Produktänderung (`src/`), kein Katalog-Umbau.

## Dependencies

| Entity | Type | Purpose |
|---|---|---|
| `feat_3122_was_steht_wo` Teil A Nr. 4 | Spec | Soll-Tabelle der Formen |
| `feat_3260_s1b_form_je_stelle` | Spec | Formen `zahl, wort, symbol, ampelpunkt, kompass`; Tabellentest als Vorbild |
| `feat_3260_s1c_zusammenfassung_telegram` | Spec | Gewitter und Windrichtung in der Zusammenfassung bereits vereinheitlicht |
| ADR-0127 (Nr. 4/5) | ADR | Ratsche: Prüfcode importiert das Soll nicht aus dem Produkt |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` | Test | Vorbild für handgeschriebenes Soll und `form_von` |
| #3503 | Issue | Testläufe dürfen nicht ins Gate-Log schreiben |

## Implementation Details

1. **Formen im Klassifizierer:** `zellform` unterscheidet `zahl | wort | symbol | ampel | kompass`. Symbol = bekannte Wolken-/Sonnen-Emoji, Kompass = Himmelsrichtung DE/EN, Ampel = Punkt (`border-radius:50%`), Zahl = Ziffern, Wort = Wortstufe. Erkennung handgeschrieben, ohne Produktimport.
2. **Soll-Tabelle von Hand** (aus feat_3122 Teil A Nr. 4, T1, T7): Wind, Böen, Niederschlag, Regenwahrscheinlichkeit: Einfach HTML = ampel, Text = wort; Roh = zahl. Gewitter: HTML ampel, Text wort, in Roh und Einfach gleich. Bewölkung Einfach = symbol, Roh = zahl. Windrichtung Einfach = kompass, Roh = zahl. Sonnenstunden: Trip symbol, Orte und Ausblick wort. Übrige Metriken = zahl. Die Windrichtung in der Wind-Zelle des Orte-Stundenverlaufs zählt nicht gegen die Wind-Form.
3. **Genau eine Form:** `_formen_stunden`, `_formen_ausblick`, `_orte_formen` und `_orte_einfach` liefern je Zelle eine Form, keine Paare mehr. Die Fehlermeldung nennt genau eine Soll-Form (kein „oder“). Damit entfallen die Importe `AMPEL_METRIC_IDS` und `OUTLOOK_FRIENDLY_CAPABLE`; die Spaltenlabels kommen weiter aus `_REG` (kein neuer Import).
4. **Orte-Stundenverlauf, nur mit `--konfig`:** HTML: Zellform je Spalte aus `_find_location_hour_table`. Klartext: Zeile `"   " + Uhrzeit + "  " + "  ".join(Zellen)`, Zelle `<Kürzel> <Wert>`; Zuordnung Zelle→Spalte über die Kürzel-Positionen, Wert reicht bis zum nächsten Kürzel (Kollision Wortstufe/Kürzel wird getestet).
5. **Messen vor dem Festschreiben:** Trip-Sonnenstunden-Symbol, Trip-Gewitterpunkt und Gewitter roh werden am echten Renderer gemessen. Weicht der Renderer nachweislich von der Tabelle ab, bleibt das Soll unverändert; die Abweichung steht als benannte Ausnahme mit Issue-Nummer im Prüfcode und wird von einem Test gezählt, der nur schrumpfen darf.
6. **Adversary-Anleitung:** `implementation-validator.md` verlangt bei Scheiben-Specs (Frontmatter/Bezug auf eine Epic-Spec oder ein Epic-Issue), dass der Adversary zusätzlich die übergeordnete Epic-Spec bzw. das Epic-Issue liest und dagegen prüft.
7. **Ratsche:** `ein_katalog_ausnahmen.json` schrumpft um die zwei entfallenen Importe, wächst nirgends.

## Expected Behavior

- **Input:** zugestellte oder in-process erzeugte Mail (Orte HTML/Klartext, Trip) plus Konfiguration per `--konfig`.
- **Output:** Validator grün, wenn jede geprüfte Zelle genau die Soll-Form zeigt; sonst rot mit einer Soll-Form in der Meldung.
- **Side effects:** keine Datenänderung. Staging-Mails, bei denen Renderer und Tabelle auseinanderliegen, werden rot, sofern keine benannte Ausnahme besteht (echter Befund, keine Lockerung).

## Acceptance Criteria

- **AC-1:** Given eine Orte-Mail mit Stundenverlauf (HTML) und eine Konfiguration mit Wind, Böen, Niederschlag, Regenwahrscheinlichkeit und Bewölkung / When der Validator mit `--konfig` läuft und eine Stundenzelle eine andere Form zeigt als die Einstellung verlangt / Then meldet er einen Fehler; verlangt sind bei Einfach Ampelpunkt (Wind, Böen, Niederschlag, Regen-W.) bzw. Symbol (Bewölkung), bei Roh die Zahl, und die Windrichtung in der Wind-Zelle zählt nicht gegen die Wind-Form.
  - Test: echte Compare-Mail Einfach und Roh erzeugen, je Spalte die Zelle absichtlich in eine falsche Form ändern, Validator wird rot; unverändert grün.
- **AC-2:** Given die Nur-Text-Fassung des Orte-Stundenverlaufs / When der Validator die Zellen über das Kürzel der Spalte zuordnet / Then verlangt er bei Einfach die Wortstufe und bei Roh die Zahl, und eine Zelle in der anderen Form macht ihn rot.
  - Test: Klartext einer echten Compare-Mail Einfach und Roh, Wert hinter dem Kürzel ersetzen; Kollision Wortstufe/Kürzel eingeschlossen.
- **AC-3:** Given die Stellen Trip-Etappe, Nachttabelle, Ausblick (Trip und Orte), Orte-Übersicht und Orte-Stundenverlauf / When das Validator-Soll für eine Zelle gebildet wird / Then erlaubt es genau eine Form, und die Fehlermeldung nennt genau diese eine Soll-Form ohne „oder“.
  - Test: Soll über alle Stellen, Metriken, Modi aufzählen und je Zelle die Anzahl der Soll-Formen prüfen; Meldungstext enthält kein „oder“.
- **AC-4:** Given Bewölkung und Windrichtung auf Einfach / When die Mail die Bewölkung als Wortstufe statt als Symbol oder die Windrichtung als Grad-Zahl statt als Kompass zeigt / Then ist das ein Fehler, weil der Validator Symbol, Kompass, Wort, Zahl und Ampelpunkt unterscheidet.
  - Test: je Zelle eine verfälschte Mail, Validator rot mit der erwarteten Form in der Meldung.
- **AC-5:** Given Gewitter in der Auswahl, in Roh wie in Einfach / When Trip-Mail und Orte-Mail geprüft werden / Then verlangt das Soll in der HTML-Mail den Ampelpunkt und im Text das Stufenwort, in beiden Modi gleich.
  - Test: Gewitter-Zelle in beiden Modi und beiden Ausgabearten, Soll jeweils gleich, verfälschte Form wird rot.
- **AC-6:** Given der Prüfcode der Validatoren / When die erwarteten Formen gelesen werden / Then stehen sie handgeschrieben im Prüfcode (aus feat_3122 Teil A Nr. 4) und nicht aus dem Produkt importiert; die Importe `AMPEL_METRIC_IDS` und `OUTLOOK_FRIENDLY_CAPABLE` entfallen, die Ausnahmeliste der Ratsche schrumpft und wächst nirgends.
  - Test: Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` grün mit kleinerer Liste; Test, dass die beiden Namen im Validator-Code nicht mehr vorkommen und kein neuer Produktimport entstanden ist.
- **AC-7:** Given eine echte Renderer-Mail (Compare HTML und Klartext, Trip) und die dazu passende Konfiguration / When der Validator läuft / Then besteht die Mail, und eine absichtlich verfälschte Zellform an einer beliebigen Stelle macht den Validator rot.
  - Test: Fixture-Mails in-process mit dem echten Renderer und isoliertem Log-Verzeichnis (kein Eintrag im Gate-Log, #3503); Gegenprobe je Stelle.
- **AC-8:** Given Nutzer A mit Einfach und Nutzer B mit Roh, je mit eigener Konfiguration und eigener Mail / When jede Mail gegen ihre eigene Konfiguration geprüft wird / Then bestehen beide, und die Mail von B gegen das Soll von A schlägt fehl.
  - Test: zwei Nutzer, zwei Mails, Kreuzprüfung rot.
- **AC-9:** Given eine Scheiben-Spec (Frontmatter oder Bezug auf ein Epic) / When der Adversary nach `.claude/agents/implementation-validator.md` prüft / Then liest er zusätzlich die übergeordnete Epic-Spec bzw. das Epic-Issue und prüft die Implementierung auch dagegen.
  - Test: doc-compliance-Test auf die Anweisung in der Agenten-Datei (`# doc-compliance-test`), da kein Laufzeitverhalten.
- **AC-10:** Given der Renderer weicht an einer Stelle nachweislich von der Tabelle ab (zu messen: Trip-Sonnenstunden-Symbol, Trip-Gewitterpunkt, Gewitter roh) / When das Validator-Soll festgelegt wird / Then bleibt das Soll unverändert, die Abweichung steht als benannte Ausnahme mit Issue-Nummer im Prüfcode, und ein Test zählt die Ausnahmen und lässt nur sinkende Zahlen zu.
  - Test: Zähltest über die Ausnahmen, jede mit Issue-Nummer; Erhöhung der Zahl lässt den Test scheitern.

## Definition of Done

- Neue Kern-Tests rot vor, grün nach der Änderung; umgeschriebene Bestandstests grün; Ratsche grün, Ausnahmeliste kleiner, keine neue Ausnahme.
- Validatoren bestehen an echter Staging-Mail (Orts-Vergleich mit Stundenverlauf und Trip, DE und EN) per `/e2e-verify`; Abweichungen des Renderers sind als benannte Ausnahme mit Issue geführt (AC-10).

## Nicht in dieser Scheibe

- **D2:** Ampelfarbe (Stufenfarbe des Punkts), `--ampel-werte` für `email_spec_validator.py`, `mit_form_roh` für Orte in `staging_mail_pruefen.py`. Der Farb-Teil von Epic-AC-1.4 ist ausdrücklich „nicht in dieser Scheibe, folgt D2“.
- **D3:** Prüfkatalog-Feld „erwartete Form“ (#3047, Falllisten, Helfer `ist_zahl`/`zellform`), Renderer-Gate und Modus-Matrix für `compare_html`.

## Überholt / umzuschreiben

- `tests/tdd/test_einstellung_gleich_mail_soll_placements.py:33` (`EINFACH = {"HTML": (WORT, AMPEL), …}`) auf genau eine Form je Zelle.
- `tests/tdd/test_einstellung_gleich_mail_validatoren.py` (583-617, 690-736, 1579-1600): Tests, die zwei Formen festschreiben.
- Docstrings „(Wort, Ampel)“ in `_soll_aus_konfiguration.py`.
- Berührte, auf Verträglichkeit zu prüfen: `test_3047_r8py_luecken.py`, `test_3097_stundenverlauf_darstellung.py`, `test_feat_3228_windrichtung_validatoren.py`, `test_validatoren_ausblick_3155.py`, `test_orte_kompakt_validator_3059.py`, `test_compare_mail_gate_nachweis.py`, `test_issue_811_renderer_gate.py`.

## Test Plan

- Neu: `tests/tdd/test_validator_genau_eine_form.py` (Verhaltensnamen), echte Renderer, keine Mocks, in-process, isoliertes Log-Verzeichnis. RED vor der Änderung: Orte-Stundenverlauf mit falscher Zellform besteht heute.
- Umschreiben der oben genannten Bestandstests; Ratsche grün mit kleinerer Liste.
- Nachweis gegen echte Staging-Mails per `/e2e-verify`.

## Known Limitations

- Ampelfarbe wird weiter nur an den bisher geprüften Stellen geprüft (D2).
- Benannte Renderer-Ausnahmen (AC-10) bestehen bis zu ihren eigenen Issues.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0127 (Umsetzung, keine neue Entscheidung)
- **Rationale:** Der Prüfcode schreibt das Soll von Hand aus der Tabelle, damit er das Produkt unabhängig prüft; keine Entscheidungsfläche ändert sich.

## Changelog

- 2026-11-28: Erstfassung (Workflow feat-3260-s1d-validator-form).
