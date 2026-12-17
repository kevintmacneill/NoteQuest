#!/usr/bin/env python3
"""Clean controls and injected defects for the v2 metrics (hq_v2.py). In memory only: nothing is written
to assets/. Each fixture is compared pixel-wise with the unmodified case, so a defect already present in
the art cannot hide an injected one and cannot make a clean control fail.

Clean controls (things the drawing may intend; v2 must add no boundary defect and no detached haze):
  stubble-edge        a 3 px soft alpha falloff added outside the crown outline (buzz-cut stubble)
  flyaway-strand      a 1 px strand, alpha 0.6, running 10 px out from the crown outline
  intended-part       a 2 px parting through the crown hair over the opaque skull (scalp shows, no background)
  natural-ear-gap     hair cleared 8 px back from the ear (a wide gap the drawing intends)
  identity            the unmodified layers
Injected defects (v2 must detect each at its location):
  ear-slit-1px / ear-slit-2px   hair carved 1 / 2 px back from the ear (background slit)
  nape-partial-cover            hair alpha set to 0.6 in a 2 px band beside the neck
  detached-haze                 a faint (alpha 0.12) disk floating 8 px off the hair
  light-fringe                  semi-transparent outline pixels recoloured near-white
  skin-matte                    semi-transparent outline pixels over background recoloured to the skin tone
The v1 fixtures (hq_fixtures.py) are unchanged and are re-run separately.

    python3 -I tools/hair-qa/hq_v2_controls.py --out <dir>
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import cases_from_manifest, load_rgba, write_json
from hq_masks import disk
from hq_v2 import Ctx, run_case, T2
from hq_fixtures import carve_contact
from hq_measure import SOLID

NEW_MIN = 3   # injected pixels counted as new by v2 before a fixture counts as detected (v1 uses 3 too)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(); results = []
    for cid in ('boy/boy-short/front/hc-brown', 'girl/girl-ponytail/front/hc-brown', 'girl/girl-long/walk/hc-brown', 'girl/girl-bob/front/hc-brown', 'boy/boy-buzz/walk/hc-brown'):
        c = next(x for x in cases_from_manifest(ctx.m) if x['id'] == cid)
        M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
        F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
        base = run_case(ctx, c, F, B)
        p0 = base[5]
        hair = (F[..., 3] >= SOLID)
        hair_rgb = np.median(F[..., :3][F[..., 3] > .98], 0)
        Cp = ref['Cp']

        def na(name, kind, why):
            results.append({'fixture': name, 'case': cid, 'kind': kind, 'result': 'NOT_APPLICABLE', 'why': why,
                            'new_px': {}, 'new_px_at_injection': {}})

        def check(name, kind, G, region, keys):
            r1, st1, r2, st2, why2, p2 = run_case(ctx, c, G, B)
            new = {k: int((p2[k] & ~p0[k]).sum()) for k in ('defect', 'detached', 'fringe_vis', 'matte_vis')}
            at = {k: int((p2[k] & ~p0[k] & ndimage.binary_dilation(region, disk(3))).sum()) for k in keys} if region is not None else {}
            if kind == 'info':
                results.append({'fixture': name, 'case': cid, 'kind': kind, 'new_px': new, 'new_px_at_injection': at,
                                'v2_status': st2, 'v2_why': why2, 'result': 'INFO'})
                return
            if kind == 'clean':
                ok = new['defect'] < NEW_MIN and new['detached'] < NEW_MIN
            else:
                ok = any(v >= NEW_MIN for v in at.values())
            results.append({'fixture': name, 'case': cid, 'kind': kind, 'new_px': new, 'new_px_at_injection': at,
                            'v2_status': st2, 'v2_why': why2,
                            'result': ('CLEAN_OK' if ok else 'FALSE_ALARM') if kind == 'clean' else ('DETECTED' if ok else 'MISSED')})

        check('identity', 'clean', F.copy(), None, [])
        # --- clean controls ---
        outside = ~hair & ndimage.binary_dilation(hair, disk(3)) & ndimage.binary_dilation(M['crown'], disk(24)) & (Cp < 0.5)
        if outside.any():
            d = ndimage.distance_transform_edt(~hair)
            G = F.copy(); G[..., 3][outside] = np.maximum(G[..., 3][outside], 0.6 * np.exp(-0.55 * d[outside]))
            G[..., :3][outside] = hair_rgb
            check('stubble-edge', 'clean', G, outside, [])
        ys, xs = np.nonzero(hair & M['crown'])
        if len(ys):
            y0, x0 = ys.min(), int(np.median(xs[ys == ys.min()]))
            G = F.copy()
            for k in range(1, 11):
                G[y0 - k, x0 + k // 3, 3] = 0.6; G[y0 - k, x0 + k // 3, :3] = hair_rgb
            check('flyaway-strand', 'clean', G, None, [])
            part = hair & (Cp >= 0.99) & (np.abs(np.arange(512)[None, :] - x0) <= 1) & ndimage.binary_dilation(M['crown'], disk(2))
            G = F.copy(); G[..., 3][part] = 0
            check('intended-part', 'clean', G, part, [])
        side = 'l' if M['ear_l'].any() else 'r'
        # a natural ear gap: all hair within 8 px of the ear removed, so the gap is wide along its length
        dear = ndimage.distance_transform_edt(~M[f'ear_{side}'])
        cut = (dear <= 8) & (Cp < 0.5) & (F[..., 3] > 0)
        G = F.copy(); G[..., 3][cut] = 0
        if cut.sum() >= NEW_MIN:
            # the raw cut orphans faint strand ends beyond the gap; those ARE detached haze, so the raw cut is
            # recorded as a detection test, and the clean control removes the orphans as an artist would
            check('natural-ear-gap-8px-raw-cut (orphaned faint ends)', 'info', G.copy(), cut, ['detached'])
            lab, _ = ndimage.label(G[..., 3] > 0, np.ones((3, 3), bool))
            keep = np.unique(lab[G[..., 3] >= SOLID])
            orphan = (lab > 0) & ~np.isin(lab, keep)
            G[..., 3][orphan] = 0
            check('natural-ear-gap-8px', 'clean', G, cut, [])
        else:
            na('natural-ear-gap-8px', 'clean', 'no hair within 8 px of the visible ear')
        # --- injected defects ---
        zone = ndimage.binary_dilation(M[f'ear_{side}'], disk(8))
        for w in (1, 2):
            G, cut = carve_contact(F, Cp, zone, w)
            if (F[..., 3][cut] >= SOLID).sum() >= NEW_MIN:
                check(f'ear-slit-{w}px', 'defect', G, cut, ['defect'])
            else:
                na(f'ear-slit-{w}px', 'defect', f'fewer than {NEW_MIN} solid hair pixels within {w} px of the visible ear (cut removes only {int(cut.sum())} px, alpha <= {float(F[..., 3][cut].max()) if cut.any() else 0:.2f})')
        dneck = ndimage.distance_transform_edt(~(Cp >= 0.5))
        band = ndimage.binary_dilation(M['neck'], disk(10)) & (Cp < 0.5) & (dneck <= 2) & (F[..., 3] >= 0.9)
        if band.sum() >= NEW_MIN:
            G = F.copy(); G[..., 3][band] = 0.6
            check('nape-partial-cover', 'defect', G, band, ['defect'])
        else:
            na('nape-partial-cover', 'defect', 'no opaque hair within 2 px of the neck in this case')
        d = ndimage.distance_transform_edt(~(F[..., 3] > 0.02))
        far = (d >= 8) & (d <= 9) & (Cp < 0.01) & ndimage.binary_dilation(M['head'], disk(20))
        yy, xx = np.nonzero(far)
        blob = np.zeros_like(hair)
        if len(yy):
            blob = disk(4).astype(bool)
            b = np.zeros_like(hair); cy, cx = yy[len(yy) // 2], xx[len(xx) // 2]
            b[cy - 4:cy + 5, cx - 4:cx + 5] = blob; blob = b & (d >= 5)
            G = F.copy(); G[..., 3][blob] = 0.12; G[..., :3][blob] = hair_rgb
            check('detached-haze', 'defect', G, blob, ['detached'])
        edge = (F[..., 3] > 0.3) & (F[..., 3] < 0.9)
        G = F.copy(); G[..., :3][edge] = 0.97
        check('light-fringe', 'defect', G, edge, ['fringe_vis'])
        sk_rgb = np.median(sk[..., :3][sk[..., 3] > .98], 0)
        mt = (F[..., 3] > 0.25) & (F[..., 3] < 0.9) & (Cp < 0.5)
        G = F.copy(); G[..., :3][mt] = sk_rgb
        check('skin-matte', 'defect', G, mt, ['matte_vis'])
    summ = {'clean_controls': sum(r['kind'] == 'clean' for r in results), 'clean_ok': sum(r['result'] == 'CLEAN_OK' for r in results),
            'defects': sum(r['kind'] == 'defect' for r in results), 'detected': sum(r['result'] == 'DETECTED' for r in results),
            'not_applicable': sum(r['result'] == 'NOT_APPLICABLE' for r in results),
            'missed': [f"{r['case']} {r['fixture']}" for r in results if r['result'] == 'MISSED'],
            'false_alarms': [f"{r['case']} {r['fixture']}" for r in results if r['result'] == 'FALSE_ALARM'], 'thresholds': T2, 'new_min_px': NEW_MIN}
    write_json(out / 'V2_CONTROLS.json', {'summary': summ, 'results': results})
    print(json.dumps(summ, indent=1))
    for r in results:
        print(r['case'].split('/')[1], r['case'].split('/')[2], r['fixture'], r['result'], r['new_px'], r['new_px_at_injection'], r.get('why', ''))
    return 0 if not summ['missed'] and not summ['false_alarms'] else 1


if __name__ == '__main__':
    sys.exit(main())
