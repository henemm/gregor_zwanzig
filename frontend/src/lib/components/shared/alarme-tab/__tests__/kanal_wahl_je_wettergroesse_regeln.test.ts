// #1895 S3b1, Helper `../alertMetricChannels.ts` (Spec alert_metric_channels.md AC-42/44–48/60):
// normalisiereEintrag(flags) (vier Flags oder null) und baueDiff(hydriert, aktuell) (nur abweichende
// Schlüssel aus `aktuell`, fehlend = null). Die Regeln der Bedienoberfläche (Zeilen, Hinweise, Abruf
// der Schlüssel) sind mit ihr entfallen (#3969).

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { normalisiereEintrag, baueDiff } from '../alertMetricChannels.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const FIXTURE = join(HIER, '..', '..', '..', '..', '..', '..', '..', 'tests', 'fixtures', 'alert_metric_channels_nutzlast_beispiel.json');

const NUR_TG = { email: false, telegram: true, sms: false, premium_sms: false };
const NUR_MAIL = { email: true, telegram: false, sms: false, premium_sms: false };

test('AC-44: eine Teilwahl wird zu einem Eintrag mit allen vier Flags', () => {
	assert.deepStrictEqual(normalisiereEintrag({ telegram: true }), NUR_TG);
	assert.deepStrictEqual(
		Object.keys(normalisiereEintrag({ premium_sms: true, sms: true }) ?? {}).sort(),
		['email', 'premium_sms', 'sms', 'telegram']
	);
});

test('AC-45: alle vier Kanäle abgewählt ⇒ null (erbt), nie {} und nie vier false', () => {
	assert.strictEqual(normalisiereEintrag({ email: false, telegram: false, sms: false, premium_sms: false }), null);
	assert.strictEqual(normalisiereEintrag({}), null);
	assert.strictEqual(normalisiereEintrag(null), null);
});

test('AC-47/AC-42: Diff enthält nur den geänderten Eintrag — snowfall_limit wird nie mitgesendet', () => {
	const hydriert = { gust: NUR_MAIL, thunder: NUR_TG, snowfall_limit: NUR_MAIL };
	const aktuell = { gust: NUR_TG, thunder: NUR_TG, snowfall_limit: NUR_MAIL };
	assert.deepStrictEqual(baueDiff(hydriert, aktuell), { gust: NUR_TG });
	assert.deepStrictEqual(baueDiff(hydriert, { ...hydriert }), {}, 'ohne Änderung: leerer Diff');
	// AC-48: eine Änderung an gust schreibt nur gust, nie zusätzlich wind.
	assert.deepStrictEqual(baueDiff({ gust: null, wind: null }, { gust: NUR_TG, wind: null }), { gust: NUR_TG });
});

test('AC-46: Rückweg auf „wie Abo-Kanäle" sendet {Schlüssel: null}', () => {
	assert.deepStrictEqual(baueDiff({ gust: NUR_TG }, { gust: null }), { gust: null });
	assert.deepStrictEqual(baueDiff({}, { gust: null }), {}, 'fehlend und null sind beides „erbt" — kein Diff');
});

test('AC-60 (Frontend-Hälfte): Beispiel-Bedienung erzeugt genau die Nutzlast der gemeinsamen Testdatei', () => {
	const fx = JSON.parse(readFileSync(FIXTURE, 'utf-8'));
	const eintrag = normalisiereEintrag(fx.bedienung.kanaele);
	assert.deepStrictEqual(baueDiff({}, { [fx.bedienung.schluessel]: eintrag }), fx.nutzlast.alert_metric_channels);
});
