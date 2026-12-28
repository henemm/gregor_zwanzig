// Issue #4128 (PWA-07), Spec docs/specs/modules/pwa_dienst_gestoert.md, Abschnitte C und D.
// Ergaenzt den Browser-Test (CI/Staging): die Skripte static/stoerung.js und static/offline.js
// laufen hier gegen die echten Seiten-Texte in einer kleinen Browser-Nachbildung (vm).
// AC-2 (Abfrage, Zeitgrenze, Statuszeile), AC-3 (Neuladen nur bei 2xx), AC-4 (`online` laedt
// nicht neu), AC-1/AC-8 (Sprache nach Geraet).
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/stoerung_seiten.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const STATIC = join(fileURLToPath(new URL('.', import.meta.url)), '..', '..', '..', 'static');
const lies = (datei: string) => readFileSync(join(STATIC, datei), 'utf-8');

type Element = {
	attr: Record<string, string>;
	textContent: string;
	klick?: () => void;
	getAttribute(n: string): string | null;
	setAttribute(n: string, w: string): void;
	addEventListener(typ: string, f: () => void): void;
};

function element(attrText: string, text: string): Element {
	const attr: Record<string, string> = {};
	for (const m of attrText.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) attr[m[1]] = m[2] ?? '';
	const el: Element = {
		attr,
		textContent: text.replace(/\s+/g, ' ').trim(),
		getAttribute: (n) => (n in attr ? attr[n] : null),
		setAttribute: (n, w) => {
			attr[n] = w;
		},
		addEventListener: (typ, f) => {
			if (typ === 'click') el.klick = f;
		}
	};
	return el;
}

/** Baut die Seite aus der echten HTML-Datei nach und fuehrt das echte Skript aus. */
function seite(html: string, skript: string, sprache: string) {
	const body = html.slice(html.indexOf('<body'));
	const elemente: Element[] = [];
	for (const m of body.matchAll(/<(h1|p|button)\b([^>]*)>([\s\S]*?)<\/\1>/g)) {
		elemente.push(element(m[2], m[3]));
	}
	const html_ = element('lang="de"', '');
	const fenster: Record<string, (() => void)[]> = {};
	const timer: { f: () => void; ms: number; wiederholt: boolean }[] = [];
	const abfragen: { url: string; opt: { cache?: string; signal?: AbortSignal }; los: (s: number) => void; fehl: () => void }[] = [];
	let neuGeladen = 0;
	const document = {
		title: (html.match(/<title>([^<]*)<\/title>/) ?? [])[1] ?? '',
		documentElement: html_,
		querySelector: (sel: string) => {
			const a = sel.slice(1, -1);
			return elemente.find((e) => a in e.attr) ?? null;
		},
		querySelectorAll: (sel: string) => {
			const a = sel.slice(1, -1);
			return elemente.filter((e) => a in e.attr);
		}
	};
	const kontext = {
		document,
		navigator: { language: sprache },
		location: { reload: () => neuGeladen++ },
		window: {
			addEventListener: (typ: string, f: () => void) => (fenster[typ] ??= []).push(f)
		},
		addEventListener: (typ: string, f: () => void) => (fenster[typ] ??= []).push(f),
		AbortController,
		Date,
		Math,
		String,
		setTimeout: (f: () => void, ms: number) => timer.push({ f, ms, wiederholt: false }),
		clearTimeout: () => {},
		setInterval: (f: () => void, ms: number) => timer.push({ f, ms, wiederholt: true }),
		fetch: (url: string, opt: { cache?: string; signal?: AbortSignal }) =>
			new Promise((los, fehl) =>
				abfragen.push({ url, opt, los: (status) => los({ status, ok: status >= 200 && status < 300 }), fehl: () => fehl(new Error('netz')) })
			)
	};
	vm.runInNewContext(skript, kontext);
	const text = (schluessel: string) => elemente.find((e) => e.attr['data-gz-text'] === schluessel)?.textContent;
	const status = () => elemente.find((e) => 'data-gz-status' in e.attr)?.textContent ?? '';
	const ruhe = () => new Promise((r) => setImmediate(r));
	return {
		document,
		text,
		status,
		abfragen,
		timer,
		fenster,
		ruhe,
		knopf: () => elemente.find((e) => 'data-gz-erneut' in e.attr)!.klick!(),
		neuGeladen: () => neuGeladen
	};
}

const STOERUNG = () => seite(lies('stoerung.html'), lies('stoerung.js'), 'de-DE');

test('AC-2: fragt sofort /api/health ohne Zwischenspeicher, Zeitgrenze 10 s, alle 15 s erneut', async () => {
	const s = STOERUNG();
	assert.equal(s.abfragen.length, 1);
	assert.equal(s.abfragen[0].url, '/api/health');
	assert.equal(s.abfragen[0].opt.cache, 'no-store');
	assert.ok(s.abfragen[0].opt.signal, 'Abfrage traegt ein AbortSignal');
	assert.ok(s.timer.some((t) => !t.wiederholt && t.ms === 10000), 'Zeitgrenze 10 s');
	// Zeitgrenze laeuft ab -> Abbruch
	s.timer.find((t) => !t.wiederholt && t.ms === 10000)!.f();
	assert.equal(s.abfragen[0].opt.signal!.aborted, true);
	s.abfragen[0].fehl();
	await s.ruhe();
	assert.equal(s.neuGeladen(), 0, 'Zeitueberschreitung zaehlt als gestoert');
	assert.match(s.status(), /^Letzter Versuch \d{2}:\d{2} · nächster in 1[45] s$/);
	const naechster = s.timer.filter((t) => !t.wiederholt && t.ms === 15000).at(-1)!;
	naechster.f();
	assert.equal(s.abfragen.length, 2);
});

test('AC-2: „Jetzt erneut versuchen“ fragt sofort ab', async () => {
	const s = STOERUNG();
	s.abfragen[0].los(503);
	await s.ruhe();
	s.knopf();
	assert.equal(s.abfragen.length, 2);
});

test('AC-3: Neuladen erst bei echter 2xx-Antwort, nicht bei 5xx oder Netzfehler', async () => {
	const s = STOERUNG();
	s.abfragen[0].los(503);
	await s.ruhe();
	s.knopf();
	s.abfragen[1].fehl();
	await s.ruhe();
	s.knopf();
	s.abfragen[2].los(302);
	await s.ruhe();
	assert.equal(s.neuGeladen(), 0);
	s.knopf();
	s.abfragen[3].los(200);
	await s.ruhe();
	assert.equal(s.neuGeladen(), 1);
});

test('AC-4: das Ereignis „online“ allein laedt nicht neu', async () => {
	const s = STOERUNG();
	for (const f of s.fenster.online ?? []) f();
	s.abfragen[0].los(503);
	await s.ruhe();
	assert.equal(s.neuGeladen(), 0);
});

test('AC-1: Störungsseite auf englischem Gerät englisch, auf deutschem deutsch', () => {
	const en = seite(lies('stoerung.html'), lies('stoerung.js'), 'en-US');
	assert.equal(en.document.documentElement.getAttribute('lang'), 'en');
	assert.equal(en.text('titel'), 'Service unavailable');
	assert.equal(en.text('knopf'), 'Try again now');
	assert.match(en.document.title, /^Service unavailable/);
	const de = STOERUNG();
	assert.equal(de.document.documentElement.getAttribute('lang'), 'de');
	assert.equal(de.text('titel'), 'Dienst gestört');
	assert.match(de.text('text') ?? '', /^Dein Netz ist in Ordnung/);
});

test('AC-2: englische Statuszeile', async () => {
	const en = seite(lies('stoerung.html'), lies('stoerung.js'), 'en-GB');
	en.abfragen[0].los(500);
	await en.ruhe();
	assert.match(en.status(), /^Last try \d{2}:\d{2} · next in 1[45] s$/);
});

test('AC-8: „Kein Netz“ nennt das Gerät, deutsch und englisch; lang der Datei bleibt de', () => {
	const html = lies('offline.html');
	assert.match(html, /<html lang="de">/);
	const de = seite(html, lies('offline.js'), 'de-AT');
	assert.equal(de.text('titel'), 'Kein Netz');
	assert.match(de.text('text') ?? '', /^Dein Gerät hat gerade keine Verbindung\./);
	assert.equal(de.text('knopf'), 'Erneut versuchen');
	const en = seite(html, lies('offline.js'), 'en-US');
	assert.equal(en.document.documentElement.getAttribute('lang'), 'en');
	assert.equal(en.text('titel'), 'No connection');
	assert.match(en.text('text') ?? '', /^Your device has no connection right now\./);
	assert.equal(en.text('knopf'), 'Try again');
	assert.match(en.text('hinweis') ?? '', /^Alerts cannot be fetched without a connection\./);
	for (const s of [de, en]) assert.doesNotMatch(`${s.text('titel')} ${s.text('text')}`, /Dienst gestört|Service unavailable/);
});

test('offline.js: „Erneut versuchen“ lädt neu', () => {
	const s = seite(lies('offline.html'), lies('offline.js'), 'de-DE');
	s.knopf();
	assert.equal(s.neuGeladen(), 1);
});
