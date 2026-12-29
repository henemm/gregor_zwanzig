// TDD RED — Issue #4151 (Epic #4120, Scheibe S4): „Nach neuer Version suchen“.
// Spec: docs/specs/modules/was_ist_neu.md (AC-24, AC-25)
// `jetztPruefen()` prueft sofort, auch innerhalb der 60-s-Drossel, und sagt, was dabei herauskam.
// Wie in serviceWorkerUpdate.test.ts: echte EventTarget-Doppel, vorgestellte Zeit, kein Mock-Theater.
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/serviceWorkerUpdateSuchen.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';

class Worker_ extends EventTarget {
	state = 'installing';
	postMessage(): void {}
	setState(state: string): void {
		this.state = state;
		this.dispatchEvent(new Event('statechange'));
	}
}

type Ausgang = 'neu' | 'keine' | 'fehler' | 'verworfen';

/** Registrierung, deren `update()` den vorgegebenen Ausgang wirklich durchspielt. */
class Registrierung extends EventTarget {
	installing: Worker_ | null = null;
	waiting: Worker_ | null = null;
	active = new Worker_();
	pruefungen = 0;
	ausgang: Ausgang = 'keine';

	async update(): Promise<this> {
		this.pruefungen += 1;
		if (this.ausgang === 'fehler') throw new TypeError('Failed to fetch');
		if (this.ausgang === 'keine') return this;
		const neu = new Worker_();
		this.installing = neu;
		this.dispatchEvent(new Event('updatefound'));
		// Der Browser installiert erst NACH der Rueckkehr von update() zu Ende.
		queueMicrotask(() => {
			if (this.ausgang === 'verworfen') return neu.setState('redundant');
			neu.setState('installed');
			this.waiting = neu;
			this.installing = null;
		});
		return this;
	}
}

class Behaelter extends EventTarget {
	controller: Worker_ | null = null;
}

let zaehler = 0;
async function aufbau(opts: { wartet?: boolean; spaeter?: boolean } = {}) {
	zaehler += 1;
	const modul = await import(new URL(`./serviceWorkerUpdate.ts?suchen=${zaehler}`, import.meta.url).href);
	const reg = new Registrierung();
	const container = new Behaelter();
	container.controller = reg.active;
	if (opts.wartet) reg.waiting = new Worker_();
	const z = { hinweise: 0 };
	const jetzt = { wert: 1_000_000 };
	const dok = Object.assign(new EventTarget(), { visibilityState: 'visible' });
	const steuerung = modul.initServiceWorkerUpdate({
		registration: reg as never,
		container: container as never,
		onUpdateReady: () => void (z.hinweise += 1),
		reload: () => {},
		document: dok as never,
		window: new EventTarget(),
		uhr: { now: () => jetzt.wert },
		timer: { setTimeout: () => 1, clearTimeout() {}, setInterval: () => 1, clearInterval() {} }
	});
	if (opts.spaeter) steuerung.spaeter();
	return { reg, z, steuerung, jetzt, dok };
}

test('AC-24: neue Version vorhanden -> Ergebnis „neu“ und Update-Hinweis', async () => {
	const a = await aufbau();
	a.reg.ausgang = 'neu';
	assert.equal(await a.steuerung.jetztPruefen(), 'neu');
	assert.equal(a.z.hinweise, 1);
});

test('AC-24: sofort auch innerhalb der 60-s-Drossel (Pruefung von eben zaehlt nicht)', async () => {
	const a = await aufbau();
	// Sichtbarkeitswechsel loest die gedrosselte Pruefung aus ...
	a.dok.dispatchEvent(new Event('visibilitychange'));
	assert.equal(a.reg.pruefungen, 1);
	a.jetzt.wert += 5_000;
	a.reg.ausgang = 'neu';
	// ... eine zweite wuerde die Drossel verwerfen; „Nach neuer Version suchen“ nicht.
	assert.equal(await a.steuerung.jetztPruefen(), 'neu');
	assert.equal(a.reg.pruefungen, 2);
	assert.equal(a.z.hinweise, 1);
});

test('AC-24: wartet schon eine Version, ist das Ergebnis „neu“ ohne weitere Pruefung', async () => {
	const a = await aufbau({ wartet: true });
	assert.equal(await a.steuerung.jetztPruefen(), 'neu');
	assert.equal(a.reg.pruefungen, 0);
});

test('AC-24: nach „Später“ zeigt die ausdrueckliche Suche den Hinweis trotzdem wieder', async () => {
	const a = await aufbau({ wartet: true, spaeter: true });
	const vorher = a.z.hinweise; // beim Einhaengen meldet die wartende Version sich einmal
	assert.equal(await a.steuerung.jetztPruefen(), 'neu');
	assert.equal(a.z.hinweise, vorher + 1, 'Später gilt nur bis zur naechsten bewussten Handlung des Nutzers');
});

test('AC-25: keine neue Version -> Ergebnis „keine“, kein Hinweis', async () => {
	const a = await aufbau();
	a.reg.ausgang = 'keine';
	assert.equal(await a.steuerung.jetztPruefen(), 'keine');
	assert.equal(a.reg.pruefungen, 1);
	assert.equal(a.z.hinweise, 0);
});

test('AC-25: ein verworfener Kandidat (redundant) gilt als „keine“', async () => {
	const a = await aufbau();
	a.reg.ausgang = 'verworfen';
	assert.equal(await a.steuerung.jetztPruefen(), 'keine');
	assert.equal(a.z.hinweise, 0);
});

test('Pruefung scheitert (offline) -> Ergebnis „fehler“, kein Hinweis', async () => {
	const a = await aufbau();
	a.reg.ausgang = 'fehler';
	assert.equal(await a.steuerung.jetztPruefen(), 'fehler');
	assert.equal(a.z.hinweise, 0);
});
