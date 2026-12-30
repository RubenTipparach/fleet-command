#!/usr/bin/env python3
"""The gas of the baked, warped nebula (mockup 41, docs/mockups/nebula-warp.html): one density and one light grid.

Both users of the cloud read the grids this writes, so they show the same gas: Blender marches them for the baked views
(tools/space/nebula_warp_bake.py) and the page marches a smaller copy live to compare against.

The cloud lies within 0.91 of the middle of the cube -1..1. A young star cluster has blown a cavity in it; the gas that
is left stands in ridges and in pillars pointing at the cluster. The light is worked out once here: each cell's
starlight is dimmed by the gas between it and the star, then turned to colour by how much of it is left.

Noise is gradient noise on an integer hash with full avalanche (CLAUDE.md 10: never fract(sin)), so a seed always
gives the same cloud.

    python3 tools/space/nebula_warp_field.py <out.npz> [cells per side, 256]
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import ndimage

SEED = 41
THREADS = 4
# The clusters: place, light (colour times power). The first is the one in the cavity.
STARS = [((0.16, 0.10, 0.12), (0.24, 0.74, 1.00), 1.00),
         ((-0.46, -0.20, -0.34), (1.00, 0.62, 0.34), 0.30),
         ((0.30, -0.52, 0.42), (0.45, 0.70, 1.00), 0.13)]
EXTINCTION = 13.0       # optical depth per unit length where the density is 1


def _hash(x, y, z, seed):
    with np.errstate(over='ignore'):
        h = (x.astype(np.uint32) * np.uint32(0x8da6b343)) ^ (y.astype(np.uint32) * np.uint32(0xd8163841)) \
            ^ (z.astype(np.uint32) * np.uint32(0xcb1ab31f)) ^ np.uint32((seed * 0x165667b1) & 0xffffffff)
        h = (h ^ (h >> np.uint32(15))) * np.uint32(0x85ebca6b)
        h = (h ^ (h >> np.uint32(13))) * np.uint32(0xc2b2ae35)
        return h ^ (h >> np.uint32(16))


_a = np.random.default_rng(SEED).normal(size=(256, 3)).astype(np.float32)
GRADS = _a / np.linalg.norm(_a, axis=1, keepdims=True)


def noise(p, seed):
    """Gradient noise, about -1..1, at points p (3, ...)."""
    i = np.floor(p).astype(np.int32)
    f = (p - i).astype(np.float32)
    u = f * f * f * (f * (f * 6 - 15) + 10)
    out = np.zeros(p.shape[1:], np.float32)
    for c in range(8):
        d = [(c >> k) & 1 for k in range(3)]
        g = GRADS[_hash(i[0] + d[0], i[1] + d[1], i[2] + d[2], seed) & np.uint32(255)]
        w = 1.0
        dot = 0.0
        for k in range(3):
            w = w * (u[k] if d[k] else 1 - u[k])
            dot = dot + g[..., k] * (f[k] - d[k])
        out += w * dot
    return out * 1.6


def fbm(p, seed, octaves, gain=0.5, ridged=False):
    s, a, total = np.zeros(p.shape[1:], np.float32), 1.0, 0.0
    for o in range(octaves):
        n = noise(p * (2.03 ** o) + 17.3 * o, seed + 101 * o)
        s += a * ((1 - 2 * np.abs(n)) if ridged else n)
        total += a
        a *= gain
    return s / total


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def density_slab(zs, n):
    """Density for the z layers zs, as (z, y, x)."""
    ax = (np.arange(n, dtype=np.float32) + 0.5) / n * 2 - 1
    p = np.stack(np.broadcast_arrays(ax[None, None, :], ax[None, :, None], ax[zs][:, None, None])).astype(np.float32)
    r = np.sqrt((p ** 2).sum(0))
    warp = np.stack([fbm(p * 1.3 + 5.1 * k, SEED + 7 * k, 3) for k in range(3)])
    q = p + 0.34 * warp
    star = np.array(STARS[0][0], np.float32)[:, None, None, None]
    out = p - star
    dist = np.sqrt((out ** 2).sum(0)) + 1e-4
    ray = out / dist
    big = fbm(q * 1.5, SEED + 31, 3)
    ridges = fbm(q * 2.3, SEED + 57, 6, 0.55, ridged=True)
    # Pillars: noise that hardly changes along the starlight, so what stands up to it points at the star.
    pillars = fbm(ray * 3.4 + ray * dist * 0.55 + 0.25 * warp, SEED + 83, 4)
    fine = fbm(q * 7.5, SEED + 97, 4, 0.6)
    # The bubble has broken out on one side, so the lit inside is seen from there.
    mouth = np.tensordot(np.array([0.62, 0.36, 0.70], np.float32), ray, 1)
    cavity = smooth(0.20, 0.44, dist + 0.20 * pillars + 0.10 * big - 0.62 * smooth(0.35, 0.95, mouth + 0.25 * big))
    # Uneven outline: three overlapping lobes, torn by the big noise.
    lobes = np.full_like(r, -9.0)
    for c, size in (((-0.22, -0.16, -0.20), 0.62), ((0.36, 0.30, -0.10), 0.46), ((0.10, -0.42, 0.34), 0.44), ((-0.40, 0.42, 0.20), 0.36)):
        lobes = np.maximum(lobes, size - np.sqrt(((p + 0.30 * warp - np.array(c, np.float32)[:, None, None, None]) ** 2).sum(0)))
    edge = smooth(-0.16, 0.20, lobes + 0.30 * big + 0.12 * ridges + 0.10 * fine)
    shape = 0.80 * big + 0.62 * ridges + 0.50 * pillars * smooth(0.1, 0.5, dist) + 0.34 * fine
    d = np.clip(shape - 0.16 - 0.75 * (1 - edge), 0, None) * cavity * smooth(0, 0.35, edge)   # the outline is eaten away, not faded
    d = d ** 1.7 * 4.2
    veil = 0.022 * edge * smooth(-0.3, 0.6, big + 0.8 * fine + 0.4 * ridges) * (0.3 + 0.7 * cavity)
    return np.clip(d + veil, 0, 1.6) * (1 - smooth(0.76, 0.91, r + 0.10 * np.clip(ridges, 0, 1)))


def starlight(rho, n, star):
    """Optical depth from the star to every cell of the (small) grid rho."""
    ax = (np.arange(n, dtype=np.float32) + 0.5) / n * 2 - 1
    z, y, x = np.meshgrid(ax, ax, ax, indexing='ij')
    s = np.array(star, np.float32)
    dx, dy, dz = x - s[0], y - s[1], z - s[2]
    dist = np.sqrt(dx * dx + dy * dy + dz * dz)
    steps = 56

    def part(k):
        t = (k + 0.5) / steps
        c = [((s[2] + dz * t) + 1) * n / 2 - 0.5, ((s[1] + dy * t) + 1) * n / 2 - 0.5, ((s[0] + dx * t) + 1) * n / 2 - 0.5]
        return ndimage.map_coordinates(rho, c, order=1, mode='constant')
    with ThreadPoolExecutor(THREADS) as ex:
        tau = sum(ex.map(part, range(steps)))
    return tau * dist / steps * EXTINCTION, dist


def light(rho, n):
    """Light given off per unit length, (3, z, y, x), before the density is multiplied in."""
    m = min(n, 128)
    small = ndimage.zoom(rho, m / n, order=1, grid_mode=True, mode='nearest') if m != n else rho
    e = np.zeros((3, m, m, m), np.float32)
    for (place, colour, power) in STARS:
        tau, dist = starlight(small, m, place)
        c = np.array(colour, np.float32)[:, None, None, None]
        fall = power / (0.20 + dist * dist * 6.0)
        e += c * fall * np.exp(-tau * 0.9) * 0.22                                                  # starlight off the dust
        e += np.array([1.0, 0.36, 0.13], np.float32)[:, None, None, None] * fall * np.exp(-tau * 0.26) * 0.11   # what soaks through, reddened
        if power > 0.9:
            front = np.exp(-((tau - 1.7) / 1.0) ** 2)                                             # the skin of gas the star is burning off
            e += np.array([1.0, 0.12, 0.11], np.float32)[:, None, None, None] * front * np.exp(-dist * 1.3) * 0.50
            e += np.array([0.00, 0.40, 0.46], np.float32)[:, None, None, None] * np.exp(-tau * 1.5) * np.exp(-dist * 1.4) * 0.62
    e = 0.72 * e + 0.28 * np.stack([ndimage.gaussian_filter(k, m * 0.022) for k in e])   # light passed about inside
    e += np.array([0.006, 0.009, 0.018], np.float32)[:, None, None, None]
    return np.stack([ndimage.zoom(k, n / m, order=1, grid_mode=True, mode='nearest') for k in e]) if m != n else e


def main():
    out, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 256
    chunk = max(4, n // 32)
    with ThreadPoolExecutor(THREADS) as ex:
        rho = np.concatenate(list(ex.map(lambda a: density_slab(np.arange(a, min(n, a + chunk)), n), range(0, n, chunk))))
    e = light(rho, n)
    np.savez(out, density=rho.astype(np.float16), light=e.astype(np.float16), extinction=EXTINCTION)
    print(f'{n}^3: filled {float((rho > 0.01).mean()):.2f}, density max {rho.max():.2f} mean {rho.mean():.3f}, light max {e.max():.2f}')


if __name__ == '__main__':
    main()
