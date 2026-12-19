#!/usr/bin/env python3
"""Regional inspection sheets for EVERY look of a candidate (all 8 colours of each style/pose on one sheet set).

Per style/pose (36) it writes, from the candidate's served layers (published where unchanged):
  <look>__R<k>.png   3 anatomy regions per sheet x 4 backgrounds (white, black, magenta, cyan) at 3x nearest,
                     one row per colour; 11 regions (hairline, both brows, both temples, near ear, jaw, chin, neck,
                     nape side, collar) -> 4 sheets. Region boxes are hq_proto_d03_r2.anatomy_boxes (frozen plate
                     masks + visible junctions), so they match the per-case QA crops.
  <look>__O<k>.png   overview: full figure on white / black / magenta at 0.5x, plus the FRONT plane and the BACK
                     plane alone on magenta (both layer planes), 4 colours per sheet -> 2 sheets.
  SHEETS.json        every sheet, the regions/boxes it covers and the layer file + SHA-256 used per colour.
Nothing is judged here; the sheets are what a reviewer inspects.

    python3 -I tools/hair-qa/hq_inspect_sheets.py --cand <candidate dir> --out <dir> [--looks <style/pose> ...]
"""
import argparse, hashlib, json, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hq_common import ROOT, cases_from_manifest, load_rgba, composite, flatten, to_img, BACKGROUNDS, COLORS
from hq_v2 import Ctx
from hq_proto_d03_r2 import anatomy_boxes

BGS = ('white', 'black', 'magenta', 'cyan')
Z = 3


def served_layers(rec, c, cand):
    """(front path, back path) actually served for a look: candidate copy if the look changed that layer."""
    out = {}
    for ln in ('front', 'back'):
        ident = (rec.get('identity') or {}).get(ln)
        if ident:
            out[ln] = (cand / ident['path']) if ident['served'] == 'candidate' else (ROOT / ident['path'])
        elif rec.get(ln):
            out[ln] = cand / rec[ln]['path']
        else:
            out[ln] = (ROOT / c[ln]) if c[ln] else None
    return out


def rgba(p):
    return np.asarray(Image.open(p).convert('RGBA')).astype(np.float32) / 255


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--cand', required=True); ap.add_argument('--out', required=True); ap.add_argument('--looks', nargs='*')
    a = ap.parse_args(argv)
    cand = Path(a.cand).resolve(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    recs = {(r['case'], r['variant']): r for r in json.load(open(cand / 'CANDIDATE.json'))['looks']}
    ctx = Ctx(); cs = {c['id']: c for c in cases_from_manifest(ctx.m)}
    looks = sorted({cid.rsplit('/', 1)[0] for cid in cs})
    if a.looks:
        looks = [l for l in looks if l in a.looks]
    index = json.loads((out / 'SHEETS.json').read_text()) if (out / 'SHEETS.json').exists() else {}
    for lk in looks:
        slug = lk.replace('/', '_'); ent = {'sheets': [], 'layers': {}}
        C = {}
        for col in COLORS:
            cid = f'{lk}/{col}'; c = cs[cid]; M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
            L = served_layers(recs[(cid, None)], c, cand)
            F = rgba(L['front']); B = rgba(L['back']) if L['back'] else None
            C[col] = (composite(([B] if B is not None else []) + [sk, of, F]), F, B)
            ent['layers'][col] = {ln: ({'path': str(p.relative_to(cand)) if str(p).startswith(str(cand)) else str(p.relative_to(ROOT)),
                                        'sha256': hashlib.sha256(Path(p).read_bytes()).hexdigest()} if p else None)
                                  for ln, p in L.items()}
            if col == 'hc-brown':
                side = 'r' if M['ear_r'].sum() > M['ear_l'].sum() else 'l'
                boxes = anatomy_boxes(M, lm, F, ref, side)
        names = list(boxes)
        for k in range(0, len(names), 3):
            grp = names[k:k + 3]; rows = []
            for col in COLORS:
                tiles = []
                for nm in grp:
                    b = boxes[nm][0]
                    for bg in BGS:
                        im = to_img(flatten(C[col][0], BACKGROUNDS[bg])).crop(tuple(b))
                        tiles.append(im.resize((im.width * Z, im.height * Z), Image.NEAREST))
                w = 70 + sum(t.width + 3 for t in tiles) + 6 * len(grp); h = max(t.height for t in tiles)
                row = Image.new('RGB', (w, h), 'white'); ImageDraw.Draw(row).text((2, h // 2), col[3:], fill='black'); x = 70
                for i, t in enumerate(tiles):
                    if i and i % len(BGS) == 0:
                        x += 6
                    row.paste(t, (x, 0)); x += t.width + 3
                rows.append(row)
            hdr = 16
            sh = Image.new('RGB', (rows[0].width, hdr + sum(r.height + 3 for r in rows)), (150, 150, 150))
            ImageDraw.Draw(sh).text((2, 2), f"{lk} | " + ' | '.join(f"{nm} {boxes[nm][0]}" for nm in grp) + f" | each: {', '.join(BGS)} at {Z}x", fill='black')
            y = hdr
            for r in rows:
                sh.paste(r, (0, y)); y += r.height + 3
            fn = f'{slug}__R{k // 3}.png'; sh.save(out / fn)
            ent['sheets'].append({'file': fn, 'kind': 'regions', 'regions': {nm: {'box': boxes[nm][0], 'anchor': boxes[nm][1]} for nm in grp},
                                  'backgrounds': list(BGS), 'zoom': Z})
        for k in range(0, 8, 4):
            rows = []
            for col in COLORS[k:k + 4]:
                Cc, F, B = C[col]; tiles = [to_img(flatten(Cc, BACKGROUNDS[bg])) for bg in ('white', 'black', 'magenta')]
                tiles.append(to_img(flatten(F, BACKGROUNDS['magenta'])))
                tiles.append(to_img(flatten(B, BACKGROUNDS['magenta'])) if B is not None else Image.new('RGB', (512, 512), (90, 90, 90)))
                tiles = [t.resize((256, 256), Image.LANCZOS) for t in tiles]
                row = Image.new('RGB', (70 + 5 * 260, 256), 'white'); ImageDraw.Draw(row).text((2, 120), col[3:], fill='black')
                for i, t in enumerate(tiles):
                    row.paste(t, (70 + i * 260, 0))
                rows.append(row)
            sh = Image.new('RGB', (rows[0].width, 16 + sum(r.height + 3 for r in rows)), (150, 150, 150))
            ImageDraw.Draw(sh).text((2, 2), f'{lk} overview: composite on white | black | magenta | FRONT plane alone | BACK plane alone (grey = no back layer), 0.5x', fill='black')
            y = 16
            for r in rows:
                sh.paste(r, (0, y)); y += r.height + 3
            fn = f'{slug}__O{k // 4}.png'; sh.save(out / fn)
            ent['sheets'].append({'file': fn, 'kind': 'overview', 'colours': list(COLORS[k:k + 4])})
        index[lk] = ent
        print(lk, len(ent['sheets']), flush=True)
    (out / 'SHEETS.json').write_text(json.dumps(index, indent=1))


if __name__ == '__main__':
    main()
