// Trip-Anlegen (`/trips/new`): der alte Alarme-Block (AlarmeTab) ist nicht mehr verdrahtet.
//
// Spec: docs/specs/fast/feat-3962-anlegen-ohne-alarme-baustein.md (AC-1)
//
// Bis #3962 bewachte diese Datei die zwei Einbettungen des Blocks und seine Rueckrufe (#2277 S1,
// F001-F003). Was davon weiter gilt, steht am neuen Ort:
//   Kanal, Dringlichkeit, Stille Stunden, Mindestabstand im POST
//     -> trip_anlegen_zustellung_verdrahtung_3332.test.ts (Reiter Zustellung)
//   amtliche Warnungen und „Alarm ab" im POST, auch nach einer Geste in der Zustellung
//     -> f002_trip_anlegen_ampel_im_post.test.ts, fixloop3_c3_amtliche_warnungen_ein_eigentuemer.test.ts
//   Kanaele je Wettergroesse: entfallen (PO 2026-11-12, feat_2795_s3b_teil1 AC-27)
//
// Gemessen am AST des ECHTEN Editors: jede Einbettung zaehlt, auch eine hinter einer Bedingung, die der
// Server-Render (trip_new_alarme_reiter.test.ts) nicht erreicht.

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { umgebungFuer, findeKomponenten } from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import { TRIP_EDITOR, importQuelle } from '../../shared/__tests__/standardwerteEditorPruefstand.ts';

describe('#3962 AC-1: Trip-Anlege-Editor ohne alten Alarme-Block', () => {
	test('keine AlarmeTab-Einbettung (Desktop + Mobil), Reiter Zustellung je Ansicht genau einmal', async () => {
		const { ast } = await umgebungFuer(TRIP_EDITOR, { stateOverride: undefined, untrack: (fn: () => unknown) => fn() });
		assert.equal(findeKomponenten(ast, 'ZustellungTab').length, 2, 'Messaufbau: Reiter Zustellung (Desktop + Mobil)');
		assert.equal(findeKomponenten(ast, 'AlarmeTab').length, 0, 'alter Alarme-Block noch im Trip-Anlegen eingebettet');
		assert.equal(importQuelle(ast, 'AlarmeTab'), null, 'AlarmeTab noch importiert');
	});
});
