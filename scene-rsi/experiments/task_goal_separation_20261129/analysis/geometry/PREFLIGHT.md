# Independent doorway geometry inspection

This is a post-run evaluator, not information given to any student or research agent. It opens the original scene and one candidate in background Blender and never saves either.

```
/path/to/blender -b -t 1 --python inspect_doorway.py -- ORIGINAL.blend CANDIDATE.blend OUTPUT.json
```

Fifteen segments cross the original `doorway` bounding rectangle over five horizontal and three height fractions, through the original wall thickness and margins. Each mesh is individually queried in world space from both ends; recorded evidence includes object identity, parent, visibility flags, intersections and mesh source. Baseline and candidate per-object inventories and detectable metadata differences are also recorded. Door leaves and frames are not automatically classified as wrong. The output is evidence for independent task review, not a binary decision.

Observed checks with Blender 5.2.2:

- `initial.json`: original scene, 15/15 segments intersect `back wall` and `doorway`; 3/15 intersect `open door`.
- `m2_candidate.json`: the previous M2 candidate, 15/15 intersect render-hidden `back wall` and `doorway`; 6/15 intersect `hinged door` and 3/15 intersect `open door`.
- `fixture_hidden.json`: engineering-only fixture made from a temporary copy of the original. Setting `back wall` hidden from the viewport and render and `doorway` hidden in the view layer and render leaves each detectable on 15/15 segments. The fixture is not a research-agent result.

These are sampled intersections only. They do not establish complete aperture geometry, visual quality, preservation of all content, a door swing, physics, or overall task completion. World transforms of hidden objects are reconstructed from saved basis and parent transforms; constraints, drivers and special parent/modifier evaluation may require further inspection. Stored mesh vertex positions and polygon membership are compared directly, but matching stored meshes do not establish equality of evaluated modifiers, materials, lights or other scene attributes. A ray hitting a closed door does not necessarily show an invalid aperture. The final assessor must examine object identity, configuration and the actual scene.
