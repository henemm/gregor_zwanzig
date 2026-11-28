// Fix-Loop #2375 (Adversary F001, AC-10): eine ERFOLGREICHE PUT-Antwort wird
// im Hub (CompareTabs.svelte) als neue Basis `currentPreset` uebernommen.
//
// Die Zusicherung wirkt dort, wo die Basis GELESEN wird: die naechste
// Hydration/Nutzlast eines ANDEREN Reiters rechnet mit dem Serverstand, nicht
// mit der veralteten Prop. Gemessen wird deshalb der Reiter-Aufbau danach
// (#3495: der Hub hydriert nichts mehr selbst; der Reiter bekommt `preset={…}` — gemessen
// wird der ECHTE `preset`-Attribut-Ausdruck der WetterTab-Einbettung, ausgewertet gegen die
// Instanz, und daraus `official_alerts_enabled`). Der Server liefert einen gemergten Stand mit einem
// Fremdfeld-Wert (`official_alerts_enabled: false`), der von der Basis (true)
// abweicht.
//
// Drei Wirkstellen: uebernehmeHubAntwort (Reiter-Rueckmeldung),
// persistPickedIds (Orte), handleToggleActive (Status).
//
// Ausfuehren:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test \
//     src/lib/components/compare/__tests__/compare_hub_uebernimmt_serverantwort_als_basis.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	umgebungFuer,
	findeKomponenten,
	attributAusdruck,
	werte,
	type Knoten
} from '../../shared/__tests__/svelteInstanzPruefstand.ts';

const HUB = join(dirname(fileURLToPath(import.meta.url)), '..', 'CompareTabs.svelte');

function basisPreset(): Record<string, unknown> {
	return {
		id: 'p1',
		name: 'Start',
		location_ids: ['a'],
		display_config: {},
		schedule: 'daily',
		previous_schedule: 'daily',
		official_alerts_enabled: true
	};
}

/** Serverstand nach dem PUT: gemergt, mit abweichendem Fremdfeld. */
function serverstand(extra: Record<string, unknown> = {}): Record<string, unknown> {
	return { ...basisPreset(), official_alerts_enabled: false, ...extra };
}

async function hub(putAntwort: Record<string, unknown>) {
	const api = { put: async () => ({ ...putAntwort }) };
	const saveController = { setSaving() {}, setSaved() {}, setError() {}, flush: async () => {} };
	const { u, ast, quelle } = await umgebungFuer(HUB, {
		preset: basisPreset(),
		locations: [],
		saveController,
		api,
		onScheduleChange: undefined
	});
	return { u, ast, quelle };
}

/** Der NAECHSTE Reiter-Aufbau liest die Basis — hier: das `preset`, das der Hub dem Reiter Wetter reicht. */
async function naechsterReiterLiest(h: { u: Knoten; ast: Knoten; quelle: string }): Promise<unknown> {
	const { u, ast, quelle } = h;
	const einbettungen = findeKomponenten(ast, 'WetterTab');
	assert.strictEqual(einbettungen.length, 1, 'Messaufbau: genau eine WetterTab-Einbettung erwartet.');
	const ausdruck = attributAusdruck(einbettungen[0], quelle, 'preset');
	assert.ok(ausdruck, 'Messaufbau: WetterTab bekommt kein preset.');
	return (werte(ausdruck as string, u) as Knoten).official_alerts_enabled;
}

describe('#2375 AC-10: erfolgreiche PUT-Antwort wird Basis fuer die naechste Nutzlast', () => {
	test('Vorbedingung: ohne PUT rechnet der naechste Reiter mit der Ausgangsbasis', async () => {
		const h = await hub(serverstand());
		assert.strictEqual(await naechsterReiterLiest(h), true);
	});

	test('uebernehmeHubAntwort: der naechste Reiter rechnet mit der Serverantwort', async () => {
		const h = await hub(serverstand());
		(h.u.uebernehmeHubAntwort as (p: unknown) => void)(serverstand());
		assert.strictEqual(
			await naechsterReiterLiest(h),
			false,
			'uebernehmeHubAntwort muss currentPreset auf die Serverantwort setzen.'
		);
	});

	test('persistPickedIds: der naechste Reiter rechnet mit der Serverantwort', async () => {
		const h = await hub(serverstand({ location_ids: ['a', 'b'] }));
		await (h.u.persistPickedIds as (ids: string[]) => Promise<void>)(['a', 'b']);
		assert.strictEqual(
			await naechsterReiterLiest(h),
			false,
			'persistPickedIds muss currentPreset auf die Serverantwort setzen.'
		);
	});

	test('handleToggleActive: der naechste Reiter rechnet mit der Serverantwort', async () => {
		const h = await hub(serverstand({ schedule: 'manual' }));
		const ok = await (h.u.handleToggleActive as () => Promise<boolean>)();
		assert.strictEqual(ok, true);
		assert.strictEqual(
			await naechsterReiterLiest(h),
			false,
			'handleToggleActive muss currentPreset auf die Serverantwort setzen.'
		);
	});

	// Die Inline-Handler im Markup (`onCompareUpdate={(updated) => { currentPreset = updated; }}`)
	// stehen nicht im Instanz-Skript. Erreichbar sind sie ueber den AST: der
	// Attribut-Ausdruck der ECHTEN Einbettung wird gegen dieselbe Umgebung `u`
	// ausgewertet (Zuweisung an `currentPreset` landet in `u`) und dann so
	// aufgerufen, wie es der Reiter nach seinem erfolgreichen PUT tut.
	// #1743: der Versand-Inhalt haengt im geteilten Baustein; der Hub reicht onCompareUpdate dort ein.
	// #2794 S3a Teil-PR 3: im Hub haengt der Baustein im Reiter Zustellung (Huelle ZustellungTab),
	// der Reiter Wetter ist der WetterTab mit eigenem onCompareUpdate — beide Einbettungen geprueft.
	// #2795 S3b Teilschritt 1b: der Hub bettet keinen AlarmeTab mehr ein — Alarme speichert der neue
	// Reiter Zustellung, dessen onCompareUpdate hier mitgeprueft wird.
	for (const komponente of ['ZustellungTab', 'WetterTab']) {
		test(`${komponente}-Einbettung: onCompareUpdate uebernimmt die Serverantwort als Basis`, async () => {
			const h = await hub(serverstand());
			const { u, ast, quelle } = h;
			const einbettungen = findeKomponenten(ast, komponente);
			assert.strictEqual(einbettungen.length, 1, `Messaufbau: genau eine ${komponente}-Einbettung erwartet.`);
			const ausdruck = attributAusdruck(einbettungen[0], quelle, 'onCompareUpdate');
			assert.ok(ausdruck, `Messaufbau: ${komponente} hat kein onCompareUpdate.`);
			const handler = werte(ausdruck as string, u) as (p: unknown) => void;
			assert.strictEqual(typeof handler, 'function');
			handler(serverstand());
			assert.strictEqual(
				await naechsterReiterLiest(h),
				false,
				`onCompareUpdate der ${komponente}-Einbettung muss currentPreset auf die Serverantwort setzen.`
			);
		});
	}
});
