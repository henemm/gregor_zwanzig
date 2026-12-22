// #3813 (AC-5, Adversary F001): das Ziel des Aufruf-Knopfs der Trip-Setup-Karte
// (+page.svelte, SetupResumeCard ctaHref) wird dort gemessen, wo es WIRKT: im
// gerenderten HTML der echten Startseite. Die reine Funktion tripCtaHref bewacht
// lib/utils/__tests__/startseite_checkliste_s4a.test.ts; hier wird bewiesen, dass
// die Seite sie fuer den Knopf auch benutzt.
//
// Mutation, die hier rot werden MUSS: ctaHref der Trip-Karte auf einen festen Wert
// (z. B. "/trips/new") statt tripCtaHref(nextPlanned, setupStepsTrip) setzen.
//
//   cd frontend && npm test -- src/routes/__tests__/startseite_trip_cta_render.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { renderStartseite, kuenftigerTrip, links } from './onboardingSsr.ts';

const KEIN_REPORT = { morning_enabled: false, evening_enabled: false };
const METRIKEN = { metrics: [{ metric_id: 'wind', enabled: true }] };

/** Hrefs aller „Setup fortsetzen"-Knöpfe (nur die Trip-Karte, keine Vergleiche im Fixture). */
function aufrufZiele(trip: Record<string, unknown>): string[] {
	const html = renderStartseite({ trips: [trip], presets: [] });
	return links(html)
		.filter((l) => /Setup fortsetzen/.test(l.text))
		.map((l) => l.href);
}

describe('AC-5: Aufruf-Knopf der Trip-Karte folgt dem ersten offenen Schritt', () => {
	test('Etappe mit Datum, ohne Metriken => Reiter Wetter', () => {
		const ziele = aufrufZiele({ ...kuenftigerTrip('trip-ssr-1'), report_config: KEIN_REPORT });
		assert.ok(ziele.length >= 1, 'kein "Setup fortsetzen"-Knopf der Trip-Karte gerendert');
		for (const z of ziele) assert.equal(z, '/trips/trip-ssr-1?tab=wetter');
	});

	test('Etappe und Metriken, kein Report => Reiter Zustellung, Anker Versand', () => {
		const ziele = aufrufZiele({
			...kuenftigerTrip('trip-ssr-2'),
			display_config: METRIKEN,
			report_config: KEIN_REPORT
		});
		assert.ok(ziele.length >= 1, 'kein "Setup fortsetzen"-Knopf der Trip-Karte gerendert');
		for (const z of ziele) assert.equal(z, '/trips/trip-ssr-2?tab=zustellung#versand');
	});

	// Ein Trip ohne Etappen hat kein Startdatum und ist damit nie „nächster geplanter Trip"
	// (nextPlannedTrip): die Seite zeigt keine Trip-Setup-Karte; der Weg zum Anlegen sind
	// die festen „Neuer Trip"-Knöpfe. Den Zweig `/trips/new` von tripCtaHref prüft der
	// Funktionstest (startseite_checkliste_s4a.test.ts).
	test('Trip ohne Etappen => keine Trip-Setup-Karte, Anlegen über /trips/new', () => {
		const html = renderStartseite({ trips: [{ id: 'trip-leer', name: 'Leer', stages: [] }], presets: [] });
		assert.deepEqual(links(html).filter((l) => /Setup fortsetzen/.test(l.text)), []);
		assert.ok(links(html).some((l) => l.href === '/trips/new'), 'Knopf zum Anlegen fehlt');
	});
});
