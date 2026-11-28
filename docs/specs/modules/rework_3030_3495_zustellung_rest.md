---
entity_id: rework_3030_3495_zustellung_rest
type: module
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
workflow: s3b-3030-3495-zustellung-rest
issues: ["#3030", "#3495"]
tags: [einstellungen-neu, zustellung, orte-hub, rueckbau, s3b]
---

# Reiter Zustellung Rest-Befunde (#3030) und Orte-Hub Totcode-Rückbau (#3495)

## Approval

- [ ] Approved

## Purpose

Letztes Paket der Scheibe S3b (#2795, Epic #2791): Die verbliebenen Bildbefunde des Reiters Zustellung werden nach Soll-Bild geschlossen (Seitenrand am Handy, Uhrzeit ohne Lücke, Mockup-Handyfassung der Kanal-Tabelle), und der tote Hydrations-Feldsatz im Orte-Hub wird zurückgebaut, damit der Hub beim Öffnen nichts Überflüssiges mehr lädt. Bezug: #2795, ADR-0123, ADR-0112, ADR-0124.

## Source

- **File:** `frontend/src/lib/components/compare/CompareTabs.svelte` (Rückbau), `shared/zustellung-tab/ZustellungTab.svelte`, `shared/hub-reiterflaeche/HubReiterflaeche.svelte`, `molecules/UhrzeitFeld.svelte`, `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html`
- **Identifier:** `wizardState` samt Hydrations-Effekten (`idealwerteHydrated`, `versandHydrated`, `alarmeHydrated`, `wetterMetrikenHydrated`, `layoutHydrated`), `hydrateWetterAlarmFelder`, `wetterMetrikenHydrationAbgeschlossen`, `.zustellung`-/`.hub-reiterflaeche`-Seitenpadding, `UhrzeitFeld`-Segmentstile

Schicht: ausschließlich Frontend (`frontend/src/...`) plus Doku/Mockup unter `docs/`. Kein Go-, kein Python-Code.

Querschnitt: Trip/Ortsvergleich-Teilung bleibt gewahrt (B3/B4 wirken im geteilten Reiter bzw. geteilten Baustein für beide Kontexte, kein neuer Baustein). Keine Nutzerdaten-Bewegung neu, kein Kanal-Inhalt betroffen; der Speicherweg im Orte-Hub bleibt, Mandantentrennung unverändert (Speichern wird wie bisher mit dem Nutzer des Auth-Kontexts geprüft).

## Scope

- **LoC:** Produktiv ca. -250 / +20, Tests ca. -800 / +100
- **Files:** ca. 9 produktiv (CompareTabs.svelte, compareHubHydration.ts, weatherMetricsCompareSave.ts, ZustellungTab.svelte, HubReiterflaeche.svelte, UhrzeitFeld.svelte, mockup-hub-fassung4.html, README + elementliste.json) plus Tests
- **Effort:** medium (Risiko mittel: Orte-Hub-Speicherpfad, geteiltes Uhrzeitfeld)

### Affected Files

| File | Change Type | Beschreibung |
|------|-------------|--------------|
| frontend/src/lib/components/compare/CompareTabs.svelte | MODIFY | `wizardState`, Hydrations-Flags und -Effekte, Reset im Preset-Sync, ungelesene Alarme-Katalog-Variablen entfernen |
| frontend/src/lib/components/compare/compareHubHydration.ts | MODIFY | `hydrateWetterAlarmFelder` entfernen (übrige Helfer bleiben, Leser in compare-new) |
| frontend/src/lib/components/shared/weather-metrics-tab/weatherMetricsCompareSave.ts | MODIFY | `wetterMetrikenHydrationAbgeschlossen` entfernen; `hydrateWeatherMetricsFromPreset` nach Aufrufer-Suche |
| frontend/src/lib/components/shared/zustellung-tab/ZustellungTab.svelte | MODIFY | mobil seitlicher Eigenabstand 0 (Rand liefert `<main>`) |
| frontend/src/lib/components/shared/hub-reiterflaeche/HubReiterflaeche.svelte | MODIFY | mobil seitlicher Eigenabstand 0 |
| frontend/src/lib/components/molecules/UhrzeitFeld.svelte | MODIFY | Literal ohne Padding, hour/minute ohne zentrierte Mindestbreite; Tippziel-Höhe bleibt |
| docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html | MODIFY | Handyfassung Kanal-Tabelle gestapelt zweizeilig |
| docs/context/einstellungen_neu/seiten/README.md | MODIFY | Vermerk zur Handyfassung |
| docs/context/einstellungen_neu/elementliste.json | MODIFY | neu erzeugt |
| `compare/__tests__/compare_versand_hydration_unter_wetter_metriken.test.ts`, `compare/__tests__/fa3_alarme_ueberschreibt_wetter_nicht.test.ts`, `shared/__tests__/compare_wetter_reiter_hydration_nach_preset_sync_3298.test.ts`, `shared/weather-metrics-tab/__tests__/wetter_metriken_hydration_vollstaendig_vor_baseline.test.ts` (alle unter frontend/src/lib/components/) | DELETE | reine Effekt-Bewachung; vor dem Löschen je auf Verhaltensanteil prüfen. Ebenfalls prüfen (DELETE oder MODIFY je nach Befund): `compare/__tests__/compare_hub_idealwerte_hydration.test.ts`, `shared/__tests__/compare_alarme_kanal_hydration.test.ts`, `shared/weather-metrics-tab/__tests__/weather_metrics_hydration_tagesfenster.test.ts` |
| `s3a2794_flush_hydration_kette`, `s3a2794_zustellung_vergleich_mount_hydration`, `fix_3061_hub_hydrierer`, `compare_retry_reiterwechsel_eingabe_bleibt`, `compare_hub_uebernimmt_serverantwort_als_basis`, `totcode_rueckbau_speicherweg`, `compare_uebersicht_liest_lebenden_stand` | MODIFY | auf Verhalten gekürzt, Effekt-Anteile raus |
| frontend/src/lib/components/compare/__tests__/compare_hub_serialisiert_schreibvorgaenge.test.ts | CREATE | Serialisierungs-Test `enqueueHubWrite` für Zustellung und Wetter im Orte-Hub |
| Tests für B3/B4 (Layout-/Stil-Test aus Nutzersicht, z. B. `zustellung_handy_rand_uhrzeit_3030.test.ts`) | CREATE | Randmaß und Uhrzeitfeld |

> Test-Politik: Tests, die das Soll-Bild (Mockup-HTML) oder die Elementliste lesen, sind Doku-Abgleiche und tragen die Markierung `# doc-compliance-test` (bzw. `// doc-compliance-test`); der Verhaltensnachweis für B3/B4/B5 erfolgt per gerendertem Layout/Bild auf Staging.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `UhrzeitFeld.svelte` | molecule | geteilt mit Briefing-Zeiten, Stille Stunden, Etappen, Wetter-Tagesfenster |
| `routes/+layout.svelte` (`<main px-4>`) | layout | liefert bereits 16 px Seitenrand am Handy |
| `reiheHubSchreibvorgangEin` / `hubPutQueue` | Modul | gemeinsame Hub-Warteschlange für Schreibvorgänge |
| `compare-new/compareNewVorlage.ts`, `CompareNewEditor`, `compareEditorSave` | Modul | behalten die übrigen Hydrations-Helfer (Anlegen darf nicht brechen) |
| `scripts/elementliste_aus_mockup.ts` | Skript | Elementliste neu erzeugen |
| ADR-0123 / ADR-0112 / ADR-0124 | ADR | Speicherhinweis-Überdeckung; Bild-Abschluss je Scheibe; Einstellungen-Neu-Rahmen |

## Implementation Details

Reihenfolge: (1) Rückbau #3495 samt neuem Test, (2) B3/B4 CSS, (3) B5 Mockup + Elementliste.

**#3495.** Je Symbol zuerst alle Aufrufer suchen (Trip-Editor, compare-new, Anlegen #3333). Entfernt wird nur, was keinen produktiven Leser hat: `wizardState` (reine Schreib-Senke; Leser nur die Effekt-Guards), die fünf Hydrations-Flags samt Effekten, der Reset im Preset-Sync, `wetterMetrikenLayoutHydrationBereit`, `alarmeCatalog`/`alarmeRegister`/`alarmeCatalogMitNamen`, `hydrateWetterAlarmFelder`, `wetterMetrikenHydrationAbgeschlossen`. Behalten (Leser in compare-new): `hydrateHubFieldsFromPreset`, `hydrateAlarmFieldsFromPreset`, `hydrateVersandFieldsFromPreset`, `hydrateDayWindowFromPreset`, `hydrateLayoutFieldsFromPreset`, `compareFeldsatzStandard`, `compareMetricCatalogLoader`. Folge: Der Hub ruft beim Öffnen von Wetter/Zustellung keinen Metrik-Register-/Selection-Abruf mehr selbst ab; der Wetter-Reiter lädt seinen Katalog selbst (zu prüfen).

**B3.** Mobil (<= 760 px) seitlich 0 in `ZustellungTab` und `HubReiterflaeche`, Vorbild Wetter-Reiter. Desktop unverändert. Anlege-Editoren (TripNewEditor/CompareNewEditor mounten ZustellungTab) gegenprüfen, damit dort kein Rand verschwindet.

**B4.** Im `UhrzeitFeld` Literal-Segment ohne Padding; hour/minute ohne zentrierte `min-width`. Tippziel: Höhe/Vertikalpadding unverändert, Eingabe und Tastaturverhalten unangetastet.

**B5.** Mockup: `@media (max-width:760px)` für `.kt` gestapelt wie live (`KanalTabelle.svelte:258-310`), README-Vermerk, Elementliste neu; Mockup-lesende Tests laufen lassen.

## Nicht-Ziele (keine Codeänderung, begründet)

- **B1 „Gespeichert" ragt über den Kartenrand:** gewollt. `SaveIndicator` ist `position: fixed` unten rechts; Das ist eine **PO-Entscheidung vom 17.11.2026** (ADR-0123, Rücknahme von #2954 auf ausdrückliches Verlangen des PO, zwei Tage nach dem Befund vom 15.11.): Der Hinweis bleibt als festes Overlay unten rechts, damit er an jeder Scroll-Position sichtbar ist; die Überdeckung von Inhalt ist dort ausdrücklich als Preis genannt. Eine erneute Verlegung bräuchte laut ADR-0123 ein neues ADR.
- **B2 Reiter-Akzent orange:** kein Befund. Mockup Fassung 4 Z. 70 (`.tab.on` Unterstrich `--g-accent`, Text dunkel), live `MTabBar` gleich, `design_system.md:73`; bereits freigegebene Spec `rework_2837_s1_hub_kopf.md:43` („Orange bleibt als Unterstreichung des aktiven Reiters“). Der Befund beruhte auf einer Verwechslung von Textfarbe (dunkel) und Strich (orange) — live entspricht dem Soll-Bild.
- **B6 Sperrgrund doppelt:** bereits durch #3437 behoben (gleicher Text ⇒ Alarme-Zelle zeigt nur „gesperrt"), deckt sich mit Mockup Z. 750-752. Beleg: `feat3202_kanalzeile_mockup`.
- **B7 Zustand „Konto mit Lücken" fehlt im Mockup:** bereits vorhanden (Mockup Z. 263 Schalter `data-zst="luecken"`, Z. 379-386).

## Test Plan

### Automatisiert (node --test, kein Vitest, kein Mock-Theater)

- [ ] RED/GREEN Serialisierung: Zwei Schreibvorgänge (Zustellung, Wetter) im Orte-Hub laufen über die gemeinsame Warteschlange in Reihenfolge; Mutation „Prop `enqueueHubWrite` entfernt" wird rot (Muster `compare_uebersicht_liest_lebenden_stand`).
- [ ] Rückbau: Orte-Hub rendert Zustellung/Wetter ohne Altfeld-Hydration; bestehende Speicher-/Konflikt-/Retry-Tests bleiben grün; compareNewVorlage-Tests unverändert grün.
- [ ] B3/B4: Stil-/Layout-Test aus Nutzersicht (Randmaß am Handy, Uhrzeit ohne Lücke, Tippziel-Höhe).
- [ ] B5: Mockup-lesende Tests (Elementlisten-Abgleich, `feat3202_kanalzeile_mockup`) grün.
- [ ] Kern-Schicht der benannten Testdateien vollständig grün (kein `uv run pytest` ohne Dateinamen).

### Live-Nachweis auf Staging (ADR-0112)

Bilder Handy 390 px und Desktop, Trip und Orte (Zustellung, Hub-Reiter Übersicht/Orte/Etappen); Speichern in Zustellung und Wetter im Orte-Hub durchspielen; Soll/Ist-Bild an den PO.

## Expected Behavior

- **Input:** Nutzer öffnet Zustellung und Hub-Reiter am Handy/Desktop, Trip und Orte; speichert im Orte-Hub.
- **Output:** 16 px Seitenrand am Handy, Uhrzeit ohne Lücke, Hub öffnet ohne Altfeld-Abrufe, Speichern wie zuvor.
- **Side effects:** `UhrzeitFeld` wirkt überall gleich (erwünscht).

## Definition of Done

- AC-1 bis AC-4 (Handy-Rand) durch Frontend-Kern-Test (node --test, berechnete Abstände) und Staging-Bilder Handy 390 px + Desktop, Trip und Orte, belegt
- AC-5/AC-6 (Uhrzeitfeld) durch Frontend-Kern-Test und Staging-Bild belegt; bestehende UhrzeitFeld-/Stundenraster-Tests grün
- AC-7 Soll-Bild nachgezogen, README-Vermerk, Elementliste neu erzeugt, Mockup-Doku-Tests grün
- AC-8 bestehender Test `feat3202_kanalzeile_mockup` grün
- AC-9 bis AC-12 durch Frontend-Kern-Tests (neuer Serialisierungs-Test, Mutation „Prop entfernt“ rot) und Staging-Speichern im Orte-Hub belegt
- Adversary-Verdict VERIFIED inkl. Mutations-Gegenprobe, alle 6 CI-Checks grün, Produktion ausgeliefert, Selftest grün; Soll/Ist-Bild an den PO

## Acceptance Criteria

- **AC-1:** Given ein Handy mit 390 px Breite und der Reiter Zustellung eines Trips / When der Nutzer ihn öffnet / Then beträgt der seitliche Abstand zwischen Bildschirmrand und Karte genau 16 px, nicht 32 px.
  - Test: Seitenrand im Reiter Zustellung Trip am Handy gemessen (Staging-Bild + Stiltest).
- **AC-2:** Given ein Handy mit 390 px Breite und der Reiter Zustellung eines Orts-Vergleichs / When der Nutzer ihn öffnet / Then beträgt der seitliche Abstand Bildschirmrand zu Karte ebenfalls 16 px, identisch zum Trip.
  - Test: Seitenrand im Reiter Zustellung Orte am Handy gemessen.
- **AC-3:** Given ein Handy mit 390 px Breite in den Hub-Reitern Übersicht, Orte und Etappen (HubReiterflaeche) / When der Nutzer sie öffnet / Then beträgt der Seitenabstand dort je 16 px, wie im Wetter-Reiter.
  - Test: Seitenrand je Hub-Reiter gemessen.
- **AC-4:** Given ein Desktop-Fenster und die Anlege-Seiten für Trip und Orts-Vergleich / When der Nutzer Zustellung bzw. die Hub-Reiter öffnet und neu anlegt / Then bleibt das Desktop-Layout unverändert und die Anlege-Seiten zeigen weiterhin ihren Seitenrand (keiner verschwindet).
  - Test: Vorher/Nachher-Vergleich Desktop sowie Anlege-Seite Trip und Orte am Handy.
- **AC-5:** Given Briefing-Zeiten, Stille Stunden und Tagesfenster/Etappen-Zeiten / When der Nutzer sie am Handy oder am Desktop ansieht / Then steht die Uhrzeit als „07:00" ohne sichtbare Lücke um den Doppelpunkt.
  - Test: Gerenderte Segmentabstände des Uhrzeitfelds; Staging-Bild Handy und Desktop.
- **AC-6:** Given ein Uhrzeitfeld / When der Nutzer Stunden oder Minuten antippt und per Tastatur eine Zeit eingibt / Then ist das Tippziel mindestens so hoch wie zuvor und Eingabe sowie Tastaturverhalten arbeiten unverändert.
  - Test: Höhe der Segmente nicht kleiner als Ausgangswert; bestehende UhrzeitFeld-Eingabetests grün.
- **AC-7:** Given das Soll-Bild `mockup-hub-fassung4.html` in Handybreite / When man die Kanal-Tabelle betrachtet / Then ist sie gestapelt zweizeilig wie live (Kanal/Briefing, darunter Alarme/Dringlichkeit), mit README-Vermerk und neu erzeugter Elementliste, und die Mockup-lesenden Tests bleiben grün.
  - Test: Mockup in 390 px gerendert gegen Live-Zustellung; Elementlisten-Abgleich und Mockup-Tests grün.
- **AC-8:** Given ein gesperrter Kanal in der Kanal-Tabelle / When der Nutzer die Zeile ansieht / Then erscheint der Sperrgrund nur einmal (Hinweiszeile), die Alarme-Zelle zeigt nur „gesperrt"; B1/B2/B6/B7 bleiben unverändert (Nicht-Ziele).
  - Test: bestehender Test `feat3202_kanalzeile_mockup` bleibt grün.
- **AC-9:** Given der Orte-Hub / When der Nutzer Wetter oder Zustellung öffnet / Then führt der Hub selbst keine Altfeld-Hydrationen aus und ruft dafür kein zusätzliches Metrik-Register bzw. keine Selection ab; der Wetter-Reiter lädt seinen Katalog weiterhin selbst.
  - Test: Render-Test des Orte-Hubs zählt Abrufe beim Öffnen; keine Hub-eigenen Register-/Selection-Abrufe.
- **AC-10:** Given ein Orts-Vergleich im Hub / When der Nutzer in Zustellung oder Wetter ändert und speichert, auch bei Konflikt mit Wiederholung / Then wird gespeichert wie bisher und Wetter- bzw. Zustellungswerte bleiben erhalten.
  - Test: bestehende Speicher-, Konflikt- und Retry-Tests grün; Staging: Speichern in beiden Reitern, danach Neuladen.
- **AC-11:** Given Schreibvorgänge aus Zustellung und Wetter im Orte-Hub / When beide kurz nacheinander ausgelöst werden / Then laufen sie über die gemeinsame Hub-Warteschlange in Reihenfolge, und entfällt die Durchreichung `enqueueHubWrite`, wird der neue Test rot.
  - Test: neuer Serialisierungs-Test; Mutation „Prop `enqueueHubWrite` entfernt" per String-Ersetzung muss rot werden.
- **AC-12:** Given das Anlegen eines Orts-Vergleichs (compareNewVorlage-Pfad) / When der Nutzer einen neuen Vergleich anlegt / Then funktioniert es unverändert inklusive der Vorbelegung aus Vorlage/Preset.
  - Test: bestehende compare-new-Tests grün; Staging: Orts-Vergleich anlegen.

## Known Limitations

- `UhrzeitFeld` ändert sich für alle Verwender gleichzeitig; gewollt (einheitliche Mockup-Schreibweise).
- Der Speicherhinweis (B1) überdeckt weiterhin den rechten Kartenrand (ADR-0123).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; stützt sich auf ADR-0123, ADR-0112, ADR-0124.
- **Rationale:** Rückbau ungenutzten Codes und Angleichung an das bestehende Soll-Bild; keine neue Entscheidungsfläche.

## Changelog

- 2026-11-28: Initial spec created (Workflow s3b-3030-3495-zustellung-rest)
