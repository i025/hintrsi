# Independent human-aligned scene evaluator

This module evaluates one Student scene against its reference image. It is a standalone development artifact and is **not connected to the RSI pipeline**. Its initial capability package is `provisional`, assembled from general development-derived observation principles. Engineering checks do not establish human-aligned quality or human defect recall.

## Inputs and outputs

Python contract:

```python
from human_aligned_evaluator.evaluator import evaluate

feedback = evaluate(reference_image, student_blend, capability_library,
                    output_dir, config, optional_student_render=None)
```

`reference_image` is the task reference; `student_blend` is the actual current Student scene. A normal delivered rendering may be supplied. The evaluator does not need a target scene, target 3D ground truth, other Student trajectories, prior machine judgments, per-case human answers, or Student source code. `capability_library` is the directory containing `manifest.json` and the three named Markdown files. Inputs must remain unchanged; execution operates on independent copies.

For CLI use from `scene-rsi`, the existing host environment uses `/srv/lab-disks/disk2/users/xymo/hint-baseline-run/env/bin/python` as its Python interpreter. Replace `python` below with that path on this server:

```sh
python -m human_aligned_evaluator \
  --reference /path/reference.png \
  --student-blend /path/scene.blend \
  --capability-library human_aligned_evaluator/capability_library \
  --output-dir /path/new-evaluation \
  --config /path/evaluator-config.json
```

Supply `--student-render /path/final.png` when a delivered render is available. Model sessions reuse the repository's Claude Agent SDK and Codex CLI Bridge, normally `gpt-6.1-terra / low`, and the installed Blender environment. The configuration controls elapsed time, at most 12 model requests and at most 4 extra diagnostic views; the evaluation run records actual usage. Account authentication and environment setup follow the existing local SDK; credentials are never included in the output to publish.

The output contract comprises `feedback.json`, `report.md`, `evidence/`, `tool_trace.jsonl` and `run_summary.json`. Feedback carries version, execution status, main-view defects, additional observations, technical findings, coverage, uncertainties and evidence references. `partial` and `failed` describe incomplete execution; an empty issue list is not evidence of a flawless scene. Diagnostic views are not the normal delivered view. No aggregate score or A/B preference is implied.

## Capability package

`capability_library/manifest.json` describes version, provenance, entry points, scope and provisional validation state. The three Markdown entries specify general observation principles, importance considerations and a workflow. They do not contain case IDs, per-image labels, target coordinates or answer templates. They are frozen input to a run; the evaluator neither modifies nor evolves them.

## Pipeline adapter and offline replay

`adapter.evaluate_job(job, capability_library, output_dir, config)` defaults to `integration.enabled=false`: it returns a disabled status without starting an evaluator. `adapter.replay(...)` is an explicit offline compatibility call. Both derive the actual saved reference, `workspace/scene.blend` and optional `workspace/final.png` from `job['student_run']`; no other Student artifacts are sent. The returned wrapper retains `job_id` as `run_id` and the structured feedback unchanged. A replay is not a pipeline integration or a Student/RSI run.

Example configuration (not installed in the production pipeline):

```json
{
  "integration": {"enabled": false},
  "evaluator": {"seconds": 900, "calls": 12, "cpus": [0, 1, 2, 3], "port": 18865, "max_diagnostic_views": 4}
}
```

Choose actual permitted CPU IDs and a free port for the host. A future explicit integration can examine the current `harness/run_rsi.py` `Controller.evaluate_job` and `analysis/evaluate_student.py` preparation, technical, visual and collection stages. `Controller.execute_student` constructs a job with `job_id`, `student_run`, `evaluation_directory` and task reference; the existing evaluator saves feedback to its own `evaluation_directory/feedback.json`. This adapter is not a drop-in replacement for that existing feedback schema. Future integration must explicitly decide how to store and consume this separate F while retaining its evidence, scope, uncertainty and execution status; it must not turn F into an invented visual score, A/B preference, ranking or promotion decision. No changes have been made to the controller or its defaults here.

The offline unit check uses a stub evaluator and does not itself establish Blender or model functionality:

```sh
PYTHONPATH=. python3 -m unittest discover -s human_aligned_evaluator/tests -p 'test_adapter.py' -v
```

The real end-to-end acceptance records and any readiness status must be read separately. Never copy raw reference or Student images, private mappings, human feedback, full private trajectories or credentials to a public branch.
