#!/usr/bin/env python3
"""Hair candidate checker for NoteQuest avatar art.

Runs on a private hair candidate folder (never committed) laid out like the art pipeline's
sources:

    <candidate>/SRC/<pose>/<body>/skin/<skin>.png        approved base (any one skin tone)
    <candidate>/SRC/<pose>/<body>/scalp.png              approved scalp mask
    <candidate>/SRC/<pose>/<body>/hair/<style>/<color>.front.png
    <candidate>/SRC/<pose>/<body>/hair/<style>/<color>.back.png   (required where BACK_REQUIRED says)
    <candidate>/rig.candidate.json  (or rig.json, or --rig)  zones in canvas px + sourceSize

The scope is explicit. By default it is the full catalog: 3 poses x 2 bodies x 6 styles x 8
colors = 288 combinations, and every one must be present (a front plane always, and a back plane
where BACK_REQUIRED lists it). --poses/--bodies/--styles/--colors narrow the scope; whatever is
in scope must be covered exactly. A file or folder with an ID outside the catalog is a file
problem; known IDs outside the scope are ignored. An empty scope or zero checked combinations
can never pass.

Scalp coverage is judged on what a viewer sees: the back plane is drawn behind the body, so it
only counts where the skin plate is transparent. Scalp masks must be non-empty, the source size,
and lie on the skin plate. A candidate also can't bring its own base: each pose/body's scalp mask
and skin plate must hash to the trusted approved values (--approved, by default the committed
AVATAR_PUBLISHED_SRC_MANIFEST), so a shrunken mask or a see-through head can't make bald hair pass.

Exceptions fail closed. Nothing in the candidate can waive a check: a candidate's own
SRC/overrides.json is ignored (and noted). An exception applies only when both trusted inputs
are given from outside the candidate folder:
  --exempt    {"scalpExempt"|"edgeExempt": {"<pose>/<body>/<style>": "non-empty reason"}}
  --approved  {"<pose>/<body>/<path under SRC>": "sha256"} for the approved art
              (default: coordination/design/AVATAR_PUBLISHED_SRC_MANIFEST_2026-11-28.json)
and only for a combination whose front plane, back plane, scalp mask and skin plate all hash
to the approved values. Then the bald-scalp or straight-edge FAIL becomes a warning that names
the exception; the measured value and every other check stay. A listed exception whose art
does not match keeps its FAIL and says why.

It writes report.json, report.md and one review sheet per style (8 colors across, poses down,
zoomed on the head, with flagged spots outlined) and exits 1 if anything FAILs.

FAIL (reliable):  missing/mismatched files, bald scalp > 1%, a straight visible edge
                  >= 40 px (a ruler-straight cut), a color drawn a different size/shape from the
                  rest of its style (overlap < 0.80), a color that drifts from the same color
                  in the other styles (delta E > 12), two colors in a style that look alike
                  (delta E < 6).
WARN (look at the outlined spot): straight edge 30-39 px, overlap 0.80-0.88, background gap
                  between hair and head, flat painted patch, grey patch.

Usage: python tools/avatar-art/hair_check.py <candidate> --out <dir> [--rig rig.json]
           [--poses front,...] [--bodies girl,...] [--styles girl-bob,...] [--colors hc-brown,...]
           [--exempt exemptions.json --approved approved-src-sha256.json]

--colors (and the other scope flags) limit the batch, for example to one color at a time. Every
quality check still runs on what is in scope.
Needs: pillow numpy scipy scikit-image
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from skimage.color import rgb2hsv, rgb2lab
from skimage.transform import probabilistic_hough_line

POSES = ('front', 'wave', 'walk')
BODIES = ('boy', 'girl')
STYLES = {'boy': ('boy-buzz', 'boy-curly', 'boy-short', 'boy-side', 'boy-spiky', 'boy-wavy'),
          'girl': ('girl-bob', 'girl-braids', 'girl-buns', 'girl-curly', 'girl-long', 'girl-ponytail')}
# Styles whose approved art (2026-11-28) has a back plane in that pose; a back is required there
# for every color. A back plane anywhere else is optional and checked when present.
BACK_REQUIRED = {('front', 'girl', 'girl-ponytail'), ('front', 'girl', 'girl-buns'),
                 ('wave', 'girl', 'girl-ponytail'), ('walk', 'girl', 'girl-buns')}
SCALP_OFF_SKIN = 0.5           # % of a scalp mask allowed off the opaque skin plate
COLORS = ('hc-black', 'hc-darkbrown', 'hc-brown', 'hc-lightbrown', 'hc-auburn', 'hc-ginger', 'hc-blonde', 'hc-platinum')
SCALP_TOLERANCE = 1.0          # % of the scalp mask that may show
EDGE_FAIL, EDGE_WARN = 40, 30  # straight visible edge length, source px (1024 canvas)
IOU_FAIL, IOU_WARN = 0.80, 0.88
DRIFT_FAIL = 12.0              # delta E (CIE76) from the same color's median across styles
ALIKE_FAIL = 6.0               # delta E between two colors of one style
GAP_WARN, FLAT_WARN, GREY_WARN = 300, 300, 150   # component sizes, px


def rgba(path):
    return np.asarray(Image.open(path).convert('RGBA'))


def outline(mask, against):
    """Pixels of mask that touch a pixel of `against` (4-neighbourhood)."""
    out = np.zeros(mask.shape, bool)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        out |= mask & np.roll(np.roll(against, dy, 0), dx, 1)
    return out


def straight_edges(front_a, back_a, skin):
    """Straight segments on the hair edges a viewer can see: front-plane edges against skin
    or background, and back-plane edges against background. Returns [(length, (x0,y0), (x1,y1))]."""
    f, b = front_a >= 128, back_a >= 128
    visible = outline(f, ~f) | outline(b & ~f, ~skin & ~f & ~b)
    if not visible.any():
        return []
    segs = probabilistic_hough_line(visible, threshold=10, line_length=EDGE_WARN, line_gap=1, rng=0)
    out = [(int(round(np.hypot(x1 - x0, y1 - y0))), (int(x0), int(y0)), (int(x1), int(y1))) for (x0, y0), (x1, y1) in segs]
    return sorted(out, reverse=True)


def components(mask, minimum):
    lab, n = ndimage.label(mask)
    if not n:
        return []
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        size = int((lab[sl] == i).sum())
        if size >= minimum:
            out.append((size, [sl[1].start, sl[0].start, sl[1].stop, sl[0].stop]))
    return sorted(out, reverse=True)


def check_combo(front, back, skin_a, scalp_a, head_zone, color, exempt=None):
    """All per-combination checks. Arrays are RGBA uint8 at source size. `exempt` maps an
    exception kind ('scalp', 'edge') to its verified exception key for this combination (run()
    only passes exceptions whose art matched the approved hashes). Returns a dict."""
    exempt = exempt or {}
    skin = skin_a[..., 3] >= 128
    fa = front[..., 3]
    ba = back[..., 3] if back is not None else np.zeros_like(fa)
    hair = (fa >= 128) | (ba >= 128)
    r = {'fail': [], 'warn': [], 'spots': []}

    # What a viewer sees: back plane, then the body, then the front plane (write_sheets order).
    # The back plane is hidden wherever the skin plate is opaque, so it can't cover scalp there.
    visible = (fa >= 128) | ((ba >= 128) & ~skin)
    scalp = scalp_a[..., 3] >= 128
    if not scalp.any():
        raise ValueError('empty scalp mask')   # run() rejects these before any combo is checked
    bare = scalp & ~visible
    bald = 100.0 * bare.sum() / scalp.sum()
    r['bald_pct'] = round(float(bald), 2)
    if bald > SCALP_TOLERANCE:
        ys, xs = np.nonzero(bare)
        box = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        if 'scalp' not in exempt:
            r['fail'].append(f'bald scalp {bald:.1f}%')
            r['spots'].append(('fail', box))
        else:
            r['warn'].append(f'bald scalp {bald:.1f}% (approved exception: {exempt["scalp"]})')
            r['spots'].append(('warn', box))

    segs = straight_edges(fa, ba, skin)
    r['longest_edge'] = segs[0][0] if segs else 0
    for length, p0, p1 in segs:
        level = 'fail' if length >= EDGE_FAIL else 'warn'
        box = [min(p0[0], p1[0]) - 6, min(p0[1], p1[1]) - 6, max(p0[0], p1[0]) + 6, max(p0[1], p1[1]) + 6]
        r['spots'].append((level, box))
    if segs and segs[0][0] >= EDGE_FAIL and 'edge' in exempt:
        r['warn'].append(f'straight cut edge {segs[0][0]} px at {segs[0][1]}-{segs[0][2]} (approved exception: {exempt["edge"]})')
    elif segs and segs[0][0] >= EDGE_FAIL:
        r['fail'].append(f'straight cut edge {segs[0][0]} px at {segs[0][1]}-{segs[0][2]}')
    elif segs:
        r['warn'].append(f'straightish edge {segs[0][0]} px at {segs[0][1]}-{segs[0][2]}')

    x0, y0, x1, y1 = head_zone
    zone = np.zeros(skin.shape, bool); zone[y0:y1, x0:x1] = True
    bg = ~skin & ~hair
    near = (ndimage.distance_transform_edt(~skin) <= 6) & (ndimage.distance_transform_edt(~hair) <= 6)
    gaps = components(bg & near & zone, GAP_WARN)
    if gaps:
        r['warn'].append(f'background gap between hair and head ({gaps[0][0]} px)')
        r['spots'] += [('warn', g[1]) for g in gaps]

    seen = np.where((fa >= 128)[..., None], front[..., :3], back[..., :3] if back is not None else front[..., :3]).astype(float)
    solid = (fa >= 250) | ((ba >= 250) & ~skin)
    inner = ndimage.binary_erosion(solid, iterations=5)
    lum = seen.mean(-1)
    m, m2 = ndimage.uniform_filter(lum, 9), ndimage.uniform_filter(lum * lum, 9)
    flat = components(inner & (np.sqrt(np.maximum(m2 - m * m, 0)) < 2.5) & (lum > 60), FLAT_WARN)
    if flat:
        r['warn'].append(f'flat painted patch ({flat[0][0]} px)')
        r['spots'] += [('warn', f[1]) for f in flat]
    if color != 'hc-platinum':
        hsv = rgb2hsv(seen / 255.0)
        grey = components(solid & (hsv[..., 1] < 0.12) & (hsv[..., 2] > 0.45), GREY_WARN)
        if grey:
            r['warn'].append(f'grey patch ({grey[0][0]} px)')
            r['spots'] += [('warn', g[1]) for g in grey]

    op = solid & (fa >= 128) | (solid & ~skin)
    px = seen[op] if op.any() else seen[hair]
    r['lab'] = [round(float(v), 2) for v in np.median(rgb2lab((px / 255.0)[None, :, :])[0], 0)] if len(px) else None
    r['_mask'] = hair
    return r


def iou(a, b):
    return float((a & b).sum()) / max(float((a | b).sum()), 1.0)


def size_consistency(masks):
    """masks: {color: bool array}. Reference = the color that overlaps the others best.
    Returns (reference, {color: overlap with reference})."""
    cols = list(masks)
    if len(cols) < 2:
        return (cols[0] if cols else None), {}
    ref = max(cols, key=lambda c: np.mean([iou(masks[c], masks[o]) for o in cols if o != c]))
    return ref, {c: round(iou(masks[ref], masks[c]), 3) for c in cols if c != ref}


def delta_e(a, b):
    return float(np.linalg.norm(np.asarray(a) - np.asarray(b)))


def load_rig(root, rig_path=None):
    for p in ([Path(rig_path)] if rig_path else [root / 'rig.candidate.json', root / 'rig.json']):
        if p.exists():
            rig = json.loads(p.read_text())
            size = int(rig.get('sourceSize', rig['canvas']))
            k = size / rig['canvas']
            return {n: [int(round(v * k)) for v in z] for n, z in rig['zones'].items()}, size
    raise SystemExit('no rig: pass --rig or include rig.candidate.json / rig.json')


def find_skin(body_dir):
    skins = sorted((body_dir / 'skin').glob('*.png'))
    if not skins:
        raise SystemExit(f'no approved base under {body_dir}/skin')
    pref = [s for s in skins if s.stem == 'skin-2']
    return (pref or skins)[0]


def pick(flag, given, allowed):
    """Validate one scope flag against the catalog (None = all)."""
    if given is None:
        return tuple(allowed)
    unknown = sorted(set(given) - set(allowed))
    chosen = tuple(x for x in allowed if x in given)
    if unknown or not chosen:
        raise SystemExit(f'unknown --{flag} {unknown or list(given)}; use IDs from {list(allowed)}')
    return chosen


def expected_scope(poses=None, bodies=None, styles=None, colors=None):
    """The exact (pose, body, style, color) set that must be present, from the catalog."""
    all_styles = [st for b in BODIES for st in STYLES[b]]
    P, B = pick('poses', poses, POSES), pick('bodies', bodies, BODIES)
    S, C = pick('styles', styles, all_styles), pick('colors', colors, COLORS)
    scope = {(p, b, st, c) for p in P for b in B for st in STYLES[b] if st in S for c in C}
    if not scope:
        raise SystemExit(f'empty scope: --styles {list(S)} has no style for --bodies {list(B)}')
    return scope, C


EXEMPT_KINDS = {'scalpExempt': 'scalp', 'edgeExempt': 'edge'}
DEFAULT_APPROVED = Path(__file__).resolve().parents[2] / 'coordination/design/AVATAR_PUBLISHED_SRC_MANIFEST_2026-11-28.json'


def trusted_input(root, path, flag):
    """A trusted input must exist and live outside the candidate folder."""
    p = Path(path).resolve()
    if not p.is_file():
        raise SystemExit(f'--{flag}: no file at {path}')
    if p == root.resolve() or root.resolve() in p.parents:
        raise SystemExit(f'--{flag}: {path} is inside the candidate; exceptions must come from outside it')
    return p


def load_exceptions(root, exempt_path=None, approved_path=None):
    """({kind: {pose/body/style: reason}}, {SRC-relative path: sha256}). Fails closed: nothing is
    read from the candidate. The approved hashes are always loaded (default: the committed
    manifest); they pin the base each candidate is checked on, and bind any exception."""
    approved = json.loads(trusted_input(root, approved_path or DEFAULT_APPROVED, 'approved').read_text())
    raw = json.loads(trusted_input(root, exempt_path, 'exempt').read_text()) if exempt_path else {}
    unknown = sorted(set(raw) - set(EXEMPT_KINDS))
    if unknown:
        raise SystemExit(f'--exempt: unknown sections {unknown}; use {sorted(EXEMPT_KINDS)}')
    if not isinstance(approved, dict) or not approved or not all(
            isinstance(v, str) and len(v) == 64 for v in approved.values()):
        raise SystemExit('--approved: expected {"<pose>/<body>/<path>": "<sha256>"}')
    return {EXEMPT_KINDS[k]: v for k, v in raw.items()}, approved


def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(root, out, rig_path=None, colors=None, poses=None, bodies=None, styles=None, exempt_path=None,
        approved_path=None):
    root, out = Path(root), Path(out)
    scope, expected = expected_scope(poses, bodies, styles, colors)
    src = root / 'SRC'
    zones, size = load_rig(root, rig_path)
    head = zones['head']
    exceptions, approved = load_exceptions(root, exempt_path, approved_path)
    results, structural, notes = {}, [], []
    if (src / 'overrides.json').exists():
        notes.append('SRC/overrides.json ignored: a candidate cannot grant its own exceptions (use --exempt/--approved)')
    known_pb = {(p, b) for p in POSES for b in BODIES}
    valid = {}
    for kind, table in sorted(exceptions.items()):
        valid[kind] = {}
        for key, reason in sorted(table.items()):
            pose, body, style = (key.split('/') + ['', '', ''])[:3]
            if (pose, body) not in known_pb or style not in STYLES.get(body, ()) or key.count('/') != 2:
                structural.append(f'--exempt {kind}: unknown key {key!r}')
            elif not isinstance(reason, str) or not reason.strip():
                structural.append(f'--exempt {kind}: {key} has no reason')
            else:
                valid[kind][key] = reason.strip()

    def verified(pose, body, style, color, files):
        """Exceptions for this combination whose art matches the approved hashes, plus refusals."""
        key = f'{pose}/{body}/{style}'
        kinds = [k for k in sorted(valid) if key in valid[k]]
        if not kinds:
            return {}, None
        for f in files:
            rel = f.relative_to(src).as_posix()
            if rel not in approved:
                return {}, f'exception {key} not applied: {rel} is not in the approved art'
            if sha256(f) != approved[rel]:
                return {}, f'exception {key} not applied: {rel} differs from the approved hash'
        expect_back = f'{pose}/{body}/hair/{style}/{color}.back.png'
        if expect_back in approved and not any(f.relative_to(src).as_posix() == expect_back for f in files):
            return {}, f'exception {key} not applied: the approved back plane is missing'
        return {k: key for k in kinds}, None

    # Unexpected IDs anywhere in SRC are file problems, in or out of scope.
    if src.is_dir():
        for pd in sorted(src.iterdir()):
            if pd.is_dir() and pd.name not in POSES and pd.name != 'swatches':
                structural.append(f'unexpected pose folder SRC/{pd.name}')
        for pose in POSES:
            for bd in sorted(p for p in (src / pose).glob('*') if p.is_dir()):
                if bd.name not in BODIES:
                    structural.append(f'unexpected body folder SRC/{pose}/{bd.name}'); continue
                for sd in sorted((bd / 'hair').glob('*')):
                    if not sd.is_dir() or sd.name not in STYLES[bd.name]:
                        structural.append(f'unexpected hair style SRC/{pose}/{bd.name}/hair/{sd.name}'); continue
                    for f in sorted(sd.iterdir()):
                        parts = f.name.split('.')
                        if len(parts) != 3 or parts[0] not in COLORS or parts[1] not in ('front', 'back') or parts[2] != 'png':
                            structural.append(f'unexpected hair file SRC/{pose}/{bd.name}/hair/{sd.name}/{f.name}')
    else:
        structural.append(f'no SRC folder under {root}')

    def sized(img, label):
        if img.shape[:2] != (size, size):
            structural.append(f'{label}: {img.shape[1]}x{img.shape[0]}, rig sourceSize is {size}x{size}')
            return False
        return True

    for pose, body in sorted({(p, b) for p, b, _, _ in scope}):
        body_dir = src / pose / body
        combos = sorted(k for k in scope if k[:2] == (pose, body))
        skins = sorted((body_dir / 'skin').glob('*.png'))
        scalp_p = body_dir / 'scalp.png'
        if not skins:
            structural.append(f'{pose}/{body}: no approved base under skin/ ({len(combos)} combinations unchecked)'); continue
        if not scalp_p.exists():
            structural.append(f'{pose}/{body}: missing scalp.png ({len(combos)} combinations unchecked)'); continue
        skin_a, scalp_a = rgba(find_skin(body_dir)), rgba(scalp_p)
        if not (sized(skin_a, f'{pose}/{body} skin') & sized(scalp_a, f'{pose}/{body}/scalp.png')):
            continue
        scalp, skin = scalp_a[..., 3] >= 128, skin_a[..., 3] >= 128
        if not scalp.any():
            structural.append(f'{pose}/{body}/scalp.png: scalp mask is empty ({len(combos)} combinations unchecked)'); continue
        off = 100.0 * (scalp & ~skin).sum() / scalp.sum()
        if off > SCALP_OFF_SKIN:
            structural.append(f'{pose}/{body}/scalp.png: {off:.1f}% of the mask is off the skin plate, so it is not a scalp mask'); continue
        untrusted = [f.relative_to(src).as_posix() for f in (scalp_p, find_skin(body_dir))
                     if approved.get(f.relative_to(src).as_posix()) != sha256(f)]
        if untrusted:
            structural.append(f'{pose}/{body}: {", ".join(untrusted)} not the approved base (hash mismatch or not in '
                              f'--approved); {len(combos)} combinations unchecked'); continue
        for _, _, style, color in combos:
            key = f'{body}/{style}/{pose}/{color}'
            fp = body_dir / 'hair' / style / f'{color}.front.png'
            bp = fp.with_name(color + '.back.png')
            need_back = (pose, body, style) in BACK_REQUIRED
            if not fp.exists():
                structural.append(f'{key}: missing front plane' + (' (back alone can\'t be checked)' if bp.exists() else '')); continue
            if need_back and not bp.exists():
                structural.append(f'{key}: missing back plane (required for {pose}/{body}/{style})'); continue
            front = rgba(fp)
            back = rgba(bp) if bp.exists() else None
            if not sized(front, f'{key} front') or (back is not None and not sized(back, f'{key} back')):
                continue
            if not (front[..., 3] >= 128).any():
                structural.append(f'{key}: front plane is empty'); continue
            if need_back and not (back[..., 3] >= 128).any():
                structural.append(f'{key}: back plane is empty'); continue
            files = [fp, scalp_p, find_skin(body_dir)] + ([bp] if back is not None else [])
            ok_ex, refused = verified(pose, body, style, color, files)
            r = results[key] = check_combo(front, back, skin_a, scalp_a, head, color, ok_ex)
            if ok_ex:
                r['exceptions'] = ok_ex
            if refused:
                r['exception_refused'] = refused
                r['fail'] = [f'{f} ({refused})' for f in r['fail']]

    if len(results) != len(scope):
        structural.append(f'checked {len(results)} of {len(scope)} combinations in scope')

    # Size consistency per body/style/pose, and color checks.
    groups = {}
    for key, r in results.items():
        body, style, pose, color = key.split('/')
        groups.setdefault((body, style, pose), {})[color] = r
    for (body, style, pose), cols in groups.items():
        ref, ov = size_consistency({c: r['_mask'] for c, r in cols.items()})
        for c, v in ov.items():
            cols[c]['overlap_with_ref'] = v
            if v < IOU_FAIL:
                cols[c]['fail'].append(f'different size/shape from {ref} (overlap {v:.2f})')
            elif v < IOU_WARN:
                cols[c]['warn'].append(f'size/shape differs a little from {ref} (overlap {v:.2f})')
        for i, a in enumerate(COLORS):
            for b in COLORS[i + 1:]:
                if a in cols and b in cols and cols[a]['lab'] and cols[b]['lab']:
                    d = delta_e(cols[a]['lab'], cols[b]['lab'])
                    if d < ALIKE_FAIL:
                        cols[b]['fail'].append(f'looks too much like {a} (delta E {d:.1f})')
    for color in COLORS:
        labs = {k: r['lab'] for k, r in results.items() if k.endswith('/' + color) and r['lab']}
        if len(labs) >= 3:
            med = np.median(np.array(list(labs.values())), 0)
            for k, lab in labs.items():
                d = delta_e(lab, med)
                results[k]['drift'] = round(d, 1)
                if d > DRIFT_FAIL:
                    results[k]['fail'].append(f'{color} drifts from the other styles (delta E {d:.1f})')

    out.mkdir(parents=True, exist_ok=True)
    sheets = write_sheets(src, out / 'sheets', results, head, expected)
    for r in results.values():
        r.pop('_mask', None)
    summary = {}
    for key, r in results.items():
        body, style, _, _ = key.split('/')
        s = summary.setdefault(f'{body}/{style}', {'fail': 0, 'warn': 0, 'combos': 0})
        s['combos'] += 1; s['fail'] += bool(r['fail']); s['warn'] += bool(r['warn'])
    report = {'schema': 2, 'colors': list(expected), 'scope': len(scope), 'checked': len(results),
              'exceptions': valid, 'approved_files': len(approved), 'notes': notes, 'structural': structural, 'summary': summary, 'results': results,
              'thresholds': {'scalp_pct': SCALP_TOLERANCE, 'edge_fail': EDGE_FAIL, 'edge_warn': EDGE_WARN,
                             'overlap_fail': IOU_FAIL, 'overlap_warn': IOU_WARN, 'drift_fail': DRIFT_FAIL, 'alike_fail': ALIKE_FAIL}}
    (out / 'report.json').write_text(json.dumps(report, indent=1))
    (out / 'report.md').write_text(markdown(report, sheets))
    ok = bool(results) and len(results) == len(scope) and not structural and not any(r['fail'] for r in results.values())
    return report, ok


def markdown(report, sheets):
    lines = ['# Hair candidate check', '']
    if report['notes']:
        lines += [f'Note: {n}' for n in report['notes']] + ['']
    if report['structural']:
        lines += ['## File problems (FAIL)', ''] + [f'- {s}' for s in report['structural']] + ['']
    lines += ['| Style | Combos | Fail | Warn |', '|---|---|---|---|']
    for k, s in sorted(report['summary'].items()):
        lines.append(f"| {k} | {s['combos']} | {s['fail']} | {s['warn']} |")
    lines.append('')
    for k in sorted(report['summary']):
        rows = [(key, r) for key, r in sorted(report['results'].items()) if key.startswith(k + '/') and (r['fail'] or r['warn'])]
        if not rows:
            continue
        lines += [f'## {k}', '']
        for key, r in rows:
            _, _, pose, color = key.split('/')
            for f in r['fail']:
                lines.append(f'- FAIL {pose} {color}: {f}')
            for w in r['warn']:
                lines.append(f'- warn {pose} {color}: {w}')
        lines.append('')
    lines += ['Sheets: ' + ', '.join(sorted(sheets)), '']
    return '\n'.join(lines)


def write_sheets(src, out, results, head, colors=COLORS):
    out.mkdir(parents=True, exist_ok=True)
    x0, y0, x1, y1 = head
    w, h = x1 - x0, y1 - y0   # frame the head with a little room for hair that hangs past it
    crop = (max(x0 - int(w * 0.12), 0), max(y0 - int(h * 0.05), 0), x1 + int(w * 0.12), y1 + int(h * 0.15))
    cw = 280; ch = int(cw * (crop[3] - crop[1]) / (crop[2] - crop[0])); sx = cw / (crop[2] - crop[0])
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 18)
    except OSError:
        font = ImageFont.load_default()
    made = []
    styles = sorted({tuple(k.split('/')[:2]) for k in results})
    for body, style in styles:
        left, top = 90, 60
        sheet = Image.new('RGB', (left + cw * len(colors), top + ch * len(POSES)), 'white')
        d = ImageDraw.Draw(sheet)
        d.text((8, 8), f'{style}: red = FAIL, orange = warn', fill='black', font=font)
        for i, c in enumerate(colors):
            d.text((left + i * cw + 6, 34), c[3:], fill='black', font=font)
        for j, pose in enumerate(POSES):
            d.text((8, top + j * ch + ch // 2), pose, fill='black', font=font)
            for i, c in enumerate(colors):
                key = f'{body}/{style}/{pose}/{c}'
                if key not in results:
                    continue
                base = src / pose / body
                im = Image.new('RGBA', Image.open(find_skin(base)).size, (236, 244, 250, 255))
                bp = base / 'hair' / style / f'{c}.back.png'
                if bp.exists():
                    im.alpha_composite(Image.open(bp).convert('RGBA'))
                im.alpha_composite(Image.open(find_skin(base)).convert('RGBA'))
                im.alpha_composite(Image.open(base / 'hair' / style / f'{c}.front.png').convert('RGBA'))
                tile = im.crop(crop).resize((cw, ch), Image.LANCZOS).convert('RGB')
                td = ImageDraw.Draw(tile)
                for level, (bx0, by0, bx1, by1) in results[key]['spots']:
                    box = [(bx0 - crop[0]) * sx, (by0 - crop[1]) * sx, (bx1 - crop[0]) * sx, (by1 - crop[1]) * sx]
                    td.rectangle(box, outline=(220, 30, 30) if level == 'fail' else (245, 150, 20), width=2)
                if results[key]['fail']:
                    td.rectangle([0, 0, cw - 1, ch - 1], outline=(220, 30, 30), width=4)
                sheet.paste(tile, (left + i * cw, top + j * ch))
        name = f'{style}.png'
        sheet.save(out / name, optimize=True)
        made.append(name)
    return made


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('candidate'); ap.add_argument('--out', required=True); ap.add_argument('--rig')
    ap.add_argument('--colors', help='comma-separated color IDs to check (default: all 8)')
    ap.add_argument('--poses', help='comma-separated poses (default: front,wave,walk)')
    ap.add_argument('--bodies', help='comma-separated bodies (default: boy,girl)')
    ap.add_argument('--styles', help='comma-separated style IDs (default: all 6 per body)')
    ap.add_argument('--exempt', help='trusted exceptions {"scalpExempt"|"edgeExempt": {"pose/body/style": "reason"}}, '
                                     'outside the candidate; bound to --approved')
    ap.add_argument('--approved', help='trusted approved-art hashes {"pose/body/<path>": "sha256"} pinning the base '
                                       '(scalp mask, skin plate) and binding exceptions; default: the committed manifest')
    a = ap.parse_args(argv)
    sp = lambda v: v.split(',') if v else None
    report, ok = run(a.candidate, a.out, rig_path=a.rig, colors=sp(a.colors), poses=sp(a.poses), bodies=sp(a.bodies),
                     styles=sp(a.styles), exempt_path=a.exempt, approved_path=a.approved)
    fails = sum(s['fail'] for s in report['summary'].values())
    warns = sum(s['warn'] for s in report['summary'].values())
    print(f"colors: {', '.join(report['colors'])}")
    print(f"{report['checked']} of {report['scope']} combinations in scope checked: {fails} FAIL, {warns} warn, {len(report['structural'])} file problems")
    print(f"report: {Path(a.out) / 'report.md'}")
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
