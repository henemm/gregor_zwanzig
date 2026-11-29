---
entity_id: fix_3560_3561_wetter_feinschliff
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: draft
version: "1.0"
workflow: fix-3560-3561-wetter-feinschliff
tags: [frontend, wetter-reiter, einstelltabelle, abnahme-3009, darstellung]
---

# Feinschliff Wetter-Reiter: Silbentrennung "Was steht wo" (#3560) und Handy-Abstaende (#3561)

## Approval

- [ ] Approved

## Purpose

Der Reiter Wetter soll am Handy (390 px) und am Desktop (1280 px) dem freigegebenen Mockup (Fassung 4) entsprechen. Hinweistexte in "Was steht wo" duerfen nicht mehr per Silbentrennung zerrissen werden (nur der Metrikname und der Beispielwert trennen), und die Metrik-Karten sowie die Zeilen unter "Einstellungen je Kanal" bekommen am Handy die Abstaende des Mockups. Rein Darstellung (CSS), Paket aus Abnahme #3009 Runde 2.

## Source

- **File:** `frontend/src/lib/components/molecules/EinstellTabelle.svelte` (Hauptdatei fuer #3560)
- **Identifier:** CSS-Regeln `.et-kopfzelle`, `.et-marke`, Handy-Block `.et-marke, em[data-slot='haken-grund']`; weiter `.wt-zeile` / `.wt-why` (MetrikZeile), `.ez` (Einstellungszeile), `.wsw-sub` (WasStehtWoKarte)

> **Schicht:** ausschliesslich Frontend (SvelteKit, `frontend/src/...`). Kein Go-, kein Python-Code betroffen.
>
> **Trip/Ortsvergleich-Teilung:** Alle betroffenen Bausteine (EinstellTabelle, MetrikZeile, Einstellungszeile, WasStehtWoKarte) sind bereits gemeinsamer Code fuer `context="route"` und `context="vergleich"`. Es entsteht keine neue Komponente und kein einseitiger Code; die Aenderung wirkt in Trip und Orts-Vergleich identisch.
>
> **Mandantentrennung:** Nicht relevant. Es werden keine Nutzerdaten gelesen, geschrieben oder bewegt, kein Endpoint beruehrt (rein Darstellung). Ein Zwei-Nutzer-Test entfaellt daher begruendet.
>
> **Kanaele:** Kein Briefing- oder Alarm-Inhalt betroffen (E-Mail, Telegram, SMS, Premium-SMS unveraendert); nur die Darstellung der Einstellungsoberflaeche im Browser.

## Estimated Scope

- **LoC:** ca. 30 CSS plus ca. 80 Test
- **Files:** 4 geaendert, 1 bis 2 Testdateien neu
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/src/app.css` | Design-Tokens | `--g-s-1`, `--g-s-3`, `--g-s-5`, `--g-size-9-5px`: nur Tokens, keine Rohwerte |
| `frontend/src/lib/components/atoms/Haken.svelte` | Komponente | Haken-Grund `em[data-slot=haken-grund]` ("keine eigene Spalte", "kein Stundenwert"), nur gelesen |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | Referenz | Sollwerte (`.cutn`, `.kx .kn`, `.mr`, `.lrow`) |
| `fix2913_metrikliste_mockup.test.ts` | bestehender Test | 1280-Zeilenhoehe 1,4 (#2913 AC-4) muss gruen bleiben |
| `was_steht_wo_karte.test.ts` | bestehender Test | darf nicht brechen |
| `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts` | bestehender E2E | Ganzseitenvergleich Mockup gegen Staging |
| `docs/artifacts/fix-3560-3561-wetter-feinschliff/messung-390.md` | Messung | Ist/Soll je Groesse |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/components/molecules/EinstellTabelle.svelte` | MODIFY | `hyphens:auto` und `overflow-wrap:break-word` von `.et-kopfzelle`, `.et-marke` und vom Handy-Block (`.et-marke`, `em[data-slot='haken-grund']`) entfernen (Umbruch nur am Leerzeichen); Handy-Schrift Marke/Grund auf `--g-size-9-5px`. `.et-name` und `.et-beispiel` behalten `hyphens:auto`. |
| `frontend/src/lib/components/organisms/wetter-tab/MetrikZeile.svelte` | MODIFY | Im `@container (max-width:700px)`: Padding `--g-s-3 --g-s-5`; `.wt-why` Zeilenhoehe 1,5 und `margin-top: var(--g-s-1)`. Regel fuer 1280 px (1,4) bleibt. |
| `frontend/src/lib/components/molecules/Einstellungszeile.svelte` | MODIFY | Abstand Titel zu Beschreibung 4 px (`--g-s-1`), in allen Verwendungen. |
| `frontend/src/lib/components/organisms/wetter-tab/WasStehtWoKarte.svelte` | MODIFY | Handy (bis 899 px): Einstellungszeilen in dieser Karte seitlich `--g-s-3` (12 px) wie der Zwischentitel `.wsw-sub`. |
| `frontend/src/lib/components/molecules/__tests__/fix3560_hinweise_ohne_silbentrennung.test.ts` | CREATE | `node --test`: CSS-Regeln EinstellTabelle (#3560) |
| `frontend/src/lib/components/organisms/wetter-tab/__tests__/fix3561_handy_abstaende.test.ts` | CREATE | `node --test`: CSS-Regeln MetrikZeile, Einstellungszeile, WasStehtWoKarte (#3561) |

### Estimated Changes

- Files: 6 (4 Code, 2 Test)
- LoC: +110/-12

## Implementation Details

Nur Design-Tokens, keine Rohwerte. Desktop-Werte (1280 px) bleiben unveraendert, ausser den Hinweiszellen (keine Trennung mehr).

1. **#3560:** In EinstellTabelle faellt die automatische Silbentrennung an Kopfzellen, Marken und Haken-Gruenden weg (Zustand wie Mockup: `hyphens: manual`, `overflow-wrap: normal`). Metrikname (`.et-name`) und Beispielwert (`.et-beispiel`, #3510) trennen weiter mit Strich. Am Handy gilt fuer Marken und Gruende 9,5 px. Ein Umbruch erfolgt damit nur am Leerzeichen oder an einem im Text stehenden Bindestrich ("3-Tages-/Ausblick" bleibt erlaubt). Die Messung zeigt, dass "Tageswert", "Telegram", "eigene" in die schmale Handy-Spalte (45 px) passen; "kein Stundenwert" ragt wie im Mockup leicht ueber die Zelle, bricht aber nicht im Wort.
2. **#3561 Metrik-Karte (Container bis 700 px):** seitlicher Innenabstand 20 px statt 16 px; Erklaertext Zeilenhoehe 18 px (1,5) statt 16,8 px und 4 px Abstand nach oben. Die Zeilenhoehe 1,4 bei 1280 px (#2913 AC-4) bleibt.
3. **#3561 Einstellungszeile:** Titel zu Beschreibung 4 px statt 2 px (Mockup `.lrow`). In "Was steht wo" am Handy 12 px seitlich statt 16 px.
4. **Bewusst unveraendert:** Beschreibungsfarbe bleibt `ink-2` (Mockup ink-3). Begruendung: Leitprinzip "Hoher Kontrast = Lesbarkeit" (WCAG-AA, PO-bestaetigt 2026-05-25).

## Expected Behavior

- **Input:** Reiter Wetter (Trip und Orts-Vergleich) bei 1280 px und 390 px Fensterbreite.
- **Output:** Hinweise in "Was steht wo" ohne Silbentrennung; Metrik-Karten und Kanal-Einstellungszeilen am Handy mit Mockup-Abstaenden.
- **Side effects:** Die geteilte Einstellungszeile (Zustellung, Warnungen/Radar, Alarm-ab, Anpassen) hat ueberall 4 px zwischen Titel und Beschreibung (Mockup-konform).

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht mit `node --test` (kein Vitest), Pruefung der tatsaechlichen CSS-Regeln der Komponenten, kein Mock-Theater. Layout ist im Server-Render nicht messbar; die Stil-Regeln werden wie bei #2913 (`fix2913_metrikliste_mockup.test.ts`) gegen die echten CSS-Quellen geprueft und als `doc-compliance-test` markiert. Der Verhaltensnachweis (Silbentrennung, Abstaende im Browser) ist die Staging-Messung unten in `/e2e-verify`. Rot vor der Umsetzung, weil der Ist-Stand `hyphens:auto` und die alten Abstaende hat.

- [ ] Test 1: GIVEN EinstellTabelle-CSS / WHEN die Regeln fuer `.et-kopfzelle`, `.et-marke` und `em[data-slot='haken-grund']` (auch im Handy-Block) ausgewertet werden / THEN setzt keine davon `hyphens: auto` oder `overflow-wrap: break-word`.
- [ ] Test 2: GIVEN EinstellTabelle-CSS / WHEN `.et-name` und `.et-beispiel` ausgewertet werden / THEN behalten beide `hyphens: auto`.
- [ ] Test 3: GIVEN der Handy-Block / WHEN die Schrift fuer Marke und Haken-Grund gelesen wird / THEN ist es das Token `--g-size-9-5px`.
- [ ] Test 4: GIVEN MetrikZeile-CSS / WHEN der Container-Block bis 700 px gelesen wird / THEN ist das Padding `var(--g-s-3) var(--g-s-5)` und `.wt-why` hat `line-height: 1.5` und `margin-top: var(--g-s-1)`.
- [ ] Test 5: GIVEN MetrikZeile-CSS / WHEN die Basisregel fuer `.wt-why` gelesen wird / THEN bleibt `line-height: 1.4` (Regression #2913 AC-4).
- [ ] Test 6: GIVEN Einstellungszeile-CSS / WHEN der Abstand zwischen Titel und Beschreibung gelesen wird / THEN ist er `var(--g-s-1)`.
- [ ] Test 7: GIVEN WasStehtWoKarte-CSS / WHEN der Handy-Block (bis 899 px) gelesen wird / THEN ist der seitliche Padding der Einstellungszeilen `var(--g-s-3)`.
- [ ] Test 8: GIVEN alle geaenderten Regeln / WHEN nach Rohwerten (px) in den neuen Deklarationen gesucht wird / THEN werden nur Tokens verwendet.

### E2E-Messung (Staging, `/e2e-verify`)

Playwright gegen `https://staging.gregor20.henemm.com` mit Pruefkonto (`getComputedStyle`, `getBoundingClientRect`, Zeilenzaehlung), je Trip und Orts-Vergleich, Fenster 1280 und 390 px. Messwerte werden mit der Mockup-Messung in `messung-390.md` verglichen.

## Acceptance Criteria

- **AC-1:** Given der Reiter Wetter eines Orts-Vergleichs oder Trips mit der Tabelle "Was steht wo" bei 390 px und bei 1280 px / When die Hinweise (Marken "nur Tageswert" und "passt nicht mehr", Haken-Gruende "keine eigene Spalte" und "kein Stundenwert", Kopfzellen wie "Telegram") gerendert werden / Then bricht keiner dieser Texte mitten im Wort ab, der Umbruch erfolgt nur am Leerzeichen oder an einem im Text stehenden Bindestrich, und die berechnete Silbentrennung (`hyphens`) dieser Zellen ist nicht `auto`.
  - Test: Playwright auf Staging bei 390 und 1280 px: je Hinweiszelle `getComputedStyle` (`hyphens`, `overflow-wrap`) und Zeilenaufteilung pruefen, dass kein Zeilenende innerhalb eines Wortes ohne Strich liegt (kein "Stundenw|ert", "Tele|gram", "ei|gene").

- **AC-2:** Given dieselbe Tabelle "Was steht wo" / When der Metrikname (z. B. ein langer Name in der Metrik-Spalte) und der Beispielwert umbrechen muessen / Then trennen diese beiden weiterhin automatisch mit Trennstrich wie im Mockup.
  - Test: Playwright auf Staging: `getComputedStyle(.et-name).hyphens` und `getComputedStyle(.et-beispiel).hyphens` sind `auto`; ein zu langer Metrikname bricht an einer Silbengrenze mit Strich.

- **AC-3:** Given die Tabelle "Was steht wo" in einem 390-px-Fenster / When die Marken ("nur Tageswert", "passt nicht mehr") und die Haken-Gruende gemessen werden / Then haben sie Schriftgroesse 9,5 px wie im Mockup, und die Kopfzellen bleiben bei 9,5 px.
  - Test: Playwright auf Staging bei 390 px: `getComputedStyle(...).fontSize` aller `.et-marke` und `em[data-slot='haken-grund']` ist `9.5px`.

- **AC-4:** Given eine Metrik-Karte im Reiter Wetter am Handy (Container bis 700 px, Fenster 390 px) / When ihr Innenabstand und ihr Erklaertext gemessen werden / Then betraegt der seitliche Innenabstand 20 px, der Erklaertext hat Zeilenhoehe 18 px (Faktor 1,5) und 4 px Abstand nach oben.
  - Test: Playwright auf Staging bei 390 px: fuer Temperatur und Wind `getComputedStyle(.wt-zeile)` (`paddingLeft`/`paddingRight` = 20px) und `getComputedStyle(.wt-why)` (`lineHeight` = 18px, `marginTop` = 4px).

- **AC-5:** Given dieselbe Metrik-Karte bei 1280 px Fensterbreite / When der Erklaertext gemessen wird / Then bleibt die Zeilenhoehe beim Faktor 1,4 (Festlegung #2913 AC-4) und die Karte aendert sich gegenueber dem bisherigen Stand nicht.
  - Test: Playwright auf Staging bei 1280 px: `getComputedStyle(.wt-why).lineHeight` entspricht 1,4 mal der Schriftgroesse; bestehender Test `fix2913_metrikliste_mockup` bleibt gruen.

- **AC-6:** Given eine Einstellungszeile mit Titel und Beschreibung (z. B. "E-Mail: Format", "Telegram: Kurzstil" unter "Einstellungen je Kanal") / When der Abstand zwischen Titel und Beschreibung gemessen wird / Then betraegt er bei 390 und bei 1280 px 4 px.
  - Test: Playwright auf Staging: Abstand zwischen Unterkante des Titels und Oberkante der Beschreibung per `getBoundingClientRect` ist 4 px bei beiden Fensterbreiten.

- **AC-7:** Given die Karte "Was steht wo" mit "Einstellungen je Kanal" in einem 390-px-Fenster / When der seitliche Innenabstand der Einstellungszeilen gemessen wird / Then betraegt er 12 px und fluchtet mit dem Zwischentitel; die Beschreibungsfarbe bleibt die kontrastreiche `ink-2` (kein Wechsel auf das hellere `ink-3`).
  - Test: Playwright auf Staging bei 390 px: `paddingLeft`/`paddingRight` der Zeilen in `.wsw-sub`-Umgebung = 12px, linke Kante gleich der des Zwischentitels; Farbe der Beschreibung ist `rgb(69, 67, 61)`.

- **AC-8:** Given Trip-Editor und Orts-Vergleich-Editor / When AC-1 bis AC-7 jeweils in beiden Editoren gemessen werden / Then liefern beide dieselben Werte, weil die Bausteine gemeinsam genutzt werden.
  - Test: Playwright auf Staging: dieselbe Messreihe in einem Trip und in einem Orts-Vergleich des Pruefkontos, Werte identisch.

## Definition of Done

- AC-1 bis AC-8 erfüllt, Kern-Tests (node --test) grün, alle CI-Checks grün.
- Staging-Messung (Playwright, Trip und Orts-Vergleich, 390 und 1280 px) gegen `messung-390.md` grün, Bildprüfer-Vergleich ohne neue Abweichung.
- Ausgeliefert nach Produktion, Selftest grün, Issues #3560 und #3561 mit Ergebnis-Kommentar geschlossen.

## Known Limitations

- Der Haken-Grund "kein Stundenwert" ragt bei 390 px wie im Mockup leicht aus der 45-px-Zelle (mockupgetreu, kein Bruch im Wort).
- Beschreibungsfarbe weicht bewusst vom Mockup ab (`ink-2` statt `ink-3`, Kontrast-Leitprinzip).
- Die Hoehe einzeiliger Beschreibungen (Mockup inline, live Block) ist nicht Teil dieses Auftrags.
- Gesamt-Kartenhoehe ist Folge der Einzelwerte; es gibt keine eigene Hoehenvorgabe.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reiner Angleich an das freigegebene Mockup innerhalb bestehender Komponenten und Tokens. Keine neue Entscheidung ueber Kanaele, Provider, Datenmodell, Auth oder Test-/Deploy-Strategie; die bewusste Abweichung bei der Farbe folgt dem bestehenden Design-Leitprinzip.

## Changelog

- 2026-11-29: Initial spec created (Issues #3560, #3561, Abnahme #3009 Runde 2)
