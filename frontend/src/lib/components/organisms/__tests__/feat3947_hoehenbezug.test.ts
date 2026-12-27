// TDD RED — Issue #3947 (Epic #2791): Nullgrad- und Schneefallgrenze nennen, worauf sich ihre Grenzen beziehen.
// Spec: docs/specs/fast/feat-3947-hoehenbezug-grenzen.md — AC-1 bis AC-5.
//
// Vertrag (/50 GREEN baut danach):
//   ampelModell.ts      untertitel(id, eig, uebersetze, context) · hinweisSchluessel(id, eig, context);
//                       Einheit beider Größen in Untertitel, Grün-Angabe und Alarm-Satz „m rel.“
//   MetrikZeile.svelte  Pflicht-Prop `context`; WetterTabInhalt.svelte reicht seinen `context` durch
//   wetter.json         neuer Schlüssel wetter.hinweis.ueber_ortshoehe (Orte)
//
// Alles per Server-Render der echten Komponenten mit den echten /api/metrics-Daten (Python-Core).
//
//   cd frontend && npm test -- src/lib/components/organisms/__tests__/feat3947_hoehenbezug.test.ts

import { test, describe, after } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
import { live, liveVergleichsKatalog, ampelModell } from '../../shared/wetter-tab/__tests__/wetterTabDaten.ts';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../../../..');
const WT = path.resolve(HERE, '..', 'wetter-tab');

register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);
register(pathToFileURL(path.join(HERE, 'startzustandHook.mjs')).href, pathToFileURL(FRONTEND + '/').href);
const { render } = await import('svelte/server');
const { locale } = await import(pathToFileURL(path.join(FRONTEND, 'src/lib/i18n/index.ts')).href);
after(() => locale.set('de'));

type Sprache = 'de' | 'en';
type Kontext = 'route' | 'vergleich';
const SPRACHEN: Sprache[] = ['de', 'en'];
const KONTEXTE: Kontext[] = ['route', 'vergleich'];
const RELATIV = ['freezing_level', 'snowfall_limit'];

const M = await ampelModell();
const ROH = live();
const EIG: Record<string, any> = M.eigenschaftenAusKatalog(ROH.metrics);
const noop = () => {};

async function lade(name: string, start: [string, string][] = []): Promise<any> {
	const abfrage = start.length ? `?start=${encodeURIComponent(JSON.stringify(start))}` : '';
	return (await import(pathToFileURL(path.join(WT, `${name}.svelte`)).href + abfrage)).default;
}
const html = (k: any, props: Record<string, unknown>) => render(k, { props }).body.replace(/<!--[\s\S]*?-->/g, '');
const text = (h: string) =>
	h
		.replace(/<[^>]*>/g, ' ')
		.replace(/&nbsp;/g, ' ')
		.replace(/&lt;/g, '<')
		.replace(/&gt;/g, '>')
		.replace(/&amp;/g, '&')
		.replace(/\s+/g, ' ')
		.trim();

/** Inhalt des Elements mit dieser Testid (gleichnamige Tags darin werden mitgezählt); null, wenn es fehlt. */
function mitTestid(h: string, id: string): string | null {
	const m = h.match(new RegExp(`<([a-z0-9]+)\\b[^>]*data-testid="${id}"[^>]*>`));
	if (!m) return null;
	const re = new RegExp(`<(/?)${m[1]}\\b[^>]*>`, 'g');
	re.lastIndex = m.index!;
	let tiefe = 0;
	for (let x; (x = re.exec(h)); ) {
		tiefe += x[1] ? -1 : 1;
		if (tiefe === 0) return h.slice(m.index!, x.index + x[0].length);
	}
	return null;
}

type Texte = { unter: string | null; gruen: string | null; alarm: string; fehler: string | null; alles: string };
/** Sichtbare Texte einer Metrik-Zeile aus ihrem HTML. */
function texteVon(h: string, id: string): Texte {
	const small = h.match(/<small\b[^>]*>([\s\S]*?)<\/small>/);
	const gruen = mitTestid(h, `wetter-gruen-${id}`);
	const alarm = mitTestid(h, `wetter-erklaersatz-${id}`);
	const fehler = mitTestid(h, `wetter-grenzen-fehler-${id}`);
	assert.ok(alarm, `Alarm-Satz von ${id} fehlt im Render`);
	return {
		unter: small ? text(small[1]) : null,
		gruen: gruen ? text(gruen).replace(/^· /, '') : null,
		alarm: text(alarm!),
		fehler: fehler ? text(fehler) : null,
		alles: text(h)
	};
}
async function zeile(id: string, context: Kontext, sprache: Sprache, eintrag: Record<string, unknown>, extra: Record<string, unknown> = {}): Promise<Texte> {
	const Z = await lade('MetrikZeile');
	locale.set(sprache);
	const h = html(Z, {
		id,
		context,
		name: id,
		eig: EIG[id],
		eintrag,
		thunder: { mittel: 'orange', hoch: 'red' },
		offen: false,
		abweichend: false,
		vorlageLabel: 'Standard',
		fehler: [],
		onEntfernen: noop,
		onAlarmAb: noop,
		onGrenzen: noop,
		onWert: noop,
		onGewitter: noop,
		...extra
	});
	return texteVon(h, id);
}

const UNTERTITEL: Record<Kontext, Record<Sprache, string>> = {
	route: { de: 'm rel. · m über höchster Stelle', en: 'm rel. · m above highest point' },
	vergleich: { de: 'm rel. · m über Ortshöhe', en: 'm rel. · m above location elevation' }
};
const HOECHSTE_STELLE = /höchster Stelle|highest point/i;
/** Grenzen der Vorlage Alpen-Trekking (Nullgradgrenze): nur unten, Alarm ab Orange. */
const UNTEN = { enabled: true, alarm_ab: 'orange', lower: { red: -300, orange: 0, yellow: 300 }, upper: {} };

describe('#3947 AC-1/AC-2: Untertitel nennt den Bezug, Trip und Orte je für sich', () => {
	for (const context of KONTEXTE) {
		for (const sprache of SPRACHEN) {
			for (const id of RELATIV) {
				for (const offen of [false, true]) {
					test(`${context} ${sprache} ${id} (${offen ? 'Grenzen offen' : 'zugeklappt'}): „${UNTERTITEL[context][sprache]}“`, async () => {
						const z = await zeile(id, context, sprache, UNTEN, { offen });
						assert.equal(z.unter, UNTERTITEL[context][sprache]);
						if (context === 'vergleich') assert.doesNotMatch(z.alles, HOECHSTE_STELLE, 'Orte haben keine „höchste Stelle“');
					});
				}
			}
		}
	}
});

describe('#3947 AC-3: Grün-Angabe und Alarm-Satz tragen „m rel.“', () => {
	const REST = {
		de: ', dazu bei sehr großen Sprüngen. Entwarnung, wenn er zurückgeht.',
		en: ', and on very large jumps. All clear when it goes back.'
	};
	const FAELLE: { name: string; eintrag: Record<string, unknown>; gruen: Record<Sprache, string>; alarm: Record<Sprache, string> }[] = [
		{
			name: 'nur unten, Alarm ab 0',
			eintrag: UNTEN,
			gruen: { de: 'grün: ab 300 m rel.', en: 'green: from 300 m rel.' },
			alarm: {
				de: `Alarm, wenn der Wert seit dem letzten Briefing unter 0 m rel. fällt (Orange)${REST.de}`,
				en: `Alert when the value falls below 0 m rel. since the last briefing (Orange)${REST.en}`
			}
		},
		{
			name: 'nur unten, Grün ab 0, Alarm ab negativer Grenze',
			eintrag: { enabled: true, alarm_ab: 'red', lower: { red: -500, orange: -200, yellow: 0 }, upper: {} },
			gruen: { de: 'grün: ab 0 m rel.', en: 'green: from 0 m rel.' },
			alarm: {
				de: `Alarm, wenn der Wert seit dem letzten Briefing unter -500 m rel. fällt (Rot)${REST.de}`,
				en: `Alert when the value falls below -500 m rel. since the last briefing (Red)${REST.en}`
			}
		},
		{
			name: 'nur oben',
			eintrag: { enabled: true, alarm_ab: 'orange', lower: {}, upper: { yellow: 300, orange: 800, red: 1500 } },
			gruen: { de: 'grün: bis 300 m rel.', en: 'green: up to 300 m rel.' },
			alarm: {
				de: `Alarm, wenn der Wert seit dem letzten Briefing über 800 m rel. steigt (Orange)${REST.de}`,
				en: `Alert when the value rises above 800 m rel. since the last briefing (Orange)${REST.en}`
			}
		},
		{
			name: 'beide Seiten, unten negativ',
			eintrag: { enabled: true, alarm_ab: 'yellow', lower: { yellow: -100 }, upper: { yellow: 900 } },
			gruen: { de: 'grün: -100 bis 900 m rel.', en: 'green: -100 to 900 m rel.' },
			alarm: {
				de: `Alarm, wenn der Wert seit dem letzten Briefing über 900 m rel. steigt oder unter -100 m rel. fällt (Gelb)${REST.de}`,
				en: `Alert when the value rises above 900 m rel. or falls below -100 m rel. since the last briefing (Yellow)${REST.en}`
			}
		}
	];
	for (const f of FAELLE) {
		for (const context of KONTEXTE) {
			for (const sprache of SPRACHEN) {
				test(`${f.name}, ${context} ${sprache}: beide Größen`, async () => {
					for (const id of RELATIV) {
						const z = await zeile(id, context, sprache, f.eintrag);
						assert.equal(z.gruen, f.gruen[sprache], id);
						assert.equal(z.alarm, f.alarm[sprache], id);
					}
				});
			}
		}
	}
});

describe('#3947 AC-4: alle übrigen Größen bleiben unverändert', () => {
	const UEBRIGE = Object.keys(EIG).filter((id) => !RELATIV.includes(id));
	/** Speichereinheit der Grenzen direkt aus der Antwort von /api/metrics. */
	const ROH_EINHEIT = Object.fromEntries(
		Object.values(ROH.metrics)
			.flat()
			.map((k: any) => [k.id, k.threshold_unit])
	);
	const BEIDSEITIG = { enabled: true, alarm_ab: 'yellow', lower: { yellow: 1 }, upper: { yellow: 9 } };

	test('Messaufbau: genau die zwei Größen fehlen, genug übrige, darunter alarmfähige mit „m“', () => {
		assert.equal(UEBRIGE.length, Object.keys(EIG).length - RELATIV.length, 'eine der beiden Größen fehlt in /api/metrics');
		assert.ok(UEBRIGE.length >= 20, `nur ${UEBRIGE.length} übrige Größen`);
		assert.ok(UEBRIGE.some((id) => ROH_EINHEIT[id] === 'm' && EIG[id].alertable), 'keine alarmfähige Größe in „m“ als Gegenprobe');
	});

	for (const sprache of SPRACHEN) {
		test(`${sprache}: kein „rel.“, Einheit wie /api/metrics, Trip und Orte gleich`, async () => {
			let mitGruen = 0;
			let mitAlarm = 0;
			for (const id of UEBRIGE) {
				const trip = await zeile(id, 'route', sprache, BEIDSEITIG);
				const orte = await zeile(id, 'vergleich', sprache, BEIDSEITIG);
				assert.deepEqual(orte, trip, `${id}: Orte anders als Trip`);
				for (const [was, s] of Object.entries(trip)) assert.ok(!s?.includes('rel.'), `${id} ${was}: „${s}“`);
				const einheit = ROH_EINHEIT[id];
				if (einheit) assert.ok(trip.unter === einheit || trip.unter?.startsWith(`${einheit} · `), `${id} Untertitel „${trip.unter}“`);
				if (trip.gruen !== null) {
					assert.equal(trip.gruen, `${sprache === 'de' ? 'grün: 1 bis 9' : 'green: 1 to 9'} ${einheit}`.trim(), id);
					mitGruen++;
				}
				if (EIG[id].alertable && EIG[id].allowed_sides !== 'level' && !EIG[id].display_only) {
					const soll = sprache === 'de' ? ['über', 'steigt', 'unter', 'fällt'] : ['above', 'or', 'below', 'since'];
					const e = einheit ? ` ${einheit}` : '';
					assert.ok(trip.alarm.includes(`${soll[0]} 9${e} ${soll[1]} `), `${id} Alarm-Satz „${trip.alarm}“`);
					assert.ok(trip.alarm.includes(`${soll[2]} 1${e} ${soll[3]} `), `${id} Alarm-Satz „${trip.alarm}“`);
					mitAlarm++;
				}
			}
			assert.ok(mitGruen >= 10 && mitAlarm >= 5, `Gegenprobe läuft leer: ${mitGruen} Grün-Angaben, ${mitAlarm} Alarm-Sätze`);
		});
	}

	for (const context of KONTEXTE) {
		test(`Sichtweite (${context}): „m · Minimum“, Grün und Alarm in „m“`, async () => {
			const z = await zeile('visibility', context, 'de', { enabled: true, alarm_ab: 'red', lower: { red: 300, orange: 500, yellow: 1000 }, upper: {} });
			assert.equal(z.unter, 'm · Minimum');
			assert.equal(z.gruen, 'grün: ab 1000 m');
			assert.ok(z.alarm.includes('unter 300 m fällt'), z.alarm);
		});
	}
});

describe('#3947 Klarstellung: „rel.“ und Orte-Hinweis folgen threshold_relative aus /api/metrics', () => {
	/** Eigenschaften der Nullgradgrenze aus einer geänderten Katalog-Antwort. */
	const eigMit = (aendern: (k: any) => void) => {
		const k = structuredClone(Object.values(ROH.metrics).flat().find((x: any) => x.id === 'freezing_level')) as any;
		aendern(k);
		return M.eigenschaftenAusKatalog({ x: [k] })[k.id];
	};
	const ORTE = { de: 'm über Ortshöhe', en: 'm above location elevation' };

	for (const sprache of SPRACHEN) {
		test(`${sprache}: erfundene Größe mit threshold_relative=true trägt „m rel.“ und bei Orten den Hinweis`, async () => {
			const eig = eigMit((k) => Object.assign(k, { id: 'erfunden', threshold_relative: true }));
			for (const context of KONTEXTE) {
				const z = await zeile('erfunden', context, sprache, UNTEN, { eig });
				assert.equal(z.unter, context === 'vergleich' ? `m rel. · ${ORTE[sprache]}` : 'm rel.');
				assert.equal(z.gruen, sprache === 'de' ? 'grün: ab 300 m rel.' : 'green: from 300 m rel.');
				assert.ok(z.alarm.includes(' 0 m rel. '), z.alarm);
			}
		});

		test(`${sprache}: ältere Antwort ohne das Feld zeigt weder „rel.“ noch den Orte-Hinweis`, async () => {
			const eig = eigMit((k) => delete k.threshold_relative);
			for (const context of KONTEXTE) {
				const z = await zeile('freezing_level', context, sprache, UNTEN, { eig, offen: true });
				assert.equal(z.unter, UNTERTITEL.route[sprache].replace('m rel.', 'm'));
				assert.ok(!z.alles.includes('rel.'), z.alles);
				assert.ok(!z.alles.includes(ORTE[sprache]), z.alles);
			}
		});
	}
});

describe('#3947 AC-5:Reihenfolge-Prüfung der Grenzen unverändert', () => {
	const FALSCH = { lower: { red: 100, orange: 0, yellow: 300 }, upper: {} };
	const MELDUNG = {
		de: 'Unten muss rot kleiner als orange und orange kleiner als gelb sein.',
		en: 'Lower: red must be less than orange and orange less than yellow.'
	};
	for (const context of KONTEXTE) {
		for (const sprache of SPRACHEN) {
			test(`${context} ${sprache}: rot unten größer als orange unten zeigt die bisherige Meldung`, async () => {
				const fehler = M.grenzenFehler(FALSCH);
				assert.deepEqual(fehler, ['wetter.grenzen.fehler_unten']);
				const z = await zeile('freezing_level', context, sprache, { enabled: true, alarm_ab: 'orange', ...FALSCH }, { offen: true, fehler });
				assert.equal(z.fehler, MELDUNG[sprache]);
			});
		}
	}
	test('negative Grenzen in richtiger Reihenfolge ergeben keinen Fehler', () => {
		assert.deepEqual(M.grenzenFehler({ lower: { red: -800, orange: -500, yellow: -200 }, upper: {} }), []);
		assert.deepEqual(M.grenzenFehler({ lower: { red: -300, orange: 0, yellow: 300 }, upper: {} }), []);
	});
});

describe('#3947: WetterTabInhalt reicht seinen Kontext an die Zeilen durch', () => {
	// Echter Reiter im Zustand „bereit“: nur die Startwerte kommen aus dem Test (startzustandHook), Vorlage,
	// Eigenschaften und Vergleichs-Katalog sind die echten Antworten des Python-Core.
	const vorlagen = M.vorlagenAusTemplates(ROH.templates);
	const ampel = vorlagen['alpen-trekking'];
	const auswahl = [...RELATIV, 'visibility'];
	const katalogIds = liveVergleichsKatalog().metrics.map((k: any) => k.metric_id);
	const daten = { eig: EIG, vorlagen, liste: [{ id: 'alpen-trekking', label: 'Alpen-Trekking', anzahl: 0, stichworte: [] }], eigene: [] };
	const stand = { vorlageId: 'alpen-trekking', ampel, auswahl, warnungenAn: false, radarAn: false, tagesfenster: { start: 6, end: 20 }, regeln: M.ableitungsRegeln(EIG) };
	const START: [string, string][] = [
		["$state<'laedt' | 'fehler' | 'bereit'>('laedt')", "$state<'laedt' | 'fehler' | 'bereit'>('bereit')"],
		['let daten = $state<WetterDaten | null>(null);', `let daten = $state<WetterDaten | null>(${JSON.stringify(daten)});`],
		['let stand = $state<Z.WetterStand | null>(null);', `let stand = $state<Z.WetterStand | null>(${JSON.stringify(stand)});`],
		['let offen = $state<string | null>(null);', "let offen = $state<string | null>('freezing_level');"],
		['let katalogIds = $state<Set<string>>(new Set());', `let katalogIds = $state<Set<string>>(new Set(${JSON.stringify(katalogIds)}));`]
	];
	const ABO: Record<Kontext, Record<string, unknown>> = {
		route: { trip: { id: 't1', name: 'Trip', stages: [] } },
		vergleich: { preset: { id: 'p1', name: 'Orte', location_ids: ['o1', 'o2'] } }
	};
	for (const context of KONTEXTE) {
		for (const sprache of SPRACHEN) {
			test(`${context} ${sprache}: beide Zeilen mit dem Bezug ihres Kontexts`, async () => {
				const W = await lade('WetterTabInhalt', START);
				locale.set(sprache);
				const h = html(W, { context, ...ABO[context] });
				for (const id of RELATIV) {
					const z = mitTestid(h, `wetter-zeile-${id}`);
					assert.ok(z, `Zeile ${id} fehlt im Reiter`);
					assert.equal(texteVon(z!, id).unter, UNTERTITEL[context][sprache], id);
				}
				assert.ok(mitTestid(h, 'wetter-grenzen-hinweis-freezing_level'), 'Grenzen der Nullgradgrenze sind nicht offen');
				const sicht = mitTestid(h, 'wetter-zeile-visibility');
				assert.ok(sicht, 'Zeile Sichtweite fehlt');
				assert.equal(texteVon(sicht!, 'visibility').unter, sprache === 'de' ? 'm · Minimum' : 'm · minimum');
				if (context === 'vergleich') assert.doesNotMatch(text(h), HOECHSTE_STELLE);
			});
		}
	}
});
