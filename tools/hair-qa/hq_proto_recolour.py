#!/usr/bin/env python3
"""Carry a reviewed prototype patch to another colour of the same style and pose.

The patch keeps its alpha exactly (mask, tapers, contour alphas); only RGB is re-derived from the target
case's own hair (nearest opaque hair x shade), as for the original. Refuses unless the target's front
(and back, if any) alpha is identical to the source case's, so a mask is never reused on different
geometry. Writes a patch PNG for hq_proto_d03_r2.py --base-patch. Private prototype work only.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_v2 import Ctx
from hq_common import cases_from_manifest, load_rgba
from hq_proto_d03_r2 import patch_colour, q8


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--patch', required=True); ap.add_argument('--source-case', required=True)
    ap.add_argument('--case', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--shade', type=float, default=0.85)
    a = ap.parse_args(argv)
    ctx = Ctx(); cs = {c['id']: c for c in cases_from_manifest(ctx.m)}
    s, t = cs[a.source_case], cs[a.case]
    assert (s['style'], s['pose'], s['body']) == (t['style'], t['pose'], t['body']), 'style/pose/body differ'
    Fs, Ft = load_rgba(s['front'])[0], load_rgba(t['front'])[0]
    if not np.array_equal(Fs[..., 3], Ft[..., 3]):
        sys.exit('front alpha differs from the source case: derive the mask for this colour instead')
    Bt = load_rgba(t['back'])[0] if t['back'] else None
    if bool(s['back']) != bool(t['back']) or (Bt is not None and not np.array_equal(load_rgba(s['back'])[0][..., 3], Bt[..., 3])):
        sys.exit('back layer alpha differs from the source case')
    P0 = np.asarray(Image.open(a.patch).convert('RGBA')).astype(np.float32) / 255
    R = P0[..., 3] > 0
    Pn = patch_colour(Ft, Bt, R, a.shade)
    Pn[..., 3] = P0[..., 3]
    P = q8(np.where(R[..., None], Pn, 0))
    Image.fromarray((P * 255).round().astype(np.uint8), 'RGBA').save(a.out)
    print(json.dumps({'case': a.case, 'source': a.source_case, 'px': int(R.sum()), 'alpha_identical': True}))


if __name__ == '__main__':
    main()
