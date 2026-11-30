// Issue #3342: Orte "Vergleich mit gestern" — Speicherung und Texte (Spec docs/specs/modules/feat_3342_orte_vortag_vergleich.md).
//
//   AC-13: Hinweistext ohne Trip-Wörter, DE und EN (Datenprüfung am Katalog).
//   AC-14: Orte speichern `display_config.show_yesterday_comparison` per Teilfeld (Read-Modify-Write);
//          email_format und telegram_style im selben Objekt bleiben unberührt.
//
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/orte_vortag_3342.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { felderNutzlast, felderAusAntwort, type Felder } from '../wasStehtWoSpeicherung.ts';

const basis: Felder = {
	show_stage_stats: true,
	show_yesterday_comparison: false,
	show_night_block: true,
	show_compact_summary: true,
	show_stability: true,
	email_format: 'compact',
	telegram_style: 'kurzform',
	hourly_enabled: true
};

describe('#3342 Orte: show_yesterday_comparison in display_config (AC-14)', () => {
	test('aus -> an: nur dieses Teilfeld in display_config', () => {
		assert.deepEqual(felderNutzlast('vergleich', { ...basis, show_yesterday_comparison: true }, basis), {
			display_config: { show_yesterday_comparison: true }
		});
	});
	test('zugleich mit email_format: beide im selben display_config, telegram_style fehlt (unverändert)', () => {
		const rumpf = felderNutzlast('vergleich', { ...basis, show_yesterday_comparison: true, email_format: 'full' }, basis);
		assert.deepEqual(rumpf, { display_config: { email_format: 'full', show_yesterday_comparison: true } });
	});
	test('unverändert: kein Schlüssel', () => {
		assert.deepEqual(felderNutzlast('vergleich', basis, basis), {});
	});
	test('Orte schreiben den Schalter nie nach report_config', () => {
		const rumpf = felderNutzlast('vergleich', { ...basis, show_yesterday_comparison: true }, basis) as Record<string, unknown>;
		assert.equal('report_config' in rumpf, false);
	});
	test('Trip bleibt: show_yesterday_comparison in report_config', () => {
		const alt = { ...basis, show_yesterday_comparison: true };
		assert.deepEqual(felderNutzlast('route', { ...alt, show_yesterday_comparison: false }, alt), {
			report_config: { show_yesterday_comparison: false }
		});
	});
	test('Startwert Orte: nur die Antwort entscheidet, `false` bleibt aus', () => {
		assert.equal(felderAusAntwort({ blocks: { hourly: true, show_yesterday_comparison: false } } as never).show_yesterday_comparison, false);
		assert.equal(felderAusAntwort({ blocks: { hourly: true, show_yesterday_comparison: true } } as never).show_yesterday_comparison, true);
	});
});

describe('#3342 Katalog: Hinweis für Orte ohne Trip-Wörter, DE und EN (AC-13)', () => {
	const HERE = path.dirname(fileURLToPath(import.meta.url));
	const katalog = (sprache: string): Record<string, string> =>
		JSON.parse(readFileSync(path.resolve(HERE, '../../../../i18n/messages', sprache, 'wetter.json'), 'utf8'));
	const VERBOTEN = /\b(Trips?|Etappen?|Routen?|stages?|routes?|Briefing)\b/i;
	for (const sprache of ['de', 'en']) {
		test(`${sprache}: Hinweis vorhanden und neutral`, () => {
			const text = katalog(sprache)['wetter.wsw.bloecke.vortag_hinweis_vergleich'];
			assert.ok(text && text.length > 10);
			assert.doesNotMatch(text, VERBOTEN);
			assert.match(text, sprache === 'de' ? /Telegram/ : /Telegram/);
		});
	}
});
