## Problem Analysis
Reconstruct editable furniture and room geometry from RGB while preserving the official camera and formal render/color settings. Overlap, cropping and floor reflections make quantity, depth and appearance ambiguous; user priorities emphasize visible quantity, connections, orientation, materials and distribution.

## Suggested Directions
- Consider comparing tabletop breaks, rounded chair outlines, negative spaces, floor contacts and peripheral furnishings together in reference-aligned crops and full-frame renders; prioritize these over fine texture.
- Reusable assemblies may ease editable construction, but retain reuse only where rendered silhouettes, poses, joints and contacts check out. The reviewed execution produced recognizable furniture and independently reproducible deliverables, not demonstrated fidelity gains.
- Consider side/top diagnostics for uncertain connections and clearance; they do not replace the official view. Moving a leg alone can break a joint; whole-assembly moves can change clearance. Bounds, sparse support samples and projection alone cannot establish contact or visibility.
- Consider separating reflected shapes, reflection sharpness, surface pattern, illumination and base value in appearance tests. Check coordinates and transforms before procedural detail, judge it at final scale, and isolate changes when testing causes; no specific shader or texture is established necessary.
- Keep editable source/resources and consider checking source regeneration and saved-scene rendering from the official view. Technical reproducibility is distinct from reference accuracy.

## Key Location Clues
These are supplied student-location contracts, not fresh-session inspections.
- `/capabilities/SKILL.md` introduces the `/capabilities` library; check local documentation before helpers.
- `/app/reference.png` supplies RGB evidence; `/app/initial.blend` is the camera-only initialization.
- `/app/build.py`, `/app/scene.blend`, `/app/final.png` are output destinations, not inherited reconstruction work.

## Critical Warnings
- The no-Hint review reports that a global move improved foreground occupancy while worsening edge crops and losing visible side-lamp detail. Consider foreground and peripheral landmarks before accepting revisions; nonvisibility does not prove missing geometry or distinguish cropping from occlusion. Student preference was not user confirmation.
- Assistant review found broad upright chair backs despite curved-shell construction. Consider profile, pose and edge lighting, not smoothness alone; actual intersections remain unverified.
- Tabletop judgments conflict: assistant review found excessive lightness, while automated evaluation called them charcoal. Consider inspecting the pale foreground band without assuming painted color. Combined layout/color edits do not isolate causes.
- Assistant review flagged floor reflection structure; automated feedback emphasized softness. Consider reflected geometry and lighting as well as roughness, rather than darkening alone. Model judgments also flagged insufficient wall warmth; inspect rendered appearance without changing frozen color settings.
- Reflections can resemble supports, regular repetition can invent hidden furniture, and cropped geometry still affects reflections/shadows. Consider tracing contacts and retaining uncertainty about concealed structure. Excessive texture or mirror sharpness can overwhelm furniture; inspect at final scale.
