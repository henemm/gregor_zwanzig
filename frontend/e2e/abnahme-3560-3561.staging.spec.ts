// Messung #3560/#3561 auf Staging (nur /e2e-verify, nie Produktion). Schreibt Rohwerte nach $MESS_OUT.
import { test, expect, request as pwRequest, type Page } from '@playwright/test';
import { writeFileSync } from 'node:fs';
import { pruefkontoZugang, seedIds } from './pruefkontoZugang.ts';
import { oeffneKarte } from './was-steht-wo.helpers';

const OUT = process.env.MESS_OUT ?? 'mess.json';
const ergebnis: any[] = [];

test.describe.configure({ mode: 'serial' });

async function messe(page: Page) {
	return page.evaluate(() => {
		const sichtbar = (e: Element) => (e as HTMLElement).getClientRects().length > 0;
		const karte = document.querySelector('[data-testid="was-steht-wo"]') as HTMLElement;
		const stil = (e: Element, ...k: string[]) => {
			const s = getComputedStyle(e);
			return Object.fromEntries(k.map((x) => [x, (s as any)[x]]));
		};
		const zerrissen: string[] = [];
		const hinweise: any[] = [];
		const sel = '.et-kopfzelle, .et-marke, em[data-slot="haken-grund"]';
		for (const el of Array.from(karte.querySelectorAll(sel)).filter(sichtbar)) {
			const s = stil(el, 'hyphens', 'overflowWrap', 'fontSize', 'wordBreak');
			const woerter: any[] = [];
			const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
			let n: Node | null;
			while ((n = w.nextNode())) {
				const pe = (n as Text).parentElement!;
				if (!sichtbar(pe)) continue;
				const txt = n.textContent ?? '';
				for (const m of txt.matchAll(/\S+/g)) {
					const r = document.createRange();
					r.setStart(n, m.index!);
					r.setEnd(n, m.index! + m[0].length);
					const tops = Array.from(r.getClientRects()).filter((q) => q.width > 0).map((q) => Math.round(q.top));
					const zeilen = new Set(tops.map((t) => Math.round(t / 4))).size;
					woerter.push({ wort: m[0], zeilen });
					if (zeilen > 1 && !/[-‐‑]/.test(m[0])) zerrissen.push(m[0]);
				}
			}
			hinweise.push({ klasse: el.className || el.getAttribute('data-slot'), text: (el.textContent ?? '').trim(), ...s, woerter });
		}
		const nameBeisp = Array.from(karte.querySelectorAll('.et-name, .et-beispiel')).filter(sichtbar).map((e) => ({ k: e.className, hyphens: getComputedStyle(e).hyphens }));
		const wt = Array.from(document.querySelectorAll('.wt-zeile')).filter(sichtbar).map((z) => {
			const why = z.querySelector('.wt-why') as HTMLElement | null;
			return { id: z.getAttribute('data-testid'), pad: stil(z, 'paddingLeft', 'paddingRight'), why: why ? stil(why, 'lineHeight', 'marginTop', 'fontSize') : null };
		});
		const ez = Array.from(document.querySelectorAll('[data-slot="einstellungszeile"]')).filter(sichtbar).map((z) => {
			const b = z.querySelector('.ez-text b') as HTMLElement | null;
			const sm = z.querySelector('.ez-text small') as HTMLElement | null;
			return {
				titel: b?.textContent?.trim(),
				inKarte: !!z.closest('[data-testid="was-steht-wo"]'),
				abstand: b && sm ? +(sm.getBoundingClientRect().top - b.getBoundingClientRect().bottom).toFixed(2) : null,
				pad: stil(z, 'paddingLeft', 'paddingRight'),
				farbe: sm ? getComputedStyle(sm).color : null,
				linksTitel: b ? +b.getBoundingClientRect().left.toFixed(2) : null
			};
		});
		const sub = Array.from(karte.querySelectorAll('.wsw-sub')).filter(sichtbar).map((s) => {
			const r = s.getBoundingClientRect();
			const p = parseFloat(getComputedStyle(s).paddingLeft);
			return { text: s.textContent?.trim(), textLinks: +(r.left + p).toFixed(2), pad: getComputedStyle(s).paddingLeft };
		});
		return { zerrissen, hinweise, nameBeisp, wt, ez, sub, ueberlauf: document.documentElement.scrollWidth - document.documentElement.clientWidth };
	});
}

for (const lang of ['de', 'en'] as const) {
	test(`messen ${lang}`, async ({ browser }, info) => {
		const konto = pruefkontoZugang();
		const use = info.project.use;
		const api = await pwRequest.newContext({ baseURL: use.baseURL, httpCredentials: use.httpCredentials, ignoreHTTPSErrors: true });
		expect((await api.post('/api/auth/login', { data: { username: konto.user, password: konto.pass } })).ok()).toBeTruthy();
		const ids = await seedIds(api);
		const profilVorher = ((await (await api.get('/api/auth/profile')).json()) as any)?.language ?? 'de';
		try {
			if (profilVorher !== lang) test.skip(process.env.SPRACHE_WECHSELN !== '1', 'Profilsprache wird nicht geaendert');
			if (profilVorher !== lang) expect((await api.put('/api/auth/profile', { data: { language: lang } })).ok()).toBeTruthy();
			const cookies = (await api.storageState()).cookies;
			for (const breite of [390, 1280]) {
				for (const kind of ['route', 'vergleich'] as const) {
					const ctx = await browser.newContext({
						viewport: { width: breite, height: 900 },
						colorScheme: 'light',
						locale: lang === 'en' ? 'en-US' : 'de-DE',
						httpCredentials: use.httpCredentials,
						ignoreHTTPSErrors: true,
						serviceWorkers: 'block'
					});
					await ctx.addCookies(cookies);
					const page = await ctx.newPage();
					await oeffneKarte(page, kind, kind === 'route' ? ids.route : ids.vergleich);
					await page.waitForTimeout(800);
					const htmlLang = await page.evaluate(() => document.documentElement.lang);
					ergebnis.push({ lang, htmlLang, breite, kind, url: page.url().replace(/\?.*/, ''), ...(await messe(page)) });
					await ctx.close();
				}
			}
		} finally {
			if (profilVorher !== lang) await api.put('/api/auth/profile', { data: { language: profilVorher } });
			await api.dispose();
			writeFileSync(OUT, JSON.stringify(ergebnis, null, 1));
		}
	});
}
