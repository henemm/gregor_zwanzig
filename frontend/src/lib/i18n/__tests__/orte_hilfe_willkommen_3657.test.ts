// TDD RED — Issue #3657 (Rest aus #3639, ADR-0124 Nr. 10): Hilfeseite (Briefing-Abschnitt) und
// Willkommen-Karte der Startseite nennen den Bereich „Orte-Abo“ / „locations subscription“,
// nicht mehr „Ortsvergleich“ / „location comparison“.
// Spec: docs/specs/modules/feat_3657_orte_hilfe_willkommen.md (AC-1..AC-3)
//
// Echte Komponenten, serverseitig gerendert (Prüfstand routes/__tests__/onboardingSsr.ts) — kein Mock.
// Erwartete Texte sind feste Literale aus der Spec, nie aus dem Katalog gelesen.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/lib/i18n/__tests__/orte_hilfe_willkommen_3657.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { de } from '../messages/de/index.ts';
import { en } from '../messages/en/index.ts';
import { locale } from '../index.ts';
import {
	ROUTES,
	render,
	ohneKommentare,
	sichtbar,
	ladeKomponente,
	EMPTY_KACHEL_DATEI
} from '../../../routes/__tests__/onboardingSsr.ts';

afterEach(() => locale.set('de'));

type Lang = 'de' | 'en';
const KAT: Record<Lang, Record<string, string>> = { de: de as Record<string, string>, en: en as Record<string, string> };

/** Sollwortlaut aus Spec „Implementation Details“ (byte-genau). */
const SOLL: Record<string, Record<Lang, string>> = {
	'hilfe.briefing.morgens': {
		de: 'Morgens kommt ein Briefing mit dem Wetter für die Etappe des Tages bzw. für dein Orte-Abo (Standard: 07:00 Uhr).',
		en: "In the morning, a briefing arrives with the weather for the day's stage or for your locations subscription (default: 07:00)."
	},
	'hilfe.briefing.abends': {
		de: 'Abends kommt ein Briefing mit dem Wetter für die Etappe des nächsten Tages (Standard beim Trip: 18:00 Uhr). Die Zeiten stehen im Reiter Zustellung deines Trips bzw. Orte-Abos.',
		en: "In the evening, a briefing arrives with the weather for the next day's stage (trip default: 18:00). The times are set in the Delivery tab of your trip or locations subscription."
	},
	'onboarding.willkommen.text': {
		de: 'Gregor schickt dir morgens und abends ein Briefing zu deinen Trips und Orte-Abos und meldet Alarme, wenn sich das Wetter ändert. Du kannst einen Trip oder ein Orte-Abo anlegen und vorab eine Testmail an deine bestätigte Adresse senden.',
		en: 'Gregor sends you a briefing every morning and evening for your trips and locations subscriptions and reports alerts when the weather changes. You can create a trip or a locations subscription and send a test email to your verified address beforehand.'
	}
};

const ALT = /vergleich|comparison/i;
const LANGS: Lang[] = ['de', 'en'];

const Hilfe = await ladeKomponente(path.join(ROUTES, 'hilfe', '+page.svelte'));
const EmptyKachel = await ladeKomponente(EMPTY_KACHEL_DATEI);

function hilfeText(lang: Lang): string {
	locale.set(lang);
	return sichtbar(ohneKommentare(render(Hilfe as never, { props: { data: {} } as never }).body));
}
function willkommenText(lang: Lang): string {
	locale.set(lang);
	return sichtbar(ohneKommentare(render(EmptyKachel as never, { props: { willkommen: true } as never }).body));
}

describe('AC-1 Hilfeseite (echter SSR-Render)', () => {
	test('ac1_hilfe_gerendert: Briefing-Abschnitt nennt „Orte-Abo“/„locations subscription“, keinen alten Namen', () => {
		for (const lang of LANGS) {
			const t = hilfeText(lang);
			assert.ok(t.includes(SOLL['hilfe.briefing.morgens'][lang]), `${lang}: morgens fehlt im Render`);
			assert.ok(t.includes(SOLL['hilfe.briefing.abends'][lang]), `${lang}: abends fehlt im Render`);
			assert.doesNotMatch(t, /ortsvergleich|location comparison/i, `${lang}: Hilfeseite nennt den alten Namen`);
		}
	});
});

describe('AC-2 Willkommen-Karte (echter SSR-Render)', () => {
	test('ac2_willkommen_gerendert: Text nennt Orte-Abo(s)/locations subscription(s), keinen alten Namen', () => {
		for (const lang of LANGS) {
			const t = willkommenText(lang);
			assert.ok(t.includes(SOLL['onboarding.willkommen.text'][lang]), `${lang}: Willkommen-Text fehlt im Render`);
			assert.doesNotMatch(t, ALT, `${lang}: Willkommen-Karte nennt den alten Namen`);
		}
		assert.match(willkommenText('de'), /Trips und Orte-Abos/);
		assert.match(willkommenText('en'), /a locations subscription/);
	});
});

describe('AC-3 Katalog', () => {
	test('ac3_katalog_literale: drei Schlüssel byte-genau, keiner nennt „Vergleich“/„comparison“ oder „deine Orte“', () => {
		for (const [key, soll] of Object.entries(SOLL)) {
			for (const lang of LANGS) {
				assert.equal(KAT[lang][key], soll[lang], `${key} (${lang})`);
				assert.doesNotMatch(KAT[lang][key], ALT, `${key} (${lang}) nennt noch den alten Bereichsnamen`);
				assert.doesNotMatch(KAT[lang][key], /deine(n)? Orte\b|alle Orte|your locations\b(?! subscription)/, `${key} (${lang}) setzt mehrere Orte voraus`);
			}
		}
	});
});
