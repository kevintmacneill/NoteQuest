#!/usr/bin/env python3
"""D-07 detector: small reddish/pink specks inside opaque hair (skin-coloured crumbs carried
from the approved brown into every recolour). A speck is an opaque front-hair pixel whose CIE a*
exceeds the local hair mean (11x11, opaque hair only) by >= 10, in a component of <= 40 px,
away from bows (bow pixels are excluded: they are the colour-invariant bow regions).

    python3 -I tools/hair-qa/hq_hue_specks.py --out <dir>
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage
from skimage.color import rgb2lab
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, cases_from_manifest, load_rgba, COLORS, write_json


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); a = ap.parse_args(argv)
    m, _ = load_manifest(); cases = cases_from_manifest(m); res = {}
    bows = {}
    for c in cases:
        k = (c['pose'], c['body'], c['style'])
        if k not in bows:
            arr = np.stack([load_rgba(m['poses'][c['pose']]['bodies'][c['body']]['hair'][c['style']][col]['front'])[0] for col in COLORS])
            spread = (arr[..., :3].max(0) - arr[..., :3].min(0)).max(-1)
            bows[k] = ndimage.binary_dilation((spread < 24 / 255) & (arr[..., 3] >= .5).all(0), iterations=3)
        F = load_rgba(c['front'])[0]
        op = (F[..., 3] >= 0.9) & ~bows[k]
        lab = rgb2lab(F[..., :3])
        w = ndimage.uniform_filter(op.astype(np.float32), 11)
        mean_a = ndimage.uniform_filter(np.where(op, lab[..., 1], 0).astype(np.float32), 11) / np.maximum(w, 1e-6)
        cand = op & (lab[..., 1] - mean_a >= 10)
        labc, n = ndimage.label(cand, np.ones((3, 3)))
        sizes = ndimage.sum(cand, labc, range(1, n + 1)) if n else []
        keep = [i + 1 for i, s in enumerate(sizes) if s <= 40]
        sp = np.isin(labc, keep)
        boxes = [[sl[1].start, sl[0].start, sl[1].stop, sl[0].stop] for i, sl in enumerate(ndimage.find_objects(labc)) if (i + 1) in keep]
        res[c['id']] = {'speck_px': int(sp.sum()), 'speck_count': len(keep), 'boxes': boxes[:30]}
    write_json(Path(a.out) / 'HUE_SPECKS.json', res)
    import collections
    by = collections.defaultdict(list)
    for cid, r in res.items():
        b, s, p, col = cid.split('/'); by[col].append(r['speck_count'])
    for col in COLORS:
        print(col, 'median specks', np.median(by[col]), 'max', max(by[col]))
    top = sorted(res.items(), key=lambda kv: -kv[1]['speck_count'])[:12]
    for cid, r in top: print(cid, r['speck_count'], r['speck_px'])


if __name__ == '__main__':
    sys.exit(main())
