// Issue #4148 (Epic #4120, PWA-27) — Seite „Was ist neu“, Menuepunkte und Versionszeile.
// Echter SSR-Render der Seite, der Liste und (ueber +layout.svelte) von Konto-Blatt
// und Sidebar, in beiden Sprachen.
// Spec: docs/specs/modules/was_ist_neu.md (AC-3 bis AC-7, AC-11)
//
//   cd frontend && npm test -- src/routes/neuigkeiten/__tests__/neuigkeiten_seite.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { locale, navRendern, layoutDaten } from '../../__tests__/f4KontoAdminNavSsr.ts';
import { FRONTEND, ROUTES, render, ladeKomponente, ohneKommentare, sichtbar, teilbaum, links } from '../../__tests__/onboardingSsr.ts';

const { eintraege, aktuelleVersion, versionText } = await import(
	pathToFileURL(path.join(FRONTEND, 'src/lib/neuigkeiten/neuigkeiten.ts')).href
);
const Seite = await ladeKomponente(path.join(ROUTES, 'neuigkeiten', '+page.svelte'));
const Liste = await ladeKomponente(path.join(FRONTEND, 'src/lib/components/organisms/neuigkeiten/NeuigkeitenListe.svelte'));

afterEach(() => locale.set('de'));

const seite = () => ohneKommentare(render(Seite, { props: { data: {} } }).body);
const liste = (l: unknown[]) => ohneKommentare(render(Liste, { props: { eintraege: l } }).body);
const eintrag = (nummer: number, over: Record<string, unknown> = {}) => ({
	nummer,
	datum: new Date('2026-12-20'),
	satz: `Satz ${nummer}`,
	punkte: [],
	kanaele: ['app'],
	...over
});
const etiketten = (h: string) =>
	[...h.matchAll(/<li[^>]*data-testid="neuigkeit-kanal"[^>]*>([\s\S]*?)<\/li>/g)].map((m) => sichtbar(m[1]));

describe('AC-4/AC-6: Seite „Was ist neu“', () => {
	test('Titel, Einleitung und alle Eintraege des Katalogs, deutsch und englisch', () => {
		for (const [lang, titel, einleitung] of [
			['de', 'Was ist neu', 'Alles, was sich für dich geändert hat, in der App und in Mail, Telegram und SMS.'],
			['en', 'What’s new', 'Everything that has changed for you, in the app and in email, Telegram and SMS.']
		] as const) {
			locale.set(lang);
			const h = seite();
			assert.equal(sichtbar(/<h1[^>]*>([\s\S]*?)<\/h1>/.exec(h)![1]), titel);
			const s = sichtbar(h);
			assert.ok(s.includes(einleitung), s);
			for (const e of eintraege(lang)) {
				const karte = sichtbar(teilbaum(h, `neuigkeit-${e.nummer}`) ?? '');
				assert.ok(karte.includes(versionText(e, lang)), karte);
				assert.ok(karte.includes(e.satz), karte);
				for (const p of e.punkte) assert.ok(karte.includes(p), karte);
			}
		}
	});
	test('Reihenfolge der Kopfzeilen wie uebergeben (neueste zuerst)', () => {
		const h = liste([eintrag(3), eintrag(2), eintrag(1)]);
		assert.deepEqual([...sichtbar(h).matchAll(/Die Version „(\d+)“ · 20\.12\.2026/g)].map((m) => m[1]), ['3', '2', '1']);
	});
	test('ohne Punkte steht keine leere Aufzaehlung', () => {
		assert.ok(!liste([eintrag(1)]).includes('neuigkeit-punkte'));
		assert.ok(liste([eintrag(1, { punkte: ['P'] })]).includes('neuigkeit-punkte'));
	});
});

describe('AC-5: Kanal-Etiketten (Variante B)', () => {
	test('nur betroffene Kanaele, mehrere moeglich, je Sprache aus dem Katalog', () => {
		const l = [eintrag(1, { kanaele: ['mail', 'sms'] })];
		assert.deepEqual(etiketten(liste(l)), ['MAIL', 'SMS']);
		locale.set('en');
		assert.deepEqual(etiketten(liste(l)), ['EMAIL', 'SMS']);
	});
});

test('AC-11: Sonderzeichen erscheinen woertlich, ohne HTML-Auswertung', () => {
	const h = liste([eintrag(1, { satz: '<b>x</b>', punkte: ['<i>y</i>'] })]);
	assert.doesNotMatch(h, /<b>|<i>/);
	assert.ok(h.includes('&lt;b>x&lt;/b>') || h.includes('&lt;b&gt;x&lt;/b&gt;'), h);
});

describe('AC-3/AC-7: Menuepunkt und Versionszeile', () => {
	for (const [lang, titel] of [['de', 'Was ist neu'], ['en', 'What’s new']] as const) {
		const version = () => versionText(aktuelleVersion(), lang);
		test(`Konto-Blatt (${lang}): Punkt vor dem Datenexport, echte Version statt V0.20`, () => {
			const blatt = teilbaum(navRendern(layoutDaten(lang)), 'konto-sheet')!;
			const hrefs = links(blatt).map((l) => l.href);
			const i = hrefs.indexOf('/neuigkeiten');
			assert.ok(i >= 0, hrefs.join(' '));
			assert.equal(hrefs[i + 1], '/account#datenexport');
			assert.equal(links(blatt)[i].text, titel);
			assert.ok(sichtbar(blatt).includes(version()), sichtbar(blatt));
			assert.doesNotMatch(sichtbar(blatt), /V0\.20/);
		});
		test(`Benutzermenue am Rechner (${lang}): Punkt vor Abmelden, Version zuletzt`, () => {
			const g = globalThis as Record<string, unknown>;
			g.__gzSidebarMenueOffen = true;
			try {
				const sb = teilbaum(navRendern(layoutDaten(lang)), 'desktop-sidebar')!;
				const punkt = links(sb).find((l) => l.href === '/neuigkeiten');
				assert.equal(punkt?.text, titel);
				const s = sichtbar(sb);
				const abmelden = lang === 'de' ? 'Abmelden' : 'Sign out';
				assert.ok(s.indexOf(titel) < s.indexOf(abmelden), s);
				// #4151: unter der Version steht nur noch der Knopf „Nach neuer Version suchen“.
				const suchen = lang === 'de' ? 'Nach neuer Version suchen' : 'Check for a new version';
				assert.ok(s.endsWith(`${version()} ${suchen}`), s);
			} finally {
				g.__gzSidebarMenueOffen = false;
			}
		});
	}
});
