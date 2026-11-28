# Context: s3b-3030-3495-zustellung-rest

Paket der letzten offenen Sub-Issues der Scheibe S3b (#2795, Epic #2791 „Einstellungen neu"):
- **#3030** Reiter Zustellung: Rest-Befunde der Bildprüfung (Runde 2, 15.11.)
- **#3495** Orts-Vergleich-Hub: toter Feldsatz `wizardState` samt Hydrations-Effekten zurückbauen (+ Render-Test für `enqueueHubWrite`-Durchreichung, Adversary-F001 aus #3022)

Bündelung nach PO-Regel „kleine verwandte Issues in einem Durchlauf" (gleicher Bereich: Reiter Zustellung / Orte-Hub).
#2795 selbst bleibt Sammel-Issue; schließen erst, wenn beide Kinder zu sind (Abschlusskriterium: alle Sub-Issues geschlossen).

## Request Summary

### #3030 — sieben Befunde (alle niedrig)
| # | Befund | Erster Verdacht |
|---|---|---|
| B1 | Einblendung „Gespeichert" ragt rechts über den Kartenrand (Desktop, Trip+Orte) | `lib/components/ui/SaveIndicator.svelte`, Einbettung im Hub-Kopf |
| B2 | Aktiver Reiter orange statt dunkel unterstrichen (Mockup) | geteilte Reiterleiste; mit #2913 abstimmen (Fassung 4 prüfen, evtl. Mockup ist veraltet) |
| B3 | Handy: Seitenrand ~30 px statt 16 px | `ZustellungTab.svelte` hat mobil schon `--g-s-4`; Rand kommt evtl. aus dem Hub-Container (doppelt) |
| B4 | Uhrzeitfelder „07 : 00" mit Leerzeichen | `lib/components/molecules/UhrzeitFeld.svelte` (bits-ui TimeField, Literal-Segment) — geteilt mit Etappen/Stille Stunden/Wetter |
| B5 | Mockup-Handyfassung der Kanal-Tabelle zeigt nur Kanal/Briefing; live bewusst zweizeilig | Mockup nachziehen (docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html), kein Code |
| B6 | Sperrgrund doppelt (rote Hinweiszeile + „gesperrt: …" in Alarme-Zelle) | `organisms/zustellung-tab/KanalTabelle.svelte:89-111`, `zustellungModell.ts` (`grund` vs. `alarmSperre`) |
| B7 | Gesperrter Zustand im Mockup nicht gezeichnet | Mockup-Zustand „Konto mit Lücken" ergänzen, kein Code |

Einige Befunde sind seit 15.11. evtl. schon behoben (S3b-Folgearbeit #3122/#3036/#3419). Analyse muss den Ist-Stand je Befund gegen Staging/Mockup Fassung 4 feststellen.

### #3495 — Rückbau
`CompareTabs.svelte` (928 Z.) befüllt `wizardState` (Z. 364) über Effekte `idealwerteHydrated`, `versandHydrated`, `alarmeHydrated`, `wetterMetrikenHydrated`, `layoutHydrated` (Z. 365–562). Kein Reiter liest mehr daraus: `WetterTab`/`ZustellungTab` bekommen nur `preset`, `saveController`, `enqueueHubWrite`, `onCompareUpdate` (Z. 778–808). `hydrateWetterAlarmFelder(wizardState, …)` in `uebernehmeWetterAntwort` (Z. 413).
Helfer: `compare/compareHubHydration.ts` (138 Z.: `hydrateHubFieldsFromPreset`, `hydrateAlarmFieldsFromPreset`, `hydrateWetterAlarmFelder`), `shared/versandVergleichSpeicherung.ts` (`hydrateVersandFieldsFromPreset`), `hydrateWeatherMetricsFromPreset`/`hydrateDayWindowFromPreset`/`hydrateLayoutFieldsFromPreset`, `compareFeldsatzStandard`, `wetterMetrikenHydrationAbgeschlossen`.
Pflicht vor dem Löschen: für jeden Helfer weitere Aufrufer suchen (Trip-Editor, compare-new, Anlegen #3333).

## Related Files
- `frontend/src/lib/components/compare/CompareTabs.svelte`, `compareHubHydration.ts`
- `frontend/src/lib/components/shared/versandVergleichSpeicherung.ts`, `alarmeVergleichSpeicherung.ts`
- `frontend/src/lib/components/shared/zustellung-tab/ZustellungTab.svelte`, `zustellungModell.ts`
- `frontend/src/lib/components/organisms/zustellung-tab/{KanalTabelle,BriefingZeiten,StilleStunden,LaufzeitKarte}.svelte`
- `frontend/src/lib/components/molecules/UhrzeitFeld.svelte`, `ui/SaveIndicator.svelte`
- Mockup: `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html`

## Tests, die nur noch Effekte bewachen (Kandidaten zum Entfernen, #3495)
- `shared/__tests__/s3a2794_flush_hydration_kette.test.ts`
- `compare/__tests__/compare_versand_hydration_unter_wetter_metriken.test.ts`
- `compare_wetter_reiter_hydration_nach_preset_sync_3298` (Ort suchen)
- weitere Treffer auf `wizardState`/`Hydrated`: `fix_3061_hub_hydrierer`, `fa3_alarme_ueberschreibt_wetter_nicht`, `totcode_rueckbau_speicherweg`, `compare_hub_uebernimmt_serverantwort_als_basis`, `compare_retry_reiterwechsel_eingabe_bleibt`, `compare_uebersicht_liest_lebenden_stand`, `s3a2794_zustellung_vergleich_mount_hydration`, `hub_reiter_gemeinsame_aufloesung`, `alarme_tab_catalog_prop_structure`, `infobox_nur_beim_anlegen`, `vergleich_anlegen_alarme_createmode_3333` — je prüfen, ob sie Verhalten (behalten/anpassen) oder nur Effekte (entfernen) prüfen.

## Existing Patterns
- Frontend-Tests laufen über `node --test` (kein Vitest).
- Trip/Vergleich-Code-Teilung: Zustellung ist ein geteilter Reiter (`context="route"|"vergleich"`) — Fixes an B1/B3/B4/B6 wirken auf beide.
- Oberflächen-Scheibe endet mit Soll/Ist-Bild an den PO (ADR-0112, Memory „jede Scheibe endet mit Bild").

## Dependencies / Dependents
- `UhrzeitFeld` ist geteilt (Etappen, Briefing-Zeiten, Stille Stunden, Wetter-Tagesfenster) → B4-Fix wirkt überall; erwünscht (gleiche Mockup-Schreibweise).
- Reiterleiste geteilt mit Trip-Hub (#2913) → B2 betrifft alle Reiter.

## Risks
- #3495: ein Helfer hat doch einen Leser (z. B. Anlege-Seite) → Regression. Gegenmittel: Aufrufer-Suche je Symbol, Serialisierungs-Render-Test (Zustellung + Hub-Queue).
- Metrik-Katalog-Abruf beim Öffnen fällt weg → prüfen, dass Wetter-Reiter seinen Katalog selbst lädt.
- B2 kann eine PO-Designentscheidung sein (Akzent orange vs. dunkel); erst gegen Fassung 4 und #2913 prüfen.
- B5/B7 sind Mockup-Änderungen (Doku), keine Code-Änderung.

## Analysis

**Type:** Feature/Rework (UI-Feinschliff + Totcode-Rückbau), Frontend-only.

### #3030 — Ist-Stand je Befund (Analyse 2026-11-28)
| # | Stand | Entscheidung Tech Lead |
|---|---|---|
| B1 Speicherhinweis ragt über Kartenrand | besteht, ist aber gewollt: `ui/SaveIndicator.svelte:60-65` `position: fixed` unten rechts, ADR-0123 (17.11., nach dem Befund vom 15.11.) nimmt Überdeckung ausdrücklich in Kauf | **keine Änderung**, Verweis ADR-0123 im Issue |
| B2 Reiter orange unterstrichen | kein Befund: Mockup Fassung 4 Z. 70 `.tab.on{border-bottom-color:var(--g-accent)}` = orange, Text dunkel; live `mobile/MTabBar.svelte:124,140` gleich; design_system.md:73, rework_2837_s1_hub_kopf.md:43 | **keine Änderung** |
| B3 Handy-Seitenrand 32 statt 16 px | besteht: `routes/+layout.svelte:273` `<main px-4>` (16) + `ZustellungTab.svelte:126` seitlich `--g-s-4` (16). Gleiche Doppelung in `shared/hub-reiterflaeche/HubReiterflaeche.svelte:27` (`20px 16px 48px`, Übersicht/Orte/Etappen). Wetter-Reiter hat sie schon nicht (`WetterTabInhalt.svelte:407` `padding: var(--g-s-4) 0 …`) = Vorbild | **ändern**: mobil seitlich 0 in ZustellungTab und HubReiterflaeche (alle Hub-Reiter gleich 16 px). Anlege-Editoren (TripNewEditor/CompareNewEditor mounten ZustellungTab) gegenprüfen |
| B4 „07 : 00“ | besteht: `molecules/UhrzeitFeld.svelte:93-97` Padding auf allen Segmenten inkl. Literal; mobil `:106-115` `min-width: var(--g-s-6)` + zentriert für hour/minute → Lücke | **ändern**: Literal ohne Padding, hour/minute ohne zentrierte Mindestbreite (Tippziel über Höhe/Padding halten). Wirkt auf alle Nutzer (Briefing-Zeiten, Stille Stunden, Tagesfenster, Etappen) — erwünscht |
| B5 Mockup-Handyfassung Kanal-Tabelle | Mockup hat nur Desktop-Tabelle mit Querscroll (Z. 152-153, 770); live gestapelt zweizeilig (`KanalTabelle.svelte:258-310`) bewusst (Kanal-Parität) | **Mockup nachziehen**: `@media (max-width:760px)` für `.kt` gestapelt wie live; README-Vermerk; Elementliste neu erzeugen (`scripts/elementliste_aus_mockup.ts`), Mockup-lesende Tests laufen lassen |
| B6 Sperrgrund doppelt | behoben durch #3437 (`zustellungModell.ts:88-107`: gleicher Text ⇒ Zelle nur „gesperrt“), deckt sich mit Mockup Z. 750-752 | **keine Änderung**, Beleg-Test `feat3202_kanalzeile_mockup.test.ts` |
| B7 Zustand „Konto mit Lücken“ fehlt im Mockup | behoben: Mockup Z. 263 Schalter `data-zst="luecken"`, Z. 379-386 | **keine Änderung** |

### #3495 — Rückbau (Analyse 2026-11-28)
- `wizardState` (CT:364) und Flags sind reine Schreib-Senken; Leser nur Effekt-Guards (388, 426, 483, 535, 560), Reset im Preset-Sync (CT:666-670), `wetterMetrikenLayoutHydrationBereit` (CT:505) ohne Leser, `alarmeCatalog/alarmeRegister/alarmeCatalogMitNamen` (CT:463-467) ohne Leser.
- Löschbar ohne weitere Produktiv-Aufrufer: `hydrateWetterAlarmFelder` (compareHubHydration.ts), `wetterMetrikenHydrationAbgeschlossen` (weatherMetricsCompareSave.ts:82); `hydrateWeatherMetricsFromPreset` prüfen.
- Bleiben (Leser in `compare-new/compareNewVorlage.ts`, CompareNewEditor, compareEditorSave): `hydrateHubFieldsFromPreset`, `hydrateAlarmFieldsFromPreset`, `hydrateVersandFieldsFromPreset`, `hydrateDayWindowFromPreset`, `hydrateLayoutFieldsFromPreset`, `compareFeldsatzStandard`, `compareMetricCatalogLoader`.
- Tests entfernen (nur Effekt-Bewachung): `compare_versand_hydration_unter_wetter_metriken`, `compare_wetter_reiter_hydration_nach_preset_sync_3298`, `wetter_metriken_hydration_vollstaendig_vor_baseline`, `fa3_alarme_ueberschreibt_wetter_nicht`; Teilkürzung: `s3a2794_flush_hydration_kette`, `s3a2794_zustellung_vergleich_mount_hydration` (auf activeTab), `fix_3061_hub_hydrierer`, `compare_retry_reiterwechsel_eingabe_bleibt`, `compare_hub_uebernimmt_serverantwort_als_basis`, `totcode_rueckbau_speicherweg`, `compare_uebersicht_liest_lebenden_stand` u. a. (Liste oben). Jeweils vor dem Entfernen prüfen, ob dort Verhalten (nicht nur Effekt) steckt.
- Neu: Render-/Instanz-Test, dass `ZustellungTab` (und `WetterTab`) im Orte-Hub ihre Schreibvorgänge über `reiheHubSchreibvorgangEin`/`hubPutQueue` serialisieren (Muster: `compare/__tests__/compare_uebersicht_liest_lebenden_stand.test.ts`, `umgebungFuer`/`findeKomponenten`/`attributAusdruck`). Nachweis: Mutation „Prop entfernt“ wird rot.
- Zusätzlicher Nutzen: kein Metrik-Katalog-/Register-Abruf mehr beim Öffnen von Wetter/Zustellung im Orte-Hub (Wetter lädt selbst).

### Scope / Risiko
- Dateien: CompareTabs.svelte, compareHubHydration.ts, weatherMetricsCompareSave.ts, ZustellungTab.svelte, HubReiterflaeche.svelte, UhrzeitFeld.svelte, mockup-hub-fassung4.html (+README, elementliste.json), Tests. Produktiv ca. −250 / +20 LoC, Tests ca. −800 / +100.
- Risiko **mittel**: Rückbau im Orte-Hub (Speichern/Konflikt-Pfad) und geteiltes Uhrzeitfeld. Gegenmittel: Serialisierungs-Test, bestehende Speicher-/Retry-Tests bleiben grün, Staging-Bilder Trip+Orte Handy/Desktop, Speichern im Orte-Hub E2E.
- Reihenfolge: (1) #3495 Rückbau + neuer Test, (2) B3/B4 CSS, (3) B5 Mockup + Elementliste.

### Open Questions
Keine Produktfrage: B1 durch ADR-0123 entschieden, B2 durch Design-System/Mockup, B3/B4 folgen dem Soll-Bild.
