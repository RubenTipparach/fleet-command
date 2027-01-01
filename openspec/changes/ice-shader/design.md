# Design: ice-shader

Units are metres. Absorption is per metre.

## D1. Ice is traced, not painted

What makes ice look like ice is the light inside it, so the shader follows the light instead of tinting a surface.

- **Each slab is a convex solid**: 7 to 18 planes, held as one row of a float texture. A ray's way in and out of it is exact,
  with no marching.
- **A ray that enters** bends by ice's index (1.31), then bounces inside up to 4 times. At each face the exact Fresnel
  share leaves and the rest reflects, so total internal reflection, the bright edges and the doubled views all follow.
- **What leaves** sees the other slabs, the lake, or the sky, shaded simply (`world()`), with one sky lookup whatever it
  hits.

## D2. Inside a slab (`media()`)

| Part | How |
|---|---|
| Colour | Absorption of 3.1, 0.41 and 0.20 per metre (red, green, blue), so thin ice is clear and deep ice is turquoise. Far stronger than real ice, whose colour needs metres to show |
| Milk | Scatter toward the old top face and in wisps, lit by the sun through the ice it crossed to get there |
| Fractures | 6 curved sheets of trapped air: near mirrors at a shallow angle, faint face on, ribbed, with thin-film colour |
| Bubbles | 3 sheets in each slab, mostly tiny, a few large |
| Faces | Chipped bevels, melt waves, and the upright columns lake ice breaks along |
| Snow and frost | On the upper faces, the edges, and the far faces, where the sun shines through them |

## D3. The lake

- **Bubbles** are flat discs in 9 layers, stacked because each layer shares its centres with the next.
- **Cracks** are 24 curtains hanging from lines on the surface. Each is solved against the ray in three steps, so they keep
  their depth as the camera moves.
- **Slab shadows are tinted**: sunlight crossing a slab is coloured by how much ice it crossed.

## D4. Efficiency (v2)

The owner, 2027-01-01: "this is really cranking out a lot on my gpy, can you make it more efficent without the overkill of post fx". v1 traced every pixel from scratch, looked up a full procedural sky at every bounce, averaged 384
samples, and drew bloom, lens blur and drifting dust every frame, even at rest. v2:

- **No post effects and no averaging.** Each material ends with its own exposure and colour curve and draws straight to the
  screen. Edges are smoothed by the GPU's own multisampling.
- **Drawn on demand.** At most 60 pictures a second while something moves, one finer picture when it stops, then nothing.
- **Real geometry for the first hit.** The pieces are one mesh, drawn depth first, so only what shows is shaded.
- **Two bakes**, run only when the sun, the light or the ice changes: the sky and mountains (2048 x 384), and the sunlight
  reaching the lake with the distance to the nearest piece (1024 x 1024).
- **Less work inside**: 4 bounces in a slab and 2 in rubble (7 before), other ice sees only the 17 or so slabs and not the 40
  bits of rubble, and a crack or bubble the ray misses is skipped before any noise is read.
- While moving, the page lowers its resolution (to half at most) to hold its pace. A Resolution slider sets the ceiling.

Milliseconds for one picture at 960 x 540, both versions in the same test on a 4-core software renderer:

| View | v1, one sample | v2, the picture |
|---|---|---|
| Ridge | 2178 | 558 |
| Inside a slab | 2720 | 632 |
| Bubbles | 2671 | 417 |
| Low on the lake | 2369 | 610 |

A still view took v1 384 of those. It takes v2 one, at up to 1.5 times the resolution each way.

## D4a. Black lines (v3)

The owner, 2027-01-01, with a picture from the "Sun behind" view: "some weird black lines". Straight away from the sun, rounding
put a value just below 0, and raising that to a power is undefined in GLSL: a real GPU answers with a black pixel. The baked sky
kept it, so every reflection and refraction of that spot went black too. Every such value is now clamped first, in one
function (`sunSide`), and squares are multiplied out.

Checked by making the software renderer strict (undefined results become bad pixels, and unit vectors come out slightly long
or short): v2 then shows the black pixels, and v3 shows none in 9 view and light pairs and a 24-stop orbit.

## D5. What is proven

- Checked headless on a software renderer: every view and light, desktop and phone sizes, the controls, and that no picture
  is drawn in 3 s at rest.
- **Not measured**: the frame rate, GPU load and shader compile time on a real GPU or phone. The table compares the two
  versions; it is not a frame rate.
- This is a look reference. It draws its own scene, so the game could not use it unchanged.

## Open questions

Not yet on the survey.

| Id | Question | Recommendation |
|---|---|---|
| IC1 | Where does ice belong in the game? | Ice asteroids and comets in a battle, beside the rock ones |
| IC2 | How would the game draw it? | Desktop: one sample, 2 bounces, on the real mesh. Phones: absorption and fractures baked into the asteroid's maps |
