## Problem Analysis
Reconstruct the densely furnished room from RGB, preserving the frozen official camera and formal render/color settings. User priorities are visible furniture quantity, chair connections without apparent intersections, material appearance and orientation, and distribution without excessive empty foreground; these are related checks, not a validated ranking.

## Suggested Directions
- Consider tracing separately readable dark rectangular tabletops and gray rolling-chair silhouettes by depth region, distinguishing furniture from reflections and concealed supports. Compare gaps, overlaps, foreground cropping, apparent size progression and blank upper wall space rather than object totals.
- Consider checking rounded chair backs, curved seats, narrow stems and radiating wheeled bases for continuity. Compare individual facing silhouettes, especially the left foreground profile versus broader central/right backs; auxiliary views can distinguish your own collisions from projection but cannot replace the official view.
- Consider judging dark tabletops, softly shaded gray chairs, lighter metallic supports, warm pale walls and white trim together in a lit render. The dark floor should retain readable reflections and subtle divisions rather than become uniformly matte black.
- Consider preserving peripheral cabinet-like silhouettes and slender lamps with tapered shades, including the cropped right lamp. Keep hidden construction restrained: ambiguous fragments and the near-right tabletop's lighter region do not establish separate components.
- A prior execution darkened tops and strengthened reflections, judged locally useful by the assistant review. If pursuing similar appearance changes, compare reflection readability and wall/furniture/floor contrast in the official view; simultaneous layout edits prevent attributing overall benefit to material changes.

## Key Location Clues
- `/app/reference.png`: supplied RGB reference.
- `/app/initial.blend`: camera-only starting scene.
- `/capabilities/SKILL.md`: capability-library entry point.
- `/app/build.py`, `/app/scene.blend`, `/app/final.png`: executable build, editable scene and official render deliverables; retain required local resources in `/app`.

## Critical Warnings
- Filling the frame is not sufficient: the reviewed execution gained occupancy while tabletop boundaries deteriorated. After redistributing repeated furniture, consider checking adjacent surface separation, internal assembly relationships and cropping; excessive empty foreground was not that attempt's leading defect.
- New sharp bands at repeated junctions after layout edits may be geometric artifacts rather than shader features. The teacher's overlap hypothesis had diagnostic support but no repair trial; inspect your own surface relationships before inventing insets or changing materials. This does not explain every reference marking.
- Darker settings alone may leave pale rear chairs, cool room coloration and incorrect chair curvature/facing unresolved; compare these independently in RGB. Those mismatches are assistant judgments, not human labels.
- The reviewed student received no task-specific Hint, so neither adoption nor compression failure is established. Automated RGB judgments and student checkpoint selection do not establish user preference or a successful method.
