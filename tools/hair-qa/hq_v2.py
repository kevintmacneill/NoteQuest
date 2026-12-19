#!/usr/bin/env python3
"""v2 boundary attribution and edge-fuzz metrics, computed ALONGSIDE v1 (hq_measure / hq_run are unchanged).

v1 counts a pixel by where it is (near hair, near the plate, inside a closing). v2 first says what the
pixel is in the composite, so a moving mask cannot change a count. v2 is fail-safe: geometry alone never
declares a pixel intended. Anything that might be intended art is labelled intent-required and keeps the
case UNRESOLVED until a trusted pose/style contour reference says otherwise. No such reference exists in
the repository today, so no v2 result clears a v1 flag.

Boundary (composite alpha C, the skin plate alpha Cp, solid hair H = front | visible back >= 0.5):
  exterior          low (C < 0.5) pixels connected to the image border
  outline_aa        C >= 0.5 within 1 px of the exterior (the figure's own anti-aliased outline)
  opening_edge_aa   C >= 0.5 within 1 px of a wide interior opening or its tips (reported; slit edges stay
                    partial cover)
  wide_opening      the parts of an interior low region that hold a 5 px disk: INTENT REQUIRED. It may be
                    drawn negative space (beside the neck under braids) or a large hole; geometry cannot tell.
  slit              the narrower parts of an interior low region more than 3 px from any wide part (a see-
                    through slit, even one that continues a wide opening)
  inlet             exterior background that a 3 px closing fills and that lies within 3 px of both solid
                    hair and the solid plate (a hair-to-body slit open at one end), less pocket tips
  pocket_tip        inlet pixels within 3 px of background at least 7 px wide, and narrow interior pixels within
                    3 px of a wide part: INTENT REQUIRED (where the sides of a wide opening converge)
  partial_cover     interior 0.5 <= C < 0.9 within 2 px of both solid hair and the solid plate, where the
                    plate is not itself opaque (the interior part of v1's seam)
  defect            slit | inlet | partial_cover showing >= 25 % background, near hair in the head zone and
                    outside the plate's own gaps
  intent_required   wide_opening | pocket_tip, under the same zone rule
V2-BOUNDARY: FAIL if any region holds >= 4 defect px (v1's visible-seam count); else UNRESOLVED if any
region holds >= 4 intent-required px; else PASS. Regions: ears, temples, forehead, jaw sides, crown, nape,
collar, plus everything else in the zone ('other').

Edge fuzz, measured on the front layer AND on the back layer's own alpha where the back layer shows
(visible alpha > 0.02; occlusion is not faintness) (straight colour):
  faint_falloff     0.02 < a < 0.25 reachable from solid hair through a > 0.02 within 4 px (reported)
  speck             a reachable faint pixel over background, >= 2 px off the solid hair, more than 0.03 more
                    opaque than every neighbour nearer the hair (a natural falloff only fades outward)
  faint_detached    0.02 < a < 0.25 not so reachable: haze floating off the hair (gated with specks)
  fringe_visible    v1's light-fringe rule (dL > 20 vs local opaque hair) where premultiplied a * dL > 6
  matte_candidate   0.2 < a < 0.95, colour within dE 10 of the plate skin AND more than dE 15 from the local
                    opaque hair, where the plate does not cover it (Cp < 0.5). Where the local hair is itself
                    within dE 15 of the skin, colour cannot separate them: matte_indistinct, reported only.
                    Either way it is a candidate, not proof of contamination.
V2-HQ-10 uses v1's counts (20 / 30 / 6 px) per layer plus v1's transition ratio. A v2 PASS where v1 FAILs is
reported as HELD: the v1 status stays in force until a person adjudicates it.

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
REGIONS = ('ear_ring_l', 'ear_ring_r', 'temple_l', 'temple_r', 'forehead_l', 'forehead_c', 'forehead_r',
           'side_l', 'side_r', 'crown', 'nape', 'collar')
T2 = {'boundary_px': hq_run.T['visible_seam_px'], 'faint_detached_px': hq_run.T['faint_haze_px'],
      'fringe_visible_px': hq_run.T['fringe_light_px'], 'matte_candidate_px': hq_run.T['skin_matte_px'],
      'transition_ratio': hq_run.T['transition_ratio'], 'fringe_premult_dL': 6.0, 'falloff_px': 4, 'speck_step': 0.03}
INTENT_REFERENCE = None   # no trusted pose/style contour reference is available; see module docstring


def attribute(C, hair_solid, plate_solid):
    low = C < 0.5
    lab, n = ndimage.label(low, np.ones((3, 3), bool))
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    ext = np.isin(lab, list(border))
    interior = low & ~ext
    # split interior openings by local width, not by the size of the whole component: the parts that hold a
    # 5 px disk are wide (intent required); narrow parts within 3 px of a wide part are pocket tips (intent
    # required); narrow parts farther away are slits (defects), even when attached to a wide opening
    core = ndimage.binary_opening(np.pad(interior, 3), disk(2))[3:-3, 3:-3] & interior
    narrow = interior & ~core
    near_core = ndimage.binary_dilation(core, disk(3))
    wide = core
    slit = narrow & ~near_core
    tip_int = narrow & near_core
    between = ndimage.binary_dilation(hair_solid, disk(3)) & ndimage.binary_dilation(plate_solid, disk(3))
    inlet = ext & gaps(~low, 3) & between
    wide_bg = ndimage.binary_opening(np.pad(ext, 4), disk(3))[4:-4, 4:-4]
    tip = inlet & ndimage.binary_dilation(wide_bg, disk(3))
    inlet &= ~tip
    k = np.ones((3, 3), bool)
    outline = ndimage.binary_dilation(ext, k) & ~low
    opening_edge = ndimage.binary_dilation(wide | tip_int, k) & ~low & ~outline
    return {'exterior': ext & ~inlet & ~tip, 'outline_aa': outline, 'opening_edge_aa': opening_edge,
            'wide_opening': wide, 'pocket_tip': tip | tip_int, 'slit': slit, 'inlet': inlet,
            'interior_partial': ~low & ~outline & ~opening_edge & (C < 0.9)}


def geodesic_reach(seed, allowed, steps):
    r = seed.copy()
    k = np.ones((3, 3), bool)
    for _ in range(steps):
        r = ndimage.binary_dilation(r, k) & allowed | seed
    return r


def fuzz(rgb, a, lm, Cp, vis_a=None):
    """Edge-fuzz planes for one layer: straight colour rgb, the layer's OWN alpha a. vis_a, if given, is the
    layer's visible alpha after occlusion: planes are kept only where it exceeds 0.02, and the fringe's
    premultiplied visibility uses it. (Measuring a back layer on its visible alpha would
    read occlusion by the plates or the front hair as faintness: an opaque back pixel half-hidden behind the
    ear's anti-aliased rim is not haze.)"""
    solid = a >= SOLID
    faint = (a > EPS) & (a < 0.25)
    reach = geodesic_reach(solid, a > EPS, T2['falloff_px'])
    lab = rgb2lab(np.clip(rgb, 0, 1))
    opaque = a >= 0.98
    w = ndimage.uniform_filter(opaque.astype(np.float32), 5)
    Lo = ndimage.uniform_filter(np.where(opaque, lab[..., 0], 0).astype(np.float32), 5)
    near_op = w > 0.04
    fr = (a > 0.1) & (a < 0.9) & near_op
    dL = lab[..., 0] - np.where(near_op, Lo / np.maximum(w, 1e-6), 0)
    skin = np.array(lm['skin_ref_lab'])
    dEs = np.sqrt(((lab - skin) ** 2).sum(-1))
    # local opaque hair colour (9 px window); where the hair itself is within dE 15 of the skin (blonde,
    # platinum, some ginger), colour cannot separate matte from hair: those pixels are reported, not gated
    w9 = ndimage.uniform_filter(opaque.astype(np.float32), 9)
    hl = np.stack([ndimage.uniform_filter(np.where(opaque, lab[..., i], 0).astype(np.float32), 9) for i in range(3)], -1) / np.maximum(w9, 1e-6)[..., None]
    have_hair = w9 > 0.02
    hair_vs_skin = np.sqrt(((hl - skin) ** 2).sum(-1))
    dEh = np.sqrt(((lab - hl) ** 2).sum(-1))
    skinlike = (a > 0.2) & (a < 0.95) & (dEs < 10) & (Cp < 0.5)
    separable = have_hair & (hair_vs_skin >= 15)
    # a natural edge falloff fades outward; a faint pixel over background that is clearly more opaque than
    # every neighbour nearer the solid hair is a speck sitting off the edge, even if faint pixels connect it
    d = ndimage.distance_transform_edt(~solid)
    pad_a = np.pad(a, 1); pad_d = np.pad(d, 1, constant_values=1e9)
    inner_max = np.zeros_like(a)
    H, W = a.shape
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == dx == 0:
                continue
            na = pad_a[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]; nd = pad_d[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
            inner_max = np.maximum(inner_max, np.where(nd < d, na, 0))
    speck = faint & reach & ~solid & (d >= 2) & (Cp < 0.5) & (a > inner_max + T2['speck_step'])
    P = {'falloff': faint & reach & ~solid & ~speck, 'speck': speck, 'detached': faint & ~reach,
         'fringe_vis': fr & (dL > 20) & ((a if vis_a is None else vis_a) * dL > T2['fringe_premult_dL']),
         'matte_cand': skinlike & separable & (dEh > 15),
         'matte_indistinct': skinlike & ~separable}
    if vis_a is not None:
        P = {k: v & (vis_a > EPS) for k, v in P.items()}
    return P


def measure_v2(front, back, skin, outfit, M, lm, ref, planes):
    F = front[..., 3]
    C = planes['C']
    hair_solid = (F + planes['back_vis']) >= SOLID
    plate_solid = ref['Cp'] >= 0.5
    A = attribute(C, hair_solid, plate_solid)
    head_zone = ndimage.binary_dilation(M['head'] | M['neck'], disk(14))
    near_hair = ndimage.binary_dilation(hair_solid, disk(3))
    dh = ndimage.distance_transform_edt(~hair_solid); ds = ndimage.distance_transform_edt(~plate_solid)
    zone = head_zone & near_hair & ~(ref['gap2'] | ref['gap4'])
    partial = A['interior_partial'] & (dh <= 2) & (ds <= 2) & ~(ref['Cp'] >= 0.9) & zone
    defect = ((A['slit'] | A['inlet']) & zone) | (partial & ((1 - C) >= 0.25))
    intent = (A['wide_opening'] | A['pocket_tip']) & zone
    r = {'v2_slit_px': int((A['slit'] & zone).sum()), 'v2_inlet_px': int((A['inlet'] & zone).sum()),
         'v2_partial_cover_px': int(partial.sum()), 'v2_partial_cover_visible_px': int((partial & ((1 - C) >= 0.25)).sum()),
         'v2_outline_aa_px': int((A['outline_aa'] & zone).sum()), 'v2_opening_edge_aa_px': int((A['opening_edge_aa'] & zone).sum()),
         'v2_wide_opening_px': int((A['wide_opening'] & zone).sum()), 'v2_pocket_tip_px': int((A['pocket_tip'] & zone).sum()),
         'v2_defect_px': int(defect.sum()), 'v2_intent_required_px': int(intent.sum()),
         'v2_defect_bg_energy': round(float((1 - C[defect]).sum()), 2)}
    named = np.zeros_like(defect)
    for n in REGIONS:
        reg = ndimage.binary_dilation(M[n], np.ones((5, 5), bool))
        named |= reg
        r[f'v2_defect_px_{n}'] = int((defect & reg).sum())
        r[f'v2_intent_px_{n}'] = int((intent & reg).sum())
    r['v2_defect_px_other'] = int((defect & ~named).sum())
    r['v2_intent_px_other'] = int((intent & ~named).sum())
    # edge fuzz on both layers
    layers = {'front': fuzz(front[..., :3], F, lm, ref['Cp'])}
    if back is not None:
        layers['back'] = fuzz(back[..., :3], back[..., 3], lm, ref['Cp'], vis_a=planes['back_vis'])
    p2 = {'defect': defect, 'intent': intent, 'slit': A['slit'] & zone, 'inlet': A['inlet'] & zone, 'partial': partial, 'attr': A}
    for ln, P in layers.items():
        for k, v in P.items():
            r[f'v2_{ln}_{k}_px'] = int(v.sum())
            p2[f'{ln}_{k}'] = v
    for k in ('falloff', 'speck', 'detached', 'fringe_vis', 'matte_cand'):
        p2[k] = layers['front'][k] | (layers['back'][k] if 'back' in layers else False)
    bv, binfo = back_visibility(back, front, ref, planes)
    r['v2_back_visibility'] = bv
    r.update({f'v2_{k}': v for k, v in binfo.items()})
    return r, p2


def back_visibility(back, front, ref, planes):
    """What the back plane contributes to the picture (v2-HQ-09; v1 HQ-09 is unchanged and stays in force).
      ABSENT        no back plane
      OCCLUDED      present, but it covers less than 0.5 px of background in total: invisible
      CONTACT_ONLY  it shows only partially (no pixel >= 0.5 visible) and every pixel where it shows lies in
                    the hair-to-plate contact band (within 2 px of solid front hair AND of the solid plate):
                    a seam patch under anti-aliased rims, not missing rear hair
      VISIBLE       anything else that shows (real rear hair, or a patch that shows outside the contact band)
    """
    if back is None:
        return 'ABSENT', {}
    vis = planes['back_vis']
    shown = vis > EPS
    total = float(vis.sum())
    band = ndimage.binary_dilation(front[..., 3] >= SOLID, disk(2)) & ndimage.binary_dilation(ref['Cp'] >= SOLID, disk(2))
    info = {'back_bg_covered_px': round(total, 2), 'back_shown_px': int(shown.sum()),
            'back_solid_visible_px': int((vis >= SOLID).sum()), 'back_shown_outside_contact_band_px': int((shown & ~band).sum())}
    if total < 0.5:
        return 'OCCLUDED', info
    if info['back_solid_visible_px'] == 0 and info['back_shown_outside_contact_band_px'] == 0:
        return 'CONTACT_ONLY', info
    return 'VISIBLE', info


def back_role_ledger(back_pub, back_new, front_pub, ref, seam_px=3, front_new=None, tol=1.5 / 255):
    """Expected-role / source-ledger gate for a PROPOSED back layer (complements v2-HQ-09, which only says what
    a back plane contributes). The published case fixes the role:
      rear_hair_required  the published look has a back layer. Every published back pixel must survive:
                          REAR_HAIR_LOST if new alpha < published alpha - 1/255;
                          REAR_HAIR_ALTERED if its source colour changed. A proposal may only add hair UNDER the
                          published rear hair: new_premul = pub_premul + under_premul * (1 - a_pub), so the
                          recovered under-colour must lie in [0, 1] and any premultiplied RGB change with no
                          alpha increase is a replacement.
      none                the published look has no back layer: the proposal may only add seam pixels
    For both roles, every ADDED pixel that shows (visible contribution > 0.5/255) must lie in the seam band
    (within seam_px of solid published hair, front or back, AND of the solid plate); else REMOTE_VISIBLE_ADDITION.
    The seam band and the role always come from the PUBLISHED front (front_pub, pinned by the caller); a changed
    candidate front (front_new) is used only for what covers the back layer, so it cannot widen the band.
    Verdict order: REAR_HAIR_LOST, REAR_HAIR_ALTERED, REMOTE_VISIBLE_ADDITION, PASS.
    """
    H, W = front_pub.shape[:2]
    zero = np.zeros((H, W, 4), np.float32)
    Bp = zero if back_pub is None else back_pub
    Bn = zero if back_new is None else back_new
    a_pub, a_new = Bp[..., 3], Bn[..., 3]
    fcov = (front_pub if front_new is None else front_new)[..., 3]
    above = 1 - (1 - ref['Cp']) * (1 - fcov)
    added = np.clip(a_new - a_pub, 0, 1)
    shown_added = (added > 1 / 255) & (added * (1 - above) > 0.5 / 255)
    hair = (front_pub[..., 3] >= SOLID) | (a_pub >= SOLID)      # published rear hair counts as hair
    band = ndimage.binary_dilation(hair, disk(seam_px)) & ndimage.binary_dilation(ref['Cp'] >= SOLID, disk(seam_px))
    lost = (a_pub - a_new) > 1 / 255
    pm_pub, pm_new = Bp[..., :3] * a_pub[..., None], Bn[..., :3] * a_new[..., None]
    d = pm_new - pm_pub
    keep = (a_pub > 0) & ~lost
    grew = added > 1 / 255
    under = np.where(grew[..., None], d / np.maximum(added, 1e-6)[..., None], 0)
    altered = keep & ((~grew & (np.abs(d).max(-1) > tol))
                      | (grew & ((under < -tol * 4).any(-1) | (under > 1 + tol * 4).any(-1))))
    info = {'role': 'rear_hair_required' if back_pub is not None else 'none',
            'published_back_px': int((a_pub > 0).sum()), 'lost_px': int(lost.sum()), 'altered_px': int(altered.sum()),
            'added_px': int(grew.sum()), 'added_shown_px': int(shown_added.sum()),
            'added_shown_outside_seam_band_px': int((shown_added & ~band).sum()),
            'front_changed': front_new is not None and not np.array_equal(front_new, front_pub)}
    if info['lost_px']:
        return 'REAR_HAIR_LOST', info
    if info['altered_px']:
        return 'REAR_HAIR_ALTERED', info
    if info['added_shown_outside_seam_band_px']:
        return 'REMOTE_VISIBLE_ADDITION', info
    return 'PASS', info


def region_counts(r, kind):
    keys = list(REGIONS) + ['other']
    return {n: r[f'v2_{kind}_px_{n}'] for n in keys}


def status_v2(r1, r2):
    s, why = {}, {}
    dfc = {n: v for n, v in region_counts(r2, 'defect').items() if v >= T2['boundary_px']}
    itc = {n: v for n, v in region_counts(r2, 'intent').items() if v >= T2['boundary_px']}
    if dfc:
        s['V2-BOUNDARY'] = 'FAIL'
    elif itc:
        s['V2-BOUNDARY'] = 'UNRESOLVED'
    else:
        s['V2-BOUNDARY'] = 'PASS'
    parts = [f'defect {n} {v}px' for n, v in dfc.items()] + [f'intent-required {n} {v}px' for n, v in itc.items()]
    why['V2-BOUNDARY'] = ', '.join(parts)
    e = []
    for ln in ('front', 'back'):
        if f'v2_{ln}_detached_px' not in r2:
            continue
        hz = r2[f'v2_{ln}_detached_px'] + r2[f'v2_{ln}_speck_px']
        if hz >= T2['faint_detached_px']: e.append(f"{ln} detached haze and off-edge specks {hz}px")
        if r2[f'v2_{ln}_fringe_vis_px'] >= T2['fringe_visible_px']: e.append(f"{ln} visible light fringe {r2[f'v2_{ln}_fringe_vis_px']}px")
        if r2[f'v2_{ln}_matte_cand_px'] >= T2['matte_candidate_px']: e.append(f"{ln} skin-coloured matte candidate {r2[f'v2_{ln}_matte_cand_px']}px")
    if r1['transition_ratio'] >= T2['transition_ratio']: e.append(f"wide soft edge, transition ratio {r1['transition_ratio']}")
    s['V2-HQ-10'] = 'FAIL' if e else 'PASS'
    bv = r2.get('v2_back_visibility', 'ABSENT')
    s['V2-HQ-09'] = {'ABSENT': 'NOT_APPLICABLE', 'OCCLUDED': 'FAIL', 'CONTACT_ONLY': 'PASS', 'VISIBLE': 'PASS'}[bv]
    why['V2-HQ-09'] = bv.lower()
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


def transition(v1, v2):
    if v1 == 'FAIL' and v2 == 'PASS':
        return 'HELD (v1 FAIL stays in force; v2 PASS needs visual adjudication)'
    return f'{v1}->{v2}'


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--cases', default='all')
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(); t0 = time.time()
    cases = [c for c in cases_from_manifest(ctx.m) if a.cases == 'all' or c['color'] == 'hc-brown']
    rows = []
    for c in cases:
        r1, st1, r2, st2, why2, _ = run_case(ctx, c)
        v1b = 'FAIL' if any(st1[t] == 'FAIL' for t in ('HQ-01', 'HQ-06', 'HQ-07')) else 'PASS'
        rows.append({'id': c['id'], 'v1': {'HQ-01': st1['HQ-01'], 'HQ-06': st1['HQ-06'], 'HQ-07': st1['HQ-07'], 'HQ-10': st1['HQ-10'], 'boundary_any': v1b},
                     'v2': st2, 'v2_why': why2,
                     'transition': {'boundary': transition(v1b, st2['V2-BOUNDARY']), 'HQ-10': transition(st1['HQ-10'], st2['V2-HQ-10'])},
                     'clears_v1': False, 'v2_metrics': r2,
                     'v1_metrics': {k: r1[k] for k in ('seam_px', 'opening_px', 'seam_bg_energy', 'faint_haze_px', 'fringe_light_px', 'skin_matte_px', 'transition_ratio')}})

    def cnt(f):
        return dict(sorted(Counter(f(r) for r in rows).items()))
    tot_keys = sorted({k for r in rows for k in r['v2_metrics'] if k.endswith('_px') and not any(k.endswith(f'_{n}') for n in list(REGIONS) + ['other'])})
    summ = {'cases': len(rows), 'seconds': round(time.time() - t0, 1),
            'v1_boundary_any(HQ-01|06|07)': cnt(lambda r: r['v1']['boundary_any']), 'v2_boundary': cnt(lambda r: r['v2']['V2-BOUNDARY']),
            'v1_HQ-10': cnt(lambda r: r['v1']['HQ-10']), 'v2_HQ-10': cnt(lambda r: r['v2']['V2-HQ-10']),
            'boundary_transitions': cnt(lambda r: r['transition']['boundary']), 'hq10_transitions': cnt(lambda r: r['transition']['HQ-10']),
            'v2_HQ-10_reasons': dict(Counter(' '.join(p.split(' ')[:3]) for r in rows for p in r['v2_why']['V2-HQ-10'].split('; ') if p)),
            'totals': {k: sum(r['v2_metrics'].get(k, 0) for r in rows) for k in tot_keys},
            'thresholds': T2, 'intent_reference': INTENT_REFERENCE,
            'note': 'v1 statuses are unchanged and remain in force. v2 never clears a v1 flag (clears_v1 is false for every case).'}
    write_json(out / 'V2_CASES.json', {'summary': summ, 'cases': rows})
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
