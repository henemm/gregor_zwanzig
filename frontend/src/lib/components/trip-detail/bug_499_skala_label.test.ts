// TDD RED — Bug #499: Label "Skala" → "Einfach" in allen UI-Stellen.
// SPEC: docs/specs/modules/bug_499_skala_label.md (AC-1 bis AC-4)
//
// Diese Tests scheitern solange "Skala" noch in den Quelldateien steht.
//
// Ausführung:
//   cd frontend && node --experimental-strip-types --test \
//     src/lib/components/trip-detail/bug_499_skala_label.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// #2654 (i18n F5): Wortlaut steht im Katalog — die Ratsche liest den Quelltext mit eingesetzten de-Werten.
import { quelleMitKatalog } from '../../i18n/__tests__/quelleMitKatalog.ts';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));

// Issue #1311 (C1, Fix-Loop 1): SavePresetDialog.svelte nach
// shared/weather-metrics-tab/ verschoben (Teilung Trip+Vergleich).
const SAVE_PRESET_DLG    = join(here, '..', 'shared', 'weather-metrics-tab', 'SavePresetDialog.svelte');

// --- AC-1 / AC-4: ActiveMetricRow und TablePreview sind mit #3020 R2 gelöscht (keine Prüflinge mehr).

// --- AC-2 (#629): Prüfling war der Wetter-Dialog der Orte-Liste; mit #3815 gelöscht (keine Prüflinge mehr).
// Der Roh/Einfach-Umschalter der Wetter-Reiter von Trip und Vergleich wird dort geprüft.

// --- AC-3: Preset-Zusammenfassung SavePresetDialog ---

// #2794 S3a Teil-PR 3 (AC-42): der Dialog speichert die Ampel und zeigt keine Spalten-/Darstellungs-
// Zusammenfassung mehr ("… als Einfach" ist mit ihr entfallen). Zusicherung uebertragen: auch mit
// aufgeloesten Katalogtexten taucht der alte Begriff "Skala" im Dialog nirgends auf.
test('AC-3: SavePresetDialog zeigt "Skala" auch in den Katalogtexten nicht', () => {
	const src = quelleMitKatalog(readFileSync(SAVE_PRESET_DLG, 'utf-8'));
	assert.ok(
		!/Skala/.test(src),
		'AC-3: SavePresetDialog (inkl. Katalogtexte) darf "Skala" nicht enthalten'
	);
});

test('AC-3: SavePresetDialog enthält kein "als Skala" mehr', () => {
	const src = readFileSync(SAVE_PRESET_DLG, 'utf-8');
	assert.ok(
		!src.includes('als Skala'),
		'AC-3 RED: SavePresetDialog darf "als Skala" nicht mehr enthalten'
	);
});
