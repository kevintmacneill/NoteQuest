#!/usr/bin/env python3
"""Rig zones measured from the approved base plates (synthetic plates; the real art is private).

Pins: a raised waving sleeve and a walking leading shoe sit inside the outfit zone, stray pixels
still warn, the plates are hashed, bad plates are refused, and re-measuring changes only the zones
(the portrait crop and every other rig key are kept).
"""
import argparse, hashlib, json, shutil, sys, tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/avatar-art'))
import avatar_art as aa  # noqa: E402

N = 1024


def plate(pose, tall):
    """A figure: head, torso, two legs; wave raises the right arm, walk puts the left leg forward."""
    top = 1000 - tall
    img = Image.new('RGBA', (N, N))
    d = ImageDraw.Draw(img)
    skin = (232, 170, 140, 255)
    d.ellipse([440, top, 584, top + 150], fill=skin)                       # head
    d.rectangle([492, top + 140, 532, top + 175], fill=skin)               # neck
    torso = [430, top + 170, 594, top + 470]
    d.rectangle(torso, fill=skin)
    d.rectangle([440, top + 470, 500, 1000], fill=skin)                    # right leg
    if pose == 'walk':
        d.polygon([(530, top + 470), (590, top + 470), (170, 1000), (110, 1000)], fill=skin)   # leading leg
    else:
        d.rectangle([524, top + 470, 584, 1000], fill=skin)
    if pose == 'wave':
        d.polygon([(594, top + 180), (630, top + 200), (900, top + 60), (864, top + 40)], fill=skin)  # raised arm
    else:
        d.rectangle([594, top + 180, 630, top + 440], fill=skin)
    d.rectangle([394, top + 180, 430, top + 440], fill=skin)
    return img, torso, top


def outfit(pose, torso, top):
    """Clothes over the plate: shirt, sleeve on the raised arm, trousers, a shoe on the leading foot."""
    img = Image.new('RGBA', (N, N))
    d = ImageDraw.Draw(img)
    c = (60, 110, 200, 255)
    d.rectangle(torso, fill=c)
    if pose == 'wave':
        d.polygon([(594, top + 180), (632, top + 202), (860, top + 88), (826, top + 66)], fill=c)  # raised sleeve
    d.rectangle([440, top + 470, 500, 990], fill=c)
    if pose == 'walk':
        d.polygon([(530, top + 470), (590, top + 470), (175, 990), (115, 990)], fill=c)
        d.ellipse([70, 975, 170, 1010], fill=(40, 30, 30, 255))          # leading shoe
    else:
        d.rectangle([524, top + 470, 584, 990], fill=c)
    return img


def canvas(img):
    return img.resize((512, 512), Image.LANCZOS)


def spills(img, R, pose, body):
    return [w for w in aa.bbox_warnings(canvas(img), f'{pose}/{body}', 'outfit', R, pose, body) if 'spills' in w]


passed = 0
def ok(name):
    global passed; passed += 1; print('ok', name)


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    src, figs = t / 'SRC', {}
    for pose in aa.POSES:
        for body, tall in (('boy', 820), ('girl', 860)):
            img, torso, top = plate(pose, tall)
            p = src / pose / body / 'skin' / 'skin-2.png'
            p.parent.mkdir(parents=True)
            img.save(p)
            figs[(pose, body)] = (torso, top)
    zones, hashes = aa.measure_bases(src)
    assert sorted(zones) == sorted(f'{p}/{b}' for p in aa.POSES for b in ('boy', 'girl'))
    for (pose, body), _ in figs.items():
        p = src / pose / body / 'skin' / 'skin-2.png'
        assert hashes[f'{pose}/{body}'] == hashlib.sha256(p.read_bytes()).hexdigest()
    ok('six plates measured and hashed')

    R = dict(aa.rig(), zonesBy=zones)
    # The torso-only outfit zone the board used before: the back zone's width.
    torso_only = dict(R, zonesBy={k: dict(z, outfit=[z['back'][0], z['outfit'][1], z['back'][2], z['outfit'][3]])
                                  for k, z in zones.items()})
    for (pose, body), (torso, top) in figs.items():
        clothes = outfit(pose, torso, top)
        assert not spills(clothes, R, pose, body), (pose, body, spills(clothes, R, pose, body))
        if pose in ('wave', 'walk'):   # the regression is real: a torso-only zone would flag them
            assert spills(clothes, torso_only, pose, body), (pose, body, 'torso-only zone did not flag the sleeve/shoe')
    ok('raised sleeve and leading shoe sit inside the outfit zone')

    for (pose, body), (torso, top) in figs.items():
        clothes = outfit(pose, torso, top)
        ImageDraw.Draw(clothes).rectangle([60, 40, 90, 70], fill=(60, 110, 200, 255))   # a stray splash
        assert spills(clothes, R, pose, body), (pose, body, 'stray pixels not flagged')
    ok('stray pixels still warn')

    bad = t / 'BAD'
    shutil.copytree(src, bad)
    (bad / 'walk/girl/skin/skin-2.png').unlink()
    try:
        aa.measure_bases(bad); raise AssertionError('missing plate accepted')
    except SystemExit as e:
        assert 'missing approved base' in str(e)
    Image.open(src / 'walk/girl/skin/skin-2.png').resize((512, 512)).save(bad / 'walk/girl/skin/skin-2.png')
    try:
        aa.measure_bases(bad); raise AssertionError('wrong-size plate accepted')
    except SystemExit as e:
        assert 'rig sourceSize is 1024x1024' in str(e)
    ok('missing and wrong-size plates refused')

    here = t / 'tool'
    here.mkdir()
    before = json.loads((aa.HERE / 'rig.json').read_text())
    before['portrait'] = {'x': 152, 'y': 48, 'width': 208, 'height': 208}   # e.g. a portrait crop from another PR
    (here / 'rig.json').write_text(json.dumps(before))
    real_here, aa.HERE = aa.HERE, here
    try:
        aa.cmd_bases(argparse.Namespace(src=str(src), write_rig=True, overlay=str(t / 'overlay.png'), outfit=None))
    finally:
        aa.HERE = real_here
    after = json.loads((here / 'rig.json').read_text())
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    assert 'zonesBy' in changed and changed <= {'zonesBy', 'note', 'zonesSource'}, changed
    assert after['portrait'] == before['portrait'] and after['zonesBy'] == zones
    assert after['zonesSource']['sha256'] == hashes and Image.open(t / 'overlay.png').size == (1536, 1024)
    ok('re-measuring keeps the portrait crop and every other key')

print(f'{passed} passed, 0 failed')
