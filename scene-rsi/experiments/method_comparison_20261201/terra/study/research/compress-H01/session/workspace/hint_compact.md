## Problem Analysis
Reconstruct editable furniture and room geometry from RGB while preserving the official camera and formal render/color settings. Repetition, occlusion and floor reflections make inventory, depth and appearance ambiguous; user priorities emphasize visible quantity, connections, orientation, materials and foreground distribution. Original-guide directions are hypotheses informed by RGB, documentation and privileged inspection; the reviewed seed received no Hint, and assistant/model judgments are not human confirmation.

## Suggested Directions
- Consider comparing tabletop boundaries, curved chair outlines, wall/floor junctions and negative spaces together in official-view crops and full frames; distinguish furniture dimensions, visible subdivisions and placement.
- Reusable assemblies may preserve recognizable supports and fixtures when dimensions and pose remain adjustable. Before repetition and after layout edits, check silhouettes, orientation, clearance and connections; side/top diagnostics supplement, not replace, the official view.
- Consider separating reflected shapes, reflection sharpness, surface pattern and illumination in appearance trials. Check material coordinates/transforms and final-scale detail; glossy need not mean metallic, and procedural stone is only an optional experiment.
- Consider tracing apparent supports through floor contacts to geometry above them. Projection alone cannot establish visibility; sparse support samples or bounds cannot prove stability or exclude intersections.
- Keep editable source/resources and check that they recreate the saved scene and official render. Independent reproduction succeeded in the reviewed seed, but does not establish visual fidelity or Hint benefit.

## Key Location Clues
Contract-established student locations, not inspected fresh-session contents:
- `/capabilities/SKILL.md` introduces K0; `/capabilities` contains its library: check local documentation before using helpers.
- `/app/reference.png` supplies RGB; `/app/initial.blend` supplies the camera-only initialization.
- `/app/build.py`, `/app/scene.blend`, `/app/final.png` are required output destinations, not inherited reconstruction work.

## Critical Warnings
- Review observations suggest overly regular, finely divided tabletops and undersized furniture: spacing alone leaves dimensions and subdivisions unchanged. Consider visible boundaries rather than inferring hidden inventory from a grid.
- The seed's forward-placement revision improved foreground occupancy but worsened chair cropping; no human ranking confirms overall improvement. Consider chair completeness, negative space and scale jointly; cropped geometry can still affect reflections/shadows.
- Assistant review flagged compact chair silhouettes, but separate meshes, brightness differences and bounding-box overlap do not prove intersections or different materials. Consider local joint/contact inspection; moving one part can disconnect it, while moving an assembly can alter clearance.
- Darker floor values and lower roughness were changed alongside layout, so isolated benefits remain unknown. Models differed on overall versus local brightness; consider controlled appearance comparisons rather than shader names. The pale tabletop strip and lamp illumination remain unexplained; avoid assuming painted bands or compensating through frozen exposure/color settings. Excessive texture or mirror sharpness can overwhelm furniture.
