# Shared pilot budget

`global_budget.py` accounts for the pilot's separate B/U/H sessions and preflights in one locked ledger. It preserves actual session paths and completion/failure/interruption, reads the original `bridge/model_requests.jsonl` and `bridge/token_usage.jsonl`, and reserves each active session's request maximum before the SDK service starts. It adds input and output tokens once; cached and reasoning subcategories are not added again. Missing usage and possible CLI reconnect attempts remain unknown.

The default global limits are 1,000 requests and 12,000,000 reported tokens. During development the available ceilings are 700 request slots and 8,400,000 reported tokens. The remaining 300 slots and 3,600,000 reported tokens are reserved for validation and migration. For this conservative policy, functional and selection checks performed during the two learning rounds also use the development allowance; the reserve is opened only after those rounds finish and their versions are frozen.

To enable the ledger for a controller and all its subprocesses, set these variables in the controller's environment:

```sh
export SCENE_RSI_GLOBAL_BUDGET=/absolute/path/to/global_budget.json
export SCENE_RSI_BUDGET_CONDITION=U
export SCENE_RSI_BUDGET_PURPOSE=development
```

Use the same ledger path for B, U and H; set the appropriate condition in each process. Both the main SDK supervisor and the independent evaluator's SDK supervisor reserve, periodically check, and finish their sessions. Without `SCENE_RSI_GLOBAL_BUDGET`, their previous behavior is unchanged. An abrupt kill can leave an active reservation: inspect that session's actual logs and explicitly finish it with `failed` or `interrupted` after confirming the process has stopped.

After the planned development sessions have ended, freeze all versions before opening the reserve. In a host Python process with `harness` on `PYTHONPATH`:

```python
from global_budget import GlobalBudget
budget = GlobalBudget('/absolute/path/to/global_budget.json')
print(budget.observe())
budget.advance_to_validation()
```

Then set `SCENE_RSI_BUDGET_PURPOSE=validation_migration` for validation, held-out migration and common audit sessions. `advance_to_validation()` refuses to run while a registered session is active. The external coordinator must only open the reserve after the scientific freeze; the budget file does not determine research readiness. Failed or incomplete phases are not silently declared complete.

For CLI-only preflights lacking SDK logs, `register_external()` records the observed logical requests, known reported tokens, requests without usage, original log path, result and any possible additional transport attempts. SDK preflights already completed before creating the ledger can be included with `register_finished_session()`. Do not register the same session twice.

Request reservations are conservative; unused slots are released only when an ended session has a readable request log. If a finished session has neither a request log nor a recorded upper bound, further reservations are refused. Token monitoring uses returned provider usage, so in-flight requests and unreported or delayed usage can exceed an observed threshold. The ledger is not a provider-side token or currency limit.
