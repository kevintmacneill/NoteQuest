#!/usr/bin/env python3
"""Explicit-oracle tests for v2-HQ-09 back_visibility (hq_v2.back_visibility). Each fixture is built from a
real published case; the expected class is fixed in advance. Prints a table and exits non-zero on any miss.

    python3 -I tools/hair-qa/hq_v2_backvis_test.py [--contact-patch <png>] [--contact-case <id>]
"""
import argparse, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import cases_from_manifest, load_rgba
from hq_masks import disk
from hq_v2 import Ctx, run_case


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--contact-patch', help='a seam-only back patch (e.g. the D-03 r2 curly layer)')
    ap.add_argument('--contact-case', default='girl/girl-curly/walk/hc-brown')
    a = ap.parse_args(argv)
    ctx = Ctx(); cs = {c['id']: c for c in cases_from_manifest(ctx.m)}
    rows = []

    def check(name, cid, F, B, expect):
        r2 = run_case(ctx, cs[cid], F, B)[2]
        got = r2['v2_back_visibility']
        rows.append((name, cid, expect, got, r2.get('v2_back_bg_covered_px'), r2.get('v2_back_shown_outside_contact_band_px')))

    # 1. a published case with real rear hair -> VISIBLE
    c = cs['girl/girl-ponytail/front/hc-brown']
    check('published rear hair', c['id'], load_rgba(c['front'])[0], load_rgba(c['back'])[0] if c['back'] else None, 'VISIBLE' if c['back'] else 'ABSENT')
    # 2. no back plane -> ABSENT
    c = cs['girl/girl-long/walk/hc-brown']
    F = load_rgba(c['front'])[0]
    check('no back plane', c['id'], F, None, 'ABSENT')
    # 3. a back plane entirely under the opaque plate / opaque front hair -> OCCLUDED
    M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
    hidden = ndimage.binary_erosion((ref['Cp'] >= 0.999) | (F[..., 3] >= 0.999), disk(3))
    B = np.zeros_like(F); B[..., :3] = 0.3; B[..., 3] = hidden.astype(np.float32)
    check('back fully hidden', c['id'], F, B, 'OCCLUDED')
    # 4. the same hidden plane plus one 6x6 block of hair out in the open background -> VISIBLE (no exemption)
    B2 = B.copy(); B2[20:26, 20:26, 3] = 1
    check('hidden plane + visible block', c['id'], F, B2, 'VISIBLE')
    if a.contact_patch:
        c = cs[a.contact_case]
        P = np.asarray(Image.open(a.contact_patch).convert('RGBA')).astype(np.float32) / 255
        Fc = load_rgba(c['front'])[0]
        # 5. the seam-only patch -> CONTACT_ONLY
        check('seam-only contact patch', c['id'], Fc, P, 'CONTACT_ONLY')
        # 6. the seam-only patch plus a partly visible strip outside the contact band -> VISIBLE
        P2 = P.copy(); Mc, _, _, _, refc = ctx.plate(c['pose'], c['body'])
        out = (refc['Cp'] < 0.02) & (Fc[..., 3] < 0.02)
        ys, xs = np.nonzero(out & (np.arange(512)[:, None] > 400))
        P2[ys[:20], xs[:20], 3] = 0.3; P2[ys[:20], xs[:20], :3] = 0.3
        check('contact patch + faint strip away from contact', c['id'], Fc, P2, 'VISIBLE')
    bad = 0
    for name, cid, exp, got, cov, outside in rows:
        ok = exp == got; bad += not ok
        print(f"{'OK  ' if ok else 'MISS'} {name:46s} expect {exp:12s} got {got:12s} covered {cov} outside-band {outside}")
    print(f'{len(rows) - bad}/{len(rows)} as expected')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
