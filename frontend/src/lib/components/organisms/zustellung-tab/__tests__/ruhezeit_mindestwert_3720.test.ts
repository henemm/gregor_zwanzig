// Issue #3720 (AC-5): Ruhezeit-Feld nimmt nur Werte ab 15 Minuten an — Reiter Zustellung (Trip UND
// Ortsvergleich, EIN Baustein StilleStunden.svelte) und die Karte im Alarme-Reiter beim Anlegen
// (AlertCooldownCard.svelte).
// Spec: docs/specs/modules/fix_3720_ruhezeit_mindestwert.md (Implementation Details §3, AC-5).
//
// Verhaltenstest, kein Quelltext-Muster: die ECHTEN Instanz-Skripte werden ueber den Pruefstand
// (`svelteInstanzPruefstand.ts`) gegen gesaete Props ausgewertet, die Feld-Handler mit Eingaben
// aufgerufen. Das Attribut `min=15` zaehlt ausdruecklich NICHT als Nachweis.
//
// Festgelegte Schnittstelle (GREEN baut genau diese), in
// `frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts`:
//   export const MIN_RUHEZEIT_MINUTEN = 15;
//   export function ruhezeitGueltig(n: number): boolean   // ganze Zahl >= MIN_RUHEZEIT_MINUTEN
// StilleStunden.svelte (cooldownEingabe, cooldownUebernehmen) und AlertCooldownCard.svelte nutzen sie.
//
//   cd frontend && npm test -- src/lib/components/organisms/zustellung-tab/__tests__/ruhezeit_mindestwert_3720.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { ohneTypen, umgebungFuer, werte, type Knoten } from '../../../shared/__tests__/svelteInstanzPruefstand.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const STILLE = resolve(HIER, '../StilleStunden.svelte');
const KARTE = resolve(HIER, '../../../alerts-tab/AlertCooldownCard.svelte');
const MODELL = resolve(HIER, '../../../shared/zustellung-tab/zustellungModell.ts');

const GESPEICHERT = 30;

/** Ein Feld-Ereignis wie vom Browser: `currentTarget` und `target` zeigen auf dasselbe Eingabefeld. */
function feld(wert: string): { feld: { value: string }; ereignis: Knoten } {
	const f = { value: wert };
	return { feld: f, ereignis: { currentTarget: f, target: f } };
}

async function stilleStunden() {
	const gemeldet: Knoten[] = [];
	const stand = { cooldown: GESPEICHERT, stilleAn: false, stilleVon: '22:00', stilleBis: '06:00' };
	const { u } = await umgebungFuer(STILLE, { stand, onaendern: (neu: Knoten) => gemeldet.push(neu) }, { jsAlsTs: true });
	assert.equal(typeof u.cooldownEingabe, 'function', 'Messaufbau: cooldownEingabe aus dem echten Skript');
	assert.equal(typeof u.cooldownUebernehmen, 'function', 'Messaufbau: cooldownUebernehmen aus dem echten Skript');
	return { u, gemeldet };
}

describe('#3720 AC-5: StilleStunden (Reiter Zustellung, Trip und Ortsvergleich)', () => {
	for (const wert of ['14', '0', '1', '']) {
		test(`eingabe_${wert || 'leer'}_wird_nicht_gemeldet`, async () => {
			const { u, gemeldet } = await stilleStunden();
			u.cooldownEingabe(feld(wert).ereignis);
			assert.deepEqual(gemeldet, [], `Eingabe „${wert}“ darf nicht als neuer Stand gemeldet werden`);
		});

		test(`verlassen_mit_${wert || 'leer'}_speichert_nicht_und_setzt_zurueck`, async () => {
			const { u, gemeldet } = await stilleStunden();
			const { feld: f, ereignis } = feld(wert);
			u.cooldownUebernehmen(ereignis);
			assert.deepEqual(gemeldet, [], `Verlassen mit „${wert}“ darf nichts speichern`);
			assert.equal(f.value, String(GESPEICHERT), `Feld springt auf den gespeicherten Wert ${GESPEICHERT} zurueck`);
		});
	}

	// [Regressionsschutz] heute gruen: ab 15 wird gemeldet.
	for (const wert of ['15', '45']) {
		test(`eingabe_${wert}_wird_gemeldet`, async () => {
			const { u, gemeldet } = await stilleStunden();
			u.cooldownEingabe(feld(wert).ereignis);
			assert.equal(gemeldet.length, 1);
			assert.equal(gemeldet[0].cooldown, Number(wert));
		});

		test(`verlassen_mit_${wert}_speichert`, async () => {
			const { u, gemeldet } = await stilleStunden();
			u.cooldownUebernehmen(feld(wert).ereignis);
			assert.equal(gemeldet.length, 1);
			assert.equal(gemeldet[0].cooldown, Number(wert));
		});
	}
});

/** Handler eines `<input>` der Karte (`oninput`/`onchange`/`onblur`) gegen die Umgebung `u` auswerten. */
function eingabeHandler(ast: Knoten, quelle: string, u: Knoten): Array<(e: Knoten) => void> {
	const handler: Array<(e: Knoten) => void> = [];
	function lauf(n: unknown): void {
		if (n === null || typeof n !== 'object') return;
		if (Array.isArray(n)) return n.forEach(lauf);
		const k = n as Knoten;
		if (k.type === 'RegularElement' && k.name === 'input') {
			for (const a of (k.attributes ?? []) as Knoten[]) {
				if (a.type !== 'Attribute' || !['oninput', 'onchange', 'onblur'].includes(a.name)) continue;
				if (a.value?.type !== 'ExpressionTag') continue;
				handler.push(werte(ohneTypen(quelle, a.value.expression), u) as (e: Knoten) => void);
			}
		}
		for (const key of Object.keys(k)) if (key !== 'parent' && key !== 'loc') lauf(k[key]);
	}
	lauf(ast.fragment);
	return handler;
}

async function karte(start: number | undefined) {
	const { ast, quelle, u } = await umgebungFuer(KARTE, { cooldown_minutes: start }, { jsAlsTs: true });
	const handler = eingabeHandler(ast, quelle, u);
	assert.ok(handler.length >= 1, 'Messaufbau: Eingabe-Handler des Ruhezeit-Felds gefunden');
	/** Tippen und Verlassen: alle Feld-Handler mit demselben Wert. */
	const tippe = (wert: string) => {
		const { ereignis } = feld(wert);
		for (const h of handler) h(ereignis);
	};
	return { u, tippe };
}

describe('#3720 AC-5: AlertCooldownCard (Alarme-Reiter beim Anlegen)', () => {
	for (const wert of ['14', '0', '5']) {
		test(`wert_${wert}_wird_nicht_uebernommen`, async () => {
			const { u, tippe } = await karte(undefined);
			tippe(wert);
			assert.equal(u.cooldown_minutes, undefined, `„${wert}“ darf nicht in cooldown_minutes landen (leer = Standard)`);
		});

		test(`wert_${wert}_ueberschreibt_vorherigen_gueltigen_wert_nicht`, async () => {
			const { u, tippe } = await karte(undefined);
			tippe('30');
			tippe(wert);
			assert.notEqual(u.cooldown_minutes, Number(wert), `„${wert}“ darf nicht in cooldown_minutes landen`);
		});
	}

	// [Regressionsschutz] heute gruen.
	test('wert_15_wird_uebernommen', async () => {
		const { u, tippe } = await karte(undefined);
		tippe('15');
		assert.equal(u.cooldown_minutes, 15);
	});

	test('leer_bleibt_undefined', async () => {
		const { u, tippe } = await karte(undefined);
		tippe('');
		assert.equal(u.cooldown_minutes, undefined);
	});

	// Adversary F002: Ruecksetzung beim Verlassen des Feldes (cooldownUebernehmen). Gleiche
	// Technik wie bei StilleStunden: die echten Handler aus dem Instanz-Skript mit EINEM Feld.
	async function karteHandler(start: number | undefined) {
		const { u } = await karte(start);
		assert.equal(typeof u.cooldownEingabe, 'function', 'Messaufbau: cooldownEingabe aus dem echten Skript');
		assert.equal(typeof u.cooldownUebernehmen, 'function', 'Messaufbau: cooldownUebernehmen aus dem echten Skript');
		return u;
	}

	test('verlassen_mit_5_setzt_auf_uebernommenen_wert_30_zurueck', async () => {
		const u = await karteHandler(GESPEICHERT);
		const { feld: f, ereignis } = feld('5');
		u.cooldownEingabe(ereignis);
		u.cooldownUebernehmen(ereignis);
		assert.equal(f.value, String(GESPEICHERT), `Feld springt beim Verlassen auf ${GESPEICHERT} zurueck`);
		assert.equal(u.cooldown_minutes, GESPEICHERT, `cooldown_minutes bleibt ${GESPEICHERT}`);
	});

	test('verlassen_mit_5_bei_leerem_ausgangswert_leert_das_feld', async () => {
		const u = await karteHandler(undefined);
		const { feld: f, ereignis } = feld('5');
		u.cooldownEingabe(ereignis);
		u.cooldownUebernehmen(ereignis);
		assert.equal(f.value, '', 'Feld wird beim Verlassen wieder leer (= Standard)');
		assert.equal(u.cooldown_minutes, undefined, 'cooldown_minutes bleibt undefined');
	});
});

describe('#3720: Mindestwert einmal im Modell (zustellungModell.ts)', () => {
	test('min_ruhezeit_und_gueltigkeit', async () => {
		const m = (await import(MODELL)) as Knoten;
		assert.equal(m.MIN_RUHEZEIT_MINUTEN, 15, 'MIN_RUHEZEIT_MINUTEN = 15 exportiert');
		assert.equal(typeof m.ruhezeitGueltig, 'function', 'ruhezeitGueltig exportiert');
		for (const n of [15, 16, 120]) assert.equal(m.ruhezeitGueltig(n), true, `${n} gueltig`);
		for (const n of [14, 0, -1, 15.5, Number.NaN]) assert.equal(m.ruhezeitGueltig(n), false, `${n} ungueltig`);
	});
});
