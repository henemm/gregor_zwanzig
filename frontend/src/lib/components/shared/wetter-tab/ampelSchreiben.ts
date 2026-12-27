// Issue #2794 S3a, Teil-PR 3 (Reiter Wetter): Speicher-Payloads des Reiters und des Dialogs.
// Spec: docs/specs/modules/feat_2794_s3a_teil3_wetter.md, Datenfluss, Implementation Details §1/§2/§5.
//
// Die Auswahl steht in ZWEI Quellen und wird konsistent geschrieben (AC-37):
//   - `metrics[]` (Trip) bzw. `active_metrics` (Orts-Briefing) als vollstaendige Liste
//     (Reihenfolge der bestehenden Liste, neue Metriken hinten, uebrige Eintragsfelder bleiben),
//   - `ampel` als VOLLSTAENDIGE minimale Abweichungsmenge gegen die Vorlage (der Server
//     ersetzt `ampel` als Ganzes), `ampel.metrics.<id>.enabled` nur bei Abweichung.
// Kein Browser-/SvelteKit-Import, lauffaehig unter node --experimental-strip-types.

import type { Ampel, AmpelMetrik, AmpelSeite } from './ampelModell.ts';
import { aktiveMetriken, BERICHT_FLAGS, gleicheSeite, imBriefing, mitAbgeleiteten, tripMetrikEintraege, vergleichsKatalogIds, vergleichsMetrikId, type AbleitungsRegel, type AltSchluessel } from './ampelModell.ts';
import { getCompareDefaultOrder } from './compareDefaultOrder.ts';
import { klon } from './klon.ts';
import { amtlicheWarnungenFelder, type WarnFelder } from './amtlicheWarnungen.ts';

const OHNE_ZEILE: AmpelMetrik = { enabled: false, lower: {}, upper: {}, alarm_ab: 'never' };

/** Seite fuer die Menge: nur gesetzte Grenzen; ganz offen = `null` (Vorlagen-Grenze kommt nicht zurueck). */
function seiteFuerMenge(seite: AmpelSeite | null | undefined): AmpelSeite | null {
	const aus: AmpelSeite = {};
	for (const [k, v] of Object.entries(seite ?? {})) if (v !== null && v !== undefined) aus[k as keyof AmpelSeite] = v;
	return Object.keys(aus).length ? aus : null;
}

/** Abweichende Felder einer Zeile gegen die Vorlagen-Zeile. */
function zeilenAbweichung(a: AmpelMetrik, v: AmpelMetrik, an: boolean): AmpelMetrik {
	const d: AmpelMetrik = {};
	if (an !== (v.enabled === true)) d.enabled = an;
	for (const k of ['lower', 'upper'] as const) {
		if (!gleicheSeite(a[k], v[k])) d[k] = seiteFuerMenge(a[k]);
	}
	if (a.alarm_ab && a.alarm_ab !== v.alarm_ab) d.alarm_ab = a.alarm_ab;
	return d;
}

/** Minimale, vollstaendige Abweichungsmenge des Bearbeitungsstands gegen die Vorlage. */
export function abweichungsMenge(vorlage: Ampel, aufgeloest: Ampel, auswahl: string[]): Ampel {
	const menge: Ampel = { template: vorlage.template };
	const metrics: Record<string, AmpelMetrik> = {};
	const ids = new Set([...Object.keys(aufgeloest?.metrics ?? {}), ...auswahl]);
	for (const id of ids) {
		const a = aufgeloest?.metrics?.[id] ?? OHNE_ZEILE;
		const d = zeilenAbweichung(a, vorlage.metrics?.[id] ?? OHNE_ZEILE, auswahl.includes(id));
		if (Object.keys(d).length) metrics[id] = d;
	}
	if (Object.keys(metrics).length) menge.metrics = metrics;
	const thunder: NonNullable<Ampel['thunder']> = {};
	for (const k of ['mittel', 'hoch'] as const) {
		const f = aufgeloest?.thunder?.[k];
		if (f && f !== vorlage.thunder?.[k]) thunder[k] = f;
	}
	if (Object.keys(thunder).length) menge.thunder = thunder;
	return menge;
}

type TripMetrik = { metric_id: string; enabled: boolean } & Record<string, unknown>;

/** #4023: wirkungsloses Altfeld je Metrik-Eintrag; faellt beim Speichern gezielt weg, alle uebrigen
 *  (auch unbekannte) Felder bleiben. Pendant zu `METRIK_ALTFELDER` im Python-Loader. */
const METRIK_ALTFELD = 'sms_threshold';

function ohneMetrikAltfeld<T>(e: T): T {
	if (!e || typeof e !== 'object' || !(METRIK_ALTFELD in e)) return e;
	const { [METRIK_ALTFELD]: _weg, ...rest } = e as Record<string, unknown>;
	return rest as T;
}

/** Trip `metrics[]`: bestehende Eintraege in ihrer Reihenfolge (nur `enabled` neu), neue hinten.
 *  Ein im Bestand deaktivierter Eintrag, der jetzt in der Auswahl steht, gilt als neu hinzugefuegt
 *  (AC-19 „hinten angehaengt“, Fix-Loop 6): er wandert in Auswahl-Reihenfolge ans Ende und behaelt
 *  alle uebrigen Felder. Die Mail sortiert nach `order` (models._sorted_by_layout): traegt die Liste
 *  eine Folge (oder ist sie leer), bekommt jeder hinten angehaengte Eintrag `order` hinter dem
 *  bisherigen Maximum (#3047 B-TM2, Register-Standard E1). Kind-Groessen leitet Python wie gelesen ab
 *  (`mitAbgeleiteten`); ein Kind ausserhalb der Auswahl mit aktivem Elter steht ausdruecklich aus (E7). */
function tripMetriken(bestand: unknown, auswahl: string[], regeln: readonly AbleitungsRegel[], folgeNeu = false): TripMetrik[] {
	// #3047 E3: Altformat (Zeichenkette, ohne `enabled`) normalisiert, Eintraege ohne `metric_id` entfallen.
	const roh = tripMetrikEintraege(bestand) as TripMetrik[];
	const alt = mitAbgeleiteten(roh, regeln) as TripMetrik[];
	// #3364: mit Bericht-Flags zaehlt, ob ein Briefing die Groesse fuehrt (wie beim Lesen).
	const aktiv = (e: TripMetrik) => (mitFlag(e) ? imBriefing(e) : e.enabled !== false);
	const aktivImBestand = new Set(alt.filter(aktiv).map((e) => e.metric_id));
	const wiederAn = (id: string) => auswahl.includes(id) && !aktivImBestand.has(id);
	// Abgeleitete Kinder werden nur gewaehlt geschrieben (mit Elter-Folge); abgewaehlt regelt kinderAusdruecklich.
	const nurAbgeleitet = (e: TripMetrik) => !roh.includes(e) && !auswahl.includes(e.metric_id);
	const liste: TripMetrik[] = alt.filter((e) => !wiederAn(e.metric_id) && !nurAbgeleitet(e)).map((e) => schreiben(e, auswahl.includes(e.metric_id)));
	const mitFolge = roh.length === 0 || roh.some((e) => typeof e.order === 'number');
	let naechste = Math.max(-1, ...liste.map((e) => (typeof e.order === 'number' ? e.order : -1))) + 1;
	const hinten = (e: TripMetrik): TripMetrik => (mitFolge ? { ...e, bucket: 'primary', order: naechste++ } : e);
	const da = new Set(liste.map((e) => e.metric_id));
	for (const id of auswahl) {
		if (da.has(id)) continue;
		const bisher = alt.filter((e) => e.metric_id === id);
		if (bisher.length) for (const e of bisher) liste.push(hinten(ohneFlags({ ...klon(e), enabled: true })));
		else liste.push(hinten({ metric_id: id, enabled: true }));
	}
	const fertig = kinderAusdruecklich(liste, regeln).map(ohneMetrikAltfeld);
	return folgeNeu ? inAuswahlFolge(fertig, auswahl) : fertig;
}

/** #3368 (PO 2026-11-30): nach „Vorlage uebernehmen“ gilt die Folge der Vorlage (wie beim Anlegen, Go
 *  `displayConfigAusVorlage`): gewaehlte Eintraege in Auswahl-Folge mit `bucket: primary` und fortlaufendem `order`
 *  (die Mail sortiert danach), nicht gewaehlte dahinter in ihrer bisherigen Folge. Loest #3047 AC-16 fuer diesen Fall
 *  gegen #2794 AC-37 („Folge der bestehenden Liste“) ab (ADR-0109, Nachtrag 2026-11-30). */
function inAuswahlFolge(liste: TripMetrik[], auswahl: string[]): TripMetrik[] {
	const gewaehlt = liste.filter((e) => auswahl.includes(e.metric_id));
	const sortiert = gewaehlt
		.map((e, i) => ({ e, i }))
		.sort((a, b) => auswahl.indexOf(a.e.metric_id) - auswahl.indexOf(b.e.metric_id) || a.i - b.i)
		.map(({ e }, order) => ({ ...e, bucket: 'primary', order }));
	return [...sortiert, ...liste.filter((e) => !auswahl.includes(e.metric_id))];
}

/** #3364 Entscheidung 2/4: ein Eintrag mit Bericht-Flags, dessen Wahl sich nicht aendert, bleibt
 *  unveraendert; eine Abwahl setzt `enabled:false` und entfernt die Flags. Ohne Flags wie bisher. */
function schreiben(e: TripMetrik, an: boolean): TripMetrik {
	if (!mitFlag(e)) return { ...klon(e), enabled: an };
	if (an === imBriefing(e)) return klon(e);
	return ohneFlags({ ...klon(e), enabled: an });
}

const mitFlag = (e: TripMetrik) => BERICHT_FLAGS.some((f) => f in e);

/** Entfernt die Schluessel `morning_enabled`/`evening_enabled` (Ab- und Wiederanwahl, #3364). */
function ohneFlags(e: TripMetrik): TripMetrik {
	for (const f of BERICHT_FLAGS) delete e[f];
	return e;
}

/** Ein Kind ohne eigenen Eintrag, dessen Elter an ist, leitete Python als gewaehlt ab: es steht
 *  nicht in der Auswahl, also ausdruecklich `enabled: false` (#3047 E7). */
function kinderAusdruecklich(liste: TripMetrik[], regeln: readonly AbleitungsRegel[]): TripMetrik[] {
	for (const { child, parent } of regeln) {
		const elterAn = liste.some((e) => e.metric_id === parent && e.enabled);
		if (elterAn && !liste.some((e) => e.metric_id === child)) liste.push({ metric_id: child, enabled: false });
	}
	return liste;
}

type VergleichMetrik = { metric_id: string; aggregation: string } & Record<string, unknown>;

/** Vergleich `active_metrics`: bestehende Eintraege der Auswahl in ihrer Reihenfolge, neue hinten.
 *  Altformat-Eintraege (Zeichenkette, api_contract #1373) werden an ihrem Platz ins Neuformat
 *  uebersetzt; ein nicht aufloesbarer Schluessel bleibt unveraendert stehen (verlustfrei).
 *  Doppelte Eintraege (gleiche Groesse + Auswertung, z. B. Alt- und Neuformat derselben Metrik)
 *  werden zu einem (Fix-Loop 4): das erste Vorkommen gewinnt, die Reihenfolge bleibt. Verschiedene
 *  Auswertungen derselben Groesse (Temperatur max/min) bleiben getrennte Eintraege. */
function vergleichMetriken(
	bestand: (VergleichMetrik | string)[] | undefined,
	auswahl: string[],
	aggregationFuer: (id: string) => string,
	alt: AltSchluessel = {},
	folgeNeu = false
): (VergleichMetrik | string)[] {
	const gesehen = new Set<string>();
	const liste: (VergleichMetrik | string)[] = [];
	for (const e of Array.isArray(bestand) ? bestand : []) {
		if (!auswahl.includes(vergleichsMetrikId(e, alt))) continue;
		const eintrag = typeof e === 'string' ? (alt[e] ? { ...alt[e] } : e) : klon(e);
		const schluessel = typeof eintrag === 'string' ? eintrag : `${eintrag.metric_id}|${eintrag.aggregation}`;
		if (gesehen.has(schluessel)) continue;
		gesehen.add(schluessel);
		liste.push(ohneMetrikAltfeld(eintrag));
	}
	const da = new Set(liste.map((e) => vergleichsMetrikId(e, alt)));
	for (const id of auswahl) if (!da.has(id)) liste.push({ metric_id: id, aggregation: aggregationFuer(id) });
	// #3368: nach „Vorlage uebernehmen“ Folge der Vorlage (stabil: Auswertungen einer Groesse bleiben beisammen).
	if (folgeNeu) {
		const rang = (e: VergleichMetrik | string) => auswahl.indexOf(vergleichsMetrikId(e, alt));
		return liste.map((e, i) => ({ e, i })).sort((a, b) => rang(a.e) - rang(b.e) || a.i - b.i).map(({ e }) => e);
	}
	return liste;
}

type Tagesfenster = { start: number; end: number };

export type TripSpeicherEingabe = {
	vorlage: Ampel;
	aufgeloest: Ampel;
	auswahl: string[];
	displayConfig: { metrics?: TripMetrik[] } & Record<string, unknown>;
	/** #3368: Folge der uebernommenen Vorlage statt der bestehenden Liste schreiben. */
	folgeNeu?: boolean;
	/** #4020 B2: Kind→Elter-Paare der Ableitung aus `/api/metrics` (`WetterStand.regeln`). */
	regeln: readonly AbleitungsRegel[];
	warnFelder: WarnFelder | null | undefined;
	warnungenAn: boolean;
	/** #2800: Radar-Regen-Schalter des Trips (`radar_alert_enabled`). */
	radarAn: boolean;
	tagesfenster: Tagesfenster;
};

/** Trip: zwei disjunkte PUTs (`/weather-config` mit `ampel` + `metrics`, danach `/trips/{id}`
 *  mit Warn-Feldern, Radar-Schalter (#2800) und `report_config`). Fremde `display_config`-Schluessel sendet der Reiter nicht. */
export function tripSpeicherPayload(e: TripSpeicherEingabe) {
	const warn = amtlicheWarnungenFelder(e.warnungenAn, e.warnFelder);
	return {
		weatherConfig: {
			ampel: abweichungsMenge(e.vorlage, e.aufgeloest, e.auswahl),
			metrics: tripMetriken(e.displayConfig?.metrics, e.auswahl, e.regeln, e.folgeNeu)
		},
		tripFelder: {
			official_alerts_enabled: warn.official_alerts_enabled,
			official_warnings: warn.official_warnings,
			radar_alert_enabled: e.radarAn,
			// #3297: nur das Tagesfenster (Eigentum des Reiters). Go mischt `report_config` feldweise
			// (config_merge.go), uebrige Bestandsfelder bleiben stehen; Altschluessel reisen nicht mehr mit.
			report_config: {
				day_window_start_hour: e.tagesfenster.start,
				day_window_end_hour: e.tagesfenster.end
			}
		}
	};
}

export type VergleichSpeicherEingabe = {
	vorlage: Ampel;
	aufgeloest: Ampel;
	auswahl: string[];
	displayConfig: { active_metrics?: (VergleichMetrik | string)[] } & Record<string, unknown>;
	aggregationFuer: (id: string) => string;
	/** Altformat-Schluessel -> Groesse (Vergleichs-Katalog); fehlt er, bleiben Zeichenketten unveraendert. */
	altSchluessel?: AltSchluessel;
	/** #3368: Folge der uebernommenen Vorlage statt der bestehenden Liste schreiben. */
	folgeNeu?: boolean;
	warnFelder: WarnFelder | null | undefined;
	warnungenAn: boolean;
	radarAn: boolean;
	tagesfenster: Tagesfenster;
};

/** #3047 E1: Grundauswahl nie eingestellt (keine Liste) und unveraendert der Mail-Standard (alle
 *  Groessen des Vergleichs-Katalogs) — die Liste bleibt ungesetzt, sonst aenderte eine unbeteiligte
 *  Speicherung Vergleichstabelle (eine Auswertung je Groesse), Stundenverlauf und Ausblick. */
function nieEingestelltUnveraendert(e: VergleichSpeicherEingabe): boolean {
	if (Array.isArray(e.displayConfig?.active_metrics)) return false;
	const standard = vergleichsKatalogIds(e.altSchluessel ?? {});
	return standard.length > 0 && standard.length === e.auswahl.length && standard.every((id, i) => e.auswahl[i] === id);
}

/** Bisher ausgegebene Zeilen als Bestand (#3047 p5c): gespeicherte Liste, sonst — nie eingestellt —
 *  jede Zeile des Vergleichs-Katalogs (inkl. Varianten wie Temperatur-Minimum) in der Zeilenfolge der
 *  Mail ohne Liste (Standardfolge `default_order` des Katalogs = CV2-Folge, #2989). So entfernt eine
 *  Abwahl nur die Zeilen dieser Groesse, die uebrigen bleiben in ihrer Folge. */
function bisherigeZeilen(e: VergleichSpeicherEingabe, folge: string[]): (VergleichMetrik | string)[] {
	if (Array.isArray(e.displayConfig?.active_metrics)) return e.displayConfig.active_metrics;
	const rang = (k: string) => (folge.includes(k) ? folge.indexOf(k) : folge.length);
	return Object.entries(e.altSchluessel ?? {})
		.sort(([a], [b]) => rang(a) - rang(b))
		.map(([, z]) => ({ ...z }));
}

/** Orts-Briefing: ein Eintrag in der Hub-Schreibschlange (Read-Modify-Write: ganze `display_config`
 *  mit neuer `ampel` und `active_metrics`, Warn-Felder, Radar, Tagesfenster top-level). */
export function vergleichSpeicherPayload(e: VergleichSpeicherEingabe) {
	const warn = amtlicheWarnungenFelder(e.warnungenAn, e.warnFelder);
	const { active_metrics: _bestand, ...rest } = klon(e.displayConfig ?? {});
	const folge = getCompareDefaultOrder();
	// #2989 AC-5: nie eingestellt + Standardfolge ungeladen ⇒ keine Liste schreiben (kein Nachladen).
	const ohneListe = nieEingestelltUnveraendert(e) || (!Array.isArray(e.displayConfig?.active_metrics) && folge === null);
	return {
		display_config: {
			...rest,
			ampel: abweichungsMenge(e.vorlage, e.aufgeloest, e.auswahl),
			...(ohneListe
				? {}
				: { active_metrics: vergleichMetriken(bisherigeZeilen(e, folge ?? []), e.auswahl, e.aggregationFuer, e.altSchluessel, e.folgeNeu) })
		},
		official_alerts_enabled: warn.official_alerts_enabled,
		official_warnings: warn.official_warnings,
		radar_alert_enabled: e.radarAn,
		day_window_start_hour: e.tagesfenster.start,
		day_window_end_hour: e.tagesfenster.end
	};
}

// ── Dialog „Als eigene Vorlage speichern“ (AC-42) ────────────────────────────

export type EigeneVorlageEingabe = {
	name: string;
	beschreibung: string;
	alsStandard: boolean;
	kind: 'route' | 'vergleich';
	ampel: Ampel;
	/** #3189: Trip bzw. Orts-Vergleich, aus dem gespeichert wird; fehlt im Anlege-Modus. */
	herkunft?: { id: string; name: string };
};

/** Body fuer POST /api/metric-presets: aufgeloeste Abo-Ampel + Art, ohne Zeithorizonte und Zusammenfassung. */
export function eigeneVorlagePayload(e: EigeneVorlageEingabe) {
	const beschreibung = (e.beschreibung ?? '').trim();
	const ampel = klon(e.ampel);
	// #3189 AC-1/AC-5: Herkunft nur mit nicht leerem Namen.
	const herkunftName = (e.herkunft?.name ?? '').trim();
	return {
		name: (e.name ?? '').trim(),
		...(beschreibung ? { description: beschreibung } : {}),
		...(e.herkunft && herkunftName ? { herkunft: { id: e.herkunft.id, name: herkunftName } } : {}),
		is_default: e.alsStandard === true,
		kind: e.kind,
		ampel,
		metrics: aktiveMetriken(ampel).map((id) => ({ metric_id: id, enabled: true, use_friendly_format: false }))
	};
}

/** Pflichtfeld Name: Katalogschluessel bei leerem Namen, sonst `null`. */
export function vorlagenNameFehler(name: string): string | null {
	return (name ?? '').trim() ? null : 'wetter.dialog.name_pflicht';
}
