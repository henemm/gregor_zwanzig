// TDD RED — Issue #3774 (Epic #3260 E5): genau eine Abbildung Etappen-Risiko → Pille.
// Spec: docs/specs/modules/fix_3774_risiko_eine_quelle.md (AC-1, AC-2, AC-3)
//
// AC-1: cockpitHelpers.ts exportiert kein `riskTone` mehr (Import des echten Moduls, kein Mock);
//       die übrigen Helfer der Startseite funktionieren unverändert.
// AC-2 und AC-3 sichern einen strukturellen Zustand des Quelltexts (toter Code entfernt,
//       eine einzige Risiko→Pille-Abbildung) im Stil der Bausteine-Wächter:
// # doc-compliance-test
// AC-4 (Hub-Übersicht und mobile Karte zeigen orange → „Kritisch“/„Critical“) belegt der
//       bestehende SSR-Test etappen_pille_vier_stufen_3260.test.ts.
//
// RED heute: riskTone existiert in cockpitHelpers.ts, StageList.svelte und StageDetailRow.svelte
// existieren (mit eigenem Drei-Stufen-Mapping ohne orange) und werden von index.ts, Prüfstand,
// Wächter-Liste referenziert.
//
// Ausführen (aus frontend/):
//   npm test -- src/lib/__tests__/risiko_eine_quelle_3774.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

import * as cockpit from '../../routes/_home/cockpitHelpers.ts';

const SRC = fileURLToPath(new URL('../../', import.meta.url)); // frontend/src/
const TRIP_DETAIL = join(SRC, 'lib', 'components', 'trip-detail');

/** Die einzige zulässige Abbildung (SSOT) und das Schaufenster-Molekül mit eigenem Modell high/med/low. */
const AUSNAHMEN = new Set(['lib/utils/stageRisk.ts', 'lib/components/molecules/StagePill.svelte']);

/** Alle .ts/.svelte-Dateien unter frontend/src, relativ, mit Schrägstrich. */
function alleQuelldateien(): string[] {
	const aus: string[] = [];
	const lauf = (dir: string) => {
		for (const name of readdirSync(dir)) {
			const voll = join(dir, name);
			if (statSync(voll).isDirectory()) {
				if (name !== 'node_modules') lauf(voll);
				continue;
			}
			if (/\.(ts|svelte)$/.test(name)) aus.push(relative(SRC, voll).split('\\').join('/'));
		}
	};
	lauf(SRC);
	return aus;
}

const istTest = (rel: string) => /(^|\/)__tests__\//.test(rel) || /\.(test|spec)\.[tj]s$/.test(rel);
const lies = (rel: string) => readFileSync(join(SRC, rel), 'utf8');

// Eigene Abbildung des Risiko-Enums: Vergleich einer *risk*-Größe mit einer der vier Stufen
// (`risk === 'orange'`, `weatherData?.risk === 'red'`) oder Objekt-Abbildung Stufe → Pillen-Ton.
const VERGLEICH = /[Rr]isk\w*\)?\s*[!=]==?\s*['"](green|yellow|orange|red)['"]/;
const OBJEKT_ABBILDUNG =
	/\b(green|yellow|orange|red)\s*:\s*['"](good|warn|bad|orange|neutral|success|warning|danger)['"]/;

describe('#3774 AC-1: cockpitHelpers ohne eigene Risiko→Ton-Abbildung', () => {
	test('das echte Modul exportiert kein riskTone', () => {
		assert.equal(
			'riskTone' in cockpit,
			false,
			'cockpitHelpers.ts exportiert noch riskTone (tote Drei-Stufen-Abbildung ohne orange)'
		);
	});

	test('übrige Startseiten-Helfer funktionieren unverändert', () => {
		assert.equal(cockpit.stageStripState(-1, 0), 'future');
		assert.equal(cockpit.stageStripState(2, 1), 'done');
		assert.equal(cockpit.stageStripState(2, 2), 'active');
		assert.equal(cockpit.stageStripState(2, 3), 'future');
		assert.equal(cockpit.weatherSummary(null), '');
	});
});

describe('#3774 AC-2: tote Komponenten StageList/StageDetailRow sind entfernt', () => {
	for (const datei of ['StageList.svelte', 'StageDetailRow.svelte']) {
		test(`${datei} existiert nicht mehr`, () => {
			assert.equal(existsSync(join(TRIP_DETAIL, datei)), false, `trip-detail/${datei} existiert noch`);
		});
	}

	test('keine Quelldatei (inkl. Export, Prüfstand, Anker, Wächter-Liste) verweist auf sie', () => {
		const eigene = 'lib/__tests__/risiko_eine_quelle_3774.test.ts';
		const funde = alleQuelldateien()
			.filter((rel) => rel !== eigene)
			.filter((rel) => /\b(StageList|StageDetailRow)\b/.test(lies(rel)));
		assert.deepEqual(funde, [], `Verweise auf gelöschte Komponenten:\n${funde.join('\n')}`);
	});
});

describe('#3774 AC-3: genau eine Abbildung Risiko → Pille (riskToPill in stageRisk.ts)', () => {
	test('keine Produktionsdatei außer stageRisk.ts bildet den Risiko-Enum selbst ab', () => {
		const funde: string[] = [];
		for (const rel of alleQuelldateien()) {
			if (istTest(rel) || AUSNAHMEN.has(rel)) continue;
			lies(rel)
				.split('\n')
				.forEach((zeile, i) => {
					if (VERGLEICH.test(zeile) || OBJEKT_ABBILDUNG.test(zeile)) funde.push(`${rel}:${i + 1}: ${zeile.trim()}`);
				});
		}
		assert.deepEqual(funde, [], `Zweite Risiko→Pille-Abbildung gefunden:\n${funde.join('\n')}`);
	});

	test('Gegenprobe: das Suchmuster erkennt die echte Abbildung in stageRisk.ts', () => {
		// Sonst wäre AC-3 durch ein zu enges Muster still grün.
		const ssot = lies('lib/utils/stageRisk.ts');
		for (const stufe of ['green', 'yellow', 'orange', 'red']) {
			const zeile = ssot.split('\n').find((z) => z.includes(`'${stufe}'`) && VERGLEICH.test(z));
			assert.ok(zeile, `Muster findet die Stufe ${stufe} in riskToPill nicht`);
		}
		assert.ok(OBJEKT_ABBILDUNG.test("const m = { orange: 'orange' }"), 'Objekt-Muster greift nicht');
	});
});
