#!/usr/bin/env python3
"""C-01 investigation r2: per-case cause of every C-01 regression, against a pinned browser reference.

Reference rendering: composites produced by the lossless D-02 candidate (NoteQuest #204, e062241) in
Chromium, as written by hq_browser.cjs (<ref>/desktop/<id>.factory.png). They are what a player would
see with the lossless runtime. Offline planes (original layers) are used to attribute each pixel.

For every 36 medium-brown case this reports, for C-01 as proposed (radius 2):
  opening regression: each newly counted opening pixel's counting cause (from hq_c01_diagnose) and what
    the pixel IS in the reference render, by hq_v2.attribute: edge anti-aliasing or a pocket tip
    (measurement artifact), open exterior background, an intent-required wide opening or pocket tip
    (geometry cannot say whether it is drawn), or an artwork gap (slit, inlet, partial cover). reference_nature_of_new_px keeps the coarser first-pass split.
  registration: whether shifting the hair layers by up to 3 px (on the original layers) removes the
    interior gaps near the regression without pushing hair onto the protected eye/brow cores; a shift
    that removes >= 60 % of them with no extra eye/brow cover marks the case "registration suspect".
  alpha contamination: semi-transparent front-hair pixels (0.05 < a < 0.95) within 2 px of the new
    opening pixels whose straight colour is closer to the skin reference, or to white/black, than to
    the adjacent solid hair (CIE76 dE > 15 from that hair).
  silhouette pixels: each pixel C-01 turns from < 0.02 to >= 0.5 alpha: outside the reference outline
    (growth caused by the correction) / inside a pre-existing interior gap / other.
  background energy: sum of (1 - alpha) over a FIXED pixel set (baseline seam | C-01 seam | both
    openings), before and after, so masks that move with the candidate cannot change the total.
Each case gets causes from: measurement_artifact, artwork_gap, intent_required, registration_suspect(whole-
layer shift), alpha_contamination_candidate, with the evidence values. Limits: the registration test is a
whole-layer translation only (local contour mismatch, rotation, scale, pose warp and front/back placement are
not tested), and colour proximity makes a contamination CANDIDATE, not proof. Crops: fixed coordinates, reference vs C-01, on white,
black, magenta and checker, 8x, plus the front layer alone and a class overlay.

    python3 -I tools/hair-qa/hq_c01_cases.py --ref <hq_browser out dir> --out <dir>
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.color import rgb2lab

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, cases_from_manifest, load_rgba, over, write_json, to_img, flatten, BACKGROUNDS
from hq_masks import plate_masks, disk
from hq_measure import measure_case, plate_reference, gaps
from hq_proposal_underlap import underlap, LAND
from hq_c01_diagnose import opening_parts, region_of
from hq_evidence import zoom, label
from hq_v2 import attribute as attribute_v2


def classes(C):
    solid = C >= 0.5
    enclosed = gaps(solid, 4)
    open_bg = (C < 0.1) & ~enclosed
    rim = ndimage.binary_dilation(open_bg, np.ones((3, 3), bool))
    out = {'outline_aa': rim & ~enclosed,
           'interior_gap': enclosed & (C < 0.5),
           'interior_partial': ~rim & (C >= 0.5) & (C < 0.9)}
    out['interior_partial'] &= ~out['interior_gap']
    out['interior_solid'] = ~rim & (C >= 0.9) & ~out['interior_gap']
    out['open_background'] = ~(out['outline_aa'] | out['interior_gap'] | out['interior_partial'] | out['interior_solid'])
    return out


def attribute(C, hair_solid, plate_solid):
    """hq_v2.attribute, under the names this report uses for causes."""
    A = attribute_v2(C, hair_solid, plate_solid)
    return {'measurement_artifact_outline_aa': A['outline_aa'], 'intent_required_opening_edge_aa': A['opening_edge_aa'],
            'intent_required_pocket_tip': A['pocket_tip'], 'artwork_gap_inlet': A['inlet'],
            'intent_required_wide_opening': A['wide_opening'], 'artwork_gap_slit': A['slit'],
            'artwork_partial_cover': A['interior_partial'] & (C < 0.9),
            'solid': (C >= 0.9) & ~A['outline_aa'] & ~A['opening_edge_aa'], 'exterior': A['exterior']}


def composite(layers):
    c = layers[0]
    for x in layers[1:]:
        c = over(c, x)
    return c


def shift(a, dx, dy):
    out = np.zeros_like(a)
    H, W = a.shape[:2]
    ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
    xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
    out[yd, xd] = a[ys, xs]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--ref', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    out = Path(a.out); (out / 'crops').mkdir(parents=True, exist_ok=True); (out / 'masks').mkdir(exist_ok=True)
    m, _ = load_manifest()
    cache, rows = {}, []
    for c in [c for c in cases_from_manifest(m) if c['color'] == 'hc-brown']:
        k = (c['pose'], c['body'])
        if k not in cache:
            b = m['poses'][k[0]]['bodies'][k[1]]
            M, lm = plate_masks(b['skin']['skin-2'], b['outfit']['of-cream'], LAND['ears'][f'{k[0]}/{k[1]}'])
            sk, _ = load_rgba(b['skin']['skin-2']); of, _ = load_rgba(b['outfit']['of-cream'])
            cache[k] = (M, lm, sk, of, plate_reference(sk, of))
        M, lm, sk, of, ref = cache[k]
        F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
        R = np.asarray(Image.open(Path(a.ref) / 'desktop' / (c['id'].replace('/', '__') + '.factory.png')).convert('RGBA')).astype(np.float32) / 255
        r0, _, p0 = measure_case(F, B, sk, of, M, lm, ref)
        U = underlap(F, B, sk, of, 2)
        B2 = U if B is None else over(U, B)
        r1, _, p1 = measure_case(F, B2, sk, of, M, lm, ref)
        x0 = opening_parts(F, B, sk, of, M, ref, p0, r0); x1 = opening_parts(F, B2, sk, of, M, ref, p1, r1)
        new = x1['opening'] & ~x0['opening']
        cause = {'unmasked': new & x0['leak'], 'near_hair': new & ~x0['leak'] & x0['gap'] & ~x0['near_hair'],
                 'enclosed': new & ~x0['leak'] & ~x0['gap']}
        CR = R[..., 3]
        cl = classes(CR)
        nature = {n: int((new & v).sum()) for n, v in cl.items()}
        assert sum(nature.values()) == int(new.sum())
        # Attribution on the reference render. Low = alpha < 0.5. A low component touching the image border is
        # the exterior; an interior low component whose inscribed radius is > 2 px is negative space the
        # drawing intends (under the jaw beside a braid, inside the ear bowl); a thinner one is a slit, an
        # artwork gap. Pixels at alpha >= 0.5 within 1 px of the exterior or of intended negative space are
        # that edge's anti-aliasing; other interior pixels below 0.9 are partial cover.
        attr = attribute(CR, (F[..., 3] >= 0.5) | ((B[..., 3] if B is not None else 0) >= 0.5), ref['Cp'] >= 0.5)
        per_px = {k: int((new & v).sum()) for k, v in attr.items()}
        np.savez_compressed(out / 'masks' / (c['id'].replace('/', '__') + '.npz'), new=new, grew=(p1['C'] >= 0.5) & (p0['C'] < 0.02), **attr)
        assert sum(per_px.values()) == int(new.sum())
        # --- registration: shift hair layers on the original layers ---
        zone = ndimage.binary_dilation(new, disk(6)) if new.any() else np.zeros_like(new)
        base_gaps = int((classes(p0['C'])['interior_gap'] & zone).sum())
        head = ndimage.binary_dilation(M['head'] | M['neck'], disk(14))
        all0 = int((classes(p0['C'])['interior_gap'] & head).sum())
        prot0 = float((F[..., 3] * (M['eye_core'] | M['brow_core'])).sum())
        best = (0, 0, base_gaps)
        if base_gaps:
            for dx in range(-3, 4):
                for dy in range(-3, 4):
                    if dx == dy == 0:
                        continue
                    Fs = shift(F, dx, dy); Bs = shift(B, dx, dy) if B is not None else None
                    Cs = composite(([Bs] if Bs is not None else []) + [sk, of, Fs])[..., 3]
                    cg = classes(Cs)['interior_gap']
                    g = int((cg & zone).sum())
                    if int((cg & head).sum()) > all0:
                        continue
                    prot = float((Fs[..., 3] * (M['eye_core'] | M['brow_core'])).sum())
                    if g < best[2] and prot <= prot0 + 1:
                        best = (dx, dy, g)
        reg_suspect = base_gaps >= 3 and best[2] <= 0.4 * base_gaps
        # --- alpha contamination near the new openings ---
        near = ndimage.binary_dilation(new, disk(2)) if new.any() else np.zeros_like(new)
        semi = near & (F[..., 3] > 0.05) & (F[..., 3] < 0.95)
        solid = F[..., 3] >= 0.95
        w = ndimage.uniform_filter(solid.astype(np.float32), 9)
        lab = rgb2lab(F[..., :3])
        hair_lab = np.stack([ndimage.uniform_filter(np.where(solid, lab[..., i], 0).astype(np.float32), 9) for i in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
        skin_lab = np.array(lm['skin_ref_lab'], np.float32)
        d_hair = np.linalg.norm(lab - hair_lab, axis=-1)
        d_skin = np.linalg.norm(lab - skin_lab, axis=-1)
        d_white = np.linalg.norm(lab - np.array([100, 0, 0]), axis=-1); d_black = np.linalg.norm(lab, axis=-1)
        contam = semi & (w > 0.05) & (d_hair > 15) & ((d_skin < d_hair) | (d_white < d_hair) | (d_black < d_hair))
        contam_frac = round(float(contam.sum()) / max(int(semi.sum()), 1), 3)
        # --- silhouette pixels ---
        grew = (p1['C'] >= 0.5) & (p0['C'] < 0.02)
        refcl = classes(CR)
        outline = gaps(CR >= 0.5, 3) | (CR >= 0.5)
        sil = {'outside_outline': int((grew & ~outline).sum()), 'in_interior_gap': int((grew & outline & refcl['interior_gap']).sum())}
        sil['other_inside_outline'] = int(grew.sum()) - sil['outside_outline'] - sil['in_interior_gap']
        # --- background energy over a fixed pixel set ---
        fixed = p0['seam'] | p1['seam'] | x0['opening'] | x1['opening']
        e0 = float((1 - p0['C'][fixed]).sum()); e1 = float((1 - p1['C'][fixed]).sum())
        # --- primary cause ---
        causes = []
        if int(new.sum()):
            causes.append('measurement_artifact')
        if per_px['artwork_gap_slit'] + per_px['artwork_gap_inlet'] + per_px['artwork_partial_cover'] >= 3:
            causes.append('artwork_gap')
        if per_px['intent_required_wide_opening'] + per_px['intent_required_pocket_tip'] + per_px['intent_required_opening_edge_aa']:
            causes.append('intent_required')
        if reg_suspect:
            causes.append('registration_suspect(whole-layer shift)')
        if contam.sum() >= 3 and contam_frac >= 0.25:
            causes.append('alpha_contamination_candidate')
        row = {'id': c['id'], 'opening_px_before': r0['opening_px'], 'opening_px_after': r1['opening_px'],
               'opening_regression': r1['opening_px'] > r0['opening_px'],
               'new_opening_px': int(new.sum()), 'counting_cause': {kk: int(v.sum()) for kk, v in cause.items()},
               'reference_nature_of_new_px': nature, 'new_px_attribution': per_px, 'new_opening_by_region': region_of(M, new),
               'alpha_before_equals_after_on_new_px': bool(np.allclose(p0['C'][new], p1['C'][new])),
               'registration': {'interior_gap_px_near': base_gaps, 'best_shift': [best[0], best[1]], 'gap_px_after_best_shift': best[2], 'head_gap_px_baseline': all0, 'suspect': bool(reg_suspect)},
               'alpha_contamination': {'semi_px_near': int(semi.sum()), 'contaminated_px': int(contam.sum()), 'fraction': contam_frac},
               'silhouette': {'added_px': int(grew.sum()), **sil},
               'bg_energy_fixed_set': {'before': round(e0, 2), 'after': round(e1, 2)},
               'seam_bg_energy_v1': {'before': r0['seam_bg_energy'], 'after': r1['seam_bg_energy']},
               'causes': causes}
        rows.append(row)
        # --- crops at fixed coordinates ---
        focus = new if new.any() else grew
        if focus.any():
            lab2, n = ndimage.label(ndimage.binary_dilation(focus, disk(3)))
            sizes = ndimage.sum(focus, lab2, range(1, n + 1))
            sl = ndimage.find_objects(lab2)[int(np.argmax(sizes))]
            cy, cx = (sl[0].start + sl[0].stop) // 2, (sl[1].start + sl[1].stop) // 2
            box = [max(cx - 16, 0), max(cy - 16, 0), min(cx + 16, 512), min(cy + 16, 512)]
            tiles = []
            for bg in ('white', 'black', 'magenta', 'checker'):
                tiles.append(label(zoom(to_img(flatten(R, BACKGROUNDS[bg])), box, 8), f'reference {bg}'))
                tiles.append(label(zoom(to_img(flatten(p1['comp'], BACKGROUNDS[bg])), box, 8), f'C-01 {bg}'))
            tiles.append(label(zoom(to_img(flatten(F, BACKGROUNDS['checker'])), box, 8), 'front layer only'))
            ov = flatten(R, BACKGROUNDS['magenta']).copy()
            for nm, col in (('measurement_artifact_outline_aa', (0, 1, 1)), ('artwork_gap_slit', (1, 0, 0)), ('artwork_partial_cover', (1, 1, 0)), ('artwork_gap_inlet', (1, 0, 0)), ('intent_required_pocket_tip', (1, 1, 1)), ('intent_required_wide_opening', (0, 0, 1)), ('intent_required_opening_edge_aa', (0.5, 0.5, 1))):
                ov[new & attr[nm]] = col
            ov[contam] = (0, 1, 0); ov[grew & ~outline] = (1, 0.5, 0)
            tiles.append(label(zoom(to_img(ov), box, 8), 'cyan outline AA, red slit/inlet, yellow partial, white/blue intent-required, green contam cand., orange growth'))
            W = tiles[0].width; H = tiles[0].height
            im = Image.new('RGB', (W * 2, H * 5), 'white')
            for i, t in enumerate(tiles):
                im.paste(t, ((i % 2) * W, (i // 2) * H))
            im.save(out / 'crops' / f"{c['id'].replace('/', '__')}.png")
            row['crop_box'] = box
    regr = [r for r in rows if r['opening_regression']]
    summ = {'cases': len(rows), 'opening_regressions': len(regr),
            'cases_by_cause': {k: sum(k in r['causes'] for r in regr) for k in ('measurement_artifact', 'artwork_gap', 'intent_required', 'registration_suspect(whole-layer shift)', 'alpha_contamination_candidate')},
            'new_px_attribution': {k: sum(r['new_px_attribution'][k] for r in rows) for k in ('measurement_artifact_outline_aa', 'intent_required_opening_edge_aa', 'intent_required_pocket_tip', 'artwork_gap_inlet', 'intent_required_wide_opening', 'artwork_gap_slit', 'artwork_partial_cover', 'solid', 'exterior')},
            'new_px_nature': {k: sum(r['reference_nature_of_new_px'][k] for r in rows) for k in ('outline_aa', 'interior_gap', 'interior_partial', 'interior_solid', 'open_background')},
            'alpha_same_on_new_px_all_cases': all(r['alpha_before_equals_after_on_new_px'] for r in rows),
            'silhouette': {k: sum(r['silhouette'][k] for r in rows) for k in ('added_px', 'outside_outline', 'in_interior_gap', 'other_inside_outline')},
            'bg_energy_fixed_set_worse_cases': [r['id'] for r in rows if r['bg_energy_fixed_set']['after'] > r['bg_energy_fixed_set']['before'] + 1e-6],
            'bg_energy_v1_worse_cases': [r['id'] for r in rows if r['seam_bg_energy_v1']['after'] > r['seam_bg_energy_v1']['before']]}
    write_json(out / 'C01_CASES_r2.json', {'reference': 'lossless D-02 candidate e062241, Chromium desktop', 'summary': summ, 'cases': rows})
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
