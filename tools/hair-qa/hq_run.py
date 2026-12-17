#!/usr/bin/env python3
"""NoteQuest hair boundary QA v1: run the automated suite over every published combination.

    python3 -I tools/hair-qa/hq_run.py --matrix <NoteQuest_Hair_QA_Matrix_v1.json> --out <new dir>

Read-only on assets/. Writes into --out (must not exist): inventory, frozen masks, CASES.json/csv,
per-case evidence panels, contact sheets, legacy crosswalk. Exit 0 = suite ran to completion
(including cases that FAIL); exit 2 = baseline/inventory integrity failure (nothing evaluated).
Automated results are triage; they never approve a case.
"""
import argparse, csv, hashlib, io, json, platform, subprocess, sys, time
from pathlib import Path

import numpy as np
import PIL, scipy, skimage
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import (ROOT, MANIFEST, BASELINE_COMMIT, MANIFEST_BLOB, SAFE, POSES, BODIES, COLORS,
                       load_manifest, cases_from_manifest, load_rgba, sha256_bytes, sha256_file,
                       git_blob_sha, write_json, to_img, flatten, BACKGROUNDS)
from hq_masks import plate_masks
from hq_measure import measure_case, plate_reference
from hq_evidence import panel, contact_sheet, review_view
from hq_legacy import legacy_straight_edges

HERE = Path(__file__).resolve().parent
TESTS = ['HQ-%02d' % i for i in range(20)]
STATUS = ('PASS', 'FAIL', 'NOT_APPLICABLE', 'BLOCKED', 'UNRESOLVED', 'NOT_RUN')

# Triage thresholds (runtime 512 px). Each is a flag for visual review, NOT a release criterion;
# rationale and fixture calibration are in THRESHOLDS.md. None replaces hair_check.py's thresholds.
T = {
    'visible_seam_px': 4,      # seam pixels with >= 25% background showing, per region
    'opening_px': 4,           # enclosed background openings <= 8 px wide, per region
    'eye_core_solid': 1, 'eye_core_haze': 5,
    'brow_core_solid': 10,
    'island_px': 3, 'island_alpha': 0.10,
    'faint_haze_px': 20, 'fringe_light_px': 30, 'transition_ratio': 3.5,
    'straight_hairline': 18, 'crown_bare_px': 10, 'back_detached_px': 20, 'skin_matte_px': 6,
}


def run_git(*a):
    try:
        return subprocess.run(['git', '-C', str(ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()
    except Exception as e:  # noqa
        return f'ERROR {e}'


def inventory(m, raw, matrix):
    errs, files = [], {}
    head = run_git('rev-parse', 'HEAD')
    blob = git_blob_sha(raw)
    if blob != MANIFEST_BLOB:
        errs.append(f'manifest blob {blob} != frozen {MANIFEST_BLOB}')
    committed = run_git('rev-parse', f'{BASELINE_COMMIT}:{MANIFEST}')
    if committed != MANIFEST_BLOB:
        errs.append(f'baseline commit manifest blob {committed} != {MANIFEST_BLOB}')
    cases = cases_from_manifest(m)
    ids = [c['id'] for c in cases]
    if len(ids) != 288 or len(set(ids)) != 288:
        errs.append(f'{len(ids)} cases ({len(set(ids))} unique), expected 288')
    mx = {c['id']: c for c in matrix['cases']}
    if set(mx) != set(ids):
        errs.append(f'matrix/manifest membership differs: {sorted(set(mx) ^ set(ids))[:6]}')
    if matrix.get('baseline_commit') != BASELINE_COMMIT or matrix.get('manifest_git_blob') != MANIFEST_BLOB:
        errs.append('matrix baseline/blob does not match the frozen baseline')
    for c in cases:
        x = mx.get(c['id'])
        if x and (x['layers'] != c['layers'] or x['front'] != c['front'] or x['back'] != c['back']):
            errs.append(f"{c['id']}: matrix layer list/order differs from manifest")
        if c['pose'] not in c['front'] or (c['back'] and c['pose'] not in c['back']):
            errs.append(f"{c['id']}: hair path not in its own pose folder (fallback?)")
        if f"-{c['style']}-{c['color']}-front-" not in c['front']:
            errs.append(f"{c['id']}: front path does not name its style/colour")
    allp = sorted({p for c in cases for p in c['layers']})
    for p in allp:
        rec = {'path': p}
        try:
            arr, b = load_rgba(p)
            rec['sha256'] = sha256_bytes(b)
            rec['bytes'] = len(b)
            rec['suffix_ok'] = rec['sha256'][:12] == SAFE.match(p).group(1)
            im = Image.open(io.BytesIO(b))
            rec['size'] = list(im.size); rec['mode'] = im.mode
            rec['alpha_nonzero_px'] = int((arr[..., 3] > 0).sum())
            rec['alpha_partial_px'] = int(((arr[..., 3] > 0) & (arr[..., 3] < 1)).sum())
            box = Image.fromarray((arr[..., 3] * 255).astype(np.uint8)).point(lambda v: 255 if v > 24 else 0).getbbox()
            rec['touches_canvas_edge'] = bool(box and (box[0] == 0 or box[1] == 0 or box[2] == 512 or box[3] == 512))
            chunks = []
            i = 12
            while i < len(b) - 8:
                t = b[i:i + 4]; n = int.from_bytes(b[i + 4:i + 8], 'little'); chunks.append(t.decode('latin1')); i += 8 + n + (n & 1)
            rec['webp_chunks'] = chunks
            rec['lossy_rgb'] = 'VP8 ' in chunks
            if not rec['suffix_ok']: errs.append(f'{p}: filename hash suffix mismatch')
            if rec['size'] != [512, 512]: errs.append(f'{p}: size {rec["size"]}')
            if rec['alpha_nonzero_px'] == 0: errs.append(f'{p}: blank layer')
        except Exception as e:
            errs.append(f'{p}: {e}')
            rec['error'] = str(e)
        files[p] = rec
    return {'git_head': head, 'baseline_commit': BASELINE_COMMIT, 'manifest_sha256': sha256_bytes(raw),
            'manifest_git_blob': blob, 'cases': len(cases), 'files': files, 'errors': errs}, cases


def freeze_masks(m, out):
    land = json.loads((HERE / 'plate_landmarks_v1.json').read_text())
    rec, cache = {'landmarks_file_sha256': sha256_file(HERE / 'plate_landmarks_v1.json'),
                  'code_sha256': {f: sha256_file(HERE / f) for f in ('hq_masks.py', 'hq_common.py')}}, {}
    for pose in POSES:
        for body in BODIES:
            b = m['poses'][pose]['bodies'][body]
            M, lm = plate_masks(b['skin']['skin-2'], b['outfit']['of-cream'], land['ears'][f'{pose}/{body}'])
            d = out / 'masks' / f'{pose}-{body}'
            d.mkdir(parents=True, exist_ok=True)
            hashes = {}
            for k, v in M.items():
                p = d / f'{k}.png'
                Image.fromarray(v.astype(np.uint8) * 255).save(p, optimize=False)
                hashes[k] = hashlib.sha256(np.packbits(v).tobytes()).hexdigest()
            write_json(d / 'landmarks.json', lm)
            rec[f'{pose}/{body}'] = {'mask_bits_sha256': hashes, 'landmarks': lm,
                                     'plate': b['skin']['skin-2'], 'outfit': b['outfit']['of-cream']}
            sk, _ = load_rgba(b['skin']['skin-2']); of, _ = load_rgba(b['outfit']['of-cream'])
            cache[(pose, body)] = (M, lm, sk, of, plate_reference(sk, of))
    write_json(out / 'masks' / 'MASKS.json', rec)
    rec['frozen_sha256'] = sha256_file(out / 'masks' / 'MASKS.json')
    return rec, cache


def visible_seam(planes, M, name):
    C = planes['C']
    z = planes['seam'] & ndimage.binary_dilation(M[name], np.ones((5, 5), bool)) & ((1 - C) >= 0.25)
    return int(z.sum())


def statuses(c, r, planes, M, lm, inv_ok, recolor, pose_note, legacy):
    s, why = {}, {}

    def put(t, st, w=''):
        s[t] = st
        if w:
            why[t] = w

    put('HQ-00', 'PASS' if inv_ok else 'FAIL', '' if inv_ok else 'inventory errors')
    # HQ-01 ears (per visible ear)
    ear = []
    for side in ('l', 'r'):
        if not M[f'ear_{side}'].any():
            ear.append(f'{side}:NOT_APPLICABLE(far ear hidden)')
            continue
        vs = visible_seam(planes, M, f'ear_ring_{side}')
        op = r.get(f'leak_px_ear_ring_{side}', 0) - r.get(f'seam_px_ear_ring_{side}', 0)
        r[f'visible_seam_px_ear_ring_{side}'] = vs
        bad = vs >= T['visible_seam_px'] or op >= T['opening_px']
        ear.append(f'{side}:{"FAIL" if bad else "PASS"}(visible seam {vs}px, opening {max(op,0)}px)')
    put('HQ-01', 'FAIL' if any(':FAIL' in e for e in ear) else 'PASS', '; '.join(ear))
    # HQ-02 forehead
    f2 = []
    if r['hairline_straight_run'] >= T['straight_hairline']:
        f2.append(f"straight hairline run {r['hairline_straight_run']}px at {r['hairline_straight_seg']}")
    fm = int((planes['matte'] & (M['forehead_c'] | M['forehead_l'] | M['forehead_r'])).sum())
    if fm >= T['skin_matte_px']:
        f2.append(f'skin-coloured semi-transparent matte {fm}px at hairline')
    put('HQ-02', 'FAIL' if f2 else 'PASS', '; '.join(f2) or f"brow clearance min {r['brow_clearance_min']}px, soft band median {r['hairline_soft_band_median']}px")
    # HQ-03 temples
    t3 = []
    for side in ('l', 'r'):
        vs = visible_seam(planes, M, f'temple_{side}')
        op = r[f'leak_px_temple_{side}']
        r[f'visible_seam_px_temple_{side}'] = vs
        if vs >= T['visible_seam_px'] or op >= T['opening_px']:
            t3.append(f'temple_{side}: visible seam {vs}px, opening/leak {op}px')
    put('HQ-03', 'FAIL' if t3 else 'PASS', '; '.join(t3) or f"temple hairline dy(L-R) {r['temple_hairline_dy_lr']}")
    # HQ-04 brows/eyes
    e4 = []
    if r['eye_core_occluded_solid'] >= T['eye_core_solid'] or r['eye_core_occluded_haze'] >= T['eye_core_haze']:
        e4.append(f"hair over eye pixels: solid {r['eye_core_occluded_solid']}, haze {r['eye_core_occluded_haze']}")
    if e4:
        put('HQ-04', 'FAIL', '; '.join(e4))
    elif r['brow_core_occluded_solid'] >= T['brow_core_solid']:
        put('HQ-04', 'UNRESOLVED', f"fringe covers {r['brow_core_occluded_solid']} brow px; intended fringe overlap not established for this style")
    else:
        put('HQ-04', 'PASS', f"brow solid {r['brow_core_occluded_solid']}, brow haze {r['brow_core_occluded_haze']}")
    # HQ-05 side face / islands
    isl = r['island_px'] >= T['island_px'] and r['island_max_alpha'] >= T['island_alpha']
    s5 = [f"{r['island_count']} detached front fragments, {r['island_px']}px, max alpha {r['island_max_alpha']}"] if isl else []
    for side in ('l', 'r'):
        vs = visible_seam(planes, M, f'side_{side}')
        r[f'visible_seam_px_side_{side}'] = vs
        if vs >= T['visible_seam_px']:
            s5.append(f'cheek/jaw {side}: visible seam {vs}px')
    put('HQ-05', 'FAIL' if s5 else 'PASS', '; '.join(s5))
    # HQ-06 neck/nape
    vs = visible_seam(planes, M, 'nape')
    r['visible_seam_px_nape'] = vs
    op = r['leak_px_nape'] - r['seam_px_nape']
    put('HQ-06', 'FAIL' if vs >= T['visible_seam_px'] else ('UNRESOLVED' if op >= 10 else 'PASS'),
        f'nape visible seam {vs}px; enclosed opening {max(op,0)}px' + (' (hair/neck space: intent needs visual call)' if op >= 10 else ''))
    # HQ-07 collar/shoulder
    put('HQ-07', 'FAIL' if r['leak_px_collar'] >= T['opening_px'] else 'PASS', f"collar opening {r['leak_px_collar']}px, front hair over shirt {r['solid_shoulder']}px")
    # HQ-08 crown
    buzz = c['style'] == 'boy-buzz'
    if r['crown_bare_px'] >= T['crown_bare_px']:
        put('HQ-08', 'UNRESOLVED' if buzz else 'FAIL', f"crown not covered: {r['crown_bare_px']}px" + (' (see-through stubble by design)' if buzz else ''))
    else:
        put('HQ-08', 'PASS', f"crown bare {r['crown_bare_px']}px")
    # HQ-09 back plane
    if not r['back_present'] and (c.get('back') or r.get('back_declared')):
        put('HQ-09', 'FAIL', 'manifest declares a back plane but none was composited')
    elif not r['back_present']:
        put('HQ-09', 'NOT_APPLICABLE', 'manifest declares back: null')
    elif r['back_visible_px'] == 0:
        put('HQ-09', 'FAIL', 'back plane present but invisible')
    elif r['back_detached_px'] >= T['back_detached_px']:
        put('HQ-09', 'UNRESOLVED', f"{r['back_detached_px']}px of visible back hair not touching front hair/body (check tendril intent)")
    else:
        put('HQ-09', 'PASS', f"back visible {r['back_visible_px']}px")
    # HQ-10 edges
    e10 = []
    if r['faint_haze_px'] >= T['faint_haze_px']: e10.append(f"faint detached haze {r['faint_haze_px']}px")
    if r['fringe_light_px'] >= T['fringe_light_px']: e10.append(f"light fringe {r['fringe_light_px']}px (dL p95 {r['fringe_dL_p95']})")
    if r['transition_ratio'] >= T['transition_ratio']: e10.append(f"wide soft edge, transition ratio {r['transition_ratio']}")
    if r['skin_matte_px'] >= T['skin_matte_px']: e10.append(f"skin-coloured semi-transparent matte {r['skin_matte_px']}px")
    put('HQ-10', 'FAIL' if e10 else 'PASS', '; '.join(e10))
    put('HQ-11', pose_note[0], pose_note[1])
    put('HQ-12', recolor[0], recolor[1])
    put('HQ-13', 'NOT_APPLICABLE', 'only skin-2 is published; skin-2 contrast is covered by HQ-01..HQ-10. Other tones must be tested when painted.')
    put('HQ-14', 'BLOCKED', f"no trusted style reference contour available (private 1024 sources / registration studio). Raw: centroid dx/R {r.get('front_centroid_dx_R')}, hair top above head top {r.get('hair_top_minus_head_top')}px")
    put('HQ-15', 'NOT_RUN', 'filled by hq_browser.cjs results')
    put('HQ-16', 'PASS' if inv_ok else 'FAIL', f"front holes see-through {r['front_hole_seethrough_px']}px")
    put('HQ-17', 'NOT_RUN', 'suite-level: see FIXTURES.json')
    put('HQ-18', 'NOT_RUN', 'filled by hq_browser.cjs results')
    put('HQ-19', 'NOT_RUN', 'needs both visual dispositions')
    if legacy:
        why['legacy_straight_edge_proxy'] = legacy
    return s, why


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--matrix', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--no-panels', action='store_true')
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    t0 = time.time()
    m, raw = load_manifest()
    matrix = json.loads(Path(a.matrix).read_text())
    inv, cases = inventory(m, raw, matrix)
    inv['matrix_sha256'] = sha256_file(a.matrix)
    write_json(out / 'INVENTORY.json', inv)
    if inv['errors']:
        print('INVENTORY ERRORS:', *inv['errors'][:20], sep='\n  ')
        return 2
    masks, cache = freeze_masks(m, out)
    env = {'python': sys.version.split()[0], 'numpy': np.__version__, 'scipy': scipy.__version__,
           'scikit-image': skimage.__version__, 'pillow': PIL.__version__, 'platform': platform.platform(),
           'argv': sys.argv, 'code_sha256': {p.name: sha256_file(p) for p in sorted(HERE.glob('*.py'))},
           'thresholds': T}
    write_json(out / 'ENVIRONMENT.json', env)

    # pass 1: measure
    data = {}
    for c in cases:
        M, lm, sk, of, ref = cache[(c['pose'], c['body'])]
        F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
        r, boxes, planes = measure_case(F, B, sk, of, M, lm, ref)
        data[c['id']] = (c, r, boxes, F[..., 3], B[..., 3] if B is not None else None)

    # recolor fidelity (HQ-12): alpha identical to medium brown at same style/pose?
    recolor = {}
    for c, r, *_ in data.values():
        bid = f"{c['body']}/{c['style']}/{c['pose']}/hc-brown"
        Fa, Ba = data[c['id']][3], data[c['id']][4]
        Fb, Bb = data[bid][3], data[bid][4]
        d = float(np.abs(Fa - Fb).max())
        db = float(np.abs(Ba - Bb).max()) if Ba is not None and Bb is not None else 0.0
        iou = float(((Fa >= .5) & (Fb >= .5)).sum() / max(((Fa >= .5) | (Fb >= .5)).sum(), 1))
        r['recolor_front_alpha_maxdiff_vs_brown'] = round(d, 4)
        r['recolor_back_alpha_maxdiff_vs_brown'] = round(db, 4)
        r['recolor_iou_vs_brown'] = round(iou, 5)
        ok = d <= 1 / 255 + 1e-6 and db <= 1 / 255 + 1e-6 and (Ba is None) == (Bb is None)
        recolor[c['id']] = ('PASS' if ok else 'FAIL', f'front alpha max |diff| vs brown {d*255:.0f}/255, back {db*255:.0f}/255, IoU {iou:.4f}')
    # pose coherence (HQ-11): front coverage relative to head area per pose, per style/colour
    pose_note = {}
    for c, r, *_ in data.values():
        rel = {}
        for p in POSES:
            k = f"{c['body']}/{c['style']}/{p}/{c['color']}"
            M = cache[(p, c['body'])][0]
            Fa = data[k][3]
            rel[p] = float((Fa >= .5).sum()) / float(M['head'].sum())
        spread = (max(rel.values()) - min(rel.values())) / max(np.mean(list(rel.values())), 1e-6)
        r['pose_rel_hair_area'] = {p: round(v, 3) for p, v in rel.items()}
        note = f"hair area / head area by pose {', '.join(f'{p} {v:.2f}' for p, v in rel.items())}; spread {spread:.0%}"
        # fallback check: the manifest path for this pose differs from the other poses' paths
        paths = {p: data[f"{c['body']}/{c['style']}/{p}/{c['color']}"][0]['front'] for p in POSES}
        if len(set(paths.values())) != 3:
            pose_note[c['id']] = ('FAIL', 'pose reuses another pose\'s file (fallback)')
        else:
            pose_note[c['id']] = ('UNRESOLVED' if spread > 0.30 else 'PASS', note + (' (large change: visual check)' if spread > 0.30 else ''))

    rows, results = [], []
    pdir, sdir = out / 'panels', out / 'contact-sheets'
    pdir.mkdir(); sdir.mkdir()
    sheet_items = {}
    for cid, (c, r, boxes, Fa, Ba) in data.items():
        M, lm, sk, of, ref = cache[(c['pose'], c['body'])]
        F, _ = load_rgba(c['front']); B = load_rgba(c['back'])[0] if c['back'] else None
        _, _, planes = measure_case(F, B, sk, of, M, lm, ref)
        legacy = legacy_straight_edges(F[..., 3], B[..., 3] if B is not None else None, sk[..., 3])
        r['legacy_proxy_longest_edge_src_px'] = legacy[0][0] if legacy else 0
        st, why = statuses(c, r, planes, M, lm, True, recolor[cid], pose_note[cid],
                           f'longest straight visible edge {legacy[0][0]} source-px equivalent at {legacy[0][1]}-{legacy[0][2]}' if legacy else '')
        ev = f"panels/{cid.replace('/', '__')}.png"
        if not a.no_panels:
            panel(c, planes, boxes, lm, r).save(out / ev)
            review_view(c, planes, boxes, lm, k=3).save(out / ev.replace('.png', '.review.png'))
        sheet_items.setdefault((c['body'], c['style'], c['pose']), []).append((c['color'], planes['comp'], boxes))
        fp = {p: inv['files'][p]['sha256'] for p in c['layers']}
        res = {'id': cid, 'identity': {k: c[k] for k in ('body', 'style', 'pose', 'color', 'skin', 'outfit')},
               'layers': c['layers'], 'layer_sha256': fp,
               'mask_set': f"{c['pose']}/{c['body']}", 'tests': st, 'test_notes': why,
               'auto_flags': sorted({b[0] for b in boxes}), 'anomaly_boxes': boxes, 'metrics': r,
               'evidence': ev, 'claude_visual': 'NOT_RUN', 'chatgpt_visual': 'NOT_RUN'}
        results.append(res)
    for (body, style, pose), items in sheet_items.items():
        lm = cache[(pose, body)][1]
        order = {c: i for i, c in enumerate(COLORS)}
        items.sort(key=lambda t: order[t[0]])
        contact_sheet(f'{body}/{style}/{pose}  (top: cyan + anomaly boxes, below: magenta) 2x', items, lm).save(sdir / f'{body}__{style}__{pose}.png')
    write_json(out / 'CASES.json', {'baseline_commit': BASELINE_COMMIT, 'manifest_git_blob': MANIFEST_BLOB,
                                     'thresholds_are_triage_only': True, 'cases': results})
    with open(out / 'CASES.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['id', 'body', 'style', 'pose', 'color'] + TESTS + ['auto_flags', 'seam_px', 'seam_bg_energy', 'evidence', 'claude_visual', 'chatgpt_visual'])
        for x in results:
            i = x['identity']
            w.writerow([x['id'], i['body'], i['style'], i['pose'], i['color']] + [x['tests'][t] for t in TESTS] +
                       [' '.join(x['auto_flags']), x['metrics']['seam_px'], x['metrics']['seam_bg_energy'], x['evidence'], x['claude_visual'], x['chatgpt_visual']])
    print(f'{len(results)} cases evaluated in {time.time()-t0:.0f}s -> {out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
