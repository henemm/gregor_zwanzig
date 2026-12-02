// E2E — Issue #2347 S3a (Epic #2345, Etappe P6): der Reiter „Wetter-Metriken"
// (geteilter WetterMetrikenVersandPanel → WeatherMetricsTab) speichert SELBST —
// EINE Zusicherung für BEIDE Hubs (Trip und Ortsvergleich) per Schleife über
// HUB_KINDS. Selektoren je kind aus der Tabelle MS_SEL (Spec Befund 2).
//
// Spec: docs/specs/modules/feat_2347_s3a_paritaets_e2e.md § AC-5 (MS-1..MS-7)
//
// Ersetzt compare-wetter-metriken-speichert-selbst.spec.ts (#2276 S4, nur Vergleich):
//   AC-1 Checkbox → ein PUT              → MS-1 (je kind)
//   AC-2 Metrik + Stundenverlauf, 1 PUT  → MS-2 (nur vergleich, compare-eigen)
//   AC-5 Amtliche Warnungen              → MS-3 (je kind)
//   AC-6 Reiterwechsel → Alarme          → MS-4 (je kind)
//   AC-7 412 → „Nochmal speichern"       → MS-5 (je kind)
//   #2375 Roundtrip Leerauswahl          → MS-6 (je kind)
//   AC-12 übrige Einstellungen bleiben   → MS-7 (je kind; in der Spec-Zuordnung
//                                           nicht eigens benannt, 1:1 übernommen)
//   #3079 AC-3 Katalog verzögert, Reiter-
//         wechsel → kein PUT                → MS-8 (je kind; Ersatz für #1373-Staging-Spec)
//   #3079 AC-4 PUT 500 → Chip „error", keine
//         Rücknahme, nächste Änderung trägt
//         beide                             → MS-9 (je kind; Ersatz für #1350/#1373)
//
// Speicherweg je kind: der Vergleich schreibt EINEN PUT auf das Preset. Der Trip
// schreibt die Metrik-Auswahl auf `/api/trips/{id}/weather-config` und danach den
// Trip-Rumpf (report_config, official_alerts_enabled) auf `/api/trips/{id}`
// (tripSpeicherung.ts baueWetterMetrikenSpeicherung). „Genau ein PUT" gilt
// deshalb JE RESSOURCE: Objekt-Pfad genau 1, beim Trip zusätzlich `weather-config`
// genau 1 (Tabelle `nebenPfad`).
//
// AC-7 speichert ZUERST selbst, bevor es den Konflikt provoziert (Fall „Konflikt
// NACH einer eigenen Speicherung", ETag aus der PUT-Antwort); der Fall „erster PUT
// nach dem Laden" steht in hub-wertebereiche-speichert-selbst.spec.ts WS-4.
//
// Kein fester Schlaf: Stabilitätsfenster per expect.poll (≥ alte 1,2-s-Nachfrist).
// Läuft im isolierten CI-Stack (frontend/e2e/ci-stack.sh), Anmeldung über den
// storageState aus global.setup.ts. Wegwerf-Objekte E2E-GZ-, Aufräumen im finally.
// #2794 Teil 3 (Spec feat_2794_s3a_teil3_wetter.md §4, „Datenfluss und Speicherwege"): der Reiter
// Wetter ist jetzt `WetterTab` (testid `wetter-tab`, Vertrag WT in s3a2794-teil3.helpers.ts). Die
// Zusicherungen MS-1..MS-7 gelten unverändert für den neuen Träger: die Metrik-Geste ist „−" an der
// Metrik-Zeile (AC-19), der Amtliche-Warnungen-Schalter ist `wetter-warnungen-schalter` (AC-20). Der
// Speicherweg bleibt je kind derselbe (Trip: weather-config + Trip-Rumpf, Vergleich: EIN PUT).
// Der Vergleich wird im Neuformat `active_metrics: [{metric_id, aggregation}]` geseedet (Katalog-
// Kennungen, die der Reiter liest).

import { test, expect, type Locator, type Page, type Request } from '@playwright/test';
import { HUB_KINDS, HUB_SEL, hubApiPath, openHub, seedHub, type HubKind } from './helpers';
import { WT, auswahlImStand, oeffneWetter } from './s3a2794-teil3.helpers';

type Stand = Record<string, unknown>;
const dc = (body: Stand) => (body.display_config as Stand | undefined) ?? {};
type TripMetrik = { metric_id: string; enabled?: boolean };

/** Die einzige geseedete Metrik (Katalog-Kennung, beide Kontexte). */
const METRIK = 'snow_depth';

const MS_SEL: Record<
	HubKind,
	{
		seed: Record<string, unknown>;
		/** Ist die Metrik im gespeicherten Stand gewählt? */
		gewaehlt: (s: Stand) => boolean;
		/** Pfad, auf dem die Metrik-Auswahl gesendet wird, und ihre Auswahl im Rumpf. */
		auswahlPfad: (pfad: string) => string;
		auswahlImRumpf: (rumpf: Stand) => unknown[];
		auswahlImStand: (s: Stand) => unknown[];
		/** weitere Ressource desselben Speichervorgangs (Trip: weather-config). */
		nebenPfad: ((pfad: string) => string) | null;
		obenEigen: Set<string>;
		dcEigen: Set<string>;
		/** Objekte oben, von denen der Reiter nur EINIGE Schlüssel besitzt (MS-7). */
		teilEigen: Record<string, Set<string>>;
		alarm: (page: Page) => Locator;
		alarmWert: (s: Stand) => unknown;
		alarmNeu: boolean;
		/** 412: lädt der Reiter das Abo neu (Vergleich, Spec Datenfluss „Konflikt") oder behält er die Eingabe (Trip)? */
		konfliktLaedtNeu: boolean;
	}
> = {
	route: {
		seed: {
			official_alerts_enabled: true,
			official_warnings: { enabled: true },
			display_config: { metrics: [{ metric_id: METRIK, enabled: true, bucket: 'primary', order: 0 }] },
			// vollständig (seedHub ersetzt report_config flach): Versand-Startwerte aus
			// seedHub + zwei Eigenschlüssel des Reiters mit NICHT-Startwerten, damit
			// MS-7 bewacht, dass ein gespeicherter Wert nicht vom Startwert überschrieben wird.
			report_config: {
				enabled: true,
				morning_enabled: true,
				evening_enabled: false,
				morning_time: '06:00:00',
				evening_time: '18:00:00',
				show_stage_stats: false,
				email_format: 'compact'
			}
		},
		gewaehlt: (s) => auswahlImStand('route', s).includes(METRIK),
		auswahlPfad: (pfad) => `${pfad}/weather-config`,
		auswahlImRumpf: (r) => ((r.metrics as TripMetrik[] | undefined) ?? []).filter((m) => m.enabled).map((m) => m.metric_id),
		auswahlImStand: (s) =>
			((dc(s).metrics as TripMetrik[] | undefined) ?? []).filter((m) => m.enabled).map((m) => m.metric_id),
		nebenPfad: (pfad) => `${pfad}/weather-config`,
		// alert_rules leitet der Server aus der Metrik-Auswahl ab (#850,
		// weather_config_701_test.go TestPutTripWeatherConfig_SyncsAlertRules).
		obenEigen: new Set(['display_config', 'updated_at', 'etag', 'alert_rules']),
		// Eigenschlüssel des Reiters Wetter in display_config (Spec Datenfluss: `ampel`, `metrics`).
		dcEigen: new Set(['metrics', 'ampel']),
		// Der Trip-Rumpf des Reiters trägt report_config mit dem Tagesfenster (Spec Datenfluss,
		// AC-21). Alle ÜBRIGEN report_config-Schlüssel (Versand: enabled, Uhrzeiten, …) müssen
		// unverändert bleiben.
		teilEigen: {
			report_config: new Set(['day_window_start_hour', 'day_window_end_hour'])
		},
		alarm: (page) =>
			page.locator('[data-testid="zustellung-tab"]:visible [data-testid="zustellung-stille-schalter"]').first(),
		// #2795 S3b 1b: Alarm-Geste im Reiter Zustellung ist der Schalter „Stille Stunden“ (role=switch).
		alarmWert: (s) => Boolean(s.alert_quiet_from) && Boolean(s.alert_quiet_to),
		alarmNeu: true,
		konfliktLaedtNeu: false
	},
	vergleich: {
		seed: {
			// beide Warn-Felder gleich (AC-20: der Reiter schreibt sie immer gleich; auseinanderlaufende
			// Altfelder prüft s3a2794-teil3-karten), damit MS-7 sie streng als unverändert prüft.
			official_alerts_enabled: true,
			official_warnings: { enabled: true },
			radar_alert_enabled: false,
			send_telegram: true,
			send_sms: false,
			alert_cooldown_minutes: 45,
			hourly_enabled: true,
			day_window_start_hour: 4,
			day_window_end_hour: 19,
			corridors: [{ metric: 'snow_depth_cm', range: [30, 200], notify: false, mark: true }],
			display_config: {
				ideal_ranges: { snow_depth_cm: { min: 30, max: 200 } },
				active_metrics: [{ metric_id: METRIK, aggregation: 'max' }],
				telegram_style: 'kurzform'
			}
		},
		gewaehlt: (s) => auswahlImStand('vergleich', s).includes(METRIK),
		auswahlPfad: (pfad) => pfad,
		auswahlImRumpf: (r) => ((dc(r).active_metrics as Array<{ metric_id: string }> | undefined) ?? []).map((m) => m.metric_id),
		auswahlImStand: (s) => auswahlImStand('vergleich', s),
		nebenPfad: null,
		// Top-level schreibt der Reiter Warn-Felder, Radar und Tagesfenster mit ihren Werten mit
		// (Spec Datenfluss); unverändert gelassen müssen sie gleich bleiben — darum NICHT eigen.
		obenEigen: new Set(['display_config', 'updated_at', 'etag']),
		dcEigen: new Set(['active_metrics', 'ampel']),
		teilEigen: {},
		alarm: (page) => page.locator('[data-testid="zustellung-tab"]:visible [data-testid="zustellung-stille-schalter"]').first(),
		// #2795 S3b 1b: Alarm-Geste im Reiter Zustellung ist der Schalter „Stille Stunden“ (role=switch).
		alarmWert: (s) => Boolean(s.alert_quiet_from) && Boolean(s.alert_quiet_to),
		alarmNeu: true,
		konfliktLaedtNeu: true
	}
};

/** Zählt die PUTs auf genau diesen Pfad (abgeschickt bzw. beantwortet). */
function zaehlePuts(page: Page, pfad: string): { puts: Request[]; beantwortet: Request[] } {
	const puts: Request[] = [];
	const beantwortet: Request[] = [];
	const trifft = (r: Request) => r.method() === 'PUT' && new URL(r.url()).pathname === pfad;
	page.on('request', (r) => {
		if (trifft(r)) puts.push(r);
	});
	page.on('requestfinished', (r) => {
		if (trifft(r)) beantwortet.push(r);
	});
	return { puts, beantwortet };
}

/** Stabilitätsfenster statt festem Schlaf: `lies()` muss `ms` lang `soll` liefern. */
async function bleibtBei(lies: () => number, soll: number, ms: number, message: string): Promise<void> {
	let seit = 0;
	await expect
		.poll(
			() => {
				const n = lies();
				if (n !== soll) {
					seit = 0;
					return n;
				}
				seit ||= Date.now();
				return Date.now() - seit >= ms ? 'stabil' : n;
			},
			{ message, timeout: ms + 8_000, intervals: [200] }
		)
		.toBe('stabil');
}

async function stand(page: Page, kind: HubKind, id: string): Promise<Stand> {
	const res = await page.request.get(hubApiPath(kind, id));
	expect(res.ok(), `GET ${hubApiPath(kind, id)} HTTP ${res.status()}`).toBeTruthy();
	return (await res.json()) as Stand;
}

const anzeige = (page: Page) => page.locator('[data-testid="save-indicator"]');
/** Amtliche-Warnungen-Schalter des Reiters Wetter (role=switch, aria-checked; AC-20). */
const amtlich = (tab: Locator) => tab.getByTestId(WT.warnungen);
/** Metrik-Geste „−" an der Zeile (AC-19) — nimmt die Metrik aus dem Briefing. */
const metrik = (tab: Locator) => tab.getByTestId(WT.entfernen(METRIK));
/** Zeigt der Reiter die Metrik als gewählt (eigene Zeile) bzw. nicht (keine Zeile)? */
async function erwarteGewaehlt(tab: Locator, an: boolean, message?: string): Promise<void> {
	await expect(tab.getByTestId(WT.zeile(METRIK)), message).toHaveCount(an ? 1 : 0, { timeout: 10_000 });
}

async function oeffneWetterMetriken(page: Page, kind: HubKind, id: string): Promise<Locator> {
	// #2794 Teil 3: Metrik-Auswahl und amtliche Warnungen im Reiter Wetter (WetterTab).
	const tab = await oeffneWetter(page, kind, id);
	await expect(metrik(tab)).toBeVisible({ timeout: 10_000 });
	return tab;
}

/** Sichtbarer Reiter Wetter (ohne auf das Ende des Ladens zu warten — MS-8 hält den Katalog zurück). */
const wetterReiter = (page: Page, kind: HubKind): Locator =>
	page.locator(`[data-testid="${HUB_SEL[kind].panel}-wetter"]:visible`).first().getByTestId(WT.tab);

/** Katalog-Abrufe des Reiters: Metrik-Katalog, beim Vergleich zusätzlich der Vergleichs-Katalog
 *  (Matcher wie s3a2794-teil3-laden.spec.ts `istKatalog`). */
const KATALOG_PFADE: Record<HubKind, Set<string>> = {
	route: new Set(['/api/metrics']),
	vergleich: new Set(['/api/metrics', '/api/compare/metrics'])
};

for (const kind of HUB_KINDS) {
	const sel = HUB_SEL[kind];
	const ms = MS_SEL[kind];

	test.describe(`Hub · Wetter-Metriken speichert selbst (${kind})`, () => {
		test.beforeEach(async ({ page }) => {
			await page.setViewportSize({ width: 1280, height: 900 });
		});

		// MS-1 (Alt AC-1) — fängt: Doppel-Commit (zwei Speicherwege) ⇒ zwei PUTs.
		test(`MS-1 (${kind}): eine Metrik umschalten → genau EIN PUT je Ressource, danach „Gespeichert"`, async ({ page }) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			try {
				const pfad = hubApiPath(kind, hub.id);
				const { puts, beantwortet } = zaehlePuts(page, pfad);
				const neben = ms.nebenPfad ? zaehlePuts(page, ms.nebenPfad(pfad)) : null;
				const tab = await oeffneWetterMetriken(page, kind, hub.id);
				expect(puts.length, 'Vorbedingung: das Öffnen des Reiters speichert nichts').toBe(0);
				await erwarteGewaehlt(tab, true, 'Vorbedingung: die geseedete Metrik ist gewählt');

				await metrik(tab).click();

				await expect.poll(() => beantwortet.length, { timeout: 10_000 }).toBeGreaterThanOrEqual(1);
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });
				await expect(anzeige(page)).toContainText('Gespeichert');
				await bleibtBei(() => puts.length, 1, 1_200, 'genau EIN PUT für eine Geste — historisch bis zu zwei (Wetter-Metriken + Layout)');
				if (neben) expect(neben.puts.length, 'genau EIN PUT auf die Neben-Ressource (weather-config)').toBe(1);
				expect(ms.gewaehlt(await stand(page, kind, hub.id)), 'die Abwahl ist gespeichert').toBe(false);
			} finally {
				await hub.aufraeumen();
			}
		});

		// MS-2 (Alt AC-2) — nur vergleich (compare-eigen): der Stundenverlauf-Schalter
		// `compare-layout-hourly-enabled-toggle` ist eine Layout-Option des
		// Vergleichs-Mailtemplates (WeatherMetricsTab.svelte, nur im
		// Vergleichs-Zweig); der Trip-Reiter hat keine zweite Datendomäne dieser Art.
		// #2794 S3a: die Metrikauswahl steht im Reiter Wetter, der Stundenverlauf im
		// Reiter Zustellung. Beide Domänen teilen weiter EINEN Speicherplatz; der
		// Reiterwechsel flusht die Metrik-Änderung (ein PUT), der Schalter schreibt den
		// zweiten. Zusicherung unverändert: keine Domäne überschreibt die andere.
		// #3154 (#3122 B3b, Spec feat_3122_was_steht_wo.md Teil B Nr. 14): der Stundenverlauf-Schalter steht
		// nicht mehr im Reiter Zustellung, sondern in der Karte „Was steht wo“ im selben Reiter Wetter
		// (eigener Speicher-Besitzer 'was-steht-wo-schalter'). Zusicherung unverändert.
		if (kind === 'vergleich') {
			test(`MS-2 (${kind}): Metrikauswahl (Wetter), sofort Stundenverlauf-Schalter (Karte) → BEIDE Änderungen gespeichert, je ein PUT`, async ({
				page
			}) => {
				const hub = await seedHub(page.request, kind, { extra: ms.seed });
				try {
					const { puts, beantwortet } = zaehlePuts(page, hubApiPath(kind, hub.id));
					const tab = await oeffneWetterMetriken(page, kind, hub.id);

					// Domäne A: Metrikauswahl
					await metrik(tab).click();
					// Domäne B: Stundenverlauf-Schalter — sofort, innerhalb des Entprell-Fensters, in der Karte
					await page.locator('[data-testid="was-steht-wo"]:visible [data-testid="was-steht-wo-stundenverlauf"]').click();

					await expect.poll(() => beantwortet.length, { timeout: 10_000 }).toBeGreaterThanOrEqual(2);
					await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });
					await bleibtBei(() => puts.length, 2, 1_200, 'Metrikauswahl + Schalter: genau zwei PUTs, kein Doppel-Commit');

					const s = await stand(page, kind, hub.id);
					expect(ms.gewaehlt(s), 'die Metrikauswahl-Änderung darf vom Layout-Bubble nicht überschrieben werden').toBe(false);
					expect(s.hourly_enabled, 'die Stundenverlauf-Schalter-Änderung muss gespeichert sein').toBe(false);
				} finally {
					await hub.aufraeumen();
				}
			});
		}

		// MS-3 (Alt AC-5) — fängt: der reaktive Ersatzweg für den
		// Amtliche-Warnungen-Schalter fehlt ⇒ kein PUT.
		test(`MS-3 (${kind}): Amtliche-Warnungen-Schalter (keine Ziehgeste) → trotzdem gespeichert, überlebt Neuladen`, async ({
			page
		}) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			try {
				const { beantwortet } = zaehlePuts(page, hubApiPath(kind, hub.id));
				const tab = await oeffneWetterMetriken(page, kind, hub.id);
				await expect(amtlich(tab), 'Vorbedingung: geseedet mit Amtlichen Warnungen an').toBeChecked();

				await amtlich(tab).click();

				await expect.poll(() => beantwortet.length, { timeout: 10_000 }).toBeGreaterThanOrEqual(1);
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });
				const s = await stand(page, kind, hub.id);
				expect(s.official_alerts_enabled, 'der Schalter (ohne Ziehgeste) muss gespeichert sein').toBe(false);

				const neu = await oeffneWetterMetriken(page, kind, hub.id);
				await expect(amtlich(neu), 'der Schalter-Stand überlebt das Neuladen').not.toBeChecked();
			} finally {
				await hub.aufraeumen();
			}
		});

		// MS-4 (Alt AC-6) — fängt: 'wetter-metriken' fehlt im Flush-Guard ⇒ der
		// Alarm-Vorgang verdrängt die Wetter-Metriken-Änderung.
		test(`MS-4 (${kind}): Wetter-Metriken ändern, sofort zu „Zustellung", dort Alarm ändern → BEIDE Änderungen gespeichert`, async ({
			page
		}) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			try {
				const { beantwortet } = zaehlePuts(page, hubApiPath(kind, hub.id));
				const tab = await oeffneWetterMetriken(page, kind, hub.id);

				await metrik(tab).click();
				// sofort, innerhalb des Entprell-Fensters, den Reiter wechseln
				// #2794 S3a: die Alarme stehen im Reiter Zustellung.
				await page.locator(`[data-testid="${sel.reiter}-zustellung"]:visible`).click();
				await expect(page.locator('[data-testid="zustellung-tab"]:visible [data-testid="zustellung-stille-schalter"]').first()).toBeVisible({ timeout: 10_000 });
				expect(beantwortet.length, 'die Wetter-Metriken-Änderung war beim Reiterwechsel noch nicht gesendet').toBeGreaterThanOrEqual(1);

				await ms.alarm(page).click();
				await expect(ms.alarm(page)).toBeChecked({ checked: ms.alarmNeu });

				await expect.poll(() => beantwortet.length, { timeout: 10_000 }).toBe(2);
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });

				const s = await stand(page, kind, hub.id);
				expect(ms.gewaehlt(s), 'die Wetter-Metriken-Änderung ging beim Reiterwechsel verloren').toBe(false);
				expect(ms.alarmWert(s)).toBe(ms.alarmNeu);
			} finally {
				await hub.aufraeumen();
			}
		});

		// MS-5 (Alt AC-7) — fängt: 412 als generischer Fehler bzw. Rücknahme bei 412.
		// Der Speichervorgang besteht beim Trip aus ZWEI PUTs (weather-config, dann
		// Trip), beim Vergleich aus einem. Gezählt wird deshalb EIN geordnetes
		// Protokoll über alle Ressourcen des Speichervorgangs: der Konflikt bricht den
		// Vorgang beim ERSTEN PUT des Vorgangs ab (Trip: weather-config, Vergleich: das
		// Preset — unten als Zusicherung geprüft), die Wiederholung sendet den ganzen
		// Vorgang erneut.
		test(`MS-5 (${kind}): fremde Änderung dazwischen → „Nochmal speichern" → gespeichert, Wert bleibt, fremder Name bleibt`, async ({
			page
		}) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			try {
				const pfad = hubApiPath(kind, hub.id);
				const pfade = new Set([pfad, ...(ms.nebenPfad ? [ms.nebenPfad(pfad)] : [])]);
				const schritte = pfade.size; // PUTs je vollständigem Speichervorgang
				const alle: Request[] = [];
				page.on('request', (r) => {
					if (r.method() === 'PUT' && pfade.has(new URL(r.url()).pathname)) alle.push(r);
				});
				const { beantwortet } = zaehlePuts(page, pfad);
				const tab = await oeffneWetterMetriken(page, kind, hub.id);

				// GIVEN: eigene erste Änderung gespeichert — die Seite kennt jetzt den ETag (#2375)
				await metrik(tab).click();
				await expect.poll(() => beantwortet.length, { timeout: 10_000 }).toBe(1);
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });
				expect(alle.length, 'Vorbedingung: der erste Speichervorgang ist vollständig').toBe(schritte);

				// An der Oberfläche vorbei: fremde Änderung ohne If-Match (anderes Gerät)
				const vorher = await stand(page, kind, hub.id);
				const fremderName = `${vorher.name} (fremd)`;
				const fremd = await page.request.put(pfad, { data: { ...vorher, name: fremderName } });
				expect(fremd.status(), 'fremder Schreibvorgang ohne If-Match wird angenommen').toBe(200);

				// WHEN: zweite Änderung auf dem jetzt veralteten Stand
				await amtlich(tab).click();

				// THEN: echter 412 → „Nochmal speichern", keine Rücknahme in der Oberfläche
				await expect(anzeige(page)).toHaveAttribute('data-state', 'conflict', { timeout: 10_000 });
				expect(alle.length, 'Vorbedingung: der zweite Speichervorgang wurde gesendet und beim ersten PUT abgelehnt').toBe(
					schritte + 1
				);
				expect(
					new URL(alle[schritte].url()).pathname,
					'abgelehnt wird der ERSTE PUT des Speichervorgangs (Trip: weather-config, Vergleich: Preset)'
				).toBe(ms.nebenPfad ? ms.nebenPfad(pfad) : pfad);
				expect((await alle[schritte].response())?.status(), 'der Server muss den veralteten Stand ablehnen').toBe(412);
				const nochmal = anzeige(page).getByRole('button', { name: 'Nochmal speichern' });
				await expect(nochmal).toBeVisible();
				// #2794 Teil 3 (Spec feat_2794_s3a_teil3_wetter.md, Datenfluss „Konflikt" und AC-38): der
				// Vergleich lädt bei 412 das Abo neu und zeigt den Serverstand (fremde Änderung wird nicht
				// still überschrieben); der Trip (kein Neuladen) behält die Eingabe.
				await expect(amtlich(tab), ms.konfliktLaedtNeu ? 'AC-38: nach 412 zeigt der Reiter den neu geladenen Serverstand' : 'bei 412 kein Zurückspringen').toBeChecked({
					checked: ms.konfliktLaedtNeu
				});

				// WHEN: „Nochmal speichern" → THEN: gespeichert, Wert bleibt sichtbar und auf dem Server
				await nochmal.click();
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });
				await expect(anzeige(page)).toContainText('Gespeichert');
				await expect.poll(() => alle.length, { timeout: 10_000, message: 'der Wiederholungs-Vorgang wurde gesendet' }).toBe(
					2 * schritte + 1
				);
				const wiederholung = alle.slice(schritte + 1);
				for (const r of wiederholung) {
					expect((await r.response())?.status(), `der Wiederholungs-PUT ${new URL(r.url()).pathname} muss durchgehen`).toBe(200);
					// Issue #2375 (Test 12 / AC-13): mit Teilfeld-Nutzlasten überlebt der fremde Name.
					expect(Object.keys(r.postDataJSON() as Stand), 'der Wiederholungs-PUT darf `name` nicht tragen').not.toContain('name');
				}
				expect(
					wiederholung.some((r) => new URL(r.url()).pathname === pfad),
					'die Wiederholung erreicht das Objekt selbst'
				).toBe(true);

				const s = await stand(page, kind, hub.id);
				expect(
					s.official_alerts_enabled,
					ms.konfliktLaedtNeu ? 'AC-38: „Nochmal speichern" sendet den neu geladenen Stand' : 'der Wiederholungs-PUT muss die Änderung tragen'
				).toBe(ms.konfliktLaedtNeu);
				await expect(amtlich(tab), 'Anzeige und Serverstand stimmen nach „Nochmal speichern" überein').toBeChecked({ checked: ms.konfliktLaedtNeu });
				expect(s.name, '„Nochmal speichern" darf den fremd gespeicherten Namen nicht überschreiben (#2375)').toBe(fremderName);
			} finally {
				await hub.aufraeumen();
			}
		});

		// MS-7 (Alt AC-12) — fängt: Teil-Nutzlast / fehlendes Bestandsfeld im PUT.
		test(`MS-7 (${kind}): Metrikauswahl ändern → alle übrigen Einstellungen bleiben unverändert`, async ({ page }) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			try {
				const vorher = await stand(page, kind, hub.id);
				const { beantwortet } = zaehlePuts(page, hubApiPath(kind, hub.id));
				const tab = await oeffneWetterMetriken(page, kind, hub.id);

				await metrik(tab).click();
				await expect.poll(() => beantwortet.length, { timeout: 10_000 }).toBeGreaterThanOrEqual(1);
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });

				const nachher = await stand(page, kind, hub.id);
				for (const key of Object.keys(vorher)) {
					if (ms.obenEigen.has(key) || key in ms.teilEigen) continue;
					expect(nachher[key], `Feld „${key}" hat sich durch das Wetter-Metriken-Speichern verändert`).toEqual(vorher[key]);
				}
				// Teilweise eigene Objekte: jeder Schlüssel aus Vorher ∪ Nachher außer den
				// Eigenschlüsseln des Reiters bleibt gleich (fängt Verlust UND fremde Zusätze).
				// Teilweise eigene Objekte: JEDER schon gespeicherte Schlüssel bleibt gleich
				// (auch die Eigenschlüssel des Reiters — sonst überschriebe ein Startwert
				// einen gespeicherten Wert unbemerkt); neu hinzukommen dürfen NUR
				// Eigenschlüssel des Reiters.
				for (const [feld, eigen] of Object.entries(ms.teilEigen)) {
					const v = (vorher[feld] as Stand | undefined) ?? {};
					const n = (nachher[feld] as Stand | undefined) ?? {};
					for (const key of Object.keys(v)) {
						expect(n[key], `${feld}.${key} hat sich durch das Wetter-Metriken-Speichern verändert`).toEqual(v[key]);
					}
					for (const key of Object.keys(n)) {
						if (key in v) continue;
						expect(eigen.has(key), `${feld}.${key} ist neu hinzugekommen, gehört aber nicht dem Reiter`).toBe(true);
					}
				}
				const vdc = dc(vorher);
				const ndc = dc(nachher);
				for (const key of Object.keys(vdc)) {
					if (ms.dcEigen.has(key) || key === 'placements') continue;
					expect(ndc[key], `display_config.${key} hat sich verändert`).toEqual(vdc[key]);
				}
				// #3237 (AC-1/AC-2): die Tabelle liegt seit der Anlage vor; „−“ nimmt im selben Vorgang genau die
				// Zeile der abgewählten Metrik heraus (#3122 AC-32), alles andere an der Tabelle bleibt.
				const pv = vdc.placements as Stand;
				expect(((pv?.rows as Stand[] | undefined) ?? []).some((r) => r.metric_id === METRIK), 'Vorbedingung: Tabelle mit der Metrik seit der Anlage').toBe(true);
				expect(ndc.placements, 'display_config.placements: nur die Zeile der abgewählten Metrik fehlt').toEqual({
					...pv,
					rows: (pv.rows as Stand[]).filter((r) => r.metric_id !== METRIK)
				});
				expect(ms.gewaehlt(nachher), 'nur die Metrikauswahl weicht ab').toBe(false);
			} finally {
				await hub.aufraeumen();
			}
		});

		// MS-6 (Alt #2375 Test 13 / AC-8) — fängt: die Leerauswahl fällt beim Umstieg
		// auf Teilfeld-Nutzlasten aus dem Rumpf.
		test(`MS-6 (${kind}): #2375 Roundtrip — alle Metriken abgewählt → Rumpf trägt die Leerauswahl → nach Neuladen bleibt sie leer`, async ({
			page
		}) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			try {
				const pfad = hubApiPath(kind, hub.id);
				const objekt = zaehlePuts(page, pfad);
				const auswahl = ms.auswahlPfad(pfad) === pfad ? objekt : zaehlePuts(page, ms.auswahlPfad(pfad));
				const tab = await oeffneWetterMetriken(page, kind, hub.id);
				await erwarteGewaehlt(tab, true, 'Vorbedingung: die einzige aktive Metrik ist gewählt');

				await metrik(tab).click();
				await expect.poll(() => objekt.beantwortet.length, { timeout: 10_000 }).toBeGreaterThanOrEqual(1);
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });

				expect(auswahl.puts.length, 'Vorbedingung: die Auswahl wurde gesendet').toBeGreaterThanOrEqual(1);
				const rumpf = auswahl.puts.at(-1)!.postDataJSON() as Stand;
				expect(ms.auswahlImRumpf(rumpf), 'Leerauswahl muss als [] gesendet werden').toEqual([]);
				expect(Object.keys(objekt.puts.at(-1)!.postDataJSON() as Stand), 'der Wetter-Metriken-Rumpf darf `name` nicht tragen').not.toContain(
					'name'
				);
				expect(ms.auswahlImStand(await stand(page, kind, hub.id)), 'die Leerauswahl hat den Server nicht erreicht').toEqual([]);

				const neu = await oeffneWetter(page, kind, hub.id);
				await erwarteGewaehlt(neu, false, 'nach Neuladen muss die Leerauswahl stehen');
				await expect(neu.locator('[data-testid^="wetter-zeile-"]'), 'nach Neuladen: keine Metrik-Zeile (leere Auswahl, kein Vorlagen-Rückfall)').toHaveCount(0);
			} finally {
				await hub.aufraeumen();
			}
		});

		// MS-8 (#3079 AC-3, Ersatz der #1373-Staging-Spec) — fängt: der Reiter speichert während bzw. nach
		// der (Re-)Hydration, wenn der Katalog erst nach einem Reiterwechsel eintrifft (Lade-/Flush-Rennen).
		test(`MS-8 (${kind}): Katalog verzögert, Wetter → Zustellung → Wetter, dann Katalog frei → Zeile sichtbar, kein PUT, Server unverändert`, async ({
			page
		}) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			const istKatalog = (url: URL) => KATALOG_PFADE[kind].has(url.pathname);
			let freigeben: () => void = () => {};
			const tor = new Promise<void>((r) => (freigeben = r));
			const gehalten = new Set<string>();
			await page.route(istKatalog, async (route) => {
				gehalten.add(new URL(route.request().url()).pathname);
				await tor;
				await route.continue();
			});
			try {
				const vorher = await stand(page, kind, hub.id);
				expect(ms.gewaehlt(vorher), 'Vorbedingung: die Metrik ist geseedet gewählt').toBe(true);
				const pfad = hubApiPath(kind, hub.id);
				const pfade = new Set([pfad, ...(ms.nebenPfad ? [ms.nebenPfad(pfad)] : [])]);
				const puts: Request[] = [];
				page.on('request', (r) => {
					if (r.method() === 'PUT' && pfade.has(new URL(r.url()).pathname)) puts.push(r);
				});

				await openHub(page, kind, hub.id, { tab: 'wetter' });
				await expect(wetterReiter(page, kind).getByTestId(WT.laden), 'Vorbedingung: der Katalog wird zurückgehalten').toBeVisible({ timeout: 15_000 });
				await expect
					.poll(() => [...gehalten].sort(), { timeout: 10_000, message: 'Vorbedingung: alle Katalog-Abrufe hängen am Tor' })
					.toEqual([...KATALOG_PFADE[kind]].sort());

				// WHEN: während des Wartens zu Zustellung und zurück zu Wetter
				await page.locator(`[data-testid="${sel.reiter}-zustellung"]:visible`).click();
				await expect(page.locator('[data-testid="zustellung-tab"]:visible').first()).toBeVisible({ timeout: 10_000 });
				await page.locator(`[data-testid="${sel.reiter}-wetter"]:visible`).click();
				const reiter = wetterReiter(page, kind);
				await expect(reiter).toBeVisible({ timeout: 10_000 });
				await expect(reiter.getByTestId(WT.laden), 'der Katalog ist beim Zurückkehren noch nicht da').toBeVisible();
				expect(puts.length, 'während des Ladens wurde nichts gespeichert').toBe(0);

				// … und der Katalog trifft ein
				freigeben();
				await expect(reiter.getByTestId(WT.laden)).toHaveCount(0, { timeout: 15_000 });
				await erwarteGewaehlt(reiter, true, 'der Reiter zeigt die gespeicherte Metrik-Zeile');
				await bleibtBei(() => puts.length, 0, 1_500, 'Laden nach Reiterwechsel darf nichts speichern (0 PUTs)');

				const nachher = await stand(page, kind, hub.id);
				expect(ms.gewaehlt(nachher), 'die gespeicherte Auswahl bleibt auf dem Server').toBe(true);
				expect(ms.auswahlImStand(nachher), 'die Auswahl auf dem Server ist unverändert').toEqual(ms.auswahlImStand(vorher));
			} finally {
				freigeben();
				await page.unroute(istKatalog).catch(() => {});
				await hub.aufraeumen();
			}
		});

		// MS-9 (#3079 AC-4, Ersatz der #1350/#1373-Rücksetz-Zusicherung) — fängt: Rücknahme der Eingabe bei
		// Fehlspeichern (abgelöstes Paradigma) bzw. eine nächste Änderung, die nur ihr eigenes Delta sendet.
		test(`MS-9 (${kind}): PUT scheitert mit 500 → Chip „error", Zeile bleibt weg, Server unverändert; nächste Änderung speichert beide`, async ({
			page
		}) => {
			const hub = await seedHub(page.request, kind, { extra: ms.seed });
			const pfad = hubApiPath(kind, hub.id);
			// erster PUT des Speichervorgangs (Trip: weather-config, Vergleich: Preset — s. MS-5)
			const erster = ms.nebenPfad ? ms.nebenPfad(pfad) : pfad;
			const istErster = (url: URL) => url.pathname === erster;
			try {
				const { puts: gescheitert } = zaehlePuts(page, erster);
				const objekt = zaehlePuts(page, pfad);
				const tab = await oeffneWetterMetriken(page, kind, hub.id);
				await erwarteGewaehlt(tab, true, 'Vorbedingung: die geseedete Metrik ist gewählt');
				await expect(amtlich(tab), 'Vorbedingung: Amtliche Warnungen an').toBeChecked();
				await page.route(istErster, (route) =>
					route.request().method() === 'PUT'
						? route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ error: 'stubbed failure' }) })
						: route.continue()
				);

				// WHEN: Metrik per „−" entfernen, Speichern scheitert
				await metrik(tab).click();
				await expect(anzeige(page)).toHaveAttribute('data-state', 'error', { timeout: 10_000 });
				expect(gescheitert.length, 'Vorbedingung: der Speichervorgang wurde gesendet').toBeGreaterThanOrEqual(1);
				// THEN: keine Rücknahme in der Oberfläche, Server unverändert
				await erwarteGewaehlt(tab, false, 'nach Fehlspeichern bleibt die Zeile so, wie der Nutzer sie gesetzt hat (keine Rücknahme)');
				const nachFehler = await stand(page, kind, hub.id);
				expect(ms.gewaehlt(nachFehler), 'der gescheiterte PUT hat den Server-Stand nicht verändert').toBe(true);
				expect(nachFehler.official_alerts_enabled, 'Vorbedingung: zweite Änderung noch nicht gespeichert').toBe(true);

				// WHEN: Störung behoben, zweite Änderung
				await page.unroute(istErster);
				const objektVorher = objekt.beantwortet.length;
				await amtlich(tab).click();
				await expect.poll(() => objekt.beantwortet.length, { timeout: 10_000 }).toBeGreaterThan(objektVorher);
				await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });
				await expect(anzeige(page)).toContainText('Gespeichert');

				// THEN: der Server trägt BEIDE Änderungen (vollständiger Stand, nicht nur das Delta)
				const s = await stand(page, kind, hub.id);
				expect(ms.gewaehlt(s), 'die zuvor gescheiterte Abwahl ist mit der nächsten Änderung gespeichert').toBe(false);
				expect(s.official_alerts_enabled, 'die zweite Änderung ist gespeichert').toBe(false);
				await erwarteGewaehlt(tab, false, 'Anzeige und Server stimmen überein');
			} finally {
				await page.unroute(istErster).catch(() => {});
				await hub.aufraeumen();
			}
		});
	});
}
