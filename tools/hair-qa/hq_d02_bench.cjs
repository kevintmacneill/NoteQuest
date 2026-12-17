// D-02 candidate benchmark: replays every matrix case through the REAL runtime factory of a given
// checkout in Chromium at desktop/tablet/phone and measures, per case:
//   pixel fidelity of factory.draw() output vs a direct in-page composite of the same layers
//   (premultiplied, /255), for the pose itself and, for front cases, the portrait and figure crops;
//   cold draw latency (cache miss) and warm latency (cache hit);
//   renderer memory after the run (JS heap via CDP; total RSS of Chromium processes).
// usage: node tools/hair-qa/hq_d02_bench.cjs <repo-root> <out.json> <cases.input.json> [label] [--png-dir DIR]
const http = require('http'), fs = require('fs'), path = require('path'), { execSync } = require('child_process');
const { chromium } = require('playwright');
const [root, outFile, casesFile] = [path.resolve(process.argv[2]), path.resolve(process.argv[3]), path.resolve(process.argv[4])];
const label = process.argv[5] && !process.argv[5].startsWith('--') ? process.argv[5] : path.basename(root);
const pngDir = process.argv.includes('--png-dir') ? path.resolve(process.argv[process.argv.indexOf('--png-dir') + 1]) : null;
const SAMPLE = new Set(['girl/girl-long/walk/hc-brown', 'girl/girl-ponytail/wave/hc-blonde', 'boy/boy-wavy/front/hc-black', 'girl/girl-curly/front/hc-platinum']);
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.webp': 'image/webp', '.css': 'text/css', '.png': 'image/png', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' };
function serve() {
  return new Promise(res => {
    const s = http.createServer((q, r) => {
      const u = decodeURIComponent(new URL(q.url, 'http://x').pathname);
      const p = path.resolve(root, '.' + u);
      if (!p.startsWith(root + path.sep) || !fs.existsSync(p) || fs.lstatSync(p).isSymbolicLink() || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); }
      r.writeHead(200, { 'content-type': TYPES[path.extname(p)] || 'application/octet-stream', 'cache-control': 'no-store' });
      fs.createReadStream(p).pipe(r);
    }).listen(0, '127.0.0.1', () => res(s));
  });
}
function chromiumRSSkB() {
  try { return execSync("ps -eo rss,args | grep -i '[c]hrom' | awk '{s+=$1} END {print s}'").toString().trim() | 0; } catch { return null; }
}
(async () => {
  const cases = JSON.parse(fs.readFileSync(casesFile));
  const server = await serve(); const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  const viewports = { desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
                      tablet: { viewport: { width: 820, height: 1180 }, deviceScaleFactor: 2 },
                      phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true } };
  const out = { label, chromium: browser.version(), factory_sha256: require('crypto').createHash('sha256').update(fs.readFileSync(path.join(root, 'assets/nq-avatar-art-factory.js'))).digest('hex'), viewports: {} };
  if (pngDir) fs.mkdirSync(pngDir, { recursive: true });
  for (const [vp, opt] of Object.entries(viewports)) {
    const ctx = await browser.newContext(opt); const page = await ctx.newPage();
    const cdp = await ctx.newCDPSession(page); await cdp.send('Performance.enable');
    const errors = []; page.on('pageerror', e => errors.push(String(e)));
    await page.goto(base + 'index.html?d02=' + Date.now(), { waitUntil: 'load' });
    await page.waitForFunction(() => window.NoteQuestAvatarArtFactory && window.NQ && NQ.profiles && NQ.profiles.avatarCatalog, null, { timeout: 20000 });
    await page.evaluate(async () => {
      const manifest = await (await fetch('assets/avatars/avatar-art-manifest.json', { cache: 'no-store' })).json();
      window.__m = manifest; window.__c = NQ.profiles.avatarCatalog;
      window.__art = NoteQuestAvatarArtFactory.create({ manifest, catalog: __c, document });
      window.__cmp = (a, b) => {           // premultiplied comparison of two equal-size ImageData
        let max = 0, amax = 0, over8 = 0, sum = 0, n = 0;
        for (let i = 0; i < a.data.length; i += 4) {
          const aa = a.data[i + 3], ba = b.data[i + 3]; amax = Math.max(amax, Math.abs(aa - ba));
          if (!aa && !ba) continue;
          let m = 0;
          for (let k = 0; k < 3; k++) m = Math.max(m, Math.abs(a.data[i + k] * aa - b.data[i + k] * ba) / 255);
          max = Math.max(max, m); sum += m; n++; if (m > 8) over8++;
        }
        return { max: +max.toFixed(2), mean: +(sum / Math.max(n, 1)).toFixed(3), px_over_8: over8, alpha_max: amax };
      };
    });
    const res = {}; let cold = [], warm = [];
    for (const c of cases) {
      const r = await page.evaluate(async ({ c, wantPNG }) => {
        const look = { v: __c.v, body: c.body, hair: c.style, skin: c.skin, hairColor: c.color, outfit: c.outfit, accessory: 'acc-none', eyeColor: 'ec-brown' };
        const paths = NoteQuestAvatarArtFactory.layers(__m, __c, look, c.pose);
        const imgs = await Promise.all(paths.map(p => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = p; })));
        const d = document.createElement('canvas'); d.width = d.height = 512; const x = d.getContext('2d', { willReadFrequently: true });
        for (const i of imgs) x.drawImage(i, 0, 0);
        const poses = c.pose === 'front' ? ['front', 'portrait', 'figure'] : [c.pose];
        const out = { paths }, pngs = {};
        for (const p of poses) {
          const t = document.createElement('div'); document.body.appendChild(t);
          const t0 = performance.now(); await __art.draw(t, look, p); const t1 = performance.now();
          await __art.draw(t, look, p); const t2 = performance.now();
          const cv = t.querySelector('canvas');
          const crop = p === 'portrait' ? __m.portrait : p === 'figure' ? (__m.figure || { x: 120, y: 44, width: 272, height: 464 }) : { x: 0, y: 0, width: 512, height: 512 };
          const f = cv.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, cv.width, cv.height);
          const ref = x.getImageData(crop.x, crop.y, crop.width, crop.height);
          out[p] = { size: [cv.width, cv.height], crop_ok: cv.width === crop.width && cv.height === crop.height, ...__cmp(f, ref), cold_ms: +(t1 - t0).toFixed(2), warm_ms: +(t2 - t1).toFixed(2) };
          if (wantPNG && p === c.pose) { pngs.factory = cv.toDataURL('image/png'); pngs.direct = d.toDataURL('image/png'); }
          t.remove();
        }
        out.pngs = pngs; return out;
      }, { c, wantPNG: !!pngDir && SAMPLE.has(c.id) && vp === 'desktop' });
      if (r.pngs.factory) { const id = c.id.replace(/\//g, '__');
        fs.writeFileSync(path.join(pngDir, `${id}.${label}.factory.png`), Buffer.from(r.pngs.factory.split(',')[1], 'base64'));
        fs.writeFileSync(path.join(pngDir, `${id}.direct.png`), Buffer.from(r.pngs.direct.split(',')[1], 'base64')); }
      delete r.pngs;
      r.paths_match_matrix = JSON.stringify(r.paths) === JSON.stringify(c.layers); delete r.paths;
      res[c.id] = r; cold.push(r[c.pose].cold_ms); warm.push(r[c.pose].warm_ms);
    }
    const metrics = Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(m => [m.name, m.value]));
    const q = (a, p) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };
    out.viewports[vp] = { device: opt, page_errors: errors, cases: res,
      latency_ms: { cold_p50: q(cold, .5), cold_p95: q(cold, .95), warm_p50: q(warm, .5), warm_p95: q(warm, .95) },
      memory: { js_heap_used_mb: +(metrics.JSHeapUsedSize / 1048576).toFixed(1), chromium_rss_mb: (chromiumRSSkB() / 1024) | 0 } };
    await ctx.close();
  }
  await browser.close(); server.close();
  fs.writeFileSync(outFile, JSON.stringify(out, null, 1));
  for (const [vp, v] of Object.entries(out.viewports)) {
    const vals = Object.values(v.cases).flatMap(r => Object.entries(r).filter(([k, x]) => x && x.max !== undefined).map(([, x]) => x));
    console.log(label, vp, 'n', vals.length, 'max', Math.max(...vals.map(x => x.max)), 'alpha_max', Math.max(...vals.map(x => x.alpha_max)),
      'px>8', vals.reduce((s, x) => s + x.px_over_8, 0), 'crop_bad', vals.filter(x => !x.crop_ok).length,
      'paths_bad', Object.values(v.cases).filter(r => !r.paths_match_matrix).length, 'errors', v.page_errors.length, JSON.stringify(v.latency_ms), JSON.stringify(v.memory));
  }
})().catch(e => { console.error(e); process.exit(1); });
