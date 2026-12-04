## Problem Analysis
Reconstruct the densely furnished room from RGB, preserving the frozen official camera and formal render/color settings. User priorities are visible furniture quantity, connected chairs without apparent intersections, material appearance, orientation, and distribution without excessive empty foreground—not a validated ranking.

## Suggested Directions
- Consider tracing separate dark rectangular tabletops and gray rolling-chair silhouettes by foreground, middle and rear regions; compare gaps and overlaps rather than object totals, excluding reflections from furniture counts.
- Consider checking foreground scale and edge cropping alongside rear-row spacing, tabletop proportions and the blank wall above; the room should not read as a small isolated furniture cluster.
- Compare rounded chair backs, curved seats, slender stems and wheeled bases individually, including the left foreground profile versus broader backs elsewhere. Check part continuity and facing relationships.
- In the lit official view, compare the very dark reflective floor and subtle divisions, dark-gray tabletops, softly shaded gray chairs, light metallic-looking supports, warm pale walls and white trim. Look for recognizable reflections and contact shadows.
- Consider preserving side-wall cabinet-like silhouettes and tapered lamp shades, including the cropped right lamp. Keep unseen construction restrained; ambiguous fragments need not become elaborate additions.

## Key Location Clues
- `/app/reference.png`: supplied RGB comparison image.
- `/app/initial.blend`: camera-only starting scene; retain its official setup.
- `/capabilities/SKILL.md`: capability-library entry point.
- `/app/build.py`, `/app/scene.blend`, `/app/final.png`: executable build, editable scene and official render deliverables; retain required local resources in `/app`.

## Critical Warnings
- A prior no-Hint student revision moved furniture and reversed chairs together; assistant review judged foreground presence and back-facing presentation locally improved, not fully matched. With repeated furniture in the frozen view, consider placement changes only against proportions, gaps, overlaps and cropping across regions; coupled changes establish no isolated benefit.
- Existing low roughness produced reflections yet assistant review found a lighter, softer floor and overly light tabletops. Shader labels cannot establish appearance: consider material and lighting together under frozen color settings, checking darkness, reflection definition and tabletop contrast; neither contribution was isolated.
- Common chair reversal left narrow, scooped backs in that review. Consider checking back width, upper contour and seat relationship individually; orientation cannot repair shell shape.
- Review flagged an unsupported upper-right diagonal wall boundary; investigate visible discontinuities without assuming architecture. Its cause and the pale tabletop patch's cause remain unknown; the patch need not imply an inserted panel.
- No count or penetration error was confirmed. Consider regional silhouette checks and auxiliary views for ambiguous contacts, not hidden-count guesses; diagnostics do not replace official-view comparison. These assistant judgments and teacher hypotheses are not human labels, score-based preferences or evidence of Hint benefit.
