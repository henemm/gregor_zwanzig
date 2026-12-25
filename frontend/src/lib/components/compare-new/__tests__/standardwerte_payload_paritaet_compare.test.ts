// Onboarding S3 (Issue #2521): Gate und Speicherauftrag von „Mit Standardwerten speichern“ bei Orten.
// Spec: docs/specs/modules/onboarding_standardwerte_hilfe.md
//
// Seit #3982 (docs/specs/fast/fix-3982-anlegen-ohne-altvorbelegung.md) belegt das Anlegen keine alten
// Wertebereiche mehr vor. Hier bleibt: die Wartebedingung des Knopfs (AC-4: bei Orten unveraendert der
// Vergleichs-Katalog), der Gate-Guard des Klick-Handlers und die Rest-Saat eines Profils. Gleichheit mit dem
// Besuch des Schritts Wetter, eigene Auswahl und Kopien: orte_anlegen_vorlage_3976.test.ts.
//
// Gemessen am Klick-Handler der ECHTEN `<StandardwerteSpeichernKnopf>`-Einbettung in CompareNewEditor.svelte
// und am tatsaechlich gesendeten `POST /api/compare/presets` (Netzgrenze `globalThis.fetch`). Katalog,
// Vorlagen und Ampel-Aufloesung sind die echten Antworten des Python-Kerns (wetterTabDaten.ts).
//
//   cd frontend && npm test -- src/lib/components/compare-new/__tests__/standardwerte_payload_paritaet_compare.test.ts

import { test, describe, before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { vorlagenAuswahlVergleich, wetterLadeAntwort } from '../../shared/wetter-tab/__tests__/wetterTabDaten.ts';
import { MATCH_MEDIA, VERTRAG_FEHLT_EDITOR } from '../../shared/__tests__/compareNeuEditorPruefstand.ts';
import type { Knoten } from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import {
	COMPARE_EDITOR,
	editorUmgebung,
	mountenUndWarten,
	derivedNeu,
	knopfEinbettungen,
	knopfAttribut,
	ruhe,
	type EditorUmgebung
} from '../../shared/__tests__/standardwerteEditorPruefstand.ts';

let presetPosts: Knoten[] = [];
let originalFetch: typeof globalThis.fetch;
before(() => {
	originalFetch = globalThis.fetch;
	globalThis.fetch = (async (input: unknown, init?: { method?: string; body?: unknown }) => {
		const url = String(input);
		if (url.includes('/api/compare/presets') && (init?.method ?? 'GET').toUpperCase() === 'POST') {
			presetPosts.push(JSON.parse(String(init?.body)) as Knoten);
			return new Response(JSON.stringify({ id: 'cmp-std' }), { status: 201, headers: { 'content-type': 'application/json' } });
		}
		const antwort = await wetterLadeAntwort(url, init?.body ? JSON.parse(String(init.body)) : undefined);
		return new Response(JSON.stringify(antwort ?? []), { status: 200, headers: { 'content-type': 'application/json' } });
	}) as typeof globalThis.fetch;
});
after(() => {
	globalThis.fetch = originalFetch;
});
beforeEach(() => {
	presetPosts = [];
});

/** Anlege-Editor ohne Context, vor dem Laden des Katalogs; Name/Orte ueber stateOverride. */
async function anlegeEditor(eingaben: Knoten = {}): Promise<EditorUmgebung> {
	const e = await editorUmgebung(COMPARE_EDITOR, {
		stateOverride: { isMobileViewport: false, name: 'Std', pickedIds: ['loc0', 'loc1'], ...eingaben },
		window: MATCH_MEDIA
	});
	assert.equal(e.u.nameOk, true, VERTRAG_FEHLT_EDITOR);
	return e;
}
async function katalogLaden(e: EditorUmgebung): Promise<void> {
	await mountenUndWarten(e);
	derivedNeu(e);
	assert.ok(Array.isArray(e.u.standardwerteKatalog), 'Messaufbau: Vergleichs-Katalog nicht geladen');
}
const knoepfe = (e: EditorUmgebung): Knoten[] => {
	const alle = knopfEinbettungen(e.ast);
	assert.ok(alle.length >= 1, 'CompareNewEditor bettet <StandardwerteSpeichernKnopf> nicht ein');
	return alle;
};
const frei = (e: EditorUmgebung): boolean[] => knoepfe(e).map((k) => Boolean(knopfAttribut(k, e, 'enabled')));
async function klick(e: EditorUmgebung): Promise<void> {
	await (knopfAttribut(knoepfe(e)[0], e, 'onclick') as () => unknown)();
	await ruhe();
}

describe('AC-4 (#3982): bei Orten wartet der Knopf unveraendert auf den Vergleichs-Katalog', () => {
	test('Katalog fehlt ⇒ gesperrt, Klick speichert nichts; Katalog geladen ⇒ frei, Klick speichert einmal', async () => {
		const e = await anlegeEditor();
		assert.ok(frei(e).every((a) => !a), 'frei, bevor der Katalog geladen ist');
		await klick(e);
		assert.equal(presetPosts.length, 0, 'Klick ohne Katalog hat gespeichert');
		await katalogLaden(e);
		assert.ok(frei(e).every((a) => a), 'trotz Name, 2 Orten und geladenem Katalog gesperrt');
		await klick(e);
		assert.equal(presetPosts.length, 1, `erwartet genau ein Speichern, gesehen ${presetPosts.length}`);
	});
});

// #3198 (S4b-3): eine Rest-Saat `activityProfile` erreicht die Anlege-Kette nicht mehr.
describe('Rest-Saat activityProfile aendert die Standardwerte nicht', () => {
	test('„wandern“ ⇒ Auswahl der Vorlage „Allgemein“, keine Altwerte', async () => {
		const e = await anlegeEditor({ activityProfile: 'wandern' });
		await katalogLaden(e);
		await klick(e);
		assert.equal(presetPosts.length, 1);
		const dc = presetPosts[0].display_config as Knoten;
		assert.deepEqual(dc.active_metrics, vorlagenAuswahlVergleich('allgemein'));
		assert.deepEqual(presetPosts[0].corridors, [], 'alte Wertebereiche im Speicherauftrag');
		assert.equal('ideal_ranges' in dc, false, 'alte Idealwerte im Speicherauftrag');
		assert.equal('metric_alert_levels' in dc, false, 'alte Empfindlichkeiten im Speicherauftrag');
	});
});

// Der Katalog ist da — damit greift allein der Gate-Guard des Klick-Handlers.
describe('F002: Ortsvergleich — Klick bei gesperrtem Gate speichert nichts (#3587: kein Ort)', () => {
	test('kein Ort, Katalog geladen: Klick-Handler loest keinen POST aus', async () => {
		const e = await anlegeEditor({ pickedIds: [] });
		await katalogLaden(e);
		assert.equal(frei(e)[0], false, 'Messaufbau: Gate muss gesperrt sein');
		await klick(e);
		assert.equal(presetPosts.length, 0, 'Klick-Handler ignoriert das gesperrte Standardwerte-Gate');
	});
});
