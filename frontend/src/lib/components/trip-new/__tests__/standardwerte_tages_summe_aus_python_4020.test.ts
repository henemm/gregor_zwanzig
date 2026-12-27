// TDD RED — Issue #4020 Scheibe B1, AC-4 (Ausnahmeliste Frontend, ADR-0127 Nr. 3): „Mit Standardwerten speichern“
// schreibt `daily_summary_metrics` nicht mehr, wenn das Feld im Entwurf fehlt; die Grundauswahl Regen/Wind/Sicht/
// Gewitter setzt der Python-Lader (`metric_catalog.TAGES_SUMME_GRUNDAUSWAHL`). Ein gesetztes Feld bleibt unverändert,
// nie wird eine leere Liste erfunden. Die Frontend-Kopie `DEFAULT_DAILY_SUMMARY_METRICS` entfällt.
//
// Spec: docs/specs/modules/ausnahmeliste_frontend_scheibe_b1.md (AC-4)
//
//   cd frontend && npm test -- src/lib/components/trip-new/__tests__/standardwerte_tages_summe_aus_python_4020.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { ergaenzeStandardwerteReportConfig } from '../tripNewLogic.ts';
import { REPO } from '../../shared/wetter-tab/__tests__/wetterTabDaten.ts';
import type { ReportConfig } from '../../../types.ts';

type Rec = Record<string, unknown>;

/** Lädt einen Trip mit dieser report_config über den echten Python-Lader und liefert dessen Tages-Summe
 *  sowie die Python-Grundauswahl (live, keine Abschrift). */
function pythonLaden(rc: unknown): { geladen: string[]; grundauswahl: string[] } {
	const py = [
		'import sys, json',
		"sys.path.insert(0, 'src')",
		'from app.loader import load_trip_from_dict',
		'from app.metric_catalog import TAGES_SUMME_GRUNDAUSWAHL',
		'rc = json.loads(sys.stdin.read())',
		"trip = load_trip_from_dict({'id': 't4020', 'name': 'T', 'stages': [], 'report_config': rc})",
		"print(json.dumps({'geladen': trip.report_config.daily_summary_metrics, 'grundauswahl': list(TAGES_SUMME_GRUNDAUSWAHL)}))"
	].join('\n');
	const out = execFileSync('uv', ['run', 'python3', '-c', py], { cwd: REPO, encoding: 'utf-8', input: JSON.stringify(rc) });
	return JSON.parse(out.trim());
}

describe('#4020 B1 AC-4: Tages-Summe-Vorbelegung kommt aus Python', () => {
	// Architektur-Wächter (doc-compliance-test): die Frontend-Kopie existiert nirgends mehr. #4020 B1: ihr Modul
	// mailInhaltKonstanten.ts ist samt totem Rest gelöscht; geprüft wird deshalb der ganze Produktcode unter frontend/src.
	test('mailInhaltKonstanten führt keine eigene Grundauswahl mehr (DEFAULT_DAILY_SUMMARY_METRICS entfällt)', () => {
		const src = join(REPO, 'frontend', 'src');
		assert.equal(existsSync(join(src, 'lib', 'components', 'shared', 'mailInhaltKonstanten.ts')), false, 'mailInhaltKonstanten.ts existiert noch');
		const istTest = (rel: string) => /(^|\/)__tests__\//.test(rel) || /\.(test|spec)\.ts$/.test(rel);
		const quellen = (readdirSync(src, { recursive: true }) as string[])
			.map((rel) => rel.split('\\').join('/'))
			.filter((rel) => /\.(ts|js|svelte)$/.test(rel) && !istTest(rel));
		assert.ok(quellen.length > 100, `Messaufbau: nur ${quellen.length} Quelldateien gefunden`);
		const mit = quellen.filter((rel) => /\bDEFAULT_DAILY_SUMMARY_METRICS\b/.test(readFileSync(join(src, rel), 'utf-8')));
		assert.deepEqual(mit, [], 'DEFAULT_DAILY_SUMMARY_METRICS ist noch im Frontend');
	});

	test('Feld fehlt im Entwurf: Speicherung schreibt daily_summary_metrics nicht', () => {
		for (const rc of [undefined, {} as ReportConfig, { morning_enabled: true } as ReportConfig]) {
			const aus = ergaenzeStandardwerteReportConfig(rc) as Rec;
			assert.equal('daily_summary_metrics' in aus, false, `daily_summary_metrics geschrieben: ${JSON.stringify(aus.daily_summary_metrics)}`);
		}
	});

	test('übrige Standardwerte werden weiter geschrieben (Mail-Bausteine, Versand)', () => {
		const aus = ergaenzeStandardwerteReportConfig({} as ReportConfig) as Rec;
		for (const k of ['show_stage_stats', 'show_quick_take_tags', 'show_metrics_summary', 'morning_enabled', 'evening_enabled']) {
			assert.ok(k in aus, `${k} fehlt in den Standardwerten`);
		}
	});

	test('gesetztes Feld bleibt unverändert, auch eine leere Liste', () => {
		for (const gesetzt of [['wind'], ['thunder', 'precipitation'], []]) {
			const aus = ergaenzeStandardwerteReportConfig({ daily_summary_metrics: gesetzt } as ReportConfig) as Rec;
			assert.deepEqual(aus.daily_summary_metrics, gesetzt);
		}
	});

	test('so gespeicherter Trip ergibt beim Laden in Python die Grundauswahl Regen, Wind, Sicht, Gewitter', () => {
		const rc = ergaenzeStandardwerteReportConfig({} as ReportConfig);
		const { geladen, grundauswahl } = pythonLaden(rc);
		assert.deepEqual(grundauswahl, ['precipitation', 'wind', 'visibility', 'thunder']);
		assert.deepEqual(geladen, grundauswahl);
		assert.equal('daily_summary_metrics' in (rc as Rec), false, 'Frontend schreibt die Grundauswahl selbst');
	});

	test('gesetzte Auswahl überlebt das Laden in Python unverändert', () => {
		const rc = ergaenzeStandardwerteReportConfig({ daily_summary_metrics: ['wind'] } as ReportConfig);
		assert.deepEqual(pythonLaden(rc).geladen, ['wind']);
	});
});
