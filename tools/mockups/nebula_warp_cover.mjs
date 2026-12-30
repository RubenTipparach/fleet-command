// Measure how well the warped nebula (mockup 41) covers solid objects: the share of gas in front of points along random
// bars through the cloud, by the warp and by the live march, from random cameras outside it. Prints the mean error in
// points for each number of baked directions. Seeded, so a run repeats.
//   NODE_PATH=$(npm root -g) node tools/mockups/nebula_warp_cover.mjs <http url of the page> [bars 200]
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
const [url, bars = '200'] = process.argv.slice(2);
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: 'localhost,127.0.0.1' } : undefined;
const browser = await chromium.launch({ proxy, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
page.on('pageerror', (e) => console.log('pageerror:', e.message));
await page.goto(url); await page.waitForFunction(() => window.MOCKUP_READY, null, { timeout: 120000 });
const out = await page.evaluate((n) => {
  let a = 41; const r = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const dir = (k) => { const y = r() * 2 - 1, q = r() * Math.PI * 2, s = Math.sqrt(1 - y * y); return [Math.cos(q) * s * k, y * k, Math.sin(q) * s * k]; };
  const set = Array.from({ length: n }, () => { const c = dir(0.5 * Math.cbrt(r())), h = dir(1.2); return [dir(1.4 + 2 * r()), c.map((v, i) => v - h[i]), c.map((v, i) => v + h[i])]; });
  return [4, 2, 1].map((step) => { window.NEBULA_POSE('drift', { step }, 0.1); let sum = 0, bias = 0, count = 0; const all = [];
    for (const s of set) { const c = window.NEBULA_COVER(...s); c.warp.forEach((w, i) => { const e = w - c.march[i]; if (w < 0.01 && c.march[i] < 0.01) return; sum += Math.abs(e); bias += e; count++; all.push(Math.abs(e)); }); }
    all.sort((x, y) => x - y); const pt = (v) => +(v * 100).toFixed(1); return { step, mean: pt(sum / count), bias: pt(bias / count), p90: pt(all[Math.floor(all.length * 0.9)]), points: count }; });
}, +bars);
console.table(out);
await browser.close();
