// NoteQuest hair QA v1 — real-browser compositor evidence (HQ-15, HQ-18).
// usage: node tools/hair-qa/hq_browser.cjs <repo-root> <out-dir> [--cases all|brown|all-viewports]
// (all: every case on desktop, brown on tablet/phone; all-viewports: every case on all three)
// Serves the repo read-only, loads the real index.html, builds the REAL art factory with the
// published manifest and the page's own catalog, and for every case records:
//   factory.layers() path list (proves no pose fallback / order),
//   factory.draw() output pixels (includes the runtime's canvas.toBlob('image/webp') re-encode),
//   a direct lossless drawImage composite of the same layers (browser decode + source-over),
//   SHA-256 of every layer response the browser received (no stale or substituted bytes).
const http = require('http'), fs = require('fs'), path = require('path'), crypto = require('crypto');
const { chromium } = require('playwright');
const [root, out] = [path.resolve(process.argv[2]), path.resolve(process.argv[3])];
const which = (process.argv.indexOf('--cases') > 0) ? process.argv[process.argv.indexOf('--cases') + 1] : 'all';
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
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const server = await serve(); const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  const matrixCases = JSON.parse(fs.readFileSync(path.join(out, 'cases.input.json')));
  const viewports = { desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
                      tablet: { viewport: { width: 820, height: 1180 }, deviceScaleFactor: 2 },
                      phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true } };
  const summary = { base: '(loopback)', chromium: browser.version(), viewports: {}, cases: {} };
  for (const [vp, opt] of Object.entries(viewports)) {
    const ctx = await browser.newContext(opt);            // fresh context: empty HTTP cache
    const page = await ctx.newPage();
    const served = {};
    page.on('response', async resp => { const u = new URL(resp.url()); if (u.pathname.endsWith('.webp')) { try { served[u.pathname.slice(1)] = { status: resp.status(), sha256: crypto.createHash('sha256').update(await resp.body()).digest('hex') }; } catch (e) { served[u.pathname.slice(1)] = { error: String(e) }; } } });
    await page.goto(base + 'index.html?hairqa=' + Date.now(), { waitUntil: 'load' });
    await page.waitForFunction(() => window.NoteQuestAvatarArtFactory && window.NQ && NQ.profiles && NQ.profiles.avatarCatalog, null, { timeout: 20000 });
    const ok = await page.evaluate(async () => {
      const manifest = await (await fetch('assets/avatars/avatar-art-manifest.json', { cache: 'no-store' })).json();
      window.__m = manifest; window.__c = NQ.profiles.avatarCatalog;
      window.__art = NoteQuestAvatarArtFactory.create({ manifest, catalog: window.__c, document });
      return { ready: window.__art.ready(window.__c), errors: window.__art.errors };
    });
    summary.viewports[vp] = { ...opt, factory: ok, userAgent: await page.evaluate(() => navigator.userAgent) };
    const list = which === 'brown' || (vp !== 'desktop' && which !== 'all-viewports') ? matrixCases.filter(c => c.color === 'hc-brown') : matrixCases;
    const dir = path.join(out, vp); fs.mkdirSync(dir, { recursive: true });
    for (const c of list) {
      const r = await page.evaluate(async c => {
        const look = { v: __c.v, body: c.body, hair: c.style, skin: c.skin, hairColor: c.color, outfit: c.outfit, accessory: 'acc-none', eyeColor: 'ec-brown' };
        const F = NoteQuestAvatarArtFactory;
        const paths = F.layers(__m, __c, look, c.pose);
        const target = document.createElement('div'); document.body.appendChild(target);
        await __art.draw(target, look, c.pose);
        const cv = target.querySelector('canvas');
        const factoryPNG = cv.toDataURL('image/png');
        const imgs = await Promise.all(paths.map(p => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = p; })));
        const d = document.createElement('canvas'); d.width = d.height = 512; const x = d.getContext('2d');
        for (const i of imgs) x.drawImage(i, 0, 0);
        const directPNG = d.toDataURL('image/png');
        target.remove();
        return { paths, factoryPNG, directPNG, w: cv.width, h: cv.height };
      }, c);
      const id = c.id.replace(/\//g, '__');
      fs.writeFileSync(path.join(dir, id + '.factory.png'), Buffer.from(r.factoryPNG.split(',')[1], 'base64'));
      fs.writeFileSync(path.join(dir, id + '.direct.png'), Buffer.from(r.directPNG.split(',')[1], 'base64'));
      (summary.cases[c.id] ||= {})[vp] = { paths: r.paths, paths_match_matrix: JSON.stringify(r.paths) === JSON.stringify(c.layers), size: [r.w, r.h] };
    }
    summary.viewports[vp].served = served;
    await ctx.close();
  }
  await browser.close(); server.close();
  fs.writeFileSync(path.join(out, 'BROWSER.json'), JSON.stringify(summary, null, 1));
  console.log('browser cases', Object.keys(summary.cases).length);
})().catch(e => { console.error(e); process.exit(1); });
