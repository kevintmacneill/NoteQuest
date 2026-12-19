"""Runtime crosswalk of the legacy straight-edge check (hair_check.py, PR #196 head 7745391).

The legacy checker runs on the private 1024 px sources, which are not available here. This
re-applies its straight_edges() logic UNCHANGED (same Hough parameters, same 30/40 px limits in
source pixels) to the 512 runtime layers upscaled 2x nearest, so that its 72 owner-held flags
can be crosswalked. It is a proxy, not a replay: it never clears or replaces a legacy FAIL.
"""
import numpy as np
from skimage.transform import probabilistic_hough_line

EDGE_WARN = 30  # source px, as in hair_check.py


def _outline(mask, against):
    out = np.zeros(mask.shape, bool)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        out |= mask & np.roll(np.roll(against, dy, 0), dx, 1)
    return out


def legacy_straight_edges(front_a, back_a, skin_a):
    up = lambda a: np.kron(a, np.ones((2, 2), a.dtype))
    f = up(front_a) >= 0.5
    b = up(back_a) >= 0.5 if back_a is not None else np.zeros_like(f)
    skin = up(skin_a) >= 0.5
    visible = _outline(f, ~f) | _outline(b & ~f, ~skin & ~f & ~b)
    if not visible.any():
        return []
    segs = probabilistic_hough_line(visible, threshold=10, line_length=EDGE_WARN, line_gap=1, rng=0)
    out = [(int(round(np.hypot(x1 - x0, y1 - y0))), (int(x0), int(y0)), (int(x1), int(y1))) for (x0, y0), (x1, y1) in segs]
    return sorted(out, reverse=True)
