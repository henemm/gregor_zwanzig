// Entwurfsbilder #4120: Entwurfs-Markup in die echte Staging-Seite einspritzen (echte Farben, Schriften, Abstände).
// Aufruf auf dem Server: set -a; . validator.env; GZ_AUTH_USER/PASS aus Staging-.env; node entwurf.mjs <ausgabe> [dark]
// Alle Neuerungen sind Beispieltexte für die Vorschau, keine echten Einträge.
import { chromium } from '/home/hem/gregor_zwanzig/frontend/node_modules/playwright/index.mjs';
const base = process.env.GZ_VALIDATION_URL || 'https://staging.gregor20.henemm.com';
const out = process.argv[2];
const dunkel = process.argv[3] === 'dark';
const sfx = dunkel ? '-dunkel' : '';
const creds = { username: process.env.GZ_VALIDATOR_USER, password: process.env.GZ_VALIDATOR_PASS };
const browser = await chromium.launch();
const ctx = await browser.newContext({
  viewport: { width: 393, height: 852 }, deviceScaleFactor: 2, colorScheme: dunkel ? 'dark' : 'light', locale: 'de-DE',
  isMobile: true, hasTouch: true, httpCredentials: creds, serviceWorkers: 'block'
});
const lctx = await browser.newContext({ httpCredentials: creds });
const lp = await lctx.newPage();
await lp.goto(base + '/login');
await lp.fill('input[name="username"]', process.env.GZ_AUTH_USER);
await lp.fill('input[name="password"]', process.env.GZ_AUTH_PASS);
await Promise.all([lp.waitForURL(u => !u.pathname.startsWith('/login'), { timeout: 20000 }), lp.click('form:has(input[name="password"]) button[type="submit"]:not([name])')]);
await ctx.addCookies(await lctx.cookies());
const page = await ctx.newPage();
if (dunkel) await page.addInitScript(() => { try { localStorage.setItem('gz-dark', '1'); } catch {} });

const NOTIZEN = [
  { n: 4, datum: '28.12.2026', kanal: 'App', satz: 'Neu im Konto-Menü: „Was ist neu“.', punkte: ['Die Liste zeigt alle Neuerungen, auch zu Mail, Telegram und SMS.', 'Der Hinweis auf eine neue Version sagt jetzt, was neu ist.'] },
  { n: 3, datum: '22.12.2026', kanal: 'Mail', satz: 'Die Morgen-Mail nennt die Schneefallgrenze je Etappe.', punkte: ['Sie steht in der Tabelle jeder Etappe, unter dem Wind.'] },
  { n: 2, datum: '18.12.2026', kanal: 'SMS', satz: 'Die SMS warnt früher vor Gewittern am Nachmittag.', punkte: ['Die Warnung kommt schon mit dem Abend-Briefing des Vortags.'] },
  { n: 1, datum: '15.12.2026', kanal: 'Telegram', satz: 'Telegram antwortet auf Wunsch auf Englisch.', punkte: ['Die Sprache stellst du in den Einstellungen um.'] }
];

await page.goto(base + '/');
await page.waitForTimeout(2500);
const pfeil = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--g-ink-4)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>';

// Hinweis-Karte: Stil 1:1 aus +layout.svelte, neu sind Titel, Satz und „Mehr“ (Vorbild Paula hinweisZeichnen).
async function karte(titel, notizen, auf, aktualisiert) {
  await page.evaluate(({ titel, notizen, auf, aktualisiert }) => {
    document.querySelector('[data-testid="entwurf-hinweis"]')?.remove();
    const knopf = 'background: transparent; border: none; color: inherit; font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; font-family: var(--g-font-data); min-height: 44px; padding: 0 4px;';
    const haupt = 'background: var(--g-paper, #f6f4ee); border: none; color: var(--g-ink, #1a1a18); font-size: 13px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; font-family: var(--g-font-data); min-height: 44px; padding: 0 16px; border-radius: var(--g-radius-md, 0.5rem);';
    const ul = p => '<ul style="margin: 2px 0 0; padding-left: 18px; list-style: disc;">' + p.map(x => '<li>' + x + '</li>').join('') + '</ul>';
    const satz = notizen.length > 1 ? notizen.length + ' Neuerungen seit deinem letzten Besuch.' : notizen[0].satz;
    let mitte = '';
    if (auf) mitte = notizen.map(n => (notizen.length > 1 ? '<div style="font-weight: 600; margin-top: 6px;">' + n.satz + '</div>' : '') + ul(n.punkte)).join('');
    else if (notizen.length > 1) mitte = ul(notizen.map(n => n.satz));
    const d = document.createElement('div');
    d.setAttribute('data-testid', 'entwurf-hinweis');
    d.style.cssText = 'position: fixed; left: 16px; right: 16px; bottom: calc(var(--g-nav-clearance) + var(--g-s-3)); z-index: 59; display: flex; flex-direction: column; gap: 6px; padding: 14px 16px 8px; border-radius: var(--g-radius-lg, 0.75rem); background: var(--g-ink, #1a1a18); color: var(--g-paper, #f6f4ee); box-shadow: var(--g-elev-3, 0 8px 24px rgba(26,26,24,0.16)); font-size: 14px; line-height: 1.4; max-height: 70vh; overflow: auto;';
    d.innerHTML = '<div style="font-size: 15px; font-weight: 600;">' + titel + '</div><div>' + satz + '</div>' + mitte +
      '<div style="display: flex; align-items: center; gap: 16px;"><button type="button" style="' + knopf + ' text-decoration: underline; text-underline-offset: 3px; text-transform: none; letter-spacing: 0; font-family: inherit; font-size: 14px; white-space: nowrap;">' + (auf ? 'Weniger' : 'Mehr') + '</button><span style="flex: 1"></span>' +
      (aktualisiert ? '' : '<button type="button" style="' + knopf + '">Später</button>') +
      '<button type="button" style="' + haupt + '">' + (aktualisiert ? 'OK' : 'Aktualisieren') + '</button></div>';
    document.body.appendChild(d);
  }, { titel, notizen, auf, aktualisiert });
  await page.waitForTimeout(300);
}
if (!dunkel) {
  await karte('Neue Version 4 ist bereit', NOTIZEN.slice(0, 1), false, false);
  await page.screenshot({ path: out + '/entwurf-hinweis-eine.png' });
  await karte('Neue Version 4 ist bereit', NOTIZEN.slice(0, 3), true, false);
  await page.screenshot({ path: out + '/entwurf-hinweis-mehrere.png' });
  await karte('Aktualisiert auf Version 4 – das ist neu', NOTIZEN.slice(0, 1), false, true);
  await page.screenshot({ path: out + '/entwurf-aktualisiert.png' });
  await page.evaluate(() => document.querySelector('[data-testid="entwurf-hinweis"]')?.remove());
}

// Konto-Menü: „Was ist neu“ vor dem Datenexport (BED-09), Fuß mit echter Version und „Nach neuer Version suchen“.
await page.getByTestId('konto-kreis').click();
await page.getByTestId('konto-sheet').waitFor();
await page.waitForTimeout(800);
await page.evaluate((pfeil) => {
  const n = document.querySelector('[data-testid="konto-sheet-name"]'); if (n) n.textContent = 'Anna Beispiel';
  document.querySelectorAll('.konto__sub').forEach(e => e.textContent = 'anna');
  const a = document.querySelector('.konto__avatar'); if (a) a.textContent = 'AB';
  const ex = document.querySelector('[data-testid="konto-sheet-export"]');
  const z = ex.cloneNode(true);
  z.setAttribute('data-testid', 'entwurf-was-ist-neu');
  z.querySelector('svg').outerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.9 5.8H20l-4.9 3.6 1.9 5.8L12 14.6 7 18.2l1.9-5.8L4 8.8h6.1z"/></svg>';
  z.querySelector('.konto__label').textContent = 'Was ist neu';
  ex.before(z);
  const v = document.querySelector('.konto__version');
  v.textContent = 'VERSION 4 · 28.12.2026';
  const w = document.createElement('div'); w.style.cssText = 'display: flex; flex-direction: column; gap: 2px;';
  v.before(w); w.append(v);
  const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Nach neuer Version suchen';
  b.style.cssText = 'background: none; border: none; padding: 6px 0; text-align: left; color: var(--g-accent-deep); font-size: 14px; font-weight: 600; min-height: 32px;';
  w.append(b);
}, pfeil);
await page.waitForTimeout(300);
await page.screenshot({ path: out + '/entwurf-konto' + sfx + '.png' });
await page.keyboard.press('Escape');

// Seite „Was ist neu“: auf /hilfe den Inhalt ersetzen (gleicher Seitenrahmen und Kartenstil wie die Hilfe).
async function liste(etikett, datei) {
  await page.goto(base + '/hilfe');
  await page.waitForTimeout(2000);
  await page.evaluate(({ NOTIZEN, etikett }) => {
    const h1 = [...document.querySelectorAll('h1')].find(h => h.closest('main') || true);
    const box = h1.parentElement;
    const karte = 'background: var(--g-card); border: 1px solid var(--g-rule); border-radius: 10px; padding: 16px 20px; margin-bottom: 14px;';
    const tag = k => '<span class="mono" style="font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; padding: 2px 8px; border: 1px solid var(--g-ink-3); border-radius: 999px; color: var(--g-ink-2);">' + k + '</span>';
    box.innerHTML = '<h1 style="font-size: 28px; font-weight: 600; margin: 0 0 8px; color: var(--g-ink);">Was ist neu</h1>' +
      '<p style="font-size: 14px; color: var(--g-ink-2); margin: 0 0 20px;">Alles, was sich für dich geändert hat, in der App und in Mail, Telegram und SMS.</p>' +
      NOTIZEN.map(n => '<section style="' + karte + '"><div style="display: flex; align-items: center; gap: 10px; margin-bottom: 6px;"><span class="mono" style="font-size: 12px; letter-spacing: 0.08em; color: var(--g-ink-3); white-space: nowrap;">VERSION ' + n.n + ' · ' + n.datum + '</span>' + (etikett ? '<span style="flex: 1"></span>' + tag(n.kanal) : '') + '</div>' +
        '<h2 style="font-size: 16px; font-weight: 600; margin: 0 0 6px; color: var(--g-ink); line-height: 1.35;">' + n.satz + '</h2>' +
        '<ul style="margin: 0; padding-left: 18px; list-style: disc; font-size: 14px; line-height: 1.55; color: var(--g-ink-2);">' + n.punkte.map(p => '<li>' + p + '</li>').join('') + '</ul></section>').join('');
  }, { NOTIZEN, etikett });
  await page.waitForTimeout(300);
  await page.screenshot({ path: out + '/' + datei + sfx + '.png' });
}
await liste(false, 'entwurf-liste-a');
await liste(true, 'entwurf-liste-b');
await browser.close();
console.log('ok');
