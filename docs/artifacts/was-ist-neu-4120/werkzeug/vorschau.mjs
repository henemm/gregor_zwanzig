// Rendert vorschau.html hell als Bild (Aufruf: node vorschau.mjs <ordner mit vorschau.html und Bildern>)
import { chromium } from '/home/hem/gregor_zwanzig/frontend/node_modules/playwright/index.mjs';
const dir = process.argv[2];
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1252, height: 800 }, deviceScaleFactor: 2, colorScheme: 'light' });
await p.goto('file://' + dir + '/vorschau.html');
await p.waitForLoadState('load');
await p.screenshot({ path: dir + '/vorschau.png', fullPage: true });
await b.close(); console.log('ok');
