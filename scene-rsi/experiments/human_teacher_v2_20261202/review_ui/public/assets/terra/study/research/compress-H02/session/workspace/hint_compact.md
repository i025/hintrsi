## Problem Analysis
Reconstruct the densely furnished room from RGB while preserving the frozen official camera and formal render/color settings. User priorities are visible furniture quantity, coherent chair connections, material appearance, orientation and distribution—not a prescribed ranking; a single image leaves hidden construction uncertain.

## Suggested Directions
- Consider tracing readable dark rectangular tabletops and gray chair silhouettes by foreground, middle and rear regions, distinguishing reflections from furniture and concealed supports from separate items.
- Compare foreground scale, right/bottom cropping, row gaps, overlaps and the blank wall above together; occupied area alone does not establish correct proportions or quantity.
- Consider checking rounded backs, curved seats, slender stems and radiating wheeled bases individually, especially the left foreground profile versus broader backs elsewhere. Follow connections and floor contacts through overlaps.
- In the lit official view, compare dark floor reflections and subtle divisions, dark-gray tabletops, softly shaded gray chairs, lighter metallic supports, warm pale walls and white trim. Preserve useful darkness and rounded contours only where comparison supports them.
- Consider checking side cabinets and tapered lamp shades against wall and furniture boundaries, including the cropped right lamp. Use restrained interpretations of unseen parts and ambiguous fragments.
- Compare at delivery resolution; supplementary views may diagnose your geometry but cannot replace the official view. Keep an editable scene and executable build with required local resources.

## Key Location Clues
- `/app/reference.png` supplies the RGB reference; `/app/initial.blend` supplies the camera-only initialization.
- `/capabilities/SKILL.md` is the capability entry point.
- `/app/build.py`, `/app/scene.blend`, and `/app/final.png` are the required executable, editable scene and formal render outputs.

## Critical Warnings
- Reviews report that a group move partly improved foreground presence, whereas a later added-row revision increased crowding and was rejected. Consider readable boundaries, proportions and overlaps before adding density; neither transformation is a validated recipe.
- A glossy shader can still produce light, soft reflections. Reviews judged later floor darkness improved, not complete; consider lighting, reflection definition and tabletop contrast rather than blanket darkening. Coupled layout/material changes cannot isolate either effect.
- Reviews judged rounded backs locally improved, but uniform facing and thick separate-looking seats remained concerns. Consider individual profiles and continuity, not uniformly broad padded chairs; occlusion is not confirmed penetration.
- An earlier unsupported wall diagonal was not evident later: check visible discontinuities rather than assuming architecture or a persistent defect. The pale near-right tabletop region does not establish an inserted panel; inspect appearance and peripheral relationships.
- These are provisional assistant/reviewer judgments, not human labels. The earlier student had no Hint; later receipt and aligned actions do not establish causal benefit. Automated score changes do not establish user preference or method success.
