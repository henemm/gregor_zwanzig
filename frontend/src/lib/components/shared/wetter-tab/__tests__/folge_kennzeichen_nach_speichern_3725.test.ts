// Issue #3725: Kennzeichen „Vorlagen-Folge“ (folgeNeu) nach erfolgreichem Speichern zuruecksetzen.
// Spec: docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md (AC-1 bis AC-8); Vorlauefer #3368 (fix_3368_vorlage_reihenfolge).
//
// Gemessen im ECHTEN Reiter Wetter (Instanz-Skript von WetterTabInhalt.svelte ueber den Pruefstand `oeffne`,
// laden2988.ts) samt echtem Speicherer (wetterTabSpeicherung.ts) bis zum PUT-Rumpf; Katalog und Vorlagen live aus
// dem Python-Core. Der Speichervorgang, den der Reiter beim Controller anmeldet, wird vom Test selbst ausgefuehrt.
//
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/folge_kennzeichen_nach_speichern_3725.test.ts

import { test, describe, beforeEach, after } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { clearEtagRegistry } from '../../../../etagRegistry.ts';
import { live, vergleichsKatalogFetch } from './wetterTabDaten.ts';
import { vorlagenAusTemplates } from '../ampelModell.ts';
import * as Z from '../wetterZustand.ts';
import { oeffne, tick, tor, type Json, type Reiter } from './laden2988.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
after(vergleichsKatalogFetch());
beforeEach(() => clearEtagRegistry());

type Kontext = 'route' | 'vergleich';
const KONTEXTE: Kontext[] = ['route', 'vergleich'];
const VORLAGEN = vorlagenAusTemplates(live().templates);
/** Bestand mit eigener Folge, die der Vorlagen-Folge entgegenlaeuft. */
const ALTE_FOLGE = ['wind', 'precipitation', 'temperature', 'gust', 'humidity'];
const ID: Record<Kontext, string> = { route: 'trip-3725', vergleich: 'orte-3725' };
const PFAD_PUT: Record<Kontext, string> = { route: '/api/trips/trip-3725/weather-config', vergleich: '/api/compare/presets/orte-3725' };

function abo(context: Kontext, folge: string[] = ALTE_FOLGE): Json {
	return context === 'route'
		? { id: ID.route, name: 'T', stages: [], display_config: { metrics: folge.map((id, i) => ({ metric_id: id, enabled: true, bucket: 'primary', order: i })), ampel: { template: 'allgemein' } }, report_config: {} }
		: { id: ID.vergleich, name: 'O', location_ids: ['o1'], display_config: { active_metrics: folge.map((id) => ({ metric_id: id, aggregation: 'max' })), ampel: { template: 'allgemein' } } };
}
/** Folge der Metriken im PUT (Trip: /weather-config.metrics, Orte: display_config.active_metrics). */
function folgeImPut(context: Kontext, put: Json): string[] {
	const zeilen: Json[] = context === 'route' ? put.rumpf.metrics : put.rumpf.display_config.active_metrics;
	return zeilen.map((z) => z.metric_id);
}
const nurAlte = (folge: string[]) => folge.filter((id) => ALTE_FOLGE.includes(id));

type Steuerung = { modus: 'ok' | 'fehler' | '412'; halte?: Promise<void> };
async function reiter(context: Kontext, o: { createMode?: boolean; folge?: string[] } = {}) {
	const dasAbo = abo(context, o.folge);
	const geplant: ((init?: RequestInit) => Promise<void>)[] = [];
	const puts: { pfad: string; rumpf: Json }[] = [];
	const steuer: Steuerung = { modus: 'ok' };
	const netz = {
		get: async () => {
			throw new Error('Messaufbau: kein Nachladen');
		},
		put: async (pfad: string, rumpf: Json) => {
			puts.push({ pfad, rumpf: JSON.parse(JSON.stringify(rumpf)) });
			if (steuer.halte) await steuer.halte;
			if (steuer.modus === 'fehler') throw Object.assign(new Error('Serverfehler'), { status: 500 });
			if (steuer.modus === '412') throw Object.assign(new Error('Konflikt'), { status: 412 });
			return structuredClone(dasAbo);
		}
	};
	const r = await oeffne(context, dasAbo, { createMode: o.createMode, netz, saat: { saveController: { schedule: (fn: (i?: RequestInit) => Promise<void>) => void geplant.push(fn), cancel: () => {} } } });
	/** Fuehrt alle angemeldeten Speichervorgaenge aus; ein Fehlschlag wird zurueckgegeben, nicht geworfen. */
	const speichern = async () => {
		const fehler: unknown[] = [];
		for (const fn of geplant.splice(0)) await fn().catch((e: unknown) => void fehler.push(e));
		return { puts: puts.splice(0), fehler };
	};
	return { r, dasAbo, geplant, puts, steuer, speichern };
}
const folgeNeu = (r: Reiter): unknown => r.u.stand.folgeNeu;
const vorlageUebernehmen = (r: Reiter, id = 'wandern') => r.uebernehmen(id);
/** Messaufbau: die Vorlagen-Folge weicht von der gespeicherten ab (sonst waere nichts zu unterscheiden). */
function vorlagenFolge(context: Kontext, id = 'wandern'): string[] {
	const s = Z.mitVorlage(Z.standAusAbo(context, abo(context), { template: 'allgemein', metrics: {} } as never, {}, { eig: undefined } as never), id, VORLAGEN, context, {});
	return nurAlte(s.auswahl);
}

for (const context of KONTEXTE) {
	const art = context === 'route' ? 'Trip' : 'Orte';

	describe(`#3725 AC-1/AC-2 (${art}): nach erfolgreichem Speichern ist folgeNeu gelöscht`, () => {
		test(`${context}: Vorlage übernehmen setzt das Kennzeichen, erfolgreiches Speichern löscht es`, async () => {
			const { r, speichern } = await reiter(context);
			vorlageUebernehmen(r);
			assert.equal(folgeNeu(r), true, 'Messaufbau: nach „Vorlage übernehmen“ ist das Kennzeichen gesetzt');
			const { puts, fehler } = await speichern();
			assert.deepEqual(fehler, [], 'Speichern sollte gelingen');
			assert.ok(puts.some((p) => p.pfad === PFAD_PUT[context]), 'Messaufbau: der PUT ist hinausgegangen');
			assert.ok(!folgeNeu(r), 'folgeNeu muss nach dem erfolgreichen Speichern gelöscht sein');
		});

		test(`${context}: Zurücksetzen setzt das Kennzeichen, erfolgreiches Speichern löscht es`, async () => {
			const { r, speichern } = await reiter(context);
			r.zuruecksetzen();
			assert.equal(folgeNeu(r), true, 'Messaufbau: nach „Zurücksetzen“ ist das Kennzeichen gesetzt');
			await speichern();
			assert.ok(!folgeNeu(r), 'folgeNeu muss nach dem erfolgreichen Speichern gelöscht sein');
		});
	});

	describe(`#3725 AC-3 (${art}): geänderte Folge wird nicht von der Vorlagen-Folge überstimmt`, () => {
		test(`${context}: Folge außerhalb geändert, andere Einstellung speichern schreibt die geänderte Folge`, async () => {
			const { r, dasAbo, speichern } = await reiter(context);
			vorlageUebernehmen(r);
			await speichern();
			// Die Folge des Abos wird ausserhalb des Reiters geaendert (hier: umgekehrt).
			const aussen = [...ALTE_FOLGE].reverse();
			if (context === 'route') dasAbo.display_config.metrics = aussen.map((id, i) => ({ metric_id: id, enabled: true, bucket: 'primary', order: i }));
			else dasAbo.display_config.active_metrics = aussen.map((id) => ({ metric_id: id, aggregation: 'max' }));
			assert.notDeepEqual(vorlagenFolge(context), nurAlte(aussen), 'Messaufbau: Vorlagen-Folge ≠ geänderte Folge');
			// Andere Einstellung aendern: Tagesfenster.
			const start = r.u.stand.tagesfenster?.start ?? 6;
			r.u.aendern({ ...r.u.stand, tagesfenster: { ...r.u.stand.tagesfenster, start: start === 7 ? 8 : 7 } });
			const { puts } = await speichern();
			const put = puts.find((p) => p.pfad === PFAD_PUT[context]);
			assert.ok(put, 'kein PUT nach der Änderung');
			assert.deepEqual(nurAlte(folgeImPut(context, put)), aussen, 'die geänderte Folge muss erhalten bleiben (nicht die Vorlagen-Folge)');
		});
	});

	describe(`#3725 AC-4 (${art}): Speichern scheitert, folgeNeu bleibt`, () => {
		for (const modus of ['fehler', '412'] as const)
			test(`${context}: ${modus === 'fehler' ? 'PUT-Fehler (500)' : 'Konflikt 412'} lässt folgeNeu gesetzt`, async () => {
				const { r, steuer, speichern } = await reiter(context);
				vorlageUebernehmen(r);
				steuer.modus = modus;
				const { puts, fehler } = await speichern();
				assert.ok(puts.length > 0, 'Messaufbau: es wurde gesendet');
				assert.ok(fehler.length > 0, 'Messaufbau: das Speichern ist gescheitert');
				assert.equal(folgeNeu(r), true, 'folgeNeu muss nach gescheitertem Speichern gesetzt bleiben');
			});

		test(`${context}: nach gescheitertem Speichern schreibt der nächste erfolgreiche Versuch die Vorlagen-Folge`, async () => {
			const { r, steuer, speichern } = await reiter(context);
			vorlageUebernehmen(r);
			steuer.modus = 'fehler';
			await speichern();
			steuer.modus = 'ok';
			r.u.aendern({ ...r.u.stand, tagesfenster: { ...r.u.stand.tagesfenster, start: (r.u.stand.tagesfenster?.start ?? 6) === 7 ? 8 : 7 } });
			const { puts } = await speichern();
			const put = puts.find((p) => p.pfad === PFAD_PUT[context]);
			assert.ok(put, 'kein PUT');
			assert.deepEqual(nurAlte(folgeImPut(context, put)), vorlagenFolge(context), 'Vorlagen-Folge wird geschrieben');
			assert.ok(!folgeNeu(r), 'nach dem erfolgreichen Speichern gelöscht');
		});
	});

	describe(`#3725 AC-5 (${art}): zweite Übernahme während des Speicherns`, () => {
		test(`${context}: Antwort des ersten Speicherns löscht das Kennzeichen der zweiten Übernahme nicht`, async () => {
			const { r, steuer, geplant, puts, speichern } = await reiter(context);
			vorlageUebernehmen(r, 'wandern');
			const halte = tor();
			steuer.halte = halte.versprechen;
			const erstes = geplant.splice(0);
			assert.equal(erstes.length, 1, 'Messaufbau: ein Speichervorgang angemeldet');
			const laeuft = erstes[0]();
			await tick(30);
			assert.equal(puts.length, 1, 'Messaufbau: der erste PUT ist unterwegs');
			// Zweite Uebernahme, waehrend der erste PUT noch laeuft.
			vorlageUebernehmen(r, 'allgemein');
			assert.equal(folgeNeu(r), true, 'Messaufbau: zweite Übernahme setzt das Kennzeichen');
			halte.auf();
			await laeuft;
			assert.equal(folgeNeu(r), true, 'folgeNeu der zweiten Übernahme muss erhalten bleiben');
			assert.ok(geplant.length >= 1, 'Messaufbau: die zweite Übernahme hat einen Speichervorgang angemeldet');
			steuer.halte = undefined;
			await speichern();
			assert.ok(!folgeNeu(r), 'nach dem Speichern der zweiten Übernahme gelöscht');
		});
	});
}

describe('#3725 AC-6: Anlege-Modus lässt folgeNeu gesetzt', () => {
	for (const context of KONTEXTE)
		test(`${context}: Anlegen meldet den Stand mit Kennzeichen, kein PUT`, async () => {
			const { r, puts } = await reiter(context, { createMode: true });
			vorlageUebernehmen(r);
			assert.equal(folgeNeu(r), true, 'Kennzeichen nach „Vorlage übernehmen“');
			assert.ok(r.gemeldet.length >= 2, 'Messaufbau: der Stand ging an die Anlege-Seite');
			assert.equal(folgeNeu(r), true, 'Kennzeichen bleibt im Anlege-Modus gesetzt');
			assert.deepEqual(puts, [], 'im Anlegen wird nicht gespeichert');
			assert.deepEqual(r.schreibend(), [], 'im Anlegen schreibt der Reiter nichts');
		});
});

describe('#3725 AC-8: „Zurücksetzen“ schreibt die Vorlagen-Folge (Dauertest für F002)', () => {
	// Ein echter Klick ist im Pruefstand nicht moeglich (Instanz-Skript ohne DOM, VorlageKarte wird nicht gerendert). `zuruecksetzen()`
	// wertet den Rueckruf `onZuruecksetzen` aus, den WetterTabInhalt.svelte dem Knopf der VorlageKarte WIRKLICH uebergibt.
	test('route: Knopf „Zurücksetzen“ sendet einen PUT mit der Vorlagen-Folge', async () => {
		const { r, speichern } = await reiter('route');
		const vorlage = nurAlte(Z.mitVorlage(r.u.stand, r.u.stand.vorlageId, VORLAGEN, 'route', {}).auswahl);
		assert.notDeepEqual(vorlage, ALTE_FOLGE, 'Messaufbau: gespeicherte Folge weicht von der Vorlage ab');
		r.zuruecksetzen();
		const { puts } = await speichern();
		const put = puts.find((p) => p.pfad === PFAD_PUT.route);
		assert.ok(put, 'kein PUT auf /weather-config');
		const aktiv = (put.rumpf.metrics as Json[]).filter((m) => m.enabled !== false).map((m) => m.metric_id);
		assert.deepEqual(nurAlte(aktiv), vorlage, 'PUT trägt die Vorlagen-Folge');
	});
});

// # doc-compliance-test
// AC-7 (Werkzeug-Klasse, Ausnahme der Test-Politik): geprueft wird ein Kommentar im Quelltext, kein Verhalten.
describe('#3725 AC-7: Kommentar an inAuswahlFolge verweist auf ADR-0109', () => {
	test('ampelSchreiben.ts: Kommentar vor inAuswahlFolge nennt ADR-0109 (Nachtrag 2026-11-30), nicht ADR-0105', () => {
		const quelle = readFileSync(join(HIER, '..', 'ampelSchreiben.ts'), 'utf-8');
		const stelle = quelle.indexOf('function inAuswahlFolge');
		assert.ok(stelle > 0, 'Messaufbau: inAuswahlFolge gefunden');
		const kommentar = quelle.slice(quelle.lastIndexOf('/**', stelle), stelle);
		assert.ok(kommentar.includes('ADR-0109'), 'Kommentar verweist auf ADR-0109');
		assert.ok(kommentar.includes('Nachtrag 2026-11-30'), 'Kommentar nennt den Nachtrag 2026-11-30');
		assert.ok(!kommentar.includes('ADR-0105'), 'Kommentar verweist nicht mehr auf ADR-0105');
	});
});
