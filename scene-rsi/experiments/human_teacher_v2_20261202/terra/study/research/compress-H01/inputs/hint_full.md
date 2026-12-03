# Initial reconstruction guidance

## Scope
Reconstruct from the supplied RGB reference using your own methods. Keep the official RGB-derived camera and render/color configuration frozen; camera fitting is not a learning objective. This guide describes reference requirements, not defects in an existing result.

## What deserves attention
The user particularly values visible furniture quantity, coherent chair connections without apparent intersections, material appearance and orientation, and furniture distribution without excessive empty foreground. These are related checks rather than a prescribed ranking.

The reference shows a densely occupied room with repeated rectangular dark tabletops receding in rows, slender light-colored supports, and gray rolling chairs. Trace separately readable tabletop boundaries and chair silhouettes across foreground, middle and rear regions. Do not count reflections as furniture or assume every partly concealed support is a separate item. Preserve the rhythm of gaps and overlaps rather than merely adding enough recognizable objects.

Foreground furniture is large and partly cropped, especially at the right and bottom. The room should not become a small furniture cluster surrounded by empty floor. Compare occupied regions, the gaps between rows, the large blank wall area above, and the progression of apparent furniture size into depth in the fixed main view.

Chair silhouettes deserve particular care: rounded backs and curved seat shells contrast with narrow central supports and radiating wheeled bases. The left foreground chair presents a different side/profile silhouette from the broad backs nearer the center and right. Compare visible seat/back relationships and facing directions individually rather than giving all chairs an identical projected pose. Check that shells, stems, base arms and wheels read as connected, and that tables do not visibly cut through chairs. Occlusion alone is not proof of collision; an auxiliary view can resolve your own geometry without revealing the reference's hidden parts.

The floor is very dark and strongly reflective, with recognizable furniture reflections and subtle surface divisions. It is not simply a uniformly black matte plane. Tabletops are dark gray; chairs have softly shaded gray surfaces; slender supports and chair bases show lighter metallic-looking highlights. Warm pale walls and white base trim contrast with the dark lower half. Judge these appearances together in a material render: excessive brightness, weak reflections or overly shiny furniture can change the scene even with plausible geometry. The broad lighter area on the near-right tabletop is an appearance observation, not firm evidence for a separate inserted panel.

Peripheral objects help establish the room: pale upright cabinet-like units sit near the side walls, and slender floor lamps with tapered shades rise nearby. The right lamp is cropped. Preserve their visible silhouettes and relationships to the furniture and wall boundaries; hidden cabinet construction and lamp bases need independent, restrained interpretation.

## Inspecting your own result
Compare the formal main-view render with the reference at delivery resolution. Follow tabletop edges, chair backs, legs and floor contacts through overlaps; compare visible furniture quantity by region, not Blender object count. Inspect foreground cropping and open floor area together with rear-row spacing. Look at chair-part continuity and apparent intersections, then use supplementary views only where necessary to distinguish an actual collision from projection. Inspect material appearance in a lit render, including reflections, contact shadows and the contrast between walls, furniture and floor. Supplementary views do not replace the official main view.

## Uncertainty and delivery
A single image does not establish absolute dimensions, hidden furniture counts, exact materials, or unseen construction. Small ambiguous edge fragments should not drive elaborate speculative additions. Prefer a coherent editable interpretation of visible evidence. These priorities are reasoned guidance, not validated aesthetic weights or a claim that a method has succeeded.

Deliver executable `/app/build.py`, editable `/app/scene.blend`, and `/app/final.png` at 640 × 360, retaining required local resources in `/app`. Choose your own implementation and revision process within the supplied budget.
