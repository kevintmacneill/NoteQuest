#!/usr/bin/env python3
"""Compare offline straight-alpha reconstruction with real Chromium output (HQ-15/HQ-18).

    python3 -I tools/hair-qa/hq_browser_compare.py <browser-out-dir> <inventory INVENTORY.json>

Comparisons are made on PREMULTIPLIED values (RGB*alpha), because RGB under alpha=0 is
meaningless. Writes BROWSER_COMPARE.json next to the browser output.
"""
import json, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, cases_from_manifest, load_rgba, composite


def premul(a):
    return np.concatenate([a[..., :3] * a[..., 3:4], a[..., 3:4]], -1) * 255.0


def png(p):
    return np.asarray(Image.open(p).convert('RGBA'), np.float32) / 255.0


def main(bdir, inv_path):
    bdir = Path(bdir)
    inv = json.loads(Path(inv_path).read_text())
    summ = json.loads((bdir / 'BROWSER.json').read_text())
    m, _ = load_manifest()
    cases = {c['id']: c for c in cases_from_manifest(m)}
    res, problems = {}, []
    for vp, info in summ['viewports'].items():
        if not info['factory']['ready'] or info['factory']['errors']:
            problems.append(f'{vp}: factory not ready {info["factory"]}')
        for p, s in info['served'].items():
            exp = inv['files'].get(p, {}).get('sha256')
            if exp and s.get('sha256') != exp:
                problems.append(f'{vp}: served bytes differ for {p}')
    for cid, per in summ['cases'].items():
        c = cases[cid]
        off = premul(composite([load_rgba(p)[0] for p in c['layers']]))
        edge = None
        for vp, rec in per.items():
            if not rec['paths_match_matrix']:
                problems.append(f'{cid} {vp}: factory layer paths differ from matrix (fallback/order)')
            stem = bdir / vp / cid.replace('/', '__')
            direct, fac = premul(png(f'{stem}.direct.png')), premul(png(f'{stem}.factory.png'))
            if edge is None:
                F = load_rgba(c['front'])[0][..., 3]
                solid = F >= 0.5
                edge = ndimage.binary_dilation(solid, iterations=2) & ~ndimage.binary_erosion(solid, iterations=2)
                interior = ndimage.binary_erosion(solid, iterations=4)
            d_off = np.abs(direct - off)
            d_fac = np.abs(fac - direct)
            r = {'direct_vs_offline_max': round(float(d_off.max()), 2),
                 'direct_vs_offline_p999': round(float(np.percentile(d_off.max(-1), 99.9)), 2),
                 'factory_vs_direct_max': round(float(d_fac.max()), 2),
                 'factory_vs_direct_mean_hair_edge': round(float(d_fac.max(-1)[edge].mean()), 2),
                 'factory_vs_direct_mean_hair_interior': round(float(d_fac.max(-1)[interior].mean()), 2),
                 'factory_vs_direct_px_over_8': int((d_fac.max(-1) > 8).sum()),
                 'factory_alpha_maxdiff': round(float(d_fac[..., 3].max()), 2)}
            res.setdefault(cid, {})[vp] = r
    # cross-viewport identity of the factory output
    for cid, per in summ['cases'].items():
        hs = {vp: Image.open(bdir / vp / (cid.replace('/', '__') + '.factory.png')).tobytes() for vp in per}
        res[cid]['factory_identical_across_viewports'] = len(set(hs.values())) == 1
    out = {'chromium': summ['chromium'], 'problems': problems, 'cases': res}
    (bdir / 'BROWSER_COMPARE.json').write_text(json.dumps(out, indent=1))
    vals = [v for per in res.values() for k, v in per.items() if isinstance(v, dict)]
    print('problems:', len(problems), problems[:5])
    for k in ('direct_vs_offline_max', 'factory_vs_direct_max', 'factory_vs_direct_mean_hair_edge', 'factory_vs_direct_mean_hair_interior', 'factory_vs_direct_px_over_8', 'factory_alpha_maxdiff'):
        a = np.array([v[k] for v in vals])
        print(f'{k}: min {a.min()} median {np.median(a)} max {a.max()}')
    print('identical across viewports:', sum(1 for v in res.values() if v.get('factory_identical_across_viewports')), '/', len(res))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:3]))
