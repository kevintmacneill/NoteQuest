#!/usr/bin/env python3
"""Build a consolidated full-colour correction CANDIDATE (private, reversible) and QA every look.

For every one of the 288 looks (or --only ids):
  1. front: if the reviewed recipe (spec entry of the plan's source colour, normally hc-brown) has front ops,
     hq_proto_front.py --spec-case <source id> builds this colour's front COPY (refused unless the front alpha
     is byte-identical to the source look's);
  2. back: if the reviewed source patch has any alpha, hq_proto_recolour.py carries it to this colour (alpha
     kept exactly, RGB re-derived from this colour's own hair); the source colour uses the patch as is;
  3. QA: hq_proto_d03_r2.py --front/--base-patch writes the full v1/v2/anatomy QA (PROTO_QA.json).
Looks with neither are still QA'd (unchanged). Every command, exit code and duration goes to COMMANDS.jsonl;
CANDIDATE.json records per-look inputs/outputs with SHA-256 and the disposition (changed / unchanged / blocked).
A layer whose recipe changes no decoded pixel keeps the PUBLISHED FILE (bytes and path), never a re-encode; every
look records byte, decoded-RGBA and serving identity per layer ('identity') separately from composite change
('composite_px_changed', 'visible_change'). 'changed' means at least one served layer differs in decoded RGBA.
Nothing is written into assets/. Intent stays UNRESOLVED; nothing here accepts or clears a look.

    python3 -I tools/hair-qa/hq_candidate.py --plan <plan.json> --out <dir> [--jobs 4] [--only <id> ...]

plan.json: {"revision": "c2", "source_colour": "hc-brown", "front_spec": "front_spec_c2.json",
            "sites": "proto_sites_c2.json", "patches": {"<style/pose source id>": "<patch_only.png>"},
            "variants": {"<source id>": ["alt_opaque"]}}
"""
import argparse, glob, hashlib, json, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hq_common import cases_from_manifest, load_manifest, ROOT


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(cmd, log):
    t = time.time()
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    log.append({'cmd': [str(c) for c in cmd], 'exit': r.returncode, 'seconds': round(time.time() - t, 2),
                'stderr_tail': r.stderr[-600:] if r.returncode else ''})
    return r.returncode


def one(c, plan, out, variant=None):
    rev, src_col = plan['revision'], plan['source_colour']
    sid = c['id'].rsplit('/', 1)[0] + '/' + src_col
    slug = c['id'].replace('/', '_') + (f'#{variant}' if variant else '')
    spec = json.loads((HERE / plan['front_spec']).read_text())['cases']
    log, rec = [], {'case': c['id'], 'variant': variant, 'source_recipe': sid,
                    'published': {'front': {'path': c['front'], 'sha256': sha(ROOT / c['front'])},
                                  'back': ({'path': c['back'], 'sha256': sha(ROOT / c['back'])} if c['back'] else None)}}
    front = None; over_back = None
    if (sid + (f'#{variant}' if variant else '')) in spec:
        fo = out / 'front' / slug
        cmd = ['python3', '-I', 'hq_proto_front.py', '--spec', plan['front_spec'], '--case', c['id'], '--spec-case', sid,
               '--out', fo, '--revision', rev] + (['--variant', variant] if variant else [])
        if plan['patches'].get(sid):   # the reviewed back patch counts as cover for the seal op (its alpha is colour-invariant)
            cmd += ['--under-patch', plan['patches'][sid]]
        if run(cmd, log):
            rec['disposition'] = 'blocked'; rec['blocked_at'] = 'front'; return rec, log
        front = glob.glob(f'{fo}/*-{rev}proto.webp')[0]
        fq = json.loads((fo / 'FRONT_QA.json').read_text())
        if fq['front_px_changed'] == 0:
            # the recipe changed no decoded pixel: keep the published bytes, never a re-encode
            rec['front_recipe'] = {'ran': True, 'px_changed': 0, 'result': 'no pixel change; published file retained',
                                   'reencoded_copy_discarded': str(Path(front).relative_to(out))}
            front = None
        else:
            rec['front'] = {'path': str(Path(front).relative_to(out)), 'sha256': sha(front), 'px_changed': fq['front_px_changed'],
                            'px_changed_outside_op_boxes': fq['front_px_changed_outside_op_boxes'],
                            'shield_reverted_px': sum(o['reverted_on_eye_brow_shield_px'] for o in fq['ops'])}
            if fq.get('behind_plates_px'):   # `to_back` hair: goes over the back layer, under the plates
                over_back = str(fo / fq['behind_plates'])
                rec['behind_plates'] = {'path': str(Path(over_back).relative_to(out)), 'sha256': sha(over_back), 'px': fq['behind_plates_px']}
    patch = None
    src_patch = plan['patches'].get(sid)
    if src_patch and (np.asarray(Image.open(src_patch).convert('RGBA'))[..., 3] > 0).any():
        if c['color'] == src_col:
            patch = src_patch
        else:
            patch = str(out / 'patch' / f'{slug}.png'); (out / 'patch').mkdir(parents=True, exist_ok=True)
            if run(['python3', '-I', 'hq_proto_recolour.py', '--patch', src_patch, '--source-case', sid, '--case', c['id'],
                    '--out', patch], log):
                rec['disposition'] = 'blocked'; rec['blocked_at'] = 'recolour'; return rec, log
        rec['base_patch'] = {'source': src_patch, 'source_sha256': sha(src_patch), 'path': patch, 'sha256': sha(patch)}
    qo = out / 'qa' / slug
    cmd = ['python3', '-I', 'hq_proto_d03_r2.py', '--sites-file', plan['sites'], '--case', c['id'], '--revision',
           rev + (f'-{variant}' if variant else ''), '--out', qo] + (['--front', front] if front else []) + \
          (['--base-patch', patch] if patch else []) + (['--over-back', over_back] if over_back else [])
    if run(cmd, log):
        rec['disposition'] = 'blocked'; rec['blocked_at'] = 'qa'; return rec, log
    q = json.loads((qo / 'PROTO_QA.json').read_text())
    if q.get('no_change'):
        rec['composite_px_changed'] = 0
    else:
        backs = glob.glob(f'{qo}/*back*-{rev}*.webp')
        if backs and (patch or over_back):
            rec['back'] = {'path': str(Path(backs[0]).relative_to(out)), 'sha256': sha(backs[0])}
        rec['composite_px_changed'] = q['composite_change']['pixels_changed']
    rec['identity'] = identity(c, rec, out)
    modified = any(v['served'] == 'candidate' and not v['rgba_equal_published'] for v in rec['identity'].values())
    rec['disposition'] = 'changed' if modified else 'unchanged'
    rec['visible_change'] = bool(rec['composite_px_changed'])
    return rec, log


def identity(c, rec, out):
    """Byte, decoded-RGBA and serving identity per layer, measured, never inferred from a pixel count."""
    res = {}
    for ln in ('front', 'back'):
        pub = c[ln]
        if rec.get(ln):
            p = out / rec[ln]['path']
            served = 'candidate'
        elif pub:
            p = ROOT / pub
            served = 'published'
        else:
            continue
        pb = (ROOT / pub).read_bytes() if pub else None
        cb = Path(p).read_bytes()
        if pub:
            a = np.asarray(Image.open(ROOT / pub).convert('RGBA')); b = np.asarray(Image.open(p).convert('RGBA'))
            rgba_eq = bool(np.array_equal(a, b)); diff = int((a != b).any(-1).sum())
        else:
            rgba_eq, diff = False, None
        res[ln] = {'served': served, 'path': str(pub if served == 'published' else rec[ln]['path']),
                   'sha256': hashlib.sha256(cb).hexdigest(), 'published_layer_present': bool(pub), 'byte_equal_published': pb == cb,
                   'rgba_equal_published': rgba_eq, 'rgba_px_differing': diff}
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--jobs', type=int, default=4); ap.add_argument('--only', nargs='*')
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text()); out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    m, _ = load_manifest(); cases = cases_from_manifest(m)
    if a.only:
        cases = [c for c in cases if c['id'] in a.only]
    jobs = [(c, None) for c in cases]
    for sid, vs in plan.get('variants', {}).items():
        jobs += [(c, v) for c in cases if c['id'].rsplit('/', 1)[0] == sid.rsplit('/', 1)[0] for v in vs]
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(lambda j: one(j[0], plan, out, j[1]), jobs))
    recs = [r for r, _ in res]
    with open(out / 'COMMANDS.jsonl', 'w') as f:
        for (r, log) in res:
            for e in log:
                f.write(json.dumps({'case': r['case'], 'variant': r['variant'], **e}) + '\n')
    summary = {d: sum(1 for r in recs if r['disposition'] == d and not r['variant']) for d in ('changed', 'unchanged', 'blocked')}
    json.dump({'plan': plan, 'plan_sha256': sha(a.plan), 'summary': summary, 'looks': recs}, open(out / 'CANDIDATE.json', 'w'), indent=1)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
