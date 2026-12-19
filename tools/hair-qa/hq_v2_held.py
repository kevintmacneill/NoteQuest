#!/usr/bin/env python3
"""Crop sheets for visual adjudication of every case where v1 FAILs and v2 PASSes (HELD).

For each HELD case and gate, the sheet shows the exact places v1 flagged, at fixed coordinates, on white
and magenta at 5x, plus an overlay of v1's flagged pixels (red) and v2's own planes (cyan outline AA,
blue intent-required, yellow v2 defect). Sheets are grouped by style/pose, one row per colour.
Boundary (HQ-01/06/07): the v1 visible-seam and opening pixels; crops centre on their largest clusters.
HQ-10: v1 faint-haze, light-fringe and skin-matte pixels; crops centre on their largest clusters.

    python3 -I tools/hair-qa/hq_v2_held.py --v2 <V2_CASES.json> --out <dir>
"""
import argparse, json, sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.color import rgb2lab

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import cases_from_manifest, load_rgba, flatten, to_img, BACKGROUNDS, write_json
from hq_evidence import zoom, label
from hq_v2 import Ctx, run_case
from hq_measure import measure_case, SOLID

K, HALF, NCROP = 5, 14, 2


def clusters(mask, n):
    lab, m = ndimage.label(ndimage.binary_dilation(mask, np.ones((5, 5), bool)))
    if not m:
        return []
    sizes = ndimage.sum(mask, lab, range(1, m + 1))
    out = []
    for i in np.argsort(-sizes)[:n]:
        ys, xs = np.nonzero((lab == i + 1) & mask)
        out.append((int(np.median(xs)), int(np.median(ys)), int(sizes[i])))
    return out


def v1_light_fringe(front):
    F = front[..., 3]
    lab = rgb2lab(np.clip(front[..., :3], 0, 1))
    opaque = F >= 0.98
    w = ndimage.uniform_filter(opaque.astype(np.float32), 5)
    Lo = ndimage.uniform_filter(np.where(opaque, lab[..., 0], 0).astype(np.float32), 5)
    near = w > 0.04
    dL = lab[..., 0] - np.where(near, Lo / np.maximum(w, 1e-6), 0)
    return (F > 0.1) & (F < 0.9) & near & (dL > 20)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--v2', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rows = json.loads(Path(a.v2).read_text())['cases']
    ctx = Ctx(); bycase = {c['id']: c for c in cases_from_manifest(ctx.m)}
    groups = defaultdict(list); index = []
    for r in rows:
        for gate in ('boundary', 'HQ-10'):
            if r['transition'][gate].startswith('HELD'):
                groups[(gate, '/'.join(r['id'].split('/')[:3]))].append(r['id'])
    for (gate, sp), ids in sorted(groups.items()):
        sheet_rows = []
        for cid in ids:
            c = bycase[cid]
            M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
            F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
            r1, _, p1 = measure_case(F, B, sk, of, M, lm, ref)
            p2 = run_case(ctx, c, F, B)[5]
            if gate == 'boundary':
                C = p1['C']
                flagged = (p1['seam'] & ((1 - C) >= 0.25)) | (p1['leak'] & ~ndimage.binary_dilation(p1['seam'], np.ones((3, 3), bool)))
            else:
                flagged = p1['faint'] | p1['matte'] | v1_light_fringe(F)
            spots = clusters(flagged, NCROP)
            tiles = []
            for (x, y, n) in spots:
                box = [x - HALF, y - HALF, x + HALF, y + HALF]
                tiles.append(label(zoom(to_img(flatten(p1['comp'], BACKGROUNDS['white'])), box, K), f"{c['color']} white ({x},{y}) n={n}"))
                tiles.append(label(zoom(to_img(flatten(p1['comp'], BACKGROUNDS['magenta'])), box, K), 'magenta'))
                ov = flatten(p1['comp'], BACKGROUNDS['black']).copy() * 0.6
                ov[p2['attr']['outline_aa']] = (0, 0.7, 0.7); ov[p2['intent']] = (0.2, 0.2, 1); ov[p2['defect']] = (1, 1, 0)
                ov[flagged] = (1, 0, 0)
                tiles.append(label(zoom(to_img(ov), box, K), 'red v1, cyan AA, blue intent, yellow v2'))
            index.append({'gate': gate, 'case': cid, 'spots': spots})
            if tiles:
                W, H = tiles[0].size
                row = Image.new('RGB', (W * len(tiles), H), 'white')
                for i, t in enumerate(tiles):
                    row.paste(t, (i * W, 0))
                sheet_rows.append(row)
        if sheet_rows:
            Wm = max(r.width for r in sheet_rows); Ht = sum(r.height for r in sheet_rows)
            sheet = Image.new('RGB', (Wm, Ht), 'white'); y = 0
            for r in sheet_rows:
                sheet.paste(r, (0, y)); y += r.height
            sheet.save(out / f"{gate}__{sp.replace('/', '__')}.png")
    write_json(out / 'HELD_INDEX.json', index)
    print(len(index), 'case-gates;', len(groups), 'sheets')
    return 0


if __name__ == '__main__':
    sys.exit(main())
