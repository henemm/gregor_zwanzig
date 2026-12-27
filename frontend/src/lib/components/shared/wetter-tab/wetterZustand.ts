// Issue #2794 S3a, Teil-PR 3 (Reiter Wetter), Stufe 3.2: Bearbeitungsstand des Reiters.
// Spec: docs/specs/modules/feat_2794_s3a_teil3_wetter.md, Datenfluss, Implementation Details §2/§4.
//
// EIN Stand fuer Trip (`route`) und Orts-Briefing (`vergleich`). Die Unterschiede der beiden
// Kontexte sind reine DATEN (wo Auswahl und Tagesfenster am Abo stehen) und stehen als Tabelle,
// nicht als Kontext-Weiche. Alle Operationen sind rein (neuer Stand, Eingabe unveraendert).
// Kein Browser-/SvelteKit-Import, lauffaehig unter node --experimental-strip-types.

import type { Ampel, AmpelMetrik, AmpelSeite } from '../../../types.ts';
import { amtlicheWarnungenAn, type WarnFelder } from './amtlicheWarnungen.ts';
import type { Aufgeloest } from './ampelAufloesung.ts';
import { abweichungsMenge } from './ampelSchreiben.ts';
import { klon } from './klon.ts';
import {
	ableitungsRegeln,
	aktiveMetriken,
	alarmAbFuerAlle,
	ausgebbarTeilen,
	AUSWAHL_ABLEITUNG,
	auswahlLesen,
	grundauswahlNoetig,
	ohneZeile,
	vergleichsKatalogIds,
	zuruecksetzen,
	STANDARD_VORLAGE,
	type AbleitungsRegel,
	type AlarmAb,
	type AltSchluessel,
	type AuswahlQuellen,
	type Kontext,
	type MetrikEigenschaften,
	type VorlagenAmpeln
} from './ampelModell.ts';

export type Tagesfenster = { start: number; end: number };

export type WetterStand = {
	vorlageId: string;
	/** Aufgeloeste Ampel (Vorlage + Abweichungen), `template` = vorlageId. */
	ampel: Ampel;
	auswahl: string[];
	/** #3368: gesetzt von „Vorlage uebernehmen/zuruecksetzen“ — beim Speichern gilt die Folge der Vorlage. */
	folgeNeu?: boolean;
	warnungenAn: boolean;
	radarAn: boolean;
	tagesfenster: Tagesfenster;
	/** #4020 B2: Kind→Elter-Paare der Ableitung aus `/api/metrics` (`ableitungsRegeln`), beim Laden gesetzt. */
	regeln: AbleitungsRegel[];
};

/** Abo (Trip oder Vergleichs-Preset) in der Sicht des Reiters — locker typisiert. */
export type AboSicht = Record<string, unknown> & {
	display_config?: Record<string, unknown> | null;
	report_config?: Record<string, unknown> | null;
};

const STANDARD_FENSTER: Tagesfenster = { start: 4, end: 19 };

/** Radar-Schalter lesen (#2800): am Trip gilt ein fehlendes Feld als an (Bestandstrips laufen
 *  seit #822 ohne Schalter), am Orts-Briefing als aus (`compare_radar_alert.py`). Dokumentierte
 *  Default-Asymmetrie, siehe api_contract.md. */
const RADAR_LESEN: Record<Kontext, (wert: unknown) => boolean> = {
	route: (wert) => wert !== false,
	vergleich: (wert) => wert === true
};

/** Gueltige Stunde wie Python (`type(x) is int`, 0-23). */
function stunde(x: unknown): x is number {
	return typeof x === 'number' && Number.isInteger(x) && x >= 0 && x <= 23;
}

/** Wo das Tagesfenster am Abo steht: Trip `report_config.day_window_*`, Orte top-level (Datenfluss). */
const FENSTER_QUELLE: Record<Kontext, (abo: AboSicht) => Record<string, unknown>> = {
	route: (abo) => abo.report_config ?? {},
	vergleich: (abo) => abo
};

/** Wirksames Tagesfenster wie Python `resolve_configured_window` (#3047 E5): nur ein gueltiges Paar
 *  (beide Stunden 0-23, Start != Ende) gilt, sonst 4-19 — ein halbes Paar wird nicht einzeln ergaenzt. */
export function tagesfensterLesen(context: Kontext, abo: AboSicht | null | undefined): Tagesfenster {
	const q = FENSTER_QUELLE[context](abo ?? {});
	const start = q.day_window_start_hour;
	const end = q.day_window_end_hour;
	return stunde(start) && stunde(end) && start !== end ? { start, end } : { ...STANDARD_FENSTER };
}

/** Vorlagen-Auswahl im Vergleich nur mit Groessen, die der Vergleich ausgeben kann (#3047 E6);
 *  ohne bekannten Katalog bleibt sie unveraendert. */
function nurAusgebbar(context: Kontext, auswahl: string[], alt: AltSchluessel): string[] {
	const ids = new Set(vergleichsKatalogIds(alt));
	return ids.size ? ausgebbarTeilen(context, auswahl, ids).zeilen : auswahl;
}

/** #3718 AC-7: Der Trip hat keine eigene Anzeige-Einstellung und die Server-Grundauswahl (Lader) fehlt
 *  oder ist gescheitert — kein stiller Register-Standard, der Aufrufer zeigt Fehler/Ladezustand. */
export class GrundauswahlFehlt extends Error {
	constructor() {
		super('Grundauswahl des Trips nicht geladen (#3718)');
		this.name = 'GrundauswahlFehlt';
	}
}

/** Erst-Hydration aus dem gespeicherten Abo. Ohne eigene Auswahl gilt der Mail-Standard
 *  (#3047 E1, `quellen.eig` fuer den Trip-Register-Standard); `quellen.alsVorlage`: die Vorlage
 *  (Anlege-Kette). Ampel und Vorlagen-ID kommen fertig vom Server (#2988, `aufgeloest`). */
export function standAusAbo(
	context: Kontext,
	abo: AboSicht | null | undefined,
	aufgeloest: Aufgeloest,
	alt: AltSchluessel = {},
	quellen: AuswahlQuellen = {}
): WetterStand {
	// #3718: „Schluessel fehlt“ bleibt von `{}`/`null` unterscheidbar (Lader-Regel); `null` und „kein Abo“ lesen wie `{}`.
	const dc = (abo ? (abo.display_config === null ? {} : abo.display_config) : {}) as Record<string, unknown> | undefined;
	if (grundauswahlNoetig(context, dc, quellen) && !quellen.grundauswahl) throw new GrundauswahlFehlt();
	const vorlageId = aufgeloest.vorlage_id;
	const ampel: Ampel = { ...klon(aufgeloest.ampel), template: vorlageId };
	const auswahl = auswahlLesen(context, dc as Parameters<typeof auswahlLesen>[1], ampel, alt, quellen);
	return {
		vorlageId,
		ampel,
		auswahl: quellen.alsVorlage ? nurAusgebbar(context, auswahl, alt) : auswahl,
		warnungenAn: amtlicheWarnungenAn(abo as WarnFelder),
		radarAn: RADAR_LESEN[context](abo?.radar_alert_enabled),
		tagesfenster: tagesfensterLesen(context, abo),
		regeln: ableitungsRegeln(quellen.eig ?? {})
	};
}

/** Vorlage mit ausdruecklichem `enabled` je Groesse (sonst unveraendert). */
function mitEnabled(v: Ampel, ids: string[], an: (id: string) => boolean): Ampel {
	if (!ids.length) return v;
	const aus = klon(v);
	aus.metrics = aus.metrics ?? {};
	for (const id of ids) aus.metrics[id] = { ...(aus.metrics[id] ?? ohneZeile()), enabled: an(id) };
	return aus;
}

/** Wie der Kontext die Vorlage ausgibt (#3193, Tabelle statt Weiche):
 *  - route: die Kinder eines gewaehlten Elters gelten als gewaehlt (Python-Ableitung, p5c/p15);
 *  - vergleich: nicht ausgebbare Groessen (nicht im Katalog) sind neutral, ihr `enabled` folgt der
 *    Auswahl (#3047 E6: weggefiltert oder gesperrt erhalten ist keine Abweichung). Ohne bekannten
 *    Katalog bleibt die Rohvorlage (analog `nurAusgebbar`). */
const BASIS_IM_KONTEXT: Record<Kontext, (v: Ampel, auswahl: string[], alt: AltSchluessel, regeln: readonly AbleitungsRegel[]) => Ampel> = {
	route: (v, _auswahl, _alt, regeln) => {
		const aktiv = aktiveMetriken(v);
		const kinder = AUSWAHL_ABLEITUNG.route(aktiv, regeln).filter((id) => !aktiv.includes(id));
		return mitEnabled(v, kinder, () => true);
	},
	vergleich: (v, auswahl, alt) => {
		const katalog = new Set(vergleichsKatalogIds(alt));
		if (!katalog.size) return v;
		const neutral = [...new Set([...Object.keys(v.metrics ?? {}), ...auswahl])].filter((id) => !katalog.has(id));
		return mitEnabled(v, neutral, (id) => auswahl.includes(id));
	}
};

/** Die EINE Vergleichsbasis „Vorlage im Kontext“ (#3193): Zaehler, Menge und Speicherweg messen
 *  ausschliesslich gegen sie. `aufgeloest` traegt die Zeilen der Basis, die der Stand noch nicht hat
 *  (ein abgeleitetes Kind ohne eigene Zeile ist keine Abweichung, sein „−“ schon). */
export function vorlageImKontext(
	s: WetterStand,
	vorlagen: VorlagenAmpeln,
	context: Kontext,
	alt: AltSchluessel = {}
): { vorlage: Ampel; aufgeloest: Ampel } {
	const vorlage = BASIS_IM_KONTEXT[context](vorlagen[s.vorlageId], s.auswahl, alt, s.regeln);
	const aufgeloest = klon(s.ampel);
	aufgeloest.metrics = aufgeloest.metrics ?? {};
	for (const [id, e] of Object.entries(vorlage.metrics ?? {})) if (!(id in aufgeloest.metrics)) aufgeloest.metrics[id] = klon(e);
	return { vorlage, aufgeloest };
}

/** Abweichungsmenge des Stands gegen die Vorlage im Kontext (was gespeichert wird). */
export function mengeVon(s: WetterStand, vorlagen: VorlagenAmpeln, context: Kontext, alt: AltSchluessel = {}): Ampel {
	const b = vorlageImKontext(s, vorlagen, context, alt);
	return abweichungsMenge(b.vorlage, b.aufgeloest, s.auswahl);
}

/** Zahl der Abweichungen, wie der Picker sie zeigt (AC-28: sofort nach jeder Eingabe): genau die
 *  Menge, die auch gespeichert wird (#3193) — je Eintrag eins, die Gewitterfarbe zusammen eins (#2988). */
export function abweichungenVon(s: WetterStand, vorlagen: VorlagenAmpeln, context: Kontext, alt: AltSchluessel = {}): number {
	if (!vorlagen[s.vorlageId]) return 0;
	const menge = mengeVon(s, vorlagen, context, alt);
	return Object.keys(menge.metrics ?? {}).length + (menge.thunder ? 1 : 0);
}

/** Vollstaendige Ampel des Stands fuer „Als eigene Vorlage speichern“ (#2988): die aufgeloesten Zeilen
 *  der Vorlage im Kontext und der Menge, `enabled` nach der Auswahl, offene Grenzen als leere Seite. */
export function aboAmpelVon(s: WetterStand, vorlagen: VorlagenAmpeln, context: Kontext, alt: AltSchluessel = {}): Ampel {
	const { vorlage, aufgeloest } = vorlageImKontext(s, vorlagen, context, alt);
	const menge = abweichungsMenge(vorlage, aufgeloest, s.auswahl);
	const metrics: Record<string, AmpelMetrik> = {};
	for (const id of Object.keys({ ...vorlage.metrics, ...menge.metrics })) {
		const z = aufgeloest.metrics?.[id] ?? ohneZeile();
		metrics[id] = { ...z, enabled: s.auswahl.includes(id), lower: gueltigeSeite(z.lower), upper: gueltigeSeite(z.upper) };
	}
	return { template: vorlage.template, metrics, thunder: aufgeloest.thunder };
}

/** Vorlage uebernehmen oder zuruecksetzen: Auswahl, Grenzen, Alarmstufen der Vorlage (AC-11/12);
 *  im Vergleich nur ausgebbare Groessen (#3047 E6, `alt` = Vergleichs-Katalog). */
export function mitVorlage(s: WetterStand, vorlageId: string, vorlagen: VorlagenAmpeln, context: Kontext = 'route', alt: AltSchluessel = {}): WetterStand {
	const r = zuruecksetzen(vorlageId, vorlagen);
	r.ampel.template = vorlageId;
	return { ...s, vorlageId, ampel: r.ampel, auswahl: nurAusgebbar(context, AUSWAHL_ABLEITUNG[context](r.auswahl, s.regeln), alt), folgeNeu: true };
}

/** #3725: nach erfolgreichem Speichern gilt die Folge der Vorlage als geschrieben; das Kennzeichen faellt weg. */
export function ohneFolgeKennzeichen(s: WetterStand): WetterStand {
	return s.folgeNeu === undefined ? s : { ...s, folgeNeu: undefined };
}

/** Eigene Vorlage uebernehmen: ihre vollstaendige Ampel, Vorlage = ihre Systemvorlage. */
export function mitEigenerVorlage(s: WetterStand, ampel: Ampel, vorlagen: VorlagenAmpeln, context: Kontext = 'route', alt: AltSchluessel = {}): WetterStand {
	const vorlageId = ampel?.template && ampel.template in vorlagen ? ampel.template : STANDARD_VORLAGE;
	const neu = klon(ampel);
	neu.template = vorlageId;
	const auswahl = Object.entries(neu.metrics ?? {}).filter(([, e]) => e?.enabled === true).map(([id]) => id);
	return { ...s, vorlageId, ampel: neu, auswahl: nurAusgebbar(context, AUSWAHL_ABLEITUNG[context](auswahl, s.regeln), alt) };
}

/** Kinder, die mit dem Elter mitgelaufen sind: die abgeleiteten Groessen, die in der Auswahl lueckenlos
 *  direkt hinter ihm stehen (Elter-Folge, `auswahlMitAbgeleiteten`). Ein einzeln umgezogenes Kind steht
 *  nicht dort und bleibt (#3363, DEC-6). */
function mitgelaufeneKinder(auswahl: string[], elter: string, regeln: readonly AbleitungsRegel[]): string[] {
	const kinder = new Set(regeln.filter((r) => r.parent === elter).map((r) => r.child));
	const aus: string[] = [];
	for (let i = auswahl.indexOf(elter) + 1; i > 0 && i < auswahl.length && kinder.has(auswahl[i]); i++) aus.push(auswahl[i]);
	return aus;
}

/** Abwahl je Kontext als Daten: nur der Trip leitet Kinder ab, also nimmt nur er sie mit (#3363). */
const ABWAHL_MIT_KINDERN: Record<Kontext, (auswahl: string[], id: string, regeln: readonly AbleitungsRegel[]) => string[]> = {
	route: mitgelaufeneKinder,
	vergleich: () => []
};

/** „−": Metrik aus dem Briefing nehmen (AC-19); im Trip mit den abgeleiteten Groessen, die mit ihr
 *  mitgelaufen sind (#3363, #2454 AC-2). */
export function ohneMetrik(s: WetterStand, id: string, context: Kontext = 'route'): WetterStand {
	const weg = new Set([id, ...ABWAHL_MIT_KINDERN[context](s.auswahl, id, s.regeln)]);
	return { ...s, auswahl: s.auswahl.filter((x) => !weg.has(x)) };
}

/** „+": Metrik hinten anhaengen (AC-19); im Trip mit den Kindern, die Python aus ihr ableitet
 *  (#3047 p5c — vorhandene Auswahl bleibt, auch ein bewusst abgewaehltes Kind eines anderen Elters). */
export function mitMetrik(s: WetterStand, id: string, context: Kontext = 'route'): WetterStand {
	if (s.auswahl.includes(id)) return s;
	const neu = AUSWAHL_ABLEITUNG[context]([id], s.regeln).filter((x) => x === id || !s.auswahl.includes(x));
	return { ...s, auswahl: [...s.auswahl, ...neu] };
}

/** „Alarm ab" einer Zeile. */
export function mitAlarmAb(s: WetterStand, id: string, stufe: AlarmAb): WetterStand {
	const ampel = klon(s.ampel);
	ampel.metrics = ampel.metrics ?? {};
	ampel.metrics[id] = { ...(ampel.metrics[id] ?? { enabled: false, lower: {}, upper: {} }), alarm_ab: stufe };
	return { ...s, ampel };
}

/** „Alarm ab fuer alle" (AC-14): nur alarmfaehige gewaehlte Metriken. */
export function mitAlarmAbFuerAlle(s: WetterStand, stufe: AlarmAb, eig: Record<string, MetrikEigenschaften>): WetterStand {
	return { ...s, ampel: alarmAbFuerAlle(s.ampel, s.auswahl, stufe, eig) };
}

export type Entwurf = { id: string; lower?: AmpelSeite | null; upper?: AmpelSeite | null; thunder?: Ampel['thunder'] };

/** Seite ohne offene (null) Grenzen und ungueltige Eingaben (NaN, Anzeige waehrend der Eingabe). */
function gueltigeSeite(seite: AmpelSeite | null | undefined): AmpelSeite {
	const aus: AmpelSeite = {};
	for (const [k, v] of Object.entries(seite ?? {})) {
		if (typeof v === 'number' && Number.isFinite(v)) aus[k as keyof AmpelSeite] = v;
	}
	return aus;
}

/** Stand mit offenem Entwurf aus „Grenzen ändern"; `fuerAnzeige` blendet ungueltige Felder aus. */
export function mitEntwurf(s: WetterStand, e: Entwurf | null, fuerAnzeige = false): WetterStand {
	if (!e) return s;
	const ampel = klon(s.ampel);
	if (e.thunder) ampel.thunder = { ...(ampel.thunder ?? {}), ...e.thunder };
	const zeile: AmpelMetrik = { ...(ampel.metrics?.[e.id] ?? { enabled: false, alarm_ab: 'never' }) };
	for (const k of ['lower', 'upper'] as const) {
		if (k in e) zeile[k] = fuerAnzeige ? gueltigeSeite(e[k]) : (e[k] ?? {});
	}
	ampel.metrics = { ...(ampel.metrics ?? {}), [e.id]: zeile };
	return { ...s, ampel };
}
