---
entity_id: feat_3527_optik_paket
type: module
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
workflow: feat-3527-optik-paket
tags: [frontend, optik, abnahme-3009, epic-2913]
---

# Optik-Paket Abnahme #3009 (#3527 Etappen, #3528 Wetter, #3529 Kopf/Übersicht/Zustellung, #3530 Orte)

## Approval

- [ ] Approved

## Purpose

Der Bildprüfer der Abnahme #3009 (Ganzseitenbilder Staging gegen Mockup Fassung 4, 28.11.2026) fand Optik-Abweichungen ohne Besitzer. Diese Spec behebt sie in einem Durchlauf (vier Kinder von Epic #2913) oder führt sie als Freigabe mit Spec-Stelle in den Elementlisten-Dateien, sodass jede gelistete Abweichung einen Besitzer hat.

## Source

- **File:** `frontend/src/lib/components/` (Bausteine unter `organisms/`, `molecules/`, `shared/`, `mobile/`, `edit/`)
- **Identifier:** Svelte-Bausteine laut Scope; Soll-Werte aus `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html`
- **Grundlage:** `docs/context/feat-3527-optik-paket.md` (Abschnitt Analysis, Entscheidungstabelle)

Schicht: ausschließlich Frontend (SvelteKit). Keine Go-API-, Python- oder Datenwege-Änderung.

## Scope

### Estimated Scope

- **LoC:** ca. 250-320, überwiegend CSS
- **Files:** ca. 15 (siehe Tabelle)
- **Effort:** medium

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/components/organisms/tempo-karte/TempoKarteInhalt.svelte` | MODIFY | Labels, Feld, Hinweis, Handy-Darstellung (#3527) |
| `frontend/src/lib/components/edit/EditStagesPanelNew.svelte` | MODIFY | nur CSS „Tempo ändern“ leise (#3527) |
| `frontend/src/lib/components/mobile/StageCardM.svelte` | MODIFY | sprachrichtiges Zahlformat (#3527) |
| `frontend/src/lib/components/organisms/wetter-tab/AlarmAbKopf.svelte` | MODIFY | ruhige Box ohne Trennlinien (#3528) |
| `frontend/src/lib/components/organisms/wetter-tab/NichtImBriefing.svelte` | MODIFY | Kartenhintergrund, Chip-Abstand (#3528) |
| `frontend/src/lib/components/organisms/wetter-tab/VorlageKarte.svelte` | MODIFY | „Auf ‚…‘ zurücksetzen“ als Textknopf (#3528) |
| `frontend/src/lib/components/organisms/wetter-tab/WasStehtWoKarte.svelte` | MODIFY | Spalten Handy/Desktop (#3528) |
| `frontend/src/lib/components/molecules/EinstellTabelle.svelte` | MODIFY | Worttrennung, Kopfgröße, Beispiel Handy (#3528) |
| `frontend/src/lib/components/shared/subscription-header/SubscriptionHeader.svelte` | MODIFY | Titel Handy (#3529) |
| `frontend/src/lib/components/shared/hub-kopf/HubKopf.svelte` | MODIFY | Brotkrume einzeilig (#3529) |
| `frontend/src/lib/components/shared/BriefingHistory.svelte` | MODIFY | Leerzeichen „Morgen · von Hand“ (#3529) |
| `frontend/src/lib/components/organisms/zustellung-tab/KanalTabelle.svelte` | MODIFY | Überschrift Handy (#3529) |
| `frontend/src/lib/i18n/messages/de/vergleich.json` | MODIFY | „{count} Kandidat“ (#3529) |
| `docs/context/einstellungen_neu/elementliste_freigaben.json` / `elementliste_besitzer.json` | MODIFY | Freigaben mit `grund` und `spec` (#3527-#3530) |
| `frontend/src/lib/components/**/*.test.ts` (SSR, `node --test`) | CREATE/MODIFY | neue Tests, Bestandstests #3196/#3197, `was_steht_wo_karte*`, `stage_card_km_gpx_distanz` anpassen |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/specs/modules/mobile_stages_tab_listen_only.md` | spec | PO-Entscheid F5, Handy-Etappenkarten (Freigabe) |
| `docs/specs/modules/feat_3007_etappen_orte_listen.md` | spec | AC-8 Ziehgriff, Z.66-67 Mobil-Zweig, Z.94 Zahlformat |
| `docs/specs/modules/feat_2913_s3_bausteine.md` | spec | AC-11/K-3 Ampel-Gelb-Kontrast |
| `docs/specs/modules/feat_2794_s3a_teil3_wetter.md` | spec | §4 Ampel-Teilung ohne Frontend-Skalenkopie |
| `docs/specs/modules/feat_2795_s3b_teil1_zustellung.md` | spec | AC-17 Dringlichkeit „–“ bei Alarm aus |
| `docs/specs/modules/fix_3438_wetter_ganzseite.md` Punkt 2c | spec | Regel „Orte · Region, ohne Region nur Orte“ (Region ist Nutzerfeld) |
| `docs/adr/0108-vorlage-und-tempo-getrennt.md`, ADR-0097, ADR-0104 | adr | Grundtempo-Hinweis, Trip/Orte-Teilung, Zweisprachigkeit |
| `frontend/src/lib/components/edit/etappenListe.ts` | module | `kennzahlen` (sprachrichtige Zeilentexte) |
| `frontend/src/app.css` | module | Design-Tokens (`--g-ampel-*`, Mono-Schrift, Schriftgrößen) |
| `frontend/e2e/elementliste_abgleich_logik.ts` | module | wertet Freigaben/Besitzer aus |
| Agent `mockup-bildpruefer`, `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts` | tooling | Abnahme-Lauf gegen Staging |

## Implementation Details

Entscheidungen (aus der Analyse, unverändert übernommen):

- BEHEBEN: Tempo-Karte (Labels, Feld, Handy), „Tempo ändern“ leise, StageCardM-Zahlformat, Wetter-CSS (AlarmAbKopf, NichtImBriefing, VorlageKarte, WasStehtWoKarte, EinstellTabelle), Titel Handy, Brotkrume, „Kandidat“, „Morgen · von Hand“, Zustellung-Überschrift Handy.
- FREIGABE: Handy-Etappenkarten (F5), Ziehgriff Orte (feat_3007 AC-8), Ampel-Gelb #b98100 (Kontrast), Ampel-Teilung (feat_2794 §4, Variante B), Dringlichkeit „–“ (feat_2795 AC-17), Oberzeile „ORTE ✎“ bei einem Ort (fix_3438_wetter_ganzseite.md Punkt 2c), Stift als Linien-Symbol.
- DATENPRÜFUNG: Sonnenstunden-Farbe; nur bei Codefehler Fix.
- Nicht im Paket: Datumsfeld überlappt „TRIP-START“ (#3220).

Maße und Farben laufen über Design-Tokens (Wächter `bausteine_waechter*`), Nutzertexte nur über den i18n-Katalog (`keine_hartkodierten_nutzertexte`). Gelb #d69500 nur als Fläche, nie als Text (WCAG-AA).

## Expected Behavior

- **Input:** gerenderte Seiten Trip-Hub, Orte-Hub, Ein-Ort-Hub, Anlegen-Editor in DE und EN, Desktop und Handy (max-width 899px).
- **Output:** Optik entspricht dem Mockup Fassung 4 oder ist als Freigabe mit Spec-Stelle geführt.
- **Side effects:** keine; keine Daten-, API- oder Kanalwege betroffen.

## Acceptance Criteria

### #3527 Etappen

- **AC-1:** Given die Tempo-Karte wird gerendert (Desktop und Handy) / When das Feld-Label betrachtet wird / Then es nutzt die Mono-Schriftfamilie, 10px, Versalien, Buchstabenabstand .08em und die Farbe ink-3, und die Labels sind auch am Handy sichtbar (nicht mehr nur für Screenreader).
  - Test: SSR-Test `node --test` rendert `TempoKarteInhalt` und prüft Klasse und CSS-Regel von `.tempo-label` inklusive der Handy-`@media`-Regel (kein `sr-only` auf Labels).

- **AC-2a:** Given die Tempo-Eingabe (Hub und Anlegen, DE und EN) / When der Nutzer „4,5“ oder „4.5“ eingibt / Then wird 4,5 km/h übernommen; „abc“, leer, „1e1“, „0x1“, Werte außerhalb des erlaubten Bereichs werden nicht übernommen und das Feld zeigt danach wieder den gültigen Wert (Adversary F001/F005).
  - Test: `node --test` auf die Parse-Funktion und das change-Ereignis des gerenderten Felds.
- **AC-2:** Given die Tempo-Karte zeigt das Grundtempo / When das Eingabefeld gerendert wird / Then es ist 36px hoch, 96px breit, Mono 14px, Hintergrund `--g-paper`, Rahmen `rule`, Radius 4, und der Wert erscheint als „4,0 km/h“ (DE) bzw. „4.0 km/h“ (EN).
  - Test: SSR-Test prüft CSS-Regeln von `.tempo-zahl` und den gerenderten Wert in DE und EN.

- **AC-3:** Given die Tempo-Karte am Handy / When der Hinweistext gerendert wird / Then er ist sichtbar (unter den Feldern, 12,5px, Farbe muted), „Fortbewegung“ und „Grundtempo“ stehen wie im Mockup bei 390 px nebeneinander in einer Zeile (Labels darüber), das Feld bleibt als Touch-Ziel ≥44px bedienbar, und die Höhen-Ratsche der Tempo-Karte (`AC13_TEMPO_KARTE_3196` in `e2e/trip-hub-kopf-region-aktivitaet.spec.ts`) wird auf die neue, auf Staging gemessene Höhe mit Verweis auf diese AC gesetzt; die Prüfung „Etappenliste oberhalb der unteren Navigation“ bleibt unverändert grün (Adversary F002).
  - Test: SSR-Test prüft, dass die Handy-`@media`-Regel den Hinweis nicht ausblendet und die Größe 12,5px gilt; bestehende Tests #3196/#3197 sind entsprechend angepasst.

- **AC-4:** Given die Desktop-Etappenliste / When der Knopf „Tempo ändern“ gerendert wird / Then er hat keinen Rahmen, transparenten Hintergrund, 12px, Farbe ink-2 und ein Touch-Ziel von mindestens 44px.
  - Test: SSR-Test prüft die CSS-Regel `.etappen-tempo-knopf` (kein `border`, `min-height` >= 44px, `font-size` 12px).

- **AC-5:** Given eine Handy-Etappenkarte mit 7,8 km, 520 m Aufstieg und 3 Wegpunkten / When sie in DE bzw. EN gerendert wird / Then steht dort „7,8 km · ↑520 m“ (DE) bzw. „7.8 km · ↑520 m“ (EN), erzeugt über `kennzahlen` aus `etappenListe.ts`.
  - Test: SSR-Test `StageCardM` in beiden Sprachen; `stage_card_km_gpx_distanz` bleibt grün.

- **AC-6:** Given der Anlegen-Editor (`TripNewEditor`) und der Handy-Zweig der Etappen / When die Seite gerendert wird / Then Einzelkarten, Ziehgriff, „+ Etappe“, Desktop-Hinweis und Eyebrow bleiben unverändert vorhanden (Freigabe F5) und der Editor bricht nicht.
  - Test: SSR-Test des Etappen-Panels mit `isMobileViewport` prüft alle genannten Elemente; Anlegen-Editor-Bestandstests bleiben grün.

### #3528 Wetter

- **AC-7:** Given der Kopf „Alarm ab“ (AlarmAbKopf) / When er gerendert wird / Then er erscheint als ruhige Box wie das Einzelmetrik-Segment, ohne harte Trennlinien zwischen den Optionen.
  - Test: SSR-Test prüft die CSS-Regeln: kein `border-left`/`border-right` zwischen Segmenten, gleiche Rahmen-/Hintergrund-Tokens wie das Einzelmetrik-Segment.

- **AC-8:** Given der Bereich „Nicht im Briefing“ / When er gerendert wird / Then er hat den Kartenhintergrund (`--g-card`, nicht getönt); der Chip-Zeilenabstand bleibt 18px, damit sich die 44px-Trefferflächen der 26px-Chips umbrochener Zeilen nicht überlappen (`feat_2794_s3a_teil3_wetter.md` AC-40, Touch-Ziele). Der im Mockup engere Abstand wird als Freigabe mit dieser Spec-Stelle in `elementliste_besitzer.json` geführt (Adversary F003, 29.11.2026).
  - Test: SSR-Test prüft `.wt-mehr` (Karten-Token als Hintergrund, `row-gap` 18px) und den Freigabe-Eintrag.

- **AC-9:** Given die Vorlagenkarte mit Abweichung von der Vorlage / When der Zurücksetzen-Knopf „Auf ‚…‘ zurücksetzen“ gerendert wird / Then er ist ein leiser Textknopf (ohne Rahmen, transparent, ink-2), nicht gleichrangig zum Hauptknopf, und stapelt am Handy nicht hoch.
  - Test: SSR-Test prüft die Knopf-Klasse (`quiet`) und die CSS-Regeln; Text unverändert über den Katalog.

- **AC-10:** Given die Karte „Was steht wo“ am Handy / When Spalten und Namen gerendert werden / Then gilt Spaltenraster 14px 1fr 50 50 36 50, Kopf 9,5px, Kennzahl 13,5px, das Beispiel ist ausgeblendet, und Metrikname in der Metrik-Spalte wird nur an Silbengrenzen mit Trennstrich getrennt (`hyphens: auto`), Zellen brechen am Leerzeichen (kein `overflow-wrap: anywhere`); am Desktop gilt 22px | minmax(130px,.9fr) | 3×minmax(150px,1fr) | 118px.
  - Test: SSR-Test von `WasStehtWoKarte` und `EinstellTabelle` prüft die Grid-Regeln in beiden `@media`-Zweigen und `hyphens: auto` am `.et-name` sowie das Fehlen von `overflow-wrap: anywhere` in allen Regeln; `was_steht_wo_karte*` angepasst.

- **AC-11:** Given Metrikzeilen im Wetter-Reiter am Handy / When sie gerendert werden / Then haben sie den Innenabstand des Mockups (`.mr` padding 12px oben/unten, Name 14,5px Gewicht 600, Zweitzeile 12px) statt der heute engeren Handy-Abstände (Bildprüfer: „Metrik-Zeilen am Handy kompakter als im Mockup“), und kein Touch-Ziel fällt unter 44px.
  - Test: SSR-Test prüft die Handy-`@media`-Regel der Metrikzeile.

- **AC-12:** Given die Sonnenstunden-Metrik mit den Vorlagen-Grenzen (unten None, 1, 3) / When die Ampel-Leiste auf Staging aufgelöst wird / Then ist das linke Feld orange (nicht rot) und die Auflösung zeigt orange zuerst; ist das so, ist kein Codefix nötig (Datenprüfung), zeigt sie rot, wird der Codefehler in `AmpelLeiste.svelte` behoben.
  - Test: Staging-Ganzseitenlauf liest die gerenderte Farbe des linken Sonnenstunden-Felds; SSR-Test `leisteVon` bzw. `AmpelLeiste` mit diesen Grenzen prüft die Reihenfolge orange vor gelb.

### #3529 Hub-Kopf, Übersicht, Zustellung

- **AC-13:** Given ein Hub-Kopf am Handy / When der Titel gerendert wird / Then beträgt die Schriftgröße `clamp(28px, 5vw, 38px)` (mindestens 28px) über ein Token.
  - Test: SSR-Test prüft die CSS-Regel `h1` im `SubscriptionHeader` inklusive Handy-`@media`.

- **AC-14:** Given eine lange Brotkrume am Handy / When sie gerendert wird / Then bleibt sie einzeilig (`white-space: nowrap`, Ellipsis), Mono 11px, Buchstabenabstand .06em.
  - Test: SSR-Test prüft die CSS-Regeln von `HubKopf` für die Brotkrume.

- **AC-15:** Given die Orte-Übersicht mit genau einem Kandidaten / When die Zahl in DE bzw. EN gerendert wird / Then steht „1 Kandidat“ (DE) bzw. die korrekte englische Einzahl, und bei mehreren die Mehrzahl.
  - Test: Katalog-Test `vergleich.hub.kandidaten` (`.one`/`.other`) DE und EN mit Parität der Schlüssel; SSR-Test der Übersicht.

- **AC-16:** Given der Briefing-Verlauf mit manuell ausgelöstem Eintrag / When die Zeile gerendert wird / Then lautet der Text „Morgen · von Hand“ mit Leerzeichen vor und nach dem Mittelpunkt.
  - Test: SSR-Test `BriefingHistory` prüft den gerenderten Text (inklusive Leerzeichen).

- **AC-17:** Given der Zustellung-Reiter am Handy / When die Überschrift gerendert wird / Then hat sie die Mockup-Größe der Zeilenüberschrift (`.lrow .t b`, 14px, Gewicht 600, statt der heutigen größeren Schrift) und steht bei 390 px Breite im DE-Text „Briefings über 2 Kanäle · Alarme über 4 Kanäle“ in einer Zeile wie im Mockup-Bild (gemessen per Ganzseitenbild/Playwright-Höhe der Überschrift = eine Zeilenhöhe).
  - Test: SSR-Test prüft die CSS-Regeln der Überschrift in der Handy-`@media`-Regel; Kopf `tabellenKopf` aus `zustellungModell.ts` bleibt textgleich.

### #3530 Orte

- **AC-18:** Given die Orte-Liste im Orte-Editor / When die Zeilen gerendert werden / Then bleibt der Ziehgriff (`DragHandle`) textlos mit `aria-label` und die Reihenfolge per Tastatur (Leertaste/Pfeile) sortierbar (Freigabe feat_3007 AC-8).
  - Test: SSR-Test von `CompareTabs`/`Listenzeile` prüft `aria-label` am Griff und dessen Fokusfähigkeit; Tastaturtest bleibt grün.

### Freigaben und Abschluss

- **AC-19:** Given die Freigabe-Einträge dieses Pakets / When `elementliste_freigaben.json` bzw. `elementliste_besitzer.json` ausgewertet wird / Then enthält sie je einen Eintrag mit `grund` und `spec`-Stelle für: Handy-Etappenkarten (F5, `mobile_stages_tab_listen_only.md`), Ziehgriff (feat_3007 AC-8), Gelb-Token Kontrast (feat_2913_s3_bausteine AC-11), Ampel-Teilung (feat_2794 §4), Dringlichkeit „–“ (feat_2795 AC-17), Region-Oberzeile (fix_3438_wetter_ganzseite.md Punkt 2c), Stift-Symbol.
  - Test: `elementliste_freigaben_3439.test.ts` und `elementliste_besitzer_kern.test.ts` bleiben grün; neuer Test prüft, dass jeder genannte Eintrag `grund` und `spec` hat und die Spec-Datei existiert.

- **AC-20:** Given alle geänderten Bausteine / When die Wächter und Katalogtests laufen / Then sind `bausteine_waechter*` und `keine_hartkodierten_nutzertexte` grün, DE und EN des Katalogs sind schlüsselgleich, und neue Maße kommen aus Tokens.
  - Test: `node --test` der Wächter und Katalog-Paritätstest.

- **AC-21:** Given Trip, Orte, ein Ort und der Anlegen-Editor / When die geteilten Bausteine geändert sind / Then wirkt jede Änderung über dieselben geteilten Bausteine (keine Compare-Pendants), Datenwege, Nutzertrennung und die vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS) bleiben unberührt, und der Anlegen-Editor rendert fehlerfrei.
  - Test: SSR-Tests beider Kontexte `route` und `vergleich`; Bausteine-Wächter (Pendant-Sperre) grün; kein Diff in `internal/`, `api/`, `src/`.

- **AC-22:** Given das Paket ist auf Staging ausgeliefert / When der Abnahme-Lauf `abnahme-3009-ganzseite` gegen Staging läuft und der Agent `mockup-bildpruefer` die Bilder liest / Then meldet er jede im Vorlauf gelistete Abweichung als „gleich“ oder als Freigabe mit Spec-Stelle.
  - Test: Staging-Ganzseitenlauf mit Soll/Ist-Bildern (`scripts/soll_ist_bild.py`) und Bildprüfer-Bericht; Ergebnis im Issue #3009 dokumentiert.

## Test Plan

### Automated Tests (TDD RED)

- [ ] SSR-Tests (`node --test`, echte Komponenten, kein Mock-Theater) je AC-1 bis AC-18: gerenderte Texte, Klassen und die wirksamen CSS-Regeln der Bausteine (Mono/Versal-Labels, Knopf ohne Rahmen bei ≥44 px, Zahlformat DE/EN, „1 Kandidat“, „Morgen · von Hand“, Titel-Clamp, Brotkrume einzeilig, Was-steht-wo ohne Wortmitte-Trennung, AlarmAbKopf ohne harte Trennlinien, Nicht-im-Briefing auf Kartenhintergrund, Zurücksetzen als leiser Textknopf).
- [ ] Katalog-Parität DE/EN und Wächter `keine_hartkodierten_nutzertexte`, `bausteine_waechter*` grün.
- [ ] Freigabe-Einträge (AC-19): `elementliste_freigaben_3439.test.ts`/`elementliste_besitzer_kern.test.ts`-Muster, je Freigabe `grund` + existierende `spec`-Datei.
- [ ] Bestandstests angepasst und grün (#3196/#3197-Tempo, `was_steht_wo_karte*`, `stage_card_km_gpx_distanz`, Kopf- und Zustellungstests).

### Live-E2E (nach Push, Staging)

- [ ] Abnahme-Lauf `abnahme-3009-ganzseite.staging.spec.ts` (DE/EN, 1280/390) und `mockup-bildpruefer` inkl. Wetter-Streifen (AC-21/AC-22); Sonnenstunden-Auflösung auf Staging (AC-12).

## Definition of Done

- [ ] Alle ACs erfüllt, Kern-Tests grün, Adversary mit Mutations-Gegenprobe VERIFIED
- [ ] Staging-Abnahme-Lauf grün, Bildprüfer: jede gelistete Abweichung „gleich“ oder Freigabe mit Spec-Stelle
- [ ] Trip, Orte, ein Ort und Anlegen-Editor ohne Regression; DE und EN
- [ ] Issues #3527–#3530 mit Abschlusskommentar geschlossen; #3009 erneut abgenommen

## Known Limitations

- Bildprüfer-Ergebnis ist Bildlesen; harte Nachweise liefern die SSR-Tests der CSS- und Textwerte.
- Datumsfeld überlappt „TRIP-START“: eigenes Issue #3220, nicht in diesem Paket.
- Ampel-Balken behalten die Grenzen-basierte Skala (Freigabe Variante B); die feste Mockup-Skala entfällt bewusst.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Optik-Angleichung und Freigaben auf Basis bestehender Entscheide (ADR-0097, ADR-0104, ADR-0108, genannte Specs); keine neue Entscheidungsfläche.

## Changelog

- 2026-11-28: Initial spec created
- 2026-11-29: Nach Adversary (BROKEN, F001–F003): AC-2a Tempo-Eingabe-Parsing, AC-3 Handy-Tempo nebeneinander + Höhen-Ratsche, AC-8 Chip-Abstand bleibt 18px (Touch-Ziele) als Freigabe
- 2026-11-29: AC-10 nach Abnahme #3009 korrigiert (Umbruch ohne Trennstrich)
