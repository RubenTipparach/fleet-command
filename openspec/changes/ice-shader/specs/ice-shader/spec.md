## ADDED Requirements

### Requirement: Ice is coloured by the distance light crosses in it

Ice SHALL take its colour from absorption along the light's path inside it, so thin ice is clear and deep ice is
turquoise. It SHALL NOT be a flat tint on the surface.

#### Scenario: A thin edge and a deep slab
- **WHEN** a slab in mockup 42 is seen through its thin side and then along its length
- **THEN** the thin side is nearly clear and the long way through is deep turquoise

### Requirement: What is inside the ice has depth

Cracks and bubbles SHALL lie at real depths inside the ice, so they shift against the surface as the camera moves.

#### Scenario: Orbiting over the lake
- **WHEN** the camera orbits above the lake in mockup 42
- **THEN** the stacked bubbles slide over each other and the cracks show their depth

### Requirement: A still picture costs nothing

The mockup SHALL draw only while something changes. It SHALL NOT run any post-processing pass.

#### Scenario: Leaving the camera alone
- **WHEN** the camera and the controls have stopped
- **THEN** one last picture is drawn, and no more are drawn until something moves
