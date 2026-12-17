#!/usr/bin/env python3
"""HQ-12 supplement: hair pixels the recolor left unchanged in all eight colours.

The provenance build keeps bows byte-identical by finding them by colour. Any opaque front/back
pixel whose RGB is identical across all 8 colours was not recoloured. In styles with no bow, or
outside the bow region, such pixels are recolour misses (D-07: pink/red specks on light colours).

    python3 -I tools/hair-qa/hq_recolor_invariant.py --out <dir>
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from scipy import ndimage
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import load_manifest, load_rgba, COLORS, write_json

BOW_STYLES = {'girl-ponytail', 'girl-braids', 'girl-buns'}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); a = ap.parse_args(argv)
    m, _ = load_manifest(); res = {}
    for pose, P in m['poses'].items():
        for body, B in P['bodies'].items():
            for style, cols in B['hair'].items():
                for plane in ('front', 'back'):
                    paths = [cols[c][plane] for c in COLORS]
                    if paths[0] is None:
                        continue
                    arr = np.stack([load_rgba(p)[0] for p in paths])
                    op = (arr[..., 3] >= 0.5).all(0)
                    # lossy WebP perturbs every file, so "unchanged" = spread across the 8 colours < 24/255,
                    # while true recolouring (black..platinum) moves a pixel by > 100/255
                    spread = arr[..., :3].max(0) - arr[..., :3].min(0)
                    same = (spread.max(-1) < 24 / 255) & op
                    lab, n = ndimage.label(same, np.ones((3, 3)))
                    sizes = ndimage.sum(same, lab, range(1, n + 1)) if n else []
                    big = int(max(sizes)) if n else 0
                    small = [ndimage.find_objects(lab)[i] for i, s in enumerate(sizes) if s < 150]
                    boxes = [[sl[1].start, sl[0].start, sl[1].stop, sl[0].stop] for sl in small]
                    res[f'{pose}/{body}/{style}/{plane}'] = {'invariant_px': int(same.sum()), 'components': int(n),
                        'largest_component_px': big, 'small_components_lt150px': len(small),
                        'small_component_px': int(sum(s for s in sizes if s < 150)) if n else 0,
                        'has_bow': style in BOW_STYLES, 'small_boxes': boxes[:20]}
    write_json(Path(a.out) / 'RECOLOR_INVARIANT.json', res)
    for k, v in res.items():
        if v['invariant_px']:
            print(f"{k:38} invariant {v['invariant_px']:5}  comps {v['components']:3}  largest {v['largest_component_px']:5}  small(<150px) {v['small_components_lt150px']:3} = {v['small_component_px']}px  bow-style {v['has_bow']}")


if __name__ == '__main__':
    sys.exit(main())
