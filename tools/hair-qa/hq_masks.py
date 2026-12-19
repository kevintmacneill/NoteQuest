"""Trusted region masks for the six skin-2 base plates.

Built ONLY from the approved base plate (skin layer) and the cream outfit layer of each
pose/body. No hair candidate is read here, so no candidate can supply its own exemption.
Every mask is written as a PNG, hashed and frozen in masks/MASKS.json before any case is
evaluated (hq_run.py refuses to run if the hashes differ).

Regions (runtime 512 px coordinates, viewer-left = smaller x):
  head, neck, crown, forehead_c/l/r, temple_l/r, brow, eye, ear_l/ear_r (visible ears),
  ear_ring_l/r, side_l/r, nape (background band beside the neck), collar, shoulder.
The style-specific *intended* hairline is not knowable from the plate; tests that need it
report raw contours and leave the intent judgement to visual review (UNRESOLVED if ambiguous).
"""
import numpy as np
from scipy import ndimage
from skimage.color import rgb2lab

from hq_common import load_rgba


def _comps(mask, minimum=1):
    lab, n = ndimage.label(mask)
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        m = lab == i
        a = int(m.sum())
        if a >= minimum:
            ys, xs = np.nonzero(m)
            out.append({'mask': m, 'area': a, 'x0': int(xs.min()), 'x1': int(xs.max()), 'y0': int(ys.min()),
                        'y1': int(ys.max()), 'cx': float(xs.mean()), 'cy': float(ys.mean())})
    return sorted(out, key=lambda c: -c['area'])


def _fit_circle(xs, ys):
    A = np.c_[2 * xs, 2 * ys, np.ones(len(xs))]
    b = xs ** 2 + ys ** 2
    (cx, cy, c), *_ = np.linalg.lstsq(A, b, rcond=None)
    return float(cx), float(cy), float(np.sqrt(c + cx * cx + cy * cy))


def disk(r):
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def plate_masks(skin_rel, outfit_rel, ears_cfg=None):
    S, _ = load_rgba(skin_rel)
    O, _ = load_rgba(outfit_rel)
    H, W = S.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    body = S[..., 3] > 0.5
    shirt = O[..., 3] > 0.5
    skinonly = body & ~shirt
    bx = np.nonzero(body.any(0))[0]
    cx0 = float(np.nonzero(body)[1].mean())
    central = np.abs(xx - cx0) < 40
    collar_y = int(np.nonzero((shirt & central).any(1))[0].min())
    above = skinonly & (yy < collar_y)
    head_neck = _comps(above, 200)[0]['mask']
    head_neck = ndimage.binary_fill_holes(head_neck)
    top = int(np.nonzero(head_neck.any(1))[0].min())

    lab = rgb2lab(S[..., :3])
    core = ndimage.binary_erosion(head_neck, disk(5))
    ref = np.median(lab[core], 0)
    dE = np.sqrt(((lab - ref) ** 2).sum(-1))
    dark = (ref[0] - lab[..., 0])
    feat = core & (dE > 22) & (dark > 12)
    comps = [c for c in _comps(feat, 12) if c['y0'] > top + 20]
    # eyes: the two largest dark features in the upper face (whites are enclosed and filled)
    eyes = sorted(comps[:2], key=lambda c: c['cx'])
    ey0 = min(e['y0'] for e in eyes)
    def over_eye(c):
        e = min(eyes, key=lambda e: abs(e['cx'] - c['cx']))
        return c['y1'] < e['y0'] + 3 and c['x1'] >= e['x0'] - 6 and c['x0'] <= e['x1'] + 6
    brows = [c for c in comps[2:] if over_eye(c) and c['area'] >= 40 and (c['x1'] - c['x0']) > 1.1 * (c['y1'] - c['y0'] + 1)]
    brows = sorted(brows[:2], key=lambda c: c['cx'])
    eye = np.zeros_like(body)
    for e in eyes:
        eye |= ndimage.binary_fill_holes(e['mask'])
    eye_hull = ndimage.binary_dilation(eye, disk(3)) & head_neck
    brow = np.zeros_like(body)
    for b in brows:
        brow |= b['mask']
    brow = ndimage.binary_dilation(brow, disk(2)) & head_neck
    brow_top = int(min(b['y0'] for b in brows))
    eye_bot = int(max(e['y1'] for e in eyes))

    # cranium circle from the silhouette rows above the brows
    pts = []
    for y in range(top, ey0 - 8):
        r = np.nonzero(head_neck[y])[0]
        if len(r):
            pts += [(r[0], y), (r[-1], y)]
    pts = np.array(pts, float)
    ccx, ccy, R = _fit_circle(pts[:, 0], pts[:, 1])
    dist = np.hypot(xx - ccx, yy - ccy)

    widths = head_neck.sum(1)
    ymax = int(np.argmax(widths[:collar_y]))
    neck_top = next((y for y in range(max(ymax, eye_bot), collar_y) if widths[y] < 0.5 * widths[ymax]), collar_y)
    head = head_neck & (yy < neck_top)  # includes the ears
    neck = head_neck & (yy >= neck_top)

    ear_l = np.zeros_like(body); ear_r = np.zeros_like(body); ears = []
    for side, dst in (('l', ear_l), ('r', ear_r)):
        e = (ears_cfg or {}).get(side)
        if not e:
            continue
        x0, y0, x1, y1 = e['box']
        ex, ey, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 0.5, (y1 - y0) / 2 + 0.5
        dst |= head_neck & (((xx - ex) / rx) ** 2 + ((yy - ey) / ry) ** 2 <= 1.0)
        ears.append({'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1})
    hh = brow_top - top
    crown = head & (yy < top + 0.30 * hh)
    fore = head & (yy >= top + 0.45 * hh) & (yy < brow_top) & (dist <= R)
    dxn = (xx - ccx) / R
    forehead_c = fore & (np.abs(dxn) < 0.33)
    forehead_l = fore & (dxn <= -0.33) & (dxn > -0.75)
    forehead_r = fore & (dxn >= 0.33) & (dxn < 0.75)
    tband = head & (yy >= top + 0.55 * hh) & (yy <= (brow_top + eye_bot) // 2) & ~ndimage.binary_dilation(ear_l | ear_r, disk(2))
    temple_l = tband & (dxn <= -0.75)
    temple_r = tband & (dxn >= 0.75)
    side = head & (yy > ey0) & (yy < neck_top) & ~ear_l & ~ear_r & ~eye_hull
    side_l = side & (dxn <= -0.55)
    side_r = side & (dxn >= 0.55)
    ring = lambda m: ndimage.binary_dilation(m, disk(6)) & ~m & ~ndimage.binary_erosion(head, disk(6))
    ear_ring_l = ring(ear_l) if ear_l.any() else ear_l
    ear_ring_r = ring(ear_r) if ear_r.any() else ear_r
    nape = ndimage.binary_dilation(neck | (head & (yy > eye_bot)), disk(10)) & ~body & (yy < collar_y + 30)
    collar = ndimage.binary_dilation(shirt & (yy < collar_y + 40), disk(2)) & (yy < collar_y + 40) & (np.abs(xx - ccx) < 1.6 * R)
    shoulder = shirt & (yy < collar_y + 70)
    eye_core = eye & head_neck
    brow_core = ndimage.binary_erosion(brow, disk(2)) | (brow & feat)
    masks = dict(eye_core=eye_core, brow_core=brow_core, head=head, neck=neck, crown=crown, forehead_c=forehead_c, forehead_l=forehead_l,
                 forehead_r=forehead_r, temple_l=temple_l, temple_r=temple_r, brow=brow, eye=eye_hull,
                 ear_l=ear_l, ear_r=ear_r, ear_ring_l=ear_ring_l, ear_ring_r=ear_ring_r, side_l=side_l,
                 side_r=side_r, nape=nape, collar=collar, shoulder=shoulder, body=body, shirt=shirt)
    lm = {'top': top, 'brow_top': brow_top, 'eye_top': int(ey0), 'eye_bottom': eye_bot, 'neck_top': int(neck_top),
          'collar_y': collar_y, 'cranium': [round(ccx, 2), round(ccy, 2), round(R, 2)],
          'brows': [[b['x0'], b['y0'], b['x1'], b['y1']] for b in brows],
          'eyes': [[e['x0'], e['y0'], e['x1'], e['y1']] for e in eyes],
          'ears': [[c['x0'], c['y0'], c['x1'], c['y1']] for c in ears],
          'skin_ref_lab': [round(float(v), 2) for v in ref],
          'head_bbox': [int(np.nonzero(head.any(0))[0].min()), top, int(np.nonzero(head.any(0))[0].max()), int(neck_top)]}
    return masks, lm
