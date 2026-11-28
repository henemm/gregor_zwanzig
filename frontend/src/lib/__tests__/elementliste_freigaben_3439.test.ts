// Issue #3439 (AC-2 bis AC-5, AC-7 bis AC-10) — Elementlisten-Abgleich: restliche Abweichungen per Freigabe,
// Ausnahme und Generator auflösen. Die ECHTEN Prüfdaten (elementliste.json, elementliste_freigaben.json,
// elementliste_besitzer.json) wirken über die echte Abgleich-Logik (bewerteAbschnitt, wendeFreigabenAn,
// findeZusaetzliche) auf die konkreten Live-Texte (Katalog frontend/src/lib/i18n/messages, Messung 28.11.2026);
// je Fall trifft ein Fremdtext NICHT. Dazu Daten-Invarianten der JSON-Dateien (AC-9, AC-10) und der Generator
// für den „▾ “-Präfix (AC-7). Kein Mock, kein Browser.
// Spec: docs/specs/modules/feat_3439_abgleich_freigaben.md
//
//   cd frontend && npm test -- src/lib/__tests__/elementliste_freigaben_3439.test.ts
import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	bewerteAbschnitt,
	erwartung,
	findeZusaetzliche,
	leseAusnahmen,
	leseBesitzer,
	leseFreigaben,
	wendeFreigabenAn,
	type Ausnahme,
	type Ergebnis,
	type ListenElement,
	type Sprache
} from '../../../e2e/elementliste_abgleich_logik.ts';
import { baueElemente, ladeKatalog, type Rohgruppe } from '../../../../scripts/elementliste_aus_mockup.ts';

const REPO = join(fileURLToPath(new URL('.', import.meta.url)), '..', '..', '..', '..');
const KONTEXT = join(REPO, 'docs/context/einstellungen_neu');
const SPEC_DATEI = 'feat_3439_abgleich_freigaben.md';
const SPEC_TEXT = readFileSync(join(REPO, 'docs/specs/modules', SPEC_DATEI), 'utf8');
const ELEMENTE = (JSON.parse(readFileSync(join(KONTEXT, 'elementliste.json'), 'utf8')) as { elemente: ListenElement[] }).elemente;
const FREIGABEN_TEXT = readFileSync(join(KONTEXT, 'elementliste_freigaben.json'), 'utf8');
const BESITZER_TEXT = readFileSync(join(KONTEXT, 'elementliste_besitzer.json'), 'utf8');
const FREIGABEN = leseFreigaben(FREIGABEN_TEXT);
const AUSNAHMEN = leseAusnahmen(BESITZER_TEXT);
/** Nur die Ausnahmen mit Spec-Stelle dieser Spec: der Text muss durch SIE gedeckt sein, nicht zufällig. */
const AUSNAHMEN_3439: Ausnahme[] = AUSNAHMEN.filter((a) => a.spec.includes(SPEC_DATEI));

/** Soll-Element (Zustand normal) eines Abschnitts; fehlt es, ist der Messaufbau falsch. */
function soll(ctx: string, reiter: string, abschnitt: string, passt: (e: ListenElement) => boolean): ListenElement {
	const e = ELEMENTE.find((x) => x.ctx === ctx && x.reiter === reiter && x.zustand === 'normal' && x.abschnitt === abschnitt && passt(x));
	assert.ok(e, `Messaufbau: kein Soll-Element ${ctx}/${reiter}/${abschnitt} in elementliste.json`);
	return e;
}

/** Hinrichtung für EIN Element mit den Live-Texten seines Abschnitts, danach die echten Freigaben. */
function hin(e: ListenElement, texte: string[], sprache: Sprache): Ergebnis {
	const r = bewerteAbschnitt([e], { marker: true, texte }, sprache, e.abschnitt);
	const erg = wendeFreigabenAn([e], r, FREIGABEN).get(e.id);
	assert.ok(erg, `kein Ergebnis für ${e.id}`);
	return erg;
}

/** Abweichung durch eine Freigabe mit Spec-Stelle dieser Spec gedeckt (AC-n). */
function istFreigegeben(erg: Ergebnis, ac: number, was: string): void {
	assert.equal(erg.status, 'freigegeben', `AC-${ac}: ${was} ist nicht freigegeben: ${JSON.stringify(erg)}`);
	assert.ok(erg.grund?.includes(`${SPEC_DATEI} AC-${ac}`), `AC-${ac}: ${was}: Freigabe nennt nicht „${SPEC_DATEI} AC-${ac}“: ${erg.grund}`);
}

/** Gefunden (Muster der Elementliste) oder per Freigabe dieser Spec (AC-n) gedeckt. */
function istGedeckt(erg: Ergebnis, ac: number, was: string): void {
	if (erg.status === 'gefunden') return;
	istFreigegeben(erg, ac, was);
}

/** Gegenrichtung mit der echten Elementliste: Live-Texte, die zusätzlich bleiben. */
function zusaetzlich(ctx: string, reiter: string, texte: string[], sprache: Sprache, ausnahmen: Ausnahme[] = AUSNAHMEN_3439): string[] {
	return findeZusaetzliche({ ctx, reiter, texte }, ELEMENTE, ausnahmen, [], sprache).map((z) => z.text);
}

function keinZusatz(ac: number, ctx: string, reiter: string, texte: string[], sprache: Sprache): void {
	const z = zusaetzlich(ctx, reiter, texte, sprache);
	assert.deepEqual(z, [], `AC-${ac}: ${ctx}/${reiter} (${sprache}) ohne Ausnahme mit Spec-Stelle ${SPEC_DATEI}: ${JSON.stringify(z)}`);
}

function fremdBleibt(ctx: string, reiter: string, text: string, sprache: Sprache): void {
	const z = zusaetzlich(ctx, reiter, [text], sprache, AUSNAHMEN);
	assert.deepEqual(z, [text], `Fremdtext „${text}“ (${ctx}/${reiter}) darf von keiner Ausnahme gedeckt sein`);
}

// ---------------------------------------------------------------------------------------------- AC-2

describe('AC-2: Status „fertig“ (Mockup) vs. „Fertig“/„Finished“ (live)', () => {
	const fertig = soll('trip', 'wetter', 'kopf', (e) => e.rolle === 'status' && e.text_de === 'fertig');
	test('DE: Kopf-Status „fertig“ bei live „Fertig“ ⇒ freigegeben mit AC-2', () => {
		istFreigegeben(hin(fertig, ['Trips /', 'GR221 Mallorca', 'Fertig'], 'de'), 2, 'Status „fertig“');
	});
	test('EN: Kopf-Status „finished“ bei live „Finished“ ⇒ freigegeben mit AC-2', () => {
		istFreigegeben(hin(fertig, ['Trips /', 'GR221 Mallorca', 'Finished'], 'en'), 2, 'Status „finished“');
	});
	test('Live „Fertig“/„Finished“ in Zustellung und Etappen ⇒ Ausnahme mit AC-2-Spec, kein Zusatztext', () => {
		for (const reiter of ['zustellung', 'etappen']) {
			keinZusatz(2, 'trip', reiter, ['Fertig'], 'de');
			keinZusatz(2, 'trip', reiter, ['Finished'], 'en');
		}
	});
	test('Fremdtext „Abgeschlossen“ bleibt zusätzlich', () => {
		fremdBleibt('trip', 'zustellung', 'Abgeschlossen', 'de');
	});
});

// ---------------------------------------------------------------------------------------------- AC-3

describe('AC-3: Orts-Vergleich „Entwurf“/„Aktivieren“ (Mockup) vs. aktiv (live)', () => {
	const entwurf = soll('orte', 'wetter', 'kopf', (e) => e.rolle === 'status' && e.i18n_key === 'trip.status.draft');
	const aktivieren = soll('orte', 'wetter', 'kopf', (e) => e.rolle === 'knopf' && e.i18n_key === 'aktionen.kopf.aktivieren');
	test('DE: „Entwurf“ und „Aktivieren“ bei live „Aktiv“ ⇒ freigegeben mit AC-3', () => {
		istFreigegeben(hin(entwurf, ['Orte /', 'Münsterland', 'Aktiv'], 'de'), 3, '„Entwurf“');
		istFreigegeben(hin(aktivieren, ['Orte /', 'Münsterland', 'Aktiv'], 'de'), 3, '„Aktivieren“');
	});
	test('EN: „Draft“ und „Activate“ bei live „Active“ ⇒ freigegeben mit AC-3', () => {
		istFreigegeben(hin(entwurf, ['Locations /', 'Münsterland', 'Active'], 'en'), 3, '„Draft“');
		istFreigegeben(hin(aktivieren, ['Locations /', 'Münsterland', 'Active'], 'en'), 3, '„Activate“');
	});
	test('Live „Aktiv“, „Läuft automatisch …“, „Pausieren“ (DE und EN) ⇒ Ausnahmen mit Spec-Stelle', () => {
		keinZusatz(3, 'orte', 'wetter', ['Aktiv'], 'de');
		keinZusatz(3, 'orte', 'wetter', ['Active'], 'en');
		keinZusatz(
			3,
			'orte',
			'zustellung',
			['Läuft automatisch — unbegrenzt, bis du pausierst. Das Briefing geht zu den konfigurierten Zeiten in die Kanäle.', 'Pausieren'],
			'de'
		);
		keinZusatz(
			3,
			'orte',
			'zustellung',
			['Runs automatically — with no end date until you pause it. The briefing goes out to the channels at the configured times.', 'Pause'],
			'en'
		);
	});
	test('Kebab-Menü: „Aktivieren“/„Activate“ bei live nur „Archivieren …“, „Löschen …“ ⇒ freigegeben mit AC-3', () => {
		const kebab = soll('orte', 'wetter', 'kebab-menue', (e) => e.i18n_key === 'aktionen.kopf.aktivieren');
		istFreigegeben(hin(kebab, ['Archivieren …', 'Löschen …'], 'de'), 3, 'Kebab „Aktivieren“');
		istFreigegeben(hin(kebab, ['Archive …', 'Delete …'], 'en'), 3, 'Kebab „Activate“');
	});
	test('Fremdtexte „Fortsetzen“ und „Läuft manuell“ bleiben zusätzlich', () => {
		fremdBleibt('orte', 'zustellung', 'Fortsetzen', 'de');
		fremdBleibt('orte', 'zustellung', 'Läuft manuell', 'de');
	});
});

// ---------------------------------------------------------------------------------------------- AC-4

describe('AC-4: aria-Beschriftungen Briefing-Zeiten und Stille Stunden', () => {
	for (const ctx of ['trip', 'orte']) {
		const morgen = soll(ctx, 'zustellung', 'briefing-zeiten', (e) => e.text_de === 'Uhrzeit Morgen');
		const abend = soll(ctx, 'zustellung', 'briefing-zeiten', (e) => e.text_de === 'Uhrzeit Abend');
		const von = soll(ctx, 'zustellung', 'stille-stunden', (e) => e.text_de === 'von');
		const bis = soll(ctx, 'zustellung', 'stille-stunden', (e) => e.text_de === 'bis');
		test(`${ctx} DE: „Uhrzeit Morgen/Abend“, „von/bis“ bei live „Uhrzeit Morgen-Briefing“, „Stille Stunden von“ ⇒ freigegeben mit AC-4`, () => {
			const zeiten = ['Uhrzeit Morgen-Briefing', 'Uhrzeit Abend-Briefing'];
			const stille = ['Stille Stunden von', 'Stille Stunden bis'];
			istFreigegeben(hin(morgen, zeiten, 'de'), 4, '„Uhrzeit Morgen“');
			istFreigegeben(hin(abend, zeiten, 'de'), 4, '„Uhrzeit Abend“');
			istFreigegeben(hin(von, stille, 'de'), 4, 'Stille Stunden „von“');
			istFreigegeben(hin(bis, stille, 'de'), 4, 'Stille Stunden „bis“');
		});
		test(`${ctx} EN: EN-Lücke „Uhrzeit Morgen“ und „from/to“ bei live „Quiet hours from“ ⇒ freigegeben mit AC-4`, () => {
			const zeiten = ['Time of the morning briefing', 'Time of the evening briefing'];
			const stille = ['Quiet hours from', 'Quiet hours to'];
			istFreigegeben(hin(morgen, zeiten, 'en'), 4, 'EN-Lücke „Uhrzeit Morgen“');
			istFreigegeben(hin(abend, zeiten, 'en'), 4, 'EN-Lücke „Uhrzeit Abend“');
			istFreigegeben(hin(von, stille, 'en'), 4, 'Stille Stunden „from“');
			istFreigegeben(hin(bis, stille, 'en'), 4, 'Stille Stunden „to“');
		});
		test(`${ctx}: Live-aria-Texte DE und EN ⇒ Ausnahmen mit Spec-Stelle, kein Zusatztext`, () => {
			keinZusatz(4, ctx, 'zustellung', ['Uhrzeit Morgen-Briefing', 'Uhrzeit Abend-Briefing', 'Stille Stunden von', 'Stille Stunden bis'], 'de');
			keinZusatz(4, ctx, 'zustellung', ['Time of the morning briefing', 'Time of the evening briefing', 'Quiet hours from', 'Quiet hours to'], 'en');
		});
	}
	test('Fremdtext „Stille Tage von“ bleibt zusätzlich', () => {
		fremdBleibt('trip', 'zustellung', 'Stille Tage von', 'de');
	});
	test('Daten: kein Besitzer deckt die aria-Texte mehr (nicht mehr per #2795)', () => {
		const aria = new Set([
			'Uhrzeit Morgen-Briefing',
			'Uhrzeit Abend-Briefing',
			'Stille Stunden von',
			'Stille Stunden bis',
			'Time of the morning briefing',
			'Time of the evening briefing',
			'Quiet hours from',
			'Quiet hours to'
		]);
		const besitzer = (JSON.parse(BESITZER_TEXT) as { besitzer: Array<{ text?: string; verweis: string }> }).besitzer;
		const reste = besitzer.filter((b) => b.text !== undefined && aria.has(b.text));
		assert.deepEqual(reste, [], `AC-4: aria-Texte noch per Besitzer gedeckt: ${JSON.stringify(reste)}`);
	});
});

// ---------------------------------------------------------------------------------------------- AC-5

describe('AC-5: Prüfkonto-Adresse im Kanal-Reiter', () => {
	for (const ctx of ['trip', 'orte']) {
		const adresse = soll(ctx, 'zustellung', 'kanaele', (e) => e.text_de.startsWith('bestätigt · ') && !e.text_de.includes('+4'));
		test(`${ctx}: live „bestätigt · gregor-test+pruefkonto@…“ deckt das Soll „bestätigt · henning@…“ (DE und EN)`, () => {
			istGedeckt(hin(adresse, ['bestätigt · gregor-test+pruefkonto@…'], 'de'), 5, 'Prüfkonto-Adresse (DE)');
			istGedeckt(hin(adresse, ['confirmed · gregor-test+pruefkonto@…'], 'en'), 5, 'Prüfkonto-Adresse (EN)');
		});
		test(`${ctx}: live Prüfkonto-Adresse ist kein Zusatztext (DE und EN)`, () => {
			keinZusatz(5, ctx, 'zustellung', ['bestätigt · gregor-test+pruefkonto@…'], 'de');
			keinZusatz(5, ctx, 'zustellung', ['confirmed · gregor-test+pruefkonto@…'], 'en');
		});
	}
	test('fremder Präfix bleibt abweichend: „bestätigt · jemand@…“ und „bestätigt · gregor-test@…“ (ohne +) zusätzlich', () => {
		for (const text of ['bestätigt · jemand@…', 'bestätigt · gregor-test@…', 'bestätigt · henning.gregor-test+x@…']) {
			const z = findeZusaetzliche({ ctx: 'trip', reiter: 'zustellung', texte: [text] }, ELEMENTE, AUSNAHMEN, [], 'de').map((x) => x.text);
			assert.deepEqual(z, [text], `AC-5: fremder Präfix „${text}“ darf nicht gedeckt sein`);
		}
	});
});

// ---------------------------------------------------------------------------------------------- AC-7

describe('AC-7: EN-Lücken — Generator findet den Katalogschlüssel trotz „▾ “-Präfix', () => {
	const katalog = ladeKatalog(join(REPO, 'frontend/src/lib/i18n/messages'));
	const gruppe = (abschnitt: string, ctx = 'trip'): Rohgruppe => ({
		ctx,
		reiter: 'wetter',
		zustand: 'normal',
		segment: null,
		roh: [
			{ abschnitt, rolle: 'knopf', text: '▾ 1 Abweichung' },
			{ abschnitt, rolle: 'knopf', text: '▾ unverändert' }
		]
	});
	for (const abschnitt of ['vorlage', 'kopf']) {
		test(`baueElemente (${abschnitt}): „▾ 1 Abweichung“ und „▾ unverändert“ haben einen EN-Text, keine Lücke`, () => {
			const [abw, unv] = baueElemente([gruppe(abschnitt)], katalog) as ListenElement[];
			assert.equal(abw.text_de, '▾ 1 Abweichung', 'text_de bleibt der Mockup-Text');
			assert.equal(abw.luecke, false, `AC-7: EN-Lücke für „▾ 1 Abweichung“ (${abschnitt}): ${JSON.stringify(abw)}`);
			assert.equal(unv.luecke, false, `AC-7: EN-Lücke für „▾ unverändert“ (${abschnitt}): ${JSON.stringify(unv)}`);
			assert.equal(abw.muster, '▾ {zahl} Abweichung', `AC-7: Muster trägt den Pfeil nicht (${abschnitt}): ${abw.muster}`);
			assert.ok(erwartung(abw, 'en')?.test('▾ 1 change'), `AC-7: EN-Soll trifft live „▾ 1 change“ nicht: ${abw.text_en}`);
			assert.ok(erwartung(unv, 'en')?.test('▾ unchanged'), `AC-7: EN-Soll trifft live „▾ unchanged“ nicht: ${unv.text_en}`);
			assert.ok(erwartung(abw, 'de')?.test('▾ 1 Abweichung'), 'DE-Soll bleibt erfüllt');
			assert.ok(erwartung(unv, 'de')?.test('▾ unverändert'), 'DE-Soll bleibt erfüllt');
		});
	}
	test('elementliste.json (nur über den Generator erzeugt): kein „▾ …“-Eintrag ist EN-Lücke', () => {
		const pfeil = ELEMENTE.filter((e) => e.text_de === '▾ 1 Abweichung' || e.text_de === '▾ unverändert');
		assert.ok(pfeil.length > 0, 'Messaufbau: keine „▾ …“-Einträge');
		const luecken = pfeil.filter((e) => e.luecke || !e.text_en).map((e) => e.id);
		assert.deepEqual(luecken, [], `AC-7: EN-Lücken in elementliste.json: ${luecken.join(', ')}`);
		for (const e of pfeil) {
			const live = e.text_de === '▾ 1 Abweichung' ? '▾ 1 change' : '▾ unchanged';
			assert.ok(erwartung(e, 'en')?.test(live), `AC-7: ${e.id}: EN-Soll trifft „${live}“ nicht (${e.text_en})`);
		}
	});
	test('Meta-Zeile EN (live „23–26 February 2026 · 4 stages · 31.5 km · ↑1,737 m“) ist gedeckt, nicht EN-Lücke', () => {
		const meta = soll('trip', 'wetter', 'kopf', (e) => e.text_de.startsWith('23.–26. Februar 2026'));
		const live = '23–26 February 2026 · 4 stages · 31.5 km · ↑1,737 m';
		istGedeckt(hin(meta, ['Trips /', 'GR221 Mallorca', live], 'en'), 7, 'Meta-Zeile (EN)');
		keinZusatz(7, 'trip', 'wetter', [live], 'en');
	});
	test('Vorlagenname „Mallorca Frühling“ (Eigenname) ist im EN-Lauf gedeckt, nicht EN-Lücke', () => {
		const name = soll('trip', 'wetter', 'vorlage-auswahl', (e) => e.text_de === 'Mallorca Frühling');
		istGedeckt(hin(name, ['Mallorca Frühling'], 'en'), 7, 'Vorlagenname (EN)');
	});
});

// ---------------------------------------------------------------------------------------------- AC-8

describe('AC-8: Übersicht — datenabhängige Versandprotokoll-Texte als Ausnahmen mit Muster', () => {
	for (const ctx of ['trip', 'orte']) {
		test(`${ctx}: Zeitstempel DE („27.11.2026 17:56“, „03.12.2026 06:05“) ⇒ Ausnahme mit Muster, kein Zusatztext`, () => {
			keinZusatz(8, ctx, 'uebersicht', ['27.11.2026 17:56', '03.12.2026 06:05'], 'de');
		});
		test(`${ctx}: Zeitstempel EN („Fri 27 Nov 2026 17:56“, „Thu 3 Dec 2026 06:05“) ⇒ Ausnahme mit Muster, kein Zusatztext`, () => {
			keinZusatz(8, ctx, 'uebersicht', ['Fri 27 Nov 2026 17:56', 'Thu 3 Dec 2026 06:05'], 'en');
		});
		test(`${ctx}: beliebiger Text trifft das Zeitstempel-Muster nicht`, () => {
			fremdBleibt(ctx, 'uebersicht', 'Beliebiger Text ohne Zeitstempel', 'de');
			fremdBleibt(ctx, 'uebersicht', 'Some arbitrary text', 'en');
		});
	}
	// Fix-Loop 1 (Adversary F002): je ctx und Ausnahme ein Beispieltext; jeder ist von GENAU EINER Ausnahme mit
	// Spec-Stelle dieser Spec gedeckt (keine Überdeckung), also macht das Löschen jedes Eintrags diesen Test rot.
	const VERSANDPROTOKOLL: Array<[string, Sprache]> = [
		['Email · Telegram', 'de'],
		['✈', 'de'],
		['·', 'de'],
		['◆', 'de'],
		['Morgen', 'de'],
		['Morning', 'en'],
		['· von Hand', 'de'],
		['· sent manually', 'en'],
		['email, telegram', 'de'],
		['email', 'de'],
		['telegram', 'en'],
		['27.11.2026 17:56', 'de'],
		['Fri 27 Nov 2026 17:56', 'en'],
		['27 Nov 2026', 'en']
	];
	const NUR_ORTE: Array<[string, Sprache]> = [
		['Allgemein', 'de'],
		['General', 'en']
	];
	for (const ctx of ['trip', 'orte']) {
		const faelle = ctx === 'orte' ? [...VERSANDPROTOKOLL, ...NUR_ORTE] : VERSANDPROTOKOLL;
		for (const [text, sprache] of faelle) {
			test(`${ctx}: Übersicht „${text}“ (${sprache}) ⇒ genau eine Ausnahme mit Spec-Stelle AC-8, kein Zusatztext`, () => {
				assert.deepEqual(zusaetzlich(ctx, 'uebersicht', [text], sprache, []), [text], `Messaufbau: „${text}“ ist schon ohne Ausnahme gedeckt`);
				keinZusatz(8, ctx, 'uebersicht', [text], sprache);
				const deckend = AUSNAHMEN_3439.filter((a) => zusaetzlich(ctx, 'uebersicht', [text], sprache, [a]).length === 0);
				assert.equal(deckend.length, 1, `AC-8: „${text}“ (${ctx}) von ${deckend.length} Ausnahmen gedeckt: ${JSON.stringify(deckend)}`);
				assert.ok(deckend[0].spec.endsWith(`${SPEC_DATEI} AC-8`), `AC-8: deckende Ausnahme nennt nicht AC-8: ${deckend[0].spec}`);
			});
		}
		test(`${ctx}: Fremdtexte der Übersicht („Email · SMS“, „Mittag“, „· automatisch“, „27 Nov 1999“) bleiben zusätzlich`, () => {
			for (const text of ['Email · SMS', 'Mittag', '· automatisch', '27 Nov 1999']) fremdBleibt(ctx, 'uebersicht', text, 'de');
		});
	}
	test('trip: „Allgemein“/„General“ sind nur im Orts-Vergleich Ausnahme', () => {
		fremdBleibt('trip', 'uebersicht', 'Allgemein', 'de');
		fremdBleibt('trip', 'uebersicht', 'General', 'en');
	});
	test('trip: Zeile des Versandprotokolls („Morgen“, „· von Hand“, „email, telegram“, „Email · Telegram“; EN) ⇒ Ausnahmen', () => {
		keinZusatz(8, 'trip', 'uebersicht', ['Morgen', '· von Hand', 'email, telegram', 'Email · Telegram'], 'de');
		keinZusatz(8, 'trip', 'uebersicht', ['Morning', '· sent manually', 'email, telegram'], 'en');
	});
});

// ---------------------------------------------------------------------------------------------- AC-9

describe('AC-9: Zusatztexte mit Besitzer #2913 werden Ausnahmen mit Spec-Stelle', () => {
	for (const ctx of ['trip', 'orte']) {
		test(`${ctx}: „Gespeichert“/„Saved“, „−“, „Aktiv“/„Active“ ⇒ Ausnahmen mit Spec-Stelle, kein Zusatztext`, () => {
			keinZusatz(9, ctx, 'wetter', ['Gespeichert', '−', 'Aktiv'], 'de');
			keinZusatz(9, ctx, 'wetter', ['Saved', '−', 'Active'], 'en');
			keinZusatz(9, ctx, 'zustellung', ['Gespeichert'], 'de');
			keinZusatz(9, ctx, 'zustellung', ['Saved'], 'en');
		});
	}
	test('Fremdtexte „Nicht gespeichert“ und „+“ bleiben zusätzlich', () => {
		fremdBleibt('trip', 'wetter', 'Nicht gespeichert', 'de');
		fremdBleibt('trip', 'wetter', '+', 'de');
	});
});

// ------------------------------------------------------------------------------------- AC-9 / AC-10 Daten

describe('AC-9/AC-10: Daten-Invarianten der Besitzer-, Ausnahmen- und Freigabe-Datei', () => {
	const besitzer = (JSON.parse(BESITZER_TEXT) as { besitzer: Array<{ verweis: string; text?: string; id?: string }> }).besitzer;
	const acDerSpec = new Set([...SPEC_TEXT.matchAll(/\*\*AC-(\d+):\*\*/g)].map((m) => Number(m[1])));
	// Geschlossene Issues laut Kontext docs/context/feat-3439-abgleich-freigaben.md (Abschnitt Besitzer-Datei).
	const GESCHLOSSEN = ['#2796', '#3438', '#3258', '#3419', '#3151', '#3436'];

	test('Messaufbau: die Spec hat AC-1 bis AC-11', () => {
		for (let n = 1; n <= 11; n++) assert.ok(acDerSpec.has(n), `AC-${n} fehlt in ${SPEC_DATEI}`);
	});
	test('AC-9: kein Besitzer-Eintrag verweist auf #2913 (auch nicht auf eine Scheibe #2913-…)', () => {
		const reste = besitzer.filter((b) => /^#2913(?:-|$)/.test(b.verweis.trim()));
		assert.deepEqual(reste.length, 0, `AC-9: ${reste.length} Besitzer verweisen noch auf #2913: ${JSON.stringify(reste.slice(0, 5))}`);
	});
	test('AC-10: kein Besitzer-Eintrag verweist auf ein geschlossenes Issue', () => {
		const reste = besitzer.filter((b) => GESCHLOSSEN.includes(b.verweis.trim()));
		assert.deepEqual(reste.length, 0, `AC-10: ${reste.length} Besitzer mit geschlossenem Verweis: ${JSON.stringify(reste.slice(0, 5))}`);
	});
	test('AC-9/AC-10: jede Spec-Angabe auf diese Spec nennt eine existierende AC', () => {
		const angaben = [...FREIGABEN.map((f) => f.spec), ...AUSNAHMEN.map((a) => a.spec)].filter((s) => s.includes(SPEC_DATEI));
		for (const s of angaben) {
			const m = s.match(new RegExp(`docs/specs/modules/${SPEC_DATEI.replace('.', '\\.')} AC-(\\d+)$`));
			assert.ok(m, `Spec-Angabe ohne „docs/specs/modules/${SPEC_DATEI} AC-n“: „${s}“`);
			assert.ok(acDerSpec.has(Number(m[1])), `Spec-Angabe nennt AC-${m[1]}, die es in der Spec nicht gibt`);
		}
	});
	test('AC-2/3/4/9: Freigaben bzw. Ausnahmen mit Spec-Stelle dieser Spec sind vorhanden', () => {
		const freigabeAc = new Set(FREIGABEN.filter((f) => f.spec.includes(SPEC_DATEI)).map((f) => f.spec.split('AC-').pop()));
		const ausnahmeAc = new Set(AUSNAHMEN_3439.map((a) => a.spec.split('AC-').pop()));
		for (const n of ['2', '3', '4']) assert.ok(freigabeAc.has(n), `AC-${n}: keine Freigabe mit „${SPEC_DATEI} AC-${n}“`);
		for (const n of ['2', '3', '4', '8', '9']) assert.ok(ausnahmeAc.has(n), `AC-${n}: keine Ausnahme mit „${SPEC_DATEI} AC-${n}“`);
	});
	test('AC-10: Besitzer-Datei bleibt gültig lesbar (Elementliste-IDs und Verweise)', () => {
		assert.doesNotThrow(() => leseBesitzer(BESITZER_TEXT, ELEMENTE));
		assert.doesNotThrow(() => leseAusnahmen(BESITZER_TEXT));
	});
});
