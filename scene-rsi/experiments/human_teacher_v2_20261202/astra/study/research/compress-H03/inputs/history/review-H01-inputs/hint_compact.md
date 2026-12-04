## Problem Analysis
Reconstruct a densely furnished room from the RGB reference, keeping the official camera and formal render/color settings frozen. User priorities concern visible furniture quantity, coherent chair connections, appearance/orientation, and distribution; these are related checks, not ranked weights.

## Suggested Directions
- Consider tracing dark rectangular tabletop boundaries and gray chair silhouettes by foreground, middle and rear regions; reflections and concealed supports should not inflate visible quantity. Compare row gaps, overlaps and apparent size progression.
- Consider foreground cropping, especially right and bottom, alongside rear spacing and the blank upper wall. Avoid a small furniture cluster surrounded by floor, but do not assume excessive empty foreground is an established defect.
- Compare chair orientations individually: the left foreground profile differs from broader backs elsewhere. Rounded backs and curved seats may need attention alongside connected stems, radiating bases and wheels; follow contacts through overlaps.
- Consider lit appearance jointly: very dark reflective flooring with subtle divisions, dark gray tabletops, softly shaded gray chairs, lighter metallic supports, warm pale walls and white trim. Compare reflections, contact shadows and relative brightness, not isolated material settings.
- Consider side cabinets and slender lamps with tapered shades as composition landmarks, including cropping. Keep ambiguous hidden construction restrained; compare the formal render at delivery resolution, using auxiliary views only to inspect your own geometry.

## Key Location Clues
- `/app/reference.png`: supplied RGB reference.
- `/app/initial.blend`: camera-only starting scene; preserve official settings.
- `/capabilities/SKILL.md`: capability entry point.
- `/app/build.py`, `/app/scene.blend`, `/app/final.png`: executable build, editable scene and required 640 × 360 render; retain required local resources in `/app`.

## Critical Warnings
- The prior review reports that bundled pose/layout changes improved foreground facing while losing right-fixture readability; left fixtures also appeared too small and inward. Asset presence cannot ensure image contribution. After overlap/cropping changes, consider checking both foreground cues and peripheral silhouettes in the frozen view; no isolated cause was established.
- The reviewed floor already reflected furniture, yet appeared too light with conspicuous divisions. If your reflective floor differs similarly, consider illumination and surface response separately, judging lit reflection contrast and tabletop variation; low roughness alone is insufficient, and no successful correction was tested.
- The pale near-right tabletop region is an appearance cue, not proof of an inserted panel; consider matching its visible tonal effect without speculative construction.
- Apparent chair intersections may be occlusions; consider close diagnostic inspection before changing connections. A distant diagnostic cannot verify contacts and never replaces the official view.
- These are provisional assistant review judgments, not human labels. The prior student had no task-specific Hint; neither Hint benefit nor neglect is established. Automated scores do not establish user preference or method success.
