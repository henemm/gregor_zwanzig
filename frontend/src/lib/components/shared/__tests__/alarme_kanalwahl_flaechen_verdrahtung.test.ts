// #1895 S3b1/S3b2, nach #3969: der Block „Kanäle je Wettergröße“ und der alte AlarmeTab sind
// gelöscht. Zugesichert bleibt: die Anlege-Speicherwege erfinden keine Kanalwahl je Wettergröße,
// die Anlege-Nutzlast des Ortsvergleichs sendet nur den Diff, und baueDiff behandelt einen
// Eintrag ohne Kanal nicht als „erbt“. Ohne DOM über den svelteInstanzPruefstand.
// Spec alert_metric_channels.md AC-42/47.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { baueDiff } from '../alarme-tab/alertMetricChannels.ts';
import { buildNewComparePresetPayload, compareFeldsatzStandard } from '../../compare/compareEditorSave.ts';
import { umgebungFuer, type Knoten } from './svelteInstanzPruefstand.ts';
import { vergleichsKatalogFetch, wetterLadeAntwort } from '../wetter-tab/__tests__/wetterTabDaten.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const TRIPNEW = join(HIER, '..', '..', 'trip-new', 'TripNewEditor.svelte');
const ANLEGE = join(HIER, '..', '..', 'compare-new', 'CompareNewEditor.svelte');
const TG = { email: false, telegram: true, sms: false, premium_sms: false };
const AUS = { email: false, telegram: false, sms: false, premium_sms: false };
const untrack = (fn: () => unknown) => fn();

// #3962: „Kanaele je Wettergroesse" entfaellt im Anlegen mit dem alten Alarme-Block (PO 2026-11-12,
// feat_2795_s3b_teil1 AC-27). Die frueheren Faelle AC-54/AC-55 „Block -> Editor -> Anlege-POST" haben keine
// Bedienstelle mehr; zugesichert bleibt, dass die echten Editor-Speicherwege das Feld nicht erfinden.
test('#3962 AC-5 Anlegen (Trip und Orte): der Speicherauftrag traegt keine Kanalwahl je Wettergroesse', async () => {
	const gepostet: Knoten[] = [];
	// #3976: das Orte-Anlegen laedt vor dem Speichern die Auswahl der Vorlage (echte Antworten des Python-Kerns).
	const api = {
		get: (u: string) => wetterLadeAntwort(u),
		post: async (u: string, b: Knoten) => (await wetterLadeAntwort(u, b)) ?? (gepostet.push(JSON.parse(JSON.stringify(b))), { id: 'n' })
	};
	const netzZurueck = vergleichsKatalogFetch();
	try {
		const trip = await umgebungFuer(TRIPNEW, { untrack, stateOverride: undefined, api });
		trip.u.ready = true;
		assert.strictEqual(await trip.u.buildAndSave(), 'n', `Trip nicht gespeichert: ${trip.u.saveError}`);
		const orte = await umgebungFuer(ANLEGE, { untrack, wiz: { ...compareFeldsatzStandard(), name: 'Neu', pickedIds: ['a', 'b'] }, api, goto: async () => {} });
		await (orte.u.speichereNeuenVergleich as () => Promise<void>)();
	} finally {
		netzZurueck();
	}
	assert.strictEqual(gepostet.length, 2, 'Messaufbau: je ein POST fuer Trip und Orte');
	for (const p of gepostet) assert.ok(!('alert_metric_channels' in p), `alert_metric_channels im Anlege-POST: ${JSON.stringify(p.alert_metric_channels)}`);
});

test('AC-42/AC-47 Anlegen Ortsvergleich: die Nutzlast sendet nur den Diff (kein null-Eintrag, immer vier Flags)', () => {
	const wahl = { thunder: { telegram: true }, gust: null } as never;
	const neu = buildNewComparePresetPayload({ ...compareFeldsatzStandard(), name: 'N', pickedIds: ['a', 'b'], alertMetricChannels: wahl } as never);
	assert.deepStrictEqual(neu.alert_metric_channels, { thunder: TG }, 'Vergleich');
});

test('baueDiff: ein Eintrag ohne Kanal im Bestand ist nicht „erbt" — Rückweg auf null wird gesendet', () => {
	assert.deepStrictEqual(baueDiff({ thunder: AUS }, { thunder: null }), { thunder: null });
	assert.deepStrictEqual(baueDiff({ thunder: null }, { thunder: AUS as never }), { thunder: null });
});
