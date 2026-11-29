# Context: feat-3527-optik-paket (Paket #3527 · #3528 · #3529 · #3530)

## Request Summary

Abnahme #3009 (Bildprüfer 28.11.2026, Ganzseitenbilder Staging gegen Mockup Fassung 4) fand Optik-Abweichungen ohne Besitzer. Vier Kinder in Epic #2913, als Paket in einem Durchlauf (PO-Regel „kleine verwandte Issues bündeln“): #3527 Etappen, #3528 Wetter, #3529 Hub-Kopf/Übersicht/Zustellung, #3530 Ziehgriff Orte. Jede Abweichung wird **behoben** oder als **Freigabe mit Spec-Stelle** in `elementliste_besitzer.json`/`elementliste_freigaben.json` geführt. Danach #3009 erneut (Abnahme-Lauf `abnahme-3009-ganzseite`, Bildprüfer mit Wetter-Streifen, Soll/Ist an PO, AC-8).

Bildprüfer-Berichte (Vorlauf): `docs/artifacts/feat-3527-optik-paket/bildpruefer-vorlauf/` (Kopie aus Worktree enumerated-percolating-castle, dort auch `bilder/`, `soll-ist/`, `streifen/`).

## Related Files (Soll-Werte Mockup `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html`)

### #3527 Etappen
- `frontend/src/lib/components/organisms/tempo-karte/TempoKarteInhalt.svelte` — Z.42/57 Labels, Z.58 `.tempo-zahl`, CSS `.tempo-label` Z.101 (UI 12,5px 600 ink-2), `.tempo-zahl` Z.106 (120px, card), `@media (max-width:899px)` Z.140 (Labels sr-only, Hinweis weg, 56px Feld). Soll: `.field label` Mono 10px .08em Versal ink-3; `.input` 36px hoch, Mono 14px, 96px, `--g-paper`, Rahmen rule, Radius 4, Wert „4,0 km/h“. Hinweis 12,5px muted. Am Handy zeigt Mockup Labels und Hinweis (gestapelt).
- `frontend/src/lib/components/edit/EditStagesPanelNew.svelte` — Desktop-Liste Snippet `etappenListenzeile` Z.1052–1085; Knopf „Tempo ändern“ `.etappen-tempo-knopf` Z.1066/CSS Z.1147 (Rahmen, 13px, 44px). Soll `btn sm quiet`: 12px, transparent, ink-2, ohne Rahmen. Handy-Zweig `isMobileViewport` (matchMedia max-width 899px) Z.781–860 mit Desktop-Hinweis, Eyebrow, „+ Etappe“, `SortableList`+`DragHandle`, `StageCardM`.
- `frontend/src/lib/components/mobile/StageCardM.svelte` Z.131–132: `toFixed(1)` → „7.8 km“, „↑520“ ohne „ m“, „· 3 WP“ — Zahlformat nicht sprachabhängig (Desktop nutzt `etappenListe.ts` `kennzahlen` sprachrichtig).
- `frontend/src/lib/components/edit/etappenListe.ts:60` — Zeilentexte Desktop.
- `EditStagesPanelNew` läuft auch im Anlegen (`TripNewEditor.svelte:912/1189`).

### #3528 Wetter
- `frontend/src/lib/components/shared/wetter-tab/ampelLeiste.ts:28` `leisteVon` — Bereich aus Grenzen ±30 % Rand; Mockup `band()` Z.412 nutzt feste Skala je Metrik `m[4]` (z. B. Temperatur [-25,40], Niederschlag [0,25], Sonnenstunden [0,14]). Katalog mit `rangeMin/rangeMax` existiert (`src/output/renderers/compare_metric_catalog.py`, Frontend `compareMetricCatalogLoader.ts`) — mögliche Quelle statt Frontend-Konstanten (frühere Spec feat_2794_s3a_teil3: „keine Frontend-Kopie fester Skalen“).
- `frontend/src/lib/components/organisms/wetter-tab/AmpelLeiste.svelte` Z.33–38 Farben `--g-ampel-*` (`app.css:223-226`, gelb #b98100 hell) vs. Mockup `--a-yellow` #d69500 (Gold wie Punkt im Schalter). Sonnenstunden linkes Feld rot statt orange (Mockup: nur untere Grenzen orange 1, gelb 3).
- `organisms/wetter-tab/AlarmAbKopf.svelte` — Segmented mit Punkten; Soll: ruhige Box wie Einzelmetrik-`seg` (Z.81–84), keine harten Trennlinien.
- `organisms/wetter-tab/NichtImBriefing.svelte` — `.wt-mehr`, Soll: Kartenhintergrund, engerer Chip-Zeilenabstand.
- `organisms/wetter-tab/VorlageKarte.svelte:162` — „Auf ‚…‘ zurücksetzen“ Soll leiser Textlink (`btn sm quiet`), nicht gleichrangiger Rahmenknopf; Handy nicht gestapelt-hoch.
- `organisms/wetter-tab/WasStehtWoKarte.svelte:254` + `molecules/EinstellTabelle.svelte` (Kopf Z.172, `.et-name` Z.198 `hyphens:auto`, `.et-beispiel` Z.229, `@media` Z.289/Z.344). Soll Handy (Mockup Z.256–271): Spalten 14px 1fr 50 50 36 50, Kopf 9,5px, `.kn` 13,5px, Beispiel ausgeblendet; Desktop `.s4` 22px | minmax(130px,.9fr) | 3×minmax(150px,1fr) | 118px.

### #3529 Kopf / Übersicht / Zustellung
- `shared/subscription-header/SubscriptionHeader.svelte:150` h1 Handy `--g-text-xl` 20px; Soll `clamp(28px,5vw,38px)`.
- `shared/hub-kopf/HubKopf.svelte:108-112,170` Brotkrume (Mono 11px .06em) bricht am Handy zweizeilig.
- `routes/compare/[id]/+page.svelte:199` Eyebrow „Orte · {region}“ — ohne Region nur „Orte“; Mockup ein Ort „Orte · Tecklenburg“ (Ortsname). Prüfen: Region vs. Ortsname bei genau einem Ort.
- `frontend/src/lib/i18n/messages/de/vergleich.json:22` `vergleich.hub.kandidaten` .one = „{count} Kandidaten“ → Fehler (soll „Kandidat“); EN prüfen.
- `shared/BriefingHistory.svelte:86-87` „Morgen· von Hand“: Leerzeichen geht im Markup verloren.
- `shared/zustellung-tab/zustellungModell.ts:316` `tabellenKopf` (Texte `zustellung.json:26-29`), Handy-Größe/Umbruch.
- `organisms/zustellung-tab/KanalTabelle.svelte:132` + `zustellungModell.ts:336` „–“ wenn Kanal nicht verbunden oder Alarm aus; Mockup zeigt Wahl in jeder Zeile.

### #3530 Orte
- `compare/CompareTabs.svelte:497-514` `SortableList` + `Listenzeile` Slot `griff` (`DragHandle`). `shared/dnd/SortableList.svelte:186` ganze Zeile ziehbar; DragHandle = Tastatur-Fokusträger (Leertaste/Pfeile). Einziger Tastaturweg zum Sortieren.

## Existing Patterns / Freigabe-Mechanik
- `docs/context/einstellungen_neu/elementliste_besitzer.json` (`besitzer[]`, `ausnahmen[]` mit `grund`+`spec`) und `elementliste_freigaben.json` (`freigaben[]`: ctx, reiter, abschnitt, i18n_keys, grund, spec … AC-n), ausgewertet in `frontend/e2e/elementliste_abgleich_logik.ts`; Tests `elementliste_freigaben_3439.test.ts`, `elementliste_besitzer_kern.test.ts`.
- Bildprüfer-Agent `mockup-bildpruefer`; Abnahme-Lauf `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts`; Soll/Ist-Bilder `scripts/soll_ist_bild.py`.

## Bestehende Entscheidungen (Freigabe-Kandidaten, nicht erneut vorlegen)
- **Handy-Etappen als Einzelkarten** (T01…, Datum/Uhrzeit, Ziehgriff, „+ Etappe“, Desktop-Hinweis, „ZIEHEN ZUM SORTIEREN“): PO-Entscheide F1–F7 vom 2026-09-22, Spec `docs/specs/modules/mobile_stages_tab_listen_only.md` (approved 2026-09-25), bestätigt in `feat_3007_etappen_orte_listen.md` Z.66–67 („Mobil-Zweig … PO-Entscheid F5 bleiben unverändert“, „Keine Funktion entfällt still“). Mockup Fassung 4 hat keine eigene Handy-Ausprägung der Etappen.
- **Ziehgriff Orte**: `feat_3007_etappen_orte_listen.md` Z.92 + AC-8 („Ziehgriff bleibt textlos mit aria-label, Reihenfolge bleibt sortierbar“).
- **Grundtempo/kürzerer Hinweis**: ADR-0108 Nr. 2, #3196/#3197 (bereits Freigabe).
- Datumsfeld überlappt „TRIP-START“: #3220 (nicht in diesem Paket).

## Dependencies / Dependents
- Trip/Vergleich-Teilung (ADR-0097, #1170): alle Wetter-/Kopf-Bausteine sind geteilt → Änderung wirkt in Trip, Orte, ein Ort.
- Design-Tokens/Wächter `bausteine_waechter*`, `keine_hartkodierten_nutzertexte`; i18n DE/EN (ADR-0104).
- WCAG-AA-Kontrast (Design-Leitprinzip): Gelb #d69500 auf Weiß nur als Fläche, nicht als Text.
- `EditStagesPanelNew`/`TempoKarte` auch im Anlegen-Editor.

## Risks
- Breites Paket über viele geteilte Bausteine → Regressionen in Anlegen-Editor und Orts-Vergleich; Bestands-E2E und SSR-Tests nachziehen.
- Ampel-Skala: Wechsel auf feste Skalen ändert Bild aller Balken; Quelle muss Katalog sein (keine Frontend-Konstanten).
- Dringlichkeits-Wahl bei Alarm aus: Bedienbarkeit (deaktiviert?) — Produktaspekt prüfen.
- Bildprüfer-Ergebnis ist Bildlesen; harte Nachweise über SSR-Tests der CSS-/Text-Eigenschaften und Ganzseitenlauf.

## Analysis

**Type:** Feature (Optik-Angleichung + Freigaben), Frontend-only. Plan-Bewertung (Sonnet) 28.11.2026.

### Entscheid je Abweichung
| Abweichung | Entscheid | Beleg |
|---|---|---|
| Handy-Etappen als Einzelkarten (StageCardM, Datum/Uhrzeit, Griff, „+ Etappe“, Desktop-Hinweis, Eyebrow) | FREIGABE | PO-Entscheid F5, `mobile_stages_tab_listen_only.md`; `feat_3007_etappen_orte_listen.md` Z.66–67 |
| StageCardM „7.8 km·↑520“ | BEHEBEN | sprachrichtig „7,8 km · ↑520 m“ über `etappenListe.ts` `kennzahlen` (feat_3007 Z.94) |
| Ziehgriff Orte | FREIGABE | feat_3007 Z.92 + AC-8; Griff = einziger Tastaturweg (WCAG 2.1.1) |
| Ampel-Gelb #b98100 statt #d69500 | FREIGABE | `app.css` Kommentar Z.220ff, `feat_2913_s3_bausteine.md` AC-11/K-3 (Mockup-Gelb 2,6:1 < 3:1), `ampel_tokens_kontrast.test.ts`, design_system.md |
| Ampel-Teilung (Mockup feste Skala `m[4]`) | FREIGABE (Variante B) | `feat_2794_s3a_teil3_wetter.md` §4 / Kopf `ampelLeiste.ts` („keine Frontend-Kopie fester Skalen“); Katalog-Skalen passen nicht (compare-Katalog andere Schlüssel/Bereiche, `/api/metrics` ohne Skala). Varianten C (Frontend-Tabelle) widerspricht Spec, D (Backend-Skala) unverhältnismäßig für Optik |
| Sonnenstunden linkes Feld rot | DATENPRÜFUNG | alle Vorlagen `sunshine` unten (None,1,3) → orange zuerst; Staging-Auflösung Orte prüfen; nur bei Codefehler beheben |
| Dringlichkeit „–“ bei Alarm aus | FREIGABE | `feat_2795_s3b_teil1_zustellung.md` AC-17; Mockup Z.770 selbst `v.a&&a.ok ? seg : '–'` |
| Ein Ort Oberzeile „ORTE ✎“ | FREIGABE | Region ist Nutzerfeld (`compare/[id]/+page.svelte` Z.196–199, ADR-0124 Nr. 10); „Tecklenburg“ im Mockup Platzhalter; Ortsname = Titel → Doppelung |
| Stift als Linien-Symbol statt „✎“ | FREIGABE | gleicher Icon-Baustein, gleiche Bedeutung |
| „1 Kandidaten“ | BEHEBEN | `de/vergleich.json` Z.22 `.one` → „{count} Kandidat“ |
| „Morgen· von Hand“ | BEHEBEN | `BriefingHistory.svelte` Z.86–87 Leerzeichen |
| Titel Handy 20 px | BEHEBEN | `SubscriptionHeader.svelte` Z.150 → clamp(28px,5vw,38px) über Token |
| Brotkrume zweizeilig | BEHEBEN | `HubKopf.svelte` nowrap + Ellipsis am Handy |
| Zustellung-Überschrift Handy groß/zweizeilig | BEHEBEN | `zustellung-tab` Kopf: Mockup-Größe klein |
| Tempo-Karte Labels/Feld; „Tempo ändern“ Rahmenknopf | BEHEBEN | `TempoKarteInhalt.svelte` (Mono 10px Versal ink-3; Feld Mono 14px, 36px, paper, „4,0 km/h“-Anmutung); `EditStagesPanelNew.svelte` `.etappen-tempo-knopf` → quiet (ohne Rahmen, 12px, ink-2, Touch-Ziel bleibt 44px) |
| Tempo-Karte Handy ohne Labels/Hinweis | BEHEBEN | Labels sichtbar wie Mockup (gestapelt); Tests #3197 anpassen |
| Wetter: AlarmAbKopf Trennlinien/Rahmen; Nicht-im-Briefing getönt/Chip-Abstand; „Auf … zurücksetzen“ Rahmenknopf/gestapelt; Was-steht-wo Worttrennung/Spaltenbreite/Zeilenhöhe/Köpfe; Metrikzeilen Handy kompakter | BEHEBEN | CSS in `AlarmAbKopf`, `NichtImBriefing`, `VorlageKarte`, `WasStehtWoKarte`, `EinstellTabelle`, ggf. `MetrikZeile` |
| Datumsfeld überlappt TRIP-START | nicht im Paket | #3220 |
| Inhaltsbreite/Seitenleiste/Fußzeile, datenabhängige Punkte | kein Befund | App-Rahmen / Prüfkonto |

### Affected Files
MODIFY: `organisms/tempo-karte/TempoKarteInhalt.svelte`, `edit/EditStagesPanelNew.svelte` (nur CSS Knopf), `mobile/StageCardM.svelte`, `organisms/wetter-tab/{AlarmAbKopf,NichtImBriefing,VorlageKarte,WasStehtWoKarte}.svelte`, `molecules/EinstellTabelle.svelte`, `shared/subscription-header/SubscriptionHeader.svelte`, `shared/hub-kopf/HubKopf.svelte`, `shared/BriefingHistory.svelte`, Zustellung-Kopf (KanalTabelle/Zustellung-Reiter), `i18n/messages/de/vergleich.json`, `docs/context/einstellungen_neu/elementliste_freigaben.json` bzw. `elementliste_besitzer.json`; Tests (SSR node --test) neu/angepasst.

### Scope/Risk
~15 Dateien, ~250–320 LoC, überwiegend CSS. Risiko mittel: geteilte Bausteine (Trip, Orte, ein Ort, Anlegen-Editor); Wächter `bausteine_waechter*` (Maße über Tokens), `keine_hartkodierten_nutzertexte`; bestehende Tests #3196/#3197, `was_steht_wo_karte*`, `stage_card_km_gpx_distanz`, Freigabe-Tests.

### Technical Approach
1. Freigaben eintragen. 2. Textfehler. 3. Kopf. 4. Tempo. 5. Wetter-CSS. 6. SSR-Tests auf CSS-/Texteigenschaften (Zusicherung dort, wo sie wirkt), danach Staging-Ganzseitenlauf + Bildprüfer.

### Open Questions
Keine Produktfrage: alle Freigaben stützen sich auf frühere PO-Entscheide/Specs. Sonnenstunden-Farbe als Datenprüfung auf Staging.

## Stand 29.11.2026 (Übergabe)
- Implementierung + Fix F001–F005 gestaged (nicht committet; Commit-Gate wartet auf Adversary VERIFIED). Adversary Runde 1: BROKEN (F001 Komma-Parsing ungetestet, F002 Höhen-Ratsche, F003 Chip-Abstand) → Spec-Nachtrag (AC-2a, AC-3, AC-8), neu freigegeben (Ampel grün), Fixes umgesetzt, 63/63 + npm test grün.
- Nächster Schritt: Adversary Runde 2 (neuer Dialog, scaffold neu), dann Commit, `/60-validate`, `/70-deploy` (inkl. `/e2e-verify`).
- **Live-Risiko F002:** Ratsche `AC13_TEMPO_KARTE_3196` = 132 (lokal gerechnet, nicht gemessen); Reserve bis zur unteren Navigation bei 375×667 nur ~5 px — die Rechnung berücksichtigt den größeren Handy-Titel (AC-13, 20→28 px) NICHT. Auf Staging messen; liegt die erste Etappe unter der Navigation, Abstände der Tempo-Karte/Kopf nachziehen (Tech-Lead-Entscheid, kein Halt); Kommentar „auf Staging nachgemessen“ erst dann wahr.
- AC-12 (Sonnenstunden-Farbe), AC-17 Einzeilen-Messung, AC-20–22 (Abnahme-Lauf + Bildprüfer mit Streifen) live nach Deploy; danach #3009 (Soll/Ist an PO, AC-8).
