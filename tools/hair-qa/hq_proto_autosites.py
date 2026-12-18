#!/usr/bin/env python3
"""Candidate repair sites for D-03 batch prototypes: one site per enclosed hair-to-body seam component.

For each case, a seam pixel is: composite alpha < 0.98, plate alpha < 0.98, within 2 px of solid hair AND of
the solid plate (skin or outfit), inside the figure's 3 px closing, not within 1 px of its exterior, and not
v2 intent-required. Connected components whose background energy (sum of 1 - C) is >= --min-energy become
'enclosed' sites boxed to the component (+2 px). Components that open onto the exterior are NOT proposed:
those are contour decisions, made by hand per case ('close' sites) after inspection.

These are CANDIDATES. The batch site file is assembled from them only after visual inspection; curated sites
for already-reviewed looks are merged from --curated and win where they overlap.

    python3 -I tools/hair-qa/hq_proto_autosites.py --color hc-brown --out <candidates.json> [--min-energy 1.0]
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import cases_from_manifest, load_rgba, write_json
from hq_masks import disk
from hq_measure import measure_case, gaps
from hq_v2 import Ctx, run_case

ANCHORS = ('ear_l', 'ear_r', 'temple_l', 'temple_r', 'forehead_l', 'forehead_c', 'forehead_r', 'brow',
           'side_l', 'side_r', 'crown', 'nape', 'neck', 'collar', 'shoulder', 'body')


def where(M, comp):
    best, n = 'other', 0
    for k in ANCHORS:
        if k in M:
            v = int((ndimage.binary_dilation(M[k], disk(4)) & comp).sum())
            if v > n:
                best, n = k, v
    return best


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--color', default='hc-brown'); ap.add_argument('--out', required=True)
    ap.add_argument('--min-energy', type=float, default=1.0); ap.add_argument('--cases', nargs='*')
    a = ap.parse_args(argv)
    ctx = Ctx(); res = {}
    for c in cases_from_manifest(ctx.m):
        if c['color'] != a.color or (a.cases and c['id'] not in a.cases):
            continue
        M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
        F = load_rgba(c['front'])[0]; B = load_rgba(c['back'])[0] if c['back'] else None
        p1 = measure_case(F, B, sk, of, M, lm, ref)[2]; C = p1['C']
        p2 = run_case(ctx, c, F, B)[5]
        hair = (F[..., 3] + p1['back_vis']) >= 0.5
        inside = gaps(C >= 0.5, 3) | (C >= 0.5)
        near_ext = ndimage.binary_dilation(~inside, np.ones((3, 3), bool))
        seam = ((C < 0.98) & (ref['Cp'] < 0.98) & inside & ~near_ext & ~p2['intent']
                & ndimage.binary_dilation(hair, disk(2)) & ndimage.binary_dilation(ref['Cp'] >= 0.5, disk(2)))
        lab, n = ndimage.label(seam, np.ones((3, 3), bool))
        sites = []
        for i in range(1, n + 1):
            m = lab == i
            e = float((1 - C[m]).sum())
            if e < a.min_energy:
                continue
            ys, xs = np.nonzero(m)
            sites.append({'name': f"{where(M, m)} seam ({int(m.sum())} px)", 'kind': 'enclosed',
                          'box': [int(xs.min()) - 2, int(ys.min()) - 2, int(xs.max()) + 3, int(ys.max()) + 3],
                          'energy': round(e, 2), 'why': 'auto candidate: enclosed hair-to-body seam showing background'})
        # open-ended defects (reported for hand inspection, never auto-filled)
        dl, dn = ndimage.label(p2['defect'] & near_ext, np.ones((3, 3), bool))
        open_d = []
        for i in range(1, dn + 1):
            m = dl == i
            if m.sum() >= 2:
                ys, xs = np.nonzero(m)
                open_d.append({'where': where(M, m), 'px': int(m.sum()), 'box': [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]})
        res[c['id']] = {'sites': sorted(sites, key=lambda s: -s['energy']), 'open_defects_for_inspection': open_d}
        print(c['id'], len(sites), 'sites', round(sum(s['energy'] for s in sites), 1), 'energy;', len(open_d), 'open defects')
    write_json(a.out, res)
    return 0


if __name__ == '__main__':
    sys.exit(main())
