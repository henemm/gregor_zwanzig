// Issue #4127 (PWA-05) — Frische Daten bei Rueckkehr. Echter Baustein frisch.js,
// echte Ereignisse (visibilitychange/focus/online) an echten EventTargets; kein Mock
// der Logik. Der Dienst wird durch eine kleine, echte Stand-Quelle ersetzt.
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/frischeDaten.test.ts
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { eingabeOffen, starteFrischeDaten } from './frischeDaten.ts';

class Ziel extends EventTarget {
	hidden = false;
	activeElement: { tagName: string; isContentEditable?: boolean } | null = null;
	dialogOffen = false;
	querySelector() {
		return this.dialogOffen ? ({} as Element) : null;
	}
}
let doc: Ziel;
let fenster: EventTarget;

// Der Baustein startet einen Takt (setInterval), den er nie beendet; im Test darf
// er den Prozess nicht am Leben halten.
const echtesSetInterval = globalThis.setInterval;
(globalThis as any).setInterval = (fn: () => void, ms: number) => {
	const t = echtesSetInterval(fn, ms);
	t.unref();
	return t;
};

beforeEach(() => {
	doc = new Ziel();
	fenster = new EventTarget();
	(globalThis as any).document = doc;
	(globalThis as any).addEventListener = fenster.addEventListener.bind(fenster);
});

const warte = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function aufbau(opts: { speicherungOffen?: () => boolean } = {}) {
	const dienst = { stand: 5 };
	let abrufe = 0;
	let neuGeladen = 0;
	const h = await starteFrischeDaten({
		standHolen: async () => {
			abrufe++;
			return { stand: dienst.stand };
		},
		neuLaden: () => {
			neuGeladen++;
		},
		speicherungOffen: opts.speicherungOffen,
		dokument: doc as any,
		takt: 3_600_000
	});
	return { dienst, h, zaehler: () => ({ abrufe, neuGeladen }) };
}

test('Ausgangsstand beim Start zeichnet nichts neu, auch bei offener Eingabe', async () => {
	doc.activeElement = { tagName: 'INPUT' };
	const { h, zaehler } = await aufbau();
	await h.frisch();
	doc.activeElement = null;
	await warte(1300);
	assert.equal(zaehler().neuGeladen, 0);
});

test('Rueckkehr (visibilitychange) mit neuem Stand → Daten werden neu geladen, ohne Seitenneuladen', async () => {
	const { dienst, h, zaehler } = await aufbau();
	await h.frisch();
	dienst.stand = 6;
	doc.dispatchEvent(new Event('visibilitychange'));
	await warte(20);
	assert.equal(zaehler().neuGeladen, 1);
});

test('focus und online fragen ebenfalls nach; unveraenderter Stand laedt nichts', async () => {
	const { dienst, h, zaehler } = await aufbau();
	await h.frisch();
	fenster.dispatchEvent(new Event('focus'));
	fenster.dispatchEvent(new Event('online'));
	await warte(20);
	assert.equal(zaehler().neuGeladen, 0);
	assert.ok(zaehler().abrufe >= 3);
	dienst.stand = 7;
	fenster.dispatchEvent(new Event('online'));
	await warte(20);
	assert.equal(zaehler().neuGeladen, 1);
});

test('beim Tippen wartet das Neuzeichnen und kommt kurz nach Ende der Eingabe', async () => {
	const { dienst, h, zaehler } = await aufbau();
	await h.frisch();
	doc.activeElement = { tagName: 'INPUT' };
	dienst.stand = 8;
	fenster.dispatchEvent(new Event('focus'));
	await warte(1200);
	assert.equal(zaehler().neuGeladen, 0, 'darf beim Tippen nicht neu zeichnen');
	doc.activeElement = null;
	await warte(1300);
	assert.equal(zaehler().neuGeladen, 1, 'muss spaetestens ~1 s nach Ende der Eingabe erscheinen');
});

test('ausstehende Speicherung haelt das Neuzeichnen zurueck', async () => {
	let offen = true;
	const { dienst, h, zaehler } = await aufbau({ speicherungOffen: () => offen });
	await h.frisch();
	dienst.stand = 9;
	fenster.dispatchEvent(new Event('focus'));
	await warte(1200);
	assert.equal(zaehler().neuGeladen, 0);
	offen = false;
	await warte(1300);
	assert.equal(zaehler().neuGeladen, 1);
});

test('eingabeOffen: Feld, bearbeitbarer Bereich, offenes Fenster; sonst frei', () => {
	const d = new Ziel();
	assert.equal(eingabeOffen(d as any), false);
	d.activeElement = { tagName: 'TEXTAREA' };
	assert.equal(eingabeOffen(d as any), true);
	d.activeElement = { tagName: 'DIV', isContentEditable: true };
	assert.equal(eingabeOffen(d as any), true);
	d.activeElement = { tagName: 'BUTTON' };
	assert.equal(eingabeOffen(d as any), false);
	d.dialogOffen = true;
	assert.equal(eingabeOffen(d as any), true);
});
