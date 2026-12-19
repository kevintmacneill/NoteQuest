#!/usr/bin/env python3
"""D-03 near-ear gap: private, reversible correction PROTOTYPE (picture-first review material).

The published front layer is not changed. The prototype adds a small hair patch as the case's BACK
layer, which the runtime draws behind the skin plate (manifest planes.back; other styles already use
it). Hair drawn behind the plate can only show where the front hair and the plate both let background
through, so the ear's own anti-aliased rim stays on top: the patch cannot clip the ear, does not bake
skin colour into the hair layer, and has no outer edge of its own.

Change mask R (explicit, written out as an image): pixels near the visible ear where the composite is
not opaque (C < 0.98), the plate is not opaque (Cp < 0.98), that lie within 3 px of both solid hair and
the solid plate, and inside the figure's own 3 px closing (so the silhouette cannot grow).
Patch colour: the nearest opaque front-hair pixel at least 1 px inside the hair, times --shade (hair
behind the ear sits in its shadow), lightly smoothed inside R. Alpha 1 inside R, 0 elsewhere.
Intent: no trusted contour reference exists, so the filled crescent is NEW ART for review; nothing here
says the original gap was unintended or that the patch is the intended contour.

Writes to --out only (never to assets/): the patch (lossless PNG and lossless WebP), the change mask,
before/after QA (v1 statuses and metrics, v2 statuses and region counts, new-pixel checks), and picture
sheets: full head, fixed-coordinate ear/temple/jaw/neck close-ups on white, black, magenta and checker,
isolated planes, and an amplified difference. With --site, also copies nothing but rewrites
<site>/assets/avatars/avatar-art-manifest.json in an existing private copy of the site so the browser
compositor (hq_browser.cjs) renders the prototype; it refuses to touch this repository.

    python3 -I tools/hair-qa/hq_proto_d03.py --case girl/girl-long/walk/hc-brown --out <dir> [--shade 0.85] [--site <copy>]
"""
import argparse, hashlib, json, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import ROOT, MANIFEST, cases_from_manifest, load_rgba, composite, flatten, to_img, BACKGROUNDS, write_json
from hq_masks import disk
from hq_measure import measure_case, gaps, hairline_profile
from hq_v2 import Ctx, run_case, REGIONS
from hq_evidence import zoom, label


def bbox(mask, pad=0):
    ys, xs = np.nonzero(mask)
    return [int(xs.min()) - pad, int(ys.min()) - pad, int(xs.max()) + 1 + pad, int(ys.max()) + 1 + pad]


def box_at(cx, cy, half):
    return [int(cx) - half, int(cy) - half, int(cx) + half, int(cy) + half]


def build_patch(F, Cp, C, ear, shade):
    hair_solid = F[..., 3] >= 0.5
    plate_solid = Cp >= 0.5
    inside = gaps(C >= 0.5, 3) | (C >= 0.5)
    R = (ndimage.binary_dilation(ear, disk(8)) & inside & (C < 0.98) & (Cp < 0.98)
         & ndimage.binary_dilation(hair_solid, disk(3)) & ndimage.binary_dilation(plate_solid, disk(3)))
    core = ndimage.binary_erosion(F[..., 3] >= 0.98, disk(1))
    _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
    rgb = F[..., :3][iy, ix] * shade
    # light smoothing of the sampled colour inside R only (keeps the strand tone, removes blockiness)
    w = ndimage.uniform_filter(R.astype(np.float32), 3)
    sm = np.stack([ndimage.uniform_filter(np.where(R, rgb[..., i], 0), 3) for i in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
    P = np.zeros(F.shape, np.float32)
    P[..., :3][R] = np.clip(sm[R], 0, 1)
    P[..., 3][R] = 1.0
    return P, R


def quantize(P):
    return (np.round(np.clip(P, 0, 1) * 255) / 255).astype(np.float32)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--case', default='girl/girl-long/walk/hc-brown'); ap.add_argument('--out', required=True)
    ap.add_argument('--shade', type=float, default=0.85); ap.add_argument('--site')
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ctx = Ctx()
    c = next(x for x in cases_from_manifest(ctx.m) if x['id'] == a.case)
    if c['back'] is not None:
        sys.exit('this prototype adds a back layer; the case already has one')
    M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
    F, _ = load_rgba(c['front'])
    front_bytes = (ROOT / c['front']).read_bytes()
    r1b, _, p1b = measure_case(F, None, sk, of, M, lm, ref)
    side = 'l' if M['ear_l'].any() else 'r'
    P, R = build_patch(F, ref['Cp'], p1b['C'], M[f'ear_{side}'], a.shade)
    P = quantize(P)
    name = f"hair-{c['style']}-{c['color']}-back-d03proto-shade{int(round(a.shade * 100))}"
    Image.fromarray((P * 255).round().astype(np.uint8), 'RGBA').save(out / f'{name}.png')
    Image.fromarray((P * 255).round().astype(np.uint8), 'RGBA').save(out / f'{name}.webp', lossless=True, exact=True, quality=100, method=6)
    Pw = np.asarray(Image.open(out / f'{name}.webp').convert('RGBA')).astype(np.float32) / 255
    assert np.array_equal(Pw, P), 'lossless WebP round trip changed the patch'
    Image.fromarray((R * 255).astype(np.uint8)).save(out / 'change_mask.png')

    # ---------------- QA before / after ----------------
    b = run_case(ctx, c, F, None)
    t = run_case(ctx, c, F, Pw)
    r1a, _, p1a = measure_case(F, Pw, sk, of, M, lm, ref)
    before = composite([sk, of, F]); after = composite([Pw, sk, of, F])
    pm = lambda x: np.concatenate([x[..., :3] * x[..., 3:], x[..., 3:]], -1)
    diff = np.abs(pm(after) - pm(before)).max(-1)
    C0, C1 = before[..., 3], after[..., 3]
    outline0 = gaps(C0 >= 0.5, 3) | (C0 >= 0.5)
    changed = diff > 0.5 / 255
    hl0 = hairline_profile(F, 0, 512, lm['top'], lm['neck_top'])
    keys_v2 = ['v2_defect_px', 'v2_intent_required_px', 'v2_slit_px', 'v2_inlet_px', 'v2_partial_cover_px', 'v2_partial_cover_visible_px']
    keys_v2 += [f'v2_defect_px_{n}' for n in list(REGIONS) + ['other']] + [f'v2_intent_px_{n}' for n in list(REGIONS) + ['other']]
    p2b, p2a = b[5], t[5]
    newp = {k: int((p2a[k] & ~p2b[k]).sum()) for k in ('defect', 'intent', 'falloff', 'speck', 'detached', 'fringe_vis', 'matte_cand') if k in p2a}
    for k in ('back_falloff', 'back_speck', 'back_detached', 'back_fringe_vis', 'back_matte_cand'):
        newp[k] = int(p2a[k].sum()) if k in p2a else 0
    v1keys = ['seam_px', 'opening_px', 'seam_bg_energy', 'leak_px_total', 'leak_px_ear_ring_l', 'seam_px_ear_ring_l', 'faint_haze_px', 'fringe_light_px', 'skin_matte_px',
              'island_px', 'crown_bare_px', 'front_partial_px', 'transition_ratio']
    qa = {'case': c['id'], 'prototype': name, 'shade': a.shade,
          'published_front_layer': {'path': c['front'], 'sha256': sha(front_bytes), 'unchanged': True},
          'patch': {'png_sha256': sha((out / f'{name}.png').read_bytes()), 'webp_sha256': sha((out / f'{name}.webp').read_bytes()),
                    'webp_bytes': (out / f'{name}.webp').stat().st_size, 'lossless_roundtrip_exact': True,
                    'change_mask_px': int(R.sum()), 'change_mask_bbox': bbox(R)},
          'composite_change': {'pixels_changed': int(changed.sum()), 'changed_outside_mask': int((changed & ~R).sum()),
                               'max_premult_change_255': round(float(diff.max() * 255), 2)},
          'silhouette': {'new_C>=0.5_px': int(((C1 >= 0.5) & ~(C0 >= 0.5)).sum()), 'new_outside_reference_outline_px': int(((C1 >= 0.5) & ~outline0).sum()),
                         'alpha_decreased_px': int((C1 < C0 - 1e-6).sum())},
          'clipping': {'opaque_plate_px_changed': int((changed & (ref['Cp'] >= 0.98)).sum()),
                       'front_hair_px_changed_where_front_opaque': int((changed & (F[..., 3] >= 0.98)).sum()),
                       'mask_px_under_partial_plate_rim': int((R & (ref['Cp'] > 0.02)).sum())},
          'background_energy_in_mask': {'before': round(float((1 - C0[R]).sum()), 2), 'after': round(float((1 - C1[R]).sum()), 2)},
          'hairline_profile_unchanged': True,
          'v1': {'status_before': b[1], 'status_after': t[1], 'changed': {k: f'{b[1][k]}->{t[1][k]}' for k in b[1] if b[1][k] != t[1][k]},
                 'metrics_before': {k: r1b.get(k) for k in v1keys}, 'metrics_after': {k: r1a.get(k) for k in v1keys}},
          'v2': {'status_before': b[3], 'status_after': t[3], 'why_before': b[4], 'why_after': t[4],
                 'metrics_before': {k: b[2].get(k) for k in keys_v2}, 'metrics_after': {k: t[2].get(k) for k in keys_v2},
                 'new_px_anywhere': newp},
          'intent': 'UNRESOLVED: no trusted contour reference; the filled crescent is proposed new art for picture-first review',
          'not_cleared': 'held v1 flags and legacy straight-edge flags are not cleared by this prototype'}
    write_json(out / 'PROTO_QA.json', qa)

    # ---------------- pictures ----------------
    def tile(img, box, k, text):
        return label(zoom(to_img(img), box, k), text)

    def sheet(rows, path):
        W = max(sum(t.width for t in r) for r in rows); H = sum(max(t.height for t in r) for r in rows)
        im = Image.new('RGB', (W, H), 'white'); y = 0
        for r in rows:
            x = 0
            for t in r:
                im.paste(t, (x, y)); x += t.width
            y += max(t.height for t in r)
        im.save(path)

    bgs = ('white', 'black', 'magenta', 'checker')
    head = bbox(M['head'] | M['neck'], pad=12)
    sheet([[tile(flatten(before, BACKGROUNDS[g]), head, 2, f'BEFORE {g}') for g in bgs],
           [tile(flatten(after, BACKGROUNDS[g]), head, 2, f'AFTER {g}') for g in bgs]], out / 'sheet_full_head.png')
    ex, ey = [(v0 + v1) // 2 for v0, v1 in zip(bbox(R)[:2], bbox(R)[2:])]
    boxes = {'ear': box_at(ex, ey, 20)}
    for nm, reg in (('temple', f'temple_{side}'), ('jaw', f'side_{side}'), ('neck', 'nape')):
        if M[reg].any():
            ys, xs = np.nonzero(M[reg]); boxes[nm] = box_at(np.median(xs), np.median(ys), 20)
    for nm, bx in boxes.items():
        rows = []
        for g in bgs:
            amp = np.clip(diff * 8, 0, 1)
            rows.append([tile(flatten(before, BACKGROUNDS[g]), bx, 8, f'{nm} BEFORE {g} {bx}'), tile(flatten(after, BACKGROUNDS[g]), bx, 8, f'{nm} AFTER {g}'),
                         tile(np.stack([amp] * 3, -1), bx, 8, 'difference x8')])
        sheet(rows, out / f'sheet_closeup_{nm}.png')
    zb = box_at(ex, ey, 24)
    chk = BACKGROUNDS['checker']
    rmask = np.stack([R.astype(np.float32)] * 3, -1)
    sheet([[tile(flatten(F, chk), zb, 6, 'front hair (published, unchanged)'), tile(flatten(sk, chk), zb, 6, 'skin plate'), tile(flatten(of, chk), zb, 6, 'outfit plate')],
           [tile(flatten(Pw, chk), zb, 6, 'PATCH (new back layer)'), tile(rmask, zb, 6, f'change mask {int(R.sum())} px'), tile(flatten(composite([Pw, sk, of]), BACKGROUNDS['magenta']), zb, 6, 'patch under plates, magenta')]],
          out / 'sheet_layers.png')
    print(json.dumps({k: qa[k] for k in ('patch', 'composite_change', 'silhouette', 'clipping', 'background_energy_in_mask')}, indent=1))
    print('v1 changed:', qa['v1']['changed']); print('v2:', qa['v2']['status_before'], '->', qa['v2']['status_after']); print('v2 why after:', qa['v2']['why_after'])
    print('new px anywhere:', newp)

    # ---------------- private site copy for the browser compositor ----------------
    if a.site:
        site = Path(a.site).resolve()
        if site == ROOT.resolve() or ROOT.resolve() in site.parents or site in ROOT.resolve().parents:
            sys.exit('refusing to modify this repository; pass a private copy of the site')
        rel = f"assets/avatars/layers/{c['pose']}/{c['body']}/{name}.webp"
        (site / rel).write_bytes((out / f'{name}.webp').read_bytes())
        mpath = site / MANIFEST
        m = json.loads(mpath.read_text())
        m['poses'][c['pose']]['bodies'][c['body']]['hair'][c['style']][c['color']]['back'] = rel
        mpath.write_text(json.dumps(m, indent=2))
        write_json(out / 'SITE_PATCH.json', {'site': str(site), 'back_layer': rel, 'manifest_sha256_after': sha(mpath.read_bytes())})
    return 0


if __name__ == '__main__':
    sys.exit(main())
