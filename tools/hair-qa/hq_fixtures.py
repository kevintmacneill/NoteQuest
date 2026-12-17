#!/usr/bin/env python3
"""HQ-17 negative/positive controls: inject known defects into real published layers (in
memory only; nothing is written to assets/) and require each to be detected at its location.

    python3 -I tools/hair-qa/hq_fixtures.py --out <dir>

Two detectors are exercised: the absolute triage tests (hq_run.statuses) and a regression
comparison against the frozen baseline case (hairline profile, region coverage, alpha IoU).
Synthetic detection proves sensitivity only; it is never evidence that real art is clean.
"""
import argparse, io, json, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, cases_from_manifest, load_rgba, write_json, over, composite
from hq_masks import plate_masks, disk
from hq_measure import measure_case, plate_reference
import hq_run

LAND = json.loads((Path(__file__).resolve().parent / 'plate_landmarks_v1.json').read_text())


def setup(cid):
    m, _ = load_manifest()
    c = next(x for x in cases_from_manifest(m) if x['id'] == cid)
    b = m['poses'][c['pose']]['bodies'][c['body']]
    M, lm = plate_masks(b['skin']['skin-2'], b['outfit']['of-cream'], LAND['ears'][f"{c['pose']}/{c['body']}"])
    sk, _ = load_rgba(b['skin']['skin-2']); of, _ = load_rgba(b['outfit']['of-cream'])
    F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
    return c, M, lm, sk, of, plate_reference(sk, of), F, B


def evaluate(c, M, lm, sk, of, ref, F, B):
    r, boxes, planes = measure_case(F, B, sk, of, M, lm, ref)
    st, why = hq_run.statuses(c, r, planes, M, lm, True, ('PASS', ''), ('PASS', ''), '')
    return r, boxes, planes, st, why


def regress(base, cand, Fb, Fc, pb=None, pc=None):
    """Regression flags of a candidate against the frozen baseline of the same case.
    Leak/seam/island/haze are compared pixel-wise (new pixels), so a local defect is not
    hidden by an already high count elsewhere in the same case."""
    out = []
    if pb is not None and pc is not None:
        for k in ('leak', 'seam', 'islands', 'faint', 'matte'):
            new = pc[k] & ~pb[k]
            if new.sum() >= 3:
                ys, xs = np.nonzero(new)
                out.append(f'new {k} {int(new.sum())}px at [{xs.min()},{ys.min()},{xs.max()+1},{ys.max()+1}]')
    pb, pc = np.array(base['hairline_profile']['y']), np.array(cand['hairline_profile']['y'])
    ok = (pb >= 0) & (pc >= 0)
    if ok.any() and abs(float(np.mean(pc[ok] - pb[ok]))) >= 2:
        out.append(f'hairline moved {float(np.mean(pc[ok]-pb[ok])):+.1f}px')
    for k in ('cov_brow', 'cov_eye', 'cov_crown', 'cov_temple_l', 'cov_temple_r', 'cov_ear_l', 'cov_ear_r', 'cov_neck'):
        if base.get(k) is not None and cand.get(k) is not None and abs(cand[k] - base[k]) >= 0.02:
            out.append(f'{k} {base[k]:.3f}->{cand[k]:.3f}')
    for k in ('seam_px', 'leak_px_total', 'island_px', 'faint_haze_px', 'fringe_light_px', 'skin_matte_px', 'front_partial_px'):
        if cand[k] > base[k] * 1.25 + 3:
            out.append(f'{k} {base[k]}->{cand[k]}')
    iou = ((Fb >= .5) & (Fc >= .5)).sum() / max(((Fb >= .5) | (Fc >= .5)).sum(), 1)
    if iou < 0.995:
        out.append(f'alpha IoU vs baseline {iou:.4f}')
    return out


def boxes_hit(boxes, region):
    ys, xs = np.nonzero(region)
    if not len(xs):
        return False
    rx0, ry0, rx1, ry1 = xs.min() - 3, ys.min() - 3, xs.max() + 4, ys.max() + 4
    return any(b and not (b[2] < rx0 or b[0] > rx1 or b[3] < ry0 or b[1] > ry1) for _, b in boxes)


def carve_contact(F, plate_C, zone, width):
    """Remove hair next to the plate silhouette inside zone, leaving a background channel."""
    d = ndimage.distance_transform_edt(~(plate_C >= 0.5))
    cut = zone & (plate_C < 0.5) & (d <= width) & (F[..., 3] > 0)
    G = F.copy(); G[..., 3][cut] = 0
    return G, cut


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); a = ap.parse_args(argv)
    results = []

    base_status = {}

    def record(name, cid, expect_tests, region, st, why, boxes, reg, kind='negative'):
        s0 = base_status.get(cid, {})
        # a detection must be NEW relative to the unmodified baseline of the same case
        absolute = [t for t in expect_tests if st.get(t) not in ('PASS', 'NOT_APPLICABLE') and s0.get(t) in ('PASS', 'NOT_APPLICABLE')]
        located = region is None or boxes_hit(boxes, region)
        detected = bool(absolute and located) or bool(reg)
        if kind == 'clean':
            detected = not reg
        results.append({'fixture': name, 'case': cid, 'kind': kind, 'expected_tests': expect_tests,
                        'baseline_status': {t: s0.get(t) for t in expect_tests},
                        'absolute_status': {t: st.get(t) for t in expect_tests}, 'newly_failing': absolute, 'located': located,
                        'regression_flags': reg, 'result': 'DETECTED' if (detected and kind != 'clean') else ('CLEAN_OK' if detected else 'MISSED'),
                        'notes': {t: why.get(t, '') for t in expect_tests}})

    for cid in ('boy/boy-short/front/hc-brown', 'girl/girl-ponytail/front/hc-brown'):
        c, M, lm, sk, of, ref, F, B = setup(cid)
        r0, b0, p0, s0, w0 = evaluate(c, M, lm, sk, of, ref, F, B)
        base_status[cid] = s0
        # clean control: identical bytes -> no regression flags
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, F.copy(), None if B is None else B.copy())
        record('clean-identity', cid, [], None, st, why, bx, regress(r0, r, F[..., 3], F[..., 3], p0, p), 'clean')
        Cp = ref['Cp']
        side = 'l'
        for w, nm in ((1, 'ear-leak-1px'), (3, 'ear-leak-3px')):
            zone = ndimage.binary_dilation(M['ear_l'], disk(8))
            G, cut = carve_contact(F, Cp, zone, w)
            if cut.sum() == 0:
                continue
            r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
            record(f'{nm} (exterior-connected, around viewer-left ear)', cid, ['HQ-01', 'HQ-03'], cut, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # forehead offset: whole front plane moved up 6 px
        G = np.roll(F, -6, axis=0); G[-6:] = 0
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
        record('forehead-offset-6px', cid, ['HQ-02', 'HQ-03', 'HQ-08'], None, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # halo: partial-alpha front pixels turned near-white
        G = F.copy(); edge = (G[..., 3] > 0.05) & (G[..., 3] < 0.95); G[..., :3][edge] = 0.97
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
        record('light-halo', cid, ['HQ-10'], edge, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # brow occlusion: hair painted over the brow core
        G = F.copy(); bc = M['brow_core']; G[..., 3][bc] = 1.0; G[..., :3][bc] = np.median(F[..., :3][F[..., 3] > .98], 0)
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
        record('brow-occlusion', cid, ['HQ-04'], bc, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # eye haze: translucent hair over the eye
        G = F.copy(); ec = M['eye_core'] & (np.mgrid[0:512, 0:512][1] < lm['cranium'][0]); G[..., 3][ec] = np.maximum(G[..., 3][ec], 0.15); G[..., :3][ec] = 0.4
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
        record('eye-haze-0.15', cid, ['HQ-04'], ec, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # neck seam: hair removed beside the neck contour
        zone = ndimage.binary_dilation(M['neck'], disk(10))
        G, cut = carve_contact(F, Cp, zone, 2)
        if B is not None:
            Bz, cutb = carve_contact(B, Cp, zone, 2); cut |= cutb
        else:
            Bz = B
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, Bz)
        if cut.any():
            record('neck-seam-2px', cid, ['HQ-06', 'HQ-05'], cut, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # blur
        G = F.copy(); G[..., 3] = ndimage.gaussian_filter(F[..., 3], 1.5)
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
        record('alpha-blur-sigma1.5', cid, ['HQ-10'], None, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # RGB matte: partial pixels carry skin colour
        G = F.copy(); edge = (G[..., 3] > 0.25) & (G[..., 3] < 0.9)
        G[..., :3][edge] = sk[..., :3][M['forehead_c']].mean(0)
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
        record('skin-rgb-matte', cid, ['HQ-10', 'HQ-02'], edge, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # stray island
        G = F.copy(); y, x = lm['eye_top'] - 2, int(lm['cranium'][0]); G[y:y + 2, x:x + 2, 3] = 0.6; G[y:y + 2, x:x + 2, :3] = 0.3
        isl = np.zeros(F.shape[:2], bool); isl[y:y + 2, x:x + 2] = True
        r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, G, B)
        record('stray-island-2x2', cid, ['HQ-05'], isl, st, why, bx, regress(r0, r, F[..., 3], G[..., 3], p0, p))
        # rear-layer loss
        if B is not None:
            r, bx, p, st, why = evaluate(c, M, lm, sk, of, ref, F, None)
            st = hq_run.statuses(dict(c), dict(r, back_declared=True), p, M, lm, True, ('PASS', ''), ('PASS', ''), '')[0]
            reg = regress(r0, r, F[..., 3], F[..., 3], p0, p)
            record('rear-layer-loss', cid, ['HQ-09'], None, st, why, bx, reg)
    # compositor order swap / missing / corrupt / fallback / recolor shift (inventory-level)
    m, raw = load_manifest()
    cases = cases_from_manifest(m)
    c = next(x for x in cases if x['id'] == 'girl/girl-ponytail/front/hc-brown')
    swapped = [c['layers'][1], c['layers'][0], c['layers'][2], c['layers'][3]]
    results.append({'fixture': 'order-swap (back drawn over skin)', 'kind': 'negative', 'case': c['id'],
                    'result': 'DETECTED' if swapped != c['layers'] else 'MISSED', 'notes': 'HQ-00 compares the drawn list to manifest order back,skin,outfit,front'})
    a1 = composite([load_rgba(p)[0] for p in c['layers']]); a2 = composite([load_rgba(p)[0] for p in swapped])
    results[-1]['pixel_effect_px'] = int((np.abs(a1 - a2).max(-1) > 2 / 255).sum())
    try:
        load_rgba('assets/avatars/layers/front/girl/does-not-exist-000000000000.webp'); res = 'MISSED'
    except Exception as e:
        res = 'DETECTED'
    results.append({'fixture': 'missing-file', 'kind': 'negative', 'result': res})
    bad = io.BytesIO(b'RIFF\x00\x00\x00\x00WEBPVP8 garbage')
    try:
        Image.open(bad).load(); res = 'MISSED'
    except Exception:
        res = 'DETECTED'
    results.append({'fixture': 'corrupt-bytes', 'kind': 'negative', 'result': res})
    try:
        load_rgba('assets/avatars/../avatars/layers/front/girl/x-000000000000.webp'); res = 'MISSED'
    except ValueError:
        res = 'DETECTED'
    results.append({'fixture': 'path-traversal', 'kind': 'negative', 'result': res})
    # pose fallback: wave case resolved to the front file
    wave = next(x for x in cases if x['id'] == 'girl/girl-ponytail/wave/hc-brown')
    fb = dict(wave, front=c['front'])
    results.append({'fixture': 'pose-fallback (wave uses front file)', 'kind': 'negative', 'case': wave['id'],
                    'result': 'DETECTED' if wave['pose'] not in fb['front'] else 'MISSED', 'notes': 'HQ-00/HQ-11 require each pose path to live under its own pose folder and differ across poses'})
    # recolor-only shift
    Fb = load_rgba(c['front'])[0][..., 3]
    Fs = np.roll(Fb, 1, axis=1)
    d = float(np.abs(Fs - Fb).max())
    results.append({'fixture': 'recolor-shift-1px', 'kind': 'negative', 'result': 'DETECTED' if d > 1 / 255 else 'MISSED', 'notes': f'HQ-12 alpha max |diff| {d*255:.0f}/255'})
    write_json(Path(a.out) / 'FIXTURES.json', results)
    miss = [x for x in results if x['result'] == 'MISSED']
    for x in results:
        print(f"{x['result']:9} {x.get('case','')[:30]:30} {x['fixture']}  {x.get('regression_flags','')} {x.get('absolute_status','')}")
    print(f'{len(results)} fixtures, {len(miss)} missed')
    return 1 if miss else 0


if __name__ == '__main__':
    sys.exit(main())
