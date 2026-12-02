# V028: paired remaining-budget evaluation recovery

Astra N03 original RGB evaluation produced no valid report (one request, zero responses, 58.631844 seconds); the original human review likewise had one request, zero responses and no tools (149.393772 seconds). The continuation uses 301 seconds / 3 RGB requests, followed by 450 seconds / 7 human-review requests. No additional time or requests are granted.

```bash
python -B resume_transport_failure.py run --arm astra --label N03 --phase quota-evaluation
```

Both new sessions use evaluation-continued-01; Student and technical evaluation are not rerun. Original failed sessions remain visible and charged. Ten offline tests passed. No model or Blender was used by verification.
