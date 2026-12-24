// TDD RED — Issue #3086: Luftdruck ist Vorbote UND reine Anzeige (keine Ampel). Der Erklärsatz darf nicht
// „Nur im Briefing gefärbt“ sagen. Spec: docs/specs/modules/fix_3086_luftdruck_erklaersatz.md (AC-1 bis AC-6).
//
// Sichtbare Texte per Server-Render der echten MetrikZeile (svelte/server); Eigenschaften aus der echten
// Python-Antwort von /api/metrics (wetterTabDaten.live), DE und EN über den Sprach-Store.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --experimental-test-module-mocks --test src/lib/components/shared/wetter-tab/__tests__/fix3086_luftdruck_erklaersatz.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { ampelModell, FRONTEND, live, type Json } from './wetterTabDaten.ts';

register(pathToFileURL(join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);
const { render } = await import('svelte/server');
const { locale } = await import(pathToFileURL(join(FRONTEND, 'src/lib/i18n/index.ts')).href);
const MetrikZeile = (await import(pathToFileURL(join(FRONTEND, 'src/lib/components/organisms/wetter-tab/MetrikZeile.svelte')).href)).default;

afterEach(() => locale.set('de'));

const MSG = (sprache: 'de' | 'en'): Record<string, string> =>
	JSON.parse(readFileSync(join(FRONTEND, `src/lib/i18n/messages/${sprache}/wetter.json`), 'utf-8'));

const DE_LUFTDRUCK = 'Vorbote ohne Ampel: nur zur Anzeige, kein Alarm. Roh oder Einfach stellst du unten unter „Was steht wo“ ein.';
const EN_LUFTDRUCK = 'Precursor without a traffic light: display only, no alert. You set raw or simple below under ‘What goes where’.';

async function eigenschaften(): Promise<Json> {
	const m = await ampelModell();
	return m.eigenschaftenAusKatalog(live().metrics);
}
const noop = () => {};
const text = (h: string) =>
	h.replace(/<!--[\s\S]*?-->/g, '').replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();
function zeile(id: string, eig: Json, sprache: 'de' | 'en'): string {
	locale.set(sprache);
	return render(MetrikZeile, {
		props: {
			id, context: 'route', name: id, eig: eig[id], eintrag: { enabled: true, alarm_ab: 'never', lower: {}, upper: {} }, thunder: undefined,
			offen: false, abweichend: false, vorlageLabel: 'Standard', fehler: [],
			onEntfernen: noop, onAlarmAb: noop, onGrenzen: noop, onWert: noop, onGewitter: noop
		}
	}).body;
}
function erklaer(h: string, id: string): string {
	const m = h.match(new RegExp(`data-testid="wetter-erklaersatz-${id}"[^>]*>([\\s\\S]*?)</span>`));
	assert.ok(m, `Erklärsatz ${id} fehlt`);
	return text(m![1]);
}

describe('AC-1/AC-2: Luftdruck (Vorbote ohne Ampel) hat einen eigenen Erklärsatz', () => {
	test('Echte Katalogdaten: Luftdruck ist Vorbote und reine Anzeige', async () => {
		const eig = await eigenschaften();
		assert.equal(eig.pressure.is_precursor, true);
		assert.equal(eig.pressure.display_only, true);
	});
	test('AC-1 Deutsch', async () => {
		const satz = erklaer(zeile('pressure', await eigenschaften(), 'de'), 'pressure');
		assert.equal(satz, DE_LUFTDRUCK);
		assert.ok(!satz.includes('gefärbt'), satz);
	});
	test('AC-2 Englisch', async () => {
		assert.equal(erklaer(zeile('pressure', await eigenschaften(), 'en'), 'pressure'), EN_LUFTDRUCK);
	});
});

describe('AC-3: Vorboten mit Ampel behalten den Vorbote-Satz', () => {
	for (const id of ['wind_chill', 'cloud_total', 'dewpoint']) {
		test(id, async () => {
			const eig = await eigenschaften();
			assert.equal(erklaer(zeile(id, eig, 'de'), id), 'Nur im Briefing gefärbt. Vorboten lösen keinen Alarm aus.');
			assert.equal(erklaer(zeile(id, eig, 'en'), id), 'Only coloured in the briefing. Precursors do not trigger alerts.');
		});
	}
});

describe('AC-4: reine Anzeige ohne Vorbote behält den Anzeige-Satz', () => {
	test('wind_direction', async () => {
		const eig = await eigenschaften();
		assert.equal(eig.wind_direction.is_precursor ?? false, false);
		assert.equal(eig.wind_direction.display_only, true);
		assert.ok(erklaer(zeile('wind_direction', eig, 'de'), 'wind_direction').startsWith('Nur Anzeige: keine Ampel und kein Alarm.'));
	});
});

describe('AC-5: Untertitel und rechte Beschriftung bleiben', () => {
	test('Luftdruck DE und EN', async () => {
		const eig = await eigenschaften();
		const de = text(zeile('pressure', eig, 'de'));
		assert.ok(de.includes('Vorbote, kein Alarm') && de.includes('kein Alarm (Vorbote)'), de);
		const en = text(zeile('pressure', eig, 'en'));
		assert.ok(en.includes('precursor, no alert') && en.includes('no alert (precursor)'), en);
	});
});

describe('AC-6: Katalogschlüssel in beiden Sprachen, gleiche Platzhaltermenge', () => {
	test('wetter.erklaer.vorbote_anzeige', () => {
		const de = MSG('de')['wetter.erklaer.vorbote_anzeige'];
		const en = MSG('en')['wetter.erklaer.vorbote_anzeige'];
		assert.equal(de, DE_LUFTDRUCK);
		assert.equal(en, EN_LUFTDRUCK);
		const platz = (s: string) => (s.match(/\{[a-z_]+\}/g) ?? []).sort().join(',');
		assert.equal(platz(de), platz(en));
	});
});

describe('Adversary: Weiche des Erklärsatzes (reine Funktion)', () => {
	test('Alarmfähige Metrik bekommt nie den Vorbote-Anzeige-Satz (auch bei widersprüchlichen Flags)', async () => {
		const m = await ampelModell();
		const e = { enabled: true, alarm_ab: 'never', lower: {}, upper: {} };
		assert.equal(m.erklaersatz('x', e, { alertable: true, is_precursor: true, display_only: true }).art, 'anzeige');
		assert.equal(m.erklaersatz('x', e, { alertable: false, is_precursor: true, display_only: true }).art, 'vorbote_anzeige');
		assert.equal(m.erklaersatz('x', e, { alertable: false, is_precursor: true, display_only: false }).art, 'vorbote');
		assert.equal(m.erklaersatz('x', e, { alertable: false, is_precursor: false, display_only: true }).art, 'anzeige');
	});
});
