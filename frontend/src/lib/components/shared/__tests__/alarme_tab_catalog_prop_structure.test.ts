// TDD RED — Feature #1435 Etappe E1a-2, Strukturnachweise (AC-5, AC-7, AC-8).
// Spec: docs/specs/modules/feat_1435_e1a2_alarme_reiter_register.md
//
// Warum AST statt DOM: dieses Repo hat kein vitest/jsdom (package.json
// "test": node --test). Statt eines verbotenen Dateiinhalt-Greps parst dieser
// Test die Komponenten mit dem ECHTEN Svelte-5-Compiler und inspiziert den
// AST. Vorbild: shared/__tests__/weather_metrics_tab_compare_catalog_fetch.test.ts
//
// Alle Pfade werden relativ zu DIESER Datei aufgeloest (Pfadregel #1409) —
// ein fester Hauptrepo-Pfad wuerde aus dem Worktree die unveraenderte
// Hauptrepo-Kopie pruefen und falsches Gruen melden.
//
// Ausfuehrung:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test \
//     src/lib/components/shared/__tests__/alarme_tab_catalog_prop_structure.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parse } from 'svelte/compiler';

const here = dirname(fileURLToPath(import.meta.url));
const ALARME_TAB = join(here, '..', 'AlarmeTab.svelte');
const OLD_MAPPING = join(here, '..', 'alarme-tab', 'compareMetricMapping.ts');
// #3962: keine Seite bettet den Baustein mehr ein (Hub seit #2795 1b, Anlege-Seiten seit #3962). Die
// Mount-Zusicherungen (Katalog durchgereicht, erst nach dem Laden gemountet, Trip ohne Katalog) haben kein
// Objekt mehr; dass kein Mount zurueckkehrt, bewacht compare_alarme_wertprops.test.ts (AC-6 „Praemisse").
// Die Tests am Baustein selbst bleiben, bis er geloescht wird.

function parseFile(path: string): any {
	return parse(readFileSync(path, 'utf-8'), { modern: true });
}

/** Alle Identifier-Namen eines AST-Subtrees. */
function identifiers(subtree: unknown): Set<string> {
	const found = new Set<string>();
	function visit(node: unknown): void {
		if (node === null || typeof node !== 'object') return;
		if (Array.isArray(node)) {
			node.forEach(visit);
			return;
		}
		const n = node as Record<string, any>;
		if (n.type === 'Identifier' && typeof n.name === 'string') found.add(n.name);
		for (const key of Object.keys(n)) {
			if (key === 'parent') continue;
			visit(n[key]);
		}
	}
	visit(subtree);
	return found;
}

/** Der `$derived(...)`-Initialisierer einer benannten Instanz-Variable. */
function derivedInit(ast: any, name: string): any {
	const decl = (ast.instance?.content?.body ?? [])
		.filter((n: any) => n.type === 'VariableDeclaration')
		.flatMap((n: any) => n.declarations)
		.find((d: any) => d.id?.type === 'Identifier' && d.id.name === name);
	assert.ok(decl, `Keine Variable \`${name}\` im Instance-Script gefunden.`);
	assert.equal(decl.init?.type, 'CallExpression');
	assert.equal(decl.init.callee?.name, '$derived');
	return decl.init.arguments[0];
}

/** Namen der tatsaechlich destrukturierten `$props()`-Felder. */
function propNames(ast: any): string[] {
	const decl = (ast.instance?.content?.body ?? [])
		.filter((n: any) => n.type === 'VariableDeclaration')
		.flatMap((n: any) => n.declarations)
		.find((d: any) => d.id?.type === 'ObjectPattern');
	assert.ok(decl, 'Kein `let { ... } = $props()` gefunden.');
	return decl.id.properties.map((p: any) => p.key?.name).filter(Boolean);
}

describe('#1435 E1a-2 AC-8: die handgepflegte Zuordnungs-Liste ist weg', () => {
	test('`alarme-tab/compareMetricMapping.ts` existiert nicht mehr', () => {
		assert.equal(
			existsSync(OLD_MAPPING),
			false,
			`Die alte Frontend-Liste liegt noch unter ${OLD_MAPPING} — solange sie da ist, ` +
				'kann die Zuordnung Wetter-Groesse → Alarm-Zeile weiter am Register vorbei ' +
				'gepflegt werden (Ratsche gegen Nachwachsen, #1435 AC-8).'
		);
	});

	test('`AlarmeTab.svelte` importiert nichts mehr aus dieser Datei', () => {
		const ast = parseFile(ALARME_TAB);
		const sources: string[] = (ast.instance?.content?.body ?? [])
			.filter((n: any) => n.type === 'ImportDeclaration')
			.map((n: any) => String(n.source.value));
		const treffer = sources.filter((s) => s.includes('compareMetricMapping'));
		assert.deepEqual(
			treffer,
			[],
			`AlarmeTab.svelte importiert weiterhin aus der geloeschten Liste: ${treffer.join(', ')}`
		);
	});
});

describe('#1435 E1a-2 AC-5: der Katalog kommt als Prop herein, nicht als Modul-Getter', () => {
	test('AlarmeTab nimmt eine `catalog`-Prop entgegen', () => {
		const props = propNames(parseFile(ALARME_TAB));
		assert.ok(
			props.includes('catalog'),
			'AlarmeTab.svelte destrukturiert keine `catalog`-Prop — ohne Uebergabewert ' +
				`bliebe nur der nicht-reaktive Modul-Getter (AC-5). Ist: ${props.join(', ')}`
		);
	});

	test('Der Vergleichs-Zweig rechnet mit der Prop, nicht mit dem Modul-Getter', () => {
		const cond = derivedInit(parseFile(ALARME_TAB), 'effectiveActiveMetrics');
		assert.equal(cond.type, 'ConditionalExpression');
		const namen = identifiers(cond.consequent);

		assert.ok(
			namen.has('deriveActiveAlertMetricsFromCatalog'),
			'Der Vergleichs-Zweig ruft die register-gestuetzte Ableitung nicht auf (AC-1/AC-5).'
		);
		assert.ok(
			namen.has('catalog'),
			'Der Vergleichs-Zweig liest den Katalog nicht aus der Prop `catalog` (AC-5).'
		);
		assert.equal(
			namen.has('registeredCompareMetricCatalog'),
			false,
			'Der Vergleichs-Zweig schlaegt den Katalog ueber den Modul-Getter nach — der ist ' +
				'nicht reaktiv, ein spaeteres Laden wuerde die Tabelle nicht aktualisieren ' +
				'(AC-5, Fehlerklasse #1320).'
		);
		assert.equal(
			namen.has('deriveActiveAlertMetrics'),
			false,
			'Der Vergleichs-Zweig nutzt weiterhin die alte Ableitung aus der geloeschten Liste.'
		);
	});
});

describe('#1435 E1a-2 AC-7: der Trips-Zweig bleibt unberuehrt', () => {
	test('`context="route"` liest ausschliesslich die `activeMetrics`-Prop', () => {
		const cond = derivedInit(parseFile(ALARME_TAB), 'effectiveActiveMetrics');
		const namen = identifiers(cond.alternate);

		assert.ok(
			namen.has('activeMetrics'),
			'Der Trips-Zweig liest nicht mehr die `activeMetrics`-Prop (AC-7).'
		);
		for (const verboten of [
			'catalog',
			'deriveActiveAlertMetricsFromCatalog',
			'registeredCompareMetricCatalog',
			'wiz'
		]) {
			assert.equal(
				namen.has(verboten),
				false,
				`Der Trips-Zweig zieht \`${verboten}\` heran — fuer Trips darf sich inhaltlich ` +
					'nichts aendern (AC-7, geteilter Baustein, Anti-Pattern #1170).'
			);
		}
	});
});
