#!/usr/bin/env python3
"""Localized FRONT-hair-layer correction prototypes (private, picture-first; never writes into assets/).

Works on a COPY of a published front layer. Every operation is confined to its own box and is explicit new
art for review: intent is UNRESOLVED and no automated result clears anything.

    python3 -I tools/hair-qa/hq_proto_front.py --spec <front_spec.json> --case <id> --out <dir> [--revision f1] [--spec-case <reviewed id>]

Operations (spec["cases"][id]["ops"], applied in order):
  contour       Re-draw a hair outline inside `box`. Coverage is supersampled 8x8 so new rims are anti-aliased.
                `keep_polygon` (image px, x/y): hair outside it is cut (the published body art is underneath).
                `grow_polygon`: it becomes hair; new colour is carried along `fill_dir` (unit step, e.g. [0,-1]
                = from straight above) from the nearest opaque hair, `src_gap` px further in. The last `rim_px`
                px towards the new edge are shaded by `rim_shade` (cartoon lock tips carry a darker rim).
  decontaminate Replace the RGB of semi-transparent rim pixels (alpha in (0, max_alpha]) inside `box` whose
                colour is off the hair hue (pink/red/magenta-ish fringe: chroma test below) with the colour of
                the nearest opaque hair pixel; alpha is unchanged.
  levels        Remap alpha inside `box` (optionally only inside `polygon`): a -> clip((a - lo) / (hi - lo), 0, 1)
                for a > 0. Straight-alpha RGB is kept, so a painted see-through strand becomes opaque in its own
                drawn shape and colour, and its faintest haze (a <= lo) goes.
  islands       Remove detached hair specks inside `box`: connected components (8-neighbour, alpha > `thr`, default 0.02) that are
                not connected to the main hair mass (the largest component of the whole layer) and have at most
                `max_px` pixels. Real strands that join the hair are never touched.
  pinholes      Fill enclosed see-through holes inside `box`: pixels below `thr` alpha (default 0.5) fully enclosed by
                hair at >= `thr`, in components of at most `max_px` pixels (default 6), take the mean colour and
                median alpha of their enclosing ring. Use only on holes checked by eye (curl loops and real strand
                openings are larger or open to the outside and are left).
  dered         D-07 reddish crumbs inside opaque hair (the hq_hue_specks.py detector: CIE a* >= `da` (10) above the
                11x11 opaque-hair mean, components <= `max_px` (40), bows excluded), detected on THIS layer so the
                change is colour-specific: each speck keeps its L* and b* and its a* is capped at this layer's own
                median a* for that lightness (+`slack`, 2), so only the red excess goes and no foreign hue comes in.
                Bows (colour-invariant across the eight colours) plus a `bow_margin` (5 px) ring are excluded.
                Alpha is unchanged.
  dematte       Exterior rim pixels inside `box` (alpha in (0, max_alpha], touching fully transparent pixels) whose
                luminance exceeds the nearest opaque hair by more than `dl` take that hair colour (alpha kept):
                a light matte fringe on dark backgrounds. Opaque highlights are not touched.
  despeckle     Opaque hair pixels in `box` far (`thr`) from their 5x5 hair median take that median (specks).
  seal          Coincident-edge seam: the smallest front alpha that makes hair over a partly transparent plate
                edge composite to `target` (0.97); only where (published back or reviewed --under-patch + plate + undershirt) alpha >= `min_under` and the pixel is
                hair (>= `min_hair`) or within `reach` px of it, and only BETWEEN opaque content (opaque composite within `span`
                px on both sides along some axis), so the outer silhouette keeps its anti-aliasing; never removes alpha.
  tone          Shading lift: the mean RGB of the alpha>=0.5 pixels in `box` (& `polygon`) moves a fraction `k` toward
                the mean of opaque hair in `ref_box`, keeping per-pixel texture and alpha (ramped in over `ramp` px).
  occlude       Layer-order fix: hair drawn in front of the skin/undershirt plates that belongs behind the head or neck;
                inside `box` (& `polygon`) front alpha x (1 - plate alpha). Only removes alpha.
  transplant    Redraw a region with this layer's own strand texture: `polygon` is filled from the same layer at
                `src_offset` (optionally mirrored, `flip_x`/`flip_cx`); `mode` under|replace, `keep_polygon` cut,
                `behind_plates` (new hair hidden by the plates, i.e. behind the head/neck), `rim_px`/`rim_shade`.
  restrand      (C6) Re-texture a region with this layer's own strands along the hair flow: RGB inside `box` (& `polygon`)
                is resampled (bilinear, premultiplied) from `src_offset` with a `shear` that follows the strand slant,
                blended in over `feather` px (`mix`); within `edge_px` of the silhouette a graded contact shade
                (`edge_shade` at the edge, 1 inside). Alpha is never changed.
  Any op may carry `shield_remove_only: true`: on the eye/brow shield it may then REMOVE hair alpha (a detached
                hair speck lying on the brow art; hair RGB kept, plate untouched, never adds hair); reported per op.
  Any op may carry `colours: [..]`: it is then applied only to those hair colours (skipped and reported otherwise).
  Any plate-attenuating op (occlude, or behind_plates on contour/transplant) may carry `to_back: true` (C5): the hair
                it puts behind the head/neck is then MOVED to the back plane instead of being left in the front at alpha
                a*(1-p). Front-plane attenuation is not equivalent to a back plane where the plate is partly transparent
                (plate rim, 0<p<1): composite alpha p + a(1-p) - a*p*(1-p) instead of p + a(1-p), so background shows
                through at the rim (opaque hair, p=0.5: 0.75 instead of 1). With `to_back` the intended-behind hair (alpha a,
                this colour's own RGB, later cuts applied) is written to behind_plates.png and subtracted from the front
                (front alpha - a*(1-p)); hq_candidate.py composites it OVER the back layer (it was front hair), under the plates.
  edge          Re-render a fuzzy edge inside `box`: alpha is rebuilt from a smoothed (gaussian sigma) solid
                mask as a 1-px anti-aliased rim. It can both add and remove alpha; every changed pixel is
                reported. Colour of newly covered rim pixels comes from the nearest opaque hair.
Writes the front copy (PNG + lossless WebP, round-trip checked), FRONT_QA.json (per-op changed pixels, pixels
changed outside the op boxes = must be 0, eye/brow/plate-core overlap, alpha added/removed) and an op sheet.
Run hq_proto_d03_r2.py with --front <copy> for the full v1/v2/anatomy QA of the result.
"""
import argparse, hashlib, json, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hq_common import cases_from_manifest, load_rgba, composite, flatten, BACKGROUNDS, to_img, ROOT
from hq_masks import disk
from hq_v2 import Ctx
from hq_evidence import label


def q8(a):
    return np.round(np.clip(a, 0, 1) * 255) / 255


def boxmask(shape, b):
    m = np.zeros(shape, bool); m[b[1]:b[3], b[0]:b[2]] = True
    return m


def poly_coverage(shape, poly, ss=8):
    """Anti-aliased coverage of a polygon (image px coordinates, pixel centres at +0.5)."""
    H, W = shape
    im = Image.new('L', (W * ss, H * ss), 0)
    ImageDraw.Draw(im).polygon([(x * ss, y * ss) for x, y in poly], fill=255)
    a = np.asarray(im, np.float32).reshape(H, ss, W, ss).mean((1, 3)) / 255
    return a


def nearest_opaque_rgb(F, thr=0.98, erode=1):
    core = F[..., 3] >= thr
    if erode:
        core = ndimage.binary_erosion(core, disk(erode))
    _, (iy, ix) = ndimage.distance_transform_edt(~core, return_indices=True)
    return F[..., :3][iy, ix]


def op_contour(F, op):
    H, W = F.shape[:2]
    bm = boxmask((H, W), op['box'])
    a0 = F[..., 3]
    new_a = a0.copy()
    if op.get('keep_polygon'):
        cov = poly_coverage((H, W), op['keep_polygon'])
        new_a = np.where(bm, np.minimum(new_a, cov), new_a)          # cut: hair outside the polygon goes
    if op.get('grow_polygon'):
        gcov = poly_coverage((H, W), op['grow_polygon'])
        if '_brow_dist' in op:   # keep `avoid_brow_px` of soft clearance from the eyebrow art
            gcov = gcov * np.clip(op['_brow_dist'] - op['avoid_brow_px'], 0, 1)
        grown = np.where(bm, np.maximum(new_a, gcov), new_a)         # grow: the polygon becomes hair
        if op.get('behind_plates'):   # new hair sits behind the head/neck: the plates hide it
            grown = new_a + np.clip(grown - new_a, 0, 1) * (1 - op['_plate'])
        new_a = grown
    out = F.copy(); out[..., 3] = new_a
    grow = new_a > a0 + 1 / 255
    if grow.any():
        dx, dy = op.get('fill_dir', [0, -1]); gap = op.get('src_gap', 2)
        solid = a0 >= 0.98
        ys, xs = np.nonzero(grow)
        rgb = np.zeros((len(ys), 3), np.float32)
        nd = np.zeros(len(ys), np.float32)
        for i, (y, x) in enumerate(zip(ys, xs)):
            k, yy, xx = 0, float(y), float(x)
            found = None
            for k in range(1, 40):
                yy, xx = y + dy * k, x + dx * k
                iy, ix = int(round(yy)), int(round(xx))
                if not (0 <= iy < H and 0 <= ix < W):
                    break
                if solid[iy, ix]:
                    iy2, ix2 = int(round(y + dy * (k + gap))), int(round(x + dx * (k + gap)))
                    found = F[iy2, ix2, :3] if (0 <= iy2 < H and 0 <= ix2 < W and solid[iy2, ix2]) else F[iy, ix, :3]
                    break
            if found is None:
                found = nearest_opaque_rgb(F)[y, x]
            rgb[i] = found
        # premultiplied blend: the grown part sits behind what was already there
        a_old = a0[ys, xs][:, None]
        base = F[ys, xs, :3] * a_old
        add = rgb * (new_a[ys, xs][:, None] - a_old)
        out[ys, xs, :3] = (base + add) / np.maximum(new_a[ys, xs][:, None], 1e-6)
    # rim shading toward the new edge (only on pixels this op touched or within rim_px of the new edge)
    rp = op.get('rim_px', 0)
    if rp:
        outside = (new_a < 0.5) & bm
        d = ndimage.distance_transform_edt(~outside)
        rim = bm & (new_a > 0) & (d <= rp)
        shade = op.get('rim_shade', 0.85)
        f = 1 - (1 - shade) * np.clip((rp + 1 - d) / (rp + 1), 0, 1)
        out[..., :3] = np.where(rim[..., None], out[..., :3] * f[..., None], out[..., :3])
    return out


def chroma_off_hair(rgb, hair_rgb):
    """Distance of a colour from the hair hue: pink/red/magenta fringe has R and B high relative to G compared
    with the hair; measured in a simple opponent space against the nearest opaque hair colour."""
    def opp(c):
        r, g, b = c[..., 0], c[..., 1], c[..., 2]
        return np.stack([r - g, b - (r + g) / 2], -1)
    return np.linalg.norm(opp(rgb) - opp(hair_rgb), axis=-1)


def op_decontaminate(F, op):
    bm = boxmask(F.shape[:2], op['box'])
    a = F[..., 3]
    near = nearest_opaque_rgb(F)
    off = chroma_off_hair(F[..., :3], near)
    m = bm & (a > 0) & (a <= op.get('max_alpha', 0.9)) & (off > op.get('chroma', 0.12))
    out = F.copy(); out[..., :3] = np.where(m[..., None], near, F[..., :3])
    return out


def op_edge(F, op):
    bm = boxmask(F.shape[:2], op['box'])
    a = F[..., 3]
    sm = ndimage.gaussian_filter(a, op.get('sigma', 0.8))
    solid = sm >= 0.5
    d_in = ndimage.distance_transform_edt(solid); d_out = ndimage.distance_transform_edt(~solid)
    sd = np.where(solid, d_in - 0.5, -(d_out - 0.5))
    new_a = np.clip(0.5 + sd, 0, 1)
    out = F.copy(); out[..., 3] = np.where(bm, new_a, a)
    grow = bm & (new_a > a + 1 / 255)
    near = nearest_opaque_rgb(F)
    out[..., :3] = np.where(grow[..., None], near, F[..., :3])
    return out


def op_despeckle(F, op):
    """Opaque hair pixels inside `box` whose colour is further than `thr` (0..1 RGB distance) from the median of
    their 5x5 opaque-hair neighbourhood become that median (stray skin-tinted or bright specks); alpha unchanged.
    Optional `min_alpha` (default 0.98) also treats semi-opaque edge pixels with alpha >= min_alpha as candidates
    (the reference median still comes from opaque hair only)."""
    bm = boxmask(F.shape[:2], op['box'])
    solid = F[..., 3] >= 0.98
    cand = F[..., 3] >= op.get('min_alpha', 0.98)
    r = op.get('radius', 2); out = F.copy(); n = 0
    for y, x in zip(*np.nonzero(bm & cand)):
        y0, y1, x0, x1 = max(y - r, 0), y + r + 1, max(x - r, 0), x + r + 1
        nb = F[y0:y1, x0:x1][solid[y0:y1, x0:x1]][:, :3]
        if not len(nb):
            continue
        med = np.median(nb, 0)
        if np.linalg.norm(F[y, x, :3] - med) > op.get('thr', 0.12):
            out[y, x, :3] = med; n += 1
    return out


def op_levels(F, op):
    bm = boxmask(F.shape[:2], op['box'])
    if op.get('polygon'):
        bm &= poly_coverage(F.shape[:2], op['polygon']) >= 0.5
    a = F[..., 3]; lo, hi = op.get('lo', 0.15), op.get('hi', 0.6)
    out = F.copy()
    out[..., 3] = np.where(bm & (a > 0), np.clip((a - lo) / (hi - lo), 0, 1), a)
    return out


def op_islands(F, op):
    bm = boxmask(F.shape[:2], op['box'])
    a = F[..., 3]
    lab, n = ndimage.label(a > op.get('thr', 0.02), np.ones((3, 3), bool))
    sizes = ndimage.sum(np.ones_like(a), lab, range(n + 1)); main = int(np.argmax(sizes[1:]) + 1)
    out = F.copy()
    for i in range(1, n + 1):
        if i == main or sizes[i] > op.get('max_px', 6):
            continue
        m = lab == i
        if (m & ~bm).any():
            continue
        out[m] = 0
    return out


def op_dematte(F, op):
    bm = boxmask(F.shape[:2], op['box'])
    a = F[..., 3]; near = nearest_opaque_rgb(F)
    lum = lambda c: c @ np.array([0.299, 0.587, 0.114], np.float32)
    ext = ndimage.binary_dilation(a <= 0.0, np.ones((3, 3), bool))
    m = bm & ext & (a > 0) & (a <= op.get('max_alpha', 0.95)) & (lum(F[..., :3]) - lum(near) > op.get('dl', 0.12))
    out = F.copy(); out[..., :3] = np.where(m[..., None], near, F[..., :3])
    return out


def op_pinholes(F, op):
    bm = boxmask(F.shape[:2], op['box'])
    a = F[..., 3]; solid = a >= op.get('thr', 0.5)
    holes = ndimage.binary_fill_holes(solid) & ~solid
    lab, n = ndimage.label(holes)
    out = F.copy()
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() > op.get('max_px', 6) or (m & ~bm).any():
            continue
        ring = ndimage.binary_dilation(m, np.ones((3, 3), bool)) & ~m & solid
        out[m, :3] = F[ring, :3].mean(0)
        out[m, 3] = np.median(a[ring])
    return out


def op_tone(F, op):
    """Shading lift for a region painted in a shadow tone that reads as a grey/olive haze in light colours: the region's
    mean RGB (alpha >= 0.5 pixels in box & polygon) is moved a fraction `k` toward the mean of the reference hair in
    `ref_box`, keeping every pixel's own variation (texture) and alpha. Weight ramps in over `ramp` px from the region's
    top edge so no new line appears. Use with `colours` to restrict it to the light colours."""
    bm = boxmask(F.shape[:2], op['box'])
    if op.get('polygon'):
        bm &= poly_coverage(F.shape[:2], op['polygon']) >= 0.5
    a = F[..., 3]; reg = bm & (a >= 0.5)
    rb = boxmask(F.shape[:2], op['ref_box']) & (a >= 0.95) & ~reg
    if not reg.any() or not rb.any():
        return F
    shift = (F[rb, :3].mean(0) - F[reg, :3].mean(0)) * op.get('k', 0.5)
    yy = np.arange(F.shape[0], dtype=np.float32)[:, None] * np.ones((1, F.shape[1]), np.float32)
    w = np.clip((yy - op['box'][1]) / max(op.get('ramp', 3), 1e-6), 0, 1) * reg
    out = F.copy(); out[..., :3] = np.clip(F[..., :3] + w[..., None] * shift, 0, 1)
    return out


def op_seal(F, op):
    """Coincident-edge seam: where the hair's anti-aliased edge lies over a partly transparent plate edge
    (published back + plate + undershirt alpha `_under` >= `min_under`), the composite stays see-through (1-px background seam).
    Inside `box`, interior pixels (opaque composite within `span` px on both sides along an axis) with composite alpha < `target` that are hair (alpha >= `min_hair`) or within `reach` px of
    hair at >= 0.5 get the SMALLEST front alpha that makes the composite reach `target`; nothing is added where the
    plate is absent (open background), nothing is removed. RGB kept where the hair already had colour (alpha >= 0.1),
    else taken from the nearest opaque hair."""
    bm = boxmask(F.shape[:2], op['box'])
    a = F[..., 3]; u = op['_under']; tgt = op.get('target', 0.97)
    comp = a + u * (1 - a)
    near_hair = ndimage.distance_transform_edt(a < 0.5) <= op.get('reach', 1.5)
    # a seam lies BETWEEN opaque content: along at least one of the 4 axes there is an opaque composite pixel
    # within `span` px on both sides; the outer silhouette (background on one side) is never sealed
    opq = comp >= tgt; sp = op.get('span', 2); inter = np.zeros_like(opq)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        fw = np.zeros_like(opq); bw = np.zeros_like(opq)
        for k in range(1, sp + 1):
            fw |= np.roll(opq, (-dy * k, -dx * k), (0, 1)); bw |= np.roll(opq, (dy * k, dx * k), (0, 1))
        inter |= fw & bw
    m = bm & inter & (u >= op.get('min_under', 0.2)) & (comp < tgt) & ((a >= op.get('min_hair', 0.3)) | near_hair)
    need = np.clip((tgt - u) / np.maximum(1 - u, 1e-6), 0, 1)
    out = F.copy()
    out[..., 3] = np.where(m, np.maximum(a, need), a)
    newc = m & (a < 0.1)
    out[..., :3] = np.where(newc[..., None], nearest_opaque_rgb(F), F[..., :3])
    return out


def op_dered(F, op):
    # D-07: reddish crumbs inside opaque hair (the hq_hue_specks.py detector, run on THIS layer so the
    # result is colour-specific). Bows are excluded via `_bows`.
    from skimage.color import rgb2lab, lab2rgb
    bm = boxmask(F.shape[:2], op['box'])
    opq = (F[..., 3] >= 0.9) & ~op.get('_bows', np.zeros(F.shape[:2], bool))
    lab = rgb2lab(F[..., :3])
    w = ndimage.uniform_filter(opq.astype(np.float32), 11)
    mean_a = ndimage.uniform_filter(np.where(opq, lab[..., 1], 0).astype(np.float32), 11) / np.maximum(w, 1e-6)
    cand = opq & (lab[..., 1] - mean_a >= op.get('da', 10))
    labc, n = ndimage.label(cand, np.ones((3, 3)))
    sizes = ndimage.sum(cand, labc, range(1, n + 1)) if n else []
    sp = np.isin(labc, [i + 1 for i, s_ in enumerate(sizes) if s_ <= op.get('max_px', 40)]) & bm
    # reference: this layer's own median a* at the same lightness (opaque hair, bows and specks excluded),
    # so a dark speck keeps a dark-shade hue of this colour; only the red EXCESS is removed (a* capped, b* kept)
    good = opq & ~sp
    Lb = np.clip((lab[..., 0] // 5).astype(int), 0, 20)
    med_a = np.full(21, np.nan)
    for k in range(21):
        v = lab[..., 1][good & (Lb == k)]
        if v.size >= 20: med_a[k] = np.median(v)
    ok = ~np.isnan(med_a); med_a = np.interp(np.arange(21), np.nonzero(ok)[0], med_a[ok]) if ok.any() else np.zeros(21)
    cap = med_a[Lb] + op.get('slack', 2.0)
    new = lab.copy(); new[..., 1] = np.where(sp, np.minimum(lab[..., 1], cap), lab[..., 1])
    out = F.copy(); out[..., :3] = np.where(sp[..., None], np.clip(lab2rgb(new), 0, 1), F[..., :3])
    return out


def op_occlude(F, op):
    """Layer-order correction: hair that is drawn in FRONT of the skin/undershirt plates but belongs BEHIND the head or
    neck (e.g. back hair hanging along the jaw). Inside `box` (& `polygon`), front alpha is multiplied by
    (1 - plate alpha) (`_plate`: skin + undershirt), so the plate now hides it exactly as a back plane would;
    on open background nothing changes. Only removes alpha; RGB is kept."""
    bm = boxmask(F.shape[:2], op['box']).astype(np.float32)
    if op.get('polygon'):
        bm = bm * poly_coverage(F.shape[:2], op['polygon'])
    out = F.copy()
    out[..., 3] = F[..., 3] * (1 - bm * op['_plate'])
    return out


def op_transplant(F, op):
    """Redraw a region with this layer's OWN strand texture (so every colour keeps its own hair colour and texture):
    inside `polygon` (anti-aliased coverage) the pixels are copied from the same layer at offset `src_offset`
    [dx, dy] (optionally mirrored: `flip_x` = source column 2*cx - x, cx = `flip_cx`), and the copied alpha is
    multiplied by the coverage. `mode` 'under' (default) adds the new hair behind what is there (alpha = max),
    'replace' replaces the region (hair outside `keep_polygon`, if given, is cut first). `behind_plates`: the new
    pixels are hidden by the skin/undershirt plates (alpha x (1 - plate alpha)), i.e. drawn behind the head/neck.
    `rim_px`/`rim_shade` darken the last px toward the new outer edge (cartoon lock tips). `blend: "coverage"` (C5) uses the
    coverage-weighted replacement in 'replace' mode (see below); without it the C4 formula is kept for reproducibility."""
    H, W = F.shape[:2]
    bm = boxmask((H, W), op['box'])
    cov = poly_coverage((H, W), op['polygon']) * bm
    dx, dy = op.get('src_offset', [0, 0])
    yy, xx = np.mgrid[0:H, 0:W]
    sx = (2 * op['flip_cx'] - xx if op.get('flip_x') else xx) + dx
    sy = yy + dy
    sx = np.clip(np.round(sx).astype(int), 0, W - 1); sy = np.clip(np.round(sy).astype(int), 0, H - 1)
    S = F[sy, sx]
    a0 = F[..., 3].copy()
    if op.get('keep_polygon'):
        a0 = np.where(bm, np.minimum(a0, poly_coverage((H, W), op['keep_polygon'])), a0)
    an = S[..., 3] * cov * op.get('alpha', 1.0)
    if op.get('behind_plates'):
        an = an * (1 - op['_plate'])
    out = F.copy()
    if op.get('mode', 'under') == 'replace' and op.get('blend') in ('coverage', 'over'):
        # C5: coverage-weighted replacement. Polygon coverage cov SPLITS the pixel between the copied strands (cov) and
        # the remaining hair (1 - cov), so premultiplied colour and alpha are their coverage-weighted sum:
        # alpha = an + a0*(1-cov) with an = cov * source alpha (* (1-p) behind plates), never over-composited (which
        # would lose alpha at anti-aliased edges: two opaque halves -> 0.75) nor max-ed (C4: -> 0.5).
        # ('over' is the C5 draft name of this option, kept as an alias.)
        m = cov > 0
        old = a0 * (1 - cov)
        na = np.where(m, np.clip(an + old, 0, 1), a0)
        rgb = np.where(m[..., None], (S[..., :3] * an[..., None] + F[..., :3] * old[..., None]) / np.maximum(na, 1e-6)[..., None], F[..., :3])
    elif op.get('mode', 'under') == 'replace':
        # C4 formula (kept so C4 rebuilds byte-identically): alpha max(an, a0(1-cov)) and colour weights an + a0(1-cov)
        # divided by that max: at a fractional-coverage edge alpha is lost (two opaque halves -> 0.5) and the colour
        # weights exceed the alpha (RGB can over-brighten/clip)
        m = cov > 0
        na = np.where(m, np.maximum(an, a0 * (1 - cov)), a0)
        rgb = np.where(m[..., None], (S[..., :3] * an[..., None] + F[..., :3] * (a0 * (1 - cov))[..., None]) / np.maximum(na, 1e-6)[..., None], F[..., :3])
    else:
        na = np.maximum(a0, an)
        add = np.clip(na - a0, 0, 1)
        rgb = (F[..., :3] * a0[..., None] + S[..., :3] * add[..., None]) / np.maximum(na, 1e-6)[..., None]
        rgb = np.where((na > 0)[..., None], rgb, F[..., :3])
    out[..., :3] = np.clip(rgb, 0, 1); out[..., 3] = na
    rp = op.get('rim_px', 0)
    if rp:
        d = ndimage.distance_transform_edt(na >= 0.5)
        rim = bm & (cov > 0) & (na > 0) & (d <= rp)
        f = 1 - (1 - op.get('rim_shade', 0.85)) * np.clip((rp + 1 - d) / (rp + 1), 0, 1)
        out[..., :3] = np.where(rim[..., None], out[..., :3] * f[..., None], out[..., :3])
    return out


def op_even(F, op):
    """Stubble/fade colour evening (artwork, not a fill): inside `box` (& `polygon`), every pixel with alpha in
    [`amin`, `amax`] keeps its alpha (the stipple pattern) but its RGB moves toward the median RGB of the hair pixels
    (alpha >= amin) within `radius` px: rgb' = (med + (rgb - med) * keep) * shade. Removes blotchy light/dark outliers
    that read as dirt or a whitish veil in light colours, without changing coverage. Use with `colours`."""
    bm = boxmask(F.shape[:2], op['box'])
    if op.get('polygon'):
        bm &= poly_coverage(F.shape[:2], op['polygon']) >= 0.5
    a = F[..., 3]; amin, amax = op.get('amin', 0.02), op.get('amax', 0.95)
    hair = a >= amin; tgt = bm & hair & (a <= amax)
    r = op.get('radius', 2); keep = op.get('keep', 0.35); shade = op.get('shade', 1.0)
    out = F.copy()
    for y, x in zip(*np.nonzero(tgt)):
        y0, y1, x0, x1 = max(y - r, 0), y + r + 1, max(x - r, 0), x + r + 1
        nb = F[y0:y1, x0:x1][hair[y0:y1, x0:x1]][:, :3]
        med = np.median(nb, 0)
        out[y, x, :3] = np.clip((med + (F[y, x, :3] - med) * keep) * shade, 0, 1)
    return out


def op_restrand(F, op):
    """C6. Re-texture a region with this layer's own strands ALONG THE HAIR FLOW, keeping alpha exactly (silhouette and
    coverage unchanged; only straight RGB changes). Inside `box` & `polygon` the colour comes from the same layer at
    sx = x + dx + `shear` * (y - box top), sy = y + dy (nearest pixel, `src_offset` = [dx, dy]); `shear` follows the
    strand slant so copied strands lean like their neighbours instead of standing as vertical bars. The new colour is
    blended in with weight `mix` x w, where w ramps from 0 at the polygon edge to 1 at `feather` px inside it (no new
    seam). Then a graded contact shade: hair within `edge_px` of the silhouette (alpha < 0.5 pixels inside the box) is
    multiplied by edge_shade + (1 - edge_shade) * d / edge_px (d = distance to the silhouette), so the lock darkens
    smoothly where it turns behind the neck instead of ending in a flat block or a 1-px outline. Alpha is never
    changed; use with `colours` where only some colours need it."""
    H, W = F.shape[:2]
    bm = boxmask((H, W), op['box'])
    inside = bm & (poly_coverage((H, W), op['polygon']) >= 0.5) if op.get('polygon') else bm
    fe = op.get('feather', 0)
    w = np.clip(ndimage.distance_transform_edt(inside) / fe, 0, 1) if fe else inside.astype(np.float32)
    w = w * inside * op.get('mix', 1.0)
    dx, dy = op.get('src_offset', [0, 0])
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sx = xx + dx + op.get('shear', 0.0) * (yy - op['box'][1]); sy = yy + dy
    # bilinear source sample on premultiplied colour (a sheared copy sampled by nearest pixel staircases every few rows
    # and scrambles the strand stripes into a mottled texture)
    pm = np.concatenate([F[..., :3] * F[..., 3:4], F[..., 3:4]], -1)
    S = np.stack([ndimage.map_coordinates(pm[..., k], [sy, sx], order=1, mode='nearest') for k in range(4)], -1)
    S[..., :3] = S[..., :3] / np.maximum(S[..., 3:4], 1e-6)
    a = F[..., 3]
    ok = (S[..., 3] >= 0.5) & (a > 0)          # only take colour from real hair
    w = np.where(ok, w, 0)
    out = F.copy()
    out[..., :3] = F[..., :3] * (1 - w[..., None]) + S[..., :3] * w[..., None]
    ep = op.get('edge_px', 0)
    if ep:
        d = ndimage.distance_transform_edt(a >= 0.5)
        f = op.get('edge_shade', 0.8) + (1 - op.get('edge_shade', 0.8)) * np.clip((d - 0.5) / ep, 0, 1)
        sel = inside & (a > 0)
        out[..., :3] = np.where(sel[..., None], out[..., :3] * f[..., None], out[..., :3])
    out[..., 3] = a
    return np.clip(out, 0, 1)


OPS = {'restrand': op_restrand, 'dered': op_dered, 'pinholes': op_pinholes, 'islands': op_islands, 'dematte': op_dematte, 'levels': op_levels, 'despeckle': op_despeckle, 'contour': op_contour, 'decontaminate': op_decontaminate, 'edge': op_edge, 'seal': op_seal, 'tone': op_tone, 'occlude': op_occlude, 'transplant': op_transplant, 'even': op_even}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--spec', required=True); ap.add_argument('--case', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--revision', default='f1')
    ap.add_argument('--variant', help='use spec entry <case>#<variant> (an alternative for side-by-side review)')
    ap.add_argument('--spec-case', help='take the ops of this spec entry (e.g. the reviewed hc-brown recipe) and apply them '
                    'to --case; refused unless both are the same style/pose/body with byte-identical front alpha')
    ap.add_argument('--start-front', help='start from an earlier front COPY instead of the published layer')
    ap.add_argument('--under-patch', help='reviewed back patch (patch_only.png) that will sit under this front: the seal op '
                    'counts its alpha as cover, so a seam the patch already fills is left to the back hair')
    a = ap.parse_args(argv)
    spec = json.loads((HERE / a.spec).read_text() if (HERE / a.spec).exists() else Path(a.spec).read_text())
    key = (a.spec_case or a.case) + (f'#{a.variant}' if a.variant else '')
    ops = spec['cases'][key]['ops']
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(); cs = {x['id']: x for x in cases_from_manifest(ctx.m)}; c = cs[a.case]
    if a.spec_case and a.spec_case != a.case:
        s0 = cs[a.spec_case]
        if (s0['style'], s0['pose'], s0['body']) != (c['style'], c['pose'], c['body']):
            sys.exit('--spec-case is a different style/pose/body')
        if not np.array_equal(load_rgba(s0['front'])[0][..., 3], load_rgba(c['front'])[0][..., 3]):
            sys.exit('front alpha differs from the --spec-case look: derive the recipe for this colour instead')
    M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
    F0 = load_rgba(c['front'])[0]
    F = F0 if not a.start_front else np.asarray(Image.open(a.start_front).convert('RGBA')).astype(np.float32) / 255
    allbox = np.zeros(F.shape[:2], bool)
    rows = []
    # eye and brow art is never re-exposed or re-covered: hair over an eye/brow core pixel (or its 1-px ring)
    # keeps its published value whatever an op asks; reverted pixels are reported
    shield = ndimage.binary_dilation(M['eye_core'] | M['brow_core'], disk(1))
    plate = 1 - (1 - sk[..., 3]) * (1 - of[..., 3])
    behind = np.zeros_like(F)   # `to_back` hair: straight RGBA, composited over the back layer
    for op in ops:
        if op.get('colours') and c['color'] not in op['colours']:
            # colour-restricted op (e.g. a shading lift for the light colours only): not applied to this colour
            rows.append({'op': op['op'], 'name': op.get('name', ''), 'box': op['box'], 'why': op.get('why', ''),
                         'skipped_for_colour': c['color'], 'px_changed': 0, 'px_changed_outside_box': 0,
                         'reverted_on_eye_brow_shield_px': 0, 'alpha_added_px': 0, 'alpha_removed_px': 0})
            continue
        if op['op'] == 'dered':
            # colour-invariant bow pixels of this look (as hq_hue_specks.py): the same in all eight colours
            from hq_common import COLORS, load_manifest
            hm = load_manifest()[0]['poses'][c['pose']]['bodies'][c['body']]['hair'][c['style']]
            arr = np.stack([load_rgba(hm[col]['front'])[0] for col in COLORS])
            spread = (arr[..., :3].max(0) - arr[..., :3].min(0)).max(-1)
            op['_bows'] = ndimage.binary_dilation((spread < 24 / 255) & (arr[..., 3] >= .5).all(0), iterations=op.get('bow_margin', 5))
        if op['op'] == 'seal':
            # everything under the front: published back hair (if any) + plate + undershirt, so a seam that back hair
            # already fills is left alone (and the back plane's visible pixels are not hidden)
            Bu = load_rgba(c['back'])[0][..., 3] if c['back'] else np.zeros(F.shape[:2], np.float32)
            if a.under_patch:
                Bu = np.maximum(Bu, np.asarray(Image.open(a.under_patch).convert('RGBA'))[..., 3].astype(np.float32) / 255)
            op['_under'] = 1 - (1 - Bu) * (1 - sk[..., 3]) * (1 - of[..., 3])
        if op['op'] in ('occlude', 'transplant') or op.get('behind_plates'):
            op['_plate'] = 1 - (1 - sk[..., 3]) * (1 - of[..., 3])
        if op.get('avoid_brow_px'):
            op['_brow_dist'] = ndimage.distance_transform_edt(~M['brow'])
        Fn = q8(OPS[op['op']](F, op))
        rev = shield & (np.abs(Fn - F).max(-1) > 0)
        sh_removed = np.zeros_like(rev)
        if op.get('shield_remove_only'):
            # reviewed exception: a detached hair speck lying ON the eye/brow art may be REMOVED (hair alpha only goes
            # down; the hair RGB is kept), which re-exposes the plate's own brow pixels; hair is never added there
            sh_removed = rev & (Fn[..., 3] < F[..., 3] - 1 / 255)
            Fn[sh_removed, :3] = F[sh_removed, :3]
            rev = rev & ~sh_removed
        Fn[rev] = F[rev]
        moved = 0
        attenuating = op['op'] == 'occlude' or (op['op'] in ('contour', 'transplant') and op.get('behind_plates'))
        if attenuating or behind[..., 3].any():
            if attenuating:
                # the same op with no plate: what the hair would be with nothing in front of it
                F0p = F if op['op'] == 'occlude' else q8(OPS[op['op']](F, {**op, '_plate': np.zeros_like(plate)}))
                F0p = np.where(rev[..., None], F, F0p)
            else:
                F0p = Fn
            if behind[..., 3].any():   # cuts (by this op or a later one) also cut the hair already moved behind
                cut = F0p[..., 3] < F[..., 3] - 1 / 255
                ratio = np.clip(F0p[..., 3] / np.maximum(F[..., 3], 1e-9), 0, 1)
                behind[..., 3] = np.where(cut, behind[..., 3] * ratio, behind[..., 3])
            if attenuating and op.get('to_back'):
                lost = np.clip(F0p[..., 3] - Fn[..., 3], 0, 1)
                z = lost > 1 / 255
                ia = np.where(z, Fn[..., 3] + lost, 0)
                hb = np.concatenate([F0p[..., :3], ia[..., None]], -1) * z[..., None]
                ab = behind[..., 3:]; at = hb[..., 3:]; aa = at + ab * (1 - at)
                rgb = (hb[..., :3] * at + behind[..., :3] * ab * (1 - at)) / np.maximum(aa, 1e-9)
                behind = np.concatenate([np.where(aa > 0, rgb, 0), aa], -1)
                moved = int(z.sum())
        ch = np.abs(Fn - F).max(-1) > 0
        bm = boxmask(F.shape[:2], op['box']); allbox |= bm
        rows.append({'op': op['op'], 'name': op.get('name', ''), 'box': op['box'], 'why': op.get('why', ''),
                     'px_changed': int(ch.sum()), 'px_changed_outside_box': int((ch & ~bm).sum()),
                     'reverted_on_eye_brow_shield_px': int(rev.sum()),
                     'hair_alpha_removed_on_eye_brow_shield_px': int(sh_removed.sum()),
                     'alpha_added_px': int((Fn[..., 3] > F[..., 3] + 1 / 255).sum()),
                     'alpha_removed_px': int((Fn[..., 3] < F[..., 3] - 1 / 255).sum()),
                     **({'moved_to_back_px': moved} if op.get('to_back') else {})})
        F = Fn
    behind_px = 0
    if behind[..., 3].any():
        # moved hair carries the FINAL front colour of that pixel (later recolouring ops, e.g. tone/dematte/even or a
        # transplant over it, apply to it too); its own recorded colour is kept where the final front is empty
        behind[..., :3] = np.where((F[..., 3] > 1 / 255)[..., None], F[..., :3], behind[..., :3])
    behind = q8(behind)
    if behind[..., 3].any():
        # the moved hair leaves the front: front alpha - a*(1-p) (what the attenuation had left there)
        z = behind[..., 3] > 0
        F = F.copy(); F[..., 3] = np.where(z, np.clip(F[..., 3] - behind[..., 3] * (1 - plate), 0, 1), F[..., 3]); F = q8(F)
        behind_px = int(z.sum())
    ch = np.abs(F - F0).max(-1) > 0
    prot = M['eye_core'] | M['brow_core']
    tag = f"hair-{c['style']}-{c['color']}-front-{a.revision}proto"
    img = Image.fromarray((F * 255).round().astype(np.uint8), 'RGBA')
    img.save(out / f'{tag}.png'); img.save(out / f'{tag}.webp', lossless=True, exact=True, quality=100, method=6)
    rt = np.asarray(Image.open(out / f'{tag}.webp').convert('RGBA')).astype(np.float32) / 255
    assert np.array_equal(rt, F), 'lossless WebP round trip changed the front copy'
    Image.fromarray((ch * 255).astype(np.uint8)).save(out / 'front_change_mask.png')
    if behind_px:
        Image.fromarray((behind * 255).round().astype(np.uint8), 'RGBA').save(out / 'behind_plates.png')
    qa = {'case': a.case, 'spec_entry': key, 'revision': a.revision, 'front_copy': f'{tag}.webp',
          'published_front': {'path': c['front'], 'sha256': hashlib.sha256((ROOT / c['front']).read_bytes()).hexdigest()},
          'ops': rows, 'front_px_changed': int(ch.sum()), 'front_px_changed_outside_op_boxes': int((ch & ~allbox).sum()),
          'eye_brow_core_px_under_changed_front': int((ch & prot).sum()),
          'behind_plates_px': behind_px, 'behind_plates': 'behind_plates.png' if behind_px else None,
          'alpha_added_px': int((F[..., 3] > F0[..., 3] + 1 / 255).sum()), 'alpha_removed_px': int((F[..., 3] < F0[..., 3] - 1 / 255).sum()),
          'intent': 'UNRESOLVED: no trusted contour reference; every change is proposed new art for picture-first review',
          'not_cleared': 'held v1 flags, legacy straight-edge flags, HQ-14 and HQ-19 stay held; no automated result is acceptance'}
    (out / 'FRONT_QA.json').write_text(json.dumps(qa, indent=1))
    # op sheet: before/after on white, black, magenta at 6x around each op box, plus the change mask
    B = load_rgba(c['back'])[0] if c['back'] else None
    C0 = composite(([B] if B is not None else []) + [sk, of, F0]); C1 = composite(([B] if B is not None else []) + [sk, of, F])
    tiles = []
    for r in rows:
        b = r['box']; pad = 6; bx = (b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)
        w, h = bx[2] - bx[0], bx[3] - bx[1]; k = max(3, min(8, 300 // max(w, h)))
        ims = []
        for C, bg in ((C0, 'white'), (C1, 'white'), (C0, 'black'), (C1, 'black'), (C0, 'magenta'), (C1, 'magenta')):
            ims.append(to_img(flatten(C, BACKGROUNDS[bg])).crop(bx).resize((w * k, h * k), Image.NEAREST))
        ims.append(Image.fromarray((ch * 255).astype(np.uint8)).convert('RGB').crop(bx).resize((w * k, h * k), Image.NEAREST))
        t = Image.new('RGB', (len(ims) * (w * k + 4), h * k + 18), 'white')
        for i, im in enumerate(ims):
            t.paste(im, (i * (w * k + 4), 18))
        tiles.append(label(t, f"{r['op']} {r['name']} [before|after white, before|after black, before|after magenta, changed]"))
    W = max(t.size[0] for t in tiles); Hh = sum(t.size[1] + 4 for t in tiles)
    sheet = Image.new('RGB', (W, Hh), (200, 200, 200)); y = 0
    for t in tiles:
        sheet.paste(t, (0, y)); y += t.size[1] + 4
    sheet.save(out / 'sheet_front_ops.png')
    print(json.dumps({k: qa[k] for k in ('front_px_changed', 'front_px_changed_outside_op_boxes', 'eye_brow_core_px_under_changed_front', 'alpha_added_px', 'alpha_removed_px')}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
