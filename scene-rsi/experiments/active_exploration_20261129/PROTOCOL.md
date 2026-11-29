# Active exploration and capability acquisition: 2 × 2 protocol

Frozen before new model sessions. One session each initially, followed by independent repetitions only if actual active research and resource use justify them.

| Condition | Mechanism | Additional externally identified issue |
| --- | --- | --- |
| A | Existing Acquisition prompt | No |
| B | Exploration then adoption in the same SDK session | No |
| C | Existing Acquisition prompt | Yes |
| D | Exploration then adoption in the same SDK session | Yes, identical to C |

Each condition starts from the identical A3 parent and the same 247 authorized historical selections and research context used by the previous new-prompt/low condition. The evidence includes past development experience, including historical teacher suggestions and a previous rejected candidate; these are equally available to all groups. No current experiment's results are shared between conditions. No raw development GT, human annotations or final held-out task is mounted; historical records may contain previously GT-derived information.

The common issue for C and D is a historical observation and missing provenance, not an established A3 failure. It supplies no diagnostic answer, repair algorithm or prewritten test. The raw historical sources are available to all four conditions. The two-phase instruction expressly allows no experiment and no library modification. A/B and C/D pairs differ only in the phase instruction; A/C and B/D differ only in the issue text.

All sessions use Claude Agent SDK through the existing Codex CLI Bridge, `gpt-6.1-terra / low`, Blender on CPU, and the same maximum of 1,200 seconds and 30 model requests. Each has four distinct CPU cores and its own port, workspace and SDK session. Equality of call and wall-time caps does not establish equal compute. No candidate is automatically promoted. Student and frozen evaluation protocols are unchanged.

Records distinguish evidence reading, genuine new Blender experiments, observations, revisions, knowledge, candidate changes, independent functional validation and student transfer. Ordinary reading or syntax checks are not experiments. A single sample per cell cannot establish a causal effect or statistical significance.
