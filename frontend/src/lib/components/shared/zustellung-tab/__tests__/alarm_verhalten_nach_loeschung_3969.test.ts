// Issue #3969, AC-4 (Spec docs/specs/modules/rework_3969_alarme_baustein_loeschen.md): Verhalten, das bisher nur
// Tests des alten Alarme-Bausteins nebenbei absicherten, geprüft an der lebenden Stelle, dem Reiter Zustellung
// (Trip und Orts-Vergleich, EIN Code):
//   - Premium-SMS: die gesperrte Zeile nennt den Grund in der Sprache des Nutzers, die übrigen Kanäle bleiben
//     bedienbar (vorher alarme_tab_sprache AC-5, alarme_tab_premium_sms_channel_row_render AC-5/AC-13),
//   - Speicher-Nutzlast ohne Anzeige-Texte, in beiden Sprachen gleich (vorher alarme_tab_sprache AC-4),
//   - Mindest-Ruhezeit am Feld `zustellung-cooldown` selbst: die am Feld hängenden Handler nehmen erst ab
//     15 Minuten an (vorher ruhezeit_mindestwert_3720, Teil AlertCooldownCard),
//   - Stille Stunden nennen, wann die gesammelten Alarme kommen (vorher alarme_tab_quiet_hours_zone_hinweis).
//
// Server-Render der ECHTEN Organismen und Auswertung der ECHTEN Attribut-Ausdrücke, gespeist aus dem echten Modell.
//
//   cd frontend && npm test -- src/lib/components/shared/zustellung-tab/__tests__/alarm_verhalten_nach_loeschung_3969.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
import { locale } from '../../../../i18n/index.ts';
import { attributAusdruck, findeKomponenten, umgebungFuer, werte, type Knoten } from '../../__tests__/svelteInstanzPruefstand.ts';
import { dringlichkeitZelle, kanalStatus, standAusPreset, standAusTrip, type Kontext, type ZustellungStand } from '../zustellungModell.ts';
import { zustellungNutzlast } from '../zustellungSpeicherung.ts';
import { KANAELE, presetVoll, profilAllesVerbunden, profilMit, tripVoll, type Json } from './zustellungTabDaten.ts';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../../../../..');
const ORGANISMEN = path.join(FRONTEND, 'src', 'lib', 'components', 'organisms', 'zustellung-tab');
register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);
const { render } = await import('svelte/server');
afterEach(() => locale.set('de'));

const STAND: Record<Kontext, () => ZustellungStand> = {
	route: () => standAusTrip(tripVoll()),
	vergleich: () => standAusPreset(presetVoll())
};
const KONTEXTE = ['route', 'vergleich'] as const;

async function html(datei: string, props: Json): Promise<string> {
	const K = (await import(pathToFileURL(path.join(ORGANISMEN, datei)).href)).default;
	return render(K, { props }).body.replace(/<!--[\s\S]*?-->/g, '');
}
const text = (h: string) => h.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const zeile = (h: string, kanal: string) => h.match(new RegExp(`<tr[^>]*data-testid="zustellung-kanal-${kanal}"[\\s\\S]*?</tr>`))?.[0] ?? '';
const oeffner = (h: string, testid: string) => h.match(new RegExp(`<[a-z]+\\b[^>]*data-testid="${testid}"[^>]*>`))?.[0] ?? '';

/** Grund der Sperre, wie er in der Zeile steht (ohne Konto-Link). */
const hinweis = (z: string) => text(z.match(/data-testid="zustellung-kanal-premium_sms-hinweis"[^>]*>\s*<span[^>]*>([\s\S]*?)<\/span>/)?.[1] ?? '');

describe('#3969 AC-4: Premium-SMS-Sperre in der Kanal-Tabelle', () => {
	const FAELLE: [string, Json, string, string][] = [
		['Tarif unter Premium', profilMit({ tier: 'standard', premium_sms_allowed: false }), 'Premium-SMS ab Level Premium verfügbar', 'Premium SMS is available from the Premium level'],
		['Tarif unbekannt', profilMit({ premium_sms_allowed: undefined }), 'Tarif wird geprüft', 'Checking your level']
	];
	for (const context of KONTEXTE) {
		for (const [fall, profil, de, en] of FAELLE) {
			test(`${context}, ${fall}: kein Alarm-Schalter, Grund in DE und EN, übrige Kanäle bedienbar`, async () => {
				for (const [lang, soll] of [['de', de], ['en', en]] as const) {
					locale.set(lang);
					const h = await html('KanalTabelle.svelte', { stand: STAND[context](), status: kanalStatus(profil), onaendern: () => {} });
					const premium = zeile(h, 'premium_sms');
					assert.ok(hinweis(premium).startsWith(soll), `${lang}: „${hinweis(premium)}“`);
					assert.ok(oeffner(premium, 'zustellung-kanal-premium_sms-alarm-gesperrt'), `${lang}: Alarm-Zelle nicht gesperrt`);
					assert.equal(oeffner(premium, 'zustellung-kanal-premium_sms-alarm'), '', `${lang}: Alarm-Schalter trotz Sperre`);
					for (const k of ['email', 'telegram', 'sms']) {
						const schalter = oeffner(zeile(h, k), `zustellung-kanal-${k}-alarm`);
						assert.ok(schalter, `${lang}: Alarm-Schalter ${k} fehlt`);
						assert.doesNotMatch(schalter, /aria-disabled="true"|\sdisabled\b/, `${lang}: ${k} von der Tarif-Sperre betroffen`);
					}
				}
			});
		}
	}
});

describe('#3969 AC-4: Speicher-Nutzlast in beiden Sprachen gleich, ohne Anzeige-Texte', () => {
	for (const context of KONTEXTE) {
		test(`${context}: jede Dringlichkeits-Option über die echte Anzeige gewählt`, () => {
			const nutzlastIn = (lang: 'de' | 'en') => {
				locale.set(lang);
				const vorher = STAND[context]();
				const status = kanalStatus(profilAllesVerbunden());
				const alleAn = { email: true, telegram: true, sms: true, premium_sms: true };
				const beschriftung: string[] = [];
				const nutzlasten = [0, 1, 2].map((i) => {
					const jetzt: ZustellungStand = { ...vorher, alarme: alleAn, stilleAn: true, stilleVon: '21:15', stilleBis: '07:45', cooldown: 50, dringlichkeit: { ...vorher.dringlichkeit } };
					for (const k of KANAELE) {
						const zelle = dringlichkeitZelle(k, jetzt, status);
						assert.equal(zelle.art, 'segment', `Messaufbau: ${k} ohne Auswahl`);
						if (zelle.art !== 'segment') continue;
						beschriftung.push(zelle.optionen[i].text);
						jetzt.dringlichkeit[k] = zelle.optionen[i].wert;
					}
					return zustellungNutzlast(context, vorher, jetzt);
				});
				return { nutzlasten, beschriftung };
			};
			const de = nutzlastIn('de');
			const en = nutzlastIn('en');
			assert.notDeepEqual(en.beschriftung, de.beschriftung, 'Messaufbau: die Anzeige wechselt die Sprache nicht');
			assert.deepEqual(en.nutzlasten, de.nutzlasten);
			for (const [i, stufe] of ['LOW', 'MODERATE', 'HIGH'].entries())
				assert.deepEqual(new Set(Object.values(de.nutzlasten[i].alarme?.alert_channel_thresholds as Json)), new Set([stufe]));
		});
	}
});

describe('#3969 AC-4: Mindest-Ruhezeit am Feld zustellung-cooldown', () => {
	/** Das Eingabefeld mit den Handlern, die im Markup wirklich daran hängen. */
	async function feld() {
		const gemeldet: Knoten[] = [];
		const stand = { ...STAND.route(), cooldown: 30 };
		const { ast, quelle, u } = await umgebungFuer(path.join(ORGANISMEN, 'StilleStunden.svelte'), { stand, onaendern: (n: Knoten) => gemeldet.push(n) }, { jsAlsTs: true });
		const eingabe = findeKomponenten(ast, 'Input').filter((k) =>
			(k.attributes as Knoten[]).some((a) => a.name === 'data-testid' && Array.isArray(a.value) && a.value[0]?.data === 'zustellung-cooldown')
		);
		assert.equal(eingabe.length, 1, 'Messaufbau: genau ein Feld zustellung-cooldown');
		const handler = (name: string) => {
			const ausdruck = attributAusdruck(eingabe[0], quelle, name);
			assert.ok(ausdruck, `Feld ohne ${name}`);
			return werte(ausdruck, u) as (e: Knoten) => void;
		};
		return { gemeldet, tippen: handler('oninput'), verlassen: handler('onchange') };
	}

	for (const wert of ['14', '0', '']) {
		test(`„${wert}“ getippt und verlassen: nichts gemeldet, Feld zurück auf 30`, async () => {
			const { gemeldet, tippen, verlassen } = await feld();
			const f = { value: wert };
			tippen({ currentTarget: f, target: f });
			verlassen({ currentTarget: f, target: f });
			assert.deepEqual(gemeldet, []);
			assert.equal(f.value, '30');
		});
	}

	test('15 getippt: sofort als neuer Stand gemeldet', async () => {
		const { gemeldet, tippen } = await feld();
		const f = { value: '15' };
		tippen({ currentTarget: f, target: f });
		assert.deepEqual(gemeldet.map((s) => s.cooldown), [15]);
	});

	test('das Feld trägt die Untergrenze 15 auch im Browser (min)', async () => {
		const h = await html('StilleStunden.svelte', { stand: STAND.vergleich(), onaendern: () => {} });
		assert.match(oeffner(h, 'zustellung-cooldown'), /\smin="15"/);
	});
});

describe('#3969 AC-4: Stille Stunden nennen, wann die Alarme kommen', () => {
	for (const [lang, soll] of [['de', 'keine Alarme, sie kommen mit dem nächsten Morgen-Briefing'], ['en', 'no alerts, they come with the next morning briefing']] as const) {
		test(lang, async () => {
			locale.set(lang);
			const h = await html('StilleStunden.svelte', { stand: STAND.route(), onaendern: () => {} });
			assert.equal(text(h.match(/data-testid="zustellung-stille-unterzeile"[^>]*>([\s\S]*?)<\/small>/)?.[1] ?? ''), soll);
		});
	}
});
