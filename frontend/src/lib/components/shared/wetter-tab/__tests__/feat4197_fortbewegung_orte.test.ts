// Issue #4197: Fortbewegung am Ortsvergleich — Speicherweg (echter Controller, echte Hub-Schlange,
// Go-Merge-Pruefserver). Kein Mock.
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/feat4197_fortbewegung_orte.test.ts
import { test, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { api } from '../../../../api.ts';
import { clearEtagRegistry } from '../../../../etagRegistry.ts';
import { createPutQueue } from '../../../compare/compareHubPersistenz.ts';
import { createController } from '../../__tests__/versandVergleichPruefstand.ts';
import { createGoMergeServer, vollerVergleich, type GoMergeServer } from '../../__tests__/goMergeServerPruefstand.ts';
import { fortbewegungMelden } from '../wetterTabSpeicherung.ts';

const ID = 'cp-4197';
const PFAD = `/api/compare/presets/${ID}`;
let server: GoMergeServer;

beforeEach(async () => {
	clearEtagRegistry();
	server = createGoMergeServer({ [ID]: vollerVergleich(ID) });
	server.install();
	await api.get(PFAD);
});
afterEach(() => server.restore());

test('Wahl sendet NUR fortbewegung und reicht die Antwort an die Seite', async () => {
	const ctl = createController(ID);
	const queue = createPutQueue();
	const uebernommen: Array<{ fortbewegung?: string }> = [];
	fortbewegungMelden(
		{
			client: api,
			stand: () => assert.fail('der Wetter-Stand wird nicht gelesen'),
			vorlagen: () => assert.fail('keine Vorlage noetig'),
			abo: () => ({ id: ID }) as never,
			saveController: ctl,
			enqueueHubWrite: (fn) => queue.enqueue(fn),
			uebernehmen: (a) => uebernommen.push(a as { fortbewegung?: string })
		},
		'rad'
	);
	await ctl.flush();
	const puts = server.mitschnitt.filter((e) => e.method === 'PUT');
	assert.equal(puts.length, 1);
	assert.deepEqual(puts[0].anfrage, { fortbewegung: 'rad' });
	assert.equal(uebernommen[0]?.fortbewegung, 'rad');
});
