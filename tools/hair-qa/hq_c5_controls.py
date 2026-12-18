#!/usr/bin/env python3
"""C5 targeted controls for the two demonstrated compositing risks (negative + positive each). Nothing is written to
assets/; the real-layer control runs hq_proto_front.py on a COPY in a temporary folder.

  1. Front-plane attenuation vs a true back plane at a partly transparent plate edge.
     a) analytic: opaque hair behind a plate of alpha 0.5 -> composite alpha 1.0; the same hair kept in front and
        attenuated to a*(1-p) = 0.5 over that plate -> 0.75 (NEGATIVE: the deficit must be detected).
     b) real layer (girl/girl-bob/walk/hc-brown, neck rim box): an `occlude` op without `to_back` leaves a composite
        alpha deficit on the plate rim (NEGATIVE: detected); the same op with `to_back` composites like the analytic
        back plane within 1/255 (POSITIVE).
  2. Transplant 'replace' blend with overlapping partial contributions (copied strand alpha 0.5 over remaining hair 0.5).
     On a half-covered column (copied alpha 0.25, remaining 0.25) the C4 formula gives alpha max = 0.25 and colour
     weights summing to 2x the alpha (NEGATIVE: over-weighting/alpha loss detected); `blend: "over"` gives alpha
     0.25 + 0.25 * 0.75 = 0.4375 with the exact normalised colour (POSITIVE).

    python3 -I tools/hair-qa/hq_c5_controls.py [--out <dir>]
Exit 0 only if every control behaves as stated.
"""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hq_common import cases_from_manifest, load_rgba
from hq_proto_front import op_transplant
from hq_v2 import Ctx


def over(top, bot):
    at, ab = top[..., 3:], bot[..., 3:]
    a = at + ab * (1 - at)
    rgb = (top[..., :3] * at + bot[..., :3] * ab * (1 - at)) / np.maximum(a, 1e-9)
    return np.concatenate([np.where(a > 0, rgb, 0), a], -1)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out')
    a = ap.parse_args(argv)
    res, ok = {}, True

    # 1a analytic
    hair = np.array([[[0.4, 0.25, 0.1, 1.0]]], np.float32); plate = np.array([[[0.9, 0.7, 0.6, 0.5]]], np.float32)
    true_back = over(plate, hair)[0, 0, 3]
    att = hair.copy(); att[..., 3] *= (1 - plate[..., 3]); front_att = over(att, plate)[0, 0, 3]
    r = {'true_back_plane_alpha': float(true_back), 'front_attenuated_alpha': float(front_att)}
    r['negative_detected'] = bool(abs(true_back - 1.0) < 1e-6 and abs(front_att - 0.75) < 1e-6)
    res['1a_analytic'] = r; ok &= r['negative_detected']

    # 1b real layer
    cid = 'girl/girl-bob/walk/hc-brown'; box = [262, 205, 290, 240]
    ctx = Ctx(); c = next(x for x in cases_from_manifest(ctx.m) if x['id'] == cid)
    M, lm, sk, of, ref = ctx.plate(c['pose'], c['body'])
    p = 1 - (1 - sk[..., 3]) * (1 - of[..., 3])
    F0 = load_rgba(c['front'])[0]; B0 = load_rgba(c['back'])[0] if c['back'] else np.zeros_like(F0)
    bm = np.zeros(p.shape, bool); bm[box[1]:box[3], box[0]:box[2]] = True
    rim = bm & (p > 0.02) & (p < 0.98) & (F0[..., 3] > 0.5)
    # analytic back plane: the published front hair in the box moved behind the plates
    Fm = F0.copy(); Fm[bm, 3] = 0
    Bh = np.where(bm[..., None], F0, 0)
    true = over(Fm, over(of, over(sk, over(Bh, B0))))
    with tempfile.TemporaryDirectory() as td:
        out = {}
        for tb in (False, True):
            op = {'op': 'occlude', 'name': 'control', 'box': box, **({'to_back': True} if tb else {})}
            spec = Path(td) / f'spec_{tb}.json'; spec.write_text(json.dumps({'cases': {cid: {'ops': [op]}}}))
            od = Path(td) / f'o_{tb}'
            subprocess.run([sys.executable, '-I', str(HERE / 'hq_proto_front.py'), '--spec', str(spec), '--case', cid, '--out', str(od),
                            '--revision', 'ctl'], check=True, capture_output=True)
            F1 = np.asarray(Image.open(next(od.glob('*-ctlproto.png'))).convert('RGBA')).astype(np.float32) / 255
            bp = od / 'behind_plates.png'
            Bb = np.asarray(Image.open(bp).convert('RGBA')).astype(np.float32) / 255 if bp.exists() else np.zeros_like(F1)
            C = over(F1, over(of, over(sk, over(Bb, B0))))
            d = (true[..., 3] - C[..., 3]) * 255
            out['to_back' if tb else 'front_attenuated'] = {'rim_px': int(rim.sum()), 'rim_alpha_deficit_max_255': round(float(d[rim].max()), 2),
                                                            'rim_px_deficit_gt_2': int((d[rim] > 2).sum()),
                                                            'abs_diff_max_255_in_box': round(float(np.abs(d[bm]).max()), 2)}
    out['negative_detected'] = out['front_attenuated']['rim_px_deficit_gt_2'] > 0
    out['positive_exact'] = out['to_back']['abs_diff_max_255_in_box'] <= 1.0
    res['1b_real_layer_bob_walk'] = out; ok &= out['negative_detected'] and out['positive_exact']

    # 2 transplant replace overlap
    # a half-covered column: copied red strands (alpha 0.5 x coverage 0.5) over remaining red hair (0.5 x (1-0.5))
    F2 = np.zeros((8, 8, 4), np.float32); F2[..., 3] = 0.5; F2[:, :4, :3] = [1.0, 0.0, 0.0]; F2[:, 4:, :3] = [0.0, 0.0, 1.0]
    op2 = {'box': [0, 0, 8, 8], 'polygon': [[3.5, -1], [9, -1], [9, 9], [3.5, 9]], 'src_offset': [-4, 0], 'mode': 'replace'}
    a4 = op_transplant(F2, op2); a5 = op_transplant(F2, {**op2, 'blend': 'over'})
    x = 3   # half-covered column: an = 0.5*0.5, remaining = 0.5*0.5
    an = 0.25; old = 0.25
    exp_a = an + old * (1 - an)
    exp_rgb = (np.array([1.0, 0, 0]) * an + np.array([1.0, 0, 0]) * old * (1 - an)) / exp_a
    r2 = {'c4_alpha_half_cover': float(a4[4, x, 3]), 'c5_alpha_half_cover': float(a5[4, x, 3]), 'expected_over_alpha': exp_a,
          'c4_rgb_half_cover': a4[4, x, :3].round(4).tolist(), 'c5_rgb_half_cover': a5[4, x, :3].round(4).tolist(),
          'expected_rgb': exp_rgb.round(4).tolist(), 'c4_weight_sum_over_alpha': round(float((an + old) / max(an, old)), 3)}
    r2['negative_detected'] = bool(abs(a4[4, x, 3] - exp_a) > 0.05 or (an + old) / max(an, old) > 1.0 + 1e-6)
    r2['positive_exact'] = bool(abs(a5[4, x, 3] - exp_a) < 1e-4 and np.allclose(a5[4, x, :3], exp_rgb, atol=1e-4))
    res['2_transplant_replace_overlap'] = r2; ok &= r2['negative_detected'] and r2['positive_exact']

    res['all_controls_behave'] = bool(ok)
    print(json.dumps(res, indent=1))
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True); (Path(a.out) / 'C5_CONTROLS.json').write_text(json.dumps(res, indent=1))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
