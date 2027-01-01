# Design: ice-shader

Units are metres. Absorption is per metre.

## D1. Ice is traced, not painted

What makes ice look like ice is the light inside it, so the shader follows the light instead of tinting a surface.

- **Each slab is a convex solid**: 7 to 18 planes, held as one row of a float texture. A ray's way in and out of it is exact,
  with no mesh and no marching.
- **A ray that enters** bends by ice's index (1.31), then bounces inside up to 7 times. At each face the exact Fresnel
  share leaves and the rest reflects, so total internal reflection, the bright edges and the doubled views all follow.
- **What leaves** sees the other slabs, the lake, or the sky, shaded simply (`world()`), with one sky lookup whatever it
  hits.

## D2. Inside a slab (`media()`)

| Part | How |
|---|---|
| Colour | Absorption of 3.1, 0.41 and 0.20 per metre (red, green, blue), so thin ice is clear and deep ice is turquoise. Far stronger than real ice, whose colour needs metres to show |
| Milk | Scatter toward the old top face and in wisps, lit by the sun through the ice it crossed to get there |
| Fractures | 7 curved sheets of trapped air: near mirrors at a shallow angle, faint face on, ribbed, with thin-film colour |
| Bubbles | 3 sheets in each slab, mostly tiny, a few large |
| Faces | Chipped bevels, melt waves, and the upright columns lake ice breaks along |
| Snow and frost | On the upper faces, the edges, and the far faces, where the sun shines through them |

## D3. The lake

- **Bubbles** are flat discs in 11 layers, stacked because each layer shares its centres with the next.
- **Cracks** are 28 curtains hanging from lines on the surface. Each is solved against the ray in four steps, so they keep
  their depth as the camera moves.
- **Slab shadows are tinted**: sunlight crossing a slab is coloured by how much ice it crossed.

## D4. One sample a frame, averaged

- While the camera is still, each frame adds a sample with new offsets for the pixel, lens, sun and roughness, up to 384.
  Then it stops, and the GPU rests.
- While the camera or a slider moves, the page holds speed by lowering the resolution. The first sample after any change
  uses no random offsets, so a moving picture has no grain.
- Random numbers are integer hashes with full avalanche (pcg3d) and, on the page, Mulberry32 (CLAUDE.md section 10).
- The ice dust is drawn over the finished picture, so it drifts without restarting it. It holds still when the viewer's
  system asks for reduced motion.

## D5. What is proven

- Checked headless on a software renderer: every view and light, desktop and phone sizes, and the controls.
- **Not measured**: the frame rate and the shader's compile time on a real GPU or phone.
- This is a look reference. It is far too heavy for the phone budget (survey T3), and it draws its own scene, so the game
  could not use it unchanged.

## Open questions

Not yet on the survey.

| Id | Question | Recommendation |
|---|---|---|
| IC1 | Where does ice belong in the game? | Ice asteroids and comets in a battle, beside the rock ones |
| IC2 | How would the game draw it? | Desktop: one sample, 2 bounces, on the real mesh. Phones: absorption and fractures baked into the asteroid's maps |
