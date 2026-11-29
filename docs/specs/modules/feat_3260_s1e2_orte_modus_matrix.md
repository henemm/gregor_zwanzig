---
entity_id: feat_3260_s1e2_orte_modus_matrix
type: feature
created: 2026-11-29
updated: 2026-11-29
status: approved
version: "1.0"
tags: [issue-3260, issue-811, issue-3503, adr-0127, modus-matrix, orte, schritt-1]
workflow: feat-3260-s1e2-orte-modus-matrix
---

# Schritt 1, Scheibe E2: Orte-Renderer in der Modus-Matrix

## Approval

- [x] Approved
- PO-Freigabe 2026-11-21, Issue #3260 (Auftrag „Alles, ohne Rückfrage“; E1–E5, T1–T9, Pflicht-Nachtrag P1–P3). Diese Scheiben-Spec setzt den Epic-Wächter-Punkt „Modus-Matrix-Test führt auch den Orte-Renderer aus“ um (Folge-Scheibe E2 aus `feat_3260_s1e_pruefkatalog_erwartete_form.md`).

## Purpose

Die Modus-Matrix (`tests/tdd/test_issue_811_mode_matrix.py`) rendert heute nur die Trip-Mail. Der Orts-Vergleich (`render_compare_email`) wird dort nie ausgeführt; die Gate-Fixture für Compare ruft den Renderer ohne Einfach-Formate und ohne Ausblick auf, sodass Einfach in keinem Gate-gebundenen Lauf vorkommt. Nach dieser Scheibe führt die Matrix den echten Orte-Renderer in Roh und Einfach, Deutsch und Englisch aus und prüft den Roh/Einfach-Vertrag in Vergleichsübersicht, Stundenverlauf und 3-Tages-Ausblick. Eine Orte-Regression macht das Matrix-Modul rot, sodass kein Matrix-Nachweis entsteht.

## Source

- **File:** `tests/tdd/test_issue_811_mode_matrix.py` (neuer Abschnitt „Orte-Matrix“)
- **Identifier:** Orte-Matrix-Fixtures und Testfunktionen; geprüft wird `render_compare_email` in `src/output/renderers/email/compare_html.py`.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `tests/tdd/test_issue_811_mode_matrix.py` | MODIFY | Neuer Abschnitt „Orte-Matrix“ (höchstens 200 LoC): echter `render_compare_email`, Roh × Einfach, DE und EN, drei Flächen, vier Metriken |
| `docs/specs/modules/feat_3260_s1e2_orte_modus_matrix.md` | CREATE | diese Spec |
| `docs/reference/gates_und_ratschen.md` | MODIFY | höchstens ein Satz: Matrix deckt auch den Orte-Renderer ab, Grenze siehe Known Limitations (nur falls die Matrix dort beschrieben ist) |

Kein Produktcode (`src/`), kein Hook, kein Gate-Code, keine Schritte mit menschlicher Sperre (override); der Auftrag läuft autark.

### Estimated Changes

- Files: 3 (eine Testdatei, eine Spec, ein Doku-Satz).
- LoC: ca. +150/-0, Obergrenze 200 im Test.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `render_compare_email` | Produktfunktion | echter Orte-Renderer (HTML und Klartext), wird nur aufgerufen |
| `metric_formats`, `hourly_metric_formats`, `outlook_metric_formats` | Renderer-Parameter | wählen je Fläche Roh oder Einfach |
| `scripts/send_gate_test_mails.py` (`build_compare_mail`) | Vorlage | Aufbau der Fixture mit drei Orten und Stundendaten |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` | Test | Vollständige Form-je-Zelle-Prüfung bleibt dort (S1b) |
| `tests/helpers/` (Zellen-Leser Vergleichszellen, Stundenverlauf, Ausblick) | Test-Helfer | vorhandene Leser, kein neuer Parser |
| `.claude/hooks/renderer_mail_gate.py` | Hook | nur gelesen, nicht geändert; Recorder-Fixture `_record_matrix_on_success` bleibt unverändert |
| `feat_3260_s1b_form_je_stelle`, `feat_3260_s1e_pruefkatalog_erwartete_form` | Specs | Soll der Formen, Schwesterscheibe E1 |
| ADR-0127 (Nr. 5) · T6 | ADR | Erwartete Form von Hand geschrieben, keine Produktlisten importiert |
| #811 · #814 · #3503 | Issues | Matrix-Vertrag, Compare-Gate (`compare_lokal`) |

## Implementation Details

1. **Fixture:** drei Orte mit Stundendaten nach dem Muster von `build_compare_mail`, Vorlage allgemein mit den Metriken Wind, Böen, Niederschlag, Regenwahrscheinlichkeit. Die Werte liegen über der Gelb-Schwelle, damit der Einfach-Modus einen Ampelpunkt erzeugt. Modulweiter Cache je Modus × Sprache (Roh/Einfach × DE/EN), damit die Laufzeit nur um wenige Renderläufe steigt.
2. **Modi:** Einfach setzt `metric_formats`, `hourly_metric_formats` und Ausblick mit `outlook_metric_formats` auf die Einfach-Darstellung; Roh setzt sie auf Roh.
3. **Verträge je Fläche (Übersicht, Stundenverlauf, Ausblick) und Metrik:**
   - Einfach-HTML: Zelle trägt einen Ampelpunkt (CSS-Punkt mit `border-radius:50%` und Hintergrundfarbe) und keine Ziffer.
   - Roh-HTML: kein Ampelpunkt in der Fläche, Zelle numerisch.
   - Klartext beider Modi: kein Ampelpunkt-Markup, kein `:name:`-Emoji-Kurzname, keine Kreis-Emojis; Einfach = Wortstufe (Nicht-Zahl), Roh = Zahl.
   - Fehlende oder leere Fläche = rot (Mindestzahl gelesener Zellen wird behauptet, kein stilles Bestehen).
4. **Erwartete Form von Hand** im Testcode geschrieben (ADR-0127 Nr. 5, T6); keine Importe von Produktlisten für das Soll. Zellen-Leser kommen aus `tests/helpers/` und der Tabellen-Testdatei.
5. **Recorder:** Das bestehende Fixture `_record_matrix_on_success` bleibt unverändert; es zählt die Orte-Tests mit, ein Fehler dort setzt das Modul auf „failed“ und verhindert den Matrix-Nachweis. **Befund TDD RED (2026-11-29):** Die Fehler-Merkfunktion `pytest_runtest_makereport` im Testmodul ist kein wirksamer pytest-Hook (Hooks nur aus conftest/Plugins), `_module_failed` wurde nie gesetzt. Ergänzt wird deshalb ein zusätzliches modulweites Fixture im selben Modul, das vor dem Recorder abräumt und bei gestiegener Fehlerzahl der Sitzung `_module_failed` setzt; der Recorder selbst bleibt unverändert (AC-5).
6. **Funktionen höchstens 50 LoC;** der Abschnitt bleibt unter 200 LoC.

## Expected Behavior

- **Input:** echte Orte-Mail aus `render_compare_email` (HTML und Klartext), je Modus und Sprache.
- **Output:** Orte-Matrix-Tests grün, wenn Roh und Einfach die vertraglichen Formen zeigen; rot mit Fläche, Metrik, Modus, Sprache und Ist-Form sonst.
- **Side effects:** keine; nur Tests und ein Doku-Satz, kein Produktverhalten, kein Prod-Deploy nötig.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich mit drei Orten, Werten über der Gelb-Schwelle und Darstellung Einfach für Übersicht, Stundenverlauf und Ausblick / When die Matrix die HTML-Mail mit dem echten `render_compare_email` erzeugt (Deutsch und Englisch) / Then zeigen Wind, Böen, Niederschlag und Regenwahrscheinlichkeit in allen drei Flächen einen Ampelpunkt und in diesen Zellen keine Ziffer.
  - Test: Matrix-Test Einfach-HTML, je Sprache und Fläche, über die vier Metriken; Zellen werden mit den vorhandenen Test-Lesern gelesen.

- **AC-2:** Given derselbe Orts-Vergleich mit Darstellung Roh / When die Matrix die HTML-Mail erzeugt (Deutsch und Englisch) / Then enthält keine der drei Flächen einen Ampelpunkt, und die Zellen der vier Metriken sind numerisch.
  - Test: Matrix-Test Roh-HTML, je Sprache und Fläche; Zellform ist eine Zahl.

- **AC-3:** Given der Orts-Vergleich in Roh und in Einfach / When die Matrix den Klartext der Mail prüft / Then enthält der Klartext beider Modi weder Ampelpunkt-Markup noch ein `:name:`-Emoji-Kurzname noch ein Kreis-Emoji, im Einfach-Modus stehen die vier Metriken als Wortstufe (keine Zahl), im Roh-Modus als Zahl.
  - Test: Matrix-Test Klartext, je Modus und Sprache; Wortstufe gegen Zahl über die gelesenen Zellen.

- **AC-4:** Given eine Fläche (Vergleichsübersicht, Stundenverlauf oder 3-Tages-Ausblick), die in der Mail fehlt oder keine Zellen liefert / When die Matrix sie liest / Then wird der Test rot mit Flächenname und Sprache und besteht nicht stillschweigend.
  - Test: Der Leser behauptet eine Mindestzahl gelesener Zellen je Fläche; ein Gegenfall mit einer Mail ohne Ausblick liefert rot.

- **AC-5:** Given das bestehende Recorder-Fixture der Modus-Matrix / When ein Orte-Matrix-Test fehlschlägt / Then gilt das Modul als fehlgeschlagen, und der hashgebundene Matrix-Nachweis wird nicht geschrieben; das Fixture selbst ist unverändert.
  - Test: Der Orte-Abschnitt liegt im selben Modul; der Diff zeigt keine Änderung am Fixture; eine absichtlich rot gemachte Orte-Prüfung lässt `record-matrix` nicht laufen (Beobachtung im Mutationslauf des Adversary).

- **AC-6:** Given der Orte-Renderer mit absichtlich verfälschter Form (z. B. Einfach gibt im Stundenverlauf-HTML ein Wort statt eines Ampelpunkts aus, oder Roh zeigt einen Ampelpunkt) / When die Orte-Matrix läuft / Then wird mindestens ein Matrix-Test rot und nennt Fläche, Metrik und Modus; ohne Verfälschung sind alle grün.
  - Test: Mutation per String-Ersetzung an `compare_html.py` mit externer Sicherungskopie (keine Git-Befehle); der Adversary weist den roten Test nach und stellt das Original wieder her.

- **AC-7:** Given der Abschnitt „Orte-Matrix“ nach der Änderung / When Umfang und Soll geprüft werden / Then umfasst der Abschnitt höchstens 200 LoC, das Soll steht von Hand im Test (kein Import von Produktlisten für die erwartete Form), und es ändern sich weder Produktcode noch Hook noch Gate.
  - Test: Diff-Prüfung im Adversary: nur `tests/tdd/test_issue_811_mode_matrix.py`, diese Spec und höchstens ein Satz in `docs/reference/gates_und_ratschen.md` betroffen; Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` grün.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN Orte Einfach WHEN HTML gerendert (DE, EN) THEN Wind, Böen, Niederschlag, Regenwahrscheinlichkeit zeigen in Übersicht, Stundenverlauf und Ausblick einen Ampelpunkt ohne Ziffer.
- [ ] Test 2: GIVEN Orte Roh WHEN HTML gerendert (DE, EN) THEN kein Ampelpunkt in den drei Flächen, Zellen numerisch.
- [ ] Test 3: GIVEN beide Modi WHEN Klartext geprüft THEN kein Ampelpunkt-Markup, kein `:name:`-Emoji, kein Kreis-Emoji; Einfach Wortstufe, Roh Zahl.
- [ ] Test 4: GIVEN Mail ohne eine der Flächen WHEN Leser läuft THEN rot, kein stilles Bestehen.
- [ ] Test 5: GIVEN verfälschter Renderer (Wort statt Punkt im Stundenverlauf-HTML oder Punkt in Roh) WHEN Matrix THEN rot mit Fläche, Metrik und Modus.
- [ ] Test 6: GIVEN Orte-Fehler WHEN Modul läuft THEN Modul „failed“, kein Matrix-Nachweis.

Alle Tests mit echtem Renderer, keine Mocks, deterministisch ohne Netz.

### Definition of Done

- **RED-Nachweis:** Der Renderer verhält sich seit S1b bereits korrekt, deshalb sind die neuen Verträge gegen den aktuellen Code erwartungsgemäß **grün**; ein klassisches „Test vorher rot“ gibt es hier nicht. Den roten Nachweis liefert die Mutation des Renderers (AC-6) in der TDD-RED-Phase bzw. im Adversary: mit verfälschter Form ist die Matrix rot, ohne grün.
- Alle Tests des Matrix-Moduls grün (Trip-Teil unverändert), Laufzeit-Anstieg vertretbar durch modulweiten Cache.
- Adversary mit Mutations-Gegenprobe bestanden.
- Kein Produkt-, Hook- oder Gate-Code geändert; keine Schritte mit menschlicher Sperre (override).

## Known Limitations

- **Gate-Lücke bleibt:** Das Renderer-Gate verlangt für reine `compare_html.py`-Commits weiterhin keinen Matrix-Nachweis. Dort gilt `compare_lokal` (#3503), das `compare_html` zwar echt ausführt, aber nur Roh und ohne Ausblick. Das Schließen verlangt eine Hook-Änderung (override) und wird als Folge-Issue geführt, nicht hier.
- Die vollständige Form-je-Zelle-Prüfung (alle Metriken, alle Stellen) bleibt bei `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py`; die Matrix sichert nur den Roh/Einfach-Vertrag für vier Metriken, gebunden an den Matrix-Nachweis.
- F004 / #3550 ist nicht Teil dieser Scheibe.
- Der Matrix-Nachweis entsteht nur bei grünem Lauf des gesamten Moduls; ein Orte-Fehler blockiert damit auch gleichzeitig gestagte Trip-Dateien (gewollt).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0127 (Umsetzung, keine neue Entscheidung)
- **Rationale:** Das Soll bleibt von Hand geschrieben und unabhängig vom Produkt; die bestehende Matrix wird um einen Renderer erweitert, ohne Gate-, Hook- oder Produktänderung. Keine Entscheidungsfläche ändert sich.

## Changelog

- 2026-11-29: Erstfassung (Workflow feat-3260-s1e2-orte-modus-matrix, Scheibe E2).
- 2026-11-29: TDD RED: Recorder-Befund zu AC-5 ergänzt (technische Präzisierung, ACs unverändert).
