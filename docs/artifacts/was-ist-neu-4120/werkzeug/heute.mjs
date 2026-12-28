import { chromium } from '/home/hem/gregor_zwanzig/frontend/node_modules/playwright/index.mjs';
const base = process.env.GZ_VALIDATION_URL || 'https://staging.gregor20.henemm.com';
const out = process.argv[2];
const browser = await chromium.launch();
const ctx = await browser.newContext({
  viewport: { width: 393, height: 852 }, deviceScaleFactor: 2, colorScheme: 'light', locale: 'de-DE',
  isMobile: true, hasTouch: true,
  httpCredentials: { username: process.env.GZ_VALIDATOR_USER, password: process.env.GZ_VALIDATOR_PASS },
  serviceWorkers: 'block'
});
const lctx = await browser.newContext({ httpCredentials: { username: process.env.GZ_VALIDATOR_USER, password: process.env.GZ_VALIDATOR_PASS } });
const lp = await lctx.newPage();
await lp.goto(base + '/login');
await lp.fill('input[name="username"]', process.env.GZ_AUTH_USER);
await lp.fill('input[name="password"]', process.env.GZ_AUTH_PASS);
await Promise.all([lp.waitForURL(u => !u.pathname.startsWith('/login'), { timeout: 20000 }), lp.click('form:has(input[name="password"]) button[type="submit"]:not([name])')]);
await ctx.addCookies(await lctx.cookies());
const page = await ctx.newPage();
await page.goto(base + '/');
await page.waitForTimeout(2500);
// Heute: Update-Hinweis — Markup und Stil 1:1 aus +layout.svelte (L301-339), Text aus dem Katalog
await page.evaluate(() => {
  const d = document.createElement('div');
  d.setAttribute('data-testid', 'update-hinweis-nachbau');
  d.style.cssText = 'position: fixed; left: 16px; right: 16px; bottom: calc(var(--g-nav-clearance) + var(--g-s-3)); z-index: 59; display: flex; flex-direction: column; gap: 10px; padding: 12px 16px; border-radius: var(--g-radius-lg, 0.75rem); background: var(--g-ink, #1a1a18); color: var(--g-paper, #f6f4ee); box-shadow: var(--g-elev-3, 0 8px 24px rgba(26,26,24,0.16)); font-size: 14px; line-height: 1.4;';
  d.innerHTML = '<div>Neue Version verfügbar. Wird erst auf Antippen geladen.</div><div style="display: flex; align-items: center; gap: 16px; justify-content: flex-end;"><button type="button" style="background: transparent; border: none; color: inherit; font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; font-family: var(--g-font-data); cursor: pointer; min-height: 44px; padding: 0 4px;">Später</button><button type="button" style="background: var(--g-paper, #f6f4ee); border: none; color: var(--g-ink, #1a1a18); font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; font-family: var(--g-font-data); cursor: pointer; min-height: 44px; padding: 0 16px; border-radius: var(--g-radius-md, 0.5rem);">Aktualisieren</button></div>';
  document.body.appendChild(d);
});
await page.screenshot({ path: out + '/heute-hinweis.png' });
await page.evaluate(() => document.querySelector('[data-testid="update-hinweis-nachbau"]')?.remove());
await page.getByTestId('konto-kreis').click();
await page.getByTestId('konto-sheet').waitFor();
await page.waitForTimeout(800);
// erfundener Name statt des Testkontos (öffentliches Repo)
await page.evaluate(() => { const n = document.querySelector('[data-testid="konto-sheet-name"]'); if (n) n.textContent = 'Anna Beispiel'; document.querySelectorAll('.konto__sub').forEach(e => e.textContent = 'anna'); const a = document.querySelector('.konto__avatar'); if (a) a.textContent = 'AB'; });
await page.screenshot({ path: out + '/heute-konto.png' });
await browser.close();
console.log('ok');
