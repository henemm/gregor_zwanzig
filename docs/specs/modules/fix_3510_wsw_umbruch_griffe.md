---
entity_id: fix_3510_wsw_umbruch_griffe
type: bugfix
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
workflow: fix-3510-wsw-umbruch-griffe
issue: 3510
tags: [frontend, optik, was-steht-wo, drag-handle, epic-2913]
---

# Reiter Wetter "Was steht wo": Umbruch an Silben statt mitten im Wort, kräftigere Ziehgriffe

## Approval

- [ ] Approved

## Purpose

Lange Beispielwerte in der Karte "Was steht wo" (Spalten Telegram und SMS) brechen heute an beliebiger Stelle mitten im Wort um ("freundli / ch"). Künftig brechen sie an Leerzeichen und Silbengrenzen mit Trennstrich um, bleiben aber vollständig sichtbar (Entscheidung #3283 B1). Zusätzlich wird der Ziehgriff so kräftig gezeichnet, dass er bei normaler Bildschirmauflösung so deutlich wie im Mockup erscheint. Vorbedingung der Abnahme #3009, Teil von Epic #2913.

## Source

- **File:** `frontend/src/lib/components/molecules/EinstellTabelle.svelte`
- **Identifier:** CSS-Regel `.et-beispiel`
- **File:** `frontend/src/lib/components/shared/dnd/DragHandle.svelte`
- **Identifier:** Kreise des Griff-SVG (`r`)

> **Schicht-Hinweis:** reine Frontend-Darstellung (`frontend/src/...`), dazu Mockup und Elementliste unter `docs/context/einstellungen_neu/`. Keine Go-/Python-Änderung.
>
> **Trip/Ortsvergleich-Teilung:** `EinstellTabelle` und `DragHandle` sind bereits geteilte Bausteine (`molecules/`, `shared/dnd/`); es entsteht keine neue Komponente und kein einseitiges Pendant.
>
> **Mandantentrennung:** Es werden keine Nutzerdaten bewegt oder gelesen; ein Zwei-Nutzer-Test entfällt, weil die Änderung ausschließlich CSS und Zeichenradius betrifft und kein Endpoint berührt wird.
>
> **Kanäle:** Briefing- und Alarm-Inhalt bleiben unverändert. Die Karte zeigt weiterhin die Beispielwerte aller vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS); nur die Zeilenumbrüche im Beispieltext ändern sich.

## Estimated Scope

- **LoC:** ca. +60 / -10 (Produkt unter 30, Rest Browser-Prüfung und Test-Ergänzung)
- **Files:** 6
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/specs/modules/fix_3283_was_steht_wo_optik.md` | Spec | B1/AC-1: Beispielwert vollständig, kein "…"; bleibt gültig |
| `frontend/src/lib/components/shared/dnd/DragHandle.svelte` | Atom | ADR-0024; Nutzer: EinstellTabelle, EditStagesPanelNew, CompareTabs, EtappenStrip |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | Mockup | Referenz für `.kex` und Griff-Glyph |
| `scripts/elementliste_aus_mockup.ts` | Skript | erzeugt `elementliste.json` mit neuem `mockup_hash` |
| `frontend/e2e/was-steht-wo-bildabgleich.staging.spec.ts` | E2E | Aufnahmen Mockup/Staging |
| `mockup-bildpruefer` | Agent | Bildabgleich Mockup gegen Staging |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/components/molecules/EinstellTabelle.svelte` | MODIFY | `.et-beispiel`: `hyphens: auto`, `overflow-wrap: break-word` statt `anywhere`; Kommentar mit #3510 |
| `frontend/src/lib/components/shared/dnd/DragHandle.svelte` | MODIFY | Kreisradius 1.6 auf ca. 2.2 (Wert nach Messung, siehe unten) |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | MODIFY | `.kex` (Z. 222) ohne `nowrap`/`overflow:hidden`/`ellipsis`, mit `hyphens:auto; overflow-wrap:break-word` |
| `docs/context/einstellungen_neu/elementliste.json` | REGENERATE | neuer `mockup_hash` per `scripts/elementliste_aus_mockup.ts` |
| `frontend/e2e/was-steht-wo-umbruch-griffe.spec.ts` | CREATE | Browser-Nachweis Umbruch und Griff-Deckung |
| `frontend/src/lib/components/organisms/__tests__/was_steht_wo_karte.test.ts` | MODIFY | Regel-Prüfung Z. 528-533 um `hyphens:auto` und "nicht anywhere" ergänzen (doc-compliance, nur Ergänzung) |

## Implementation Details

**Umbruch.** `.et-beispiel` erhält `hyphens: auto` und `overflow-wrap: break-word`. Die Sprache kommt aus `<html lang>` (Nutzersprache), daher trennt der Browser DE und EN sprachrichtig. Umbruch erfolgt an Leerzeichen und Silbengrenzen mit Trennstrich; ein harter Bruch tritt nur auf, wenn ein Wort ohne Trennstelle länger als die Zelle ist. Beispielwerte bleiben vollständig, es gibt kein "…". Am Handy (unter 1200 px) bleiben die Beispielwerte wie bisher ausgeblendet. Das Mockup `.kex` bekommt dieselbe Regel, danach wird die Elementliste neu erzeugt. Verworfen: einzeilig mit "…" (widerspricht #3283 AC-1, versteckt Information).

**Griff.** Im geteilten Atom `DragHandle` wird der Kreisradius so gewählt, dass bei Gerätepixelfaktor 1 die Zahl der deutlich sichtbaren Pixel (Helligkeit unter 200, Fläche um den Griff) mindestens der des Mockup-Glyphs ⋮⋮ (JetBrains Mono 12 px, #9a958a) entspricht und höchstens ca. 30 % darüber liegt. Voruntersuchung: r=1.6 ergibt 12 px, Mockup 24 px, r=2.2 ergibt 28 px. Farbe `--g-ink-4`, Größe 14 px, Tippfläche und Tastaturbedienung bleiben unverändert. Die Änderung wirkt in allen vier Nutzern des Atoms (stärkerer Griff passt zum Leitprinzip hoher Kontrast).

**Nachweis.** Verhalten im echten Browser (Playwright), nicht per CSS-Dateiinhalt allein; Frontend-Tests laufen mit `node --test` (kein Vitest). Die Ergänzung in `was_steht_wo_karte.test.ts` ist nur eine zusätzliche Regel-Prüfung (`# doc-compliance-test`).

## Expected Behavior

- **Input:** Reiter Wetter, Karte "Was steht wo", Breite ab 1200 px, Sprache DE oder EN.
- **Output:** Lange Beispielwerte stehen vollständig da und brechen nur an Leerzeichen oder nach einem Trennstrich um; Ziehgriffe erscheinen so deutlich wie im Mockup.
- **Side effects:** Stärkere Griffpunkte auch in Etappen-Liste, Orte-Tab und Etappen-Leiste (gleicher Baustein).

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN gerenderte Karte im Reiter Wetter (DE, 1280 px) WHEN je Zeichen der Range-Rects eines `[data-slot=et-beispiel]` ausgewertet wird THEN liegt jede Zeilengrenze an einem Leerzeichen oder direkt nach einem Trennstrich und kein Text enthält "…".
- [ ] Test 2: GIVEN dieselbe Karte in EN WHEN gleiche Auswertung THEN gleiches Ergebnis.
- [ ] Test 3: GIVEN ein Griff im Produkt und das Mockup-Glyph ⋮⋮ bei Gerätepixelfaktor 1 WHEN dunkle Pixel (Helligkeit unter 200) gezählt werden THEN ist die Zahl im Produkt größer oder gleich der des Mockups und höchstens ca. 30 % darüber.
- [ ] Test 4: GIVEN Regel-Prüfung `was_steht_wo_karte.test.ts` WHEN `.et-beispiel` geprüft wird THEN steht dort `hyphens: auto`, nicht `anywhere` und kein `text-overflow: ellipsis` (doc-compliance, Ergänzung).
- [ ] Test 5: GIVEN Staging nach Deploy WHEN `was-steht-wo-bildabgleich.staging.spec.ts` und `mockup-bildpruefer` für Trip, drei Orte, ein Ort bei 1280 und 390 px in DE/EN laufen THEN meldet der Bildprüfer beide Punkte als gleich oder als freigegebene, begründete Abweichung.
- [ ] Test 6: GIVEN `elementliste:abgleich --scope wetter --strict` WHEN nach Mockup-Änderung und Neuerzeugung ausgeführt THEN gibt es keine neue Abweichung zu Beispielumbruch oder Griff.

## Acceptance Criteria

- **AC-1:** Given die Karte "Was steht wo" im Reiter Wetter bei 1280 px mit einem langen Beispielwert (z. B. "Regenwahrscheinlichkeit 70%") in der Spalte Telegram oder SMS / When der Wert in der Zelle umbricht / Then liegt jede Zeilengrenze an einem Leerzeichen oder direkt nach einem Trennstrich, der Wert steht vollständig da und enthält kein "…".
  - Test: Playwright im echten Browser, DE und EN, Range-Rects je Zeichen in jedem `[data-slot=et-beispiel]`.

- **AC-2:** Given ein Beispielwort ohne Trennstelle, das länger als die Zelle ist / When es dargestellt wird / Then wird es hart umgebrochen statt abgeschnitten, sodass kein Zeichen verloren geht.
  - Test: Browser-Prüfung mit schmaler Zelle; der sichtbare Text entspricht dem vollständigen Beispielwert.

- **AC-3:** Given ein Ziehgriff in der Karte bei Gerätepixelfaktor 1 / When die deutlich sichtbaren Pixel (Helligkeit unter 200) gezählt und mit dem Mockup-Glyph ⋮⋮ verglichen werden / Then ist die Zahl mindestens so groß wie im Mockup und höchstens etwa 30 % größer.
  - Test: Playwright-Messung im Browser, Mockup und Produkt, gleiche Fläche; Farbe, Größe 14 px, Tippfläche und Tastaturbedienung bleiben unverändert.

- **AC-4:** Given die Ziehgriffe in Etappen-Liste, Orte-Tab und Etappen-Leiste / When sie angezeigt und per Tastatur oder Ziehen bedient werden / Then funktionieren sie unverändert und zeigen denselben kräftigeren Griff wie in "Was steht wo".
  - Test: bestehende Sortier-Tests (`etappen_strip_sortierbaustein.test.ts`, `einstell_tabelle.test.ts`) bleiben grün.

- **AC-5:** Given der Bildabgleich auf Staging für Trip, drei Orte und einen Ort bei 1280 und 390 px in DE und EN / When der `mockup-bildpruefer` Mockup und Produkt vergleicht / Then meldet er Zellumbruch und Ziehgriffe als gleich oder als freigegebene, begründete Abweichung.
  - Test: `was-steht-wo-bildabgleich.staging.spec.ts` plus `mockup-bildpruefer`; zusätzlich `elementliste:abgleich --scope wetter --strict` ohne neue Abweichung zu diesen Punkten.

- **AC-6:** Given ein Bildschirm unter 1200 px (Handy, 390 px) / When die Karte angezeigt wird / Then sind die Beispielwerte wie bisher ausgeblendet und es gibt keine neue Abweichung.
  - Test: Browser-Prüfung bei 390 px; `[data-slot=et-beispiel]` ist nicht sichtbar.

## Definition of Done

- [ ] Spec freigegeben, Tests vor der Umsetzung rot, danach grün
- [ ] Beide Befunde umgesetzt (Umbruch an Wort- und Silbengrenzen, kräftigerer Griff); Mockup und Elementliste nachgezogen
- [ ] Mutationsprobe: je Befund rötet eine Verfälschung mindestens einen Test
- [ ] Bildprüfung Trip/drei Orte/ein Ort bei 1280 und 390 px, DE/EN ohne offenen Befund zu beiden Punkten; Text-Abgleich `--strict` ohne neue Abweichung
- [ ] Pull Request mit allen 6 CI-Checks grün, Auslieferung, Selbsttest Exit 0

## Known Limitations

- `hyphens: auto` hängt am `lang`-Attribut der Seite; fehlt es, fällt der Umbruch auf `break-word` zurück (kein Abschneiden, aber ohne Trennstrich).
- Die Trennstellen bestimmt der Browser; sie können je Browser leicht abweichen. Nachweis erfolgt mit Chromium.
- Bildabgleich auf Staging ist erst nach dem Push möglich; lokal gilt der Browser-Nachweis.
- Keine menschliche Sperre (override) und keine Gate-Konfigurationsänderung eingeplant.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Setzt die freigegebene Entscheidung #3283 B1 (Beispielwert vollständig) konsequent um und gleicht das Mockup daran an; der Griff bleibt der geteilte Baustein aus ADR-0024. Keine neue Grundsatzentscheidung.

## Changelog

- 2026-11-28: Initial spec created (Issue #3510)
