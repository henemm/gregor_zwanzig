// Issue #3969, AC-2 (Spec docs/specs/modules/rework_3969_alarme_baustein_loeschen.md): die Anlege-Aufträge
// von Trip und Orten bleiben nach dem Löschen des alten Alarme-Bausteins Feld für Feld gleich.
//
// Referenz: fixtures/anlege_auftraege_3969.json, vor der Löschung aus dem Ist-Verhalten erzeugt und
// eingefroren. Neu erzeugen NUR bei bewusster Rumpf-Änderung:
//   cd frontend && GZ_FIXTURE_SCHREIBEN=1 npm test -- src/lib/components/shared/__tests__/anlege_auftraege_unveraendert_3969.test.ts
// #4020 B1 (bewusste Rumpf-Änderung, so neu erzeugt): `report_config.daily_summary_metrics` entfällt im Trip-Auftrag;
// fehlt es, setzt der Python-Lader die Grundauswahl.
//
// Messaufbau: die ECHTEN Instanz-Skripte von TripNewEditor.svelte und CompareNewEditor.svelte
// (standardwerteEditorPruefstand.ts). Bedient wird über die ECHTEN Rückkanäle (`onAnlegeStand`), die der
// Editor an seine `<ZustellungTab>`- und `<WetterTab>`-Einbettung hängt; die Stand-Berichte des Reiters
// Wetter baut dessen eigene Nutzlast-Funktion (ampelSchreiben.ts). Der Auftrag wird am `api.post`
// mitgeschnitten. Kein Bezug auf `applyAlarm*`, `metricLevels` oder `metricChannels` (fallen mit #3969 weg).
//
//   cd frontend && npm test -- src/lib/components/shared/__tests__/anlege_auftraege_unveraendert_3969.test.ts

import { test, describe, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { editorUmgebung, derivedNeu, COMPARE_EDITOR, TRIP_EDITOR, type EditorUmgebung } from './standardwerteEditorPruefstand.ts';
import { buendelAus, MATCH_MEDIA } from './compareNeuEditorPruefstand.ts';
import { standAusPreset, standAusTrip, type ZustellungStand } from '../zustellung-tab/zustellungModell.ts';
import { tripSpeicherPayload, vergleichSpeicherPayload } from '../wetter-tab/ampelSchreiben.ts';
import { locale } from '../../../i18n/index.ts';

type J = any; // eslint-disable-line @typescript-eslint/no-explicit-any
const klon = <T>(v: T): T => JSON.parse(JSON.stringify(v));

const FIXTURE = join(dirname(fileURLToPath(import.meta.url)), 'fixtures', 'anlege_auftraege_3969.json');
type Fall = 'trip_ohne_aenderung' | 'trip_mit_aenderung' | 'orte_ohne_aenderung' | 'orte_mit_aenderung';

// Kein Netz: der Katalog-Abruf der Orte scheitert, der Editor nimmt dann die Kennung der Wettergröße.
const echtesFetch = globalThis.fetch;
before(() => {
	globalThis.fetch = (async () => {
		throw new Error('kein Netz im Test');
	}) as typeof fetch;
});
after(() => {
	globalThis.fetch = echtesFetch;
});

/** Stand-Bericht des Reiters Wetter, klein und fest (unabhängig von Katalog und Vorlagen-Daten). */
const wetterEingabe = (warnungenAn: boolean): J => {
	const ampel = { template: 'allgemein', metrics: { wind: { enabled: true, lower: {}, upper: { yellow: 40, red: 60 }, alarm_ab: 'red' } } };
	return {
		vorlage: { template: 'allgemein', metrics: { wind: { enabled: true, lower: {}, upper: { yellow: 30, red: 60 }, alarm_ab: 'red' } } },
		aufgeloest: ampel,
		auswahl: ['wind'],
		displayConfig: {},
		aggregationFuer: () => 'max',
		folgeNeu: false,
		regeln: [], // #4020 B2: Auswahl nur `wind` (ohne abgeleitete Kinder)
		warnFelder: null,
		warnungenAn,
		radarAn: true,
		tagesfenster: { start: 5, end: 20 }
	};
};

/** Alle geänderten Werte weichen von der Vorbelegung ab; Briefing- und Alarm-Kanäle sind getrennt belegt. */
const GEAENDERT = (s: ZustellungStand): ZustellungStand => ({
	...s,
	alarme: { email: false, telegram: false, sms: true, premium_sms: true },
	dringlichkeit: { email: 'MODERATE', telegram: 'HIGH', sms: 'LOW', premium_sms: 'MODERATE' },
	stilleAn: true,
	stilleVon: '21:15',
	stilleBis: '07:45',
	cooldown: 45
});

async function editor(datei: string, stateOverride: J, id: string): Promise<{ e: EditorUmgebung; gesendet: J[] }> {
	const gesendet: J[] = [];
	const e = await editorUmgebung(datei, {
		stateOverride,
		vorlage: null,
		locations: [],
		window: MATCH_MEDIA,
		api: { post: async (url: string, rumpf: J) => (gesendet.push({ url, rumpf: klon(rumpf) }), { id }), get: async () => [] }
	});
	return { e, gesendet };
}

const melden = async (e: EditorUmgebung, reiter: string, n: unknown): Promise<void> => {
	derivedNeu(e);
	await (buendelAus(e, reiter, 'onAnlegeStand') as unknown as (n: unknown) => unknown)(n);
	derivedNeu(e);
};

const eintritt = (e: EditorUmgebung, prop: 'trip' | 'preset'): J => (derivedNeu(e), klon(buendelAus(e, 'ZustellungTab', prop)));

async function tripAuftrag(geaendert: boolean): Promise<J> {
	const { e, gesendet } = await editor(TRIP_EDITOR, { name: 'Neu-3969', startDate: '2027-07-01', stageNames: ['Eins', 'Zwei'] }, 'trip-neu');
	await melden(e, 'WetterTab', tripSpeicherPayload(wetterEingabe(true)));
	if (geaendert) {
		await melden(e, 'WetterTab', tripSpeicherPayload(wetterEingabe(false)));
		await melden(e, 'ZustellungTab', { stand: GEAENDERT(standAusTrip(eintritt(e, 'trip'))), nutzlast: { versand: null, alarme: null } });
	}
	e.u.ready = true; // hängt am GPX-Upload, für den Speicherweg ohne Belang
	assert.equal(await e.u.buildAndSave(), 'trip-neu', `buildAndSave scheiterte: ${e.u.saveError}`);
	assert.equal(gesendet.length, 1, 'genau ein Anlege-Auftrag');
	assert.equal(gesendet[0].url, '/api/trips');
	const p = gesendet[0].rumpf;
	// Zufallskennungen: Form prüfen, dann festsetzen.
	for (const o of [p, ...p.stages]) {
		assert.match(o.id, /^[0-9a-f]{8}$/);
		o.id = '<id>';
	}
	return p;
}

async function orteAuftrag(geaendert: boolean): Promise<J> {
	const { e, gesendet } = await editor(
		COMPARE_EDITOR,
		{ activeTab: 'zustellung', isMobileViewport: false, metrikenVisited: true, zustellungVisited: true, name: 'Neu-3969', pickedIds: ['loc-a', 'loc-b'] },
		'cmp-neu'
	);
	await melden(e, 'WetterTab', vergleichSpeicherPayload({ ...wetterEingabe(true), displayConfig: { active_metrics: [] } }));
	if (geaendert) {
		await melden(e, 'WetterTab', vergleichSpeicherPayload({ ...wetterEingabe(false), displayConfig: { active_metrics: [] } }));
		await melden(e, 'ZustellungTab', { stand: GEAENDERT(standAusPreset(eintritt(e, 'preset'))), nutzlast: { versand: null, alarme: null } });
	}
	assert.equal(e.u.canActivateNow, true, 'Messaufbau: „Briefing aktivieren“ gesperrt');
	await e.u.handleActivate();
	assert.equal(gesendet.length, 1, 'genau ein Anlege-Auftrag');
	assert.equal(gesendet[0].url, '/api/compare/presets');
	return gesendet[0].rumpf;
}

const BAUEN: Record<Fall, () => Promise<J>> = {
	trip_ohne_aenderung: () => tripAuftrag(false),
	trip_mit_aenderung: () => tripAuftrag(true),
	orte_ohne_aenderung: () => orteAuftrag(false),
	orte_mit_aenderung: () => orteAuftrag(true)
};

if (process.env.GZ_FIXTURE_SCHREIBEN === '1') {
	const ref: J = {};
	for (const [fall, bauen] of Object.entries(BAUEN)) ref[fall] = await bauen();
	mkdirSync(dirname(FIXTURE), { recursive: true });
	writeFileSync(FIXTURE, JSON.stringify(ref, null, '\t') + '\n', 'utf-8');
}
const REFERENZ = JSON.parse(readFileSync(FIXTURE, 'utf-8')) as Record<Fall, J>;

describe('#3969 AC-2: Anlege-Auftrag feldgleich mit dem Stand vor der Löschung', () => {
	for (const fall of Object.keys(BAUEN) as Fall[]) {
		test(fall, async () => {
			assert.deepEqual(await BAUEN[fall](), REFERENZ[fall]);
		});
	}
});

describe('#3969 AC-4: der Anlege-Auftrag hängt nicht an der Sprache', () => {
	for (const fall of ['trip_mit_aenderung', 'orte_mit_aenderung'] as const) {
		test(`${fall} auf Englisch`, async () => {
			locale.set('en');
			try {
				assert.deepEqual(await BAUEN[fall](), REFERENZ[fall]);
			} finally {
				locale.set('de');
			}
		});
	}
});

describe('#3969 AC-2: die Referenz trägt die Einstellungen, um die es geht', () => {
	const KANAELE_NEU = { email: false, telegram: false, sms: true, premium_sms: true };
	const DRINGLICHKEIT_NEU = { email: 'MODERATE', telegram: 'HIGH', sms: 'LOW', premium_sms: 'MODERATE' };

	test('Trip: leeres Feld für Alarmstufen in beiden Fällen', () => {
		assert.deepEqual(REFERENZ.trip_ohne_aenderung.display_config.metric_alert_levels, {});
		assert.deepEqual(REFERENZ.trip_mit_aenderung.display_config.metric_alert_levels, {});
	});

	for (const art of ['trip', 'orte'] as const) {
		test(`${art}: geänderte Werte stehen im Auftrag, ohne Änderung stehen andere dort`, () => {
			const mit = REFERENZ[`${art}_mit_aenderung`];
			const ohne = REFERENZ[`${art}_ohne_aenderung`];
			assert.deepEqual(mit.alert_channels, KANAELE_NEU);
			assert.deepEqual(mit.alert_channel_thresholds, DRINGLICHKEIT_NEU);
			assert.equal(mit.alert_quiet_from, '21:15');
			assert.equal(mit.alert_quiet_to, '07:45');
			assert.equal(mit.alert_cooldown_minutes, 45);
			assert.equal(mit.official_alerts_enabled, false);
			assert.equal(mit.official_warnings.enabled, false);
			for (const feld of ['alert_channels', 'alert_channel_thresholds', 'alert_quiet_from', 'alert_quiet_to', 'alert_cooldown_minutes', 'official_alerts_enabled', 'official_warnings'])
				assert.notDeepEqual(mit[feld], ohne[feld], `${feld} ist in beiden Fällen gleich, die Änderung wäre unsichtbar`);
		});
	}
});
