#!/usr/bin/env python3
"""Explicit-oracle tests for hq_v2.back_role_ledger: the expected-layer-role / source-ledger gate that must hold
before V2-HQ-09 (a contribution classifier) is used in any acceptance decision. Fixtures are built from real
published cases; the expected verdict is fixed in advance. Exits non-zero on any miss.

    python3 -I tools/hair-qa/hq_v2_backrole_test.py [--contact-patch <png> --contact-case <id>]
"""
import argparse, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import cases_from_manifest, load_rgba
from hq_masks import disk
from hq_v2 import Ctx, back_role_ledger, SOLID


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--contact-patch'); ap.add_argument('--contact-case', default='girl/girl-long/walk/hc-brown')
    a = ap.parse_args(argv)
    ctx = Ctx(); cs = {c['id']: c for c in cases_from_manifest(ctx.m)}
    rows = []

    def check(name, cid, Bp, Bn, expect, front_new=None):
        c = cs[cid]; _, _, _, _, ref = ctx.plate(c['pose'], c['body'])
        F = load_rgba(c['front'])[0]          # the PUBLISHED front, read from the manifest path (pinned)
        got, info = back_role_ledger(Bp, Bn, F, ref, front_new=front_new)
        rows.append((name, cid, expect, got, info))

    c = cs['girl/girl-ponytail/front/hc-brown']; Bp = load_rgba(c['back'])[0]
    F = load_rgba(c['front'])[0]; _, _, _, _, ref = ctx.plate(c['pose'], c['body'])
    # 1. published rear hair kept unchanged -> PASS
    check('rear hair kept', c['id'], Bp, Bp.copy(), 'PASS')
    # 2. rear hair replaced by a tiny contact patch (only pixels inside the seam band survive) -> REAR_HAIR_LOST
    band = ndimage.binary_dilation(F[..., 3] >= SOLID, disk(3)) & ndimage.binary_dilation(ref['Cp'] >= SOLID, disk(3))
    Bt = Bp.copy(); Bt[..., 3] = np.where(band, Bp[..., 3], 0)
    check('rear hair replaced by contact patch', c['id'], Bp, Bt, 'REAR_HAIR_LOST')
    # 3. rear hair kept + a visible 6x6 block far from any seam -> REMOTE_VISIBLE_ADDITION
    Bb = Bp.copy(); Bb[20:26, 20:26, :3] = 0.3; Bb[20:26, 20:26, 3] = 1
    check('rear hair + remote visible block', c['id'], Bp, Bb, 'REMOTE_VISIBLE_ADDITION')
    # 4. rear hair kept + extra hair fully hidden under the opaque plate -> PASS (adds nothing visible)
    hid = ndimage.binary_erosion(ref['Cp'] >= 0.999, disk(3))
    Bh = Bp.copy(); Bh[..., 3] = np.maximum(Bp[..., 3], hid.astype(np.float32))
    check('rear hair + hidden extra under plate', c['id'], Bp, Bh, 'PASS')
    # 4b. equal alpha, rear-hair RGB replaced -> REAR_HAIR_ALTERED (alpha-only checks would pass this)
    Br = Bp.copy(); Br[..., :3] = np.where((Bp[..., 3] > 0)[..., None], 1 - Bp[..., :3], Bp[..., :3])
    check('rear hair recoloured, alpha equal', c['id'], Bp, Br, 'REAR_HAIR_ALTERED')
    # 4c. rear hair kept, extra hair added UNDER its partly transparent edge (the patch method) -> PASS
    Bu = Bp.copy(); edge = (Bp[..., 3] > 0.05) & (Bp[..., 3] < 0.95) & band
    a0 = Bp[..., 3]; under = np.array([0.35, 0.22, 0.12], np.float32)
    pm = Bp[..., :3] * a0[..., None] + under * (1 - a0)[..., None]
    Bu[..., :3] = np.where(edge[..., None], pm, Bp[..., :3]); Bu[..., 3] = np.where(edge, 1.0, a0)
    check('rear hair + hair added under its edge', c['id'], Bp, Bu, 'PASS')
    # 4d. a visible block beside the plate but far from published hair, next to a hair stroke that only the
    #     CANDIDATE front adds: a band taken from the candidate front would excuse it; the published band must not
    plate_s = ref['Cp'] >= SOLID
    far = ~ndimage.binary_dilation((F[..., 3] >= SOLID) | (Bp[..., 3] >= SOLID), disk(10))
    cand = (ref['Cp'] < 0.02) & (F[..., 3] < 0.02) & (Bp[..., 3] < 0.02) & ndimage.binary_dilation(plate_s, disk(1)) & far
    ys, xs = np.nonzero(cand); y, x = int(ys[len(ys) // 2]), int(xs[len(xs) // 2])
    Bf = Bp.copy(); Bf[y, x, :3] = 0.3; Bf[y, x, 3] = 1.0
    Fw = F.copy(); sx = slice(max(x - 3, 0), x + 4)
    Fw[max(y - 3, 0), sx, 3] = 1.0                          # a solid stroke 3 px from the block, candidate only
    check('block beside a candidate-only stroke', c['id'], Bp, Bf, 'REMOTE_VISIBLE_ADDITION', front_new=Fw)
    got_cand = back_role_ledger(Bp, Bf, Fw, ref)[0]         # the unsafe variant: band from the candidate front
    rows.append(('control: band from candidate front (unsafe)', c['id'], 'PASS', got_cand, {}))
    # 5. no published back, remote block -> REMOTE_VISIBLE_ADDITION
    c2 = cs['girl/girl-long/walk/hc-brown']; F2 = load_rgba(c2['front'])[0]
    Br = np.zeros_like(F2); Br[20:26, 20:26, :3] = 0.3; Br[20:26, 20:26, 3] = 1
    check('no published back + remote block', c2['id'], None, Br, 'REMOTE_VISIBLE_ADDITION')
    if a.contact_patch:
        P = np.asarray(Image.open(a.contact_patch).convert('RGBA')).astype(np.float32) / 255
        cc = cs[a.contact_case]
        Bpc = load_rgba(cc['back'])[0] if cc['back'] else None
        # 6. the reviewed seam patch -> PASS ; 7. the same patch + a faint remote strip -> REMOTE_VISIBLE_ADDITION
        check('reviewed seam patch', cc['id'], Bpc, P, 'PASS')
        P2 = P.copy(); P2[30:34, 30:40, :3] = 0.3; P2[30:34, 30:40, 3] = 0.3
        check('seam patch + faint remote strip', cc['id'], Bpc, P2, 'REMOTE_VISIBLE_ADDITION')
    bad = 0
    for name, cid, exp, got, info in rows:
        ok = exp == got; bad += not ok
        print(f"{'OK  ' if ok else 'MISS'} {name:40s} expect {exp:24s} got {got:24s} {info}")
    print(f'{len(rows) - bad}/{len(rows)} as expected')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
