#!/usr/bin/env python3
"""Assemble the private evidence package: copy results, write impacted-ID lists into DEFECTS.md,
write SHA256SUMS and a deterministic ZIP (sorted entries, fixed timestamps).

    python3 -I tools/hair-qa/hq_package.py --spec spec.json --out PKG_DIR

spec.json maps package-relative destinations to source files or folders:
    {"copy": {"CASES.json": "/abs/final/CASES.json", "panels": "/abs/run/panels", ...},
     "defects_head": "/abs/DEFECTS_HEAD.md"}
"""
import argparse, hashlib, json, shutil, sys, zipfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--spec', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    spec = json.loads(Path(a.spec).read_text()); out = Path(a.out)
    if out.exists():
        sys.exit(f'{out} exists')
    out.mkdir(parents=True)
    for dst, src in spec['copy'].items():
        s, d = Path(src), out / dst
        d.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if s.is_dir() else shutil.copy2)(s, d)
    sdir = out / 'scripts'; sdir.mkdir(exist_ok=True)
    for f in sorted(HERE.iterdir()):
        if f.is_file() and f.suffix in ('.py', '.cjs', '.json'):
            shutil.copy2(f, sdir / f.name)
    cases = json.loads((out / 'CASES.json').read_text())['cases']
    by = defaultdict(list)
    for c in cases:
        for d in c['claude_visual']['defects']:
            by[d].append(c['id'])
        if c['claude_visual']['disposition'] == 'UNRESOLVED':
            by['UNRESOLVED (Claude visual)'].append(c['id'])
    lines = [Path(spec['defects_head']).read_text()]
    for d in sorted(by):
        lines.append(f'\n### {d} — {len(by[d])} cases\n')
        lines += [f'- {i}' for i in sorted(by[d])]
    (out / 'DEFECTS.md').write_text('\n'.join(lines) + '\n')
    files = sorted(p for p in out.rglob('*') if p.is_file())
    sums = [f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}' for p in files]
    (out / 'SHA256SUMS').write_text('\n'.join(sums) + '\n')
    zpath = out.with_suffix('.zip')
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(p for p in out.rglob('*') if p.is_file()):
            info = zipfile.ZipInfo(f'{out.name}/{p.relative_to(out).as_posix()}', date_time=(2026, 12, 17, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, p.read_bytes())
    print(f'{len(files) + 1} files; zip {zpath} {zpath.stat().st_size} bytes sha256 {hashlib.sha256(zpath.read_bytes()).hexdigest()}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
