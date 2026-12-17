#!/usr/bin/env python3
"""C-01 investigation: why does the opening metric rise when the underlap is added?

For every case (default: the 36 medium-brown ones) this rebuilds the baseline and C-01
composites exactly as hq_proposal_underlap.py does, then:
  1. checks the physical bound: the underlap is drawn BEHIND everything, so composite alpha can
     only rise (C1 >= C0 at every pixel). Any pixel where C1 < C0 is reported.
  2. splits every pixel newly counted as an "opening" into causes:
       unmasked  - it was already a leak pixel before, but hidden from opening_px because it sat
                   within 1 px of a seam pixel; the seam was removed, so it is now reported;
       near_hair - it was already a background gap before, but more than 3 px from solid hair;
                   the underlap made hair "solid" closer to it, so it now qualifies;
       enclosed  - it was not a gap before; the grown silhouette now closes around it;
       other     - anything else.
     For each newly counted pixel it records alpha before and after, so "the background shows
     more" can be told apart from "the metric now counts it".
  3. locates silhouette growth (alpha < 0.02 before, >= 0.5 after) by plate region and checks
     whether any of it lands on a pixel that was an opening before (a "lost opening").
  4. writes regional before/after crops (magenta, 6x) around the largest new-opening clusters.
Writes C01_DIAGNOSIS.json and crops/*.png to --out. Proposal investigation only: no file in
assets/ is read for writing, and the underlap is never saved as art.

    python3 -I tools/hair-qa/hq_c01_diagnose.py --out <dir> [--all] [--radius 2]
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, cases_from_manifest, load_rgba, over, write_json, to_img, flatten, BACKGROUNDS
from hq_masks import plate_masks, disk
from hq_measure import measure_case, plate_reference, gaps, SOLID
from hq_proposal_underlap import underlap, LAND
from hq_evidence import zoom, label

REGIONS = ('ear_ring_l', 'ear_ring_r', 'temple_l', 'temple_r', 'side_l', 'side_r', 'nape', 'collar', 'crown')


def opening_parts(F, B, S, O, M, ref, planes, r):
    """Recompute the pieces of hq_measure's opening metric from the same inputs."""
    C = planes['C']
    back_vis = (B[..., 3] if B is not None else np.zeros_like(F[..., 3])) * (1 - S[..., 3]) * (1 - O[..., 3]) * (1 - F[..., 3])
    hair_ok = (F[..., 3] + back_vis) >= SOLID
    near_hair = ndimage.binary_dilation(hair_ok, disk(3))
    g = (gaps(C >= 0.9, 2) & ~ref['gap2']) | (gaps(C >= 0.9, 4) & ~ref['gap4'])
    head_zone = ndimage.binary_dilation(M['head'] | M['neck'], disk(14))
    leak = planes['leak']
    opening = leak & ~ndimage.binary_dilation(planes['seam'], disk(1))
    assert int(opening.sum()) == r['opening_px'], 'opening recomputation drifted from hq_measure'
    return {'C': C, 'gap': g & head_zone, 'near_hair': near_hair, 'leak': leak, 'opening': opening, 'seam': planes['seam']}


def region_of(M, mask):
    out = {}
    rest = mask.copy()
    for n in REGIONS:
        z = mask & ndimage.binary_dilation(M[n], disk(2))
        out[n] = int(z.sum()); rest &= ~z
    out['other'] = int(rest.sum())
    return {k: v for k, v in out.items() if v}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--radius', type=int, default=2)
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--variant', choices=['c01', 'c01b', 'c01c', 'c01d'], default='c01',
                    help='c01: as proposed; c01b: underlap only where the baseline composite already has alpha >= 0.05 (no new outline); '
                         'c01c: underlap only on pixels enclosed between solid hair and solid plate (closing of their union minus the union), never the outer edge; '
                         'c01d: underlap as c01 but never within 1 px of open exterior background (keeps the outline anti-aliasing)')
    a = ap.parse_args(argv)
    out = Path(a.out); (out / 'crops').mkdir(parents=True, exist_ok=True)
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
        if a.variant == 'c01b':
            U[..., 3] *= (p0['C'] >= 0.05)
        elif a.variant == 'c01c':
            hair_solid = (F[..., 3] + (B[..., 3] if B is not None else 0) * (1 - F[..., 3])) >= 0.5
            plate_solid = (1 - (1 - sk[..., 3]) * (1 - of[..., 3])) >= 0.5
            union = hair_solid | plate_solid
            between = gaps(union, a.radius) & ndimage.binary_dilation(hair_solid, disk(a.radius)) & ndimage.binary_dilation(plate_solid, disk(a.radius))
            U[..., 3] *= between
        elif a.variant == 'c01d':
            C0 = p0['C']
            open_bg = (C0 < 0.1) & ~gaps(C0 >= 0.5, 4)
            U[..., 3] *= ~ndimage.binary_dilation(open_bg, np.ones((3, 3), bool))
        B2 = U if B is None else over(U, B)
        r1, _, p1 = measure_case(F, B2, sk, of, M, lm, ref)
        row_seam = {'seam_px_before': r0['seam_px'], 'seam_px_after': r1['seam_px'],
                    'seam_bg_energy_before': r0['seam_bg_energy'], 'seam_bg_energy_after': r1['seam_bg_energy']}
        x0 = opening_parts(F, B, sk, of, M, ref, p0, r0)
        x1 = opening_parts(F, B2, sk, of, M, ref, p1, r1)
        C0, C1 = x0['C'], x1['C']
        new = x1['opening'] & ~x0['opening']
        lost = x0['opening'] & ~x1['opening']
        cause = {
            'unmasked': new & x0['leak'],
            'near_hair': new & ~x0['leak'] & x0['gap'] & ~x0['near_hair'],
            'enclosed': new & ~x0['leak'] & ~x0['gap'],
        }
        cause['other'] = new & ~(cause['unmasked'] | cause['near_hair'] | cause['enclosed'])
        grew = (C1 >= 0.5) & (C0 < 0.02)
        # outside the baseline outline: not inside a 3 px closing of the solid baseline composite
        # (a seam or narrow gap lies inside that closing; open background beyond the outline does not)
        outline = gaps(C0 >= 0.5, 3) | (C0 >= 0.5)
        exterior = grew & ~outline
        # partial fill of a wider gap: a newly counted opening pixel touching new underlap
        partial = new & ndimage.binary_dilation(grew | ((C1 - C0) > 0.25), disk(1))
        row = {
            'id': c['id'], **row_seam,
            'opening_px_before': r0['opening_px'], 'opening_px_after': r1['opening_px'],
            'new_opening_px': int(new.sum()), 'no_longer_opening_px': int(lost.sum()),
            'new_by_cause': {kk: int(v.sum()) for kk, v in cause.items()},
            'alpha_decreased_px': int((C1 < C0 - 1e-6).sum()),
            'max_alpha_decrease': round(float(max(0.0, (C0 - C1).max())), 6),
            'new_opening_alpha_before_mean': round(float(C0[new].mean()), 3) if new.any() else None,
            'new_opening_alpha_after_mean': round(float(C1[new].mean()), 3) if new.any() else None,
            'new_opening_bg_before': round(float((1 - C0[new]).sum()), 2),
            'new_opening_bg_after': round(float((1 - C1[new]).sum()), 2),
            'all_opening_bg_before': round(float((1 - C0[x0['opening']]).sum()), 2),
            'all_opening_bg_after': round(float((1 - C1[x1['opening']]).sum()), 2),
            'silhouette_px_added': int(grew.sum()),
            'silhouette_added_by_region': region_of(M, grew),
            'silhouette_added_on_old_opening_px': int((grew & x0['opening']).sum()),
            'silhouette_added_outside_outline_px': int(exterior.sum()),
            'silhouette_added_outside_outline_by_region': region_of(M, exterior),
            'new_opening_next_to_fill_px': int(partial.sum()),
            'silhouette_added_on_old_gap_px': int((grew & x0['gap']).sum()),
            'new_opening_by_region': region_of(M, new),
        }
        rows.append(row)
        # crop around the largest cluster of newly counted openings
        if new.any():
            lab, n = ndimage.label(ndimage.binary_dilation(new, disk(3)))
            sizes = ndimage.sum(new, lab, range(1, n + 1))
            sl = ndimage.find_objects(lab)[int(np.argmax(sizes))]
            cy, cx = (sl[0].start + sl[0].stop) // 2, (sl[1].start + sl[1].stop) // 2
            box = [max(cx - 20, 0), max(cy - 20, 0), min(cx + 20, 512), min(cy + 20, 512)]
            from PIL import Image
            tiles = [label(zoom(to_img(flatten(p0['comp'], BACKGROUNDS['magenta'])), box, 6), 'baseline'),
                     label(zoom(to_img(flatten(p1['comp'], BACKGROUNDS['magenta'])), box, 6), 'C-01')]
            ov = flatten(p1['comp'], BACKGROUNDS['magenta']).copy()
            col = {'unmasked': (0, 1, 1), 'near_hair': (1, 1, 0), 'enclosed': (1, 0.5, 0), 'other': (1, 0, 0)}
            for kk, v in cause.items():
                ov[v] = col[kk]
            tiles.append(label(zoom(to_img(ov), box, 6), 'new openings: cyan unmasked, yellow near-hair, orange enclosed, red other'))
            im = Image.new('RGB', (sum(t.width for t in tiles), max(t.height for t in tiles)), 'white')
            x = 0
            for t in tiles:
                im.paste(t, (x, 0)); x += t.width
            im.save(out / 'crops' / f"{c['id'].replace('/', '__')}.png")
    tot = lambda key: sum(r[key] for r in rows)
    causes = {kk: sum(r['new_by_cause'][kk] for r in rows) for kk in ('unmasked', 'near_hair', 'enclosed', 'other')}
    summary = {
        'cases': len(rows), 'radius': a.radius, 'variant': a.variant,
        'seam_px_before': tot('seam_px_before'), 'seam_px_after': tot('seam_px_after'),
        'seam_bg_energy_before': round(tot('seam_bg_energy_before'), 1), 'seam_bg_energy_after': round(tot('seam_bg_energy_after'), 1),
        'cases_seam_bg_worse': sum(r['seam_bg_energy_after'] > r['seam_bg_energy_before'] for r in rows),
        'cases_opening_worse': sum(r['opening_px_after'] > r['opening_px_before'] for r in rows),
        'opening_px_before': tot('opening_px_before'), 'opening_px_after': tot('opening_px_after'),
        'new_opening_px': tot('new_opening_px'), 'no_longer_opening_px': tot('no_longer_opening_px'),
        'new_by_cause': causes,
        'cases_with_alpha_decrease': sum(r['alpha_decreased_px'] > 0 for r in rows),
        'max_alpha_decrease': max(r['max_alpha_decrease'] for r in rows),
        'new_opening_bg_before': round(tot('new_opening_bg_before'), 2), 'new_opening_bg_after': round(tot('new_opening_bg_after'), 2),
        'all_opening_bg_before': round(tot('all_opening_bg_before'), 2), 'all_opening_bg_after': round(tot('all_opening_bg_after'), 2),
        'cases_all_opening_bg_worse': sum(r['all_opening_bg_after'] > r['all_opening_bg_before'] + 1e-6 for r in rows),
        'silhouette_px_added': tot('silhouette_px_added'),
        'silhouette_added_on_old_opening_px': tot('silhouette_added_on_old_opening_px'),
        'silhouette_added_on_old_gap_px': tot('silhouette_added_on_old_gap_px'),
        'silhouette_added_outside_outline_px': tot('silhouette_added_outside_outline_px'),
        'cases_with_growth_outside_outline': sum(r['silhouette_added_outside_outline_px'] > 0 for r in rows),
        'new_opening_next_to_fill_px': tot('new_opening_next_to_fill_px'),
        'cases_with_new_opening_next_to_fill': sum(r['new_opening_next_to_fill_px'] > 0 for r in rows),
    }
    write_json(out / 'C01_DIAGNOSIS.json', {'summary': summary, 'cases': rows})
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
