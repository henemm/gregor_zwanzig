// TDD RED: Issue #1895 Schritt 4 — toten Code rund um alert_rules entfernen (Schnitt C)
// Spec: docs/specs/modules/feat_1895_s4_alert_rules_rueckbau.md (AC-2, AC-4)
//
// Verhaltensnachweis per echtem Import-Versuch (kein grep auf Dateiinhalt):
//  - die sechs toten Svelte-Komponenten sind nicht mehr auflösbar
//    (ERR_MODULE_NOT_FOUND, nicht etwa ein Compile-Fehler). Die Exporte aus
//    alertMetricTable.ts sind mit der ganzen Datei entfallen (#3969).
// Pfadregel #1409: alles relativ zu DIESER Datei.
//
// Ausführung:
//   cd frontend && npm test -- src/lib/components/alerts-tab/__tests__/issue_1895_s4_toter_code_entfernt.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
// __tests__ -> alerts-tab -> components -> lib -> src -> frontend
const FRONTEND = path.resolve(HERE, '../../../../..');
const AT = path.resolve(HERE, '..');
const COMPONENTS = path.resolve(AT, '..');
register(
	pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href,
	pathToFileURL(FRONTEND + '/').href
);

const GELOESCHTE_KOMPONENTEN = [
	path.join(AT, 'AlertsTab.svelte'),
	path.join(AT, 'AlertCard.svelte'),
	path.join(AT, 'AlertMetricTable.svelte'),
	path.join(AT, 'AlertMetricRow.svelte'),
	path.join(AT, 'AlertPresetSelector.svelte'),
	path.join(COMPONENTS, 'trip-detail', 'AlertsPreviewCard.svelte'),
];

for (const datei of GELOESCHTE_KOMPONENTEN) {
	test(`AC-4: ${path.relative(COMPONENTS, datei)} ist nicht mehr auflösbar`, async () => {
		await assert.rejects(
			import(pathToFileURL(datei).href),
			(err: NodeJS.ErrnoException) => err.code === 'ERR_MODULE_NOT_FOUND',
			`${path.basename(datei)} lässt sich noch importieren — toter Code nicht entfernt`
		);
	});
}

// Der Re-Export in trip-detail/index.ts:7 wird hier bewusst NICHT per Import
// geprüft: der Barrel lädt TripTabs.svelte → `$app/*`, das unter node --test
// nie auflösbar ist (Test bliebe auch nach der Umsetzung aus falschem Grund rot).
// Erzwungen wird die Bereinigung über AC-5: nach Löschung der Datei schlagen
// svelte-check und Build fehl, solange die Export-Zeile steht.
