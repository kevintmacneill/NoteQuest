"""Per-case measurements for the hair boundary QA suite.

All inputs are straight-alpha float arrays (H, W, 4) in 0..1. Regions come from hq_masks
(plate-only). Nothing here decides acceptance: it returns raw values, coordinates and
triage flags; visual review decides.
"""
import numpy as np
from scipy import ndimage
from skimage.color import rgb2lab

from hq_common import over
from hq_masks import disk

EPS = 0.02          # alpha below this is treated as empty (8-bit 5/255)
SOLID = 0.5


def _bbox(mask):
    if not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def _comps(mask, conn=2):
    st = ndimage.generate_binary_structure(2, conn)
    lab, n = ndimage.label(mask, st)
    if not n:
        return lab, []
    sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1))
    return lab, sizes


def gaps(alpha_ok, radius):
    """Background openings no wider than ~2*radius px: closing(U) minus U."""
    pad = radius + 2
    U = np.pad(alpha_ok, pad)
    closed = ndimage.binary_closing(U, disk(radius))
    return (closed & ~U)[pad:-pad, pad:-pad]


def plate_reference(skin, outfit):
    plate = over(skin, outfit)
    Cp = plate[..., 3]
    return {'plate': plate, 'Cp': Cp,
            'gap2': gaps(Cp >= 0.9, 2), 'gap4': gaps(Cp >= 0.9, 4)}


def hairline_profile(F, x0, x1, y_top, y_bot):
    """Lowest row with front alpha >= 0.5 in [y_top, y_bot] per column; -1 where none."""
    out = np.full(x1 - x0, -1, int)
    sub = F[y_top:y_bot, x0:x1] >= SOLID
    for i in range(x1 - x0):
        ys = np.nonzero(sub[:, i])[0]
        if len(ys):
            out[i] = y_top + int(ys.max())
    return out


def longest_straight(xs, ys, tol=0.5, max_slope=0.25, min_len=6):
    """Longest run of consecutive columns lying on one straight line (|residual| <= tol px,
    |slope| <= max_slope). A painted hairline undulates; a ruler cut does not."""
    best, n = (0, None), len(xs)
    for i in range(n):
        j, ok = i + min_len, None
        while j <= n and (np.diff(xs[i:j]) == 1).all():
            p = np.polyfit(xs[i:j], ys[i:j], 1)
            if abs(p[0]) > max_slope or np.abs(np.polyval(p, xs[i:j]) - ys[i:j]).max() > tol:
                break
            ok, j = j, j + 1
        if ok and ok - i > best[0]:
            best = (ok - i, [int(xs[i]), int(ys[i]), int(xs[ok - 1]), int(ys[ok - 1])])
    return best


def measure_case(front, back, skin, outfit, M, lm, ref):
    """Return (metrics dict, anomaly boxes list[(kind, box)], planes dict for evidence)."""
    F = front[..., 3]
    Bk = back[..., 3] if back is not None else np.zeros_like(F)
    S, O = skin[..., 3], outfit[..., 3]
    layers = ([back] if back is not None else []) + [skin, outfit, front]
    comp = layers[0]
    for L in layers[1:]:
        comp = over(comp, L)
    C = comp[..., 3]
    back_vis = Bk * (1 - S) * (1 - O) * (1 - F)
    hairvis = F + back_vis
    hair_ok = hairvis >= SOLID
    r, boxes = {}, []

    def reg(name):
        return M[name]

    # ---------------- HQ-01 / HQ-03 / HQ-06: openings (light leaks) ----------------
    near_hair = ndimage.binary_dilation(hair_ok, disk(3))
    new2 = gaps(C >= 0.9, 2) & ~ref['gap2'] & near_hair
    new4 = gaps(C >= 0.9, 4) & ~ref['gap4'] & near_hair
    # translucent interior: composite < 0.9 where the plate itself is opaque would be impossible
    # (plate opaque => composite opaque), so see-through leaks are only where the plate is open.
    leak = new2 | new4
    # partial-alpha leak: composite under 0.9 inside the closed silhouette where the plate is open
    head_zone = ndimage.binary_dilation(M['head'] | M['neck'], disk(14))
    leak &= head_zone
    for name in ('ear_ring_l', 'ear_ring_r', 'temple_l', 'temple_r', 'nape', 'collar'):
        zone = ndimage.binary_dilation(reg(name), disk(2))
        z = leak & zone
        r[f'leak_px_{name}'] = int(z.sum())
        r[f'leak_minC_{name}'] = round(float(C[z].min()), 3) if z.any() else None
        if z.sum() >= 3:
            boxes.append((f'leak:{name}', _bbox(z)))
    r['leak_px_total'] = int(leak.sum())
    lab, sizes = _comps(leak)
    r['leak_components'] = int(len(sizes))
    r['leak_largest'] = int(max(sizes)) if len(sizes) else 0
    if r['leak_px_total'] and not any(b[0].startswith('leak:') for b in boxes):
        for i, s in enumerate(sizes, 1):
            if s >= 3:
                boxes.append(('leak:other', _bbox(lab == i)))

    # contact seam: see-through pixels squeezed between visible hair and the opaque plate.
    # Two anti-aliased edges that only abut (no underlap) composite to C < 1 there.
    skin_op = (S >= 0.5) | (O >= 0.5)
    dh = ndimage.distance_transform_edt(~hair_ok)
    ds = ndimage.distance_transform_edt(~skin_op)
    seam = (C < 0.9) & (dh <= 2) & (ds <= 2) & ~(ref['Cp'] >= 0.9) & head_zone
    r['seam_px'] = int(seam.sum())
    r['seam_bg_energy'] = round(float((1 - C[seam]).sum()), 2)
    r['seam_minC'] = round(float(C[seam].min()), 3) if seam.any() else None
    for name in ('ear_ring_l', 'ear_ring_r', 'temple_l', 'temple_r', 'nape', 'side_l', 'side_r'):
        z = seam & ndimage.binary_dilation(reg(name), disk(2))
        r[f'seam_px_{name}'] = int(z.sum())
    if seam.sum() >= 4:
        boxes.append(('seam', _bbox(seam)))
    opening = leak & ~ndimage.binary_dilation(seam, disk(1))
    r['opening_px'] = int(opening.sum())

    # ---------------- region coverage ----------------
    for name in ('crown', 'forehead_c', 'forehead_l', 'forehead_r', 'temple_l', 'temple_r', 'ear_l', 'ear_r',
                 'brow', 'eye', 'side_l', 'side_r', 'neck', 'shoulder'):
        m = reg(name)
        n = int(m.sum())
        r[f'cov_{name}'] = round(float(hairvis[m].mean()), 4) if n else None
        r[f'solid_{name}'] = int((F[m] >= SOLID).sum()) if n else None
        r[f'haze_{name}'] = int(((F[m] > EPS) & (F[m] < SOLID)).sum()) if n else None

    # ---------------- HQ-02 forehead hairline ----------------
    bx0 = min(b[0] for b in lm['brows']); bx1 = max(b[2] for b in lm['brows']) + 1
    prof = hairline_profile(F, bx0, bx1, lm['top'], lm['eye_top'])
    browtop = np.full(bx1 - bx0, -1, int)
    for i, x in enumerate(range(bx0, bx1)):
        ys = np.nonzero(M['brow'][:, x])[0]
        if len(ys):
            browtop[i] = ys.min()
    both = (prof >= 0) & (browtop >= 0)
    clr = browtop[both] - prof[both]
    r['brow_clearance_min'] = int(clr.min()) if len(clr) else None   # <0: hair edge below brow top
    r['brow_clearance_median'] = float(np.median(clr)) if len(clr) else None
    xs = np.arange(bx0, bx1)[prof >= 0]
    ys = prof[prof >= 0]
    L, seg = longest_straight(xs, ys) if len(xs) >= 6 else (0, None)
    r['hairline_straight_run'] = int(L)
    r['hairline_straight_seg'] = seg
    if L >= 18 and seg:
        boxes.append(('straight-hairline', [seg[0] - 3, min(seg[1], seg[3]) - 3, seg[2] + 4, max(seg[1], seg[3]) + 4]))
    # soft band below hairline: rows with partial alpha directly below the solid hairline
    widths = []
    for i, x in enumerate(range(bx0, bx1)):
        y = prof[i]
        if y < 0:
            continue
        w = 0
        while y + 1 + w < F.shape[0] and EPS < F[y + 1 + w, x] < 0.95 and w < 12:
            w += 1
        widths.append(w)
    r['hairline_soft_band_median'] = float(np.median(widths)) if widths else None
    r['hairline_soft_band_p90'] = float(np.percentile(widths, 90)) if widths else None
    r['hairline_profile'] = {'x0': int(bx0), 'y': [int(v) for v in prof]}

    # ---------------- HQ-04 brows/eyes ----------------
    for name in ('brow_core', 'eye_core'):
        m = reg(name)
        r[f'{name}_occluded_solid'] = int((F[m] >= SOLID).sum())
        r[f'{name}_occluded_haze'] = int(((F[m] > EPS) & (F[m] < SOLID)).sum())
        hit = m & (F > EPS)
        if hit.sum() >= 3:
            boxes.append((f'over-{name}', _bbox(hit)))
    for name in ('brow', 'eye'):
        m = reg(name)
        r[f'{name}_occluded_solid'] = int((F[m] >= SOLID).sum())
        r[f'{name}_occluded_haze'] = int(((F[m] > EPS) & (F[m] < SOLID)).sum())
        r[f'{name}_occluded_max_alpha'] = round(float(F[m].max()), 3)

    # ---------------- HQ-05 / HQ-16: islands, specks, haze ----------------
    lab, sizes = _comps(F > EPS)
    main = [i + 1 for i, s in enumerate(sizes) if s >= 200]
    isl = (lab > 0) & ~np.isin(lab, main)
    r['front_components'] = int(len(sizes))
    r['island_count'] = int(sum(1 for s in sizes if s < 200))
    r['island_px'] = int(isl.sum())
    r['island_max_alpha'] = round(float(F[isl].max()), 3) if isl.any() else 0.0
    if isl.any():
        ilab, isz = _comps(isl)
        for i, s in enumerate(isz, 1):
            if (F[ilab == i]).max() >= 0.1:
                boxes.append(('island', _bbox(ilab == i)))
    # faint haze: front pixels 0.02<F<0.25 not within 2 px of a solid pixel
    solid = F >= SOLID
    far = ~ndimage.binary_dilation(solid, disk(2))
    faint = (F > EPS) & (F < 0.25) & far
    r['faint_haze_px'] = int(faint.sum())
    if faint.sum() >= 6:
        boxes.append(('faint-haze', _bbox(faint)))

    # ---------------- HQ-10 edge quality ----------------
    edge = solid & ndimage.binary_dilation(~solid, np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool))
    partial = (F > EPS) & (F < 0.98)
    P = int(edge.sum())
    r['front_perimeter_px'] = P
    r['front_partial_px'] = int(partial.sum())
    r['transition_ratio'] = round(float(partial.sum()) / max(P, 1), 3)
    labF = rgb2lab(np.clip(front[..., :3], 0, 1))
    opaque = F >= 0.98
    w = ndimage.uniform_filter(opaque.astype(np.float32), 5)
    Lo = ndimage.uniform_filter(np.where(opaque, labF[..., 0], 0).astype(np.float32), 5)
    near_op = w > 0.04
    fr = (F > 0.1) & (F < 0.9) & near_op
    dL = labF[..., 0] - np.where(near_op, Lo / np.maximum(w, 1e-6), 0)
    r['fringe_px'] = int(fr.sum())
    r['fringe_dL_p95'] = round(float(np.percentile(dL[fr], 95)), 2) if fr.any() else None
    r['fringe_dL_p05'] = round(float(np.percentile(dL[fr], 5)), 2) if fr.any() else None
    light = fr & (dL > 20)
    r['fringe_light_px'] = int(light.sum())
    # skin-coloured matte inside the hair layer: front pixels whose colour is near the plate skin
    skin_lab = np.array(lm['skin_ref_lab'])
    dEs = np.sqrt(((labF - skin_lab) ** 2).sum(-1))
    matte = (F > 0.2) & (F < 0.95) & (dEs < 10)
    r['skin_matte_px'] = int(matte.sum())
    if matte.sum() >= 6:
        boxes.append(('skin-matte', _bbox(matte)))
    holes = ndimage.binary_fill_holes(solid) & ~solid
    r['front_hole_px'] = int(holes.sum())
    r['front_hole_seethrough_px'] = int((holes & (C < 0.9)).sum())

    # ---------------- HQ-08 crown ----------------
    r['crown_bare_px'] = int((M['crown'] & ~hair_ok).sum())
    if r['crown_bare_px'] >= 10:
        boxes.append(('crown-bare', _bbox(M['crown'] & ~hair_ok)))

    # ---------------- HQ-09 back plane ----------------
    r['back_present'] = back is not None
    if back is not None:
        bv = back_vis >= SOLID
        r['back_visible_px'] = int(bv.sum())
        r['back_total_px'] = int((Bk >= SOLID).sum())
        blab, bsz = _comps(bv)
        touching = 0
        fr_ok = ndimage.binary_dilation((F >= SOLID) | (S >= SOLID) | (O >= SOLID), disk(1))
        detached = 0
        for i, s in enumerate(bsz, 1):
            if not (fr_ok & (blab == i)).any():
                detached += int(s)
                boxes.append(('back-detached', _bbox(blab == i)))
        r['back_detached_px'] = detached

    # ---------------- HQ-14 registration ----------------
    cx, cy, R = lm['cranium']
    hb = _bbox(F >= SOLID)
    r['front_bbox'] = hb
    if hb:
        r['hair_top_minus_head_top'] = int(lm['top'] - hb[1])
        ys_, xs_ = np.nonzero(F >= SOLID)
        r['front_centroid_dx_R'] = round(float((xs_.mean() - cx) / R), 3)
    # temple hairline heights (signed L-R) at x = cx -/+ 0.8R
    tl = hairline_profile(F, int(cx - 0.8 * R), int(cx - 0.8 * R) + 1, lm['top'], lm['neck_top'])[0]
    tr = hairline_profile(F, int(cx + 0.8 * R), int(cx + 0.8 * R) + 1, lm['top'], lm['neck_top'])[0]
    r['temple_hairline_y_l'] = int(tl)
    r['temple_hairline_y_r'] = int(tr)
    r['temple_hairline_dy_lr'] = int(tl - tr) if tl >= 0 and tr >= 0 else None

    planes = {'seam': seam, 'F': F, 'back_vis': back_vis, 'C': C, 'comp': comp, 'leak': leak, 'faint': faint,
              'islands': isl, 'matte': matte}
    return r, boxes, planes
