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

// Eigene Abbildung des Risiko-Enums: jede Code-Zeile, die eine der vier Stufen als Wert behandelt.
// Absichtlich unabhängig vom Variablennamen (Adversary F002: `rk == 'red'`, `level === 'orange'`).
const STUFE = `['"\`](green|yellow|orange|red)['"\`]`;
const MUSTER: Record<string, RegExp> = {
	/** `x === 'red'`, `rk == 'red'`, `'red' !== x` */
	VERGLEICH: new RegExp(`[!=]==?\\s*${STUFE}|${STUFE}\\s*[!=]==?`),
	/** `case 'orange':` */
	CASE: new RegExp(`\\bcase\\s+${STUFE}`),
	/** `{ orange: 'Kritisch' }`, `orange: tr('…')`, `'red': …` — Schlüssel am Zeilenanfang oder nach `{`/`,`
	 *  (ein Ternär `a ? 'red' : 'b'` hat `?` davor und zählt nicht). */
	OBJEKT_SCHLUESSEL: /(^|[{,])\s*['"`]?(green|yellow|orange|red)['"`]?\s*:(?!:)/,
	/** `['orange', 'red'].includes(r)`, `new Set(['green', 'yellow'])` — Array-Literal mit ≥ 2 Stufen */
	STUFEN_ARRAY: new RegExp(`\\[\\s*${STUFE}\\s*,\\s*${STUFE}`)
};

const istKommentar = (zeile: string) => /^\s*(\/\/|\/\*|\*|<!--)/.test(zeile);

/**
 * Andere Modelle mit denselben Farbwörtern, die NICHT das Etappen-Risiko auf eine Pille abbilden.
 * Sie bleiben trotzdem ein Fund, sobald die Datei Risiko/Pille erwähnt (BEZUG), damit hier keine
 * zweite Risiko→Pille-Abbildung versteckt werden kann.
 */
const FREMDE_AMPEL_MODELLE = new Set([
	// Wetter-Ampel der Wertebereiche: Farbfolge der Grenz-Bänder unten/oben je Metrik.
	'lib/components/organisms/wetter-tab/GrenzenEditor.svelte',
	// Wetter-Ampel: Farbe je Band → CSS-Variable der Ampel-Leiste.
	'lib/components/organisms/wetter-tab/AmpelLeiste.svelte',
	// Wetter-Ampel: Standard-Farbfolge der Bänder, wenn keine Grenzen gesetzt sind.
	'lib/components/shared/wetter-tab/ampelLeiste.ts',
	// Wetter-Ampel: Rangfolge der Bänder und Alarm-ab-Stufe je Metrik.
	'lib/components/shared/wetter-tab/ampelModell.ts',
	// „Was steht wo"-Karte: Farbe je Band → Katalogschlüssel wetter.farbe.*.
	'lib/components/shared/wetter-tab/wasStehtWoAnsicht.ts',
	// Alarm-Reiter: Alarm-ab-Stufe je Metrik → Katalogschlüssel alarme.alarm_ab.stufe.*.
	'lib/components/alerts-tab/AlertMetricLevelRow.svelte'
]);
const BEZUG = /[Rr]isk|Risiko|[Pp]ill/;

/** Funde einer Datei (rel. Pfad, Inhalt) als `rel:zeile: text [MUSTER]`. */
function fundeIn(rel: string, text: string): string[] {
	if (FREMDE_AMPEL_MODELLE.has(rel) && !BEZUG.test(text)) return [];
	const funde: string[] = [];
	text.split('\n').forEach((zeile, i) => {
		if (istKommentar(zeile)) return;
		for (const [name, re] of Object.entries(MUSTER)) {
			if (re.test(zeile)) {
				funde.push(`${rel}:${i + 1}: ${zeile.trim()} [${name}]`);
				return;
			}
		}
	});
	return funde;
}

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
			funde.push(...fundeIn(rel, lies(rel)));
		}
		assert.deepEqual(funde, [], `Zweite Risiko→Pille-Abbildung gefunden:\n${funde.join('\n')}`);
	});

	test('Gegenprobe: das Suchmuster erkennt die echte Abbildung in stageRisk.ts', () => {
		// Sonst wäre AC-3 durch ein zu enges Muster still grün.
		const ssot = lies('lib/utils/stageRisk.ts');
		for (const stufe of ['green', 'yellow', 'orange', 'red']) {
			const zeile = ssot.split('\n').find((z) => z.includes(`'${stufe}'`) && MUSTER.VERGLEICH.test(z));
			assert.ok(zeile, `Muster findet die Stufe ${stufe} in riskToPill nicht`);
		}
		assert.ok(fundeIn('lib/utils/stageRisk.ts', ssot).length >= 4, 'stageRisk.ts liefert keine Funde');
	});

	// Adversary F002: diese Umgehungen blieben mit dem alten, an `risk` gebundenen Muster grün.
	const UMGEHUNGEN: Array<[string, string]> = [
		['switch/case', "\t\tcase 'orange': return 'Kritisch';"],
		['case green', '\tcase "green":'],
		['Wort-Objekt', "\tconst w = { orange: 'Kritisch', red: 'Risiko' };"],
		['Wort-Objekt mit tr()', "\t\torange: tr('bausteine.risiko.orange'),"],
		['Wort-Objekt mit $t()', "\tconst w = { yellow: $t('x'), green: $t('y') };"],
		['Vergleich beliebiger Name ==', "\tconst kritisch = rk == 'red';"],
		['Vergleich beliebiger Name ===', '\t{#if level === "orange"}'],
		['Vergleich umgekehrt', "\tif ('yellow' !== stufe) return;"],
		['includes-Array', "\tconst hoch = ['orange','red'].includes(r);"],
		['Set-Array', "\tconst S = new Set(['green', 'yellow']);"]
	];
	for (const [name, zeile] of UMGEHUNGEN) {
		test(`Gegenprobe Umgehung erkannt: ${name}`, () => {
			const funde = fundeIn('lib/components/trip-detail/TripStageRow.svelte', `<script>\n${zeile}\n</script>`);
			assert.equal(funde.length, 1, `Muster übersieht: ${zeile}`);
		});
	}

	test('Gegenprobe: Ausnahme-Datei wird zum Fund, sobald sie Risiko/Pille erwähnt', () => {
		const rel = 'lib/components/shared/wetter-tab/ampelModell.ts';
		assert.ok(FREMDE_AMPEL_MODELLE.has(rel));
		assert.deepEqual(fundeIn(rel, "const RANG = { yellow: 1, orange: 2, red: 3 };"), []);
		const mitRisiko = "const RANG = { yellow: 1, orange: 2, red: 3 };\nconst ton = stage.risk === 'orange';";
		assert.equal(fundeIn(rel, mitRisiko).length, 2);
	});

	test('Gegenprobe: keine Fehlalarme für Ternär, Typ-Union, Kommentar, CSS', () => {
		const harmlos = [
			"\tconst c = aktiv ? 'red' : 'blue';",
			"export type StageRisk = 'green' | 'yellow' | 'orange' | 'red' | null;",
			"\t// risk === 'orange' → Kritisch",
			"\t * case 'red': früher",
			"<!-- { orange: 'Kritisch' } -->",
			'\tcolor: red;',
			"\tconst t = { tone: 'orange', label: x };"
		];
		for (const zeile of harmlos) {
			assert.deepEqual(fundeIn('lib/x.ts', zeile), [], `Fehlalarm: ${zeile}`);
		}
	});
});
