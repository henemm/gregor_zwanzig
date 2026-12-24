// TDD RED (Regressionswächter) — Issue #2727 (Epic #2345, DoD-1): compareWizardState ablösen.
// Spec: docs/specs/modules/feat_2727_compare_wizardstate_abloesen.md — AC-14 (Variante A)
//
// Cooldown und Ruhezeiten (`alertCooldownMinutes`, `alertQuietFrom`, `alertQuietTo`) sind im
// Ortsvergleich-Hub sowohl im Versand- als auch im Alarme-Reiter sichtbar. Beide Reiter werden aus
// EINEM Feldsatz versorgt (`versandPropsAus(f)`, `alarmePropsAus(f)`): eine Änderung im einen ist im
// anderen sichtbar, und umgekehrt — sie können nicht auseinanderlaufend gespeichert werden.
//   * Versand → Alarme: der Versand-Organismus schreibt diese drei Felder nur über seine
//     Rollback-Senke `onVersandFeldSetzen` (versandPropsAus.ts, Klasse C).
//   * Alarme → Versand: Gesten-Rückrufe `onCooldownChange` / `onQuietHoursChange`.
// Die Adapter liefern Momentaufnahmen — nach jeder Änderung werden BEIDE neu gelesen.
// Zusätzlich (Wirkort Hub, AST): CompareTabs übergibt `versandPropsAus(…)` und `alarmePropsAus(…)`
// DENSELBEN Bezeichner — sonst (Variante A', je Reiter ein Satz) liefe der Wert auseinander, ohne
// dass der Adapter-Test es sähe.
//
// Warum heute rot: `compareFeldsatzStandard` fehlt (VERTRAG FEHLT). Fachlich Regressionswächter:
// die Adapter sind heute schon konsistent, der Umbau auf den lokalen Feldsatz darf daran nichts ändern.
// Der AST-Test ist heute grün (der Hub nutzt schon ein gemeinsames Objekt) und bleibt Wächter.
//
// Ausführen (aus frontend/):
//   node --import ./test-lib-loader.mjs --experimental-strip-types --experimental-test-module-mocks \
//     --test src/lib/components/shared/__tests__/hub_geteilte_felder_cooldown_quiet_konsistent.test.ts

import { test, describe, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { buendelAus, fetchMitschnitt, vergleichEditor, zustellungsGeste } from './compareNeuEditorPruefstand.ts';
import { derivedNeu } from './standardwerteEditorPruefstand.ts';

// #2795 S3b Teilschritt 1b: im Hub ersetzt der neue Reiter Zustellung (EIN Speicherer fuer
// Briefing und Alarme, Stand direkt aus dem Preset) beide Adapter. #3333 (D2 von #3307): auch im Anlegen
// (CompareNewEditor) steht statt des Versand-Adapters der Reiter Zustellung; er schreibt Cooldown und
// Stille Stunden in DENSELBEN Feldsatz, aus dem der Reiter Alarme liest — dort gilt die Zusicherung
// „ein Feldsatz fuer beide“ weiter, jetzt am echten Editor gemessen.
let netz: ReturnType<typeof fetchMitschnitt>;
beforeEach(() => {
	netz = fetchMitschnitt('cmp-neu');
});
afterEach(() => {
	netz.abbauen();
});

// #3962: der alte Alarme-Block ist im Anlegen entfallen — der Reiter Zustellung ist der einzige Schreiber.
// Die Rueckrichtung „Alarme → Zustellung" (#3385 AC-4) hat damit keinen Ausloeser mehr; ihre bleibende
// Aussage (gesetzter Wert steht im Prop `preset` und im POST, geloeschter in keinem von beiden) misst der
// Block unten jetzt ueber die Geste im Reiter Zustellung.

describe('AC-14 (Wirkort Anlegen, #3333): Cooldown und Stille Stunden stehen im Feldsatz, im Prop preset und im POST', () => {
	const anlegen = () =>
		vergleichEditor({
			stateOverride: { activeTab: 'zustellung', isMobileViewport: false, metrikenVisited: true, zustellungVisited: true, name: 'AC-14', pickedIds: ['loc-a', 'loc-b'] }
		});
	type Editor = Awaited<ReturnType<typeof anlegen>>;
	/** Geste im Reiter Zustellung; danach rechnet der Pruefstand die `$derived`-Werte neu (wie Svelte). */
	const geste = (e: Editor, f: Parameters<typeof zustellungsGeste>[1]) => {
		zustellungsGeste(e, f);
		derivedNeu(e);
	};
	const postKoerper = async (e: Editor) => {
		await e.u.handleActivate();
		const posts = netz.presetPosts();
		assert.equal(posts.length, 1, 'genau ein POST der Aktivierung erwartet');
		return posts[0].koerper as Record<string, unknown>;
	};

	test('gesetzt: Cooldown 45 und Stille 23:00–05:00 stehen im Prop preset und im POST', async () => {
		const e = await anlegen();
		geste(e, (st) => ({ ...st, cooldown: 45, stilleAn: true, stilleVon: '23:00', stilleBis: '05:00' }));
		const p = buendelAus(e, 'ZustellungTab', 'preset');
		const b = await postKoerper(e);
		for (const [ort, w] of [['Prop preset', p], ['POST', b]] as const) {
			assert.equal(w.alert_cooldown_minutes, 45, `${ort}: Cooldown`);
			assert.equal(w.alert_quiet_from, '23:00', `${ort}: Stille von`);
			assert.equal(w.alert_quiet_to, '05:00', `${ort}: Stille bis`);
		}
	});

	test('gesetzt und zurueckgenommen: weder Prop preset noch POST enthalten die alten Werte', async () => {
		const e = await anlegen();
		geste(e, (st) => ({ ...st, cooldown: 60, stilleAn: true, stilleVon: '23:00', stilleBis: '05:00' }));
		assert.equal(buendelAus(e, 'ZustellungTab', 'preset').alert_quiet_from, '23:00', 'Messaufbau: erste Geste kam nicht an');
		geste(e, (st) => ({ ...st, cooldown: 90, stilleAn: false }));
		const p = buendelAus(e, 'ZustellungTab', 'preset');
		const b = await postKoerper(e);
		for (const [ort, w] of [['Prop preset', p], ['POST', b]] as const) {
			assert.equal(w.alert_cooldown_minutes, 90, `${ort}: alter Cooldown`);
			assert.notEqual(w.alert_quiet_from, '23:00', `${ort}: zurueckgenommene Stille Stunden (von)`);
			assert.notEqual(w.alert_quiet_to, '05:00', `${ort}: zurueckgenommene Stille Stunden (bis)`);
		}
	});
});
