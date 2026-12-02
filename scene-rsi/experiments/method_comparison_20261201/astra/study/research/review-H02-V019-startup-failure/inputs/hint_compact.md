## Problem Analysis
Reconstruct editable furniture and room geometry from RGB while preserving the frozen official camera and formal render/color settings. Repetition, occlusion and floor reflections complicate shape, depth and appearance; user priorities emphasize visible quantity, connections, orientation, materials and foreground distribution. This guidance combines original-guide observations and teacher hypotheses with reported student execution and provisional assistant/model reviews, not human validation.

## Suggested Directions
- Consider connected image constraints: tabletop corners, rounded chair outlines, negative spaces, floor contacts and reference-specific frame intersections. Compare crops and the full official view before accepting local dimensions, spacing or pose changes.
- Editable assemblies may preserve recognizable dark tops, pale slender supports, curved shells and wheeled bases, as reviews report. Treat these as scaffolding, not validated proportions; retain features only when silhouettes, gaps and joints remain reference-consistent after revision.
- Consider separating layout and appearance experiments. Inspect reflected shapes, sharpness, broad tone and surface marks independently; check material coordinates and transforms before procedural detail, judging it at final image scale. Gloss does not require metal; a stone helper is optional, not a demonstrated match.
- Consider side/top diagnostics for connectivity, clearance and floor contact, without replacing the official view. Projection alone cannot establish visibility; sparse support samples cannot prove stability. Cropped geometry may still affect reflections and shadows.
- Consider checking intended versus saved relative assembly placement after chained transforms, especially mixed location/matrix edits. The later review reports a source/state discrepancy, but its mechanism and visual impact remain untested. Keep editable source/resources and verify regeneration and the saved official-view render.

## Key Location Clues
Contract-established student locations, not inspected fresh-session contents:
- `/capabilities/SKILL.md`: K0 documentation entry; consult local interfaces before using helpers.
- `/app/reference.png`: RGB comparison image.
- `/app/initial.blend`: camera-only initialization.
- `/app/build.py`, `/app/scene.blend`, `/app/final.png`: required source, scene and render destinations.

## Critical Warnings
- Global grouping edits reportedly improved occupancy or lamp visibility but worsened chair cropping or scale. Student preferences conflicted with assistant/model objections; inspect reference-specific boundaries rather than maximizing visibility. Camera-oriented feedback is not permission to change the camera.
- Curved construction and smoothing left flat-looking chair outlines in both reviews. Consider local contour, pose and scaling separately; neither a generator nor changed facing guarantees silhouette agreement.
- Projected or bounding-box overlap cannot prove collision. Inspect joints and clearance separately; moving a lone part may break connections. Regularity and occlusion cannot establish hidden counts: reconcile visible instances and distinguish reflections from supports before adding furniture.
- Dark base values or sharper reflections alone did not establish matching tone. Consider lighting, surroundings and surface marks separately; coupled edits obscure causes. The pale tabletop band's origin remains unresolved. Avoid overpowering texture/reflections or compensating with frozen exposure/color settings.
- Reported reproducibility establishes technical completion, not fidelity. Automated score increases and partial guidance/action correspondence establish neither user preference nor causal Hint benefit.
