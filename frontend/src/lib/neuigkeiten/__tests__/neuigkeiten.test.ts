// Issue #4148 (Epic #4120, PWA-27) — reine Logik „Was ist neu“ und Regeln des Katalogs.
// Spec: docs/specs/modules/was_ist_neu.md (AC-6 bis AC-10, AC-28)
//
//   cd frontend && npm test -- src/lib/neuigkeiten/__tests__/neuigkeiten.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { de } from '../../i18n/messages/de/index.ts';
import { en } from '../../i18n/messages/en/index.ts';
import {
	aktuelleVersion,
	eintraege,
	erstbesuchMerken,
	gesehenMerken,
	gesehenVersion,
	leseEintraege,
	seit,
	versionText,
	zusammenfassung
} from '../neuigkeiten.ts';

/** Erfundener Katalog mit den Nummern 1..n, absichtlich ungeordnet und mit fremden Schluesseln. */
function katalog(n: number): Record<string, string> {
	const k: Record<string, string> = { 'neuigkeiten.titel': 'Was ist neu', 'nav.konto': 'Konto' };
	for (const i of [...Array(n).keys()].map((x) => x + 1).sort((a, b) => (a % 3) - (b % 3))) {
		k[`neuigkeiten.${i}.satz`] = `Satz ${i}`;
		k[`neuigkeiten.${i}.datum`] = `2026-12-${String(i).padStart(2, '0')}`;
		k[`neuigkeiten.${i}.kanaele`] = 'APP';
	}
	return k;
}

function speicher(start: Record<string, string> = {}): Storage {
	const m = new Map(Object.entries(start));
	return {
		getItem: (k: string) => m.get(k) ?? null,
		setItem: (k: string, v: string) => void m.set(k, v)
	} as unknown as Storage;
}

describe('Eintraege lesen', () => {
	test('neueste zuerst, nach Zahl sortiert (12 vor 9), fremde Schluessel zaehlen nicht', () => {
		assert.deepEqual(leseEintraege(katalog(12)).map((e) => e.nummer), [12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1]);
	});
	test('Punkte in Reihenfolge, mehrere Kanaele, ohne Punkte leere Liste', () => {
		const k = {
			...katalog(2),
			'neuigkeiten.2.punkt.10': 'zehn',
			'neuigkeiten.2.punkt.2': 'zwei',
			'neuigkeiten.2.punkt.1': 'eins',
			'neuigkeiten.2.kanaele': 'MAIL, SMS'
		};
		const [zwei, eins] = leseEintraege(k);
		assert.deepEqual(zwei.punkte, ['eins', 'zwei', 'zehn']);
		assert.deepEqual(zwei.kanaele, ['mail', 'sms']);
		assert.deepEqual(eins.punkte, []);
	});
});

describe('AC-7: Versionsnummer = hoechste Eintragsnummer', () => {
	test('auch wenn der Eintrag nicht zuletzt im Katalog steht', () => {
		assert.equal(aktuelleVersion(leseEintraege(katalog(12)))?.nummer, 12);
	});
	test('leerer Katalog hat keine Version', () => {
		assert.equal(aktuelleVersion([]), null);
	});
	test('Text nennt „die Version“ mit Nummer in Anfuehrungszeichen und Datum', () => {
		const v = leseEintraege(katalog(12))[0];
		assert.equal(versionText(v, 'de'), 'Die Version „12“ · 12.12.2026');
		assert.equal(versionText(v, 'en'), 'The version “12” · 12 Dec 2026');
	});
});

describe('AC-8: seit() und Zusammenfassung', () => {
	const alle = leseEintraege(katalog(5));
	test('seit(2, 5) liefert 5, 4, 3', () => {
		assert.deepEqual(seit(2, 5, alle).map((e) => e.nummer), [5, 4, 3]);
	});
	test('Eintraege ueber der aktuellen Version zaehlen nicht', () => {
		assert.deepEqual(seit(2, 4, alle).map((e) => e.nummer), [4, 3]);
	});
	test('Merker = aktuell, Merker neuer oder kein Merker: nichts neu', () => {
		for (const gesehen of [5, 9, null]) assert.deepEqual(seit(gesehen, 5, alle), [], String(gesehen));
	});
	test('mehrere: Anzahl; genau einer: sein Satz; keiner: Standardsatz', () => {
		assert.equal(zusammenfassung(seit(2, 5, alle), 'de'), '3 Neuerungen seit deinem letzten Besuch.');
		assert.equal(zusammenfassung(seit(2, 5, alle), 'en'), '3 new things since your last visit.');
		assert.equal(zusammenfassung(seit(4, 5, alle), 'de'), 'Satz 5');
		assert.equal(zusammenfassung([], 'de'), 'Kleine Verbesserungen und Fehlerbehebungen.');
		assert.equal(zusammenfassung([], 'en'), 'Small improvements and bug fixes.');
	});
});

describe('AC-9/AC-10: Merker im Geraet', () => {
	test('ohne Merker: null; Erstbesuch setzt still die aktuelle Version', () => {
		const s = speicher();
		assert.equal(gesehenVersion(s), null);
		erstbesuchMerken(s);
		assert.equal(gesehenVersion(s), aktuelleVersion()!.nummer);
	});
	test('Erstbesuch ueberschreibt einen vorhandenen aelteren Merker nicht', () => {
		const s = speicher();
		gesehenMerken(s, 0);
		erstbesuchMerken(s);
		assert.equal(gesehenVersion(s), 0);
	});
	test('gelesen setzt auf die aktuelle Version', () => {
		const s = speicher();
		gesehenMerken(s, 0);
		gesehenMerken(s);
		assert.equal(gesehenVersion(s), aktuelleVersion()!.nummer);
	});
	test('unbrauchbarer Merker zaehlt als keiner', () => {
		const s = speicher();
		gesehenMerken(s, 0);
		for (const v of ['', 'abc', '-1', '1.5']) {
			const kaputt = { getItem: () => v } as unknown as Storage;
			assert.equal(gesehenVersion(kaputt), null, v);
		}
	});
	test('gesperrter Speicher (privater Modus) wirft nicht', () => {
		const zu = {
			getItem: () => { throw new Error('gesperrt'); },
			setItem: () => { throw new Error('gesperrt'); }
		} as unknown as Storage;
		assert.equal(gesehenVersion(zu), null);
		assert.doesNotThrow(() => gesehenMerken(zu));
		assert.doesNotThrow(() => erstbesuchMerken(zu));
	});
	test('gesperrter Zugriff auf localStorage selbst (Website-Daten blockiert) wirft nicht', () => {
		const vorher = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
		let zugriffe = 0;
		Object.defineProperty(globalThis, 'localStorage', {
			configurable: true,
			get() {
				zugriffe++;
				throw new Error('SecurityError');
			}
		});
		try {
			assert.equal(gesehenVersion(), null);
			assert.doesNotThrow(() => gesehenMerken());
			assert.doesNotThrow(() => erstbesuchMerken());
			assert.ok(zugriffe >= 3, 'Messaufbau: der gesperrte Speicher wurde nicht angefasst');
		} finally {
			if (vorher) Object.defineProperty(globalThis, 'localStorage', vorher);
			else delete (globalThis as { localStorage?: Storage }).localStorage;
		}
	});
	test('ohne Angabe wird der Speicher des Browsers benutzt', () => {
		const vorher = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
		Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: speicher() });
		try {
			erstbesuchMerken();
			assert.equal(gesehenVersion(), aktuelleVersion()!.nummer);
		} finally {
			if (vorher) Object.defineProperty(globalThis, 'localStorage', vorher);
			else delete (globalThis as { localStorage?: Storage }).localStorage;
		}
	});
});

describe('AC-6: Regeln des echten Katalogs', () => {
	for (const [lang, karte] of [['de', de], ['en', en]] as const) {
		const k = karte as Record<string, string>;
		test(`${lang}: Nummern lueckenlos ab 1, Datum gueltig und nie rueckwaerts, bekannte Kanaele`, () => {
			const liste = eintraege(lang);
			assert.ok(liste.length >= 1, 'kein Eintrag');
			assert.deepEqual(liste.map((e) => e.nummer), liste.map((_, i) => liste.length - i));
			for (const e of liste) {
				assert.match(k[`neuigkeiten.${e.nummer}.datum`] ?? '', /^\d{4}-\d{2}-\d{2}$/, `${e.nummer}: Datum`);
				assert.ok(!Number.isNaN(e.datum.getTime()), `${e.nummer}: Datum`);
				assert.ok(e.kanaele.length > 0, `${e.nummer}: kein Kanal`);
				for (const c of e.kanaele) assert.ok(`neuigkeiten.kanal.${c}` in k, `${e.nummer}: Kanal ${c} ohne Etikett`);
			}
			for (let i = 1; i < liste.length; i++) assert.ok(liste[i - 1].datum >= liste[i].datum, 'Datum laeuft rueckwaerts');
		});
		test(`${lang}: Eintragstexte einzeilig, ohne Platzhalter und ohne HTML`, () => {
			for (const [key, wert] of Object.entries(k)) {
				if (/^neuigkeiten\.\d+\.(satz|punkt\.\d+)$/.test(key)) assert.doesNotMatch(wert, /[\n{}<>]/, key);
			}
		});
	}
	test('jede Sprache liest ihren eigenen Katalog (Wortlaut von Eintrag 1)', () => {
		const satz = (l: 'de' | 'en') => eintraege(l).find((e) => e.nummer === 1)?.satz;
		assert.equal(satz('en'), 'New in the account menu: “What’s new”.');
		assert.notEqual(satz('de'), satz('en'));
	});
	test('de und en: gleiche Daten und Kanaele je Eintrag', () => {
		const kern = (l: 'de' | 'en') => eintraege(l).map((e) => [e.nummer, e.datum.toISOString(), e.kanaele, e.punkte.length]);
		assert.deepEqual(kern('de'), kern('en'));
	});
	test('AC-28: jeder Text mit Versionsnummer nennt „die Version“ und setzt die Nummer in Anfuehrungszeichen', () => {
		let geprueft = 0;
		for (const [karte, muster] of [[de, /die version „\{version\}“/i], [en, /the version “\{version\}”/i]] as const) {
			for (const [key, wert] of Object.entries(karte as Record<string, string>)) {
				if (!key.startsWith('neuigkeiten.') || !wert.includes('{version}')) continue;
				geprueft++;
				assert.match(wert, muster, key);
			}
		}
		assert.ok(geprueft >= 2, 'Messaufbau: kein Text mit Versionsnummer gefunden');
	});
});
