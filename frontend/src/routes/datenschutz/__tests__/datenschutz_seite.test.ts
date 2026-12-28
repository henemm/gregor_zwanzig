// TDD RED — Issue #4133 (Teil von #4125, PWA-Standard PWA-20): eigene
// Datenschutzseite /datenschutz in der App, zweisprachig.
// Spec: docs/specs/fast/datenschutzseite-app-4133.md (AC-1, AC-2, AC-3, AC-6, AC-7)
//
// ECHTER SSR-Render von routes/datenschutz/+page.svelte (Pruefstand
// onboardingSsr.ts, wie hilfe_zweisprachig.test.ts) unter `locale.set('de')`
// bzw. `'en'` in DERSELBEN Serverrunde. Gemessen wird das gerenderte HTML,
// nicht die Katalogdatei: ob ein Text beim Nutzer ankommt, entscheidet die Seite.
//
// Vertrag der Seite (aus Spec + Vorschau Entwurf A):
//   * „← Zurueck"-Link nach `/` vor dem Titel, Titel <h1>, Einleitung mit Stand,
//   * sieben Karten `<section data-testid="datenschutz-<id>">` mit je einem <h2>,
//     in der Reihenfolge konto, planungen, wetterdaten, zustellung, cookies,
//     weitergabe, rechte; deutsche Titel wortgleich aus der PO-Vorschau,
//   * alle sichtbaren Texte aus der Bereichsdatei datenschutz.json (Schluessel
//     `datenschutz.*`, de und en mit gleichen Schluesseln); wiederverwenden darf
//     die Seite nur `nav.konto` und `bausteine.footer.impressum`.
//
// AC-7-Ratsche: der Abschnitt „Weitergabe" wird gegen das Host-Inventar des
// Codes gelesen (src/app/egress_guard.py::INVENTORY und dessen Go-Zwilling
// internal/egress/inventory.go). Kommt ein neuer Host ins Inventar, wird dieser
// Test rot, bis der Dienst im Abschnitt steht oder hier begruendet ausgenommen ist.
//
// RED HEUTE: routes/datenschutz/+page.svelte und datenschutz.json existieren nicht.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/routes/datenschutz/__tests__/datenschutz_seite.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { FRONTEND, ROUTES, render, ladeKomponente, ohneKommentare, sichtbar, teilbaum, links } from '../../__tests__/onboardingSsr.ts';

const REPO = path.resolve(FRONTEND, '..');
const { locale, trFor } = await import(pathToFileURL(path.join(FRONTEND, 'src/lib/i18n/index.ts')).href);
const DE_KARTE = (await import(pathToFileURL(path.join(FRONTEND, 'src/lib/i18n/messages/de/index.ts')).href)).de as Record<string, string>;
const EN_KARTE = (await import(pathToFileURL(path.join(FRONTEND, 'src/lib/i18n/messages/en/index.ts')).href)).en as Record<string, string>;
const SEITE_DATEI = path.join(ROUTES, 'datenschutz', '+page.svelte');
const Seite = await ladeKomponente(SEITE_DATEI);

const IMPRESSUM = 'https://www.henemm.com/footer-information/imprint/';

afterEach(() => locale.set('de'));

/** Abschnitte in Soll-Reihenfolge mit dem deutschen Titel aus der PO-Vorschau (Entwurf A). */
const ABSCHNITTE = [
	['konto', 'Dein Konto'],
	['planungen', 'Deine Planungen'],
	['wetterdaten', 'Wetterdaten'],
	['zustellung', 'Zustellung'],
	['cookies', 'Cookies und Gerätespeicher'],
	['weitergabe', 'Weitergabe'],
	['rechte', 'Deine Rechte']
] as const;

function seite(lang: 'de' | 'en'): string {
	assert.ok(Seite, `Seite fehlt: ${path.relative(FRONTEND, SEITE_DATEI)}`);
	// erst die andere Sprache rendern: Sprachwechsel ohne Neuladen muss greifen
	locale.set(lang === 'de' ? 'en' : 'de');
	render(Seite, { props: { data: {} } });
	locale.set(lang);
	return ohneKommentare(render(Seite, { props: { data: {} } }).body);
}

function abschnitt(html: string, id: string): string {
	const b = teilbaum(html, `datenschutz-${id}`);
	assert.ok(b, `Abschnitt data-testid="datenschutz-${id}" fehlt`);
	return b;
}

function h2(html: string): string {
	return sichtbar(html.match(/<h2\b[^>]*>([\s\S]*?)<\/h2>/)?.[1] ?? '');
}

/** Bestehende Schluessel, die die Seite wiederverwenden darf (Menuename „Konto", Linktext „Impressum"). */
const WIEDERVERWENDBAR = ['nav.konto', 'bausteine.footer.impressum'];

/**
 * Werte aller `datenschutz.*`-Schluessel einer Sprache (plus WIEDERVERWENDBAR),
 * an Platzhaltern `{x}` in Bruchstuecke zerlegt, laengste zuerst.
 */
function katalogWerte(karte: Record<string, string>): string[] {
	return Object.entries(karte)
		.filter(([k]) => k.startsWith('datenschutz.') || WIEDERVERWENDBAR.includes(k))
		.flatMap(([, v]) => v.split(/\{[a-z0-9_]+\}/))
		.filter((s) => s.trim().length > 0)
		.sort((a, b) => b.length - a.length);
}

/** Sichtbarer Text nach Abzug aller Katalogwerte; uebrig bleiben nur hart kodierte Woerter. */
function restWoerter(html: string, werte: string[]): string[] {
	let rest = sichtbar(html);
	for (const w of werte) rest = rest.split(w).join(' ');
	return rest.match(/[A-Za-zÄÖÜäöüß]{2,}/g) ?? [];
}

describe('AC-1: Titel und sieben Abschnitte (Deutsch)', () => {
	test('<h1> ist „Datenschutz"', () => {
		const h1 = seite('de').match(/<h1\b[^>]*>([\s\S]*?)<\/h1>/)?.[1];
		assert.equal(sichtbar(h1 ?? ''), 'Datenschutz');
	});
	test('sieben Karten in der Soll-Reihenfolge mit den Titeln der PO-Vorschau', () => {
		const h = seite('de');
		const pos = ABSCHNITTE.map(([id]) => h.indexOf(`data-testid="datenschutz-${id}"`));
		for (const [i, [id]] of ABSCHNITTE.entries()) assert.ok(pos[i] >= 0, `Abschnitt ${id} fehlt`);
		assert.deepEqual([...pos].sort((a, b) => a - b), pos, 'Reihenfolge der Abschnitte weicht ab');
		assert.deepEqual(
			ABSCHNITTE.map(([id]) => h2(abschnitt(h, id))),
			ABSCHNITTE.map(([, titel]) => titel)
		);
	});
	test('jeder Abschnitt hat unter dem Titel einen Text', () => {
		const h = seite('de');
		for (const [id, titel] of ABSCHNITTE) {
			const text = sichtbar(abschnitt(h, id)).replace(titel, '').trim();
			assert.ok(text.length >= 20, `Abschnitt ${id}: kein Text unter dem Titel`);
		}
	});
	test('Einleitung zwischen Titel und erstem Abschnitt nennt den Stand', () => {
		const h = seite('de');
		const ein = h.slice(h.indexOf('</h1>'), h.indexOf('data-testid="datenschutz-konto"'));
		assert.match(sichtbar(ein), /Stand\s+\d{1,2}\.\d{1,2}\.\d{4}/, sichtbar(ein));
	});
	test('Inhalte laut Spec: nur Koordinaten, vier Kanaele, kein Tracking', () => {
		const h = seite('de');
		assert.match(sichtbar(abschnitt(h, 'wetterdaten')), /Koordinaten/);
		const z = sichtbar(abschnitt(h, 'zustellung'));
		for (const k of ['E-Mail', 'Telegram', 'SMS', 'Premium-SMS']) assert.ok(z.includes(k), `Zustellung nennt ${k} nicht`);
		assert.match(sichtbar(abschnitt(h, 'cookies')), /kein Tracking/i);
	});
});

describe('AC-3: „← Zurück" nach / vor dem Titel', () => {
	for (const lang of ['de', 'en'] as const) {
		test(`${lang}: erster Link zeigt auf / und beginnt mit ←, steht vor <h1>`, () => {
			const h = seite(lang);
			const erster = links(h)[0];
			assert.ok(erster, 'kein Link auf der Seite');
			assert.equal(erster.href, '/');
			assert.match(erster.text, /^←\s*\S/);
			if (lang === 'de') assert.equal(erster.text.replace(/\s+/g, ' '), '← Zurück');
			assert.ok(h.indexOf('href="/"') < h.indexOf('<h1'), 'Zurueck-Link steht nicht vor dem Titel');
		});
	}
});

describe('AC-2: Englisch und Deutsch aus dem Katalog datenschutz.json', () => {
	test('Bereichsdatei datenschutz.json existiert in de und en mit denselben Schluesseln, alle unter datenschutz.*', () => {
		const lies = (lang: string) => {
			const datei = path.join(FRONTEND, 'src/lib/i18n/messages', lang, 'datenschutz.json');
			assert.ok(existsSync(datei), `messages/${lang}/datenschutz.json fehlt`);
			// doc-compliance-test: Katalogdatei wird als DATEN gelesen (Schluesselmenge)
			return JSON.parse(readFileSync(datei, 'utf-8')) as Record<string, string>;
		};
		const de = lies('de');
		const en = lies('en');
		assert.deepEqual(Object.keys(en).sort(), Object.keys(de).sort());
		assert.ok(Object.keys(de).length >= 15, 'Messaufbau: zu wenige datenschutz.*-Schluessel');
		assert.deepEqual(Object.keys(de).filter((k) => !k.startsWith('datenschutz.')), []);
		for (const k of Object.keys(de)) assert.equal(DE_KARTE[k], de[k], `${k} nicht in messages/de/index.ts vereinigt`);
		for (const k of Object.keys(en)) assert.equal(EN_KARTE[k], en[k], `${k} nicht in messages/en/index.ts vereinigt`);
	});
	test('Deutsch: kein hart kodiertes Wort — alles stammt aus datenschutz.*', () => {
		const werte = katalogWerte(DE_KARTE);
		assert.ok(werte.length >= 15, 'Messaufbau: zu wenige deutsche datenschutz.*-Werte');
		assert.deepEqual(restWoerter(seite('de'), werte), []);
	});
	test('Englisch: kein hart kodiertes Wort — alles stammt aus datenschutz.*', () => {
		const werte = katalogWerte(EN_KARTE);
		assert.ok(werte.length >= 15, 'Messaufbau: zu wenige englische datenschutz.*-Werte');
		assert.deepEqual(restWoerter(seite('en'), werte), []);
	});
	test('Englisch: Titel und alle sieben Abschnittstitel englisch, keine deutschen Woerter', () => {
		const h = seite('en');
		const titel = sichtbar(h.match(/<h1\b[^>]*>([\s\S]*?)<\/h1>/)?.[1] ?? '');
		assert.ok(titel !== '' && titel !== 'Datenschutz', `englischer Titel fehlt: „${titel}"`);
		const titelEn = ABSCHNITTE.map(([id]) => h2(abschnitt(h, id)));
		for (const [i, [id, de]] of ABSCHNITTE.entries()) {
			assert.ok(titelEn[i] !== '' && titelEn[i] !== de, `Abschnitt ${id}: Titel nicht englisch („${titelEn[i]}")`);
		}
		// Eigennamen der Dienste duerfen deutsch/franzoesisch bleiben
		const ohneEigennamen = sichtbar(h)
			.replace(/Deutsche[nrs]? Wetterdienst(es)?/g, ' ')
			.replace(/GeoSphere Austria|Météo-France|risque-prevention-incendie\.fr/g, ' ');
		assert.doesNotMatch(
			ohneEigennamen,
			/[äöüÄÖÜß]|\b(Dein|Deine|Konto|Planungen|Wetterdaten|Zustellung|Gerätespeicher|Weitergabe|Rechte|Zurück|löschen|Stand|und|oder|nur|nicht|für|deine?n?)\b/
		);
	});
	test('Englisch und Deutsch unterscheiden sich in jedem Abschnittstext', () => {
		const de = seite('de');
		const en = seite('en');
		for (const [id] of ABSCHNITTE) {
			assert.notEqual(sichtbar(abschnitt(en, id)), sichtbar(abschnitt(de, id)), `Abschnitt ${id} ist in beiden Sprachen gleich`);
		}
	});
});

describe('AC-6: Abschnitt „Rechte"', () => {
	test('de: Konto unter „Konto" loeschen; Auskunft, Berichtigung, Datenkopie ueber das Impressum', () => {
		const r = abschnitt(seite('de'), 'rechte');
		const t = sichtbar(r);
		assert.ok(t.includes(`„${trFor('de', 'nav.konto')}“`), `nennt den Menuepunkt „Konto" nicht: ${t}`);
		assert.match(t, /lösch/);
		for (const w of ['Auskunft', 'Berichtigung', 'Datenkopie']) assert.ok(t.includes(w), `nennt ${w} nicht`);
		assert.ok(links(r).some((l) => l.href === IMPRESSUM), `kein Link auf das Impressum (${IMPRESSUM})`);
	});
	test('en: Konto unter „Account" loeschen; Link auf das Impressum', () => {
		const r = abschnitt(seite('en'), 'rechte');
		const t = sichtbar(r);
		assert.ok(t.includes(trFor('en', 'nav.konto')), `nennt den Menuepunkt „${trFor('en', 'nav.konto')}" nicht: ${t}`);
		assert.match(t, /delet/i);
		assert.ok(links(r).some((l) => l.href === IMPRESSUM), `kein Link auf das Impressum (${IMPRESSUM})`);
	});
});

// ─── AC-7: Weitergabe gegen das Host-Inventar ────────────────────────────────

// doc-compliance-test: liest die Hostliste des Codes als DATEN (Zeilenform
// `"host": Kind`, dieselbe Form parst tests/test_egress_inventory_drift.py).
function inventarHosts(): { py: string[]; go: string[] } {
	const py = readFileSync(path.join(REPO, 'src/app/egress_guard.py'), 'utf-8');
	const go = readFileSync(path.join(REPO, 'internal/egress/inventory.go'), 'utf-8');
	const block = py.slice(py.indexOf('INVENTORY'), py.indexOf('}', py.indexOf('INVENTORY')));
	return {
		py: [...block.matchAll(/^\s*"([^"]+)":\s*IsolationKind\./gm)].map((m) => m[1]),
		go: [...go.matchAll(/^\s*"([^"]+)":\s*(?:TestAccess|Blocked),/gm)].map((m) => m[1])
	};
}

type Dienst = { name: string; marker: RegExp; hosts: string[] };

/** AC-7: die sieben Dienste, die der Abschnitt namentlich nennen MUSS. */
const PFLICHT: Dienst[] = [
	{ name: 'Resend', marker: /Resend/, hosts: [] },
	{ name: 'Telegram', marker: /Telegram/, hosts: ['api.telegram.org'] },
	{ name: 'seven.io', marker: /seven\.io/, hosts: ['gateway.seven.io'] },
	{ name: 'Open-Meteo', marker: /Open-Meteo/, hosts: ['api.open-meteo.com', 'air-quality-api.open-meteo.com', 'ensemble-api.open-meteo.com'] },
	{ name: 'GeoSphere Austria', marker: /GeoSphere Austria/, hosts: ['dataset.api.hub.geosphere.at', 'warnungen.zamg.at'] },
	{ name: 'Deutscher Wetterdienst', marker: /Deutsche[nrs]? Wetterdienst/, hosts: ['opendata.dwd.de', 'api.brightsky.dev'] },
	{ name: 'Météo-France', marker: /Météo-France/, hosts: ['public-api.meteofrance.fr'] }
];

/** Weitere Empfaenger laut Spec („Empfaenger im Abschnitt Weitergabe"). */
const WEITERE: Dienst[] = [
	{ name: 'MeteoAlarm', marker: /MeteoAlarm/, hosts: ['feeds.meteoalarm.org'] },
	{ name: 'Lawinenlagebericht avalanche.report', marker: /avalanche\.report/, hosts: ['static.avalanche.report', 'avalanche.report'] },
	{ name: 'SLF', marker: /\bSLF\b/, hosts: ['aws.slf.ch'] },
	{ name: 'Waldbrandwarnung Frankreich', marker: /risque-prevention-incendie\.fr/, hosts: ['www.risque-prevention-incendie.fr'] },
	{ name: 'Nominatim/OpenStreetMap', marker: /OpenStreetMap/, hosts: ['nominatim.openstreetmap.org'] },
	{ name: 'Open-Elevation', marker: /Open-Elevation/, hosts: ['api.open-elevation.com'] },
	{ name: 'Komoot', marker: /Komoot/, hosts: ['www.komoot.com'] },
	{
		name: 'Google',
		marker: /Google/,
		hosts: ['maps.app.goo.gl', 'goo.gl', 'www.google.com', 'maps.google.com', 'www.googleapis.com', 'oauth2.googleapis.com', 'accounts.google.com']
	}
];

/** Bewusst NICHT genannt, weil keine Nutzerdaten fliessen (Spec: „Nicht genannt …"). */
const AUSGENOMMEN: Record<string, { grund: string; marker: RegExp }> = {
	'uptime.betterstack.com': { grund: 'Betriebsueberwachung (Heartbeat), keine Nutzerdaten', marker: /BetterStack|Better Stack/i },
	'mail.henemm.com': { grund: 'Stalwart-Testpostfach (nur Test/Staging), Prod sendet ueber Resend', marker: /henemm\.com.*Postfach|Stalwart/i },
	'claude.ai': { grund: 'Go holt nur das Client-Dokument des Claude-Konnektors, keine Nutzerdaten', marker: /claude\.ai/i }
};

const ALLE = [...PFLICHT, ...WEITERE];

describe('AC-7: Abschnitt „Weitergabe" nennt die Empfaenger des Codes', () => {
	for (const lang of ['de', 'en'] as const) {
		for (const d of PFLICHT) {
			test(`${lang}: nennt ${d.name} namentlich, und der Dienst steht im Code`, () => {
				const t = sichtbar(abschnitt(seite(lang), 'weitergabe'));
				assert.match(t, d.marker, `${d.name} fehlt im Abschnitt Weitergabe (${lang})`);
				const { py, go } = inventarHosts();
				if (d.hosts.length === 0) {
					// Resend ist der Prod-Versanddienst (src/app/config.py, Default-Deny #1122);
					// im Inventar steht er nicht, weil der Waechter in Prod ein No-Op ist.
					// doc-compliance-test: Konfigurationsquelle als DATEN gelesen
					assert.match(readFileSync(path.join(REPO, 'src/app/config.py'), 'utf-8'), /resend/i);
				}
				for (const h of d.hosts) {
					assert.ok(py.includes(h), `${h} (${d.name}) fehlt im Python-Inventar — Dienst wird nicht mehr genutzt?`);
					assert.ok(go.includes(h), `${h} (${d.name}) fehlt im Go-Inventar`);
				}
			});
		}
	}
});

describe('AC-7 Ratsche: jeder Host im Inventar ist im Abschnitt genannt oder begruendet ausgenommen', () => {
	for (const lang of ['de', 'en'] as const) {
		test(`${lang}: jeder Inventar-Host (Python und Go) ist einem genannten Dienst zugeordnet`, () => {
			const { py, go } = inventarHosts();
			assert.ok(py.length >= 25 && go.length >= 25, `Messaufbau: Inventar nicht gelesen (py ${py.length}, go ${go.length})`);
			const t = sichtbar(abschnitt(seite(lang), 'weitergabe'));
			const befunde: string[] = [];
			for (const host of new Set([...py, ...go])) {
				if (host in AUSGENOMMEN) continue;
				const d = ALLE.find((x) => x.hosts.includes(host));
				if (!d) befunde.push(`${host}: neuer Host — im Abschnitt Weitergabe nennen (und hier zuordnen) oder begruendet ausnehmen`);
				else if (!d.marker.test(t)) befunde.push(`${host}: Dienst ${d.name} fehlt im Abschnitt Weitergabe`);
			}
			assert.deepEqual(befunde, []);
		});
		test(`${lang}: kein ungenutzter Dienst im Abschnitt, Ausgenommene nicht genannt`, () => {
			const { py, go } = inventarHosts();
			const t = sichtbar(abschnitt(seite(lang), 'weitergabe'));
			for (const d of WEITERE) {
				assert.ok(d.hosts.some((h) => py.includes(h) || go.includes(h)), `${d.name}: kein Host mehr im Inventar — aus dem Abschnitt streichen`);
			}
			for (const [host, { grund, marker }] of Object.entries(AUSGENOMMEN)) {
				assert.doesNotMatch(t, marker, `${host} ist ausgenommen (${grund}), steht aber im Abschnitt`);
			}
		});
	}
});
