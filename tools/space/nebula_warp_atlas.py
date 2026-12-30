#!/usr/bin/env python3
"""Pack the warped nebula's bake (tools/space/nebula_warp_bake.py) into the files its page loads (mockup 41).

Writes docs/mockups/nebula-warp/:
  color.webp   the views' light, N x N tiles, stored as sqrt(light / color_max)
  alpha.webp   how much each view's gas hides, 0..1
  height.webp  the light-weighted mean height of the gas toward that view's camera, 0..1 across the view's depth
  spread.webp  the standard deviation of that height, stored over spread_max
  volume.webp, volume_density.webp   a copy of the cloud itself in slices, for the page's live ray march
  ship.json    the Petrel (assets/ships/concord/petrel_level.glb) as one small vertex-coloured mesh
  meta.json    the sizes and scales above

    python3 tools/space/nebula_warp_atlas.py <field.npz> <bake dir> [views per side 13]
"""
import base64
import json
import os
import struct
import sys

import numpy as np
import OpenEXR
from PIL import Image
from scipy import ndimage

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'docs/mockups/nebula-warp')
HALF = 0.92           # tools/space/nebula_warp_bake.py HALF
VOLUME = 160          # cells a side of the live march's copy
SLICES_X = 16
SMOOTH = 8            # texels the height is eased over: 4 to 8 measured best, and 8 folds least
SHIP = 'assets/ships/concord/petrel_level.glb'
Image.MAX_IMAGE_PIXELS = None


def exr(path):
    return next(iter(OpenEXR.File(path).channels().values())).pixels.astype(np.float32)


def view(bake, kind, r, c):
    p = os.path.join(bake, f'{kind}_{r:02d}_{c:02d}')
    if os.path.exists(p + '.same'):
        p = os.path.join(bake, open(p + '.same').read().strip())
    return exr(p + '.exr')


def save(name, a, quality):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name), quality=quality, method=6)
    print(name, a.shape, os.path.getsize(os.path.join(OUT, name)) // 1024, 'KB')


def grow(value, weight):
    """Carry the height out past the gas, so the page's filtering never mixes in an empty cell."""
    out, w = value * weight, weight.copy()
    for sigma in (1, 2, 4, 8, 16, 40):
        a, b = ndimage.gaussian_filter(value * weight, sigma), ndimage.gaussian_filter(weight, sigma)
        k = np.clip(1 - w / 0.05, 0, 1)
        out, w = out + k * a, w + k * b
    return out / np.maximum(w, 1e-6)


def ship():
    b = open(os.path.join(ROOT, SHIP), 'rb').read()
    size = struct.unpack('<I', b[12:16])[0]
    j, blob = json.loads(b[20:20 + size]), b[20 + size + 8:]

    def read(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        t, k = {5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']], {'VEC3': 3, 'SCALAR': 1, 'VEC2': 2}[a['type']]
        x = np.frombuffer(blob, t, a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0))
        return x.reshape(-1, k) if k > 1 else x
    pos, nor, col, glow, idx, base = [], [], [], [], [], 0
    parent = {c: i for i, n in enumerate(j['nodes']) for c in n.get('children', [])}

    def offset(i):
        assert not {'matrix', 'rotation', 'scale'} & set(j['nodes'][i]), j['nodes'][i]['name']
        t = np.array(j['nodes'][i].get('translation', [0, 0, 0]), np.float32)
        return t + offset(parent[i]) if i in parent else t
    for i, n in enumerate(j['nodes']):
        if 'mesh' not in n:
            continue
        for p in j['meshes'][n['mesh']]['primitives']:
            m = j['materials'][p['material']]
            if 'baseColorTexture' in m['pbrMetallicRoughness'] and 'registry' in m['name']:
                continue
            x = read(p['attributes']['POSITION']) + offset(i)
            pos.append(x)
            nor.append(read(p['attributes']['NORMAL']))
            c = m['pbrMetallicRoughness'].get('baseColorFactor', [0.12, 0.13, 0.15, 1])[:3]
            e = np.array(m.get('emissiveFactor', [0, 0, 0]))
            lit = e.max() > 0.05
            col.append(np.tile(e if lit else c, (len(x), 1)))
            glow.append(np.full(len(x), float(lit)))
            idx.append(read(p['indices']).astype(np.uint32) + base)
            base += len(x)
    pos, nor = np.concatenate(pos), np.concatenate(nor)
    lo, hi = pos.min(0), pos.max(0)
    scale = np.abs(pos).max()
    rgba = np.concatenate([np.concatenate(col), np.concatenate(glow)[:, None]], 1)
    f = lambda a, t: base64.b64encode(a.astype(t).tobytes()).decode()
    dish = next(n for n in j['nodes'] if n.get('name') == 'deflector').get('translation')      # the bow's end
    return {'source': SHIP, 'length_m': float((hi - lo).max()), 'scale_m': float(scale), 'bow_z': 1 if dish[2] > 0 else -1, 'position': f(np.round(pos / scale * 32767), '<i2'),
            'normal': f(np.round(nor * 127), 'i1'), 'color': f(np.round(np.clip(rgba, 0, 1) * 255), 'u1'), 'index': f(np.concatenate(idx), '<u2' if base < 65536 else '<u4'), 'vertices': base}


def main():
    field, bake = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 13
    os.makedirs(OUT, exist_ok=True)
    rows = [[view(bake, 'color', r, c) for c in range(n)] for r in range(n)]
    atlas = np.concatenate([np.concatenate(r, 1) for r in rows])
    cmax = float(np.ceil(atlas[..., :3].max() * 20) / 20)
    save('color.webp', np.sqrt(np.clip(atlas[..., :3] / cmax, 0, 1)), 92)
    save('alpha.webp', atlas[..., 3], 92)
    tiles = []
    for r in range(n):
        line = []
        for c in range(n):
            d = view(bake, 'depth', r, c)
            a = np.maximum(d[..., 3], 1e-5)
            mean = d[..., 0] / a                              # 0..1 over world height -1..1
            sd = np.sqrt(np.clip(d[..., 1] / a - mean ** 2, 0, None))
            w = np.clip(d[..., 3] - 0.01, 0, None)
            # Sharp steps in the height make the warp fold over itself: ease them, weighted by the gas that is there.
            b = ndimage.gaussian_filter(w, SMOOTH) + 1e-6
            mean, sd = ndimage.gaussian_filter(mean * w, SMOOTH) / b, ndimage.gaussian_filter(sd * w, SMOOTH) / b
            line.append(np.stack([grow(mean, w), grow(sd, w)], -1))
        tiles.append(np.concatenate(line, 1))
    d = np.concatenate(tiles)
    smax = float(np.ceil(d[..., 1].max() * 20) / 20)
    save('height.webp', d[..., 0], 95)
    save('spread.webp', d[..., 1] / smax, 90)

    f = np.load(field)
    big = f['density'].shape[0]
    z = VOLUME / big
    rho = ndimage.zoom(ndimage.gaussian_filter(f['density'].astype(np.float32), 0.45), z, order=1, grid_mode=True, mode='nearest')
    lit = np.stack([ndimage.zoom(k.astype(np.float32), z, order=1, grid_mode=True, mode='nearest') for k in f['light']], -1)
    lmax, rmax = float(lit.max()), float(rho.max())
    sheet = lambda a: np.concatenate([np.concatenate(list(a[i:i + SLICES_X]), 1) for i in range(0, VOLUME, SLICES_X)])
    save('volume.webp', np.sqrt(sheet(lit) / lmax), 90)
    save('volume_density.webp', np.sqrt(sheet(rho) / rmax), 92)
    s = ship()
    json.dump(s, open(os.path.join(OUT, 'ship.json'), 'w'))
    same = len([p for p in os.listdir(bake) if p.startswith('color') and p.endswith('.same')])
    meta = {'views': n, 'directions': n * n - same, 'tile_px': rows[0][0].shape[0], 'half': HALF, 'color_max': cmax, 'spread_max': smax,
            'volume': VOLUME, 'slices_x': SLICES_X, 'light_max': lmax, 'density_max': rmax, 'extinction': float(f['extinction'])}
    json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'), indent=1)
    print(meta, 'ship', s['length_m'], s['vertices'], s['bow_z'])


if __name__ == '__main__':
    main()
