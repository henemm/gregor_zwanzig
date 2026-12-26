---
entity_id: fix_3907_orte_mail_ein_ort
type: fast
created: 2026-12-25
status: draft
supersedes: []
---

# Mini-Spec: fix-3907-orte-mail-ein-ort

Issue: #3907 — Orte-Mail mit einem Ort: Werte der Übersicht am Handy nicht sichtbar

## Problem

Die Übersichtstabelle der Orte-Mail (`_render_overview_table` in
`src/output/renderers/email/compare_html.py`) trägt fest `min-width:760px`, unabhängig
von der Zahl der Orte. Bei einem Ort liegt die Wert-Spalte am Handy (393 pt) außerhalb
des Bildes; bei drei Orten ist schon der erste Ort angeschnitten.

## Scope

- App-Code: `src/output/renderers/email/compare_html.py` (`_render_overview_table`,
  Aufruf `_render_section_head` für die Übersicht), geschätzt ≤ 20 Zeilen.
- Tests: neuer Test `tests/tdd/test_orte_mail_uebersicht_breite.py`, Anker-Umstellung in
  Bestandstests (~29 Dateien, nur Testcode), neu erzeugte Goldens.
- Nicht im Scope: Trip-Briefing-Mail, andere Kanäle, Layout anderer Abschnitte.

## Was ändert sich

- **Breite nach Ortszahl:** 1 Ort → kein `min-width` (Tabelle passt sich der Breite an,
  `width:100%`); n ≥ 2 Orte → `min-width = 140 + 130·n` px (2 → 400, 3 → 530, 4 → 660).
  Damit ist in 393 pt bei jeder Ortszahl ≥ 2 mindestens der erste Ort vollständig sichtbar.
- **Hinweis „← scrollen“** (`vergleich.uebersicht.scrollen`) entfällt bei genau einem Ort
  (leeres Hint-Feld im Abschnittskopf); bei ≥ 2 Orten bleibt er.
- **Stabiler Test-Anker:** die Übersichtstabelle bekommt `data-gz="uebersicht"`;
  Tests, die bisher auf `html.index("min-width:760px")` ankern, ankern auf diesen Marker.
- Goldens der Orte-Mail (u. a. `tests/golden/vergleichs_mail`, `amtliche_warnungen`,
  `compare_briefing_aufbau`) werden neu erzeugt; inhaltliche Diff nur Breite/Hinweis/Marker.

## Was darf sich nicht ändern

- Inhalte, Reihenfolge, Farben und Werte der Übersicht; alle anderen Abschnitte der Mail.
- Trip-Briefing-Mail, SMS, Telegram, Premium-SMS bleiben unberührt.
- Kein neuer Nutzertext; DE und EN verhalten sich gleich.

## Acceptance Criteria

- **AC-1:** Given eine Orte-Mail mit genau einem Ort, When die Übersicht gerendert wird, Then trägt die Übersichtstabelle kein `min-width` und der Abschnittskopf zeigt keinen Hinweis „← scrollen“ (DE) bzw. dessen EN-Pendant.

- **AC-2:** Given eine Orte-Mail mit n ≥ 2 Orten (geprüft für 2, 3 und 4), When die Übersicht gerendert wird, Then trägt die Übersichtstabelle `min-width:(140+130·n)px` und der Hinweis „← scrollen“ steht weiterhin im Abschnittskopf.

- **AC-3:** Given eine Orte-Mail mit einem bzw. drei Orten, When die gerenderte Mail in 393 px Breite (mobil) als Bild aufgenommen wird, Then ist bei einem Ort die Wert-Spalte jeder Metrik ohne seitliches Schieben vollständig sichtbar und bei drei Orten die Spalte des ersten Orts vollständig sichtbar.

- **AC-4:** (nachgelagert) Given Staging nach Deploy, When je eine echte Orte-Mail mit einem und mit drei Orten ins Stalwart-Testpostfach zugestellt und in 393 pt gerendert wird, Then gelten AC-1 bis AC-3 für die zugestellte Mail und `email_spec_validator.py` endet mit Exit 0.

## Test Plan

1. Neuer Test `tests/tdd/test_orte_mail_uebersicht_breite.py` (AC-1, AC-2, DE+EN) über
   `tests/helpers/vergleichs_mail_fixture.build_result` — zuerst rot.
2. Render-Test 393 px per Playwright-Chromium mobil (AC-3), prüft Sichtbarkeit per
   Bounding-Box der Wert-Zelle gegen Viewport-Breite.
3. Betroffene Bestandstests (Anker-Umstellung, Goldens) gezielt laufen lassen.
4. AC-4 per Staging-Zustellung, Beleg per `workflow.py nachweis`, Bilder ins Issue.

## Definition of Done

- AC-1 bis AC-3 durch Kern-Tests grün belegt (zuerst rot), betroffene Bestandstests und
  Goldens grün, Modus-Matrix-Test und Renderer-Gate grün.
- AC-4 nach Deploy: zugestellte Staging-Mail mit einem und drei Orten als helles
  393-pt-Bild im Issue, `email_spec_validator.py` Exit 0.
