#!/usr/bin/env python3
"""Synthetic tests for tools/avatar-art/hair_check.py (no real art: it is private)."""
import hashlib, json, sys, tempfile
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


def approve(root):
    """Trusted approved hashes of everything the candidate holds now, kept outside it (as the
    committed manifest is for real art). Tests that attack the base mutate after this."""
    t = Path(tempfile.mkdtemp())
    h = {p.relative_to(root / 'SRC').as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
         for p in (root / 'SRC').rglob('*.png')} if (root / 'SRC').is_dir() else {}
    (t / 'approved.json').write_text(json.dumps(h or {'none/none/none.png': '0' * 64}))
    return t / 'approved.json'


_real_run = hc.run
def _trusted_run(root, out, **kw):
    if kw.get('approved_path') is None:
        kw['approved_path'] = approve(Path(root))
    return _real_run(root, out, **kw)
hc.run = _trusted_run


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

# 18. Exceptions fail closed: a candidate cannot waive its own failures.
def bald_bob(r):
    build(r, STY, mutate=lambda s, c, m, rgb: ((m & ~((np.abs(xx - CX) < 22) & (yy < CY - 32))) if s == 'girl-bob' else m,
                                               RGB['hc-brown'] if (s, c) == ('girl-bob', 'hc-auburn') else rgb))
def self_waived(r):
    bald_bob(r)
    (r / 'SRC/overrides.json').write_text(json.dumps({'scalpExempt': {f'{p}/girl/girl-bob': 'approved by eye' for p in hc.POSES},
                                                      'edgeExempt': {f'{p}/girl/girl-bob': 'fine' for p in hc.POSES}}))
report, good, rc = run_tmp(self_waived, **SCOPE)
assert not good and rc == 1 and len(fails(report, 'bald scalp')) == 24, fails(report, 'bald scalp')   # still FAIL
assert any('SRC/overrides.json ignored' in n for n in report['notes'])
ok('candidate-supplied overrides cannot turn a failure into a pass')


def approved_hashes(root):
    return {p.relative_to(root / 'SRC').as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (root / 'SRC').rglob('*.png')}


with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as trusted:
    root, trusted = Path(t), Path(trusted)
    bald_bob(root)
    ex = trusted / 'exempt.json'
    ex.write_text(json.dumps({'scalpExempt': {f'{p}/girl/girl-bob': 'approved by eye 2026-11-28' for p in hc.POSES}}))
    ap = trusted / 'approved.json'
    ap.write_text(json.dumps(approved_hashes(root)))
    def again(**kw):
        return hc.run(root, root / 'out', **SCOPE, **kw)
    # trusted, hash-bound exception: FAIL -> warning naming it; bald % kept; other checks still fail
    report, good = again(exempt_path=ex, approved_path=ap)
    assert not fails(report, 'bald scalp'), fails(report, 'bald scalp')
    w = [k for k, r in report['results'].items() if any('approved exception: ' in x for x in r['warn'])]
    assert len(w) == 24 and all('/girl-bob/' in k for k in w)
    assert all(report['results'][k]['bald_pct'] > hc.SCALP_TOLERANCE and report['results'][k]['exceptions'] == {'scalp': k.split('/')[2] + '/girl/girl-bob'} for k in w)
    assert not good and fails(report, 'looks too much like hc-brown'), 'exception hid another failure'
    # either trusted file inside the candidate is refused
    # --exempt alone binds to the committed manifest, which this synthetic art is not in: nothing waived
    report, good = _real_run(root, root / 'o0', exempt_path=ex, **SCOPE)
    assert not good and report['checked'] == 0 and structural(report, 'not the approved base')
    for kw in (dict(exempt_path=root / 'SRC/x.json', approved_path=ap), dict(exempt_path=ex, approved_path=root / 'a.json')):
        for k in kw.values():
            if str(k).startswith(str(root)):
                Path(k).write_text(ex.read_text() if 'x.json' in str(k) else ap.read_text())
        try:
            again(**kw); raise AssertionError(f'refusal expected: {kw}')
        except SystemExit:
            pass
    (root / 'SRC/x.json').unlink(); (root / 'a.json').unlink()
    # repainted art no longer matches the approved hash: the exception is not applied
    p = root / 'SRC/wave/girl/hair/girl-bob/hc-ginger.front.png'
    a = np.asarray(Image.open(p)).copy(); a[0, 0] = (1, 2, 3, 255); Image.fromarray(a).save(p)
    report, good = again(exempt_path=ex, approved_path=ap)
    f = report['results']['girl/girl-bob/wave/hc-ginger']
    assert any('bald scalp' in x and 'differs from the approved hash' in x for x in f['fail']), f['fail']
    assert fails(report, 'bald scalp') == ['girl/girl-bob/wave/hc-ginger']
    # a changed scalp mask is not the approved base: that pose/body is not checked at all
    m = root / 'SRC/front/girl/scalp.png'
    a = np.asarray(Image.open(m)).copy(); a[CY - 40, CX] = (0, 0, 0, 255); Image.fromarray(a).save(m)
    report, good = again(exempt_path=ex, approved_path=ap)
    assert structural(report, 'front/girl: front/girl/scalp.png not the approved base') and not good
    assert not any(k.split('/')[2] == 'front' for k in report['results'])   # nothing checked, nothing waived, on that base
    # empty reasons and unknown keys are file problems and grant nothing
    ex.write_text(json.dumps({'scalpExempt': {'walk/girl/girl-bob': '  ', 'walk/girl/girl-nope': 'x'}}))
    report, good = again(exempt_path=ex, approved_path=ap)
    assert structural(report, 'walk/girl/girl-bob has no reason') and structural(report, "unknown key 'walk/girl/girl-nope'")
    assert len([k for k in fails(report, 'bald scalp') if '/walk/' in k]) == 8
    ex.write_text(json.dumps({'everythingExempt': {}}))
    try:
        again(exempt_path=ex, approved_path=ap); raise AssertionError('unknown section accepted')
    except SystemExit:
        pass
    # an approved straight-edge exception, bound the same way, turns that FAIL into a warning
    def cut(rt):
        build(rt, STY, mutate=lambda s, c, m, rgb: (hair_mask(cut=True) if s == 'girl-curly' else m, rgb))
with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as trusted:
    root, trusted = Path(t), Path(trusted)
    cut(root)
    (trusted / 'e.json').write_text(json.dumps({'edgeExempt': {f'{p}/girl/girl-curly': 'natural contour, owner 2026-11-29' for p in hc.POSES}}))
    (trusted / 'a.json').write_text(json.dumps(approved_hashes(root)))
    report, good = hc.run(root, root / 'out', **SCOPE)
    assert not good and len(fails(report, 'straight cut edge')) == 24
    report, good = hc.run(root, root / 'out', exempt_path=trusted / 'e.json', approved_path=trusted / 'a.json', **SCOPE)
    assert good and not fails(report, 'straight cut edge'), report['structural']
    assert all(r['longest_edge'] >= hc.EDGE_FAIL for k, r in report['results'].items() if '/girl-curly/' in k)
ok('exceptions are trusted, hash-bound and explicit')

# 20. The base is pinned: a candidate's own tiny scalp mask or see-through head can't pass bald hair.
def bald_all(r):
    build(r, STY, mutate=lambda s, c, m, rgb: (m & ~((np.abs(xx - CX) < 22) & (yy < CY - 32)), rgb))
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    bald_all(root)
    trusted = approve(root)                                  # the real, approved base
    report, good = _real_run(root, root / 'o1', approved_path=trusted, **SCOPE)
    assert not good and len(fails(report, 'bald scalp')) == 72
    one = np.zeros((N, N), bool); one[CY - 25, CX - 39] = True  # 1 px, on the skin, under the hair
    for pose in hc.POSES:
        save(root / 'SRC' / pose / 'girl/scalp.png', one, (0, 0, 0), 2)
    report, good = _real_run(root, root / 'o2', approved_path=trusted, **SCOPE)
    assert not good and report['checked'] == 0 and not fails(report, 'bald scalp')
    assert len(structural(report, 'girl/scalp.png not the approved base')) == 3, report['structural']
    report, good = _real_run(root, root / 'o3', approved_path=approve(root), **SCOPE)   # if it WERE approved...
    assert not good and not structural(report, 'not the approved base')                 # ...it would be the owner's call
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    bald_all(root)
    trusted = approve(root)
    for pose in hc.POSES:                                    # see-through head over the scalp: rejected outright
        save(root / 'SRC' / pose / 'girl/skin/skin-2.png', disc(R) & (yy > CY - 20), (232, 170, 140), 1)
    report, good = _real_run(root, root / 'o4', approved_path=trusted, **SCOPE)
    assert not good and report['checked'] == 0 and len(structural(report, 'off the skin plate')) == 3, report['structural']
    for pose in hc.POSES:                                    # any other change to the skin plate: not the approved base
        save(root / 'SRC' / pose / 'girl/skin/skin-2.png', disc(R) | ((np.abs(xx - CX) < 45) & (yy > CY + 40)) | (yy > N - 3), (232, 170, 140), 1)
    report, good = _real_run(root, root / 'o4b', approved_path=trusted, **SCOPE)
    assert not good and report['checked'] == 0 and len(structural(report, 'skin/skin-2.png not the approved base')) == 3, report['structural']
    # with no --approved the committed manifest is the trust root; synthetic art is not in it
    report, good = _real_run(root, root / 'o5', **SCOPE)
    assert not good and report['checked'] == 0 and len(structural(report, 'not the approved base')) == 3
ok('base pinned to approved hashes')

print(f'{passed} passed, 0 failed')
