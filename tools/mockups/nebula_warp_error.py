#!/usr/bin/env python3
"""The warped nebula's error against Blender's check frames (mockup 41), as the player would see it.

Both go through the page's own exposure and tone curve over black; the error is the root mean square difference over the
pixels where the cloud is, in percent of full brightness, averaged over the check frames. Writes
docs/mockups/nebula-warp/results.json and a sheet to look at.

    python3 tools/mockups/nebula_warp_error.py <bake dir> <nebula_warp_measure.mjs out dir> <sheet.png>
"""
import glob
import json
import os
import sys

import numpy as np
import OpenEXR
from PIL import Image


def shown(c):
    grey = (c @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]          # the page's grade (its GAS shader, main)
    c = np.maximum(grey + (c - grey) * 1.55, 0) * 1.25
    return np.clip(c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14), 0, 1) ** (1.12 / 2.2)


bake, frames, sheet = sys.argv[1:4]
n = len(glob.glob(os.path.join(bake, 'check_*.exr')))
kinds = ['march_1'] + [f'{m}_{s}' for m in ('flat', 'warp') for s in (4, 2, 1)]
err, rows = {k: [] for k in kinds}, []
for i in range(n):
    t = next(iter(OpenEXR.File(os.path.join(bake, f'check_{i}.exr')).channels().values())).pixels.astype(np.float32)
    truth, on = shown(t[..., :3]), t[..., 3] > 0.02
    row = [truth]
    for k in kinds:
        a = np.fromfile(os.path.join(frames, f'{k}_{i}.f32'), np.float32).reshape(360, 640, 4)[::-1]
        a = shown(a[..., :3])
        err[k].append(float(np.sqrt(((a - truth) ** 2)[on].mean()) * 100))
        if k in ('march_1', 'flat_1', 'warp_1', 'warp_2'):
            row.append(a)
    rows.append(np.concatenate([r[::2, 80:560:2] for r in row], 1))
out = {'error_pct': {k: round(float(np.mean(v)), 2) for k, v in err.items()}, 'per_frame_pct': {k: [round(x, 2) for x in v] for k, v in err.items()}}
json.dump(out, open(os.path.join(os.path.dirname(__file__), '../../docs/mockups/nebula-warp/results.json'), 'w'), indent=1)
Image.fromarray((np.concatenate(rows) * 255).astype(np.uint8)).save(sheet)
print(json.dumps(out['error_pct']), out['per_frame_pct']['warp_1'])
