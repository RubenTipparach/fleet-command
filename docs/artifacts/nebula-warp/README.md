# Warped nebula (mockup 41)

- Link: https://claude.ai/artifact/4yzHGpdDqpacLJBijWDyjn
- Owner, 2026-12-30: "I've got an idea for a shader for a nebula, what if we raymarched, baked a nebula in blender by
  moving the camera around, and then using a shader to perspective warp it."
- Shows: a cloud marched once in Blender from 146 directions, drawn by warping three of the baked views per pixel by
  their stored depth, with a ship flying through it. Wipe it against a live ray march or against flat cards, bake from
  fewer directions, see the views and their mix, and time all three on the device.
- Page: `docs/mockups/nebula-warp.html` with its files in `docs/mockups/nebula-warp/`. It fetches them, so open it over a
  web server (`python3 -m http.server` in `docs/mockups/`), not from disk.
- Shots: `docs/screenshots/mockups/nebula-warp/`.
- No OpenSpec change: the owner asked for the artifact only. One is needed before any of this goes into the game.

## Remaking it

About 10 minutes on four CPU cores:

```bash
python3 tools/space/nebula_warp_field.py /tmp/cloud.npz 256
/opt/blender/blender -b --factory-startup -P tools/space/nebula_warp_bake.py -- /tmp/cloud.npz /tmp/bake
python3 tools/space/nebula_warp_atlas.py /tmp/cloud.npz /tmp/bake
```

The errors on the page: `tools/mockups/nebula_warp_measure.mjs`, then `tools/mockups/nebula_warp_error.py`.

How well the warp covers solid objects: `tools/mockups/nebula_warp_cover.mjs` (200 random bars; mean error 18.5, 9.9 and
7.2 points with 9, 38 and 146 directions, worst tenth 20.8 or more with 146).

## Versions

- 2026-12-30, cloud session: version 1, version id `1798658385-b8a0`.
- 2026-12-30, cloud session: version 2, version id `1798660856-f4dd`: a live draw-time graph under the picture (warp, flat
  cards, live march; the GPU's own clock where the browser gives it), in place of the timing button.
- 2026-12-30, cloud session: version 3, version id `1798664369-eb34`: the depth test panel, with objects to place in the gas
  and a graph of the gas in front of them, warp against live march.
