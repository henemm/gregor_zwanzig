// Issue #3815 (Teil von #3260) — der Wetter-Dialog der Orte-Liste entfällt.
// Spec: docs/specs/fast/fix-3815-orte-wetterdialog.md (AC-1, AC-2, AC-3)
//
//   * AC-1: echte Orte-Seite, serverseitig gerendert (Prüfstand f3HomeListenSsr):
//     je Ort kein Knopf „Wetter“/„Weather“ (kein Wolken-Symbol), Bearbeiten und
//     Löschen sind da — auf Deutsch und auf Englisch.
//   * AC-2 (Frontend-Hälfte): das echte Instanz-Skript von LocationForm bildet beim
//     Speichern den Ort per Read-Modify-Write inkl. display_config, und das echte
//     `handleSave` der Seite schickt genau dieses Objekt per PUT. Die Server-Hälfte
//     (Ortsdatei behält display_config, zwei Nutzer) misst
//     internal/handler/location_update_display_config_3815_test.go.
//   * AC-3: Katalog de/en ohne die entfernten Schlüssel; kein Frontend-Quelltext
//     importiert den Dialog oder ruft den Schlüssel `listen.orte.wetter` auf.
//
//   cd frontend && npm test -- src/routes/locations/__tests__/orte_wetterdialog_entfernt_3815.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { seiteRendern, locale, trFor } from '../../__tests__/f3HomeListenSsr.ts';
import { umgebungFuer } from '../../../lib/components/shared/__tests__/svelteInstanzPruefstand.ts';
import { de } from '../../../lib/i18n/messages/de/index.ts';
import { en } from '../../../lib/i18n/messages/en/index.ts';

const HERE = dirname(fileURLToPath(import.meta.url));
const SRC = resolve(HERE, '../../..');
const SEITE = resolve(HERE, '../+page.svelte');
const FORM = resolve(SRC, 'lib/components/LocationForm.svelte');

afterEach(() => locale.set('de'));

const ORT = {
	id: 'ort-innsbruck',
	name: 'Innsbruck',
	lat: 47.2692,
	lon: 11.4041,
	elevation_m: 574,
	activity_profile: 'wandern',
	display_config: {
		metrics: [{ metric_id: 'temperature', enabled: true, use_friendly_format: false }],
		show_wind: true
	}
};

/** title-Attribute aller Knöpfe in der Aktionen-Zelle. */
const knopfTitel = (html: string) =>
	[...html.matchAll(/<button\b[^>]*\btitle="([^"]*)"/g)].map((m) => m[1]);

describe('AC-1: Orte-Liste ohne Wetter-Knopf, Bearbeiten und Löschen bleiben', () => {
	for (const lang of ['de', 'en'] as const) {
		test(`${lang}: je Ort nur Bearbeiten und Löschen`, () => {
			locale.set(lang);
			const html = seiteRendern('locations', { locations: [ORT] });
			assert.ok(html.includes('Innsbruck'), 'Prüfstand rendert die Zeile nicht');
			const titel = knopfTitel(html);
			assert.deepEqual(titel, [trFor(lang, 'home.kachel.bearbeiten'), trFor(lang, 'listen.aktion.loeschen')]);
			assert.ok(!titel.includes('Wetter') && !titel.includes('Weather'), `Wetter-Knopf noch da: ${titel}`);
			assert.ok(!html.includes('lucide-cloud-sun'), 'Wolken-Symbol noch in der Orte-Liste');
			assert.doesNotMatch(html, /Wetter-Anzeige|Weather display/);
		});
	}
});

describe('AC-2: Bearbeiten über die Orte-Liste behält display_config', () => {
	test('LocationForm.save() liefert den Ort mit unveränderter display_config', async () => {
		const gespeichert: Record<string, unknown>[] = [];
		const { u } = await umgebungFuer(FORM, {
			location: ORT,
			onsave: (loc: Record<string, unknown>) => gespeichert.push(loc),
			oncancel: () => {}
		});
		u.name = 'Innsbruck Nord';
		u.save();
		assert.equal(gespeichert.length, 1, `save() hat onsave nicht aufgerufen (Fehler: ${u.error})`);
		assert.equal(gespeichert[0].name, 'Innsbruck Nord');
		assert.deepEqual(gespeichert[0].display_config, ORT.display_config);
	});

	test('handleSave der Orte-Seite schickt die display_config per PUT mit', async () => {
		const puts: [string, Record<string, unknown>][] = [];
		const echt = globalThis.fetch;
		globalThis.fetch = (async () => new Response(JSON.stringify([ORT]), { status: 200 })) as typeof fetch;
		try {
			const { u } = await umgebungFuer(SEITE, {
				data: { locations: [ORT] },
				api: {
					put: async (url: string, body: Record<string, unknown>) => {
						puts.push([url, body]);
						return body;
					},
					post: async () => assert.fail('Bearbeiten darf nicht POSTen')
				}
			});
			u.openEdit(ORT);
			await u.handleSave({ ...ORT, name: 'Innsbruck Nord' });
			assert.equal(u.error, null);
			assert.equal(puts.length, 1);
			assert.equal(puts[0][0], '/api/locations/ort-innsbruck');
			assert.deepEqual(puts[0][1].display_config, ORT.display_config);
		} finally {
			globalThis.fetch = echt;
		}
	});
});

/** Alle Quelldateien unter src/ ohne Tests (Komponenten, Routen, Hilfsmodule). */
function quellDateien(dir: string): string[] {
	const out: string[] = [];
	for (const n of readdirSync(dir)) {
		const p = join(dir, n);
		if (statSync(p).isDirectory()) {
			if (n === '__tests__' || n === 'node_modules') continue;
			out.push(...quellDateien(p));
		} else if (/\.(svelte|ts|js)$/.test(n) && !/\.test\.(ts|js)$/.test(n)) out.push(p);
	}
	return out;
}

describe('AC-3: kein Dialog, kein Schlüssel', () => {
	test('Katalog de/en: entfernte Schlüssel fehlen in beiden Sprachen', () => {
		const weg = [
			'listen.orte.wetter',
			'listen.meldung.fehler_wetter_konfiguration',
			'listen.orte.metriken.frage',
			'listen.orte.metriken.template',
			'listen.orte.metriken.kein_template',
			'listen.orte.metriken.fehler_laden',
			'listen.orte.metriken.speichert'
		];
		for (const k of weg) {
			assert.ok(!(k in de), `de: ${k} noch im Katalog`);
			assert.ok(!(k in en), `en: ${k} noch im Katalog`);
		}
	});

	// doc-compliance-test: Verwendungs-Suche über den Quellbaum (AC-3 verlangt sie wörtlich).
	test('kein Quelltext importiert WeatherConfigDialog oder ruft listen.orte.wetter auf', () => {
		assert.ok(!existsSync(resolve(SRC, 'lib/components/WeatherConfigDialog.svelte')), 'Komponentendatei existiert noch');
		const treffer: string[] = [];
		for (const f of quellDateien(SRC)) {
			const q = readFileSync(f, 'utf-8');
			if (/import\s+\w+\s+from\s+['"][^'"]*WeatherConfigDialog(\.svelte)?['"]|<WeatherConfigDialog\b/.test(q))
				treffer.push(`${relative(SRC, f)}: WeatherConfigDialog`);
			if (/['"`]listen\.orte\.wetter['"`]/.test(q)) treffer.push(`${relative(SRC, f)}: listen.orte.wetter`);
		}
		assert.deepEqual(treffer, []);
	});
});
