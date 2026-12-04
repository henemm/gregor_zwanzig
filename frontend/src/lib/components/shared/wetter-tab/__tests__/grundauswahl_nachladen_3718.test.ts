// Issue #3718 (Fix-Loop 1, Adversary F002/F003): Grundauswahl des Laders am Wirkort.
// Spec: docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md (AC-1, AC-7).
//
//   F002: `ladeGrundauswahl` — Antwort ohne Feld `grundauswahl` bzw. mit `null` ⇒ `null` (nie eine erfundene leere
//         Auswahl); `standAusAbo` wirft damit `GrundauswahlFehlt` (kein stiller Register-Standard).
//   F003: `neuGeladen` des echten Reiters (WetterTabInhalt, Pruefstand laden2988) mit einem Abo OHNE eigene
//         Anzeige-Einstellung holt die Grundauswahl nach: Erfolg ⇒ Auswahl = grundauswahl.metrics (echtes Python,
//         placementsOrakel); Abruf scheitert ⇒ phase 'fehler' und `stand` null („Erneut laden“ hydriert neu).
//
// Kein Mock-Theater: der Server antwortet mit echtem Python (grundauswahlVon) oder scheitert wie das Netz;
// die Antworten „ohne Feld“/`null` sind die Formen, die ein älterer bzw. gestörter Server liefert.
//
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/grundauswahl_nachladen_3718.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

import { aufgeloestVon, grundauswahlVon, oeffne, tick, type Json } from './laden2988.ts';
import { live } from './wetterTabDaten.ts';
import { eigenschaftenAusKatalog, registerStandard } from '../ampelModell.ts';
import { ladeGrundauswahl } from '../wetterTabLaden.ts';
import { tabellenPfad } from '../wasStehtWoSpeicherung.ts';
import * as Z from '../wetterZustand.ts';

const EIG = eigenschaftenAusKatalog(live().metrics);
const STANDARD = registerStandard(EIG);

const OHNE: Json = { id: 't3718-nach', name: 'T', stages: [], aggregation: { profile: 'wandern' }, report_config: {} };
const EIGENE: Json = { ...OHNE, display_config: { metrics: [{ metric_id: 'wind', enabled: true }, { metric_id: 'gust', enabled: true }] } };

/** Lese-Client, der nur den placements-Pfad dieses Abos kennt und mit `antwort` beantwortet. */
function client(abo: Json, antwort: () => Promise<unknown>) {
	const aufrufe: string[] = [];
	return {
		aufrufe,
		get: async (pfad: string) => {
			aufrufe.push(pfad);
			assert.equal(pfad, tabellenPfad('route', String(abo.id)), `unerwartet: GET ${pfad}`);
			return antwort();
		}
	};
}

describe('#3718 F002: ladeGrundauswahl erfindet keine Auswahl', () => {
	test('echte Server-Antwort: Grundauswahl des Laders (Messaufbau)', async () => {
		const soll = grundauswahlVon('route', OHNE);
		assert.ok(soll?.metrics?.length, 'Messaufbau: Python liefert keine Grundauswahl');
		const c = client(OHNE, async () => ({ grundauswahl: grundauswahlVon('route', OHNE) }));
		assert.deepEqual(await ladeGrundauswahl(c as never, 'route', OHNE as never), soll);
		assert.equal(c.aufrufe.length, 1);
	});

	for (const [name, antwort] of [
		['antwort_ohne_feld', {}],
		['feld_null', { grundauswahl: null }],
		['antwort_null', null]
	] as const) {
		test(`${name} → null, und standAusAbo wirft GrundauswahlFehlt`, async () => {
			const c = client(OHNE, async () => structuredClone(antwort));
			const g = await ladeGrundauswahl(c as never, 'route', OHNE as never);
			assert.equal(c.aufrufe.length, 1, 'Messaufbau: der Server wurde nicht gefragt');
			assert.equal(g, null);
			assert.throws(
				() => Z.standAusAbo('route', OHNE as never, aufgeloestVon(OHNE), {}, { eig: EIG, grundauswahl: g } as never),
				(e: unknown) => (e as Error)?.name === 'GrundauswahlFehlt'
			);
		});
	}

	test('eigene Anzeige-Einstellung: nichts angefragt (undefined)', async () => {
		const c = client(EIGENE, async () => assert.fail('nicht anfragen'));
		assert.equal(await ladeGrundauswahl(c as never, 'route', EIGENE as never), undefined);
		assert.equal(c.aufrufe.length, 0);
	});
});

/** Reiter mit eigener Liste geöffnet; der placements-Pfad antwortet danach wie `antwort`. */
async function reiterMitEigenerListe(antwort: (pfad: string) => Promise<unknown>) {
	const r = await oeffne('route', EIGENE);
	assert.deepEqual(r.u.stand.auswahl, ['wind', 'gust'], 'Messaufbau: Reiter zeigt die eigene Liste');
	const pfade: string[] = [];
	const lesen = r.u.api.get;
	r.u.api.get = async (pfad: string) => {
		pfade.push(pfad);
		if (pfad === tabellenPfad('route', String(EIGENE.id))) return antwort(pfad);
		return lesen(pfad);
	};
	return { r, pfade };
}
const warten = async () => {
	for (let i = 0; i < 10; i++) await tick(0);
};

describe('#3718 F003: neuGeladen ohne Anzeige-Einstellung lädt die Grundauswahl nach', () => {
	test('Erfolg: Auswahl = grundauswahl.metrics des Servers, Reiter bereit', async () => {
		const g = grundauswahlVon('route', OHNE);
		assert.notDeepEqual([...g.metrics].sort(), [...STANDARD].sort(), 'Messaufbau: Grundauswahl = Register-Standard');
		const { r, pfade } = await reiterMitEigenerListe(async () => ({ grundauswahl: structuredClone(g) }));
		r.u.neuGeladen(structuredClone(OHNE), aufgeloestVon(OHNE));
		await warten();
		assert.deepEqual(pfade, [tabellenPfad('route', String(OHNE.id))], 'Grundauswahl nicht beim Server angefragt');
		assert.equal(r.u.phase, 'bereit');
		assert.deepEqual(r.u.stand?.auswahl, g.metrics);
		assert.equal(r.u.fehler.length, 0);
	});

	test('Abruf scheitert: phase fehler, stand null (kein alter Stand, kein Register-Standard)', async () => {
		const { r, pfade } = await reiterMitEigenerListe(async () => Promise.reject({ status: 503, error: 'kaputt' }));
		r.u.neuGeladen(structuredClone(OHNE), aufgeloestVon(OHNE));
		await warten();
		assert.equal(pfade.length, 1, 'Messaufbau: Grundauswahl nicht angefragt');
		assert.equal(r.u.phase, 'fehler');
		assert.equal(r.u.stand, null, 'alter Stand bleibt stehen; „Erneut laden“ hydriert dann nicht neu');
	});

	test('Kontrolle: neues Abo mit eigener Liste fragt nichts an', async () => {
		const { r, pfade } = await reiterMitEigenerListe(async () => assert.fail('nicht anfragen'));
		const neu = { ...EIGENE, display_config: { metrics: [{ metric_id: 'precipitation', enabled: true }] } };
		r.u.neuGeladen(neu, aufgeloestVon(neu));
		await warten();
		assert.equal(pfade.length, 0);
		assert.equal(r.u.phase, 'bereit');
		assert.deepEqual(r.u.stand.auswahl, ['precipitation']);
	});
});
