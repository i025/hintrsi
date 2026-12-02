# V023: unanswered human-review continuation

This runtime utility resumes only a stopped, failed review with a recorded provider usage-limit error, at least one actual request, no response, and no tool inspection. It does not restart Student, technical reproduction, or RGB evaluation.

`resume_failed_human_review.py plan` is read-only. `run` uses the existing `Controller.human_review` and evaluator subprocess, in a new `evaluation-human-continued-01` directory. All original failure files stay intact. The full prior evaluator duration is rounded up and deducted, along with all prior requests. Astra N03 retains 450 seconds / 7 calls; Sol F03 retains 444 seconds / 7 calls. Model, effort, frozen J, tools and resource settings come from the original human-review input.

Metadata and existing observations are copied, with explicit source paths. No original request logs are copied. The current evaluation points to the continuation; `prior_evaluation_directories` keeps the failure. `collect_results.py` resolves the reused RGB session to its actual original directory, so the global session set does not double-count it. Each human-review attempt has its own session and summary link; prior unknown token usage stays unknown.

The original completed-review collector cannot recover these attempts because neither delivered a model response or feedback. Its validation logic is unchanged. This utility does not recover or manufacture feedback.

Run commands (only after each arm has no other controller writing its study):

```bash
python resume_failed_human_review.py run --arm astra --label N03
python resume_failed_human_review.py run --arm sol --label F03
```

The parent controller owns the authorized continuation window and scheduling. This version does not change `run_comparison.py` or `deadline.json`, and does not execute models during verification. Review the 11 passing offline checks in `verification.json` and full source in `after/`.
