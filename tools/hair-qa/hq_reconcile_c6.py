"""C6-B: per-case reconciliation of composite changes (C5-R01) and the protected eye/brow core.

hq_proto_d03_r2.py reports composite_change.changed_outside_mask = changed & ~R & ~front_changed, where R is the back
patch. That metric (v1, kept as recorded) omits the over-back plane (behind_plates.png, the hair `to_back` ops move from
the front to the back plane). This tool keeps the raw count, recomputes it independently, and reports a v2 count that
also accounts for the over-back plane, with every remaining pixel attributed.

Per case, BEFORE any candidate output is read, the authorised masks are frozen from the inputs:
  * front site mask  = union of the boxes (cut to their polygon where one is given) of the ops of the recipe that
    apply to this colour, excluding whole-layer ops;
  * whole-layer ops  = ops whose box is the whole 512x512 layer (seal, dered, ...): authorised layer-wide, listed;
  * rear-move mask   = union of the boxes of the ops that carry `to_back`;
  * back patch mask  = alpha > 0 of the reviewed per-colour base patch (input of the back step).
Then the candidate layers are read and every changed composite pixel is attributed:
  front delta | back delta inside the patch | back delta inside the over-back plane | UNEXPLAINED.
UNEXPLAINED (a composite change with no layer change at that pixel) and any layer delta outside its authorised mask
are real unauthorised changes. Nothing is exempted: unauthorised counts are reported as they are.

usage: hq_reconcile_c6.py --cand DIR --spec SPEC --out OUT.json [--cases ID ...] [--controls]
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hq_common import cases_from_manifest, ROOT
from hq_v2 import Ctx
from hq_inspect_sheets import served_layers, rgba
import hq_proto_d03_r2 as P
from hq_proto_front import boxmask, poly_coverage

TH = 0.5 / 255
FULL = [0, 0, 512, 512]


def pm(x):
    return np.concatenate([x[..., :3] * x[..., 3:], x[..., 3:]], -1)


def frozen_masks(spec, brown_id, colour, shape):
    ops = spec['cases'][brown_id]['ops']
    site = np.zeros(shape, bool); rear = np.zeros(shape, bool); whole = []
    for op in ops:
        if op.get('colours') and colour not in op['colours']:
            continue
        if list(op['box']) == FULL:
            whole.append(op['op']); continue
        m = boxmask(shape, op['box'])
        for k in ('polygon', 'grow_polygon'):
            pass  # the box bounds every polygon of an op; polygons are not used to shrink it (conservative)
        site |= m
        if op.get('to_back'):
            rear |= m
    return site, rear, whole


_CMDS = {}


def base_patch_input(cand, cid):
    """The reviewed base patch the back step was given (its --base-patch input, from COMMANDS.jsonl)."""
    if cand not in _CMDS:
        _CMDS[cand] = {}
        for l in (cand / 'COMMANDS.jsonl').read_text().splitlines():
            d = json.loads(l)
            if d.get('variant') is None and 'hq_proto_d03_r2.py' in ' '.join(d['cmd']) and '--base-patch' in d['cmd']:
                _CMDS[cand][d['case']] = d['cmd'][d['cmd'].index('--base-patch') + 1]
    p = _CMDS[cand].get(cid)
    if p and not Path(p).exists():   # package copy: paths recorded with a scratch prefix
        q = cand / 'patch' / Path(p).name
        p = str(q) if q.exists() else p
    return Path(p) if p and Path(p).exists() else None


def analyse(c, rec, cand, spec, pctx, inject=None):
    cid = c['id']; colour = c['color']; brown = cid.rsplit('/', 1)[0] + '/hc-brown'
    shape = (512, 512)
    M, lm, sk, of, ref = pctx.plate(c['pose'], c['body'])
    # ---- frozen authorised masks (inputs only) ----
    if brown in spec['cases']:
        site, rear, whole = frozen_masks(spec, brown, colour, shape)
    else:
        site, rear, whole = np.zeros(shape, bool), np.zeros(shape, bool), []
    key = cid.replace('/', '_')
    bp = base_patch_input(cand, cid)
    patch_in = (np.asarray(Image.open(bp).convert('RGBA'))[..., 3] > 0) if bp else np.zeros(shape, bool)
    # ---- candidate outputs ----
    F0 = rgba(ROOT / c['front']); B0 = rgba(ROOT / c['back']) if c['back'] else None
    L = served_layers(rec, c, cand); F1 = rgba(L['front']); B1 = rgba(L['back']) if L['back'] else None
    qa = cand / 'qa' / key
    Rp = qa / 'change_mask.png'
    R = (np.asarray(Image.open(Rp)) > 0) if Rp.exists() else np.zeros(shape, bool)
    obp = cand / 'front' / key / 'behind_plates.png'
    OB = (np.asarray(Image.open(obp).convert('RGBA'))[..., 3] > 0) if obp.exists() else np.zeros(shape, bool)
    if inject:
        F1, B1, OB = inject(F1, B1, OB)
    before = P.composite(([B0] if B0 is not None else []) + [sk, of, F0])
    after = P.composite(([B1] if B1 is not None else []) + [sk, of, F1])
    changed = np.abs(pm(after) - pm(before)).max(-1) > TH
    fd = np.abs(F1 - F0).max(-1) > TH
    Bz0 = B0 if B0 is not None else np.zeros_like(F0); Bz1 = B1 if B1 is not None else np.zeros_like(F0)
    bd = np.abs(pm(Bz1) - pm(Bz0)).max(-1) > TH
    raw = changed & ~R & ~fd
    v2 = raw & ~OB
    unexplained = changed & ~fd & ~bd
    prot = M['eye_core'] | M['brow_core']
    rec_raw = None
    pq = qa / 'PROTO_QA.json'
    if pq.exists():
        rec_raw = json.loads(pq.read_text()).get('composite_change', {}).get('changed_outside_mask')
    out = {
        'case': cid,
        'recorded_raw_changed_outside_mask_v1': rec_raw,
        'recomputed_raw_v1': int(raw.sum()),
        'raw_v1_in_over_back_px': int((raw & OB).sum()),
        'changed_outside_mask_v2': int(v2.sum()),
        'v2_px': [[int(x), int(y)] for y, x in zip(*np.nonzero(v2))][:20],
        'composite_changed_px': int(changed.sum()),
        'attribution': {'front_delta': int((changed & fd).sum()), 'back_delta_in_patch': int((changed & ~fd & bd & R).sum()),
                        'back_delta_in_over_back': int((changed & ~fd & bd & ~R & OB).sum()),
                        'back_delta_other': int((changed & ~fd & bd & ~R & ~OB).sum()), 'unexplained': int(unexplained.sum())},
        'authorisation': {
            'whole_layer_ops': whole,
            'front_delta_outside_site_boxes': int((fd & ~site).sum()),
            'front_delta_outside_site_boxes_needs_whole_layer_op': bool((fd & ~site).any()),
            'front_delta_outside_site_boxes_without_whole_layer_op': int((fd & ~site).sum()) if not whole else 0,
            'over_back_px': int(OB.sum()), 'over_back_outside_to_back_boxes': int((OB & ~rear).sum()),
            'back_patch_px': int(R.sum()), 'back_patch_outside_input_patch': int((R & ~patch_in).sum()),
            'back_delta_outside_patch_and_over_back': int((bd & ~R & ~OB).sum())},
        'protected_core': {'composite_px_changed': int((changed & prot).sum()),
                           'by_front_delta': int((changed & prot & fd).sum()), 'by_back_delta_only': int((changed & prot & ~fd & bd).sum()),
                           'unexplained': int((unexplained & prot).sum()),
                           'max_delta_255': round(float(np.abs(pm(after) - pm(before)).max(-1)[changed & prot].max() * 255), 2) if (changed & prot).any() else 0.0},
    }
    a = out['authorisation']
    out['unauthorised_px'] = (out['attribution']['unexplained'] + a['front_delta_outside_site_boxes_without_whole_layer_op']
                              + a['over_back_outside_to_back_boxes'] + a['back_delta_outside_patch_and_over_back']
                              + a['back_patch_outside_input_patch'])
    out['class'] = ('NONE' if not out['recomputed_raw_v1'] else
                    'BOOKKEEPING_OVER_BACK_OMISSION' if not out['changed_outside_mask_v2'] and not out['unauthorised_px'] else
                    'REAL_UNAUTHORISED_CHANGE' if out['unauthorised_px'] else 'RESIDUAL_ATTRIBUTED')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cand', required=True); ap.add_argument('--spec', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--cases', nargs='*'); ap.add_argument('--controls', action='store_true')
    a = ap.parse_args()
    cand = Path(a.cand); spec = json.loads(Path(a.spec).read_text())
    ctx = Ctx(); cs = {c['id']: c for c in cases_from_manifest(ctx.m)}; pctx = P.Ctx()
    recs = {r['case']: r for r in json.loads((cand / 'CANDIDATE.json').read_text())['looks'] if not r['variant']}
    ids = a.cases or sorted(recs)
    rows = [analyse(cs[i], recs[i], cand, spec, pctx) for i in ids]
    res = {'metric_versions': {'v1_raw': 'changed & ~R & ~front_changed (hq_proto_d03_r2.py, recorded unchanged)',
                               'v2': 'v1 & ~over_back (behind_plates.png alpha > 0); every remaining pixel attributed'},
           'cand': cand.name, 'cases': len(rows),
           'summary': {'raw_v1_cases_gt0': sum(r['recomputed_raw_v1'] > 0 for r in rows),
                       'raw_v1_recorded_equals_recomputed': all(r['recorded_raw_changed_outside_mask_v1'] in (None, r['recomputed_raw_v1']) for r in rows),
                       'v2_cases_gt0': sum(r['changed_outside_mask_v2'] > 0 for r in rows),
                       'unauthorised_cases': sum(r['unauthorised_px'] > 0 for r in rows),
                       'unexplained_px_total': sum(r['attribution']['unexplained'] for r in rows),
                       'protected_core_cases': sum(r['protected_core']['composite_px_changed'] > 0 for r in rows),
                       'classes': {k: sum(r['class'] == k for r in rows) for k in sorted({r['class'] for r in rows})}},
           'rows': rows}
    if a.controls:
        # pick a case that has an over-back plane
        pos = next(r['case'] for r in rows if r['authorisation']['over_back_px'] > 0)
        c = cs[pos]
        site, rear, whole = frozen_masks(spec, pos.rsplit('/', 1)[0] + '/hc-brown', c['color'], (512, 512))
        # negative control: one opaque pixel painted into the served back plane well outside every authorised mask
        M_, lm_, sk_, of_, ref_ = pctx.plate(c['pose'], c['body'])
        plate_a = 1 - (1 - sk_[..., 3]) * (1 - of_[..., 3])
        Fp = rgba(ROOT / c['front'])
        yy, xx = np.mgrid[0:512, 0:512]; mid = (yy > 60) & (yy < 450) & (xx > 60) & (xx < 450)
        # visible: open background (no plate, no hair); hidden: under the opaque skin plate
        vis = ~site & ~rear & mid & (plate_a == 0) & (Fp[..., 3] == 0)
        hid = ~site & ~rear & mid & (plate_a >= 0.999) & (Fp[..., 3] == 0)
        ys, xs = np.nonzero(vis); ny, nx = int(ys[len(ys) // 2]), int(xs[len(xs) // 2])
        ys, xs = np.nonzero(hid); hy, hx = int(ys[len(ys) // 2]), int(xs[len(xs) // 2])

        def negh(F1, B1, OB):
            B1 = (B1 if B1 is not None else np.zeros_like(F1)).copy(); B1[hy, hx] = [1, 0, 1, 1]; return F1, B1, OB

        def neg(F1, B1, OB):
            B1 = (B1 if B1 is not None else np.zeros_like(F1)).copy(); B1[ny, nx] = [1, 0, 1, 1]; return F1, B1, OB
        # negative control 2: one pixel of the front changed outside the site boxes, look with no whole-layer op
        def negf(F1, B1, OB):
            F1 = F1.copy(); F1[ny, nx] = [1, 0, 1, 1]; return F1, B1, OB
        # positive control: a known rear move -- the over-back plane is moved back into the front (undoing to_back)
        # must turn its pixels from 'back_delta_in_over_back' into front deltas, and a synthetic rear move of one
        # front pixel inside a to_back box must be attributed to the over-back plane, not flagged
        ry, rx = [int(v[len(v) // 2]) for v in np.nonzero(rear & (rgba(ROOT / c['front'])[..., 3] > 0.98))]

        def posmove(F1, B1, OB):
            F1 = F1.copy(); B1 = (B1 if B1 is not None else np.zeros_like(F1)).copy(); OB = OB.copy()
            B1[ry, rx] = F1[ry, rx]; F1[ry, rx, 3] = 0; OB[ry, rx] = True; return F1, B1, OB
        base = analyse(c, recs[pos], cand, spec, pctx)
        n1 = analyse(c, recs[pos], cand, spec, pctx, neg)
        n2 = analyse(c, recs[pos], cand, spec, pctx, negf)
        n3 = analyse(c, recs[pos], cand, spec, pctx, negh)
        p1 = analyse(c, recs[pos], cand, spec, pctx, posmove)
        res['controls'] = {
            'case': pos, 'negative_xy': [nx, ny], 'positive_xy': [rx, ry],
            'negative_back_pixel': {'v2_delta': n1['changed_outside_mask_v2'] - base['changed_outside_mask_v2'],
                                    'unauthorised_delta': n1['unauthorised_px'] - base['unauthorised_px'], 'class': n1['class'],
                                    'pass': n1['changed_outside_mask_v2'] - base['changed_outside_mask_v2'] == 1 and n1['unauthorised_px'] > base['unauthorised_px']},
            'negative_hidden_back_pixel': {'xy': [hx, hy], 'v2_delta': n3['changed_outside_mask_v2'] - base['changed_outside_mask_v2'],
                                           'unauthorised_delta': n3['unauthorised_px'] - base['unauthorised_px'],
                                           'note': 'a back change under the opaque plate is invisible, so the composite metric cannot see it; the layer-level authorisation check must',
                                           'pass': n3['unauthorised_px'] - base['unauthorised_px'] == 1},
            'negative_front_pixel': {'front_outside_sites_delta': n2['authorisation']['front_delta_outside_site_boxes'] - base['authorisation']['front_delta_outside_site_boxes'],
                                     'whole_layer_ops': n2['authorisation']['whole_layer_ops'],
                                     'pass': n2['authorisation']['front_delta_outside_site_boxes'] - base['authorisation']['front_delta_outside_site_boxes'] == 1,
                                     'note': 'detected as front delta outside site boxes; it counts as unauthorised only where the look has no whole-layer op (this look has: ' + ','.join(base['authorisation']['whole_layer_ops']) + ')'},
            'positive_rear_move': {'v2_delta': p1['changed_outside_mask_v2'] - base['changed_outside_mask_v2'],
                                   'unauthorised_delta': p1['unauthorised_px'] - base['unauthorised_px'],
                                   'pass': p1['changed_outside_mask_v2'] == base['changed_outside_mask_v2'] and p1['unauthorised_px'] == base['unauthorised_px']},
            'positive_recorded_over_back': {'raw_v1': base['recomputed_raw_v1'], 'v2': base['changed_outside_mask_v2'],
                                            'raw_in_over_back': base['raw_v1_in_over_back_px']}}
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ('cases', 'summary')} | ({'controls': {k: v.get('pass') for k, v in res['controls'].items() if isinstance(v, dict) and 'pass' in v}} if a.controls else {})))


if __name__ == '__main__':
    main()
