# Proposal: ice-shader

## Why

The owner, 2027-01-01: "make me the best possible looking ice shader in three js". The game has no ice of its own yet:
its asteroids are rock (`data/space/asteroids.json`). This is a look study: how good ice can look in three.js, with
every part of the look on a slider, before anyone decides where ice belongs in the game.

## What Changes

- **Mockup 42, Ice shader** (`docs/mockups/ice-shader.html`): a ridge of broken lake ice, slabs up to about 2 m tall, on a
  frozen lake below snow mountains. One fragment shader traces it.
- **Four lights**: low sun, noon, blue hour and aurora. **Six views**, and a free orbit.
- **Sliders**: clarity, cracks, bubbles, frost, snow, waves, rainbow, the sun's place, exposure and resolution. "New ice"
  breaks a different ridge, and a button copies the shader's GLSL.

## Impact

- A mockup page only. No game code, data or asset changes.
- Ice in the game would be its own change, after the owner picks where it goes (design, open questions).
