#!/usr/bin/env python3
"""v2 boundary attribution and edge-fuzz metrics, computed ALONGSIDE v1 (hq_measure / hq_run are unchanged).

v1 counts a pixel by where it is (near hair, near the plate, inside a closing). v2 first says what the
pixel is in the composite, so a moving mask cannot change a count and a normal anti-aliased outline is
not counted as a defect:

Boundary (composite alpha C, the skin plate alpha Cp, solid hair H = front | visible back >= 0.5):
  exterior          low (C < 0.5) pixels connected to the image border
  edge_aa           C >= 0.5 within 1 px of the exterior or of intended negative space (normal outline)
  negative_space    an interior low region whose inscribed radius is > 2 px (under the jaw beside a braid,
                    a wide ear gap the drawing intends): reported, not a defect by itself
  slit              an interior low region no more than 2 px in inscribed radius (a hole you can see through)
  inlet             exterior background that a 3 px closing fills AND that lies within 3 px of both solid
                    hair and the solid plate (a hair-to-body slit open at one end), less pocket tips
  pocket_tip        such pixels within 3 px of background at least 7 px wide: where the sides of a wide
                    pocket converge (reported, not counted)
  partial_cover     interior 0.5 <= C < 0.9 within 2 px of both solid hair and the solid plate, where the
                    plate is not itself opaque (the interior part of v1's seam)
  boundary_defect   (slit | inlet | partial_cover with >= 25 % background) near hair in the head zone and
                    outside the plate's own gaps; per region with v1's 4 px triage count.
Edge fuzz (front layer F, straight colour):
  faint_falloff     0.02 < F < 0.25 reachable from solid hair through F > 0.02 within 4 px: an edge's falloff
  faint_detached    0.02 < F < 0.25 not so reachable: haze floating off the hair (v1 counts both beyond 2 px)
  fringe_visible    v1's light-fringe pixels whose premultiplied excess lightness F * dL is > 6 L units
  matte_visible     v1's skin-coloured semi-transparent pixels where the plate does not cover them (Cp < 0.5)
v2 HQ-10 uses v1's counts (20 / 30 / 6 px) on these narrower sets; the v1 statuses stay in force and are
reported beside v2. Injected-defect fixtures and clean controls (hq_v2_controls.py) check that v2 still
detects every injected defect.

    python3 -I tools/hair-qa/hq_v2.py --out <dir> [--cases all|brown]
"""
import argparse, json, sys, time
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import ndimage
from skimage.color import rgb2lab

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, cases_from_manifest, load_rgba, write_json
from hq_masks import plate_masks, disk
from hq_measure import measure_case, plate_reference, gaps, EPS, SOLID
import hq_run

LAND = json.loads((Path(__file__).resolve().parent / 'plate_landmarks_v1.json').read_text())
REGIONS = ('ear_ring_l', 'ear_ring_r', 'temple_l', 'temple_r', 'nape', 'collar')
T2 = {'boundary_defect_px': hq_run.T['visible_seam_px'], 'faint_detached_px': hq_run.T['faint_haze_px'],
      'fringe_visible_px': hq_run.T['fringe_light_px'], 'matte_visible_px': hq_run.T['skin_matte_px'],
      'transition_ratio': hq_run.T['transition_ratio'], 'fringe_premult_dL': 6.0, 'falloff_px': 4}


def attribute(C, hair_solid, plate_solid):
    low = C < 0.5
    lab, n = ndimage.label(low, np.ones((3, 3), bool))
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    ext = np.isin(lab, list(border))
    dt = ndimage.distance_transform_edt(low)
    w = ndimage.maximum(dt, lab, index=np.arange(1, n + 1)) if n else np.array([])
    wide = np.isin(lab, np.flatnonzero(w > 2.0) + 1) & ~ext
    slit = low & ~ext & ~wide
    between = ndimage.binary_dilation(hair_solid, disk(3)) & ndimage.binary_dilation(plate_solid, disk(3))
    inlet = ext & gaps(~low, 3) & between
    # the last few pixels of a wide pocket (where its sides converge) are not a slit: drop inlet pixels
    # within 3 px of background at least 7 px wide, and report them separately as pocket tips
    wide_bg = ndimage.binary_opening(np.pad(ext, 4), disk(3))[4:-4, 4:-4]
    tip = inlet & ndimage.binary_dilation(wide_bg, disk(3))
    inlet &= ~tip
    edge = ndimage.binary_dilation(ext | wide, np.ones((3, 3), bool)) & ~low
    return {'exterior': ext & ~inlet & ~tip, 'pocket_tip': tip, 'edge_aa': edge, 'negative_space': wide, 'slit': slit, 'inlet': inlet,
            'interior_partial': ~low & ~edge & (C < 0.9)}


def geodesic_reach(seed, allowed, steps):
    r = seed.copy()
    k = np.ones((3, 3), bool)
    for _ in range(steps):
        r = ndimage.binary_dilation(r, k) & allowed | seed
    return r


def measure_v2(front, back, skin, outfit, M, lm, ref, planes):
    F = front[..., 3]
    C = planes['C']
    hair_solid = (F + planes['back_vis']) >= SOLID
    plate_solid = ref['Cp'] >= 0.5
    A = attribute(C, hair_solid, plate_solid)
    head_zone = ndimage.binary_dilation(M['head'] | M['neck'], disk(14))
    near_hair = ndimage.binary_dilation(hair_solid, disk(3))
    dh = ndimage.distance_transform_edt(~hair_solid); ds = ndimage.distance_transform_edt(~plate_solid)
    plate_gaps = ref['gap2'] | ref['gap4']
    zone = head_zone & near_hair & ~plate_gaps
    partial = A['interior_partial'] & (dh <= 2) & (ds <= 2) & ~(ref['Cp'] >= 0.9)
    defect = ((A['slit'] | A['inlet']) | (partial & ((1 - C) >= 0.25))) & zone
    r = {'v2_slit_px': int((A['slit'] & zone).sum()), 'v2_inlet_px': int((A['inlet'] & zone).sum()),
         'v2_partial_cover_px': int((partial & zone).sum()),
         'v2_partial_cover_visible_px': int((partial & zone & ((1 - C) >= 0.25)).sum()),
         'v2_edge_aa_px': int((A['edge_aa'] & zone).sum()), 'v2_pocket_tip_px': int((A['pocket_tip'] & zone).sum()), 'v2_negative_space_px': int((A['negative_space'] & zone).sum()),
         'v2_boundary_defect_px': int(defect.sum()),
         'v2_boundary_bg_energy': round(float((1 - C[defect]).sum()), 2)}
    for n in REGIONS:
        r[f'v2_boundary_defect_px_{n}'] = int((defect & ndimage.binary_dilation(M[n], np.ones((5, 5), bool))).sum())
    # edge fuzz
    solid = F >= SOLID
    faint = (F > EPS) & (F < 0.25)
    reach = geodesic_reach(solid, F > EPS, T2['falloff_px'])
    r['v2_faint_falloff_px'] = int((faint & reach & ~solid).sum())
    detached = faint & ~reach
    r['v2_faint_detached_px'] = int(detached.sum())
    labF = rgb2lab(np.clip(front[..., :3], 0, 1))
    opaque = F >= 0.98
    w = ndimage.uniform_filter(opaque.astype(np.float32), 5)
    Lo = ndimage.uniform_filter(np.where(opaque, labF[..., 0], 0).astype(np.float32), 5)
    near_op = w > 0.04
    fr = (F > 0.1) & (F < 0.9) & near_op
    dL = labF[..., 0] - np.where(near_op, Lo / np.maximum(w, 1e-6), 0)
    fringe_vis = fr & (dL > 20) & (F * dL > T2['fringe_premult_dL'])
    r['v2_fringe_visible_px'] = int(fringe_vis.sum())
    dEs = np.sqrt(((labF - np.array(lm['skin_ref_lab'])) ** 2).sum(-1))
    matte_vis = (F > 0.2) & (F < 0.95) & (dEs < 10) & (ref['Cp'] < 0.5)
    r['v2_matte_visible_px'] = int(matte_vis.sum())
    planes2 = {'defect': defect, 'slit': A['slit'] & zone, 'inlet': A['inlet'] & zone, 'partial': partial & zone,
               'detached': detached, 'fringe_vis': fringe_vis, 'matte_vis': matte_vis, 'attr': A}
    return r, planes2


def status_v2(r1, r2):
    s, why = {}, {}
    bad = [n for n in REGIONS if r2[f'v2_boundary_defect_px_{n}'] >= T2['boundary_defect_px']]
    s['V2-BOUNDARY'] = 'FAIL' if bad else 'PASS'
    why['V2-BOUNDARY'] = ', '.join(f"{n} {r2[f'v2_boundary_defect_px_{n}']}px" for n in bad)
    e = []
    if r2['v2_faint_detached_px'] >= T2['faint_detached_px']: e.append(f"detached haze {r2['v2_faint_detached_px']}px")
    if r2['v2_fringe_visible_px'] >= T2['fringe_visible_px']: e.append(f"visible light fringe {r2['v2_fringe_visible_px']}px")
    if r2['v2_matte_visible_px'] >= T2['matte_visible_px']: e.append(f"skin matte over background {r2['v2_matte_visible_px']}px")
    if r1['transition_ratio'] >= T2['transition_ratio']: e.append(f"wide soft edge, transition ratio {r1['transition_ratio']}")
    s['V2-HQ-10'] = 'FAIL' if e else 'PASS'
    why['V2-HQ-10'] = '; '.join(e)
    return s, why


class Ctx:
    def __init__(self):
        self.m, _ = load_manifest()
        self.cache = {}

    def plate(self, pose, body):
        k = (pose, body)
        if k not in self.cache:
            b = self.m['poses'][pose]['bodies'][body]
            M, lm = plate_masks(b['skin']['skin-2'], b['outfit']['of-cream'], LAND['ears'][f'{pose}/{body}'])
            sk, _ = load_rgba(b['skin']['skin-2']); of, _ = load_rgba(b['outfit']['of-cream'])
            self.cache[k] = (M, lm, sk, of, plate_reference(sk, of))
        return self.cache[k]


def run_case(ctx, c, F=None, B=None):
    M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
    if F is None:
        F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
    r1, _, p1 = measure_case(F, B, sk, of, M, lm, ref)
    st1, _ = hq_run.statuses(c, r1, p1, M, lm, True, ('PASS', ''), ('PASS', ''), '')
    r2, p2 = measure_v2(F, B, sk, of, M, lm, ref, p1)
    st2, why2 = status_v2(r1, r2)
    return r1, st1, r2, st2, why2, p2


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--cases', default='all')
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(); t0 = time.time()
    cases = [c for c in cases_from_manifest(ctx.m) if a.cases == 'all' or c['color'] == 'hc-brown']
    rows = []
    for c in cases:
        r1, st1, r2, st2, why2, _ = run_case(ctx, c)
        v1_boundary = 'FAIL' if any(st1[t] == 'FAIL' for t in ('HQ-01', 'HQ-06', 'HQ-07')) else 'PASS'
        rows.append({'id': c['id'], 'v1': {'HQ-01': st1['HQ-01'], 'HQ-06': st1['HQ-06'], 'HQ-07': st1['HQ-07'], 'HQ-10': st1['HQ-10'],
                                            'boundary_any': v1_boundary},
                     'v2': st2, 'v2_why': why2, 'v2_metrics': r2,
                     'v1_metrics': {k: r1[k] for k in ('seam_px', 'opening_px', 'seam_bg_energy', 'faint_haze_px', 'fringe_light_px', 'skin_matte_px', 'transition_ratio')}})
    def cnt(f):
        return dict(Counter(f(r) for r in rows))
    summ = {'cases': len(rows), 'seconds': round(time.time() - t0, 1),
            'v1_boundary_any(HQ-01|06|07)': cnt(lambda r: r['v1']['boundary_any']), 'v2_boundary': cnt(lambda r: r['v2']['V2-BOUNDARY']),
            'v1_HQ-10': cnt(lambda r: r['v1']['HQ-10']), 'v2_HQ-10': cnt(lambda r: r['v2']['V2-HQ-10']),
            'boundary_v1_vs_v2': cnt(lambda r: f"{r['v1']['boundary_any']}->{r['v2']['V2-BOUNDARY']}"),
            'hq10_v1_vs_v2': cnt(lambda r: f"{r['v1']['HQ-10']}->{r['v2']['V2-HQ-10']}"),
            'v2_HQ-10_reasons': dict(Counter(p.split(' ')[0] + ' ' + p.split(' ')[1] for r in rows for p in r['v2_why']['V2-HQ-10'].split('; ') if p)),
            'totals': {k: sum(r['v2_metrics'][k] for r in rows) for k in ('v2_slit_px', 'v2_inlet_px', 'v2_partial_cover_px', 'v2_partial_cover_visible_px', 'v2_edge_aa_px', 'v2_pocket_tip_px', 'v2_negative_space_px', 'v2_boundary_defect_px', 'v2_faint_falloff_px', 'v2_faint_detached_px', 'v2_fringe_visible_px', 'v2_matte_visible_px')},
            'thresholds': T2, 'note': 'v1 statuses are unchanged and remain in force; v2 is reported beside them for review.'}
    write_json(out / 'V2_CASES.json', {'summary': summ, 'cases': rows})
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
