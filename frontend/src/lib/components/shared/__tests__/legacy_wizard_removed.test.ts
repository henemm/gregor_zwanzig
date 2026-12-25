// Dead-Code-Abbau Scheibe 2 (Issue #1215 + #1201)
// Spec: docs/specs/modules/rework_1215_dead_code_scheibe2.md
//
// Beweist: alter Trip-Wizard + NewLocationWizard sind entfernt, der
// aktiv genutzte Baustein wizardHelpers lebt in shared/, und die lebenden Nachbarn
// (helpers.ts, /trips/new, PresetHeader-Eintrag für Scheibe 3) sind intakt.
// Datei-Existenz-/Inhalts-Checks folgen dem etablierten Muster der
// Struktur-Tests (vgl. issue_462.test.ts, ehem. issue_518-Cleanup-Test).
//
// TDD RED: Vor der Implementierung schlagen die removed/moved-Tests fehl.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const LIB = join(here, '..', '..', '..');            // frontend/src/lib
const COMPONENTS = join(LIB, 'components');
const E2E = join(LIB, '..', '..', 'e2e');

const read = (p: string) => readFileSync(p, 'utf-8');

// ── AC-1: Umzug nach shared/ ────────────────────────────────────────────────

test('AC-1: wizardHelpers.ts (+Test) liegt in shared/', () => {
	// ChannelToggle.svelte zog ebenfalls nach shared/ um und ist mit seinem letzten
	// Importer (AlarmeTab) entfallen (#3969).
	assert.ok(
		existsSync(join(COMPONENTS, 'shared', 'wizardHelpers.ts')),
		'shared/wizardHelpers.ts fehlt — Umzugsgut aus trip-wizard/ (AC-1)'
	);
	assert.ok(
		existsSync(join(COMPONENTS, 'shared', '__tests__', 'wizardHelpers.test.ts')),
		'shared/__tests__/wizardHelpers.test.ts fehlt — Test zieht mit um (AC-1)'
	);
});

// ── AC-2/AC-3: Löschungen ───────────────────────────────────────────────────

test('AC-2: trip-wizard/-Ordner existiert nicht mehr', () => {
	assert.ok(
		!existsSync(join(COMPONENTS, 'trip-wizard')),
		'components/trip-wizard/ existiert noch — sollte mit Scheibe 2 (#1215) gelöscht sein'
	);
});

test('AC-3: NewLocationWizard.svelte existiert nicht mehr', () => {
	assert.ok(
		!existsSync(join(COMPONENTS, 'compare', 'NewLocationWizard.svelte')),
		'compare/NewLocationWizard.svelte existiert noch (0 Importer, #588 abgelöst)'
	);
});

// ── AC-4: organisms/index.ts bereinigt, Rest intakt ─────────────────────────

test('AC-4: organisms/index.ts exportiert TripWizardShell nicht mehr, aktive Exporte bleiben', () => {
	const src = read(join(COMPONENTS, 'organisms', 'index.ts'));
	assert.ok(!src.includes('TripWizardShell'), 'TripWizardShell-Re-Export muss weg (AC-4)');
	// Issue #2277 S3 (AC-7): AlertRulesEditor ist kein aktiver Export mehr (toter
	// Strang geloescht). #3020 R2: OutputLayoutEditor ist gelöscht; Ueber-Loeschungs-Waechter sind
	// jetzt lebende Exporte, geprüft als echte export-Zeile (nicht als Kommentar).
	for (const keep of ['TripHeader', 'WetterTabInhalt']) {
		assert.match(src, new RegExp(`^export \\{ default as ${keep} \\}`, 'm'), `organisms/index.ts: aktiver Export ${keep} fehlt — Über-Löschung!`);
	}
});

// ── Issue #2277 S3 (AC-6/AC-7): toter AlertRulesEditor-Strang ist entfernt ───
// Spec: docs/specs/modules/feat_2277_s3_reiter_angleichung_rueckbau.md
// Ersetzt fix_2277_s1_alarme_tab_route.md AC-7 („AlertRulesEditor.svelte bleibt").

const TOTER_STRANG = [
	join('edit', 'TripEditView.svelte'),
	join('alert-rules-editor', 'AlertRulesEditor.svelte'),
	join('alert-rules-editor', 'AlertRuleRow.svelte'),
	join('alert-rules-editor', 'alertChannels.ts'),
	// AC-6: DELTA_ONLY_METRICS war nach alerts-tab/alertMetricTable.ts umgezogen —
	// ein blosser Re-Export aus der alten Datei erfuellte „dort definiert" NICHT.
	// Seit #1895 S4 ist die Konstante ganz entfernt (kein produktiver Nutzer).
	join('alert-rules-editor', 'alertRuleDefaults.ts'),
];

test('AC-7 (#2277 S3): TripEditView, AlertRulesEditor, AlertRuleRow, alertChannels, alertRuleDefaults existieren nicht mehr', () => {
	const uebrig = TOTER_STRANG.filter((f) => existsSync(join(COMPONENTS, f)));
	assert.deepEqual(uebrig, [], `AC-7 FAIL: toter Strang noch vorhanden: ${uebrig.join(', ')}`);
});

test('AC-7 (#2277 S3): organisms/index.ts exportiert AlertRulesEditor nicht mehr', () => {
	const src = read(join(COMPONENTS, 'organisms', 'index.ts'));
	assert.ok(
		!/export\s*\{[^}]*\bAlertRulesEditor\b/.test(src),
		'AC-7 FAIL: Barrel-Export von AlertRulesEditor steht noch in organisms/index.ts.'
	);
});

/** Alle .ts/.svelte/.js-Dateien unterhalb von `dir` (ohne node_modules). */
function quelldateien(dir: string): string[] {
	const out: string[] = [];
	for (const e of readdirSync(dir, { withFileTypes: true })) {
		if (e.name === 'node_modules' || e.name.startsWith('.')) continue;
		const p = join(dir, e.name);
		if (e.isDirectory()) out.push(...quelldateien(p));
		else if (/\.(ts|svelte|js|mjs)$/.test(e.name)) out.push(p);
	}
	return out;
}

test('AC-7 (#2277 S3): kein Quell- oder Testcode unter src/ und e2e/ importiert den toten Strang', () => {
	const SRC = join(LIB, '..');
	// Import-/Re-Export-Anweisungen, die auf eine der geloeschten Dateien zeigen.
	const ziel = /(?:import|export)[^;'"]*?from\s*['"][^'"]*(?:TripEditView|AlertRulesEditor|AlertRuleRow|alertChannels|alertRuleDefaults)(?:\.svelte|\.ts)?['"]|import\(\s*['"][^'"]*(?:TripEditView|AlertRulesEditor|AlertRuleRow|alertChannels|alertRuleDefaults)/;
	const treffer: string[] = [];
	for (const f of [...quelldateien(SRC), ...quelldateien(E2E)]) {
		if (f === fileURLToPath(import.meta.url)) continue;
		if (ziel.test(read(f))) treffer.push(f.slice(SRC.length - 3));
	}
	assert.deepEqual(treffer, [], `AC-7 FAIL: Importeure des toten Strangs gefunden:\n${treffer.join('\n')}`);
});

// ── AC-5: stale Wizard-E2E-Specs weg, helpers.ts bleibt ─────────────────────

const DEAD_SPECS = [
	'trip-wizard-shell.spec.ts',
	'trip-wizard-step1.spec.ts',
	'trip-wizard-step2.spec.ts',
	'trip-wizard-step3.spec.ts',
	'trip-wizard-step3-wetter.spec.ts',
	'trip-wizard-step4.spec.ts',
	'trip-wizard-step5-reports.spec.ts',
	'trip-wizard-templates.spec.ts',
	'trip-wizard-multi-gpx.spec.ts',
	'bug-271-wizard-mobile-stepper.spec.ts',
];

test('AC-5: die 10 Specs des toten Wizards sind gelöscht', () => {
	const leftover = DEAD_SPECS.filter((f) => existsSync(join(E2E, f)));
	assert.deepEqual(leftover, [], `Stale Wizard-E2E-Specs noch vorhanden: ${leftover.join(', ')}`);
});

test('AC-5: e2e/helpers.ts bleibt bestehen (Nutzer: trip-edit u.a., #1201-Rest)', () => {
	assert.ok(existsSync(join(E2E, 'helpers.ts')), 'e2e/helpers.ts fehlt — Über-Löschung!');
});

// ── AC-6/AC-8: Testdatei-Anpassungen ────────────────────────────────────────

test('AC-6: issue_518_suggested_cleanup.test.ts (testet nur toten Wizard) ist gelöscht', () => {
	assert.ok(
		!existsSync(join(LIB, 'issue_518_suggested_cleanup.test.ts')),
		'issue_518_suggested_cleanup.test.ts existiert noch — liest gelöschte Wizard-Dateien'
	);
});

test('AC-7: bug_499_skala_label.test.ts referenziert trip-wizard nicht mehr', () => {
	const p = join(COMPONENTS, 'trip-detail', 'bug_499_skala_label.test.ts');
	assert.ok(existsSync(p), 'bug_499_skala_label.test.ts darf nicht komplett gelöscht werden');
	assert.ok(!read(p).includes('trip-wizard'), 'bug_499-Test liest noch trip-wizard/Step3Weather (AC-7)');
});

test('AC-8: issue_462.test.ts ohne NewLocationWizard- und PresetHeader-Eintrag (Scheibe 3 entfernt)', () => {
	const src = read(join(COMPONENTS, 'compare', 'issue_462.test.ts'));
	assert.ok(!src.includes('NewLocationWizard'), 'MIGRATED_FILES enthält noch NewLocationWizard (AC-8)');
	assert.ok(!src.includes('PresetHeader'), 'PresetHeader-Eintrag wurde mit Scheibe 3 entfernt (#1215)');
});

// ── AC-10: lebende Route unangetastet ───────────────────────────────────────

test('AC-10: /trips/new nutzt weiterhin TripNewEditor', () => {
	const src = read(join(LIB, '..', 'routes', 'trips', 'new', '+page.svelte'));
	assert.ok(src.includes('TripNewEditor'), '/trips/new muss TripNewEditor nutzen (live, #622)');
});
