#!/usr/bin/env python3
"""Small-speck triage for hair layers (front and back): isolated pink/red or pale pixels inside hair.

    python3 -I tools/hair-qa/hq_speck_scan.py --out <json> [--color hc-brown] [--case <id> ...]

A candidate is a hair pixel (alpha >= 0.5) whose colour differs from the local hair colour (5x5 median of hair,
non-hair filled from the nearest opaque hair) by
  red/pink : (r-g) excess > 0.10 and redness r - max(g, b) above the local value by > 0.08, or
  pale     : luminance excess > 0.16,
grouped 8-connected; only groups of <= `max_px` pixels count (streak highlights and accessories are large
groups). Pixels within 3 px of a large pink group (bows and other accessories) are ignored.
Triage only: every candidate needs a picture before anything is changed.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hq_common import cases_from_manifest, load_rgba
from hq_v2 import Ctx
from hq_masks import disk


def scan_layer(F, max_px=6):
    a = F[..., 3]; rgb = F[..., :3]
    hair = a >= 0.5
    core = hair & (a >= 0.98)
    if not core.any():
        return []
    _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
    filled = np.where(core[..., None], rgb, rgb[iy, ix])
    med = np.stack([ndimage.median_filter(filled[..., k], size=5) for k in range(3)], -1)
    lum = lambda c: c @ np.array([0.299, 0.587, 0.114], np.float32)
    red = lambda c: c[..., 0] - np.maximum(c[..., 1], c[..., 2])
    rg = lambda c: c[..., 0] - c[..., 1]
    pink = hair & (rg(rgb) - rg(med) > 0.10) & (red(rgb) - red(med) > 0.08)
    pale = hair & (lum(rgb) - lum(med) > 0.16)
    # accessories: large pink regions (bows); ignore their surroundings
    lab, n = ndimage.label(pink, np.ones((3, 3), bool)); sz = ndimage.sum(np.ones_like(a), lab, range(n + 1))
    big = np.isin(lab, [i for i in range(1, n + 1) if sz[i] > 40])
    near_acc = ndimage.binary_dilation(big, disk(3))
    out = []
    for kind, m in (('pink_red', pink & ~near_acc), ('pale', pale & ~near_acc)):
        lab, n = ndimage.label(m, np.ones((3, 3), bool))
        for sl, i in zip(ndimage.find_objects(lab), range(1, n + 1)):
            g = lab[sl] == i; k = int(g.sum())
            if k > max_px:
                continue
            ys, xs = np.nonzero(g); ys = ys + sl[0].start; xs = xs + sl[1].start
            d = float(np.abs(rgb[ys, xs] - med[ys, xs]).max())
            out.append({'kind': kind, 'px': k, 'x': int(xs.mean()), 'y': int(ys.mean()), 'max_rgb_delta': round(d, 3),
                        'min_alpha': round(float(a[ys, xs].min()), 2)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True)
    ap.add_argument('--color'); ap.add_argument('--case', action='append'); ap.add_argument('--max-px', type=int, default=6)
    a = ap.parse_args(argv)
    ctx = Ctx(); res = {}
    for c in cases_from_manifest(ctx.m):
        if a.color and c['color'] != a.color: continue
        if a.case and c['id'] not in a.case: continue
        r = {}
        for layer in ('front', 'back'):
            if c[layer]:
                r[layer] = scan_layer(load_rgba(c[layer])[0], a.max_px)
        res[c['id']] = r
    Path(a.out).write_text(json.dumps(res, indent=1))
    tot = {k: sum(len(v.get(k, [])) for v in res.values()) for k in ('front', 'back')}
    print(json.dumps({'cases': len(res), 'candidate_groups': tot}))


if __name__ == '__main__':
    sys.exit(main())
