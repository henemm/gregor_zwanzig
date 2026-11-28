# Kontext und Analyse: fix-3510-wsw-umbruch-griffe (Issue #3510)

Teil von Epic #2913, Vorbedingung der Abnahme #3009. Befund des `mockup-bildpruefer` bei der Staging-Abnahme von #3438
(28.11., Reiter Wetter, 1280 px DE). Intake-Score 2 (Scope 1, Blast 0, Unsicherheit 1) → Kontext und Analyse in einem Dokument.

## Request Summary

1. **Zellumbruch (mittel):** In der Karte „Was steht wo“ brechen lange Beispielwerte in den Spalten Telegram und SMS
   mitten im Wort um („freundli / ch“, „Regenwahrsch / einlichkeit 70%“). Das Mockup Fassung 4 zeigt eine Zeile mit „…“.
2. **Ziehgriffe blasser (niedrig):** Gleiche Farbe #9a958a, Mockup ⋮⋮ als Schrift (12 px), Produkt SVG mit sechs Punkten (14 px).

## Related Files

| Datei | Rolle |
|---|---|
| `frontend/src/lib/components/molecules/EinstellTabelle.svelte` | Regel `.et-beispiel` (Z. ~228): `overflow-wrap: anywhere`, Kommentar „#3283 B1, keine Auslassungspunkte“ |
| `frontend/src/lib/components/shared/dnd/DragHandle.svelte` | Griff-Atom (ADR-0024), SVG 24er-viewBox, Kreise `r=1.6`; genutzt von EinstellTabelle, EditStagesPanelNew, CompareTabs, EtappenStrip |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | `.kex` (Z. 222) `white-space:nowrap;overflow:hidden;text-overflow:ellipsis`; Griff Z. 217/729 `⋮⋮` |
| `docs/context/einstellungen_neu/elementliste.json` | trägt `mockup_hash`; nach Mockup-Änderung mit `scripts/elementliste_aus_mockup.ts` neu erzeugen |
| `frontend/src/lib/components/organisms/__tests__/was_steht_wo_karte.test.ts` Z. 528–533 | prüft: `.et-beispiel` ohne `text-overflow: ellipsis` (doc-compliance) |
| `frontend/e2e/was-steht-wo-bildabgleich.staging.spec.ts` | Aufnahmen Mockup/Staging der Karte, 3 Kontexte × DE/EN, 1280 px |
| `docs/specs/modules/fix_3283_was_steht_wo_optik.md` | **B1/AC-1:** „jeder Beispielwert steht vollständig da, ohne ‚…‘“ (frühere Entscheidung) |

## Existing Patterns / frühere Entscheidungen

- #3283 B1 (Spec freigegeben, umgesetzt): Beispielwert immer vollständig, kein „…“; Kanalspalten ≥150 px. Das Mockup
  wurde damals in `.kex` nicht nachgezogen; daher steht dort weiterhin `ellipsis`. Konflikt Mockup ↔ freigegebene Spec.
- Am Handy (<1200 px) sind Beispielwerte ausgeblendet (Produkt und Mockup `.kex{display:none}`); Punkt 1 betrifft nur ≥1200 px.
- `<html lang="%lang%">` setzt die Nutzersprache → Silbentrennung per CSS `hyphens: auto` wirkt sprachrichtig.

## Messungen (28.11., lokal, Playwright-Chromium)

- **Silbentrennung:** 70 px breiter Block, 11 px Mono, `hyphens:auto; overflow-wrap:break-word`:
  DE „Regenwahr- / schein- / lichkeit / 70% / freundlich“, EN „precipita- / tion / probabi- / lity“. Headless-Chromium trennt DE und EN.
- **Griff-Tinte** (Pixel dunkler als L=200, Fläche 40×30):
  bei DSF 1: Mockup ⋮⋮ 12 px = 24 px, Produkt r=1.6 = 12 px, r=2.2 = 28 px. Bei DSF 6: Mockup 432, Produkt r=1.6 564, r=2.2 1128.
  Ursache des blassen Eindrucks bei 1280 px/DSF 1: Punktdurchmesser 1,9 px wird kantengeglättet und verschwimmt; die
  Schrift-Punkte des Mockups sitzen pixelgenau. Ein größerer Radius bringt die Deckung bei DSF 1 auf Mockup-Niveau.

## Analyse / Entscheidungen (Tech Lead)

**Punkt 1 → Mockup an die Produktentscheidung angleichen, Produkt-Umbruch verbessern.**
Die freigegebene Entscheidung #3283 B1 (vollständiger Beispielwert, Datenwahrheit: der Nutzer sieht, was im Kanal steht)
bleibt; sie wird nicht still zurückgenommen. Der eigentliche Mangel ist der Wortbruch an beliebiger Stelle
(`overflow-wrap:anywhere`). Neu: `.et-beispiel` mit `hyphens:auto` und `overflow-wrap:break-word` → Umbruch an Leerzeichen
und Silbengrenzen mit Trennstrich, nur im Notfall (Wort ohne Trennstelle länger als die Zelle) hart. Das Mockup `.kex`
bekommt dieselbe Regel (kein `nowrap`/`ellipsis`), Elementliste neu erzeugen (`mockup_hash`).
Verworfen: einzeilig mit „…“ (widerspricht #3283 AC-1, versteckt Information; Tooltip am Handy nicht erreichbar).

**Punkt 2 → Produkt angleichen, im geteilten Atom.**
`DragHandle` Kreisradius 1.6 → ca. 2.2 (Wert in der Umsetzung so wählen, dass die Deckung bei DSF 1 ≥ Mockup und höchstens
etwa +30 % darüber liegt). Gilt für alle vier Nutzer des Atoms (ein Griff-Baustein, ADR-0024); stärkerer Griff entspricht dem
Leitprinzip hoher Kontrast. Farbe bleibt `--g-ink-4`, Größe 14 px, Tippfläche unverändert.

## Dependencies / Dependents

- DragHandle-Nutzer: EinstellTabelle (Was steht wo), EditStagesPanelNew, CompareTabs, EtappenStrip → nur optische Wirkung.
- Tests: `etappen_strip_sortierbaustein.test.ts`, `einstell_tabelle.test.ts`, `was_steht_wo_karte.test.ts` (Regel-Prüfung).
- Abgleich `elementliste:abgleich --scope wetter --strict` DE/EN; Bildprüfer Trip/Orte/ein Ort, 1280 und 390 px.

## Risks

- `hyphens:auto` hängt am `lang`-Attribut; fehlt es in einer Ansicht, fällt der Umbruch auf `break-word` zurück (kein Abschneiden).
- Mockup-Änderung ändert `mockup_hash` → Elementliste neu erzeugen, sonst roter Abgleich.
- CSS-Wirkung ist im Server-Render nicht beobachtbar → Verhaltensnachweis im echten Browser (Playwright, gerenderte Zeilenumbrüche).

## Analysis

**Type:** Feature-Änderung (Optik, Angleichung Mockup ↔ Produkt), kein Datenpfad.

| Datei | Change | Grund |
|---|---|---|
| `frontend/src/lib/components/molecules/EinstellTabelle.svelte` | MODIFY | `.et-beispiel`: `hyphens:auto`, `overflow-wrap:break-word` statt `anywhere`; Kommentar mit #3510 |
| `frontend/src/lib/components/shared/dnd/DragHandle.svelte` | MODIFY | Kreisradius 1.6 → ~2.2 |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | MODIFY | `.kex` ohne `nowrap/overflow/ellipsis`, mit `hyphens:auto;overflow-wrap:break-word` |
| `docs/context/einstellungen_neu/elementliste.json` | REGENERATE | neuer `mockup_hash` |
| `frontend/e2e/*` (neue lokale Browser-Prüfung) | CREATE | Umbruch nur an Leerzeichen/Silben, Griff-Deckung ≥ Mockup |
| `frontend/src/lib/components/organisms/__tests__/was_steht_wo_karte.test.ts` | MODIFY | Regel-Prüfung `.et-beispiel` (kein `anywhere`, `hyphens:auto`) ergänzen |

**Scope/Risk:** ~4 Produkt-/Mockup-Dateien, < 30 LoC Produktcode; Risiko niedrig (reine Darstellung; Griff-Atom an 4 Stellen,
nur stärkere Punkte). Keine Bestandstests schreiben `r=1.6` oder `anywhere` fest (Suche 28.11.).

**Technical Approach:** siehe „Analyse / Entscheidungen“ oben. Nachweis im echten Browser: Karte rendern (lokaler E2E-Stack
oder Staging), für jede `et-beispiel`-Zelle prüfen, dass jede Zeilengrenze an Leerzeichen oder nach einem Trennstrich liegt
(Range-Rects je Zeichen), und die Griff-Deckung bei DSF 1 gegen das Mockup-Glyph messen.

**Open Questions:** keine. Punkt 1 folgt der freigegebenen Entscheidung #3283 B1 (kein „…“); keine Produktfrage offen.

## Stand Phase 5 (RED) — Hinweise für die Umsetzung

- RED-Lauf gegen Staging (alter Stand): `cd frontend && set -a && . /home/hem/gregor_zwanzig/.claude/validator.env && . /home/hem/gregor_zwanzig_staging/.env && set +a && npx playwright test --config playwright.3510-wsw-umbruch-griff.staging.config.ts` → U-1, U-3, G-1 rot; U-2, U-4 grün. Im Worktree ist `frontend/node_modules` ein Symlink auf den Hauptordner (nicht einchecken).
- Regel-Test: `npm test -- src/lib/components/organisms/__tests__/was_steht_wo_karte.test.ts` (Test 3 rot).
- Umsetzung: `.et-beispiel` → `hyphens: auto; overflow-wrap: break-word`; DragHandle `r` so wählen, dass G-1 (≥24 px, ≤32 px bei DSF 1) passt (r=2.2 gemessen 28 px); Mockup `<html lang="de">` und `.kex` ohne nowrap/overflow/ellipsis mit derselben Umbruchregel; danach Elementliste neu erzeugen (`scripts/elementliste_aus_mockup.ts`). Grün-Nachweis erst nach Push gegen Staging (Staging-Bildabgleich + `mockup-bildpruefer`, AC-5).
