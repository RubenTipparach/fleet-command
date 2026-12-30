// Measure the warped nebula (mockup 41) against Blender: draws the page's cloud from the bake's check cameras (which were
// never baked), flat and warped, at each number of directions, and writes the raw frames for nebula_warp_error.py.
//   NODE_PATH=$(npm root -g) node tools/mockups/nebula_warp_measure.mjs <http url of the page> <out dir>
import { createRequire } from 'node:module';
import fs from 'node:fs';
const { chromium } = createRequire(import.meta.url)('playwright');
const [url, out] = process.argv.slice(2);
// CHECKS in tools/space/nebula_warp_bake.py, read from it so there is one copy.
const src = fs.readFileSync(new URL('../space/nebula_warp_bake.py', import.meta.url), 'utf8');
const checks = JSON.parse(/CHECKS = (\[[\s\S]*?\)\])/.exec(src)[1].replaceAll('(', '[').replaceAll(')', ']'));
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: 'localhost,127.0.0.1' } : undefined;
const browser = await chromium.launch({ proxy, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 900, height: 700 } });
page.on('pageerror', (e) => console.log('pageerror:', e.message));
await page.goto(url);
await page.waitForFunction(() => window.MOCKUP_READY, null, { timeout: 120000 });
await page.evaluate(() => window.MOCKUP_SHOTS.front());      // holds the page's own drawing still
for (const [i, [eye, at, fov]] of checks.entries()) {
  for (const [mode, step] of [['march', 1], ...['flat', 'warp'].flatMap((m) => [4, 2, 1].map((s) => [m, s]))]) {
    const b64 = await page.evaluate((a) => { const p = new Uint8Array(window.NEBULA_CHECK(...a).buffer); let s = ''; for (let k = 0; k < p.length; k += 32768) s += String.fromCharCode(...p.subarray(k, k + 32768)); return btoa(s); }, [eye, at, fov, mode, step]);
    fs.writeFileSync(`${out}/${mode}_${step}_${i}.f32`, Buffer.from(b64, 'base64'));
  }
}
await browser.close();
