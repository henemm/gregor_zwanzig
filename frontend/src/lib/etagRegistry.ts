// Issue #1395 S3 — ETag-Registry und Schreib-Warteschlange je Trip.
// Spec: docs/specs/modules/issue_1395_s3_etag_registry.md
// Server-Vertrag: docs/specs/modules/issue_1395_s2_etag_ifmatch.md · ADR-0036
//
// Bewusst ein Modul-Singleton (anders als saveStatusStore.svelte.ts, das eine
// Instanz je Editor-Oberflaeche verlangt): der Stempel ist ein Frischezustand
// der RESSOURCE (der Trip), nicht der Editor-Instanz. Genau das braucht der
// Kernfall — die zwei aufeinanderfolgenden Schreibvorgaenge des Wetter-Reiters
// und der unabhaengige Auto-Save des Alarme-Reiters auf derselben Trip muessen
// denselben Stand sehen. Zwei Browser-Tabs sind ohnehin getrennte JS-Realms mit
// je eigener Registry; der Schutz zwischen ihnen kommt vollstaendig vom Server.

const knownEtags = new Map<string, string>();
const writeQueues = new Map<string, Promise<unknown>>();
// Issue #1433: Ressourcen, bei denen ein Schreibvorgang mit 412 abgelehnt wurde
// („jemand anderes hat inzwischen geaendert"). Der alte Stempel bleibt stehen,
// jeder weitere Schreibvorgang traegt ihn weiter und wird wieder abgelehnt —
// kein unbedingtes Schreiben nach einem 412. Endet nur durch `loescheKonflikt`
// (Retry nach frischem GET) oder Neuladen der Seite.
const konflikte = new Set<string>();

/** Markiert die Ressource als im Konflikt (der Stempel bleibt unveraendert). */
export function markiereKonflikt(tripId: string): void {
	konflikte.add(tripId);
	// Veraenderung des Eintrags im Sinne von F001: ein gleichzeitig laufender,
	// nicht serialisierter Lesevorgang darf seinen (nun fraglichen) Stempel nicht
	// still uebernehmen.
	bumpVersion(tripId);
}

/** true, solange nach einem 412 noch kein Retry den Konflikt aufgeloest hat. */
export function istKonflikt(tripId: string): boolean {
	return konflikte.has(tripId);
}

/** Hebt die Konflikt-Markierung auf (nur nach frischem GET der Ressource). */
export function loescheKonflikt(tripId: string): void {
	konflikte.delete(tripId);
}

/**
 * F001 — zaehlt JEDE Veraenderung des Eintrags einer Trip (Setzen wie Verwerfen).
 * Ein Vorgang ausserhalb der Warteschlange (Lesevorgang, Entlade-Flush) erkennt
 * damit beim Eintreffen, ob inzwischen ein juengerer Stand hinterlegt wurde, und
 * verwirft seinen eigenen, dann veralteten Stempel. Ohne das ueberschreibt eine
 * langsam zurueckkommende Leseantwort den frischeren Stand — und der naechste
 * Schreibvorgang bekommt `412`, obwohl niemand sonst etwas geaendert hat.
 */
const etagVersions = new Map<string, number>();

function bumpVersion(tripId: string): void {
	etagVersions.set(tripId, (etagVersions.get(tripId) ?? 0) + 1);
}

/** Aktueller Aenderungszaehler dieser Trip (0 = noch nie beruehrt). */
export function etagVersion(tripId: string): number {
	return etagVersions.get(tripId) ?? 0;
}

/**
 * Einen ETag tragen laut Server-Vertrag genau vier Pfade: `/api/trips/{id}`,
 * `/api/trips/{id}/weather-config` (S2), `/api/compare/presets/{id}` (S6) und
 * `/api/briefings/{id}/placements` (#3122 B2, Tabelle „Was steht wo“: Stempel des Abos —
 * derselbe wie beim Abo, deshalb dieselbe Warteschlange und dasselbe If-Match).
 * `/state`, `/waypoints/{wp}/confirm` und alle uebrigen Unterpfade matchen
 * bewusst NICHT — dort prueft der Server kein `If-Match` (S2 AC-15, S6 AC-15)
 * und liefert keinen Stempel.
 *
 * Beide Ressourcenarten teilen sich EINEN Schluesselraum — Eintraege liegen
 * unter der reinen Kennung, nicht unter dem Pfad.
 *
 * Issue #2276 S1 (Korrektur einer falschen Zusicherung): das Praefix `cp-`
 * (`newComparePresetID()`) tragen NUR NEU erzeugte Presets. Alt-Ortsvergleiche
 * im Bestand tragen Slug-Kennungen ohne Praefix (gemessen 2026-09-18:
 * `zillertal-t-glich`). Das Praefix allein schliesst eine Verwechslung mit
 * einer Trip-Kennung also NICHT aus.
 *
 * Issue #2359: die Eindeutigkeit einer Kennung ueber BEIDE Arten erzwingt der
 * Server (Wächter in `Store.SaveTrip`/`SaveComparePreset` -> `ErrKindConflict`,
 * `POST /api/trips` -> 409 `id_conflict`; bewacht durch
 * `internal/store/id_eindeutigkeit_test.go` und
 * `internal/handler/id_eindeutigkeit_test.go`). Es gibt also nie einen Trip
 * und einen Ortsvergleich mit derselben Kennung — EIN Schluesselraum genuegt,
 * die Registry wird bewusst NICHT nach Art geschluesselt.
 * Konsequenz fuer Aufrufer bleibt: die Ressourcenart NIE aus der Kennung ableiten,
 * immer uebergeben (s. `refreshResourceEtag` in `api.ts`).
 */
const RESOURCE_PATH_RE =
	/^\/api\/(?:trips\/([^/?#]+)(?:\/weather-config)?|compare\/presets\/([^/?#]+)|briefings\/([^/?#]+)\/placements)(?:[?#]|$)/;

/**
 * Ressourcen-Kennung eines Pfades (Trip oder Ortsvergleich), oder `null` fuer
 * alle uebrigen Pfade. Der Name stammt aus S3 und bleibt bewusst unveraendert —
 * ein Umbenennen beruehrte alle Aufrufer ohne Verhaltensgewinn.
 */
export function extractTripId(path: string): string | null {
	const match = RESOURCE_PATH_RE.exec(path);
	if (!match) return null;
	const id = match[1] ?? match[2] ?? match[3];
	try {
		return decodeURIComponent(id);
	} catch {
		return id;
	}
}

/** Zuletzt vom Server erhaltener Stand dieser Trip, oder `undefined`. */
export function getKnownEtag(tripId: string): string | undefined {
	return knownEtags.get(tripId);
}

/** Uebernimmt den vom Server gelieferten Stempel (Wert 1:1, inkl. Anfuehrungszeichen). */
export function setKnownEtag(tripId: string, etag: string): void {
	knownEtags.set(tripId, etag);
	bumpVersion(tripId);
}

/**
 * Uebernimmt den Stempel NUR, wenn der Eintrag seit `seenVersion` unberuehrt
 * blieb. Fuer alles, was nicht durch die Warteschlange serialisiert ist: sein
 * Stempel beschreibt den Stand zum Zeitpunkt SEINER Anfrage — verspaetet
 * eingetroffen waere er ein Rueckschritt. Nicht zu uebernehmen ist die sichere
 * Richtung: schlimmstenfalls laeuft der naechste Schreibvorgang ohne
 * Vorbedingung (Verhalten wie vor S3), statt faelschlich blockiert zu werden.
 */
export function setKnownEtagIfUnchanged(tripId: string, etag: string, seenVersion: number): boolean {
	if (etagVersion(tripId) !== seenVersion) return false;
	setKnownEtag(tripId, etag);
	return true;
}

/**
 * Stempel aus dem Seitenaufbau (Server-Naht) — nur, wenn diese Trip in dieser
 * Sitzung noch nie einen gefuehrt hat. Auch der Seitenaufbau ist ein
 * Lesevorgang, und sein Startzeitpunkt ist im Browser nicht greifbar: laeuft
 * `load()` erneut (Invalidierung), waehrend ein Speichervorgang unterwegs ist,
 * beschreibt sein Stempel den Stand VOR dem Speichern — derselbe Rueckschritt
 * wie F001. Ist schon etwas bekannt, ist der bekannte Wert mindestens so jung.
 */
export function adoptEtagFromPageLoad(tripId: string, etag: string): boolean {
	return setKnownEtagIfUnchanged(tripId, etag, 0);
}

/**
 * #4127: Traegt ein NEU geladener Seitenstand einen anderen Stempel als den
 * bekannten? Dann wurden die Daten woanders geaendert und die Seite muss sie
 * samt Stempel neu uebernehmen. Waehrend eigener Schreibvorgaenge: nein (der
 * geladene Stand kann aelter sein). `W/` ignorieren (komprimierte Antworten).
 */
export function istFremderStand(tripId: string, etag: string | undefined): boolean {
	if (!etag || hatOffeneSchreibvorgaenge(tripId)) return false;
	const stark = (wert: string | undefined) => wert?.replace(/^W\//, '');
	return stark(getKnownEtag(tripId)) !== stark(etag);
}

/**
 * Fix-Loop 1 (#1433, F003): Stempel beim AUFBAU einer frischen Seiteninstanz
 * (SvelteKit-Navigation weg und zurueck, Neuladen). Trip und Stempel kommen dort
 * gemeinsam vom Server und ersetzen den lokalen Stand — ein offener Konflikt dieser
 * Ressource endet damit („bleibt sichtbar, bis der Nutzer es ausfuehrt oder neu
 * laedt"). Ohne Konflikt gilt unveraendert die Regel von `adoptEtagFromPageLoad`.
 * NUR im Skript-Kopf der Seite aufrufen (einmal je Instanz), NIE in einem Effekt:
 * ein erneut laufendes `load()` bei gemounteter Seite haelt den alten `trip`.
 */
export function adoptEtagBeiSeitenaufbau(tripId: string, etag: string): boolean {
	if (konflikte.has(tripId)) {
		konflikte.delete(tripId);
		setKnownEtag(tripId, etag);
		return true;
	}
	return adoptEtagFromPageLoad(tripId, etag);
}

/**
 * Verwirft den gemerkten Stand. Noetig nach einem Vorgang, der die Trip-Datei
 * veraendert, ohne einen neuen Stempel zu liefern. Seit #1433 ruft `api.ts` es
 * NICHT mehr nach einem 412 auf (Konflikt-Sperre: `markiereKonflikt`) und
 * `PATCH /state` ersetzt es durch GET + gemeinsame Adoption.
 */
export function discardEtag(tripId: string): void {
	knownEtags.delete(tripId);
	bumpVersion(tripId);
}

/**
 * Setzt Registry, Warteschlangen und Zaehler zurueck — **ausschliesslich fuer
 * die Testisolation**. Im Produktivcode gibt es bewusst keinen Aufrufer.
 *
 * NICHT zur Laufzeit aufrufen, solange noch Anfragen unterwegs sein koennen:
 * der Zaehlerstand faengt danach wieder bei 0 an und wird also wiederverwendet.
 * Ein Nachzuegler, der sich vorher Stand 2 gemerkt hat, findet nach zwei
 * beliebigen weiteren Aenderungen an derselben Trip erneut Stand 2 vor — die
 * Pruefung in `setKnownEtagIfUnchanged` kann ihn dann nicht mehr von einem
 * frischen Vorgang unterscheiden und uebernimmt seinen laengst veralteten
 * Stempel (F001 durch die Hintertuer).
 *
 * Wer ein Zuruecksetzen bei Nutzerwechsel braucht, muss den Zaehler monoton
 * lassen (nur `knownEtags` leeren, `etagVersions` weiterlaufen lassen) ODER
 * laufende Anfragen ungueltig machen, etwa ueber eine Sitzungskennung, die in
 * `setKnownEtagIfUnchanged` mitgeprueft wird.
 */
export function clearEtagRegistry(): void {
	knownEtags.clear();
	writeQueues.clear();
	etagVersions.clear();
	konflikte.clear();
}

/** #3381: true, solange auf diese Trip ein Schreibvorgang unterwegs oder eingereiht ist. */
export function hatOffeneSchreibvorgaenge(tripId: string): boolean {
	return writeQueues.has(tripId);
}

/**
 * #3381: der Verlassen-Flush startet sofort (wartet nicht), aber jeder DANACH
 * eingereihte Schreibvorgang wartet auf sein Ende — und liest dann den Stempel,
 * den der Flush hinterlassen hat. Sonst traegt er den ueberholten Stempel und
 * bekommt 412.
 */
export function haengeBarriereAn(tripId: string, vorgang: Promise<unknown>): void {
	const ende = vorgang.then(
		() => undefined,
		() => undefined
	);
	const previous = writeQueues.get(tripId) ?? Promise.resolve();
	const tail = previous.then(() => ende);
	writeQueues.set(tripId, tail);
	void tail.then(() => {
		if (writeQueues.get(tripId) === tail) writeQueues.delete(tripId);
	});
}

/**
 * Reiht einen Schreibvorgang hinter jeden bereits laufenden Schreibvorgang auf
 * DIESELBE Trip ein — unabhaengig davon, welche Komponente ihn ausgeloest hat.
 * Verschiedene Trips laufen weiterhin nebeneinander. Ein fehlgeschlagener
 * Vorgaenger bricht die Kette NICHT ab (kein Domino).
 */
export function enqueueTripWrite<T>(tripId: string, fn: () => Promise<T>): Promise<T> {
	// `previous` ist immer ein Kettenschwanz (siehe `tail` unten) und scheitert
	// daher per Konstruktion nie — ein eigener Fehlerzweig hier waere toter Code.
	// Der Schutz gegen den Dominoeffekt sitzt ausschliesslich in `tail`: was
	// gespeichert wird, ist die um den Fehler bereinigte Fassung, sodass ein
	// gescheiterter Vorgaenger den Nachfolger nicht mitreisst.
	const previous = writeQueues.get(tripId) ?? Promise.resolve();
	const run = previous.then(fn);
	const tail = run.then(
		() => undefined,
		() => undefined
	);
	writeQueues.set(tripId, tail);
	void tail.then(() => {
		if (writeQueues.get(tripId) === tail) writeQueues.delete(tripId);
	});
	return run;
}

/** Platzhalter, der nie zu einem Server-Stand passt: ein Schreibvorgang damit bekommt 412 (F502). */
export const KEIN_STEMPEL_PLATZHALTER = '"gz-kein-stempel-vor-dem-holen"';

/**
 * #3378: legt den Stempel von VOR einem gescheiterten Nachladen zurueck. Der Stempel, den ein
 * halb gelesener GET (200 mit ETag, Rumpf abgebrochen) hinterlaesst, gehoert zu Daten, die der
 * Reiter nie gesehen hat. Gab es vorher keinen, gilt der Platzhalter (nie ohne If-Match senden).
 */
export function legeStempelZurueck(tripId: string, stempelVorGet: string | undefined): void {
	setKnownEtag(tripId, stempelVorGet ?? KEIN_STEMPEL_PLATZHALTER);
}
