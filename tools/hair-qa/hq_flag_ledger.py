#!/usr/bin/env python3
"""Flag-adjudication ledger: every outstanding automated flag of a candidate, with its reason, crops and a category.

For each look (served layers of the candidate: candidate copy where changed, published file where not) this
recomputes, with the unmodified checks:
  v1  hq_measure.measure_case + hq_run.statuses  -> status AND the 'why' string per check, anomaly boxes
  v2  hq_v2.measure_v2 + status_v2              -> status and reason per v2 check
and writes one ledger row per flag (v1 FAIL / UNRESOLVED / BLOCKED / NOT_RUN, v2 FAIL / UNRESOLVED). Each row gets
  * an evidence strip: the flag's anomaly boxes (or, without boxes, its anatomy region boxes) on the seven contract
    backgrounds (white, black, gray, cyan, magenta, yellow, checker) at up to 8x nearest;
  * the regional visual cells (8 colours x 11 regions, file per look in --findings) of the regions the check
    covers, after the reviewer's own probe adjudications (--adjud) are applied;
  * a category (v1 HQ-09 is always HELD, with the V2-HQ-09 semantic result quoted): GENUINE_REPAIRED (a visual DEFECT that a named C3 op repaired; re-inspection recorded separately),
    GENUINE_OPEN (visual DEFECT not repaired), INTENTIONAL (feature), NOT_HAIR (plate), UNRESOLVED (intent or
    visual call open), NO_VISIBLE_DEFECT (the regions were inspected and showed no defect: a candidate false
    positive, demonstrated only to the stated zoom/backgrounds), or the suite states BLOCKED / NOT_RUN.
Nothing is cleared: a category is an adjudication record for review, never a PASS, and no threshold, check or
historical flag is changed. The 72 legacy straight-edge FAILs are listed as HELD from the crosswalk (exact replay
needs the private 1024 sources).

    python3 -I tools/hair-qa/hq_flag_ledger.py --cand <dir> --findings <dir> --adjud <json> --out <dir> [--jobs 4]
"""
import argparse, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

BGS = ('white', 'black', 'gray', 'cyan', 'magenta', 'yellow', 'checker')
REGIONS = {  # which anatomy regions a check speaks about
    'HQ-01': ['ear'], 'HQ-02': ['hairline (forehead)'], 'HQ-03': ['temple l', 'temple r'],
    'HQ-04': ['eyebrow left', 'eyebrow right'], 'HQ-05': ['jaw (near side, below ear)', 'chin', 'temple l', 'temple r'],
    'HQ-06': ['nape side (hair at neck)', 'neck'], 'HQ-07': ['collar'], 'HQ-08': ['hairline (forehead)'],
    'HQ-09': ['@back'], 'HQ-10': ['*'], 'V2-HQ-10': ['*'], 'V2-HQ-09': ['@back'],
}
V2REG = {'ear': ['ear'], 'nape': ['nape side (hair at neck)', 'neck'], 'collar': ['collar'], 'jaw': ['jaw (near side, below ear)', 'chin'],
         'temple': ['temple l', 'temple r'], 'forehead': ['hairline (forehead)'], 'brow': ['eyebrow left', 'eyebrow right']}
KINDS = {'HQ-01': ('leak:ear', 'seam'), 'HQ-02': ('straight-hairline', 'skin-matte'), 'HQ-03': ('leak:temple', 'seam'),
         'HQ-04': ('over-',), 'HQ-05': ('island', 'leak:side', 'seam'), 'HQ-06': ('leak:nape', 'seam'), 'HQ-07': ('leak:collar',),
         'HQ-08': ('crown-bare',), 'HQ-09': ('back-detached',), 'HQ-10': ('faint-haze', 'skin-matte', 'island')}
ALL11 = ['hairline (forehead)', 'eyebrow left', 'eyebrow right', 'temple l', 'temple r', 'ear', 'jaw (near side, below ear)',
         'chin', 'neck', 'nape side (hair at neck)', 'collar']
MAP_ADJ = {'GENUINE': 'DEFECT', 'INTENTIONAL': 'INTENTIONAL', 'NOT_HAIR': 'PLATE', 'NO_VISIBLE_DEFECT': 'OK', 'UNRESOLVED': 'UNCERTAIN'}


def regions_for(check, why2):
    if check == 'V2-BOUNDARY':
        out = []
        for k, v in V2REG.items():
            if k in (why2 or ''):
                out += v
        return out or ['*']
    return REGIONS.get(check, [])


def cells_for(look_find, adj, look, col, regs):
    """Visual cell statuses of `regs` for one colour, after probe adjudications. Returns {region: (status, source)}."""
    if regs == ['*']:
        regs = ALL11
    out = {}
    for rg in regs:
        if rg == '@back':
            ov = [o for o in (look_find or {}).get('overview', []) if o.get('layer') == 'back']
            st = 'DEFECT' if any(o['status'] == 'DEFECT' for o in ov) else ('UNCERTAIN' if any(o['status'] == 'UNCERTAIN' for o in ov) else 'OK')
            out['back layer'] = (st, 'inspector overview (back plane alone on magenta, 0.5x)')
            continue
        st = ((look_find or {}).get('cells', {}).get(col, {}) or {}).get(rg)
        src = 'inspector 3x/4 backgrounds' if st else 'not inspected'
        for e in adj:
            if e['look'] == look and rg in e['regions'] and (e['colours'] == ['all'] or col in e['colours']):
                if e['category'] == 'GENUINE' and e.get('repair'):
                    # a repaired genuine defect counts as repaired only if the inspection of the CANDIDATE sees no defect
                    # left in that cell; otherwise it stays an open defect (repair attempted, residual seen)
                    if st in ('DEFECT', 'UNCERTAIN'):
                        st, src = 'DEFECT', (f"Claude 8x probe {e['probe']}: GENUINE; repair '{e['repair']}' applied but the "
                                             f"candidate inspection still records {st} here: open")
                    else:
                        st, src = 'REPAIRED', f"Claude 8x probe {e['probe']}: GENUINE; repaired by '{e['repair']}' (candidate cell {st or 'not inspected'})"
                else:
                    st, src = MAP_ADJ[e['category']], f"Claude 8x probe {e['probe']}: {e['category']}"
        out[rg] = (st or 'NOT_INSPECTED', src)
    return out


def category(check, status, cells):
    if status == 'BLOCKED':
        return 'BLOCKED', 'no trusted style reference contour (private 1024 sources / registration studio)'
    if status == 'NOT_RUN':
        return 'NOT_RUN', {'HQ-15': 'per-case slot; filled from the browser run (BROWSER_C3), never a pass claim here',
                           'HQ-17': 'suite-level fixtures (FIXTURES.json); not a per-case result',
                           'HQ-18': 'per-case slot; filled from the browser run (BROWSER_C3), never a pass claim here',
                           'HQ-19': 'needs both visual dispositions (owner + independent reviewer); not run'}.get(check, 'not run')
    sts = [s for s, _ in cells.values()]
    srcs = [src for _, src in cells.values()]
    if any(s == 'DEFECT' for s in sts):
        return 'GENUINE_OPEN', '; '.join(f'{r}: {src}' for r, (s, src) in cells.items() if s == 'DEFECT')
    if any(s == 'REPAIRED' for s in sts):
        return 'GENUINE_REPAIRED', '; '.join(sorted({src for (s, src) in cells.values() if s == 'REPAIRED'}))
    if any(s in ('UNCERTAIN', 'NOT_INSPECTED') for s in sts):
        return 'UNRESOLVED', 'visual call open in ' + ', '.join(r for r, (s, _) in cells.items() if s in ('UNCERTAIN', 'NOT_INSPECTED'))
    if any(s == 'INTENTIONAL' for s in sts):
        return 'INTENTIONAL', '; '.join(sorted({src for (s, src) in cells.values() if s == 'INTENTIONAL'}))
    if cells and all(s == 'PLATE' for s in sts):
        return 'NOT_HAIR', 'regions show only plate art (skin-plate record)'
    return 'NO_VISIBLE_DEFECT', ('regions inspected with no defect seen (' + '; '.join(sorted(set(srcs))) +
                                 '): candidate false positive of the threshold, demonstrated only to that zoom; 7-background strip attached')


def flat_boxes(bx):
    out = []
    for b in bx:
        if isinstance(b, dict):
            b = b.get('box')
        if b is None:
            continue
        if len(b) and isinstance(b[0], (list, tuple)):
            out += flat_boxes(b)
        elif len(b) == 4:
            out.append([int(v) for v in b])
    return out


def strip(C, boxes, out_png, title):
    from hq_common import flatten, to_img, BACKGROUNDS
    boxes = flat_boxes(boxes)
    x0 = max(min(b[0] for b in boxes) - 4, 0); y0 = max(min(b[1] for b in boxes) - 4, 0)
    x1 = min(max(b[2] for b in boxes) + 4, 512); y1 = min(max(b[3] for b in boxes) + 4, 512)
    w, h = x1 - x0, y1 - y0; z = int(max(2, min(8, 240 // max(w, h, 1))))
    tiles = [to_img(flatten(C, BACKGROUNDS[bg])).crop((x0, y0, x1, y1)).resize((w * z, h * z), Image.NEAREST) for bg in BGS]
    im = Image.new('RGB', (len(tiles) * (w * z + 3), h * z + 14), (50, 50, 50))
    for i, t in enumerate(tiles):
        im.paste(t, (i * (w * z + 3), 14))
    ImageDraw.Draw(im).text((2, 1), f'{title} box {x0},{y0},{x1},{y1} {z}x: ' + ' '.join(BGS), fill=(255, 255, 0))
    im.save(out_png, optimize=True)
    return [x0, y0, x1, y1], z


def one_look(job):
    cand, out, findings, adj, lk, cols = job
    from hq_common import cases_from_manifest, composite
    from hq_v2 import Ctx, measure_v2, status_v2
    from hq_measure import measure_case
    from hq_legacy import legacy_straight_edges
    from hq_inspect_sheets import served_layers, rgba
    from hq_proto_d03_r2 import anatomy_boxes
    import hq_run
    cand, out = Path(cand), Path(out)
    recs = {(r['case'], r['variant']): r for r in json.load(open(cand / 'CANDIDATE.json'))['looks']}
    ctx = Ctx(); cs = {c['id']: c for c in cases_from_manifest(ctx.m)}
    fp = Path(findings) / (lk.replace('/', '_') + '.json')
    look_find = json.loads(fp.read_text()) if fp.exists() else None
    rows = []
    for col in cols:
        cid = f'{lk}/{col}'; c = cs[cid]; M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
        L = served_layers(recs[(cid, None)], c, cand)
        F = rgba(L['front']); B = rgba(L['back']) if L['back'] else None
        r1, boxes, p1 = measure_case(F, B, sk, of, M, lm, ref)
        leg = legacy_straight_edges(F[..., 3], B[..., 3] if B is not None else None, sk[..., 3])
        st1, why1 = hq_run.statuses(c, r1, p1, M, lm, True, ('NOT_RUN', 'recolour invariant: suite-level (RECOLOR_INVARIANT.json)'),
                                    ('NOT_RUN', 'pose consistency: suite-level'),
                                    f'longest straight visible edge {leg[0][0]} source-px equivalent at {leg[0][1]}-{leg[0][2]}' if leg else '')
        r2, _ = measure_v2(F, B, sk, of, M, lm, ref, p1)
        st2, w2 = status_v2(r1, r2)
        side = 'r' if M['ear_r'].sum() > M['ear_l'].sum() else 'l'
        ab = anatomy_boxes(M, lm, F, ref, side)
        C = composite(([B] if B is not None else []) + [sk, of, F])
        flags = [(k, v, why1.get(k, '')) for k, v in st1.items() if v in ('FAIL', 'UNRESOLVED', 'BLOCKED', 'NOT_RUN') and k not in ('HQ-11', 'HQ-12')]
        flags += [(k, v, w2.get(k, '')) for k, v in st2.items() if v in ('FAIL', 'UNRESOLVED')]
        abx = {g: flat_boxes([ab[g]])[0] for g in ab if flat_boxes([ab[g]])}
        hit = lambda b, q: not (b[2] <= q[0] or q[2] <= b[0] or b[3] <= q[1] or q[3] <= b[1])
        for chk, stv, why in flags:
            regs = regions_for(chk, why)
            outside = False
            if regs == ['*'] and stv in ('FAIL', 'UNRESOLVED'):
                kb = flat_boxes([b for (k, b) in boxes if any(k.startswith(q) for q in KINDS.get(chk, KINDS['HQ-10']))])
                inter = [g for g, gb in abx.items() if any(hit(gb, q) for q in kb)]
                if kb and inter:
                    regs = inter
                elif kb:
                    outside = True
            cells = cells_for(look_find, adj, lk, col, regs)
            cat, reason = category(chk, stv, cells)
            if chk == 'HQ-09':
                cat, reason = 'HELD', (f"v1 HQ-09 is held (review); V2-HQ-09 semantic status {st2.get('V2-HQ-09')} ({w2.get('V2-HQ-09', '')}); "
                                       f"back-plane inspection: {cells.get('back layer', ('?',))[0]}")
            if outside and cat in ('NO_VISIBLE_DEFECT', 'INTENTIONAL', 'NOT_HAIR'):
                cat, reason = 'UNRESOLVED', 'anomaly boxes lie outside the 11 inspected regions; only the 0.5x overview covers them (strip attached)'
            row = {'case': cid, 'check': chk, 'status': stv, 'why': why, 'category': cat, 'reason': reason,
                   'cells': {k: {'status': s, 'source': src} for k, (s, src) in cells.items()}}
            if stv in ('FAIL', 'UNRESOLVED'):
                kinds = KINDS.get(chk, ())
                bx = [b for (k, b) in boxes if any(k.startswith(q) for q in kinds)] if kinds else []
                if not bx:
                    rr = ALL11 if regs == ['*'] else [g for g in regs if g in ab]
                    bx = [ab[g] for g in rr[:3]]
                bx = flat_boxes(bx)
                if bx:
                    png = out / 'strips' / f"{cid.replace('/', '__')}__{chk}.png"
                    png.parent.mkdir(parents=True, exist_ok=True)
                    row['strip'], row['strip_zoom'] = strip(C, bx, png, f'{cid} {chk} {stv}')
                    row['strip_png'] = str(png.relative_to(out))
                    # the strip zoom adapts to the box size (2x-8x): state the actual zoom in the reason
                    row['reason'] = row['reason'].replace('7-background strip attached', f"{row['strip_zoom']}x 7-background strip attached")
            rows.append(row)
        rows.append({'case': cid, 'check': 'legacy-proxy', 'status': 'INFO',
                     'why': why1.get('legacy_straight_edge_proxy', ''), 'category': 'HELD',
                     'reason': 'legacy straight-edge FAILs are HELD (owner decision 2026-11-29); proxy value only, not a replay'})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--cand', required=True); ap.add_argument('--findings', required=True); ap.add_argument('--adjud', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--jobs', type=int, default=4); ap.add_argument('--looks', nargs='*')
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    adj = json.load(open(a.adjud))['entries']
    from hq_common import cases_from_manifest, COLORS
    from hq_v2 import Ctx
    looks = sorted({c['id'].rsplit('/', 1)[0] for c in cases_from_manifest(Ctx().m)})
    if a.looks:
        looks = [l for l in looks if l in a.looks]
    jobs = [(a.cand, str(out), a.findings, adj, lk, list(COLORS)) for lk in looks]
    rows = []
    with ProcessPoolExecutor(a.jobs) as ex:
        for rr in ex.map(one_look, jobs):
            rows += rr
    from collections import Counter
    summ = {'rows': len(rows), 'by_check_category': {}, 'by_category': dict(Counter(r['category'] for r in rows))}
    for r in rows:
        summ['by_check_category'].setdefault(r['check'], Counter())[r['category']] += 1
    summ['by_check_category'] = {k: dict(v) for k, v in sorted(summ['by_check_category'].items())}
    summ['legacy_72'] = ('HELD: 72 legacy straight-edge FAILs = 9 style/pose edges x 8 colours (LEGACY_CROSSWALK.md); two named '
                         '(boy-wavy wave fringe, girl-ponytail walk temple), the other 7 only in a private sheet; exact replay BLOCKED '
                         '(needs private 1024 sources). Not dismissed, waived or re-decided here.')
    summ['not_cleared'] = 'No row is a PASS or a clearance; thresholds and checks are unchanged; historical flags are kept.'
    (out / 'LEDGER.json').write_text(json.dumps({'summary': summ, 'rows': rows}, indent=1))
    print(json.dumps(summ, indent=1)[:3000])


if __name__ == '__main__':
    main()
