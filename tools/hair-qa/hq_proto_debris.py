#!/usr/bin/env python3
"""Local strand-end cleanup PROTOTYPE (private, reversible): proposed new contour art for picture-first review.

Inside one box only, on a COPY of the published front layer: hair pixels that are not within 1 px of the
morphologically opened solid hair (thin slivers and broken strand fragments less than ~3 px thick) are
removed, so the strand ends on the opened solid contour with its own 1 px anti-aliased rim. Nothing is
filled; open background stays open. The published layer is never changed; outputs go to --out only.

    python3 -I tools/hair-qa/hq_proto_debris.py --case <id> --box x0 y0 x1 y1 --out <dir> [--back <r2 back layer png>]
"""
import argparse, hashlib, json, sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import ROOT, cases_from_manifest, load_rgba, composite, flatten, to_img, BACKGROUNDS, write_json
from hq_masks import disk
from hq_v2 import Ctx, run_case, REGIONS
from hq_evidence import zoom, label


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--case', required=True); ap.add_argument('--box', type=int, nargs=4, required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--back')
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ctx = Ctx(); c = next(x for x in cases_from_manifest(ctx.m) if x['id'] == a.case)
    M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
    F, _ = load_rgba(c['front'])
    B = np.asarray(Image.open(a.back).convert('RGBA')).astype(np.float32) / 255 if a.back else (load_rgba(c['back'])[0] if c['back'] else None)
    x0, y0, x1, y1 = a.box
    box = np.zeros(F.shape[:2], bool); box[y0:y1, x0:x1] = True
    solid = F[..., 3] >= 0.5
    opened = ndimage.binary_opening(solid, disk(1))
    keep = ndimage.binary_dilation(opened, np.ones((3, 3), bool))
    remove = box & (F[..., 3] > 0) & ~keep
    F2 = F.copy(); F2[..., 3][remove] = 0; F2[..., :3][remove] = 0
    F2 = (np.round(F2 * 255) / 255).astype(np.float32)
    name = f"hair-{c['style']}-{c['color']}-front-debrisproto"
    Image.fromarray((F2 * 255).round().astype(np.uint8), 'RGBA').save(out / f'{name}.png')
    Image.fromarray((F2 * 255).round().astype(np.uint8), 'RGBA').save(out / f'{name}.webp', lossless=True, exact=True, quality=100, method=6)
    Image.fromarray((remove * 255).astype(np.uint8)).save(out / 'removed_mask.png')
    b = run_case(ctx, c, F, B); t = run_case(ctx, c, F2, B)
    before = composite(([B] if B is not None else []) + [sk, of, F]); after = composite(([B] if B is not None else []) + [sk, of, F2])
    pm = lambda x: np.concatenate([x[..., :3] * x[..., 3:], x[..., 3:]], -1)
    changed = np.abs(pm(after) - pm(before)).max(-1) > 0.5 / 255
    reg = lambda r, k: {n: r[f'v2_{k}_px_{n}'] for n in list(REGIONS) + ['other'] if r[f'v2_{k}_px_{n}']}
    qa = {'case': c['id'], 'box': a.box, 'kind': 'strand-end cleanup (proposed new contour art)',
          'published_front_sha256': hashlib.sha256((ROOT / c['front']).read_bytes()).hexdigest(),
          'removed_px': int(remove.sum()), 'removed_alpha_sum': round(float(F[..., 3][remove].sum()), 2),
          'removed_max_alpha': round(float(F[..., 3][remove].max()), 2) if remove.any() else 0,
          'changed_outside_box': int((changed & ~box).sum()), 'pixels_changed': int(changed.sum()),
          'v1': {'before': b[1], 'after': t[1]}, 'v2': {'before': b[3], 'after': t[3], 'why_after': t[4],
          'defect_before': reg(b[2], 'defect'), 'defect_after': reg(t[2], 'defect'), 'intent_before': reg(b[2], 'intent'), 'intent_after': reg(t[2], 'intent')},
          'intent': 'UNRESOLVED: proposed new contour art; picture-first review required'}
    write_json(out / 'DEBRIS_QA.json', qa)
    bx = [x0 - 6, y0 - 6, x1 + 6, y1 + 6]; k = max(3, 360 // (bx[2] - bx[0]))
    rows = [[label(zoom(to_img(flatten(before, BACKGROUNDS[g])), bx, k), f'BEFORE {g} {bx}'), label(zoom(to_img(flatten(after, BACKGROUNDS[g])), bx, k), f'AFTER {g}'),
             label(zoom(to_img(np.stack([remove.astype(np.float32)] * 3, -1)), bx, k), f'removed {int(remove.sum())} px')] for g in ('white', 'black', 'magenta', 'checker')]
    W = sum(x.width for x in rows[0]); H = sum(r[0].height for r in rows)
    im = Image.new('RGB', (W, H), 'white'); y = 0
    for r in rows:
        x = 0
        for tl in r:
            im.paste(tl, (x, y)); x += tl.width
        y += r[0].height
    im.save(out / 'sheet_debris.png')
    print(json.dumps({k: qa[k] for k in ('removed_px', 'removed_alpha_sum', 'removed_max_alpha', 'pixels_changed', 'changed_outside_box')}))
    print('v2', b[3], '->', t[3], qa['v2']['defect_after'], qa['v2']['intent_after'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
