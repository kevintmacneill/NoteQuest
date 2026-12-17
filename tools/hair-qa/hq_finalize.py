#!/usr/bin/env python3
"""Merge the run outputs into the final CASES.json/csv of the evidence package.

Inputs (all produced by the other hq_* scripts): run/CASES.json (hq_run.py), BROWSER.json and
BROWSER_COMPARE.json (hq_browser.cjs + hq_browser_compare.py), FIXTURES.json (hq_fixtures.py) and
the private reviewer record given by --visual. Writes CASES.json and CASES.csv to --out.

    python3 -I tools/hair-qa/hq_finalize.py --run R --browser B --fixtures F/FIXTURES.json --visual V.json --out PKG
"""
import argparse, csv, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hq_common import write_json

HERE = Path(__file__).resolve().parent
TESTS = [f'HQ-{i:02d}' for i in range(20)]
OFFLINE_MAX = 6.0      # /255: browser direct draw vs offline composite (decode differences only)
LEGACY_NAMED = {('boy-wavy', 'wave'): 'fringe (possible cut against face)',
                ('girl-ponytail', 'walk'): 'temple (possible cut against face)'}
ROOT = {
    'D-01': ('Hair edge and skin-plate edge are both anti-aliased and abut, so where both are partly '
             'transparent the composite stays partly transparent (demonstrated by plane arithmetic, '
             'and C-01 underlap removes most of it without changing opaque pixels).'),
    'D-02': ('Runtime factory re-encodes each composite with canvas.toBlob(image/webp), lossy '
             '(demonstrated in Chromium: alpha unchanged, RGB differs up to ~47/255).'),
    'D-03': 'Near-ear gap in the walk pose: hair contour does not reach the ear outline (hypothesis: extraction/registration of walk sources).',
    'D-04': 'Far-temple pinholes/wedge in wave girl styles (hypothesis: hairline cut against the turned plate; cause not demonstrated).',
    'D-05': 'Back plane ends short of neck/collar with squared ends (hypothesis: --back-below-ear / --max-y extraction limits).',
    'D-06': 'Detached hair fragments left after extraction (hypothesis: separation leftovers; not demonstrated).',
    'D-07': 'Pink/red specks inside hair on light colours (cause not demonstrated).',
}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True); ap.add_argument('--browser', required=True)
    ap.add_argument('--fixtures', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--visual', required=True, help='reviewer record (private), e.g. claude_visual_v1.json')
    a = ap.parse_args(argv)
    run = json.loads((Path(a.run) / 'CASES.json').read_text())
    bmeta = json.loads((Path(a.browser) / 'BROWSER.json').read_text())
    bcmp = json.loads((Path(a.browser) / 'BROWSER_COMPARE.json').read_text())
    fx = json.loads(Path(a.fixtures).read_text())
    vis = json.loads(Path(a.visual).read_text())
    fx_missed = [f['fixture'] for f in fx if f['kind'] == 'negative' and f['result'] != 'DETECTED']
    fx_clean_bad = [f['fixture'] for f in fx if f['kind'] == 'clean' and f['result'] != 'CLEAN_OK']
    hq17 = 'PASS' if not fx_missed and not fx_clean_bad else 'FAIL'
    bproblems = list(bcmp.get('problems', [])) + list(bmeta.get('problems', []))
    out_cases = []
    for c in run['cases']:
        i = c['identity']; sp = f"{i['style']}/{i['pose']}"
        t, n = dict(c['tests']), dict(c['test_notes'])
        b = bcmp['cases'].get(c['id'])
        if b is None:
            t['HQ-15'] = t['HQ-18'] = 'NOT_RUN'; n['HQ-15'] = n['HQ-18'] = 'no browser record'
        else:
            vps = sorted(k for k, v in b.items() if isinstance(v, dict))
            off = max(b[v]['direct_vs_offline_max'] for v in vps)
            fac = max(b[v]['factory_vs_direct_max'] for v in vps)
            bad = [p for p in bproblems if c['id'] in json.dumps(p)]
            t['HQ-18'] = 'PASS' if off <= OFFLINE_MAX and not bad else 'FAIL'
            n['HQ-18'] = (f"viewports {','.join(vps)}; browser direct draw vs offline max {off}/255 "
                          f"(limit {OFFLINE_MAX}); served bytes match inventory; no pose fallback" + (f'; problems {bad}' if bad else ''))
            t['HQ-15'] = 'FAIL'
            n['HQ-15'] = (f"D-02: runtime factory output differs from the published layers by up to {fac}/255 "
                          f"(mean at hair edge {b['desktop']['factory_vs_direct_mean_hair_edge']}), alpha unchanged; "
                          'strand detail visibly softened at 8x. Crop/size/selection correct.')
        t['HQ-17'] = hq17
        n['HQ-17'] = f'suite-level: {len(fx)} fixtures, missed {fx_missed or 0}, clean controls failing {fx_clean_bad or 0} (FIXTURES.json)'
        v = vis['cases'][sp]
        cn = vis['colour_notes'].get(c['id'].split('/', 1)[1]) or (vis['colour_notes']['*/hc-ginger'] if i['color'] == 'hc-ginger' else None)
        defects = list(v['defects']) + ['D-02'] + (['D-07'] if cn and cn.startswith('D-07') else [])
        t['HQ-19'] = 'NOT_RUN'
        n['HQ-19'] = 'Claude visual recorded; ChatGPT independent visual pending (chatgpt_visual NOT_RUN).'
        legacy = LEGACY_NAMED.get((i['style'], i['pose']))
        c2 = dict(c); c2['tests'] = t; c2['test_notes'] = n
        c2['claude_visual'] = {'reviewer': 'claude', 'disposition': v['disposition'], 'severity': v['severity'],
                               'defects': defects, 'note': v['note'] + (f' Colour note: {cn}' if cn else ''),
                               'views': vis['views_inspected']['hc-brown' if i['color'] == 'hc-brown' else 'other colours']}
        c2['chatgpt_visual'] = 'NOT_RUN'
        c2['disposition'] = 'PENDING_INDEPENDENT_REVIEW'
        c2['root_cause'] = {d: ROOT[d] for d in defects}
        c2['legacy_straight_edge'] = {
            'status': 'HELD (owner decision 2026-11-29; not dismissed, not waived)',
            'named_in_record': legacy or None,
            'note': 'The full 9-edge list is in the private evidence sheet, not in this repository; hair_check.py exact replay is BLOCKED (needs private 1024 sources + scalp mask).',
            'proxy': n.get('legacy_straight_edge_proxy')}
        out_cases.append(c2)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    write_json(out / 'CASES.json', {**{k: v for k, v in run.items() if k != 'cases'}, 'cases': out_cases})
    with open(out / 'CASES.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['id', 'body', 'style', 'pose', 'color'] + TESTS + ['auto_flags', 'seam_px', 'seam_bg_energy', 'evidence',
                    'claude_visual', 'claude_severity', 'defects', 'chatgpt_visual', 'disposition', 'legacy_straight_edge'])
        for x in out_cases:
            i = x['identity']; cv = x['claude_visual']
            w.writerow([x['id'], i['body'], i['style'], i['pose'], i['color']] + [x['tests'][k] for k in TESTS] +
                       [' '.join(x['auto_flags']), x['metrics']['seam_px'], x['metrics']['seam_bg_energy'], x['evidence'],
                        cv['disposition'], cv['severity'], ' '.join(cv['defects']), x['chatgpt_visual'], x['disposition'],
                        x['legacy_straight_edge']['status']])
    from collections import Counter
    for k in TESTS:
        print(k, dict(Counter(x['tests'][k] for x in out_cases)))
    print('claude', dict(Counter((x['claude_visual']['disposition'], x['claude_visual']['severity']) for x in out_cases)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
