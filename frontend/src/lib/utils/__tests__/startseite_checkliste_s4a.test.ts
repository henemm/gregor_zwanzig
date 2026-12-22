// TDD RED — #3260 Schritt 4, Scheibe 1 (#3813 Checkliste, #3815 Teil 1 Orte-Text).
// Spec: docs/specs/modules/feat_3260_s4a_oberflaeche_checkliste_kuerzel.md (AC-1 bis AC-5, AC-8).
//
// Echte Funktionen (setupStepTrip, setupStepCompare, tripCtaHref) mit echten
// Trip-/Vergleich-Objekten; Labels und Texte über den echten Katalog
// (locale + trFor), kein Mock, keine Dateiinhalt-Prüfung.
//
// tripCtaHref(trip, steps) ist NEU (heute steckt die Auswahl inline in
// routes/+page.svelte, buildTripCtaHref mit `firstOpen === 0`). Sie wird
// dynamisch geladen, damit die übrigen Tests an ihrer eigenen Aussage scheitern.
//
//   cd frontend && npm test -- src/lib/utils/__tests__/startseite_checkliste_s4a.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { setupStepTrip, setupStepCompare, type SetupStep } from '../cockpitHelpers568.ts';
import { locale, trFor } from '../../i18n/index.ts';
import { de } from '../../i18n/messages/de/index.ts';
import { en } from '../../i18n/messages/en/index.ts';
import type { ComparePreset, Trip } from '../../types.ts';

afterEach(() => locale.set('de'));

const DE = de as Record<string, string>;
const EN = en as Record<string, string>;
const KAT = { de: DE, en: EN } as const;

const K = (name: string) => `bausteine.checkliste.${name}`;

/** Alt-Schritte, die es als Reiter nicht gibt (ADR-0109). */
const ALT_LABELS = {
	de: ['Route', 'Layout je Kanal', 'Reports', 'Vergleich'],
	en: ['Route', 'Layout per channel', 'Reports', 'Comparison']
} as const;

function trip(over: Record<string, unknown> = {}): Trip {
	return { id: 't1', name: 'GR20', stages: [], ...over } as unknown as Trip;
}

const ETAPPE_MIT_DATUM = { id: 's1', name: 'E1', date: '2026-12-20', waypoints: [] };
const ETAPPE_OHNE_DATUM = { id: 's1', name: 'E1', waypoints: [] };
const METRIKEN = { metrics: [{ metric_id: 'wind', enabled: true }] };
const KEIN_REPORT = { morning_enabled: false, evening_enabled: false };

function preset(over: Record<string, unknown> = {}): ComparePreset {
	return { id: 'c1', name: 'Hütten', location_ids: [], ...over } as unknown as ComparePreset;
}

function labels(lang: 'de' | 'en', steps: () => SetupStep[]): string[] {
	locale.set(lang);
	return steps().map((s) => s.label);
}

// ─── Katalog ────────────────────────────────────────────────────────────────
describe('Katalog: Schritt-Schlüssel (AC-2)', () => {
	test('bausteine.checkliste.zustellung existiert in DE und EN, versand bleibt', () => {
		assert.equal(DE[K('zustellung')], 'Zustellung', 'DE: Schlüssel zustellung fehlt');
		assert.equal(EN[K('zustellung')], 'Delivery', 'EN: Schlüssel zustellung fehlt');
		assert.ok(DE[K('versand')] && EN[K('versand')], 'versand muss bleiben (HubUebersicht)');
	});

	test('entfallene Schlüssel route/layout/reports/vergleich sind aus DE und EN entfernt', () => {
		for (const lang of ['de', 'en'] as const) {
			const rest = ['route', 'layout', 'reports', 'vergleich'].filter((n) => K(n) in KAT[lang]);
			assert.deepEqual(rest, [], `${lang}: Alt-Schlüssel noch im Katalog`);
		}
	});
});

// ─── Trip ───────────────────────────────────────────────────────────────────
describe('setupStepTrip: Etappen · Wetter · Zustellung (AC-1, AC-2, AC-3)', () => {
	for (const lang of ['de', 'en'] as const) {
		test(`${lang}: genau drei Schritte in der Reihenfolge Etappen, Wetter, Zustellung`, () => {
			const t = trip({ stages: [ETAPPE_MIT_DATUM], report_config: KEIN_REPORT });
			const ist = labels(lang, () => setupStepTrip(t));
			const soll = [K('etappen'), K('wetter'), K('zustellung')].map((k) => KAT[lang][k]);
			assert.ok(soll.every((s) => typeof s === 'string'), `${lang}: Katalogwerte fehlen: ${JSON.stringify(soll)}`);
			assert.deepEqual(ist, soll);
		});

		test(`${lang}: kein Schritt heißt Route, Layout, Reports oder Vergleich`, () => {
			const t = trip({ stages: [ETAPPE_MIT_DATUM] });
			const alt = labels(lang, () => setupStepTrip(t)).filter((l) =>
				(ALT_LABELS[lang] as readonly string[]).includes(l)
			);
			assert.deepEqual(alt, [], `${lang}: Alt-Schritte in der Trip-Checkliste`);
		});
	}

	test('AC-1: Etappe mit Datum, ohne Metriken, ohne Report → nur Etappen erledigt', () => {
		const steps = setupStepTrip(trip({ stages: [ETAPPE_MIT_DATUM], report_config: KEIN_REPORT }));
		assert.deepEqual(steps.map((s) => s.done), [true, false, false]);
	});

	test('Etappe ohne Datum → Etappen offen', () => {
		const steps = setupStepTrip(trip({ stages: [ETAPPE_OHNE_DATUM], report_config: KEIN_REPORT }));
		assert.equal(steps.length, 3);
		assert.equal(steps[0].done, false);
	});

	test('AC-3: Metriken ohne aktiven Report → Wetter erledigt, Zustellung offen', () => {
		const steps = setupStepTrip(
			trip({ stages: [ETAPPE_MIT_DATUM], display_config: METRIKEN, report_config: KEIN_REPORT })
		);
		assert.deepEqual(steps.map((s) => s.done), [true, true, false]);
	});

	test('AC-3: Abend-Report eingeschaltet → Zustellung erledigt', () => {
		const steps = setupStepTrip(
			trip({
				stages: [ETAPPE_MIT_DATUM],
				display_config: METRIKEN,
				report_config: { morning_enabled: false, evening_enabled: true }
			})
		);
		assert.deepEqual(steps.map((s) => s.done), [true, true, true]);
	});

	test('AC-3: Morgen-Report allein genügt ebenfalls', () => {
		const steps = setupStepTrip(
			trip({
				stages: [ETAPPE_MIT_DATUM],
				display_config: METRIKEN,
				report_config: { morning_enabled: true, evening_enabled: false }
			})
		);
		assert.equal(steps.length, 3);
		assert.equal(steps[2].done, true);
	});

	test('AC-3: Wetter richtet sich nur nach Metriken, nicht nach „Was steht wo“', () => {
		const ohneTabelle = setupStepTrip(
			trip({ stages: [ETAPPE_MIT_DATUM], display_config: METRIKEN, report_config: KEIN_REPORT })
		);
		const nurTabelle = setupStepTrip(
			trip({
				stages: [ETAPPE_MIT_DATUM],
				display_config: { placements: { rows: [{ metric_id: 'wind_max_kmh', places: { email: ['tabelle'] } }] } },
				report_config: KEIN_REPORT
			})
		);
		assert.equal(ohneTabelle.length, 3);
		assert.equal(ohneTabelle[1].done, true, 'Metriken ohne Tabelle: Wetter erledigt');
		assert.equal(nurTabelle[1].done, false, 'Tabelle ohne Metriken: Wetter offen');
	});
});

// ─── Orts-Vergleich ────────────────────────────────────────────────────────
describe('setupStepCompare: Orte · Wetter · Zustellung (AC-4)', () => {
	for (const lang of ['de', 'en'] as const) {
		test(`${lang}: genau drei Schritte Orte, Wetter, Zustellung, keine Alt-Schritte`, () => {
			const ist = labels(lang, () => setupStepCompare(preset({ location_ids: ['l1'] })));
			const soll = [K('orte'), K('wetter'), K('zustellung')].map((k) => KAT[lang][k]);
			assert.ok(soll.every((s) => typeof s === 'string'), `${lang}: Katalogwerte fehlen: ${JSON.stringify(soll)}`);
			assert.deepEqual(ist, soll);
			assert.deepEqual(ist.filter((l) => (ALT_LABELS[lang] as readonly string[]).includes(l)), []);
		});
	}

	test('ein Ort, Metriken, aktiver Versand → alle drei erledigt', () => {
		const steps = setupStepCompare(
			preset({
				location_ids: ['l1'],
				display_config: { active_metrics: [{ metric_id: 'wind' }] },
				report_config: { morning_enabled: true }
			})
		);
		assert.deepEqual(steps.map((s) => s.done), [true, true, true]);
	});

	test('ohne Ort → Orte offen; ohne aktiven Versand → Zustellung offen', () => {
		const steps = setupStepCompare(
			preset({
				location_ids: [],
				display_config: { active_metrics: [{ metric_id: 'wind' }] },
				report_config: { morning_enabled: false, evening_enabled: false }
			})
		);
		assert.deepEqual(steps.map((s) => s.done), [false, true, false]);
	});
});

// ─── CTA der Trip-Kachel ───────────────────────────────────────────────────
type CtaFn = (trip: Trip | null, steps: SetupStep[]) => string;

async function ladeTripCta(): Promise<CtaFn> {
	const mod = (await import('../cockpitHelpers568.ts')) as Record<string, unknown>;
	assert.equal(
		typeof mod.tripCtaHref,
		'function',
		'tripCtaHref(trip, steps) fehlt in cockpitHelpers568.ts — neue reine Funktion für die CTA der Trip-Kachel'
	);
	return mod.tripCtaHref as CtaFn;
}

describe('CTA der Trip-Kachel (AC-5)', () => {
	test('Trip ohne Etappen → /trips/new', async () => {
		const cta = await ladeTripCta();
		const t = trip({ stages: [] });
		assert.equal(cta(t, setupStepTrip(t)), '/trips/new');
	});

	test('kein Trip → /trips/new', async () => {
		const cta = await ladeTripCta();
		assert.equal(cta(null, []), '/trips/new');
	});

	test('Etappe ohne Datum → Reiter Etappen (nicht /trips/new, kein Index-0-Vergleich)', async () => {
		const cta = await ladeTripCta();
		const t = trip({ stages: [ETAPPE_OHNE_DATUM], report_config: KEIN_REPORT });
		assert.equal(cta(t, setupStepTrip(t)), '/trips/t1?tab=etappen');
	});

	test('Etappen fertig, Metriken fehlen → Reiter Wetter', async () => {
		const cta = await ladeTripCta();
		const t = trip({ stages: [ETAPPE_MIT_DATUM], report_config: KEIN_REPORT });
		assert.equal(cta(t, setupStepTrip(t)), '/trips/t1?tab=wetter');
	});

	test('nur Zustellung offen → Reiter Zustellung, Anker Versand', async () => {
		const cta = await ladeTripCta();
		const t = trip({ stages: [ETAPPE_MIT_DATUM], display_config: METRIKEN, report_config: KEIN_REPORT });
		assert.equal(cta(t, setupStepTrip(t)), '/trips/t1?tab=zustellung#versand');
	});

	test('alles erledigt → Übersicht', async () => {
		const cta = await ladeTripCta();
		const t = trip({
			stages: [ETAPPE_MIT_DATUM],
			display_config: METRIKEN,
			report_config: { morning_enabled: true, evening_enabled: false }
		});
		assert.equal(cta(t, setupStepTrip(t)), '/trips/t1?tab=uebersicht');
	});
});

// ─── Orte-Aktivierung: Entwurfstext (AC-8) ─────────────────────────────────
describe('vergleich.aktivierung.entwurf_text ohne Idealwerte (AC-8)', () => {
	for (const lang of ['de', 'en'] as const) {
		test(`${lang}: kein „Idealwerte“ / „target ranges“`, () => {
			const text = trFor(lang, 'vergleich.aktivierung.entwurf_text');
			assert.ok(text && text !== 'vergleich.aktivierung.entwurf_text', `${lang}: Text fehlt`);
			assert.doesNotMatch(text, /idealwert/i, `${lang}: ${text}`);
			assert.doesNotMatch(text, /target range/i, `${lang}: ${text}`);
		});
	}
});
