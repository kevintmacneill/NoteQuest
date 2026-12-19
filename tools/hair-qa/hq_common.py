"""Shared helpers for the NoteQuest hair boundary QA suite (Control Tower issue #14).

Read-only: every function reads published runtime layers and never writes into assets/.
Alpha convention: straight (non-premultiplied) RGBA, alpha normalised to 0..1, exactly as
the browser's canvas source-over draws a decoded WebP.
"""
import hashlib, json, os, re
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = 'assets/avatars/avatar-art-manifest.json'
BASELINE_COMMIT = '0f48b2b5bc5cad8cb9ba04aad383d34cb6c30eaa'
MANIFEST_BLOB = '4823905d04a6ac480436e344724fcc0576d40073'
POSES = ('front', 'wave', 'walk')
BODIES = ('boy', 'girl')
COLORS = ('hc-black', 'hc-darkbrown', 'hc-brown', 'hc-lightbrown', 'hc-auburn', 'hc-ginger',
          'hc-blonde', 'hc-platinum')
SAFE = re.compile(r'^assets/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+-([0-9a-f]{12})\.webp$')


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def git_blob_sha(b):
    return hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()


def safe_open(rel, root=ROOT):
    """Open a repo-relative runtime path, refusing traversal and symlinks that leave the root."""
    if not SAFE.match(rel):
        raise ValueError(f'unsafe or unexpected path: {rel}')
    p = (root / rel)
    real = p.resolve()
    if not str(real).startswith(str(root.resolve()) + os.sep):
        raise ValueError(f'path escapes root: {rel}')
    if p.is_symlink():
        raise ValueError(f'symlink refused: {rel}')
    return p


def load_rgba(rel, root=ROOT):
    """Decoded straight RGBA float32 array (H, W, 4) in 0..1, plus raw bytes."""
    p = safe_open(rel, root)
    raw = p.read_bytes()
    im = Image.open(p)
    im.load()
    if im.mode != 'RGBA':
        raise ValueError(f'{rel}: mode {im.mode}, expected RGBA')
    a = np.asarray(im, dtype=np.float32) / 255.0
    return a, raw


def over(dst, src):
    """Straight-alpha source-over: dst, src (H,W,4) float 0..1 straight alpha -> straight result."""
    sa, da = src[..., 3:4], dst[..., 3:4]
    oa = sa + da * (1 - sa)
    num = src[..., :3] * sa + dst[..., :3] * da * (1 - sa)
    rgb = np.where(oa > 0, num / np.maximum(oa, 1e-12), 0)
    return np.concatenate([rgb, oa], -1)


def composite(layers):
    out = np.zeros_like(layers[0])
    for L in layers:
        out = over(out, L)
    return out


def flatten(rgba, bg):
    """Straight RGBA over an opaque background colour (tuple 0..255) or 'checker'."""
    h, w = rgba.shape[:2]
    if isinstance(bg, str) and bg == 'checker':
        yy, xx = np.mgrid[0:h, 0:w]
        c = (((yy // 8) + (xx // 8)) % 2).astype(np.float32)
        b = np.stack([0.6 + 0.25 * c] * 3, -1)
    else:
        b = np.ones((h, w, 3), np.float32) * (np.array(bg, np.float32) / 255.0)
    a = rgba[..., 3:4]
    return rgba[..., :3] * a + b * (1 - a)


BACKGROUNDS = {'white': (255, 255, 255), 'black': (0, 0, 0), 'gray': (128, 128, 128),
               'cyan': (0, 255, 255), 'magenta': (255, 0, 255), 'yellow': (255, 255, 0),
               'checker': 'checker'}


def to_img(rgb):
    return Image.fromarray(np.clip(np.round(rgb * 255), 0, 255).astype(np.uint8))


def load_manifest(root=ROOT):
    raw = (root / MANIFEST).read_bytes()
    return json.loads(raw), raw


def cases_from_manifest(m):
    """Every published hair combination in compositor order (factory.layers order for the
    base look: hair.back, skin, outfit, hair.front; no eyes layer for the base eye colour,
    no accessories)."""
    out = []
    for pose in POSES:
        for body in BODIES:
            b = m['poses'][pose]['bodies'][body]
            skin, outfit = b['skin']['skin-2'], b['outfit']['of-cream']
            for style, cols in b['hair'].items():
                for color, planes in cols.items():
                    layers = [p for p in (planes['back'], skin, outfit, planes['front']) if p is not None]
                    out.append({'id': f'{body}/{style}/{pose}/{color}', 'body': body, 'style': style,
                                'pose': pose, 'color': color, 'skin': 'skin-2', 'outfit': 'of-cream',
                                'layers': layers, 'front': planes['front'], 'back': planes['back']})
    return out


def write_json(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, sort_keys=False) + '\n')
