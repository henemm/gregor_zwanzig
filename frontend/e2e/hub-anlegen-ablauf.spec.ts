// E2E — Issue #2347 S4 (Epic #2345, Etappe P6): Anlege-Ablauf — EINE Zusicherung
// für die Anlege-Seite von Trip (/trips/new) UND Ortsvergleich (/compare/new) per
// Schleife über HUB_KINDS.
//
// Spec: docs/specs/modules/feat_2347_s4_paritaets_e2e.md § „Fälle" (AN-1..AN-12),
// AC-7 bis AC-11; AN-13/AN-14 aus „Nachträge Teil D", AN-15 und die gesperrte CTA in
// AN-14 aus „Nachträge Teil E".
//
// Ersetzt (Zuordnung alt → neu): compare-editor-slice1 (AC-1..AC-5 → AN-1..AN-4),
// compare-editor-slice4 (AC-8/AC-9/AC-9b/AC-11/#1411 → AN-5/AN-6/AN-7/AN-12),
// issue-1093-compare-layout-crash (AC-1 → AN-11/AN-12), feat-1461-s3b2b (AC-14 →
// AN-6, vierte Fläche → AN-10), compare-flow-navigation (AC-26/27/29 → AN-6/AN-8,
// echter Klick auf „Neu" → AN-13) und compare-editor-fidelity-s8d (AC-15 → AN-9;
// AC-8..AC-12 Wortlaut je Pflichtschritt, gesperrte CTA ohne Namen und Punkte-Gate →
// AN-14; Desktop-Weiter-Füße AC-17/AC-18 → AN-15). Die beiden Trip-Lücken aus Teil D
// (CTA ohne Namen nicht `disabled`, fehlende Desktop-Weiter-Knöpfe) sind mit Teil E
// im Trip geschlossen (TripNewEditor.svelte, dem Vergleich angeglichen).
//
// #2837 S2 (rework_2837_s2_anlege_rahmen.md, „Divergenz-verankernde Tests"): Lage gedreht,
// Zeilen bleiben — Abbrechen unten links im Desktop-Fuß (AN-8/AN-13 über ANLEGE_SEL.abbrechen,
// AN-8 zusätzlich Lage zur Hauptaktion), Hauptaktion `Btn primary` im Fuß und Weiter `Btn accent`
// (AN-15), mobiler Trip-Abschluss „Trip speichern" (AN-9/AN-14 über ANLEGE_SEL.abschlussLabel).
// Die mobile CTA-Kette (CTA_KETTE, AN-14) bleibt wörtlich: der Mobil-Fuß ist unverändert
// (Spec Entscheidung 10).
//
// #3374 (rework_3374_tote_browserpruefungen.md AC-6/AC-7): aus der gelöschten layout-tab-vergleich-Spec
// übertragen — AN-neu-1 (ohne Orte bleibt Zustellung gesperrt), AN-neu-2 (Zustellung bei 390 px ohne
// waagerechtes Scrollen); deren AC-7/AC-11 deckt AN-12.
//
// Kind-Unterschiede stehen als Selektor-/Textdaten in ANLEGE_SEL (helpers.ts) bzw.
// in AN_SEL unten; jeder kind-Zweig trägt seinen Begründungskommentar (Spec
// „Kind-Kontraste"). AN-12 ist echtes Compare-Eigen (Stundenverlauf steht in
// COMPARE_ONLY_SECTIONS, #2346 S3) und läuft nur für den Vergleich.
//
// Kein fester Schlaf: gewartet wird auf Zustände (expect.poll, toHaveAttribute,
// toHaveCount), auf Aufrufe (waitForResponse) und das Stabilitätsfenster bleibtBei.
// Läuft im isolierten CI-Stack (frontend/e2e/ci-stack.sh), Anmeldung über den
// storageState aus global.setup.ts (Admin-Sitzung), kein UI-Login. Jeder Fall
// räumt die angelegten Objekte (Präfix E2E-GZ-) im `finally` ab; Test-Orte räumt
// cleanupTracked. Höchstens ein aktiver Vergleich je Fall (kein 409).

import { test, expect, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import {
	ANLEGE_SEL,
	anlegenPflicht,
	cleanupTracked,
	E2E_TEST_PREFIX,
	HUB_KINDS,
	HUB_SEL,
	hubApiPath,
	LISTE_SEL,
	openHub,
	type AnlegeReiterZustand,
	type HubKind
} from './helpers';

const DESKTOP = { width: 1280, height: 900 };
const MOBIL = { width: 390, height: 844 };

type Rumpf = Record<string, unknown>;

/**
 * Schritt-Titel des mobilen Seitenkopfs je kind (fest, aus der Spec-Reiterfolge):
 * Trip „Route · Etappen & GPX · …", Vergleich „Vergleich · Orte · …".
 */
// #2794 S3a (Spec feat_2794_s3a_teil2_leiste.md AC-6): Schritte Wetter und Zustellung.
const SCHRITT_TITEL: Record<HubKind, Record<string, string>> = {
	route: {
		route: 'Route',
		etappen: 'Etappen & GPX',
		wetter: 'Wetter',
		zustellung: 'Zustellung'
	},
	vergleich: {
		vergleich: 'Name',
		orte: 'Orte',
		wetter: 'Wetter',
		zustellung: 'Zustellung'
	}
};

/**
 * Spec-eigene Selektor-/Feldpfad-Unterschiede des vollen Durchlaufs (AN-6):
 * - Metrik-Auswahl: Trip schaltet in der Grundauswahl (Knopf, aktiv = Klasse `on`,
 *   Feldpfad display_config.metrics), der Vergleich per Zeilen-Checkbox (Feldpfad
 *   display_config.active_metrics) — dieselbe Unterscheidung wie MS_SEL in
 *   hub-wetter-metriken-speichert-selbst.spec.ts.
 * - Profil: Trip Tempo-Karte (#3196), Vergleich ohne Profil-Auswahl im Anlegen (#3198, die Vorlage
 *   wählt man im Reiter Wetter) — AN-3 prüft dort, dass auch nach dem Schrittwechsel keine Kachel steht.
 */
const AN_SEL: Record<
	HubKind,
	{
		metrik: (page: Page) => Locator;
		metrikAn: (page: Page) => Promise<boolean>;
		metrikImRumpf: (r: Rumpf) => boolean;
		profilWaehlen: (page: Page) => Promise<void>;
		erwarteProfil: (page: Page) => Promise<void>;
	}
> = {
	route: {
		metrik: (page) => page.locator('.tn-desktop [data-testid="wetter-tab"][data-context="route"]'),
		metrikAn: (page) => metrikImReiter(page, 'tn'),
		metrikImRumpf: (r) =>
			(((r.display_config as Rumpf | undefined)?.metrics as Array<{ metric_id?: string; enabled?: boolean }> | undefined) ?? []).some(
				(m) => m.metric_id === 'snow_depth' && m.enabled === true
			),
		// #3196 (ADR-0108): statt der Aktivitäts-Auswahl die Tempo-Karte — gewählt wird die
		// Fortbewegung „Ski" (Vorgabe „zu Fuß"), geprüft an aria-pressed und dem Grundtempo-Vorschlag 3.
		profilWaehlen: async (page) => {
			await page.locator('.tn-desktop').getByTestId('tempo-fortbewegung-ski').click();
		},
		erwarteProfil: async (page) => {
			const karte = page.locator('.tn-desktop');
			await expect(karte.getByTestId('tempo-fortbewegung-ski')).toHaveAttribute('aria-pressed', 'true');
			await expect(karte.getByTestId('tempo-grundtempo')).toHaveValue('3,0'); // #3527: sprachrichtig (DE)
		}
	},
	vergleich: {
		metrik: (page) => page.locator('.cm-desktop [data-testid="wetter-tab"][data-context="vergleich"]'),
		metrikAn: (page) => metrikImReiter(page, 'cm'),
		metrikImRumpf: (r) => JSON.stringify((r.display_config as Rumpf | undefined)?.active_metrics ?? []).includes('snow_depth'),
		// #3198 (S4b-3, AC-1): keine Aktivitaetsprofil-Kacheln mehr im Anlege-Editor des Vergleichs.
		profilWaehlen: async (page) => {
			await expect(page.locator('[data-testid^="compare-editor-profile-"]')).toHaveCount(0);
		},
		erwarteProfil: async (page) => {
			await expect(page.locator('[data-testid^="compare-editor-profile-"]')).toHaveCount(0);
		}
	}
};

/**
 * #2794 Teil 3 (Spec feat_2794_s3a_teil3_wetter.md §4, AC-19): der Schritt Wetter ist der WetterTab;
 * eine Metrik steht im Briefing, wenn ihre Zeile `wetter-zeile-<id>` da ist; „−" nimmt sie heraus,
 * „+" unter „Nicht im Briefing" nimmt sie auf. Geprüfte Metrik: Schneehöhe (`snow_depth`).
 */
async function metrikImReiter(page: Page, huelle: 'tn' | 'cm'): Promise<boolean> {
	return (await page.locator(`.${huelle}-desktop [data-testid="wetter-tab"] [data-testid="wetter-zeile-snow_depth"]`).count()) > 0;
}
async function metrikUmschalten(reiter: Locator, warAn: boolean): Promise<void> {
	await reiter
		.locator(warAn ? '[data-testid="wetter-zeile-entfernen-snow_depth"]' : '[data-testid="wetter-nicht-im-briefing-plus-snow_depth"]')
		.click();
}

const einName = (tag: string) => `${E2E_TEST_PREFIX}AN-${tag}-${Date.now()}`;

/** Text als wörtliches Regex-Stück (z. B. das „+" in „+ Neuer Trip"). */
const regexText = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/**
 * Mobile CTA-Kette auf den gemeinsamen Pflichtschritten (AN-14, Alt s8d AC-8..AC-12).
 * Kind-Kontraste (Spec „AN Pflichtangaben"/„AN Punkte-Schritt"): die Beschriftung folgt
 * den Pflichtangaben je Art — Trip Name + Startdatum und eine GPX je Etappe
 * (TripNewEditor.svelte tn-mobile-footer), Vergleich Name und mindestens zwei Orte
 * (CompareNewEditor.svelte cm-mobile-cta). Der Trip hat nach den Etappen den
 * OPTIONALEN Schritt „Wegpunkte prüfen"; der gemeinsame Pflichtweg führt über
 * „Direkt zu Wetter" in Wetter-Metriken, der Vergleich über „Wetter-Metriken →".
 * Ab Wetter-Metriken sind die Beschriftungen gleich (WEITER_GEMEINSAM).
 */
const CTA_KETTE: Record<HubKind, { ohneName: string; ersterWeiter: string; punkteGate: RegExp; punkteWeiter: string }> = {
	route: {
		ohneName: 'Trip-Name eingeben',
		ersterWeiter: 'Etappen anlegen →',
		punkteGate: /^\s*noch \d+ GPX nötig\s*$/,
		punkteWeiter: 'Direkt zu Wetter'
	},
	vergleich: {
		ohneName: 'Name eingeben',
		ersterWeiter: 'Orte hinzufügen →',
		punkteGate: /^\s*noch 1 Ort nötig\s*$/,
		punkteWeiter: 'Wetter →' // #2794 S3a 4b: Reitername „Wetter"
	}
};
// #2794 S3a: ab Wetter genau ein gemeinsamer Weiter-Schritt nach Zustellung.
const WEITER_GEMEINSAM: ReadonlyArray<[von: string, cta: string, nach: string]> = [
	['wetter', 'Zustellung einrichten →', 'zustellung']
];

test.afterEach(async ({ page }) => {
	await cleanupTracked(page.request);
});

/** Wartet, bis der Reiter die genannten Zustandsteile trägt (kind-neutral gelesen). */
async function erwarteZustand(
	page: Page,
	kind: HubKind,
	id: string,
	soll: Partial<AnlegeReiterZustand>,
	message: string,
	mobil = false
): Promise<void> {
	const reiter = ANLEGE_SEL[kind].reiter(page, id, mobil);
	await expect
		.poll(
			async () => {
				const z = await ANLEGE_SEL[kind].zustand(reiter);
				return Object.fromEntries(Object.keys(soll).map((k) => [k, z[k as keyof AnlegeReiterZustand]]));
			},
			{ message, timeout: 10_000 }
		)
		.toEqual(soll);
}

/** Öffnet einen Schritt per Reiter-Klick (Desktop) und wartet, bis er aktiv ist. */
async function schrittOeffnen(page: Page, kind: HubKind, id: string, mobil = false): Promise<void> {
	await ANLEGE_SEL[kind].reiter(page, id, mobil).click({ force: mobil });
	await erwarteZustand(page, kind, id, { aktiv: true }, `Schritt „${id}" wird nicht aktiv`, mobil);
}

/** Besucht die Schwanz-Schritte bis Zustellung (Abschluss-Gate `canFinish`, #2794 S3a). */
async function bisAlarme(page: Page, kind: HubKind, mobil = false): Promise<void> {
	for (const id of ['wetter', 'zustellung']) await schrittOeffnen(page, kind, id, mobil);
}

/** Zählt die Anlege-POSTs der Art und sammelt die Kennungen der Antworten. */
function postMitschnitt(page: Page, kind: HubKind): { rumpfe: Rumpf[]; ids: string[] } {
	const rumpfe: Rumpf[] = [];
	const ids: string[] = [];
	const pfad = ANLEGE_SEL[kind].postPfad;
	page.on('request', (r) => {
		if (r.method() === 'POST' && new URL(r.url()).pathname === pfad) rumpfe.push((r.postDataJSON() ?? {}) as Rumpf);
	});
	page.on('response', async (r) => {
		if (r.request().method() !== 'POST' || new URL(r.url()).pathname !== pfad || !r.ok()) return;
		const id = ((await r.json().catch(() => ({}))) as { id?: string }).id;
		if (id) ids.push(id);
	});
	return { rumpfe, ids };
}

function anlegePost(page: Page, kind: HubKind) {
	const pfad = ANLEGE_SEL[kind].postPfad;
	return page.waitForResponse((r) => r.request().method() === 'POST' && new URL(r.url()).pathname === pfad, {
		timeout: 30_000
	});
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

async function eintraegeMitNamen(request: APIRequestContext, kind: HubKind, name: string): Promise<string[]> {
	const res = await request.get(ANLEGE_SEL[kind].postPfad);
	expect(res.ok(), `GET ${ANLEGE_SEL[kind].postPfad} HTTP ${res.status()}`).toBeTruthy();
	return ((await res.json()) as Array<{ id: string; name: string }>).filter((e) => e.name === name).map((e) => e.id);
}

/** Räumt jedes angelegte Objekt ab — mitgeschnittene Kennungen UND alles mit dem Testnamen. */
async function aufraeumen(request: APIRequestContext, kind: HubKind, name: string, ids: string[]): Promise<void> {
	const alle = new Set(ids);
	const res = await request.get(ANLEGE_SEL[kind].postPfad).catch(() => null);
	if (res?.ok()) {
		for (const e of (await res.json()) as Array<{ id: string; name: string }>) if (e.name === name) alle.add(e.id);
	}
	for (const id of alle) {
		const del = await request.delete(hubApiPath(kind, id));
		if (!del.ok() && del.status() !== 404) console.error(`[e2e-cleanup] DELETE ${hubApiPath(kind, id)} -> HTTP ${del.status()}`);
	}
}

async function stand(request: APIRequestContext, kind: HubKind, id: string): Promise<Rumpf> {
	const res = await request.get(hubApiPath(kind, id));
	expect(res.ok(), `GET ${hubApiPath(kind, id)} HTTP ${res.status()}`).toBeTruthy();
	return (await res.json()) as Rumpf;
}

const schwellen = (r: Rumpf) => (r.alert_channel_thresholds as Record<string, string> | undefined) ?? {};

// ─── AN-1 .. AN-8 (Desktop 1280) ──────────────────────────────────────────────
test.describe('Anlege-Ablauf (Desktop 1280)', () => {
	test.beforeEach(async ({ page }) => {
		await page.setViewportSize(DESKTOP);
	});

	for (const kind of HUB_KINDS) {
		const sel = ANLEGE_SEL[kind];

		test(`AN-1 (${kind}): 2. Schritt gesperrt, Klick wechselt nicht; nach den Pflichtangaben frei, 1. Schritt „done"`, async ({
			page
		}) => {
			await page.goto(sel.url);
			const zweiter = sel.reiter(page, sel.punkteSchritt);
			await expect(zweiter).toBeVisible({ timeout: 15_000 });
			await erwarteZustand(page, kind, sel.punkteSchritt, { gesperrt: true }, 'AN-1: 2. Schritt muss leer gesperrt sein');
			await zweiter.click({ force: true });
			await erwarteZustand(page, kind, sel.ersterSchritt, { aktiv: true }, 'AN-1: Klick auf den gesperrten Schritt darf nicht wechseln');
			await erwarteZustand(page, kind, sel.punkteSchritt, { aktiv: false }, 'AN-1: gesperrter Schritt wurde aktiv');

			await anlegenPflicht(page, kind, { name: einName('AN1'), nurKopf: true });
			await erwarteZustand(page, kind, sel.punkteSchritt, { gesperrt: false }, 'AN-1: Pflichtangaben schalten den 2. Schritt nicht frei');
			await schrittOeffnen(page, kind, sel.punkteSchritt);
			await erwarteZustand(page, kind, sel.ersterSchritt, { erledigt: true }, 'AN-1: 1. Schritt ist nach den Pflichtangaben nicht „done"');
		});

		test(`AN-2 (${kind}): Fortschritt hat genau 5 Segmente und steigt mit der Pflichteingabe auf „1 / 5"`, async ({
			page
		}) => {
			await page.goto(sel.url);
			await expect(sel.fortschrittSegment(page), 'AN-2: Segmentzahl des Fortschritts').toHaveCount(sel.fortschrittSegmente, {
				timeout: 15_000
			});
			await expect(sel.fortschritt(page)).not.toContainText(`1 / ${sel.fortschrittSegmente}`);
			await anlegenPflicht(page, kind, { name: einName('AN2'), nurKopf: true });
			await expect(sel.fortschritt(page), 'AN-2: Fortschritt steigt nicht mit der Pflichteingabe').toContainText(
				`1 / ${sel.fortschrittSegmente}`,
				{ timeout: 10_000 }
			);
			await expect(sel.fortschrittSegment(page)).toHaveCount(sel.fortschrittSegmente);
		});

		test(`AN-3 (${kind}): Profil bzw. Aktivität bleibt nach Schrittwechsel und Rückkehr gewählt`, async ({ page }) => {
			await anlegenPflicht(page, kind, { name: einName('AN3'), nurKopf: true });
			await AN_SEL[kind].profilWaehlen(page);
			await AN_SEL[kind].erwarteProfil(page);
			await schrittOeffnen(page, kind, sel.punkteSchritt);
			await schrittOeffnen(page, kind, sel.ersterSchritt);
			await AN_SEL[kind].erwarteProfil(page);
		});

		test(`AN-4 (${kind}): Weiter-Knopf des 1. Schritts wechselt aktiv auf den Punkte-Schritt`, async ({ page }) => {
			await anlegenPflicht(page, kind, { name: einName('AN4'), nurKopf: true });
			await expect(sel.weiterErsterSchritt(page)).toBeEnabled({ timeout: 10_000 });
			await sel.weiterErsterSchritt(page).click();
			await erwarteZustand(page, kind, sel.punkteSchritt, { aktiv: true }, 'AN-4: Weiter-Knopf führt nicht in den Punkte-Schritt');
			await erwarteZustand(page, kind, sel.ersterSchritt, { aktiv: false }, 'AN-4: 1. Schritt bleibt aktiv');
		});

		test(`AN-5 (${kind}): Abschluss gesperrt mit Hinweis, bis alle Pflichtschritte bis Zustellung besucht sind`, async ({
			page
		}) => {
			await anlegenPflicht(page, kind, { name: einName('AN5') });
			const abschluss = sel.abschluss(page);
			await expect(abschluss).toBeVisible({ timeout: 15_000 });
			await expect(abschluss, 'AN-5: Abschluss vor den Pflichtschritten frei').toBeDisabled();
			await expect(
				page.getByText(sel.abschlussHinweis).filter({ visible: true }).first(),
				'AN-5: Hinweistext am gesperrten Abschluss fehlt'
			).toBeVisible();

			await schrittOeffnen(page, kind, 'wetter');
			await expect(abschluss, 'AN-5: Abschluss vor dem Zustellungs-Schritt frei').toBeDisabled();
			await schrittOeffnen(page, kind, 'zustellung');
			await expect(abschluss, 'AN-5: Abschluss nach Besuch aller Pflichtschritte noch gesperrt').toBeEnabled({
				timeout: 10_000
			});
		});

		test(`AN-6 (${kind}): voller Durchlauf ⇒ genau EIN POST ohne id, Körper trägt jede Auswahl, Hub des NEUEN Objekts, Roundtrip + Anzeige`, async ({
			page
		}) => {
			const name = einName('AN6');
			const post = postMitschnitt(page, kind);
			const vorherRes = await page.request.get(ANLEGE_SEL[kind].postPfad);
			expect(vorherRes.ok(), `GET ${ANLEGE_SEL[kind].postPfad} HTTP ${vorherRes.status()}`).toBeTruthy();
			const vorherIds = ((await vorherRes.json()) as Array<{ id: string }>).map((e) => e.id);
			try {
				// #3332/#3333 (AC-3): in beiden Anlegeseiten steht die Dringlichkeit im Reiter Zustellung, sichtbar nur
				// für einen VERBUNDENEN Kanal. Wie unten im Hub ergänzt NUR die Profil-Lesung im Browser eine Test-Chat-ID
				// (kein Profil wird verändert); der Reiter liest das Profil beim Aufbau der Anlege-Seite.
				await page.route('**/api/auth/profile', async (route) => {
					if (route.request().method() !== 'GET') return route.continue();
					const echt = await route.fetch();
					const profil = (await echt.json()) as Record<string, unknown>;
					await route.fulfill({ response: echt, json: { ...profil, telegram_chat_id: 'e2e-an6-test-chat' } });
				});
				await anlegenPflicht(page, kind, { name });

				// #2794 S3a: Schritt Wetter = Metrik-Auswahl + Wertebereiche; Schritt Zustellung =
				// Zustellungs-Blöcke (u. a. Stundenverlauf) + Versand + Alarme.
				await schrittOeffnen(page, kind, 'wetter');
				const metrik = AN_SEL[kind].metrik(page);
				await expect(metrik, 'AN-6: Metrik-Umschalter im Schritt Wetter fehlt').toBeVisible({ timeout: 15_000 });
				await expect(metrik.getByTestId('wetter-tab-laden')).toHaveCount(0, { timeout: 15_000 });
				const warAn = await AN_SEL[kind].metrikAn(page);
				await metrikUmschalten(metrik, warAn);
				await expect.poll(() => AN_SEL[kind].metrikAn(page), { message: 'AN-6: Metrik schaltet nicht um' }).toBe(!warAn);
				await expect(sel.inhalt.wertebereiche(page), 'AN-6: Wertebereiche-Inhalt fehlt').toBeVisible({ timeout: 15_000 });

				await schrittOeffnen(page, kind, 'zustellung');
				// #3276: die Stundenverlauf-Auswahl des Vergleichs ist entfernt (nur noch Karte „Was steht wo“).
				// #3332 (D1) / #3333 (D2): beide Anlegeseiten bedienen die Dringlichkeit im Reiter Zustellung
				// (Segment, role=radio, aria-checked) wie im Hub.
				const hoch = page.locator('[data-testid="zustellung-tab"]:visible [data-testid="zustellung-kanal-telegram-dringlichkeit-HIGH"]').first();
				await expect(hoch, 'AN-6: Kanal-Stufe im Zustellungs-Schritt fehlt').toBeVisible({ timeout: 15_000 });
				await hoch.click();
				await expect(hoch).toHaveAttribute('aria-checked', 'true');
				// #3332 AC-9 / #3333 AC-10: genau eine Bedienstelle — die alte Stufen-Wahl des Reiters Alarme ist im Anlegen weg.
				await expect(page.locator('[data-testid="alert-channel-threshold-telegram-HIGH"]:visible'), 'AN-6: zweite Bedienstelle der Kanal-Stufe').toHaveCount(0);

				const antwortKommt = anlegePost(page, kind);
				await sel.abschluss(page).click();
				const antwort = await antwortKommt;
				expect([200, 201], `AN-6: POST ${sel.postPfad} HTTP ${antwort.status()}`).toContain(antwort.status());
				const rumpf = (antwort.request().postDataJSON() ?? {}) as Rumpf;
				const id = ((await antwort.json()) as { id: string }).id;
				// Kind-Kontrast „AN-6 Anlege-id": der Trip vergibt die Kennung im Client
				// (tripNewLogic.ts buildCreateTripPayload, newId()) und der Go-Anlegepfad
				// verlangt sie im Rumpf (internal/handler/trip.go validateTrip: „id required").
				// Zusicherung gleich: der POST legt ein NEUES Objekt an und überschreibt keins —
				// Trip: frische, vorher unbekannte id = Antwort-id; Vergleich: Rumpf ohne id.
				if (kind === 'route') {
					expect(rumpf.id, 'AN-6: Anlege-POST des Trips ohne frische id').toBe(id);
					expect(vorherIds, 'AN-6: Anlege-POST des Trips überschreibt ein bestehendes Objekt').not.toContain(id);
				} else {
					expect(rumpf.id, 'AN-6: der Anlege-POST darf keine id tragen').toBeUndefined();
				}
				expect(rumpf.name).toBe(name);
				expect(AN_SEL[kind].metrikImRumpf(rumpf), 'AN-6: Metrik-Auswahl fehlt im POST').toBe(!warAn);
				expect((rumpf.corridors as unknown[] | undefined)?.length ?? 0, 'AN-6: Wertebereiche fehlen im POST').toBeGreaterThan(0);
				expect(schwellen(rumpf).telegram, 'AN-6: Kanal-Stufe fehlt im POST').toBe('HIGH');
				if (kind === 'vergleich') {
					// #3276 AC-1: der Anlege-POST traegt keinen Stundenverlauf-Altschluessel mehr.
					expect(
						(rumpf.display_config as Rumpf | undefined)?.hourly_metrics,
						'AN-6: Anlege-POST des Vergleichs traegt wieder hourly_metrics'
					).toBeUndefined();
					// Alt slice4 AC-11 (Kind-Kontrast AN-12): im Vergleich ist `channel_layouts`
					// Ballast (#1351) — der Anlege-POST darf die Attrappe nicht wieder senden.
					// Seit #3277 wirkt das Feld auch beim Trip nicht mehr (Wahrheit allein in
					// `display_config.placements`); dessen Fehlen im Trip-POST prüft
					// feat-3297-trip-ohne-altfelder.spec.ts, daher hier kein Trip-Zweig.
					expect(
						(rumpf.display_config as Rumpf | undefined)?.channel_layouts,
						'AN-6: Anlege-POST des Vergleichs trägt wieder die channel_layouts-Attrappe'
					).toBeUndefined();
				}

				await expect(page, 'AN-6: Seite landet nicht im Hub des NEUEN Objekts').toHaveURL(HUB_SEL[kind].hubUrl(id), {
					timeout: 15_000
				});
				await bleibtBei(() => post.rumpfe.length, 1, 1_500, 'AN-6: genau EIN Anlege-POST');
				// Rumpf-Abgleich compare-flow-navigation AC-26/AC-29: der Hub zeigt das NEUE Objekt.
				await expect(
					page.getByText(name).filter({ visible: true }).first(),
					'AN-6: der Hub zeigt den Namen des neuen Objekts nicht'
				).toBeVisible({ timeout: 10_000 });

				const s = await stand(page.request, kind, id);
				expect(AN_SEL[kind].metrikImRumpf(s), 'AN-6: Roundtrip verliert die Metrik-Auswahl').toBe(!warAn);
				expect((s.corridors as unknown[] | undefined)?.length ?? 0, 'AN-6: Roundtrip verliert die Wertebereiche').toBeGreaterThan(0);
				expect(schwellen(s).telegram, 'AN-6: Roundtrip verliert die Kanal-Stufe').toBe('HIGH');
				if (kind === 'vergleich') {
					// #3276: kein hourly_metrics-Roundtrip mehr (Stundenverlauf nur noch in „Was steht wo“).
					// Rumpf-Abgleich compare-layout-tab-dissolution AC-6 (#1360 F002): das Feld
					// des abgeschafften Layout-Reiters taucht am Anlege-Pfad nicht wieder auf.
					expect(
						(s.display_config as Rumpf).top_n,
						'AN-6: angelegter Vergleich trägt wieder display_config.top_n'
					).toBeUndefined();
					expect(
						(s.display_config as Rumpf).channel_layouts,
						'AN-6: angelegter Vergleich trägt im Roundtrip die channel_layouts-Attrappe'
					).toBeUndefined();
				}

				// #2795 S3b 1b (AC-15/AC-17): die Kanal-Tabelle des Hubs zeigt die Dringlichkeit nur für einen
				// VERBUNDENEN Kanal mit eingeschaltetem Alarm. Der Env-Admin hat kein Telegram; wie in
				// hub-versand-inline-bearbeiten VI-1 wird NUR die Profil-Lesung im Browser um eine Test-Chat-ID
				// ergänzt (kein Profil wird verändert). Ist der Telegram-Alarm aus, schaltet der Fall ihn ein —
				// die angezeigte Stufe muss die beim Anlegen gewählte sein, nicht die Vorgabe „gering“.
				await page.route('**/api/auth/profile', async (route) => {
					if (route.request().method() !== 'GET') return route.continue();
					const echt = await route.fetch();
					const profil = (await echt.json()) as Record<string, unknown>;
					await route.fulfill({ response: echt, json: { ...profil, telegram_chat_id: 'e2e-an6-test-chat' } });
				});
				await openHub(page, kind, id, { tab: 'zustellung' });
				const tgAlarm = page.locator('[data-testid="zustellung-tab"]:visible [data-testid="zustellung-kanal-telegram-alarm"]');
				await expect(tgAlarm, 'AN-6: Telegram-Alarm in der Kanal-Tabelle fehlt').toBeVisible({ timeout: 15_000 });
				if ((await tgAlarm.getAttribute('aria-checked')) !== 'true') await tgAlarm.click();
				await expect(
					page.locator('[data-testid="zustellung-tab"]:visible [data-testid="zustellung-kanal-telegram-dringlichkeit-HIGH"]'),
					'AN-6: Reiter Zustellung zeigt die gewählte Stufe nicht'
				).toHaveAttribute('aria-checked', 'true', { timeout: 15_000 });
				await page.unroute('**/api/auth/profile');
			} finally {
				await aufraeumen(page.request, kind, name, post.ids);
			}
		});

		test(`AN-7 (${kind}): Doppelklick auf den Abschluss ⇒ genau EIN POST, genau EIN neues Objekt`, async ({ page }) => {
			const name = einName('AN7');
			const post = postMitschnitt(page, kind);
			try {
				await anlegenPflicht(page, kind, { name });
				await bisAlarme(page, kind);
				const abschluss = sel.abschluss(page);
				await expect(abschluss).toBeEnabled({ timeout: 15_000 });
				const antwortKommt = anlegePost(page, kind);
				await abschluss.dblclick();
				const antwort = await antwortKommt;
				expect([200, 201]).toContain(antwort.status());
				await bleibtBei(() => post.rumpfe.length, 1, 2_000, 'AN-7: Doppelklick löst mehr als EINEN POST aus');
				expect(await eintraegeMitNamen(page.request, kind, name), 'AN-7: genau ein neues Objekt in der Liste').toHaveLength(1);
			} finally {
				await aufraeumen(page.request, kind, name, post.ids);
			}
		});

		test(`AN-8 (${kind}): Abbrechen aus dem fertigen Zustand ⇒ Liste, KEIN POST, kein neues Objekt`, async ({ page }) => {
			const name = einName('AN8');
			const post = postMitschnitt(page, kind);
			try {
				await anlegenPflicht(page, kind, { name });
				// Fertiger Zustand: der Trip speichert beim Verlassen sonst selbst (beforeNavigate).
				await bisAlarme(page, kind);
				await expect(sel.abschluss(page)).toBeEnabled({ timeout: 15_000 });
				// #2837 S2 (AC-5/AC-8): Lage dreht — Abbrechen unten links im Desktop-Fuß, Hauptaktion
				// rechts daneben in derselben Zeile, beide im Fuß (sel.abbrechen ist auf den Fuß gescopt).
				await expect(sel.abbrechen(page), 'AN-8: Abbrechen steht nicht im Desktop-Fuß').toHaveCount(1);
				await expect(sel.desktopFuss(page).filter({ has: sel.abschluss(page) }), 'AN-8: Abschluss nicht im Desktop-Fuß').toHaveCount(1);
				const ab = (await sel.abbrechen(page).boundingBox())!;
				const hb = (await sel.abschluss(page).boundingBox())!;
				expect(ab.x + ab.width, 'AN-8: Abbrechen steht nicht links der Hauptaktion').toBeLessThan(hb.x);
				expect(Math.abs(ab.y + ab.height / 2 - (hb.y + hb.height / 2)), 'AN-8: Abbrechen und Hauptaktion nicht in einer Zeile').toBeLessThanOrEqual(8);
				await sel.abbrechen(page).click();
				await expect.poll(() => new URL(page.url()).pathname, { message: 'AN-8: Abbrechen führt nicht zur Liste' }).toBe(
					LISTE_SEL[kind].url
				);
				await bleibtBei(() => post.rumpfe.length, 0, 1_500, 'AN-8: Abbrechen darf keinen POST senden');
				expect(await eintraegeMitNamen(page.request, kind, name), 'AN-8: Abbrechen hat ein Objekt angelegt').toHaveLength(0);
			} finally {
				await aufraeumen(page.request, kind, name, post.ids);
			}
		});

		// AN-13 — #2347 S4 Teil D: Alt compare-flow-navigation AC-26/AC-27 „echter Klick auf
		// ‚+ Neuer Vergleich' statt goto". AN-6/AN-8 öffnen die Anlege-Seite per goto; hier
		// der Einstieg über den Knopf der Desktop-Liste und das Abbrechen aus dem leeren Zustand.
		test(`AN-13 (${kind}): echter Klick auf „Neu" in der Desktop-Liste ⇒ Anlege-Seite im 1. Schritt; Abbrechen ⇒ Liste, KEIN POST`, async ({
			page
		}) => {
			const liste = LISTE_SEL[kind];
			const post = postMitschnitt(page, kind);
			await page.goto(liste.url);
			const neu = page
				.locator('a:visible, button:visible')
				.filter({ hasText: new RegExp(`^\\s*${regexText(liste.neuDesktop)}\\s*$`) });
			await expect(neu, `AN-13: genau ein Desktop-Knopf „${liste.neuDesktop}" in der Liste`).toHaveCount(1, {
				timeout: 15_000
			});
			await neu.click();
			await expect
				.poll(() => new URL(page.url()).pathname, { message: 'AN-13: „Neu" führt nicht zur Anlege-Seite' })
				.toBe(liste.anlegeUrl);
			await expect(sel.reiter(page, sel.ersterSchritt)).toBeVisible({ timeout: 15_000 });
			await erwarteZustand(page, kind, sel.ersterSchritt, { aktiv: true }, 'AN-13: Anlege-Seite startet nicht im 1. Schritt');

			await sel.abbrechen(page).click();
			await expect
				.poll(() => new URL(page.url()).pathname, { message: 'AN-13: Abbrechen führt nicht zur Liste' })
				.toBe(liste.url);
			await bleibtBei(() => post.rumpfe.length, 0, 1_500, 'AN-13: Einstieg und Abbrechen dürfen keinen POST senden');
		});

		// AN-15 — #2347 S4 Teil E: Alt compare-editor-fidelity-s8d AC-17/AC-18 (Desktop-
		// Weiter-Füße der Schwanz-Schritte). Rumpf-Abgleich: Weiter aus Wetter-Metriken ⇒
		// Wertebereiche, Weiter aus Wertebereiche ⇒ Alarme, danach kein weiterer Schritt
		// (alt: kein „continue-versand"/Versand-Reiter; hier strenger: im Alarme-Schritt
		// ist GAR KEIN Weiter-Fuß der Art sichtbar) und der Abschluss ist frei. Zusätzlich:
		// der Weg über die Weiter-Füße legt nichts an. Trip-Kennungen sind mit Teil E
		// nachgetragen (TripNewEditor.svelte, dem Vergleich angeglichen).
		// #2794 S3a (Spec feat_2794_s3a_teil2_leiste.md AC-6): Wetter ⇒ Zustellung, danach kein Weiter.
		test(`AN-15 (${kind}): Desktop-Weiter-Füße — Wetter ⇒ Zustellung, danach kein Weiter mehr, Abschluss frei`, async ({
			page
		}) => {
			const name = einName('AN15');
			const post = postMitschnitt(page, kind);
			try {
				await anlegenPflicht(page, kind, { name });
				await schrittOeffnen(page, kind, 'wetter');
				const zuZustellung = sel.weiterNach.zustellung(page);
				await expect(zuZustellung, 'AN-15: Weiter-Fuß „Zustellung einrichten →" fehlt').toBeVisible({ timeout: 15_000 });
				await expect(zuZustellung).toHaveText(/Zustellung einrichten →/);
				// #2837 S2 (AC-11): Weiter ist bei beiden Arten `Btn accent`.
				await expect(zuZustellung, 'AN-15: Weiter ist kein Btn accent').toHaveAttribute('data-variant', 'accent');
				await zuZustellung.click();
				await erwarteZustand(page, kind, 'zustellung', { aktiv: true }, 'AN-15: Weiter-Fuß führt nicht nach Zustellung');

				await expect(
					page.locator(`[data-testid^="${sel.weiterPraefix}"]:visible`),
					'AN-15: im letzten Schritt Zustellung steht noch ein Weiter-Fuß'
				).toHaveCount(0);
				await expect(sel.abschluss(page), 'AN-15: Abschluss nach dem Weg über die Weiter-Füße gesperrt').toBeEnabled({
					timeout: 10_000
				});
				// #2837 S2 (AC-8): Hauptaktion unten im Desktop-Fuß als `Btn primary`.
				await expect(sel.desktopFuss(page).filter({ has: sel.abschluss(page) }), 'AN-15: Abschluss nicht im Desktop-Fuß').toHaveCount(1);
				await expect(sel.abschluss(page), 'AN-15: Abschluss ist kein Btn primary').toHaveAttribute('data-variant', 'primary');
				await bleibtBei(() => post.rumpfe.length, 0, 1_500, 'AN-15: der Weg über die Weiter-Füße darf nichts anlegen');
			} finally {
				await aufraeumen(page.request, kind, name, post.ids);
			}
		});
	}
});

// ─── AN-9, AN-10 (mobil 390×844) ──────────────────────────────────────────────
test.describe('Anlege-Ablauf (mobil 390)', () => {
	test.beforeEach(async ({ page }) => {
		await page.setViewportSize(MOBIL);
	});

	for (const kind of HUB_KINDS) {
		const sel = ANLEGE_SEL[kind];
		const kopf = (page: Page) => page.locator('[data-slot="page-header"]:visible');

		test(`AN-9 (${kind}): CTA wechselt je Schritt, Abschluss erst im letzten Schritt im Sticky-Footer, ein Kopf, Titel wechselt, Zurück ⇒ Liste`, async ({
			page
		}) => {
			const name = einName('AN9');
			const post = postMitschnitt(page, kind);
			try {
				await page.goto(sel.url);
				await expect(kopf(page), 'AN-9: genau ein Seitenkopf').toHaveCount(1, { timeout: 15_000 });
				await expect(kopf(page).locator('h1')).toHaveText(SCHRITT_TITEL[kind][sel.ersterSchritt]);
				// Rumpf-Abgleich s8d AC-15: keine App-Leiste neben dem Seitenkopf.
				await expect(page.getByTestId('top-app-bar'), 'AN-9: App-Leiste zusätzlich zum Seitenkopf').toHaveCount(0);
				await expect(sel.abschluss(page, true), 'AN-9: Abschluss schon im 1. Schritt sichtbar').toBeHidden();

				await anlegenPflicht(page, kind, { name, mobil: true });
				const ctaTexte: string[] = [];
				for (const id of [sel.punkteSchritt, 'wetter']) {
					if (id !== sel.punkteSchritt) await schrittOeffnen(page, kind, id, true);
					await expect(kopf(page)).toHaveCount(1);
					await expect(kopf(page).locator('h1'), `AN-9: Titel im Schritt „${id}"`).toHaveText(SCHRITT_TITEL[kind][id]);
					await expect(sel.abschluss(page, true), `AN-9: Abschluss schon im Schritt „${id}" sichtbar`).toBeHidden();
					ctaTexte.push((await sel.mobilFooter(page).innerText()).trim());
				}
				expect(new Set(ctaTexte).size, `AN-9: CTA-Beschriftung wechselt nicht je Schritt: ${JSON.stringify(ctaTexte)}`).toBe(
					ctaTexte.length
				);

				await schrittOeffnen(page, kind, 'zustellung', true);
				await expect(kopf(page).locator('h1')).toHaveText(SCHRITT_TITEL[kind].zustellung);
				await expect(sel.alleReiterMobil(page).last(), 'AN-9: Zustellung ist nicht der letzte Schritt').toContainText('Zustellung');
				const abschluss = sel.abschluss(page, true);
				await expect(abschluss, 'AN-9: Abschluss fehlt im letzten Schritt').toBeVisible();
				await expect(
					sel.mobilFooter(page).filter({ has: abschluss }),
					'AN-9: Abschluss steht nicht im Sticky-Footer'
				).toHaveCount(1);
				await expect(abschluss).toContainText(sel.abschlussLabel);
				// Rumpf-Abgleich s8d AC-15: im letzten Schritt ist der Abschluss frei.
				await expect(abschluss, 'AN-9: Abschluss im letzten Schritt gesperrt').toBeEnabled();

				await page.locator('[aria-label^="Zurück"]:visible').first().click();
				await expect.poll(() => new URL(page.url()).pathname, { message: 'AN-9: Zurück führt nicht zur Liste' }).toBe(
					LISTE_SEL[kind].url
				);
				// Rumpf-Abgleich s8d AC-15: nach der Rück-Navigation steht genau der Listen-Kopf,
				// kein Anlege-Kopf hängt nach.
				await expect(kopf(page), 'AN-9: nach Zurück mehr als ein Seitenkopf').toHaveCount(1, { timeout: 10_000 });
				await expect(kopf(page).locator('h1'), 'AN-9: nach Zurück steht nicht der Listen-Kopf').toHaveText(
					LISTE_SEL[kind].titel
				);
			} finally {
				await aufraeumen(page.request, kind, name, post.ids);
			}
		});

		test(`AN-10 (${kind}): Alarme-Schritt zeigt die Stufen-Auswahl auf „gering", ohne Geste ist im POST keine Stufe gesetzt`, async ({
			page
		}) => {
			const name = einName('AN10');
			const post = postMitschnitt(page, kind);
			try {
				// #3332 (AC-9) / #3333 (AC-10): in beiden Anlegeseiten steht die Kanal-Stufe im Reiter Zustellung, sichtbar
				// nur für einen VERBUNDENEN Kanal — wie AN-6 ergänzt nur die Profil-Lesung eine Test-Chat-ID (nichts wird verändert).
				await page.route('**/api/auth/profile', async (route) => {
					if (route.request().method() !== 'GET') return route.continue();
					const echt = await route.fetch();
					const profil = (await echt.json()) as Record<string, unknown>;
					await route.fulfill({ response: echt, json: { ...profil, telegram_chat_id: 'e2e-an10-test-chat' } });
				});
				await anlegenPflicht(page, kind, { name, mobil: true });
				await bisAlarme(page, kind, true);
				// #3332 (D1) / #3333 (D2): beide Anlegeseiten im Reiter Zustellung (Segment, aria-checked).
				const gruppe = page.locator('[data-testid="zustellung-tab"]:visible [data-testid="zustellung-kanal-telegram-dringlichkeit"]').first();
				await expect(gruppe, 'AN-10: Stufen-Auswahl im Zustellungs-Schritt fehlt').toBeVisible({ timeout: 15_000 });
				const gering = gruppe.locator('[data-testid="zustellung-kanal-telegram-dringlichkeit-LOW"]');
				await expect(gering).toHaveText('gering');
				await expect(gering, 'AN-10: Startwert ist nicht „gering"').toHaveAttribute('aria-checked', 'true');

				const antwortKommt = anlegePost(page, kind);
				await sel.abschluss(page, true).click();
				const antwort = await antwortKommt;
				expect([200, 201]).toContain(antwort.status());
				// #2801 (ADR-0131): Startwert je Kanal ist die Vorbelegung, nicht pauschal „gering".
				const vorbelegung: Record<string, string> = { email: 'LOW', telegram: 'LOW', sms: 'MODERATE', premium_sms: 'HIGH' };
				const gesetzt = Object.entries(schwellen((antwort.request().postDataJSON() ?? {}) as Rumpf)).filter(
					([kanal, stufe]) => stufe !== (vorbelegung[kanal] ?? 'LOW')
				);
				expect(gesetzt, 'AN-10: ohne Geste darf keine Kanal-Stufe von ihrer Vorbelegung abweichen').toEqual([]);
			} finally {
				await aufraeumen(page.request, kind, name, post.ids);
			}
		});

		// AN-14 — #2347 S4 Teil D: Alt compare-editor-fidelity-s8d AC-8..AC-12 (mobile CTA je
		// Schritt mit festem Wortlaut). AN-9 prüft nur „Beschriftung wechselt"; hier der
		// Wortlaut je Pflichtschritt, der Weg per CTA-Klick (nicht per Reiter), die
		// gesperrte CTA ohne Namen (Alt s8d AC-8, Teil E: beim Trip nachgezogen) und das
		// gesperrte Punkte-Gate.
		test(`AN-14 (${kind}): mobile CTA-Kette — fester Wortlaut je Pflichtschritt, CTA-Klick führt weiter, Punkte-Gate gesperrt, Abschluss erst im Alarme-Schritt`, async ({
			page
		}) => {
			const k = CTA_KETTE[kind];
			const name = einName('AN14');
			const post = postMitschnitt(page, kind);
			const cta = (text: string | RegExp) =>
				sel.mobilFooter(page).getByRole('button', typeof text === 'string' ? { name: text, exact: true } : { name: text });
			try {
				await page.goto(sel.url);
				await expect(cta(k.ohneName), 'AN-14: CTA ohne Namen trägt nicht den Hinweis').toBeVisible({ timeout: 15_000 });
				await expect(cta(k.ersterWeiter), 'AN-14: Weiter-CTA schon ohne Namen').toHaveCount(0);
				// Alt s8d AC-8: echtes `disabled`-Attribut, kein reiner Stil-Zustand.
				await expect(cta(k.ohneName), 'AN-14: CTA ohne Namen ist nicht gesperrt').toBeDisabled();
				await cta(k.ohneName).click({ force: true });
				await erwarteZustand(page, kind, sel.ersterSchritt, { aktiv: true }, 'AN-14: CTA ohne Namen wechselt den Schritt', true);
				await erwarteZustand(page, kind, sel.punkteSchritt, { aktiv: false }, 'AN-14: CTA ohne Namen öffnet den Punkte-Schritt', true);

				await anlegenPflicht(page, kind, { name, mobil: true, nurKopf: true });
				await expect(cta(k.ersterWeiter), 'AN-14: Weiter-CTA nach den Pflichtangaben').toBeEnabled({ timeout: 10_000 });
				await cta(k.ersterWeiter).click();
				await erwarteZustand(page, kind, sel.punkteSchritt, { aktiv: true }, 'AN-14: Weiter-CTA führt nicht in den Punkte-Schritt', true);
				await expect(cta(k.punkteGate), 'AN-14: Punkte-Gate ohne GPX bzw. Orte fehlt').toBeVisible({ timeout: 10_000 });
				await expect(cta(k.punkteGate), 'AN-14: Punkte-Gate ist nicht gesperrt').toBeDisabled();
				await expect(cta(k.punkteWeiter), 'AN-14: Weiter aus dem Punkte-Schritt ohne GPX bzw. Orte').toHaveCount(0);

				await anlegenPflicht(page, kind, { name, mobil: true });
				await erwarteZustand(page, kind, sel.punkteSchritt, { aktiv: true }, 'AN-14: Pflichtangaben enden nicht im Punkte-Schritt', true);
				await expect(cta(k.punkteGate), 'AN-14: Punkte-Gate bleibt nach GPX bzw. Orten stehen').toHaveCount(0, {
					timeout: 15_000
				});
				await expect(cta(k.punkteWeiter)).toBeEnabled();
				await cta(k.punkteWeiter).click();
				await erwarteZustand(page, kind, 'wetter', { aktiv: true }, 'AN-14: Weiter aus dem Punkte-Schritt führt nicht in Wetter', true);

				for (const [von, text, nach] of WEITER_GEMEINSAM) {
					await expect(cta(text), `AN-14: CTA „${text}" fehlt im Schritt „${von}"`).toBeEnabled({ timeout: 10_000 });
					await expect(sel.abschluss(page, true), `AN-14: Abschluss schon im Schritt „${von}"`).toBeHidden();
					await cta(text).click();
					await erwarteZustand(page, kind, nach, { aktiv: true }, `AN-14: CTA „${text}" führt nicht nach „${nach}"`, true);
				}
				const abschluss = sel.abschluss(page, true);
				await expect(abschluss, 'AN-14: Abschluss im Alarme-Schritt fehlt').toBeVisible();
				await expect(sel.mobilFooter(page).filter({ has: abschluss }), 'AN-14: Abschluss nicht im Sticky-Footer').toHaveCount(1);
				await expect(abschluss).toContainText(sel.abschlussLabel);
				await expect(abschluss, 'AN-14: Abschluss nach dem Pflichtweg per CTA gesperrt').toBeEnabled();
				expect(post.rumpfe, 'AN-14: der CTA-Weg darf nichts anlegen').toHaveLength(0);
			} finally {
				await aufraeumen(page.request, kind, name, post.ids);
			}
		});
	}
});

// ─── AN-11 (Desktop) ──────────────────────────────────────────────────────────
for (const kind of HUB_KINDS) {
	const sel = ANLEGE_SEL[kind];
	// #2794 S3a: vier Schritte; Inhalt je Schritt: Wetter = Metrik-Oberfläche + Wertebereiche,
	// Zustellung = Reiter Zustellung (#3962: der alte Alarme-Block ist entfallen).
	const INHALT_JE_SCHRITT: Record<string, ReadonlyArray<'wetter-metriken' | 'wertebereiche' | 'zustellung'>> = {
		wetter: ['wetter-metriken', 'wertebereiche'],
		zustellung: ['zustellung']
	};
	test(`AN-11 (${kind}): alle vier Schritte mit echten Etappen bzw. Orten ⇒ kein pageerror, Inhalt sichtbar`, async ({
		page
	}) => {
		const fehler: string[] = [];
		page.on('pageerror', (e) => fehler.push(e.message));
		await page.setViewportSize(DESKTOP);
		await anlegenPflicht(page, kind, { name: einName('AN11') });
		for (const id of sel.schritte) {
			await schrittOeffnen(page, kind, id);
			for (const inhalt of INHALT_JE_SCHRITT[id] ?? []) {
				await expect(sel.inhalt[inhalt](page), `AN-11: Inhalt „${inhalt}" des Schritts „${id}" fehlt`).toBeVisible({ timeout: 15_000 });
			}
		}
		// #3962 AC-1/AC-2: im letzten Schritt (Zustellung) steht kein alter Alarme-Block, auch nicht verborgen.
		await expect(page.getByTestId('alarme-tab'), '#3962: alter Alarme-Block noch im Anlegen').toHaveCount(0);
		expect(fehler, 'AN-11: pageerror beim Durchklicken').toEqual([]);
	});
}

// ─── AN-12 (nur vergleich, Kind-Kontrast) ─────────────────────────────────────
// Echtes Compare-Eigen (Spec „Kind-Kontraste" AN-12): der Stundenverlauf steht in
// COMPARE_ONLY_SECTIONS (#2346 S3), Temperatur Max/Min ist Vergleichs-Vokabular
// (Trip führt eine Zeile `temperature`), die Layout-Attrappe war Vergleichs-
// spezifisch (#1301). Der Trip hat keinen Zweig.
test('AN-12 (vergleich): kein eigener Stundenverlauf-Schalter (#3276), keine Layout-Attrappe, Temperatur als eine Zeile ohne Aggregationswahl', async ({
	page
}) => {
	const kind: HubKind = 'vergleich';
	await page.setViewportSize(DESKTOP);
	await anlegenPflicht(page, kind, { name: einName('AN12') });
	// Die Kette ist gesperrt: Zustellung öffnet erst nach dem Besuch von Wetter.
	await schrittOeffnen(page, kind, 'wetter');
	await schrittOeffnen(page, kind, 'zustellung');

	// #3276 (Spec feat_3276_vergleich_altfelder_entfernen.md AC-3/AC-6): die Stundenverlauf-Steuerung
	// des Vergleichs ist entfernt; eingestellt wird nur noch in der Karte „Was steht wo“.
	await expect(page.locator('[data-testid="compare-layout-hourly-enabled-toggle"]')).toHaveCount(0);
	await expect(page.locator('[data-testid="compare-layout-hourly-metrics"]')).toHaveCount(0);
	await expect(page.locator('[data-testid="weather-metrics-stundenverlauf"]')).toHaveCount(0);

	// Alt slice4 AC-11 / flow Slice 4 AC-9 „keine channel_layouts-Attrappe". #3333 (D2, AC-1): der Schritt
	// Zustellung ist der Reiter Zustellung wie im Hub; das Alt-Panel samt Karte „Layout je Kanal“
	// (Reihenfolge, Kanal-Umschalter `channel-tab-<kanal>`, #3301 wirkungslos) ist aus dem Orte-Anlegen
	// verschwunden. Geprüft wird: (1) der Reiter steht da, Reihenfolge-Karte und Kanal-Umschalter nicht — kein
	// eigener Kanal-Reiter, kein Anlege-Schritt „Layout"/„Versand", keine Layout-Vorschau; (2) der Anlege-POST
	// und der Roundtrip tragen keine `channel_layouts`-Attrappe (AN-6, Zweig vergleich).
	await expect(page.locator('.cm-desktop [data-testid="zustellung-tab"][data-context="vergleich"]'), 'AN-12: Reiter Zustellung fehlt').toBeVisible({ timeout: 10_000 });
	await expect(page.locator('[data-testid="weather-metrics-vergleich-reihenfolge"]'), 'AN-12: Karte „Layout je Kanal“ noch im Anlegen (#3301)').toHaveCount(0);
	await expect(
		page.locator('.cm-desktop [data-testid="channel-tab-email"]'),
		'AN-12: Kanal-Umschalter des Alt-Panels noch im Anlegen'
	).toHaveCount(0);
	await expect(page.locator('[data-testid="compare-editor-tab-layout"]'), 'AN-12: eigener Anlege-Schritt „Layout"').toHaveCount(0);
	await expect(page.locator('[data-testid="compare-editor-tab-versand"]'), 'AN-12: eigener Anlege-Schritt „Versand"').toHaveCount(0);
	await expect(page.locator('[data-testid="compare-step4-layout-preview"]')).toHaveCount(0);

	// #2794 Teil 3 (Spec feat_2794_s3a_teil3_wetter.md §4 und AC-15: „keine Aggregationswahl"): der
	// Schritt Wetter ist der WetterTab mit EINER Zeile „Temperatur"; die getrennt anhakbaren Max/Min-
	// Optionen der alten Vergleichs-Metrikliste entfallen fachlich. Geprüft wird deshalb, dass die
	// Temperatur-Zeile da ist und KEINE Aggregations-Option mehr angeboten wird.
	await schrittOeffnen(page, kind, 'wetter');
	const reiter = page.locator('.cm-desktop [data-testid="wetter-tab"][data-context="vergleich"]');
	await expect(reiter).toBeVisible({ timeout: 10_000 });
	await expect(reiter.getByTestId('wetter-tab-laden')).toHaveCount(0, { timeout: 10_000 });
	await expect(reiter.getByTestId('wetter-zeile-temperature'), 'AN-12: Temperatur-Zeile fehlt im Schritt Wetter').toBeVisible();
	await expect(
		page.locator('.cm-desktop [data-testid^="weather-metrics-vergleich-option-"]'),
		'AN-12: Aggregationswahl (Max/Min) im Schritt Wetter, AC-15 verbietet sie'
	).toHaveCount(0);
});

// ─── AN-neu-1/AN-neu-2 (nur vergleich, #3374) ─────────────────────────────────
// Aus layout-tab-vergleich AC-4/AC-8 übertragen. Compare-eigen wie das Original: die Sperre hängt an den
// Orten (Trip: an Etappen, AN-1), die 390-px-Messung galt dem Anlege-Schritt Zustellung des Vergleichs.
test('AN-neu-1 (vergleich): ohne Orte bleibt der Schritt Zustellung gesperrt, ein Klick wechselt nicht', async ({ page }) => {
	const kind: HubKind = 'vergleich';
	const sel = ANLEGE_SEL[kind];
	await page.setViewportSize(DESKTOP);
	await anlegenPflicht(page, kind, { name: einName('ANneu1'), nurKopf: true });
	const zustellung = sel.reiter(page, 'zustellung');
	await expect(zustellung).toBeVisible({ timeout: 15_000 });
	await erwarteZustand(page, kind, 'zustellung', { gesperrt: true }, 'AN-neu-1: Zustellung ohne Orte nicht gesperrt');
	await zustellung.click({ force: true });
	await erwarteZustand(page, kind, sel.ersterSchritt, { aktiv: true }, 'AN-neu-1: Klick auf die gesperrte Zustellung wechselt');
	await erwarteZustand(page, kind, 'zustellung', { aktiv: false, gesperrt: true }, 'AN-neu-1: gesperrte Zustellung wurde aktiv');
	await expect(page.locator('[data-testid="zustellung-tab"]:visible'), 'AN-neu-1: Inhalt der Zustellung sichtbar').toHaveCount(0);
});

// #3976 (Spec fix-3976-orte-anlegen-vorlage.md AC-1/AC-2): neue Orte starten genau mit der Vorlage. Nur
// Vergleich: beim Trip prüft das der eigene Anlege-Weg (AN-6, #3358). Soll = GET /api/templates, begrenzt auf
// die Größen, die ein Orte-Briefing ausgeben kann (GET /api/compare/metrics).
test('AN-neu-3 (vergleich, #3976): Schritt Wetter zeigt „unverändert" (Computer und 390 px); „Mit Standardwerten speichern" sendet dieselbe Auswahl', async ({ page }) => {
	const kind: HubKind = 'vergleich';
	const name = einName('ANneu3');
	const post = postMitschnitt(page, kind);
	const vorlagen = (await (await page.request.get('/api/templates')).json()) as Array<{ id: string; ampel: { metrics: Record<string, { enabled?: boolean }> } }>;
	const katalog = (await (await page.request.get('/api/compare/metrics')).json()) as { metrics: Array<{ metric_id: string }> };
	const ausgebbar = new Set(katalog.metrics.map((m) => m.metric_id));
	const allgemein = vorlagen.find((v) => v.id === 'allgemein')!.ampel.metrics;
	const soll = Object.keys(allgemein).filter((id) => allgemein[id].enabled && ausgebbar.has(id)).sort();
	expect(soll.length, 'Messaufbau: Vorlage muss kleiner sein als „alle Größen"').toBeLessThan(ausgebbar.size);
	try {
		for (const [viewport, huelle] of [[DESKTOP, 'cm-desktop'], [MOBIL, 'cm-mobile']] as const) {
			const mobil = huelle === 'cm-mobile';
			await anlegenPflicht(page, kind, { name, mobil, viewport });
			await schrittOeffnen(page, kind, 'wetter', mobil);
			const reiter = page.locator(`.${huelle} [data-testid="wetter-tab"][data-context="vergleich"]`);
			await expect(reiter.getByTestId('wetter-vorlage-status'), `AN-neu-3 (${huelle}): Vorlage meldet Abweichungen`).toHaveText('unverändert', { timeout: 15_000 });
			const zeilen = await reiter.locator('[data-testid^="wetter-zeile-entfernen-"]').evaluateAll((z) => z.map((e) => e.getAttribute('data-testid')!.replace('wetter-zeile-entfernen-', '')));
			expect(zeilen.sort(), `AN-neu-3 (${huelle}): eingeschaltete Größen`).toEqual(soll);
		}

		await anlegenPflicht(page, kind, { name, viewport: DESKTOP });
		const knopf = page.getByTestId('cm-desktop-footer').getByTestId('compare-editor-standardwerte');
		await expect(knopf).toBeEnabled({ timeout: 15_000 });
		const antwortKommt = anlegePost(page, kind);
		await knopf.click();
		const antwort = await antwortKommt;
		expect(antwort.ok(), `AN-neu-3: POST HTTP ${antwort.status()}`).toBeTruthy();
		expect(post.rumpfe, 'AN-neu-3: genau ein Speicherauftrag').toHaveLength(1);
		const groessen = (r: Rumpf) => [...new Set((((r.display_config as Rumpf)?.active_metrics as Array<{ metric_id: string }> | undefined) ?? []).map((m) => m.metric_id))].sort();
		expect(groessen(post.rumpfe[0]), 'AN-neu-3: Auswahl der Vorlage fehlt im Speicherauftrag').toEqual(soll);
		const { id } = (await antwort.json()) as { id: string };
		expect(groessen(await stand(page.request, kind, id)), 'AN-neu-3: gespeicherte Auswahl').toEqual(soll);
	} finally {
		await aufraeumen(page.request, kind, name, post.ids);
	}
});

test('AN-neu-2 (vergleich, 390 px): Schritt Zustellung ist offen und die Seite scrollt nicht waagerecht', async ({ page }) => {
	const kind: HubKind = 'vergleich';
	const name = einName('ANneu2');
	const post = postMitschnitt(page, kind);
	try {
		await anlegenPflicht(page, kind, { name, mobil: true, viewport: MOBIL });
		await bisAlarme(page, kind, true);
		await expect(page.locator('[data-testid="zustellung-tab"]:visible'), 'AN-neu-2: Inhalt der Zustellung fehlt').toBeVisible({ timeout: 15_000 });
		// Überstand = scrollWidth − clientWidth der Seite; ≤ 0 heißt: kein waagerechtes Scrollen.
		await expect
			.poll(() => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), {
				message: 'AN-neu-2: Seite scrollt bei 390 px waagerecht (scrollWidth > clientWidth)',
				timeout: 10_000
			})
			.toBeLessThanOrEqual(0);
		expect(page.viewportSize()?.width, 'Messaufbau: 390 px').toBe(MOBIL.width);
	} finally {
		await aufraeumen(page.request, kind, name, post.ids);
	}
});
