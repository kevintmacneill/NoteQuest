#!/usr/bin/env python3
"""D-03 walk correction PROTOTYPES r2: per-case, per-site local back-layer hair patches (private, reversible).

Successor to hq_proto_d03.py (r1, kept unchanged so r1 stays reproducible). Repair sites are written per
case in proto_d03_sites_r2.json after visual inspection; masks are derived per site from that case's own
art, never copied between looks.

The published front (and back, if any) layers are never changed. The patch goes UNDER the case's back
layer (or becomes its back layer when it has none), so it shows only where the front hair, the existing
back hair and the plates all let background through: the ear/jaw anti-aliased rims stay on top.

Per-site mask (all must hold): composite alpha < 0.98, plate alpha < 0.98, within 3 px of solid hair and
of the solid plate, inside the figure's 3 px closing, NOT within 1 px of the exterior (so a patch never
becomes the outline and cannot add a hard new contour), NOT a v2 intent-required pixel, inside the site
box; then 'gap' keeps the low-cover pixels geodesically connected to the site's v2 defect pixels and
'contact' keeps the band within 2 px of both solid hair and the solid (skin) plate.

Writes only to --out (and, with --site, to the manifest + one layer file of an explicit private site
copy). Intent is UNRESOLVED for every fill: it is proposed new art for review.

    python3 -I tools/hair-qa/hq_proto_d03_r2.py --case <id> --out <dir> [--base-patch r1.png] [--site <copy>]
"""
import argparse, hashlib, json, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import ROOT, MANIFEST, cases_from_manifest, load_rgba, composite, flatten, to_img, BACKGROUNDS, write_json
from hq_masks import disk
from hq_measure import measure_case, gaps, EPS
from hq_v2 import Ctx, run_case, REGIONS
from hq_evidence import zoom, label

HERE = Path(__file__).resolve().parent
SITES = json.loads((HERE / 'proto_d03_sites_r2.json').read_text())
BGS = ('white', 'black', 'magenta', 'checker')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def boxmask(shape, b):
    m = np.zeros(shape, bool); m[b[1]:b[3], b[0]:b[2]] = True
    return m


def bbox(mask, pad=0):
    ys, xs = np.nonzero(mask)
    return [int(xs.min()) - pad, int(ys.min()) - pad, int(xs.max()) + 1 + pad, int(ys.max()) + 1 + pad]


def exterior(C):
    low = C < 0.5
    lab, _ = ndimage.label(low)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    return np.isin(lab, list(edge))


def site_masks(case, F, Bvis, sk, ref, C, p2):
    hair_solid = (F[..., 3] + Bvis) >= 0.5
    plate_solid = ref['Cp'] >= 0.5
    skin_solid = sk[..., 3] >= 0.5
    inside = gaps(C >= 0.5, 3) | (C >= 0.5)
    # background that stays visible after the patch: the exterior (and its closing) plus every
    # intent-required pixel, which is never filled; no patch pixel may touch it
    near_ext = ndimage.binary_dilation(~inside, np.ones((3, 3), bool))
    base = ((C < 0.98) & (ref['Cp'] < 0.98) & inside & ~near_ext & ~p2['intent']
            & ndimage.binary_dilation(hair_solid, disk(3)) & ndimage.binary_dilation(plate_solid, disk(3)))
    out = []
    for s in SITES['cases'][case]['sites']:
        bm = boxmask(C.shape, s['box'])
        cand = base & bm
        if s['kind'] == 'gap':
            seed = p2['defect'] & cand
            lab, _ = ndimage.label(cand, np.ones((3, 3), bool))
            R = np.isin(lab, np.unique(lab[seed])[np.unique(lab[seed]) > 0])
        elif s['kind'] == 'close':
            # contour proposal: grey-level closing of the composite alpha inside the box (radius r), drawn
            # BEHIND the plates as hair. Patch alpha pa = (Cg - C) / (1 - C) makes the composite equal the
            # closed alpha exactly, so the new contour keeps an anti-aliased edge. May fill intent pixels and
            # may move the outline: it is explicit new contour art for picture-first review.
            Cg = ndimage.grey_closing(C, footprint=disk(s.get('radius', 2)))
            A = np.clip((Cg - C) / np.maximum(1 - C, 1e-6), 0, 1) * bm
            if s.get('binarize'):
                # solid fill; the outline keeps the existing art's own anti-aliased rims
                A = (A >= 0.5).astype(np.float32)
            A = np.where(A >= 0.1, A, 0)          # no near-invisible crumbs
            R = A > 0
            s['_alpha'] = A
        elif s['kind'] == 'enclosed':
            # every qualifying pixel in the box (used for plate cut-outs larger than the hair piece)
            R = cand
        else:
            pl = skin_solid if s.get('plate') == 'skin' else plate_solid
            R = cand & ndimage.binary_dilation(hair_solid, disk(2)) & ndimage.binary_dilation(pl, disk(2))
        out.append((s, R))
    return out


def patch_colour(F, B, R, shade):
    core = ndimage.binary_erosion(F[..., 3] >= 0.98, disk(1))
    src = F[..., :3]
    if B is not None:
        bcore = ndimage.binary_erosion(B[..., 3] >= 0.98, disk(1)) & ~core
        src = np.where(bcore[..., None], B[..., :3], src); core = core | bcore
    _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
    rgb = src[iy, ix] * shade
    w = ndimage.uniform_filter(R.astype(np.float32), 3)
    sm = np.stack([ndimage.uniform_filter(np.where(R, rgb[..., i], 0), 3) for i in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
    P = np.zeros(F.shape, np.float32)
    P[..., :3][R] = np.clip(sm[R], 0, 1); P[..., 3][R] = 1.0
    return P


def nearest_colour(F, sk, of, R, shade):
    """Fill colour from the nearest opaque neighbour, hair (x shade) or plate (unshaded): the seam closes
    toward both sides, so neither the hair piece nor the plate grows as a whole."""
    hair = ndimage.binary_erosion(F[..., 3] >= 0.98, disk(1))
    plates = composite([sk, of])
    pc = ndimage.binary_erosion(plates[..., 3] >= 0.98, disk(1)) & ~hair
    src = np.where(hair[..., None], F[..., :3] * shade, plates[..., :3])
    _, (iy, ix) = ndimage.distance_transform_edt(~(hair | pc), return_indices=True)
    P = np.zeros(F.shape, np.float32)
    P[..., :3][R] = src[iy, ix][R]; P[..., 3][R] = 1.0
    return P


def q8(x):
    return (np.round(np.clip(x, 0, 1) * 255) / 255).astype(np.float32)


def anatomy_boxes(M, lm, F, ref, side):
    """Square crops centred on VISIBLE skin-to-hair junctions (skin showing within 2 px of solid hair), from the
    frozen plate masks; regions with no visible junction fall back to the region centre and say so."""
    hair = F[..., 3] >= 0.5
    skin_vis = (ref['Cp'] >= 0.5) & (F[..., 3] < 0.5)
    junction = skin_vis & ndimage.binary_dilation(hair, disk(2))
    H = M['head']
    contour = H & ~ndimage.binary_erosion(H, np.ones((3, 3), bool))

    def sq(cx, cy, half=24):
        return [int(cx) - half, int(cy) - half, int(cx) + half, int(cy) + half]

    def around(region, grow=10, half=24):
        m = junction & ndimage.binary_dilation(region, disk(grow))
        pts = np.argwhere(m) if m.any() else np.argwhere(region)
        cy, cx = np.median(pts, 0)
        return sq(cx, cy, half), ('visible junction' if m.any() else 'no visible junction: region centre')

    B = {'hairline (forehead)': around(M['forehead_c'] | M['forehead_l'] | M['forehead_r'], 6, 28)}
    ys, xs = np.nonzero(M['brow'])
    mid = int(np.median(xs))
    for nm, sel in (('eyebrow left', xs < mid), ('eyebrow right', xs >= mid)):
        B[nm] = (sq(np.median(xs[sel]), np.median(ys[sel]), 22), 'brow mask centre')
    for s in ('l', 'r'):
        if M[f'temple_{s}'].any():
            B[f'temple {s}'] = around(M[f'temple_{s}'], 12)
    ear = M[f'ear_{side}']
    eb = bbox(ear, 6); B['ear'] = (eb, 'visible ear bbox')
    ey, ex = np.nonzero(ear)
    lobe_y = ey.max()
    # near jaw: head contour just below/beside the lobe, toward the chin
    jx = ex.max() + 14 if side == 'l' else ex.min() - 14
    col = np.nonzero(contour[:, int(jx)])[0]
    jy = col[col >= lobe_y - 10].max() if (col >= lobe_y - 10).any() else lobe_y + 8
    B['jaw (near side, below ear)'] = (sq(jx, jy), 'head contour below the lobe')
    # chin: lowest head-contour point under the middle of the face (between the brows)
    lo, hi = np.percentile(xs, 35), np.percentile(xs, 65)
    cpts = np.argwhere(contour); cpts = cpts[(cpts[:, 1] >= lo) & (cpts[:, 1] <= hi)]
    cy_, cx_ = cpts[np.argmax(cpts[:, 0])]
    B['chin'] = (sq(cx_, cy_), 'lowest head contour point under the face centre')
    B['neck'] = around(M['neck'], 8)
    nb = bbox(M['nape'] & (np.arange(H.shape[0])[:, None] > lobe_y), 0) if (M['nape'] & (np.arange(H.shape[0])[:, None] > lobe_y)).any() else None
    if nb:
        B['nape side (hair at neck)'] = around(M['nape'] & (np.arange(H.shape[0])[:, None] > lobe_y), 6)
    cb = bbox(M['collar'], 4); B['collar'] = (cb, 'collar mask bbox')
    return B


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--case', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--base-patch'); ap.add_argument('--site')
    ap.add_argument('--sites-file', help='alternative site file (default proto_d03_sites_r2.json)')
    ap.add_argument('--revision', default='r2')
    ap.add_argument('--front', help='a modified COPY of the front layer (e.g. hq_proto_debris output) to use after')
    ap.add_argument('--over-back', help='hair moved from the front to the back plane (hq_proto_front.py `to_back`, '
                    'behind_plates.png): composited OVER the back layer, under the plates')
    a = ap.parse_args(argv)
    global SITES
    if a.sites_file:
        SITES = json.loads((HERE / a.sites_file).read_text())
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    shade = SITES['shade']
    ctx = Ctx()
    c = next(x for x in cases_from_manifest(ctx.m) if x['id'] == a.case)
    M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
    F, _ = load_rgba(c['front'])
    B0 = load_rgba(c['back'])[0] if c['back'] else None
    hashes = {'front': {'path': c['front'], 'sha256': sha((ROOT / c['front']).read_bytes())}}
    if c['back']:
        hashes['back'] = {'path': c['back'], 'sha256': sha((ROOT / c['back']).read_bytes())}
    b = run_case(ctx, c, F, B0)
    p1 = measure_case(F, B0, sk, of, M, lm, ref)[2]
    C0 = p1['C']
    P = np.zeros(F.shape, np.float32)
    Rbase = np.zeros(C0.shape, bool)
    if a.base_patch:
        P = np.asarray(Image.open(a.base_patch).convert('RGBA')).astype(np.float32) / 255
        Rbase = P[..., 3] > 0
    sites = site_masks(c['id'], F, p1['back_vis'], sk, ref, C0, b[5])
    Rnew = np.zeros(C0.shape, bool)
    for s, R in sites:
        Rnew |= R & ~Rbase
    # a fill pixel that touches background which stays visible (the exterior, an unfilled intent-required
    # pocket) is an exposed end: it keeps alpha 0.5, a one-step taper like ordinary anti-aliasing, and is
    # reported. A site whose exposed edge is longer than 4 px is rejected outright (that would be new contour).
    Ct = composite([np.where(Rnew[..., None], 1.0, 0.0) * np.array([0, 0, 0, 1], np.float32)] + ([B0] if B0 is not None else []) + [sk, of, F])[..., 3]
    vis_bg = exterior(Ct) | ((Ct < 0.5) & ~Rnew)
    taper = Rnew & ndimage.binary_dilation(vis_bg, np.ones((3, 3), bool))
    closeR = np.zeros_like(Rnew)
    for s_, Rs in sites:
        if s_['kind'] == 'close':
            closeR |= Rs & Rnew
    taper &= ~closeR
    rejected = []
    for s_, Rs in sites:
        if s_['kind'] != 'close' and (taper & Rs).sum() > 4:
            # a rejected site never removes pixels that an overlapping close site owns
            Rnew &= ~(Rs & ~closeR); taper &= ~Rs
            rejected.append(s_['name'])
            print('site rejected, exposed edge too long:', s_['name'], file=sys.stderr)
    Pn = patch_colour(F, B0, Rnew, shade)
    for s_, Rs in sites:
        if s_.get('colour') == 'nearest':
            Pq = nearest_colour(F, sk, of, Rs & Rnew, shade)
            Pn = np.where((Rs & Rnew)[..., None], Pq, Pn)
    Pn[..., 3][taper] = 0.5
    for s_, Rs in sites:
        if s_['kind'] == 'close':
            m = Rs & Rnew
            Pn[..., 3][m] = s_['_alpha'][m]
    P = np.where(Rnew[..., None], Pn, P)
    P = q8(P)
    R = P[..., 3] > 0
    OB = np.asarray(Image.open(a.over_back).convert('RGBA')).astype(np.float32) / 255 if a.over_back else None
    if not R.any() and B0 is None and not a.front:
        # every site was rejected or empty: no layer is written and the case stays as published
        write_json(out / 'PROTO_QA.json', {'case': c['id'], 'revision': a.revision, 'no_change': True,
                   'rejected_sites': rejected, 'sites': [s_['name'] for s_, _ in sites]})
        print(json.dumps({'no_change': True, 'rejected_sites': rejected}))
        return 0
    newback = q8(composite([P, B0])) if B0 is not None else P
    if OB is not None:
        newback = q8(composite([newback, OB]))
    tag = f"hair-{c['style']}-{c['color']}-back-d03proto-{a.revision}"
    for ext, kw in (('png', {}), ('webp', dict(lossless=True, exact=True, quality=100, method=6))):
        Image.fromarray((newback * 255).round().astype(np.uint8), 'RGBA').save(out / f'{tag}.{ext}', **kw)
    Nb = np.asarray(Image.open(out / f'{tag}.webp').convert('RGBA')).astype(np.float32) / 255
    assert np.array_equal(Nb, newback), 'lossless WebP round trip changed the layer'
    Image.fromarray((P * 255).round().astype(np.uint8), 'RGBA').save(out / 'patch_only.png')
    Image.fromarray((R * 255).astype(np.uint8)).save(out / 'change_mask.png')

    Fa = np.asarray(Image.open(a.front).convert('RGBA')).astype(np.float32) / 255 if a.front else F
    front_changed = np.abs(Fa - F).max(-1) > 0.5 / 255
    # a front-only run on a look without a back layer writes an empty layer file, but measures the look as it
    # would ship: with no back plane (an empty plane would otherwise read as OCCLUDED under v2-HQ-09)
    Nq = Nb if (B0 is not None or R.any() or OB is not None) else None
    t = run_case(ctx, c, Fa, Nq)
    before = composite(([B0] if B0 is not None else []) + [sk, of, F]); after = composite(([Nq] if Nq is not None else []) + [sk, of, Fa])
    pm = lambda x: np.concatenate([x[..., :3] * x[..., 3:], x[..., 3:]], -1)
    diff = np.abs(pm(after) - pm(before)).max(-1)
    changed = diff > 0.5 / 255
    C1 = after[..., 3]
    inside0 = gaps(C0 >= 0.5, 3) | (C0 >= 0.5)
    ext1 = exterior(C1)
    prot = M['eye_core'] | M['brow_core']
    site_rows = []
    for s, Rs in sites:
        Rk = (Rs | (Rbase & boxmask(C0.shape, s['box']))) & R
        site_rows.append({'name': s['name'], 'kind': s['kind'], 'box': s['box'], 'why': s['why'], 'px': int(Rk.sum()),
                          'bg_energy_before': round(float((1 - C0[Rk]).sum()), 2), 'bg_energy_after': round(float((1 - C1[Rk]).sum()), 2)})
    leave_rows = []
    for L in SITES['cases'][c['id']].get('leave', []):
        bm = boxmask(C0.shape, L['box']) & inside0
        leave_rows.append({**L, 'interior_bg_energy_before': round(float((1 - C0[bm]).sum()), 2),
                           'interior_bg_energy_after': round(float((1 - C1[bm]).sum()), 2), 'changed_px': int((changed & boxmask(C0.shape, L['box'])).sum())})
    p2b, p2a = b[5], t[5]
    newp = {k: int((p2a[k] & ~p2b[k]).sum()) for k in ('defect', 'intent', 'falloff', 'speck', 'detached', 'fringe_vis', 'matte_cand')}
    for k in ('back_falloff', 'back_speck', 'back_detached', 'back_fringe_vis', 'back_matte_cand'):
        newp[k] = int((p2a[k] & ~p2b.get(k, np.zeros_like(R))).sum()) if k in p2a else 0
    v1keys = ['seam_px', 'opening_px', 'seam_bg_energy', 'leak_px_total', 'faint_haze_px', 'fringe_light_px', 'skin_matte_px', 'island_px', 'transition_ratio']
    reg = lambda r, kind: {n: r[f'v2_{kind}_px_{n}'] for n in list(REGIONS) + ['other'] if r[f'v2_{kind}_px_{n}']}
    qa = {'case': c['id'], 'revision': a.revision, 'shade': shade, 'layer_file': f'{tag}.webp',
          'published_layers_unchanged': hashes,
          'patch': {'px': int(R.sum()), 'from_base_patch_px': int(Rbase.sum()), 'new_px': int(Rnew.sum()), 'tapered_end_px': int(taper.sum()), 'bbox': bbox(R) if R.any() else None,
                    'webp_sha256': sha((out / f'{tag}.webp').read_bytes()), 'lossless_roundtrip_exact': True,
                    'empty_back_not_used': Nq is None,
                    'over_back_px': int((OB[..., 3] > 0).sum()) if OB is not None else 0},
          'sites': site_rows, 'rejected_sites': rejected, 'left_unfilled': leave_rows,
          'composite_change': {'pixels_changed': int(changed.sum()), 'changed_outside_mask': int((changed & ~R & ~front_changed).sum()),
                               'front_copy_px_changed': int(front_changed.sum()), 'front_copy': a.front and Path(a.front).name},
          'silhouette': {'new_C>=0.5_px': int(((C1 >= 0.5) & ~(C0 >= 0.5)).sum()), 'new_outside_reference_outline_px': int(((C1 >= 0.5) & ~inside0).sum()),
                         'patch_px_on_new_outline': int((R & ndimage.binary_dilation(ext1, np.ones((3, 3), bool)) & changed).sum()),
                         'alpha_decreased_px': int((C1 < C0 - 1e-6).sum())},
          'protected': {'opaque_plate_px_changed': int((changed & (ref['Cp'] >= 0.98)).sum()), 'eye_brow_core_px_changed': int((changed & prot).sum()),
                        'opaque_front_hair_px_changed': int((changed & (F[..., 3] >= 0.98)).sum())},
          'v1': {'status_before': b[1], 'status_after': t[1], 'changed': {k: f'{b[1][k]}->{t[1][k]}' for k in b[1] if b[1][k] != t[1][k]},
                 'metrics_before': {k: b[0].get(k) for k in v1keys}, 'metrics_after': {k: t[0].get(k) for k in v1keys}},
          'v2': {'status_before': b[3], 'status_after': t[3], 'why_before': b[4], 'why_after': t[4],
                 'defect_regions_before': reg(b[2], 'defect'), 'defect_regions_after': reg(t[2], 'defect'),
                 'intent_regions_before': reg(b[2], 'intent'), 'intent_regions_after': reg(t[2], 'intent'),
                 'new_px_anywhere': newp},
          'intent': 'UNRESOLVED: no trusted contour reference; every fill is proposed new art for review',
          'not_cleared': 'held v1 flags, legacy straight-edge flags, HQ-14 and HQ-19 stay held; a subthreshold v2 PASS is thresholded triage, never intent clearance'}
    write_json(out / 'PROTO_QA.json', qa)

    # ---------------- pictures ----------------
    def sheet(rows, path):
        W = max(sum(x.width for x in r) for r in rows); H = sum(max(x.height for x in r) for r in rows)
        im = Image.new('RGB', (W, H), 'white'); y = 0
        for r in rows:
            x = 0
            for tl in r:
                im.paste(tl, (x, y)); x += tl.width
            y += max(tl.height for tl in r)
        im.save(path)

    def tile(img, box, k, text):
        return label(zoom(to_img(img), box, k), text)

    amp = np.stack([np.clip(diff * 8, 0, 1)] * 3, -1)
    side = 'l' if M['ear_l'].any() else 'r'
    boxes = anatomy_boxes(M, lm, F, ref, side)
    for s, _ in sites:
        boxes['site: ' + s['name']] = ([s['box'][0] - 4, s['box'][1] - 4, s['box'][2] + 4, s['box'][3] + 4], 'repair site box')
    for L in SITES['cases'][c['id']].get('leave', []):
        boxes['left unfilled: ' + L['name']] = ([L['box'][0] - 4, L['box'][1] - 4, L['box'][2] + 4, L['box'][3] + 4], 'left-unfilled box')
    crops = {}
    for i, (nm, (bx, ok)) in enumerate(boxes.items()):
        w = bx[2] - bx[0]; k = int(max(2, min(8, 320 // max(w, 1))))
        rows = [[tile(flatten(before, BACKGROUNDS[g]), bx, k, f'{nm} BEFORE {g} {bx}'), tile(flatten(after, BACKGROUNDS[g]), bx, k, f'AFTER {g}'),
                 tile(amp, bx, k, 'difference x8')] for g in BGS]
        fn = f'crop_{i:02d}_' + ''.join(ch if ch.isalnum() else '-' for ch in nm)[:40] + '.png'
        sheet(rows, out / fn)
        crops[nm] = {'box': bx, 'file': fn, 'anchor': ok}
    write_json(out / 'CROPS.json', crops)
    sheet([[tile(flatten(before, BACKGROUNDS[g]), [0, 0, 512, 512], 1, f'BEFORE full figure {g}') for g in BGS],
           [tile(flatten(after, BACKGROUNDS[g]), [0, 0, 512, 512], 1, f'AFTER {g}') for g in BGS]], out / 'sheet_full_figure.png')
    zb = bbox(R, 10) if R.any() else [150, 100, 350, 300]
    k = int(max(2, min(8, 360 // (zb[2] - zb[0]))))
    chk = BACKGROUNDS['checker']
    rows = [[tile(flatten(F, chk), zb, k, 'front hair (published, unchanged)'), tile(flatten(sk, chk), zb, k, 'skin plate'), tile(flatten(of, chk), zb, k, 'outfit plate')],
            [tile(flatten(P, chk), zb, k, 'patch only'), tile(np.stack([R.astype(np.float32)] * 3, -1), zb, k, f'change mask {int(R.sum())} px'),
             tile(flatten(Nb, chk), zb, k, 'new back layer' + (' (existing back + patch)' if B0 is not None else ''))]]
    extra = []
    if B0 is not None:
        extra.append(tile(flatten(B0, chk), zb, k, 'published back layer (unchanged)'))
    if a.front:
        extra.append(tile(flatten(Fa, chk), zb, k, 'front COPY used after (proposed)'))
    if extra:
        rows.append(extra)
    sheet(rows, out / 'sheet_layers.png')

    if a.site:
        site = Path(a.site).resolve()
        if site == ROOT.resolve() or ROOT.resolve() in site.parents or site in ROOT.resolve().parents:
            sys.exit('refusing to modify this repository; pass a private copy of the site')
        rel = f"assets/avatars/layers/{c['pose']}/{c['body']}/{tag}.webp"
        (site / rel).write_bytes((out / f'{tag}.webp').read_bytes())
        mp = site / MANIFEST; m = json.loads(mp.read_text())
        m['poses'][c['pose']]['bodies'][c['body']]['hair'][c['style']][c['color']]['back'] = rel
        mp.write_text(json.dumps(m, indent=2))
    print(json.dumps({k: qa[k] for k in ('patch', 'composite_change', 'silhouette', 'protected')}))
    print('sites', [(r['name'], r['px'], r['bg_energy_before'], r['bg_energy_after']) for r in site_rows])
    print('left', [(r['name'], r['interior_bg_energy_before'], r['changed_px']) for r in leave_rows])
    print('v1', qa['v1']['changed']); print('v2', b[3], '->', t[3], '|', t[4]); print('v2 defect after', qa['v2']['defect_regions_after'], 'intent after', qa['v2']['intent_regions_after'])
    print('new', {k: v for k, v in newp.items() if v})
    return 0


if __name__ == '__main__':
    sys.exit(main())
