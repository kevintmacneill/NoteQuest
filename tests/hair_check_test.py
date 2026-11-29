#!/usr/bin/env python3
"""Synthetic tests for tools/avatar-art/hair_check.py (no real art: it is private)."""
import json, sys, tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/avatar-art'))
import hair_check as hc  # noqa: E402

N = 256  # source size; rig canvas 128
CX, CY, R = 128, 104, 60
RGB = {'hc-black': (30, 26, 28), 'hc-darkbrown': (70, 42, 28), 'hc-brown': (112, 66, 38), 'hc-lightbrown': (150, 104, 66),
       'hc-auburn': (140, 50, 32), 'hc-ginger': (214, 104, 34), 'hc-blonde': (222, 182, 104), 'hc-platinum': (236, 226, 204)}
yy, xx = np.mgrid[0:N, 0:N]
ang = np.arctan2(yy - CY, xx - CX)
dist = np.hypot(xx - CX, yy - CY)


def disc(r):
    return dist <= r


def save(path, mask, rgb, seed):
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    a = np.zeros((N, N, 4), np.uint8)
    noise = rng.integers(-28, 29, (N, N, 1))           # painted texture: never a flat patch
    a[..., :3] = np.clip(np.array(rgb)[None, None, :] + noise, 0, 255)
    a[..., 3] = np.where(mask, 255, 0)
    Image.fromarray(a).save(path)


def hair_mask(scale=1.0, cut=False):
    """A cap of hair over the head: wobbly outer edge, wavy fringe; `cut` = ruler-straight fringe."""
    outer = dist <= (R + 7 + 3 * np.sin(ang * 9) + 2 * np.sin(ang * 23)) * scale
    fringe = yy < (CY - 18 + 7 * np.sin(xx / 6.0) + 4 * np.sin(xx / 2.3)) if not cut else yy < CY - 18
    sides = (np.abs(xx - CX) > (R - 10 + 4 * np.sin(yy / 4.0) + 2 * np.sin(yy / 1.7)) * scale) & (yy < CY + 20 + 5 * np.sin(xx / 3.0))
    return outer & (fringe | sides)


STY = ('girl-bob', 'girl-curly', 'girl-long')         # girl styles with no required back plane
SCOPE = dict(bodies=['girl'], styles=list(STY))


def build(root, styles, colors=RGB, mutate=None, poses=hc.POSES):
    src = root / 'SRC'
    for pose in poses:
        for body in ('girl',):
            b = src / pose / body
            skin = disc(R) | ((np.abs(xx - CX) < 45) & (yy > CY + 40))
            save(b / 'skin/skin-2.png', skin, (232, 170, 140), 1)
            save(b / 'scalp.png', disc(R) & (yy < CY - 30), (0, 0, 0), 2)
            for si, style in enumerate(styles):
                for ci, (color, rgb) in enumerate(colors.items()):
                    m = hair_mask()
                    if mutate:
                        m, rgb = mutate(style, color, m, rgb)
                    save(b / 'hair' / style / f'{color}.front.png', m, rgb, 10 + si * 10 + ci)
    (root / 'rig.json').write_text(json.dumps({'canvas': 128, 'sourceSize': N, 'zones': {'head': [30, 4, 100, 70]}}))


def check(mutate=None, styles=STY, colors=RGB):
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        build(root, styles, colors, mutate)
        report, ok = hc.run(root, root / 'out', **SCOPE)
        assert (root / 'out/report.md').exists() and (root / 'out/report.json').exists()
        assert sorted(p.name for p in (root / 'out/sheets').iterdir()) == sorted(f'{s}.png' for s in styles)
        return report, ok


def fails(report, needle):
    return sorted(k for k, r in report['results'].items() for f in r['fail'] if needle in f)


passed = 0
def ok(name):
    global passed; passed += 1; print('ok', name)


# 1. Clean hair passes every check.
report, good = check()
bad = {k: r['fail'] for k, r in report['results'].items() if r['fail']}
assert good and not bad and not report['structural'], (bad, report['structural'])
assert len(report['results']) == 3 * 3 * 8
assert all(r['bald_pct'] <= hc.SCALP_TOLERANCE for r in report['results'].values())
ok('clean candidate passes')

# 2. A ruler-straight fringe fails as a straight cut, only where it happens.
report, good = check(lambda s, c, m, rgb: (hair_mask(cut=True) if s == 'girl-curly' else m, rgb))
hits = fails(report, 'straight cut edge')
assert not good and hits and all('/girl-curly/' in k for k in hits) and len(hits) == 24, hits
ok('straight cut detected')

# 3. A bald spot over the scalp fails.
def bald(s, c, m, rgb):
    if s == 'girl-bob' and c == 'hc-ginger':
        m = m & ~((np.abs(xx - CX) < 22) & (yy < CY - 32))
    return m, rgb
report, good = check(bald)
assert not good and fails(report, 'bald scalp') == [f'girl/girl-bob/{p}/hc-ginger' for p in ('front', 'walk', 'wave')], fails(report, 'bald scalp')
ok('bald scalp detected')

# 4. One color drawn a different size fails size consistency.
report, good = check(lambda s, c, m, rgb: (hair_mask(scale=0.72) if (s, c) == ('girl-long', 'hc-brown') else m, rgb))
assert fails(report, 'different size/shape') == [f'girl/girl-long/{p}/hc-brown' for p in ('front', 'walk', 'wave')], fails(report, 'different size/shape')
ok('size mismatch detected')

# 5. Auburn painted the same as brown fails as look-alike.
report, good = check(lambda s, c, m, rgb: (m, RGB['hc-brown'] if (s, c) == ('girl-bob', 'hc-auburn') else rgb))
assert fails(report, 'looks too much like hc-brown') == [f'girl/girl-bob/{p}/hc-auburn' for p in ('front', 'walk', 'wave')]
ok('look-alike colors detected')

# 6. A color that drifts from the same color in the other styles fails.
report, good = check(lambda s, c, m, rgb: (m, (190, 120, 40) if (s, c) == ('girl-curly', 'hc-ginger') else rgb))
assert fails(report, 'hc-ginger drifts') == [f'girl/girl-curly/{p}/hc-ginger' for p in ('front', 'walk', 'wave')], fails(report, 'drifts')
ok('color drift detected')

# 7. A gap between hair and head is a warning with an outlined spot, not a failure.
def gap(s, c, m, rgb):
    if s == 'girl-long':
        arc = np.abs(ang + 0.2) < 0.5                                  # the right side of the head
        m = m & ~(arc & (dist > R - 14))                               # hair pulled away from the head...
        m = m | (arc & (dist >= R + 8) & (dist < R + 20))              # ...leaving an 8 px background gap
    return m, rgb
report, good = check(gap)
warned = [k for k, r in report['results'].items() if any('background gap' in w for w in r['warn'])]
assert warned and all('/girl-long/' in k for k in warned), warned
assert all(any(lvl == 'warn' for lvl, _ in report['results'][k]['spots']) for k in warned)
ok('gap warned')

# 8. Missing colors and mismatched sizes are file problems.
def shrink(root):
    p = root / 'SRC/front/girl/hair/girl-bob/hc-black.front.png'
    Image.open(p).resize((128, 128)).save(p)
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    build(root, ('girl-bob',), {k: v for k, v in RGB.items() if k != 'hc-platinum'})
    shrink(root)
    report, good = hc.run(root, root / 'out', bodies=['girl'], styles=['girl-bob'])
    assert not good
    assert any('rig sourceSize is 256x256' in s for s in report['structural']), report['structural']
    assert any('girl/girl-bob/front/hc-platinum: missing front plane' in s for s in report['structural']), report['structural']
    assert hc.main([str(root), '--out', str(root / 'out2'), '--bodies', 'girl', '--styles', 'girl-bob']) == 1
ok('file problems reported')

# 9. One color at a time (--colors): only the listed colors are expected; every quality check still runs.
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    build(root, ('girl-bob', 'girl-curly', 'girl-long'), {'hc-brown': RGB['hc-brown']},
          lambda s, c, m, rgb: (hair_mask(cut=True) if s == 'girl-curly' else m, rgb))
    report, good = hc.run(root, root / 'out', colors=['hc-brown'], **SCOPE)
    assert not report['structural'], report['structural']
    assert report['colors'] == ['hc-brown'] and len(report['results']) == 9
    assert not good and fails(report, 'straight cut edge') == [f'girl/girl-curly/{p}/hc-brown' for p in ('front', 'walk', 'wave')]
    full, _ = hc.run(root, root / 'out3', **SCOPE)
    assert any('missing front plane' in s for s in full['structural'])  # default still wants all 8
    assert hc.main([str(root), '--out', str(root / 'out4'), '--colors', 'hc-brown', '--bodies', 'girl', '--styles', ','.join(STY)]) == 1
    try:
        hc.run(root, root / 'out5', colors=['hc-purple'], **SCOPE); raise AssertionError('unknown color accepted')
    except SystemExit:
        pass
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    build(root, ('girl-bob', 'girl-curly', 'girl-long'), RGB)
    report, good = hc.run(root, root / 'out', colors=['hc-brown'], **SCOPE)
    assert good and not report['structural'] and len(report['results']) == 9   # other colors ignored
ok('single-color mode')


def scalp_box():
    return disc(R) & (yy < CY - 30)


def run_tmp(build_fn, **kw):
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        build_fn(root)
        report, good = hc.run(root, root / 'out', **kw)
        return report, good, hc.main([str(root), '--out', str(root / 'out2')] + sum(
            ([f'--{k}', ','.join(v)] for k, v in kw.items() if isinstance(v, list)), []))


def structural(report, needle):
    return [x for x in report['structural'] if needle in x]


# 10. The default scope is the full catalog (288); a partial candidate can never pass it.
assert len(hc.expected_scope()[0]) == 288
report, good, rc = run_tmp(lambda r: build(r, STY))
assert not good and rc == 1 and report['scope'] == 288 and report['checked'] == 72, (report['scope'], report['checked'])
assert structural(report, 'checked 72 of 288') and structural(report, 'boy: no approved base'), report['structural'][:3]
ok('default scope is all 288')

# 11. Empty or missing SRC: zero combinations is a failure, never exit 0.
report, good, rc = run_tmp(lambda r: (r / 'rig.json').write_text(json.dumps({'canvas': 128, 'sourceSize': N, 'zones': {'head': [30, 4, 100, 70]}})))
assert not good and rc == 1 and report['checked'] == 0 and structural(report, 'no SRC folder'), report['structural']
def empty_src(r):
    build(r, STY); [p.unlink() for p in (r / 'SRC').rglob('*.front.png')]
report, good, rc = run_tmp(empty_src, **SCOPE)
assert not good and rc == 1 and report['checked'] == 0 and len(structural(report, 'missing front plane')) == 72
ok('empty candidate fails')

# 12. A missing pose, a missing style and a missing color are each reported, not skipped.
report, good, rc = run_tmp(lambda r: build(r, STY, poses=('front', 'wave')), **SCOPE)
assert not good and rc == 1 and structural(report, 'walk/girl: no approved base under skin/ (24 combinations unchecked)'), report['structural']
report, good, rc = run_tmp(lambda r: build(r, STY[:2]), **SCOPE)
assert not good and len(structural(report, 'girl/girl-long/')) == 24 and structural(report, 'checked 48 of 72')
report, good, rc = run_tmp(lambda r: build(r, STY, colors={k: v for k, v in RGB.items() if k != 'hc-ginger'}), **SCOPE)
assert not good and len(structural(report, '/hc-ginger: missing front plane')) == 9
ok('missing pose / style / color fail')

# 13. Scoped runs: only what is asked for must be present, and it must be present exactly.
report, good, rc = run_tmp(lambda r: build(r, ('girl-bob',), poses=('wave',)), poses=['wave'], bodies=['girl'], styles=['girl-bob'])
assert good and rc == 0 and report['scope'] == report['checked'] == 8, report['structural']
for bad in (dict(styles=['girl-nope']), dict(bodies=['dog']), dict(poses=['sit']), dict(bodies=['boy'], styles=['girl-bob'])):
    try:
        hc.expected_scope(**bad); raise AssertionError(f'bad scope accepted: {bad}')
    except SystemExit:
        pass
ok('scoped runs are exact')

# 14. Unexpected IDs are file problems.
def odd(r):
    build(r, STY)
    save(r / 'SRC/front/girl/hair/girl-mohawk/hc-brown.front.png', hair_mask(), RGB['hc-brown'], 3)
    save(r / 'SRC/front/girl/hair/girl-bob/hc-purple.front.png', hair_mask(), RGB['hc-brown'], 3)
    save(r / 'SRC/front/girl/hair/girl-bob/hc-brown.side.png', hair_mask(), RGB['hc-brown'], 3)
    (r / 'SRC/sitting').mkdir()
report, good, rc = run_tmp(odd, **SCOPE)
assert not good and rc == 1 and report['checked'] == 72
for needle in ('hair style SRC/front/girl/hair/girl-mohawk', 'girl-bob/hc-purple.front.png', 'girl-bob/hc-brown.side.png', 'pose folder SRC/sitting'):
    assert structural(report, needle), (needle, report['structural'])
ok('unexpected IDs fail')

# 15. Back-only hair over the scalp is visibly bald: the back plane is drawn behind the body.
def back_only(r):
    build(r, STY)
    for pose in hc.POSES:
        d = r / 'SRC' / pose / 'girl/hair/girl-bob'
        save(d / 'hc-brown.back.png', disc(R + 8), RGB['hc-brown'], 4)               # covers the whole scalp...
        save(d / 'hc-brown.front.png', hair_mask() & (yy > CY - 25), RGB['hc-brown'], 5)  # ...front leaves it bare
report, good, rc = run_tmp(back_only, **SCOPE)
assert not good and rc == 1 and fails(report, 'bald scalp') == [f'girl/girl-bob/{p}/hc-brown' for p in ('front', 'walk', 'wave')], fails(report, 'bald scalp')
assert all(report['results'][f'girl/girl-bob/{p}/hc-brown']['bald_pct'] > 90 for p in hc.POSES)
def back_behind_bg(r):   # where the skin plate is transparent the back plane IS visible and counts
    build(r, ('girl-bob',))
    for pose in hc.POSES:
        b = r / 'SRC' / pose / 'girl'
        save(b / 'skin/skin-2.png', (disc(R) & ~scalp_box()) | ((np.abs(xx - CX) < 45) & (yy > CY + 40)), (232, 170, 140), 1)
report, good, rc = run_tmp(back_behind_bg, bodies=['girl'], styles=['girl-bob'])
assert structural(report, 'off the skin plate'), report['structural']     # ...but such a mask is not a scalp mask
ok('back-only hair is visibly bald')

# 16. Required back planes: missing or empty is a file problem; a valid front alone covers the scalp.
def buns(r, empty=False, drop=False):
    build(r, ('girl-buns',))
    for pose, body, style in hc.BACK_REQUIRED:
        d = r / 'SRC' / pose / body / 'hair' / style
        for c, rgb in RGB.items():
            if not drop:
                save(d / f'{c}.back.png', np.zeros((N, N), bool) if empty else disc(R + 8) & (yy > CY + 30), rgb, 6)
report, good, rc = run_tmp(buns, bodies=['girl'], styles=['girl-buns'])
assert good and rc == 0 and report['checked'] == 24, report['structural']
assert all(r['bald_pct'] <= hc.SCALP_TOLERANCE for r in report['results'].values())   # front covers it
report, good, rc = run_tmp(lambda r: buns(r, drop=True), bodies=['girl'], styles=['girl-buns'])
assert not good and len(structural(report, 'missing back plane')) == 16, report['structural']   # front+walk need it, wave doesn't
report, good, rc = run_tmp(lambda r: buns(r, empty=True), bodies=['girl'], styles=['girl-buns'])
assert not good and len(structural(report, 'back plane is empty')) == 16
ok('required back planes enforced')

# 17. Scalp masks: empty, the wrong size, or off the skin plate are rejected, never treated as 0% bald.
def mask(r, kind):
    build(r, ('girl-bob',))
    p = r / 'SRC/wave/girl/scalp.png'
    if kind == 'empty':
        save(p, np.zeros((N, N), bool), (0, 0, 0), 2)
    elif kind == 'size':
        Image.open(p).resize((128, 128)).save(p)
    elif kind == 'off':
        save(p, (yy < 12), (0, 0, 0), 2)
for kind, needle in (('empty', 'wave/girl/scalp.png: scalp mask is empty'), ('size', 'wave/girl/scalp.png: 128x128'),
                     ('off', 'wave/girl/scalp.png: 100.0% of the mask is off the skin plate')):
    report, good, rc = run_tmp(lambda r: mask(r, kind), bodies=['girl'], styles=['girl-bob'])
    assert not good and rc == 1 and structural(report, needle) and report['checked'] == 16, (kind, report['structural'])
ok('bad scalp masks rejected')

# 18. Approved scalp exceptions stay explicit: a warning naming the exception, and other checks still fail.
def exempted(r):
    build(r, STY, mutate=lambda s, c, m, rgb: ((m & ~((np.abs(xx - CX) < 22) & (yy < CY - 32))) if s == 'girl-bob' else m,
                                               RGB['hc-brown'] if (s, c) == ('girl-bob', 'hc-auburn') else rgb))
    (r / 'SRC/overrides.json').write_text(json.dumps({'scalpExempt': {f'{p}/girl/girl-bob': 'approved by eye' for p in hc.POSES}}))
report, good, rc = run_tmp(exempted, **SCOPE)
assert not fails(report, 'bald scalp'), fails(report, 'bald scalp')
w = [k for k, r in report['results'].items() if any('approved exception: ' in x for x in r['warn'])]
assert len(w) == 24 and all('/girl-bob/' in k for k in w) and all(report['results'][k]['scalp_exempt'] for k in w)
assert report['exempt'] and not good and fails(report, 'looks too much like hc-brown'), 'exemption hid another failure'
report, good, rc = run_tmp(lambda r: (exempted(r), (r / 'SRC/overrides.json').write_text(json.dumps({'scalpExempt': {'front/girl/girl-nope': 'x'}}))), **SCOPE)
assert structural(report, "unknown key 'front/girl/girl-nope'") and fails(report, 'bald scalp')
ok('scalp exceptions explicit')

print(f'{passed} passed, 0 failed')
