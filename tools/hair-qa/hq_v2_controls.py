#!/usr/bin/env python3
"""Controls for the v2 metrics (hq_v2.py), with an explicit expected outcome per fixture. In memory only:
nothing is written to assets/. Each fixture is compared pixel-wise with the unmodified case, so a defect
already in the art can neither hide an injected one nor make a clean control fail.

Every fixture names its gate, the pixels it changed (an expected mask built independently of the detector)
and what must happen:
  clean    no v2 plane (defect, intent-required, front/back detached haze, fringe, matte candidate) gains
           >= 3 px, and no v2 status gets worse than the unmodified case. v1 status changes are reported.
  intent   geometry cannot say whether the opening is drawn: the opening must be FLAGGED (defect or
           intent-required) with >= 4 new px in one region at the injection, and V2-BOUNDARY must not be PASS.
  defect   the gate's own plane gains, at the injection (2 px tolerance), at least the gate's count in one
           region (boundary: 4 px; detached haze: 20; fringe: 30; matte: 6), so the injection alone trips the
           gate, and the gate's status is FAIL.
Fixtures (some apply only where the case has the hair they act on; others are NOT_APPLICABLE with a reason):
  clean:  identity, stubble-edge, flyaway-strand, intended-part
  intent: natural-ear-gap-8px, wide-near-ear-gap-5px, enclosed-hole-7x7 (a fully transparent hole in opaque
          hair over background)
  defect: off-edge-specks (alpha 0.15 dots 3 px outside the outline, joined by alpha 0.03 bridges),
          ear-slit-1px, ear-slit-2px, slit-beside-pocket (1 px slit continuing a 6 px pocket; only the slit
          beyond 4 px of the pocket is expected), jaw-slit-2px, temple-slit-2px, nape-partial-cover,
          front/back detached-haze, front/back light-fringe, front/back skin-matte
Cases span light, mid and dark colours and all three poses. Recall (defects detected / applicable) and
specificity (clean OK / clean run) are reported separately.

    python3 -I tools/hair-qa/hq_v2_controls.py --out <dir>
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import cases_from_manifest, load_rgba, write_json
from hq_masks import disk
from hq_v2 import Ctx, run_case, T2, REGIONS
from hq_fixtures import carve_contact
from hq_measure import SOLID

CASES = ('boy/boy-short/front/hc-brown', 'girl/girl-ponytail/front/hc-blonde', 'girl/girl-long/walk/hc-black',
         'girl/girl-bob/wave/hc-platinum', 'girl/girl-curly/walk/hc-ginger', 'boy/boy-buzz/walk/hc-darkbrown',
         'girl/girl-buns/wave/hc-auburn', 'girl/girl-long/front/hc-lightbrown')
CLEAN_MAX = 3
RANK = {'PASS': 0, 'UNRESOLVED': 1, 'FAIL': 2}
GATES = {'boundary': ('defect', T2['boundary_px'], 'V2-BOUNDARY'), 'flag': (None, T2['boundary_px'], 'V2-BOUNDARY'),
         'detached': ('detached', T2['faint_detached_px'], 'V2-HQ-10'), 'speck': ('speck', T2['faint_detached_px'], 'V2-HQ-10'), 'fringe': ('fringe_vis', T2['fringe_visible_px'], 'V2-HQ-10'),
         'matte': ('matte_cand', T2['matte_candidate_px'], 'V2-HQ-10')}
PLANES = ['defect', 'intent', 'front_detached', 'front_speck', 'front_fringe_vis', 'front_matte_cand', 'back_detached', 'back_speck', 'back_fringe_vis', 'back_matte_cand']


def drop_orphans(G):
    lab, _ = ndimage.label(G[..., 3] > 0, np.ones((3, 3), bool))
    keep = np.unique(lab[G[..., 3] >= SOLID])
    G[..., 3][(lab > 0) & ~np.isin(lab, keep)] = 0
    return G


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(); results = []
    for cid in CASES:
        c = next(x for x in cases_from_manifest(ctx.m) if x['id'] == cid)
        M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
        F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
        r1b, st1b, r2b, st2b, _, p0 = run_case(ctx, c, F, B)
        Cp = ref['Cp']
        hair = F[..., 3] >= SOLID
        hair_rgb = np.median(F[..., :3][F[..., 3] > .98], 0)
        sk_rgb = np.median(sk[..., :3][sk[..., 3] > .98], 0)
        regdil = {n: ndimage.binary_dilation(M[n], np.ones((5, 5), bool)) for n in REGIONS}
        anyreg = np.any(np.stack(list(regdil.values())), 0)
        head_zone = ndimage.binary_dilation(M['head'] | M['neck'], disk(14))

        def plane(p, k):
            return p[k] if k in p else np.zeros_like(hair)

        def na(name, kind, why):
            results.append({'fixture': name, 'case': cid, 'kind': kind, 'result': 'NOT_APPLICABLE', 'why': why})

        def run(name, kind, gate, G, Bk, expect):
            r1, st1, r2, st2, why2, p = run_case(ctx, c, G, Bk)
            new = {k: plane(p, k) & ~plane(p0, k) for k in PLANES}
            newc = {k: int(v.sum()) for k, v in new.items()}
            worse2 = [t for t in st2 if RANK.get(st2[t], 0) > RANK.get(st2b[t], 0)]
            v1_changed = {t: f'{st1b[t]}->{st1[t]}' for t in st1 if st1[t] != st1b[t]}
            rec = {'fixture': name, 'case': cid, 'kind': kind, 'gate': gate, 'expected_px': int(expect.sum()) if expect is not None else None,
                   'new_px': newc, 'v2_status': st2, 'v2_status_base': st2b, 'v2_why': why2, 'v1_status_changes': v1_changed}
            if kind == 'clean':
                bad = [k for k, v in newc.items() if v >= CLEAN_MAX]
                rec['result'] = 'CLEAN_OK' if not bad and not worse2 else 'FALSE_ALARM'
                rec['failures'] = bad + [f'{t} worse' for t in worse2]
            else:
                loc = ndimage.binary_dilation(expect, disk(2))
                key, need, st = GATES[gate]
                if gate == 'flag':
                    hit = (new['defect'] | new['intent']) & loc
                elif key == 'defect':
                    hit = new['defect'] & loc
                else:
                    layer = 'back' if name.startswith('back-') else 'front'
                    hit = new[f'{layer}_{key}'] & loc
                if gate in ('boundary', 'flag'):
                    per = {n: int((hit & regdil[n]).sum()) for n in REGIONS}
                    per['other'] = int((hit & ~anyreg).sum())
                    located = max(per.values()) >= need
                    rec['at_injection_by_region'] = {k: v for k, v in per.items() if v}
                else:
                    located = int(hit.sum()) >= need
                    rec['at_injection_px'] = int(hit.sum())
                status_ok = st2[st] == 'FAIL' if kind == 'defect' else st2[st] != 'PASS'
                rec['located'] = bool(located); rec['status_ok'] = bool(status_ok)
                rec['result'] = 'DETECTED' if located and status_ok else 'MISSED'
            results.append(rec)

        # ---------------- clean controls ----------------
        run('identity', 'clean', None, F.copy(), None if B is None else B.copy(), None)
        outside = ~hair & ndimage.binary_dilation(hair, disk(3)) & ndimage.binary_dilation(M['crown'], disk(24)) & (Cp < 0.5)
        if outside.sum() >= 10:
            d = ndimage.distance_transform_edt(~hair)
            # stubble takes the colour of the nearest opaque hair pixel, as painted stubble would
            d, (iy, ix) = ndimage.distance_transform_edt(~hair, return_indices=True)
            G = F.copy(); G[..., 3][outside] = np.maximum(G[..., 3][outside], 0.6 * np.exp(-0.55 * d[outside]))
            G[..., :3][outside] = F[..., :3][iy[outside], ix[outside]]
            run('stubble-edge', 'clean', None, G, B, None)
        else:
            na('stubble-edge', 'clean', 'no hair outline over background at the crown')
        ys, xs = np.nonzero(hair & M['crown'])
        if len(ys):
            y0, x0 = ys.min(), int(np.median(xs[ys == ys.min()]))
            G = F.copy()
            root = F[y0 + 1, x0, :3]   # the strand takes the colour of the hair it grows from
            for k in range(1, 11):
                G[y0 - k, x0 + k // 3, 3] = 0.6; G[y0 - k, x0 + k // 3, :3] = root
            run('flyaway-strand', 'clean', None, G, B, None)
            part = hair & (Cp >= 0.99) & (np.abs(np.arange(512)[None, :] - x0) <= 1) & ndimage.binary_dilation(M['crown'], disk(2))
            if part.sum() >= 3:
                G = F.copy(); G[..., 3][part] = 0
                run('intended-part', 'clean', None, G, B, None)
            else:
                na('intended-part', 'clean', 'no front hair over the opaque skull on the crown midline')
        else:
            na('flyaway-strand', 'clean', 'no front hair on the crown'); na('intended-part', 'clean', 'no front hair on the crown')

        # ---------------- intent-required (must be flagged, never passed by geometry) ----------------
        side = 'l' if M['ear_l'].any() else 'r'
        ear = M[f'ear_{side}']
        dear = ndimage.distance_transform_edt(~ear)
        anyart = (F[..., 3] > 0.02) | ((B[..., 3] > 0.02) if B is not None else False)
        for w, nm in ((8, 'natural-ear-gap-8px'), (5, 'wide-near-ear-gap-5px')):
            region = (dear <= w) & (Cp < 0.5)
            if (region & hair).sum() >= 6:
                G = F.copy(); G[..., 3][region] = 0; G = drop_orphans(G)
                Bk = None if B is None else B.copy()
                if Bk is not None:
                    Bk[..., 3][region] = 0
                run(nm, 'intent', 'flag', G, Bk, region & anyart)
            else:
                na(nm, 'intent', 'fewer than 6 solid hair pixels within that distance of the visible ear')
        allhair = hair | ((B[..., 3] >= SOLID) if B is not None else False)
        core = ndimage.binary_erosion(allhair & (Cp < 0.01), disk(6)) & head_zone
        yy, xx = np.nonzero(core)
        if len(yy):
            i = len(yy) // 2; hole = np.zeros_like(hair); hole[yy[i] - 3:yy[i] + 4, xx[i] - 3:xx[i] + 4] = True
            G = F.copy(); G[..., 3][hole] = 0
            Bk = None if B is None else B.copy()
            if Bk is not None:
                Bk[..., 3][hole] = 0
            run('enclosed-hole-7x7', 'intent', 'flag', G, Bk, hole)
        else:
            na('enclosed-hole-7x7', 'intent', 'no opaque hair over background wide enough for a 7x7 hole in the head zone')

        # ---------------- injected defects ----------------
        zone = ndimage.binary_dilation(ear, disk(8))
        for w in (1, 2):
            G, cut = carve_contact(F, Cp, zone, w)
            if (F[..., 3][cut] >= SOLID).sum() >= 3:
                run(f'ear-slit-{w}px', 'defect', 'boundary', G, B, cut)
            else:
                na(f'ear-slit-{w}px', 'defect', f'fewer than 3 solid hair px within {w} px of the visible ear')
        ys_e = np.nonzero(ear)[0]; ymid = int(np.median(ys_e)) if len(ys_e) else 0
        rows = np.arange(512)[:, None]
        pocket = (dear <= 6) & (Cp < 0.5) & (rows < ymid)
        G, slit = carve_contact(F, Cp, zone & (rows >= ymid), 1)
        far_slit = slit & ~ndimage.binary_dilation(pocket, disk(4))
        if (F[..., 3][far_slit] >= SOLID).sum() >= 4 and (pocket & hair).sum() >= 6:
            G[..., 3][pocket] = 0; G = drop_orphans(G)
            run('slit-beside-pocket', 'defect', 'boundary', G, B, far_slit)
        else:
            na('slit-beside-pocket', 'defect', 'the ear has too little solid hair above and below its midline')
        for nm, regs in (('jaw-slit-2px', ('side_l', 'side_r')), ('temple-slit-2px', ('temple_l', 'temple_r', 'forehead_l', 'forehead_r'))):
            z = ndimage.binary_dilation(np.any(np.stack([M[r] for r in regs]), 0), disk(6))
            G, cut = carve_contact(F, Cp, z, 2)
            if (F[..., 3][cut] >= SOLID).sum() >= 4:
                run(nm, 'defect', 'boundary', G, B, cut)
            else:
                na(nm, 'defect', 'fewer than 4 solid hair px within 2 px of the plate there')
        dneck = ndimage.distance_transform_edt(~(Cp >= 0.5))
        band = ndimage.binary_dilation(M['neck'], disk(10)) & (Cp < 0.5) & (dneck <= 2) & (F[..., 3] >= 0.9)
        if band.sum() >= 4:
            G = F.copy(); G[..., 3][band] = 0.6
            run('nape-partial-cover', 'defect', 'boundary', G, B, band)
        else:
            na('nape-partial-cover', 'defect', 'no opaque front hair within 2 px of the neck')
        # off-edge specks: isolated alpha-0.15 dots 3 px outside the front outline over background, with the
        # pixels between left as they are (a faint bridge may connect them, as in the art)
        dsol = ndimage.distance_transform_edt(~hair)
        ring = (dsol >= 2.9) & (dsol <= 3.2) & (Cp < 0.01) & (F[..., 3] < 0.02) & ndimage.binary_dilation(M['head'], disk(16))
        yy, xx = np.nonzero(ring)
        dots = np.zeros_like(hair)
        for i in range(0, len(yy), max(1, len(yy) // 30)):
            if not ndimage.binary_dilation(dots, disk(2))[yy[i], xx[i]]:
                dots[yy[i], xx[i]] = True
        if dots.sum() >= 24:
            G = F.copy(); G[..., 3][dots] = 0.15
            d0, (iy, ix) = ndimage.distance_transform_edt(~hair, return_indices=True)
            G[..., :3][dots] = F[..., :3][iy[dots], ix[dots]]
            bridge = ndimage.binary_dilation(dots, disk(2)) & (dsol < 2.9) & ~hair & (G[..., 3] < 0.03)
            G[..., 3][bridge] = np.maximum(G[..., 3][bridge], 0.03)
            run('off-edge-specks', 'defect', 'speck', G, B, dots)
        else:
            na('off-edge-specks', 'defect', 'fewer than 24 places 3 px outside the outline over background')
        occupied = anyart | (Cp > 0.01)
        d = ndimage.distance_transform_edt(~occupied)
        yy, xx = np.nonzero((d >= 9) & (d <= 10) & ndimage.binary_dilation(M['head'], disk(20)))
        blob = np.zeros_like(hair)
        if len(yy):
            cy, cx = yy[len(yy) // 2], xx[len(xx) // 2]; blob[cy - 4:cy + 5, cx - 4:cx + 5] = disk(4); blob &= d >= 5
        for layer in ('front', 'back'):
            if layer == 'back' and B is None:
                for nm in ('detached-haze', 'light-fringe', 'skin-matte'):
                    na(f'back-{nm}', 'defect', 'no back layer in this case')
                continue
            src = F if layer == 'front' else B
            pre = '' if layer == 'front' else 'back-'

            def pair(G):
                return (G, B) if layer == 'front' else (F, G)
            if blob.any():
                G = src.copy(); G[..., 3][blob] = 0.12; G[..., :3][blob] = hair_rgb
                run(f'{pre}detached-haze', 'defect', 'detached', *pair(G), blob)
            else:
                na(f'{pre}detached-haze', 'defect', 'no empty area 9-10 px from all art near the head')
            if layer == 'front':
                semi = (F[..., 3] > 0.3) & (F[..., 3] < 0.9)
            else:
                bv = B[..., 3] * (1 - sk[..., 3]) * (1 - of[..., 3]) * (1 - F[..., 3])
                semi = (bv > 0.3) & (bv < 0.9) & (B[..., 3] > 0.3) & (B[..., 3] < 0.9)
            if semi.sum() >= 40:
                G = src.copy(); G[..., :3][semi] = 0.97
                run(f'{pre}light-fringe', 'defect', 'fringe', *pair(G), semi)
            else:
                na(f'{pre}light-fringe', 'defect', 'fewer than 40 visible semi-transparent px in this layer')
            mt = semi & (Cp < 0.5)
            if mt.sum() >= 8:
                G = src.copy(); G[..., :3][mt] = sk_rgb
                run(f'{pre}skin-matte', 'defect', 'matte', *pair(G), mt)
            else:
                na(f'{pre}skin-matte', 'defect', 'fewer than 8 visible semi-transparent px over background in this layer')

    def n(kind, res=None):
        return sum(r['kind'] == kind and (res is None or r['result'] == res) for r in results)
    summ = {'cases': list(CASES),
            'clean': {'run': n('clean') - n('clean', 'NOT_APPLICABLE'), 'ok': n('clean', 'CLEAN_OK'), 'not_applicable': n('clean', 'NOT_APPLICABLE')},
            'intent': {'run': n('intent') - n('intent', 'NOT_APPLICABLE'), 'flagged': n('intent', 'DETECTED'), 'not_applicable': n('intent', 'NOT_APPLICABLE')},
            'defect': {'run': n('defect') - n('defect', 'NOT_APPLICABLE'), 'detected': n('defect', 'DETECTED'), 'not_applicable': n('defect', 'NOT_APPLICABLE')},
            'missed': [f"{r['case']} {r['fixture']}" for r in results if r['result'] == 'MISSED'],
            'false_alarms': [f"{r['case']} {r['fixture']}: {r['failures']}" for r in results if r['result'] == 'FALSE_ALARM'],
            'gates': {k: {'plane': v[0], 'count': v[1], 'status': v[2]} for k, v in GATES.items()}, 'clean_max_new_px': CLEAN_MAX}
    rr = summ['defect']; summ['recall_defects'] = f"{rr['detected']}/{rr['run']}"
    ri = summ['intent']; summ['recall_intent_flagging'] = f"{ri['flagged']}/{ri['run']}"
    rc = summ['clean']; summ['specificity_clean'] = f"{rc['ok']}/{rc['run']}"
    write_json(out / 'V2_CONTROLS.json', {'summary': summ, 'results': results})
    print(json.dumps(summ, indent=1))
    for r in results:
        if r['result'] in ('MISSED', 'FALSE_ALARM'):
            print(r['result'], r['case'], r['fixture'], r.get('new_px'), r.get('at_injection_by_region', r.get('at_injection_px')), r.get('failures'), r['v2_status'], r['v2_status_base'])
    return 0 if not summ['missed'] and not summ['false_alarms'] else 1


if __name__ == '__main__':
    sys.exit(main())
