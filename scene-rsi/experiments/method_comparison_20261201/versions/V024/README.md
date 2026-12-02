# V024: zero-response transport recovery

The actual failures are workspace-routing discovery errors with no model response. This utility retains all attempts and performs one engineering continuation; it does not choose by score or repeat valid responses.

Astra H03 used 11 failed requests and 471.172599 seconds. It reuses the frozen reference, Hint, K0 and camera-only initialization in `student-continued-01`, with **428 seconds / 13 requests** remaining, followed by the unchanged evaluation workflow in `evaluation-continued-01`. Prompt text changes only to state the actual remaining budget.

Terra H03 retains its completed Student. RGB used 4 requests / 94.992455 seconds; human review used 8 requests / 247.517761 evaluator seconds. Recovery runs **265 seconds / 4 requests**, then **352 seconds / 8 requests**, retaining original technical evidence without reexecution.

Restoring the original evaluation request caps is engineering recovery under the user instruction to finish planned experiments. It is not separate itemized user approval of extra requests. All 12 prior transport attempts remain charged; existing branch/global caps and deadline enforcement remain in force. Models, evaluation standards and technical algorithms do not change.

`prior_student_runs` and `prior_evaluation_directories` preserve original attempts. Collector `student_attempts` displays failed and current Student records, while distinct session paths prevent double counting. Existing V022 and V023 accounting remains intact. Stops propagate and no automatic retry loop is added.

```bash
python resume_transport_failure.py run --phase evaluation --arm terra --label H03
python resume_transport_failure.py run --phase student --arm astra --label H03
```

Only run when the same arm has no other study writer. Use `plan` for read-only inspection. Fourteen offline checks passed; verification invoked no model, Blender or process signals. The initial test-only JSON-path error and its correction are retained in `verification.json`.

Root reported starting Terra continuation at 06:53 UTC after the five transport tests passed. The subsequent source edit only clarified authorization wording. Final historical plans read original paths in memory; no live study file was changed by archiving. Actual runtime results are separate from this engineering acceptance.
