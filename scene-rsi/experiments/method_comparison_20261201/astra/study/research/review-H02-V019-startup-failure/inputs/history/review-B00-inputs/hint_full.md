# Reconstruction Hint

## Problem Essence
Reconstruct an editable Blender scene from the supplied RGB using the unchanged official camera and formal render/color settings. Repeated, overlapping furniture and strong floor reflections make depth order, support identification, and appearance decomposition difficult; these observations do not establish a particular implementation error.

## Key Files and Locations
- `/capabilities/SKILL.md` is the student-visible K0 entry point, and `/capabilities` is its library root, as specified by the supplied location contract. Read the local documentation before using helpers; teacher-workspace library paths are not student paths.
- `/app/reference.png` and `/app/initial.blend` are the contracted reference and camera-only starting scene. These locations come from the contract, not inspection of a fresh student session.
- `/app/build.py`, `/app/scene.blend`, and `/app/final.png` are required output destinations, not pre-existing reconstruction code.
- K0 documentation inspected by the teacher describes `spatial.project_points`, `support.sample_support`, `support.world_bounds`, and `appearance.directional_stone`. Verify their local interfaces before use. General library advice about camera adjustment does not apply to this task.

## Solution Approach
**Direct RGB observations.** Thin dark tabletops form receding bands with pale slender supports. Chair silhouettes have rounded backs and seats, central supports, and branching rolling bases; their visible orientations differ. Warm pale walls, light base trim, tall pale cabinet-like forms, and standing lamps frame the furniture. The dark floor shows conspicuous reflections alongside faint surface variation. Foreground cropping and rear occlusion hide substantial structure.

**Teacher-prior directions.** Compare tabletop corners, chair outlines, wall/floor junctions, and negative spaces as a connected set of image constraints. A repeated layout can explain several landmarks together, but quantities, spacing, hidden extents, and departures from regularity remain your decisions. Parameterized furniture assemblies make it easier to revise proportion and pose without disconnecting components. Give curved chair silhouettes attention independently of fine surface detail.

**GT-informed transferable principle.** Read-only inspection of the actual scene's assigned materials and shader connections reinforces the importance of distinguishing surface pattern, reflection response, and illumination instead of treating every visible brightness boundary as painted color. This does not prescribe a target shader: investigate base appearance, roughness, and optional layered reflectance separately. The privileged implementation is one possible explanation, not the uniquely correct reconstruction.

**Unresolved hypotheses.** Broad floor brightness changes may be largely reflected room/furniture structure, while finer marks may belong to the surface. The pale foreground tabletop band could involve illumination or reflection rather than a separately colored region; the inspections did not causally resolve it. Visible lamp geometry does not establish how much illumination it contributes.

## Implementation Directions
- Inspect the initialization before building. Preserve its official camera and formal render/color configuration; use geometry and layout changes rather than lens search. Diagnostic views must not replace the official view.
- Compare reference-aligned crops and full-frame renders. Tabletop edge spacing, chair-back silhouettes, visible gaps, and floor contacts are more useful early constraints than tiny texture details. Record which variable changed between candidates.
- If using `spatial.project_points`, check coordinate conventions and depth interpretation. Projection alone does not establish visibility; use renders to confirm occlusion.
- Inspect chair and desk assemblies from side/top diagnostic views for joint connectivity, clearance, and contact. Support sampling requires explicit support surfaces and adequate coverage; bounds or sparse rays cannot prove physical stability or absence of intersections.
- For floor appearance, examine whether a discrepancy concerns reflected shapes, reflection sharpness, surface pattern direction, or overall brightness before choosing a material edit. A glossy appearance need not imply a metallic surface. Test roughness or layered reflectance without simultaneously increasing texture contrast.
- Inspect material coordinates and object transforms before adding procedural variation. The documented stone helper is a general experiment, not a required floor material or a demonstrated match. Judge procedural detail at the final image scale as well as in close-up.
- Keep editable source and resources with the deliverables. Verify that the source recreates the saved scene and that the saved scene renders from the unchanged official view. Prioritize large forms and overlap within the available execution budget.

## Pitfalls and Edge Cases
- Reflections can resemble extra supports. Trace candidate shapes to floor contact and geometry above the floor before adding objects.
- Occlusion does not prove absence, and a convenient regular grid does not prove hidden furniture exists. Concealed structure remains ambiguous.
- Moving only a caster or leg may repair apparent contact while breaking a joint. Moving a whole assembly can change clearance and silhouette; check both.
- Cropped objects may still affect shadows and reflections. Do not truncate geometry simply at the image boundary.
- Overly strong texture or mirror-sharp reflections can dominate the furniture. Do not compensate by changing frozen exposure or color management.
- Shader connections establish implementation structure, not the causal contribution of each node to a rendered pixel. No controlled GT rerender or material ablation was performed.

**Guidance provenance:** This is explicit Hint assistance based on the RGB, the supplied student-location contract, K0 documentation, and authorized read-only structured and real-scene GT inspection. Target-specific findings and query outputs are retained separately in the private source report, not supplied as reconstruction parameters. No student reconstruction or independent evaluator result was inspected, and the proposed workflow has not been tested on a student scene.
