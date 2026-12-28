// Ratsche fuer Issue #2276 Scheibe S6a (Epic #2345) — AC-2 und AC-3.
// Spec: docs/specs/modules/rework_2276_s6a_totcode_und_ratsche.md
//
// ZWECK
// -----
// Friert die Zahl UND die Fundorte der `context ===`/`context !==`-
// Verzweigungen unter `frontend/src/lib/components/shared/` als benannte
// `Datei:Zeile`-Liste ein. Erst damit laesst sich in S6b–S6f nachweisen, dass
// eine HERKUNFT-Verzweigung wirklich ENTFERNT statt nur verschoben wurde —
// eine bloße Zahl wuerde ein Verschieben nicht von einem Entfernen
// unterscheiden.
//
// KEIN VERZEICHNIS-SCAN FUER DIE SOLL-SEITE. Die Soll-Liste unten ist
// eingefrorene Literal-Daten. Wuerde der Waechter seine Soll-Menge zur
// Laufzeit selbst aus dem Verzeichnis herleiten, waere er vakuum-gruen: ein
// versehentliches Leeren der Ist-Liste wuerde ihn nicht scheitern lassen
// (bekanntes Muster, Memory
// `ratsche_leeren_macht_den_abhaengigen_test_vakuum_gruen`). Gemessen wird
// deshalb Soll (Literal) gegen Ist (echter Zaehlbefehl) — in BEIDEN
// Richtungen.
//
// 🔴 STAND S6c (Issue #2276): der Zeilenzahl-Vertrag unten gilt fuer
// `AlarmeTab.svelte` in DIESER Scheibe NICHT — dort werden 14 Eintraege bewusst
// gestrichen und 4 auf neue Zeilennummern nachgefuehrt. Begruendung und genaue
// Auflage: Kommentar an `EINGEFROREN` weiter unten.
//
// 🔴 STAND S6d (Issue #2276): dieselbe Ausnahme gilt ZUSAETZLICH fuer
// `corridor-editor/CorridorEditor.svelte` und
// `corridor-editor/CorridorEditorMobile.svelte` — dort werden 6 Eintraege
// gestrichen und 22 auf neue Zeilennummern nachgefuehrt, per
// `BLEIBT_MIT_INHALT` inhaltlich gefesselt.
//
// 🔴 STAND S6e (Issue #2276, Spec `rework_2276_s6e_versand.md`,
// Design-Entscheidung 5): die Ausnahme gilt ZUSAETZLICH fuer
// `VersandTab.svelte` — mit ANDERER Bilanz als S6c/S6d: 0 Eintraege werden
// gestrichen, genau die drei in RED unter `VersandTab.svelte:284/294/330`
// gefuehrten Eintraege (der Wirkort-Guard des Selbst-Speicher-Effekts und die
// Markup-Weiche `{#if context === 'route'} … {:else if context ===
// 'vergleich'}` selbst) sind in GREEN gemessen auf `:348/358/394`
// nachgefuehrt und per `BLEIBT_MIT_INHALT` inhaltlich gefesselt. Grund: der
// Umbau auf Wertprops fuegt im SCRIPT-Teil
// (acht Wertprops + drei Legacy-Lesewerte + neun Rueckrufe) mehr Zeilen hinzu,
// als er entfernt — die drei Zeilennummern verschieben sich nach unten, ohne
// dass sich an der Bedingung selbst etwas aendert. TDD RED (diese Scheibe)
// setzt NUR diese Vertragserweiterung; die neu gemessenen Zeilennummern samt
// `BLEIBT_MIT_INHALT`-Eintraegen traegt GREEN nach (Muster S6d). Deshalb bleibt
// `EINGEFROREN_SOLL_ANZAHL` unveraendert bei 47 — anders als bei S6c/S6d
// aendert S6e die Gesamtzahl nicht.
//
// 🔴 STAND S6g (Issue #2276, Spec `rework_2276_s6g_wetter_metriken_wertprops.md`,
// Design-Entscheidung 8): die Ausnahme gilt ZUSAETZLICH fuer
// `WeatherMetricsTab.svelte` — Bilanz wie S6e: 0 Eintraege werden gestrichen,
// die fuenf bestehenden Eintraege `WeatherMetricsTab.svelte:545/560/589/602/1323`
// (die `context === 'route'`/`context === 'vergleich'`-Bedingungen und die
// Markup-Gabelung) werden in GREEN auf ihre neu gemessenen Zeilennummern
// nachgefuehrt und per `BLEIBT_MIT_INHALT` mit wortgleichem Bedingungstext
// inhaltlich gefesselt. Grund: die zehn Wertprops + neun Rueckrufe im
// SCRIPT-Teil liegen alle OBERHALB dieser Zeilen — ihre Verschiebung nach
// unten ist eine reine Positionsfolge, kein Verhaltensbefund. TDD RED (diese
// Scheibe) setzt NUR diese Vertragserweiterung; die neuen Zeilennummern samt
// `BLEIBT_MIT_INHALT`-Eintraegen traegt GREEN nach (Muster S6d/S6e).
// `weather-metrics-tab/weatherMetricsCompareSave.ts:534` bleibt AUF SEINER
// ZEILE (alter, positionsbasierter Vertrag); die Textaenderung dort
// (`!!p.wiz` -> `!!p.zustand`) bekommt bewusst KEINE Fesselung (Spec,
// Design-Entscheidung 6/9). `EINGEFROREN_SOLL_ANZAHL` bleibt bei 47.
//
// TDD RED (Stand `73f504c9`)
// -------------------------
// Beim Stand vor S6a liefert der Zaehlbefehl 69 Fundstellen. Die eingefrorene
// Soll-Liste hat 68 Eintraege: `WeatherMetricsTab.svelte:577` fehlt darin
// absichtlich, weil AC-1 dieser Scheibe genau diese TOTE Bedingung entfernt
// (`(context === 'vergleich' || context === 'route')` ist fuer beide Werte des
// Union-Typs wahr). Der Test ist deshalb VOR der Implementierung ROT mit
// „Ist-Eintrag zusaetzlich: WeatherMetricsTab.svelte:577" und wird GRUEN,
// sobald der Rueckbau erfolgt ist.
//
// 🔴 VERTRAG AN DIE IMPLEMENTIERUNG (S6a, /50): Die Kommentar-Bereinigung der
// sieben `buildHubPutPayload`-Nennungen ist eine ERSETZUNG AN ORT UND STELLE,
// NIEMALS ein Loeschen von Zeilen. Dasselbe gilt fuer den Kommentarblock
// oberhalb der toten Bedingung in `WeatherMetricsTab.svelte` und fuer die
// Ersetzung der toten Bedingung selbst (eine Zeile -> eine Zeile). Grund:
// unterhalb dieser Stellen liegen weitere eingefrorene Fundstellen
// (`WeatherMetricsTab.svelte:589/602/1273/1323`,
// `weather-metrics-tab/weatherMetricsCompareSave.ts:534`,
// `versandVergleichSpeicherung.ts:221`,
// `wetter-tab/wertebereicheVergleichSpeicherung.ts:200`), deren
// Zeilennummern sonst verrutschen. Wird dieser Waechter waehrend `/50` rot:
// die Zeilenzahl der bearbeiteten Datei wiederherstellen — NICHT die
// eingefrorene Liste nachziehen.
//
// Ausfuehrung:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test \
//     src/lib/components/shared/__tests__/context_herkunft_zweige_eingefroren.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { execSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

/** Wurzel der Messflaeche — relativ zur EIGENEN Testdatei aufgeloest, nie
 *  ueber einen festen Hauptrepo-Pfad (sonst falsches Gruen aus dem Worktree). */
const SHARED = join(dirname(fileURLToPath(import.meta.url)), '..');

/** Eingefrorener Zaehlbefehl aus der Spec, Abschnitt „Eingefrorener
 *  Zaehlbefehl" — wortgleich. Wird mit `SHARED` als cwd ausgefuehrt. */
const ZAEHLBEFEHL =
	`grep -rn 'context ===\\|context !==' . --include='*.svelte' --include='*.ts'` +
	` | grep -v __tests__ | grep -vE ':\\s*(\\*|//|/\\*)'`;

/**
 * Eingefrorene Soll-Liste (46 Fundstellen seit #2287; vorher 47) — Zielzustand NACH S6a (Totcode),
 * S6b (Guard-Rueckbau) UND S6c (Alarme-Flaeche auf Wertprops). Die Kategorien
 * HERKUNFT/FACHLICH/DARSTELLUNG stehen im Spec-Anhang, nicht hier — diese
 * Ratsche misst Fundorte, nicht Absichten.
 *
 * TDD RED (S6c): solange die 14 in der Schicksals-Tabelle als FAELLT markierten
 * AlarmeTab-Zweige im Quelltext stehen, meldet der Mengenvergleich sie als
 * „zusaetzlich" — das ist der rote Ausgangszustand dieser Scheibe. Gruen wird
 * er, wenn der Vergleichs-Zweig auf Wertprops steht und /50 die vier
 * verbliebenen Eintraege auf ihre NEUEN Zeilennummern nachgefuehrt hat.
 *
 * 🔴 VERTRAG AN S6c /50 — er ERSETZT den Zeilenzahl-Vertrag von S6a/S6b fuer
 * DIESE Scheibe (Spec `rework_2276_s6c_alarme.md`, Design-Entscheidung 1):
 * In `AlarmeTab.svelte` entstehen rund 24 neue Prop-Zeilen OBERHALB aller
 * eingefrorenen Eintraege. Zeilenzahl-Wiederherstellung waere hier Verrenkung,
 * nicht Sorgfalt — deshalb gilt ausnahmsweise:
 *   * die 14 FAELLT-Eintraege werden BEWUSST gestrichen (Begruendung je
 *     Eintrag in der Commit-Nachricht, im selben Commit wie der Rueckbau),
 *   * die 4 BLEIBT-Eintraege werden auf ihre neu gemessenen Zeilennummern
 *     nachgefuehrt — geprueft wird, dass der BEDINGUNGSTEXT derselbe ist
 *     (siehe Kommentar an der Liste), nicht die Position,
 *   * `alarme-tab/alarmeTabSections.ts:27/:38/:42` bleiben unberuehrt; ihre
 *     Zeilennummern duerfen sich NICHT verschieben.
 *
 * 🔴 VERTRAG AN S6d /50 (Spec `rework_2276_s6d_wertebereiche.md`,
 * Design-Entscheidung 5): der Zeilenzahl-Vertrag gilt ZUSAETZLICH NICHT fuer
 * `corridor-editor/CorridorEditor.svelte` und
 * `corridor-editor/CorridorEditorMobile.svelte`. Der Umbau auf Wertprops legt
 * rund 30 Prop-Zeilen OBERHALB aller eingefrorenen Eintraege dieser beiden
 * Dateien an; Zeilenzahl-Wiederherstellung waere hier Verrenkung, nicht
 * Sorgfalt. Deshalb gilt fuer sie:
 *   * die 6 FAELLT-Eintraege (3 Desktop/Mobil-Paare: der `getContext`-Zugriff
 *     selbst und die beiden reinen Quellenwahlen `originalLevels` und
 *     `originalActiveMetricKeys`) werden BEWUSST gestrichen,
 *   * die 22 BLEIBT-Eintraege werden auf ihre neu gemessenen Zeilennummern
 *     nachgefuehrt und sind ALLE in `BLEIBT_MIT_INHALT` gefesselt — geprueft
 *     wird der Bedingungstext, nicht die Position,
 *   * `wetter-tab/corridorEditorState.ts:331` (seit #4020 C2 :72) und
 *     `wetter-tab/wertebereicheVergleichSpeicherung.ts:200` bleiben AUF
 *     IHRER ZEILE; fuer sie gilt weiterhin der alte, positionsbasierte
 *     Vertrag. Die Textaenderung an :200 (`!!p.ws` -> `!!p.zustand`) bekommt
 *     bewusst KEINE Fesselung (Spec, Design-Entscheidung 3).
 * 🔴 VERTRAG AN S6e /50 (Spec `rework_2276_s6e_versand.md`, Design-Entscheidung
 * 5): der Zeilenzahl-Vertrag gilt ZUSAETZLICH NICHT fuer `VersandTab.svelte`.
 * Anders als S6c (14/4) und S6d (6/22) aendert sich hier die Gesamtzahl NICHT:
 *   * 0 Eintraege werden gestrichen,
 *   * die drei bestehenden Eintraege (in RED `VersandTab.svelte:284/294/330`,
 *     in GREEN gemessen `:348/358/394` — der Wirkort-Guard des
 *     Selbst-Speicher-Effekts und die Markup-Weiche `{#if context === 'route'}
 *     … {:else if context === 'vergleich'}` selbst) sind auf ihre neu
 *     gemessenen Zeilennummern nachgefuehrt und in `BLEIBT_MIT_INHALT`
 *     gefesselt — geprueft wird der Bedingungstext, nicht die Position,
 *   * `versandVergleichSpeicherung.ts:221` bleibt AUF SEINER ZEILE; fuer sie
 *     gilt weiterhin der alte, positionsbasierte Vertrag. Die Textaenderung an
 *     :221 (`!!p.wiz` -> `!!p.zustand`) bekommt bewusst KEINE Fesselung (Spec,
 *     Design-Entscheidung 4/6).
 * 🔴 VERTRAG AN S6g /50 (Spec `rework_2276_s6g_wetter_metriken_wertprops.md`,
 * Design-Entscheidung 8): der Zeilenzahl-Vertrag gilt ZUSAETZLICH NICHT fuer
 * `WeatherMetricsTab.svelte`. Bilanz wie S6e, die Gesamtzahl bleibt 47:
 *   * 0 Eintraege werden gestrichen,
 *   * die fuenf bestehenden Eintraege (in RED `WeatherMetricsTab.svelte:545/
 *     560/589/602/1323`) werden auf ihre in GREEN neu gemessenen Zeilennummern
 *     nachgefuehrt und in `BLEIBT_MIT_INHALT` mit wortgleichem Bedingungstext
 *     gefesselt — geprueft wird der Bedingungstext, nicht die Position,
 *   * `weather-metrics-tab/weatherMetricsCompareSave.ts:534` bleibt AUF SEINER
 *     ZEILE; fuer sie gilt weiterhin der alte, positionsbasierte Vertrag. Die
 *     Textaenderung an :534 (`!!p.wiz` -> `!!p.zustand`) bekommt bewusst KEINE
 *     Fesselung (Spec, Design-Entscheidung 6/9).
 *
 * Fuer alle Dateien AUSSERHALB von `AlarmeTab.svelte`, den beiden
 * Corridor-Bausteinen, `VersandTab.svelte` UND `WeatherMetricsTab.svelte` gilt
 * der alte Vertrag unveraendert weiter: verschobene Zeilennummer = Befund, kein
 * Nachtrag.
 */
const EINGEFROREN: readonly string[] = [
	// #3969: die drei letzten AlarmeTab-Eintraege (`:270`, `:555`, `:573`) entfallen mit der
	// geloeschten Datei.
	// S6e: alle DREI VersandTab-Eintraege bleiben (0 gestrichen) — sie sind
	// Wirkort-/Darstellungs-Weichen, kein `wiz`-Symptom. Ihre Zeilennummern
	// verschoben sich durch die elf neuen Prop-Zeilen im Skript-Teil; die neuen
	// sind gemessen und unten in BLEIBT_MIT_INHALT inhaltlich gefesselt.
	// 🔴 Issue #2293 Scheibe S2 (#2448): zusaetzliche Verschiebung um 8 Zeilen
	// durch den neunten Klasse-A-Prop `sendPremiumSms` (Prop-Deklaration,
	// Destrukturierung, `werte()`-Bruecke) — `:348/:358/:394` -> `:356/:366/:402`.
	// 🔴 Issue #3155 (B4): Karte „Mehrtages-Trend" entfernt (Trend-State, Props
	// und Haken weg, Vorbelegungs-Konstante neu) — `:360/:370/:406` ->
	// `:359/:369/:401`, Bedingungen byte-identisch, unten inhaltlich gefesselt.
	// Bug #2454 Fix-Loop 1 (Rebase auf origin/main 2026-09-30, ueberlagert
	// #2422 S2a): initFromTrip()-Bucket-Zerlegung als computeInitialBuckets()
	// nach metricsEditor.ts ausgelagert, die Markup-Weiche zusaetzlich durch
	// das Auslagern der moveMetric()/Kanal-Durchschreibung-Logik als
	// toggleGlobalMetric() nach channelMetricLayouts.ts. Bedingungstext in
	// allen fuenf Faellen unveraendert; Zeilennummern per Zaehlbefehl am
	// tatsaechlichen Stand nach dem Rebase nachgemessen (nicht aus einer der
	// beiden Vorversionen zurueckgerechnet).
	// 🔴 Issue #1721 (Spec fix_1721_nachtausgabe.md): +13/+13/+13/+13/+28 Zeilen
	// durch Schalter-State, Snapshot-Felder und Handler; Bedingungen unveraendert,
	// nachgemessen (Inhalt unten in BLEIBT_MIT_INHALT gefesselt). NEU :2042 —
	// `{#if !createMode && context === 'route'}` des Schalters "Nacht-
	// Stundentabelle in der Mail zeigen": die Nacht-Stundentabelle gibt es nur in
	// der Trip-Mail, der Ortsvergleich hat keinen Nachtblock (Pendant-Sperre,
	// dokumentierte einseitige Anlage). Soll 47 → 48.
	// #3276: alle vier -15 (Wertprops/Rueckrufe hourly*/outlook* und Stundenverlauf-Import
	// oberhalb entfernt), Bedingungen unveraendert, nachgemessen, unten gefesselt.
	// 🔴 Issue #2792 S1a: die beiden Markup-Zweige um 10 Zeilen nach unten
	// (Ampel-Zustand, Anwenden, Nutzlast im Script-Teil); Bedingungen
	// unveraendert, nachgemessen, Inhalt unten gefesselt.
	// #3196: beide -7 (Vorlagen-Vorbelegung haengt an der Fortbewegung: Tabelle von 11 auf 4 Eintraege),
	// Bedingungen unveraendert, nachgemessen, Inhalt unten gefesselt.
	// #3276: -66 (Ausblick-Handler, Bruecken-Faelle und Rueckrufe des Vergleichs entfernt).
	// #2794 S3a: Schalter Nacht-Stundentabelle +4 verschoben, Text unveraendert.
	// #2931 (Rueckbau DayWindowCard/Tagesfenster-Abschnitt): alle sechs WeatherMetricsTab-
	// Eintraege nach oben verschoben (-7/-7/-7/-7/-20/-89: entfallene Prop onDayWindowChange,
	// Import und Abschnitts-Markup); keiner entfiel, Bedingungen unveraendert, unten gefesselt.
	// #3047 H1: +1 (Prop `grundauswahl` am Stundenverlauf-Mount im Vergleichs-Zweig
	// oberhalb), #3061/#3047 J5: null-Grundauswahl der Ausblick-Einbettung oberhalb
	// zeilenneutral zusammengefuehrt (+0), Bedingung unveraendert, nachgemessen, unten gefesselt.
	// #3196: -7, s. o.; #3190: +18 (Speichern-Karte unter die Profil-Karte oberhalb verschoben,
	// Umschalter-Props am Auslöser), Bedingung unveraendert, nachgemessen, unten gefesselt.
	// #3276: -129 (zusaetzlich die Mounts Stundenverlauf/Ausblick des Vergleichs entfernt).
	// #3385: `versand-tab/vtBriefingChannelsText.ts:22/:29` mit der Waise geloescht (Soll 13 → 10).
	// #2794 S3a Teil-PR 4a (AC-31): die 22 Corridor-Eintraege (CorridorEditor.svelte 11,
	// CorridorEditorMobile.svelte 11) entfallen mit der entfernten Oberflaeche — eine
	// ENTFERNTE Verzweigung, keine verschobene. Die Logik-Weiche der Korridor-Logik zog mit
	// dem Modul nach wetter-tab/ um (Zeile unveraendert, nur der Pfad). Soll 48 → 26.
	// #4020 C2: der tote Route-Teil oberhalb ist geloescht; dieselbe Weiche
	// (`supportsMark`, `if (context !== 'route') return true;`) rueckt von :331 auf :72.
	'wetter-tab/corridorEditorState.ts:72',
	// #3385: `versand-tab/VTSchedulePlan.svelte:72` mit der Waise geloescht (Soll 13 → 10).
	// #3969: `alarme-tab/alarmeTabSections.ts:27/:38` mit der Datei geloescht (Soll 7 → 2).
	// #3276: -5 (Durchreicher hourly_/outlook_* und Import entfernt), Weiche unveraendert.
	// #3298: -1 (Durchreicher outlookEnabled entfernt), Weiche unveraendert.
	// #3741: `wetter-tab/wertebereicheVergleichSpeicherung.ts:203` (Weiche in
	// `wertebereicheVergleichSpeicherungAktiv`) mit der toten Funktion ersatzlos gestrichen —
	// eine ENTFERNTE, keine verschobene Verzweigung (Soll 2 → 1).
	// Issue #1743: der geteilte Baustein „Wetter-Metriken + Versand" waehlt den
	// Versand-Inhalt nach Herkunft — Trip-Hub ueber BriefingScheduleTab (route ohne
	// createMode), Vergleich und Trip-Anlegen ueber den EINEN VersandTab. Diese Weiche
	// ersetzt die bisherigen Direkt-Mounts in TripTabs/CompareTabs/den Anlege-Seiten.
];

/** Erwartete Laenge als zweite, unabhaengige Schranke gegen ein
 *  versehentliches Kuerzen des Literals oben. */
// Issue #2287 (AC-11): `alarme-tab/alarmeTabSections.ts:42` (`wertebereicheTabId`,
// Verzweigung nach context) BEWUSST gestrichen — die Funktion entfaellt, beide Hubs
// springen mit derselben Kennung `wertebereiche`. Soll 47 → 46.
// Issue #1743: `WetterMetrikenVersandPanel.svelte:66` nachgetragen (neue Herkunfts-
// Weiche des geteilten Bausteins). Soll 46 → 47.
// Issue #1721: `WeatherMetricsTab.svelte:2042` nachgetragen (Nacht-Stundentabelle-
// Schalter nur im Trip, kein Compare-Pendant — Spec fix_1721_nachtausgabe.md).
// Soll 47 → 48.
// #2794 S3a Teil-PR 4a: CorridorEditor/CorridorEditorMobile entfernt (22 Eintraege). Soll 48 → 26.
// #3155 (B4): VTSchedulePlan-Weiche `isRoute` mit der Karte „Mehrtages-Trend" entfernt. Soll 26 → 25.
// #3276: Vergleichs-Weiche `COMPARE_ONLY_SECTIONS` in weatherMetricsTabSections.ts entfernt. Soll 25 → 24.
// #3297/#3020: VersandTab (3), WeatherMetricsTab (6), weatherMetricsTabSections.ts (1) und
// WetterMetrikenVersandPanel (1) geloescht — 11 ENTFERNTE Verzweigungen. Soll 24 → 13.
// #3385: vtBriefingChannelsText.ts (2) und VTSchedulePlan.svelte (1) als Waisen geloescht —
// 3 ENTFERNTE Verzweigungen. Soll 13 → 10.
// #3389: `versandVergleichSpeicherung.ts:236` und `weatherMetricsCompareSave.ts:364` (die beiden
// `…SpeicherungAktiv`-Weichen) mit den toten Exporten gelöscht — 2 ENTFERNTE Verzweigungen. Soll 10 → 8.
// #3458: AlarmeTab-Weiche der Beispielwarnung (AlertPreviewCard) mit dem Abschnitt 'sample' entfernt —
// 1 ENTFERNTE Verzweigung. Soll 8 → 7.
// #3969: AlarmeTab.svelte (3) und alarmeTabSections.ts (2) geloescht — 5 ENTFERNTE Verzweigungen. Soll 7 → 2.
// #3741: -1 — `wertebereicheVergleichSpeicherung.ts:203` (`wertebereicheVergleichSpeicherungAktiv`) mit dem
// toten Export geloescht — 1 ENTFERNTE Verzweigung. Soll 2 → 1.
const EINGEFROREN_SOLL_ANZAHL = 1;

// #3969: die Inhalts-Fesselung `BLEIBT_MIT_INHALT` (zuletzt drei AlarmeTab-Eintraege) entfaellt mit
// ihrem letzten Eintrag. Die beiden verbliebenen Eintraege gelten nach dem positionsbasierten
// Vertrag oben (verschobene Zeilennummer = Befund, kein Nachtrag).

/** Reines Mengen-Delta in BEIDEN Richtungen. Bewusst als eigene Funktion, weil
 *  AC-3 verlangt, dass ein FEHLENDER Soll-Eintrag den Waechter genauso rot
 *  macht wie ein ZUSAETZLICHER Ist-Eintrag — eine Einbahn-Pruefung
 *  („jeder Ist-Eintrag steht im Soll") waere blind gegen das Leeren der
 *  Ist-Liste. */
export function vergleicheZweigListen(
	soll: readonly string[],
	ist: readonly string[]
): { fehlt: string[]; zusaetzlich: string[] } {
	const sollMenge = new Set(soll);
	const istMenge = new Set(ist);
	return {
		fehlt: soll.filter((e) => !istMenge.has(e)),
		zusaetzlich: ist.filter((e) => !sollMenge.has(e))
	};
}

/** Fuehrt den eingefrorenen Zaehlbefehl aus und normalisiert auf
 *  `Datei:Zeile`. Bricht ab, wenn eine Ausgabezeile nicht dem erwarteten
 *  `grep -rn`-Format entspricht (Format-Drift wuerde sonst als „alles fehlt"
 *  erscheinen). */
function messeIstListe(): string[] {
	let ausgabe = '';
	try {
		ausgabe = execSync(ZAEHLBEFEHL, {
			cwd: SHARED,
			encoding: 'utf-8',
			shell: '/bin/bash'
		});
	} catch (e) {
		// grep endet mit 1, wenn die Pipeline leer bleibt — dann bleibt `ausgabe`
		// leer und der Mengenvergleich unten schlaegt mit „alles fehlt" fehl.
		ausgabe = (e as { stdout?: string }).stdout ?? '';
	}
	return ausgabe
		.split('\n')
		.filter((z) => z.trim() !== '')
		.map((z) => {
			const m = /^\.\/(.+?):(\d+):/.exec(z);
			assert.ok(m, `Zeile passt nicht zum grep -rn-Format: ${JSON.stringify(z)}`);
			return `${m[1]}:${m[2]}`;
		});
}

describe('AC-2: eingefrorene HERKUNFT-Zweig-Liste deckt sich mit dem Ist-Stand', () => {
	test('Messflaeche ist ueberhaupt erreichbar (Schutz gegen falsches cwd)', () => {
		assert.ok(
			existsSync(join(SHARED, 'wetter-tab', 'corridorEditorState.ts')),
			`SHARED zeigt nicht auf frontend/src/lib/components/shared (aufgeloest: ${SHARED})`
		);
	});

	test('die eingefrorene Soll-Liste ist unversehrt (Anzahl laut EINGEFROREN_SOLL_ANZAHL, keine Duplikate)', () => {
		assert.strictEqual(
			EINGEFROREN.length,
			EINGEFROREN_SOLL_ANZAHL,
			'EINGEFROREN wurde gekuerzt oder erweitert, ohne EINGEFROREN_SOLL_ANZAHL nachzufuehren'
		);
		assert.strictEqual(
			new Set(EINGEFROREN).size,
			EINGEFROREN.length,
			'EINGEFROREN enthaelt Duplikate — der Mengenvergleich waere verfaelscht'
		);
	});

	test('Soll und Ist sind mengengleich — kein Eintrag fehlt, keiner kommt hinzu', () => {
		const ist = messeIstListe();
		const { fehlt, zusaetzlich } = vergleicheZweigListen(EINGEFROREN, ist);
		const alsListe = (e: string[]) => (e.length === 0 ? '—' : e.join(', '));
		assert.deepStrictEqual(
			{ fehlt, zusaetzlich },
			{ fehlt: [], zusaetzlich: [] },
			'HERKUNFT-Zweig-Ratsche verletzt.\n' +
				`  Soll (eingefroren): ${EINGEFROREN.length}\n` +
				`  Ist (Zaehlbefehl):  ${ist.length}\n` +
				`  Soll fehlt im Ist (Zeile verschoben oder entfernt): ${alsListe(fehlt)}\n` +
				`  Ist nicht im Soll (neue oder verschobene Verzweigung): ${alsListe(zusaetzlich)}\n` +
				'  Eine ENTFERNTE Verzweigung wird bewusst nachgetragen (Liste kuerzen);\n' +
				'  eine VERSCHOBENE Zeilennummer ist ein Befund, kein Nachtrag.'
		);
	});
});

describe('AC-3: Rueckdreh-Gegenprobe — ein fehlender Soll-Eintrag macht rot', () => {
	// Diese beiden Tests sind bereits in der RED-Phase gruen. Sie pruefen nicht
	// das Feature, sondern die Schutzwirkung der Ratsche selbst: dass der
	// Mengenvergleich BEIDE Richtungen meldet. Ohne sie koennte ein spaeterer
	// Umbau die `fehlt`-Richtung stillschweigend fallen lassen — und genau dann
	// wuerde ein Leeren der Ist-Liste unbemerkt durchgehen.
	// Der eigentliche AC-3-Nachweis ist der Mutations-Lauf im Adversary-Schritt:
	//   1. eine beliebige Zeile aus `EINGEFROREN` oben entfernen,
	//   2. NUR diese Datei laufen lassen,
	//   3. erwartet: genau dieser Waechter rot, kein anderer.

	test('ein aus dem Soll entfernter Eintrag erscheint als „zusaetzlich" im Ist', () => {
		const ist = [...EINGEFROREN];
		const sollGekuerzt = EINGEFROREN.slice(1);
		const { fehlt, zusaetzlich } = vergleicheZweigListen(sollGekuerzt, ist);
		assert.deepStrictEqual(fehlt, []);
		assert.deepStrictEqual(
			zusaetzlich,
			[EINGEFROREN[0]],
			'Das Entfernen einer Zeile aus der eingefrorenen Liste muss den Waechter rot machen'
		);
	});

	test('eine geleerte Ist-Liste meldet alle Soll-Eintraege als fehlend (kein Vakuum-Gruen)', () => {
		const { fehlt, zusaetzlich } = vergleicheZweigListen(EINGEFROREN, []);
		assert.strictEqual(fehlt.length, EINGEFROREN.length);
		assert.deepStrictEqual(zusaetzlich, []);
	});
});
