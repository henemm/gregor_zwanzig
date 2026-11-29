# Context: fix-3560-3561-wetter-feinschliff

Paket aus Abnahme #3009 Runde 2 (Bildprüfer, `docs/artifacts/abnahme-3009-abschluss/runde2/bildpruefer.md`).
Referenz-Mockup: `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` (Fassung 4).

## Request Summary

- **#3560:** In „Was steht wo“ (EinstellTabelle) trennen seit #3009 Runde 1 auch Hinweiszellen mit
  Trennstrich („nur Tages-/wert“, „Tele-/gram“, „keine ei-/gene Spalte“). Mockup trennt nur den
  Metriknamen (`.kx .kn{hyphens:auto}`); Marken (`.cutn`) und Kopf (`.kx.kxh`) ohne `hyphens` ⇒ Umbruch
  nur am Leerzeichen.
- **#3561:** Reiter Wetter am Handy (390 px, Orts-Vergleich): Metrik-Karten etwas niedriger/enger als
  Mockup, Beschreibungen unter „Einstellungen je Kanal“ etwas kleiner/enger.

## Related Files

| Datei | Relevanz |
|---|---|
| `frontend/src/lib/components/molecules/EinstellTabelle.svelte` | `hyphens: auto` an `.et-kopfzelle` (Z.185), `.et-name` (Z.207, gewollt), `.et-beispiel` (Z.236, #3510 gewollt, Mockup `.kex` ebenso), `.et-marke` (Z.279), Handy-Block `.et-marke, em[data-slot='haken-grund']` (Z.341) |
| `frontend/src/lib/components/atoms/Haken.svelte` | Grund-Text `em.hk-grund[data-slot=haken-grund]` („keine eigene Spalte“) |
| `frontend/src/lib/components/organisms/wetter-tab/MetrikZeile.svelte` | Metrik-Karte `.wt-zeile`; Handy-Container ≤700 px: Padding `--g-s-3 --g-s-4` (12/16) |
| `frontend/src/lib/components/molecules/Einstellungszeile.svelte` | Zeile unter „Einstellungen je Kanal“; Handy ≤899 px Padding 14/16, `small` 12,5 px |
| `frontend/src/lib/components/organisms/wetter-tab/WasStehtWoKarte.svelte` | rendert „Einstellungen je Kanal“ (`.wsw-sub`, Z.297) |
| `frontend/src/app.css` | Tokens (`--g-s-*`, `--g-size-*`), Basis-Schrift |

## Existing Patterns / Mockup-Werte (Fassung 4)

- Metrik-Karte `.mr`: `padding:12px 20px; gap:8px 18px`; Handy (≤760): Spalten `40px 1fr`, Padding bleibt
  12/20. `.bandwrap{gap:3px}`, `.ticks{height:14px}`, `.band{height:10px}`, `.why{font-size:12px;margin-top:4px}`,
  Zeilenhöhe aus `body{line-height:1.5}`.
- Live: `.wt-mitte{gap:var(--g-s-1)}`, `.wt-why{line-height:1.4}` (bewusst für 1280, AC-4 aus #2913),
  Handy-Padding 16 statt 20 seitlich.
- Einstellungszeile = Mockup `.lrow` (`padding:14px 20px`, `small 12.5px`, Zeilenhöhe 1,5); live Handy
  16 px seitlich.
- Silbentrennung: Mockup nur `.kx .kn` (Name) und `.kex` (Beispielwert). Marken `.cutn` am Handy:
  `font-size:9.5px; line-height:1.15; white-space:normal` ohne `hyphens`.

## Dependencies / Dependents

- EinstellTabelle wird auch auf `_design-system/einstelltabelle` gezeigt; Trip und Orte nutzen dieselbe
  Komponente (Code-Teilung Trip/Vergleich).
- Bestehende Tests: `fix2913_metrikliste_mockup.test.ts`, `was_steht_wo_karte.test.ts`,
  E2E `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts` (Ganzseitenbilder Mockup vs. Staging).
- Einstellungszeile wird breit genutzt (Zustellung, Warnungen/Radar, Alarm-ab-Kopf, Anpassen) — Änderung
  wirkt auf alle diese Stellen (gewollt, Mockup `.lrow` ist überall gleich).

## Risks

- `.wt-why` Zeilenhöhe 1,4 ist eine dokumentierte Abweichung für 1280 px (#2913 AC-4); Änderung nur im
  Handy-Container, sonst bricht die Toleranz bei 1280.
- Ohne `hyphens` könnte ein einzelnes langes Wort in der schmalen Handy-Spalte (45 px) überlaufen;
  `overflow-wrap: break-word` bleibt als Notbremse (bricht dann ohne Strich — AC von #3560 verlangt
  „kein Bruch mitten im Wort ohne Strich“; also prüfen, dass „Tageswert“, „Telegram“, „eigene“ in die
  Spalte passen).
- Bildprüfer-Angabe „~25 % niedriger“ ist Schätzung; Streifen-Vergleich zeigt eher 5–10 % je Karte.
  Genaue Ursache per Messung der berechneten Stile (Mockup vs. Staging) in der Analyse festlegen.

## Analysis

**Type:** Bugfix (#3560) + Gestaltungs-Angleich (#3561), reines CSS, kein Datenpfad.
**Messung:** `docs/artifacts/fix-3560-3561-wetter-feinschliff/messung-390.md` (Mockup vs. Staging, 390/1280, getComputedStyle).

### Befunde (Messung, Staging − Mockup)
- „Was steht wo“: Staging setzt `hyphens:auto` + `overflow-wrap:break-word` an Marken, Haken-Gründen, Kopfzellen;
  Mockup `manual`/`normal`. Einziger Bruch mitten im Wort ohne Strich: „Stundenw|ert“ (Haken-Grund, 390, 10px in 45px-Zelle;
  Mockup 9,5px, 52px breit, ragt aus der Zelle). Marken am Handy 10px statt Mockup 9,5px.
- Metrik-Karte Handy: Innenabstand seitlich 16 statt 20; Erklärtext Zeilenhöhe 16,8 statt 18 (1,4 statt 1,5),
  Abstand oben 0 statt 4 px. Titelblock 39,75 statt 42,75 (Folge der Zeilenhöhe).
- Einstellungen je Kanal (Handy): seitlich 16 statt 12 (Mockup 12 in dieser Karte, wie `.wsw-sub`), Titel→Beschreibung
  2 statt 4 px. Schrift 12,5px/18,75px gleich. Farbe Mockup ink-3, live ink-2 (höherer Kontrast, Leitprinzip
  „Hoher Kontrast gewinnt“ — bleibt).

### Affected Files (Change Type)
| Datei | Änderung |
|---|---|
| `frontend/src/lib/components/molecules/EinstellTabelle.svelte` | MODIFY: `hyphens:auto` + `overflow-wrap:break-word` an `.et-kopfzelle`, `.et-marke` und im Handy-Block (`.et-marke`, `em[data-slot=haken-grund]`) entfernen (→ `hyphens:manual`, `overflow-wrap:normal`); Handy-Schrift Marke/Grund `--g-size-9-5px`. `.et-name` und `.et-beispiel` behalten `hyphens:auto`. |
| `frontend/src/lib/components/organisms/wetter-tab/MetrikZeile.svelte` | MODIFY: `@container (max-width:700px)`: Padding `--g-s-3 --g-s-5`; `.wt-why` `line-height:1.5`, `margin-top:var(--g-s-1)`; 1280-Regel (AC-4 #2913, 1,4) bleibt. |
| `frontend/src/lib/components/molecules/Einstellungszeile.svelte` | MODIFY: Abstand Titel→Beschreibung 4 px (`--g-s-1`, Mockup `.lrow` überall). |
| `frontend/src/lib/components/organisms/wetter-tab/WasStehtWoKarte.svelte` | MODIFY: Handy (≤899) Einstellungszeilen in dieser Karte seitlich `--g-s-3` wie `.wsw-sub`. |
| Tests (`frontend/src/lib/components/**/__tests__/`, `node --test`) | CREATE: Verhaltens-/Stil-Test je AC (CSS-Regeln der Komponenten); E2E-Messung auf Staging in `/e2e-verify`. |

### Scope / Risk
4 Dateien, ~30 LoC CSS. Risiko niedrig (Darstellung). Einstellungszeile ist geteilt (Zustellung, Warnungen, Alarm-ab, Anpassen):
4 px statt 2 px Abstand ist dort ebenfalls Mockup-Wert. Haken-Grund „kein Stundenwert“ ragt am Handy wie im Mockup leicht aus
der 45-px-Zelle (Lücke 3 px) — mockupgetreu, kein Bruch im Wort.

### Technical Approach
Nur Tokens (`--g-s-*`, `--g-size-9-5px`), keine Rohwerte. Desktop-Werte unverändert lassen.

### Open Questions
Keine (Farbe ink-2 statt ink-3 ist durch das Kontrast-Leitprinzip entschieden).
