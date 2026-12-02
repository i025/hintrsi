## Problem Analysis
Reconstruct editable furniture and room geometry from RGB while preserving the official camera and formal render/color settings; overlapping silhouettes and floor reflections make depth and appearance ambiguous. User priorities concern visible quantity, connections, appearance, orientation and distribution; the original guide offers RGB observations and teacher hypotheses, while the subsequent review reports student execution and provisional assistant/model judgments, not human confirmation.

## Suggested Directions
- Consider comparing tabletop corners, rounded chair outlines, wall/floor junctions, negative spaces and peripheral furnishings together in official-view crops and full frames; assess foreground occupancy without sacrificing boundary visibility.
- Editable furniture assemblies may help preserve recognizable slender supports, curved shells and wheeled bases, as reported in prior execution. If useful, treat them as scaffolding rather than validated dimensions: check local contours, poses and gaps against RGB, and connectivity in diagnostic views.
- Consider distinguishing reflected shapes, reflection sharpness, surface pattern and illumination before material edits. Check material coordinates and transforms; procedural detail should remain convincing at final image scale, and glossy need not mean metallic.
- Consider isolating layout and appearance experiments and recording changes. Geometry movement relative to lights can alter appearance; diagnostic views supplement, never replace, the official view.
- Keep source and resources editable; check that source recreates the saved scene and its official-view render. Prioritize large forms and overlaps over tiny texture details.

## Key Location Clues
Contract-established locations, not inspected fresh-session contents:
- `/capabilities/SKILL.md` is the K0 entry point within `/capabilities`; check local helper documentation before use.
- `/app/reference.png` supplies RGB and `/app/initial.blend` supplies the camera-only initialization.
- `/app/build.py`, `/app/scene.blend` and `/app/final.png` are required output destinations, not existing reconstruction code.

## Critical Warnings
- Prior execution improved foreground occupancy and rear facing, but increased base cropping and lost a lamp's visibility; the student preferred it while assistant/model reviews objected. Consider local dimensions, spacing and poses alongside full-frame anchors, not camera changes; missing visibility is not missing construction.
- Assistant/model reviews flagged a narrow, flat-topped chair despite curved, smoothed construction. Consider shape and pose separately; smoothing alone need not recover silhouettes.
- Reviews flagged light tabletops, an unresolved pale tabletop band and prominent floor lines. Dark base values or sharper reflections alone need not fix rendered tone; investigate lighting, reflected surroundings and surface marks separately. Concurrent edits prevent causal attribution; the band's origin remains uncertain.
- Projected or bounding-box overlap does not prove collision; consider diagnostic clearance, joints and floor contacts. Sparse support checks cannot establish stability. Reflections can resemble supports, and regularity cannot establish hidden counts: compare visible instances without inventing concealed furniture. Cropped geometry may still affect reflections and shadows.
- No Hint reached the reviewed student; technical reproduction and unpaired automated scores establish neither visual success nor Hint benefit. Preserve frozen settings rather than compensating through exposure.
