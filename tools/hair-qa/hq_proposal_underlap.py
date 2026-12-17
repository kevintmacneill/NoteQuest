#!/usr/bin/env python3
"""CORRECTION CANDIDATE C-01 (proposal only, nothing published or written to assets/).

Defect D-01: hair and the base plate meet edge-to-edge. Both edges are anti-aliased, so where
they abut the composite alpha is ~1-(1-a_hair)(1-a_skin) < 1 and the page background shows
through as a 1-2 px seam (ears, jaw, far temple, neck).

Candidate: an 'underlap' plane drawn FIRST (behind back hair and the plate): the visible hair
grown by <= R px with its own nearest colour, kept only where the plate is not opaque and within
R px of the plate silhouette. It fills the seam from behind; it cannot cover skin or face, cannot
change any approved pixel that was already opaque, and needs no edit to approved originals.

    python3 -I tools/hair-qa/hq_proposal_underlap.py --out <dir> [--radius 2] [--all]
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, cases_from_manifest, load_rgba, over, write_json, to_img, flatten, BACKGROUNDS
from hq_masks import plate_masks, disk
from hq_measure import measure_case, plate_reference
from hq_evidence import zoom, label

LAND = json.loads((Path(__file__).resolve().parent / 'plate_landmarks_v1.json').read_text())


def underlap(F, B, S, O, R=2):
    hair = F if B is None else over(B, F)
    a = hair[..., 3]
    plate_a = 1 - (1 - S[..., 3]) * (1 - O[..., 3])
    # nearest-hair colour by normalised convolution over solid hair
    w = (a >= 0.5).astype(np.float32)
    k = disk(R + 1).astype(np.float32)
    num = np.stack([ndimage.convolve(hair[..., i] * w, k, mode='constant') for i in range(3)], -1)
    den = ndimage.convolve(w, k, mode='constant')[..., None]
    rgb = np.where(den > 0, num / np.maximum(den, 1e-6), 0)
    grown = ndimage.grey_dilation(np.where(a >= 0.5, 1.0, 0.0), footprint=disk(R))
    near_plate = ndimage.distance_transform_edt(~(plate_a >= 0.5)) <= R
    ua = np.where((grown > 0) & near_plate & (plate_a < 0.98) & (den[..., 0] > 0), 1.0, 0.0).astype(np.float32)
    return np.concatenate([rgb, ua[..., None]], -1)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--radius', type=int, default=2)
    ap.add_argument('--all', action='store_true'); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    m, _ = load_manifest()
    cases = [c for c in cases_from_manifest(m) if a.all or c['color'] == 'hc-brown']
    cache, rows = {}, []
    for c in cases:
        k = (c['pose'], c['body'])
        if k not in cache:
            b = m['poses'][c['pose']]['bodies'][c['body']]
            M, lm = plate_masks(b['skin']['skin-2'], b['outfit']['of-cream'], LAND['ears'][f'{k[0]}/{k[1]}'])
            sk, _ = load_rgba(b['skin']['skin-2']); of, _ = load_rgba(b['outfit']['of-cream'])
            cache[k] = (M, lm, sk, of, plate_reference(sk, of))
        M, lm, sk, of, ref = cache[k]
        F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
        r0, _, p0 = measure_case(F, B, sk, of, M, lm, ref)
        U = underlap(F, B, sk, of, a.radius)
        B2 = U if B is None else over(U, B)
        r1, _, p1 = measure_case(F, B2, sk, of, M, lm, ref)
        # guard: nothing that was opaque in the approved composite may change
        changed_opaque = int(((p0['C'] >= 0.999) & (np.abs(p1['comp'] - p0['comp']).max(-1) > 1 / 255)).sum())
        grew = int(((p1['C'] >= 0.5) & (p0['C'] < 0.02)).sum())
        rows.append({'id': c['id'], 'seam_px_before': r0['seam_px'], 'seam_px_after': r1['seam_px'],
                     'seam_bg_energy_before': r0['seam_bg_energy'], 'seam_bg_energy_after': r1['seam_bg_energy'],
                     'opening_px_before': r0['opening_px'], 'opening_px_after': r1['opening_px'],
                     'approved_opaque_px_changed': changed_opaque, 'silhouette_px_added': grew})
        if c['color'] == 'hc-brown' and c['id'] in ('girl/girl-ponytail/wave/hc-brown', 'boy/boy-wavy/front/hc-brown', 'girl/girl-curly/walk/hc-brown', 'boy/boy-short/walk/hc-brown'):
            hb = [lm['head_bbox'][0] - 16, lm['head_bbox'][1] - 10, lm['head_bbox'][2] + 16, lm['collar_y'] + 10]
            tiles = []
            for bg in ('magenta', 'white'):
                for nm, comp in (('baseline', p0['comp']), ('C-01 underlap', p1['comp'])):
                    tiles.append(label(zoom(to_img(flatten(comp, BACKGROUNDS[bg])), hb, 3), f'{nm} {bg} 3x'))
            from PIL import Image
            W = sum(t.width for t in tiles[:2]); H = tiles[0].height
            im = Image.new('RGB', (W, 2 * H), 'white')
            for i, t in enumerate(tiles):
                im.paste(t, ((i % 2) * t.width, (i // 2) * H))
            im.save(out / f"before-after__{c['id'].replace('/', '__')}.png")
    tot = lambda k: sum(r[k] for r in rows)
    summary = {'radius': a.radius, 'cases': len(rows), 'seam_px_before': tot('seam_px_before'), 'seam_px_after': tot('seam_px_after'),
               'seam_bg_energy_before': round(tot('seam_bg_energy_before'), 1), 'seam_bg_energy_after': round(tot('seam_bg_energy_after'), 1),
               'approved_opaque_px_changed': tot('approved_opaque_px_changed'), 'silhouette_px_added_total': tot('silhouette_px_added'),
               'status': 'PROPOSAL ONLY - needs picture-first owner art approval and full 288 re-QA before any use'}
    write_json(out / 'C-01_UNDERLAP_RESULTS.json', {'summary': summary, 'cases': rows})
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    sys.exit(main())
