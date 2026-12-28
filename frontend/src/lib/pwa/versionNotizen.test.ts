// Issue #4150 (Epic #4120, S3) — Abruf- und Rueckfalllogik der Notizen der WARTENDEN Version.
// Spec: docs/specs/modules/was_ist_neu.md (AC-16 bis AC-19)
//
// Kein Mock-Theater: der Abruf laeuft gegen einen echten HTTP-Server (node:http), der die
// echte Antwortlogik `notizenFuer` ausliefert bzw. gezielt kaputt antwortet.
//
//   cd frontend && npm test -- src/lib/pwa/versionNotizen.test.ts

import { test, describe, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { leseEintraege } from '../neuigkeiten/neuigkeiten.ts';
import { holeNotizen, hinweisInhalt, notizenFuer, type Notizen } from './versionNotizen.ts';

/** Erfundener Katalog: Eintraege 1..n, Eintrag i hat i-1 Punkte. */
function katalog(n: number, sprache = 'DE'): Record<string, string> {
	const k: Record<string, string> = {
		'neuigkeiten.standardsatz': 'Standard'
	};
	for (let i = 1; i <= n; i++) {
		k[`neuigkeiten.${i}.satz`] = `${sprache}-Satz ${i}`;
		k[`neuigkeiten.${i}.datum`] = `2026-12-${String(i).padStart(2, '0')}`;
		k[`neuigkeiten.${i}.kanaele`] = 'APP, MAIL';
		for (let p = 1; p < i; p++) k[`neuigkeiten.${i}.punkt.${p}`] = `${sprache}-Punkt ${i}.${p}`;
	}
	return k;
}

describe('notizenFuer (Antwortkoerper der Route)', () => {
	test('traegt Build-Kennung, Sprache und alle Eintraege, neueste zuerst', () => {
		const n = notizenFuer(leseEintraege(katalog(3)), 'en', 'build-B');
		assert.equal(n.build, 'build-B');
		assert.equal(n.lang, 'en');
		assert.deepEqual(n.eintraege.map((e) => e.nummer), [3, 2, 1]);
		assert.equal(n.eintraege[0].datum, '2026-12-03');
		assert.deepEqual(n.eintraege[0].kanaele, ['app', 'mail']);
	});
});

describe('hinweisInhalt', () => {
	const n = (anzahl: number): Notizen => notizenFuer(leseEintraege(katalog(anzahl)), 'de', 'B');

	test('AC-16: ein neuer Eintrag -> Version, sein Satz, seine Punkte', () => {
		const i = hinweisInhalt(n(3), 2, 'de');
		assert.equal(i.version, 3);
		assert.equal(i.satz, 'DE-Satz 3');
		assert.deepEqual(i.punkte, ['DE-Punkt 3.1', 'DE-Punkt 3.2']);
	});

	test('AC-17: zwei uebersprungene Versionen -> Anzahl als Satz, Saetze als Mehr-Inhalt', () => {
		const i = hinweisInhalt(n(5), 2, 'de');
		assert.equal(i.version, 5);
		assert.equal(i.satz, '3 Neuerungen seit deinem letzten Besuch.');
		assert.deepEqual(i.punkte, ['DE-Satz 5', 'DE-Satz 4', 'DE-Satz 3']);
	});

	test('AC-19: kein neuer Eintrag -> Standardsatz, keine Versionszeile, keine Punkte', () => {
		for (const lang of ['de', 'en'] as const) {
			const i = hinweisInhalt(n(3), 3, lang);
			assert.equal(i.version, null);
			assert.equal(i.satz, lang === 'de' ? 'Kleine Verbesserungen und Fehlerbehebungen.' : 'Small improvements and bug fixes.');
			assert.deepEqual(i.punkte, []);
		}
	});

	test('AC-18: keine Notizen (null) -> Standardsatz', () => {
		const i = hinweisInhalt(null, 3, 'de');
		assert.equal(i.version, null);
		assert.equal(i.satz, 'Kleine Verbesserungen und Fehlerbehebungen.');
	});
});

describe('holeNotizen gegen einen echten Server', () => {
	let server: Server;
	let basis = '';
	let modus: 'ok' | 'kaputt' | 'fehler' | 'gleichebuild' | 'form' = 'ok';
	let letzteUrl = '';
	let letzterCache: RequestCache | undefined;

	before(async () => {
		server = createServer((req, res) => {
			letzteUrl = req.url ?? '';
			if (modus === 'fehler') {
				res.statusCode = 503;
				return res.end('x');
			}
			if (modus === 'kaputt') return res.end('<html>kein json</html>');
			if (modus === 'form') return res.end(JSON.stringify({ build: 'B', eintraege: 'nein' }));
			const build = modus === 'gleichebuild' ? 'A' : 'B';
			res.setHeader('content-type', 'application/json');
			res.end(JSON.stringify(notizenFuer(leseEintraege(katalog(4)), 'de', build)));
		});
		await new Promise<void>((ok) => server.listen(0, '127.0.0.1', ok));
		basis = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
	});
	after(() => server.close());

	const holen = ((url: string, init?: RequestInit) => {
		letzterCache = init?.cache;
		return fetch(basis + url, init);
	}) as typeof fetch;

	test('Erfolg: ruft /version-notizen mit Sprache, ohne Zwischenspeicher', async () => {
		modus = 'ok';
		const r = await holeNotizen(holen, 'en', 'A');
		assert.ok(r);
		assert.equal(r.eintraege.length, 4);
		assert.match(letzteUrl, /^\/version-notizen\?lang=en$/);
		assert.equal(letzterCache, 'no-store');
	});

	test('AC-18: Fehlerstatus, kein JSON, falsche Form, gleiche Build-Kennung wie die laufende -> null', async () => {
		for (const m of ['fehler', 'kaputt', 'form', 'gleichebuild'] as const) {
			modus = m;
			assert.equal(await holeNotizen(holen, 'de', 'A'), null, m);
		}
	});

	test('AC-18: Netz nicht erreichbar (Wurf) -> null statt Fehler', async () => {
		const r = await holeNotizen(() => Promise.reject(new TypeError('offline')), 'de', 'A');
		assert.equal(r, null);
	});
});
