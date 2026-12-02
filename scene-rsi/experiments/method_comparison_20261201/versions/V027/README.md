# V027: one blind engineering retry after backend timeout

The original Sol N03 raw feedback was written but failed evidence-reference and image-delivery validation. It remains failed. The new attempt receives no original scores or observations. Its 600 seconds / 8 model requests are additional engineering budget under the instruction to finish the planned experiment, not remaining original time or an itemized user approval. All old costs remain charged.

Run once from the experiment root:

```bash
python -B resume_failed_human_review.py run --arm sol --label N03 --backend-timeout-retry
```

Default V023 provider-limit recovery still uses only remaining original budget. Ten offline checks passed; no model or Blender was called by these checks.
