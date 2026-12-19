"""Evidence rendering: per-case panels, magnified region crops and contact sheets.

All crops are deterministic functions of the plate landmarks, so any of the 2,016 baseline
background composites or 8,064 background/zoom views can be regenerated with hq_render.py
instead of being stored.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from hq_common import flatten, to_img, BACKGROUNDS

BOXCOL = {'seam': (255, 60, 60), 'leak': (255, 0, 0), 'over': (0, 90, 255), 'straight': (255, 140, 0), 'island': (200, 0, 200),
          'faint': (160, 0, 255), 'skin': (0, 160, 0), 'crown': (255, 0, 120), 'back': (0, 200, 200)}
try:
    FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
except OSError:
    FONT = ImageFont.load_default()


def head_box(lm, pad=26):
    x0, y0, x1, y1 = lm['head_bbox']
    return [x0 - pad, y0 - pad, x1 + pad, lm['collar_y'] + 34]


def region_boxes(lm):
    """Deterministic magnified close-up windows (runtime px) for one pose/body."""
    out = {}
    for i, e in enumerate(lm['ears']):
        side = 'ear_l' if e[0] < lm['cranium'][0] else 'ear_r'
        out[side] = [e[0] - 14, e[1] - 16, e[2] + 14, e[3] + 12]
    bx0 = min(b[0] for b in lm['brows']); bx1 = max(b[2] for b in lm['brows'])
    out['forehead'] = [bx0 - 12, lm['top'] + 8, bx1 + 12, lm['eye_top'] + 6]
    cx, cy, R = lm['cranium']
    out['nape'] = [int(cx - 1.25 * R), lm['eye_bottom'] + 6, int(cx + 1.25 * R), lm['collar_y'] + 30]
    return out


def zoom(img, box, k, smooth=False):
    c = img.crop(tuple(int(v) for v in box))
    return c.resize((c.width * k, c.height * k), Image.BILINEAR if smooth else Image.NEAREST)


def draw_boxes(im, boxes, origin, k):
    d = ImageDraw.Draw(im)
    for kind, b in boxes:
        if not b:
            continue
        col = BOXCOL.get(kind.split(':')[0].split('-')[0], (255, 0, 0))
        x0, y0, x1, y1 = [(v - o) * k for v, o in zip(b, origin * 2)]
        d.rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], outline=col, width=2)
    return im


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width, 16], fill=(255, 255, 255))
    d.text((3, 1), text, fill=(0, 0, 0), font=FONT)
    return im


def heat(F):
    """Alpha heatmap: 0 = black, partial = magenta→yellow ramp, 1 = white."""
    a = F[..., None]
    lo = np.array([1.0, 0.0, 1.0]); hi = np.array([1.0, 1.0, 0.0])
    rgb = np.where(a >= 0.98, 1.0, np.where(a <= 0.02, 0.0, lo * (1 - a) + hi * a))
    return to_img(rgb)


def panel(case, planes, boxes, lm, metrics):
    comp = planes['comp']
    hb = head_box(lm)
    k = 3
    views = []
    for bg in ('checker', 'black', 'white', 'magenta'):
        im = zoom(to_img(flatten(comp, BACKGROUNDS[bg])), hb, k)
        views.append(label(im, f'{bg} 3x'))
    ann = zoom(to_img(flatten(comp, BACKGROUNDS['cyan'])), hb, k)
    views.append(label(draw_boxes(ann, boxes, hb[:2], k), 'cyan 3x + anomalies'))
    views.append(label(zoom(heat(planes['F']), hb, k), 'front alpha heat'))
    W = sum(v.width for v in views[:3]); Hh = views[0].height
    rb = region_boxes(lm)
    closes = []
    for name, box in rb.items():
        kk = 8 if name.startswith('ear') else 5
        for bg in ('magenta', 'white'):
            im = zoom(to_img(flatten(comp, BACKGROUNDS[bg])), box, kk)
            closes.append(label(draw_boxes(im, boxes, box[:2], kk), f'{name} {bg} {kk}x'))
    rowh = max(c.height for c in closes)
    # layout: 2 rows of 3 views, then close-ups wrapped
    cw = W
    rows, cur, curw = [], [], 0
    for c in closes:
        if curw + c.width > cw and cur:
            rows.append(cur); cur, curw = [], 0
        cur.append(c); curw += c.width
    rows.append(cur)
    totalh = 2 * Hh + sum(max(c.height for c in r) for r in rows) + 40
    out = Image.new('RGB', (W, totalh), (235, 235, 235))
    d = ImageDraw.Draw(out)
    d.text((4, 4), f"{case['id']}   flags: {', '.join(sorted(set(b[0] for b in boxes))) or 'none'}", fill=(0, 0, 0), font=FONT)
    y = 24
    for i in range(2):
        x = 0
        for v in views[i * 3:(i + 1) * 3]:
            out.paste(v, (x, y)); x += v.width
        y += Hh
    y += 8
    for r in rows:
        x = 0
        for c in r:
            out.paste(c, (x, y)); x += c.width + 4
        y += max(c.height for c in r) + 4
    return out


def contact_sheet(title, items, lm, k=2, bg='cyan'):
    """items: [(color, comp, boxes)] for one style/pose; 8 colours across, two rows
    (composite on bg with anomaly boxes; composite on checker)."""
    hb = head_box(lm)
    tiles = []
    for color, comp, boxes in items:
        a = label(draw_boxes(zoom(to_img(flatten(comp, BACKGROUNDS[bg])), hb, k), boxes, hb[:2], k), color)
        b = zoom(to_img(flatten(comp, BACKGROUNDS['magenta'])), hb, k)
        tiles.append((a, b))
    tw, th = tiles[0][0].width, tiles[0][0].height
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    out = Image.new('RGB', (cols * tw, rows * 2 * th + 22), (235, 235, 235))
    ImageDraw.Draw(out).text((4, 4), title, fill=(0, 0, 0), font=FONT)
    for i, (a, b) in enumerate(tiles):
        x, y = (i % cols) * tw, 22 + (i // cols) * 2 * th
        out.paste(a, (x, y)); out.paste(b, (x, y + th))
    return out


def review_view(case, planes, boxes, lm, k=4, bg='magenta'):
    """Compact reviewer view: left = composite on bg; right = same with flagged pixels painted
    (red = contact seam, green = other opening, yellow = faint haze, orange = islands, blue = skin-coloured matte)
    and anomaly boxes."""
    hb = head_box(lm, pad=18)
    comp = planes['comp']
    base = flatten(comp, BACKGROUNDS[bg])
    mark = base.copy()
    for key, col in (('leak', (0, 255, 0)), ('seam', (255, 0, 0)), ('faint', (255, 255, 0)), ('islands', (255, 128, 0)),
                     ('matte', (0, 0, 255))):
        m = planes[key]
        mark[m] = np.array(col) / 255.0
    a = label(zoom(to_img(base), hb, k), f"{case['id']}  {bg} {k}x")
    b = label(draw_boxes(zoom(to_img(mark), hb, k), boxes, hb[:2], k), 'flagged pixels + boxes')
    out = Image.new('RGB', (a.width + b.width + 6, a.height), (235, 235, 235))
    out.paste(a, (0, 0)); out.paste(b, (a.width + 6, 0))
    return out
