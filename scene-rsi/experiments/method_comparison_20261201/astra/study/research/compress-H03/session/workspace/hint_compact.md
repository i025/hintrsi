## Problem Analysis
Rounded chair silhouettes amid repeated desks are the primary comparison: reviews report improved rear visibility alongside taller, panel-like foreground backs. Consider intrinsic contour separately from pose and occlusion; layout/cropping and rendered tone are secondary concerns under the frozen official camera and formal render/color settings.

## Suggested Directions
- Compare near and far chair outlines with the reference. Rounder foreground contours with reference-consistent rear occlusion support a shared-profile change; greater rear visibility accompanied by taller, flatter foreground backs contradicts that direction. Smoothing alone is not validation.
- Consider contour, pose and placement separately. Prior assistant reviews found slender supports, rolling bases and readable seat transitions useful scaffolding; retain them only while official-view contours/gaps and diagnostic joint checks remain reference-consistent. No particular generator is required.
- Consider tabletop corners/breaks, chair outlines, wall/floor junctions, negative spaces and frame intersections together. Earlier movements improved occupancy or lamp visibility but worsened cropping; student selections and assistant/model objections differed. Match reference-specific cropping, not maximum visibility.
- Consider isolated appearance comparisons: rendered charcoal-top/pale-support contrast, the pale foreground tabletop band, and broad floor reflections. Historical darker tops were useful, but did not transfer automatically; inspect reflected shapes, sharpness, surface marks and brightness separately at final image scale.

## Key Location Clues
- `/capabilities/SKILL.md`: contracted K0 entry; consult local documentation before helpers.
- `/app/reference.png`: contracted RGB reference.
- `/app/initial.blend`: contracted camera-only initialization; preserve official settings.
- `/app/build.py`, `/app/scene.blend`, `/app/final.png`: required source, scene and render destinations, not inherited reconstruction assets.

## Critical Warnings
- Shared-profile edits can trade rear visibility for foreground distortion; check both. Global moves/scales can change local proportions, peripheral visibility and lighting relationships; investigate local spacing/poses too, separating layout from appearance edits.
- Dark base values or sharper reflections need not match tone. The tabletop band's cause remains unresolved: investigate illumination/reflection versus surface appearance, not an assumed painted strip. Gloss need not mean metal; visible lamps need not dominate lighting. Check texture coordinates/transforms before procedural detail; strong patterns or mirror sharpness can overwhelm furniture. Do not compensate through frozen settings.
- Projected/bounding-box overlap is not collision: consider side/top checks of joints, clearance and floor contact. Sparse support samples/bounds cannot validate stability; projection cannot establish visibility. Isolated part moves can break joints.
- Regularity/occlusion cannot establish hidden counts; reconcile visible instances and distinguish reflections from supports. Missing visibility is not missing construction; cropped geometry can affect shadows/reflections.
- With chained location/matrix edits, compare intended and saved assembly placement: a historical discrepancy did not recur in later sampled simple shifts; its mechanism remains uncertain. Consider source regeneration and saved official-view rendering checks, retaining editable resources; reproducibility is not structural or visual validation. Diagnostics never replace the official view.
