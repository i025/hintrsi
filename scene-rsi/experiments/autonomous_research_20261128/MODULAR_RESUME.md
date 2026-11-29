# Modular continuation

This entry point preserves the completed States result from `modular_history_retry01/states`, including its raw output, reference-linkage output and measured costs. It checks that its actual input catalog, evidence set and no-GT condition match `integrated/run_integrated.py` before creating a new attempt. It then runs Alignment, CTCD and Acquisition with the existing research-role entry point. Acquisition receives the linked CTCD output and the indexed expanded comparison file, as well as the same authorized raw evidence. It can reject all proposed knowledge or make no candidate.

The prior States call used 9 requests, 423,305 input tokens and 4,974 output tokens; its actual SDK time was approximately 187 seconds. The previous Alignment attempt was interrupted before any model requests and is not resumed. Each of the four roles has a fixed 600-second and 20-request cap. The integrated control has one 2,400-second and 80-request cap; the totals are equal but their allocation is different. Both conditions use three explicitly selected historical trajectories, including two teacher-guided runs, the same two historical teacher prompt files, no parent library and no GT. This is a small feasibility study, not a statistical efficacy estimate.

To prepare a new attempt and later run it:

```sh
PYTHON=/srv/lab-disks/disk2/users/xymo/miniforge3/envs/scenemosaic/bin/python
SCRIPT=/srv/lab-disks/disk2/users/xymo/scene-rsi/experiments/autonomous_research_20261128/run_modular_resume.py
"$PYTHON" -B "$SCRIPT" prepare --directory /path/to/new/attempt
"$PYTHON" -B "$SCRIPT" run --directory /path/to/new/attempt
```

Existing attempts are not overwritten. Outputs, role inputs, evidence indices, SDK trajectories, model request logs, costs and the candidate (if any) stay in the new attempt directory. A returned candidate is not an independently validated or promoted capability.

`test_modular_resume.py` replaces all model dispatches with explicitly synthetic outputs. It checks role order, budgets, no GT, the comparison index and a real isolated read of the comparison file. The socket and isolation check can require host permission; it makes no network or model request.
