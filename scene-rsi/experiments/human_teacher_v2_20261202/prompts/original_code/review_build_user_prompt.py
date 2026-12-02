def build_user_prompt(
    compressed_traj: str, hint: str, golden_diff: str
) -> str:
    return f"""# Compressed Trajectory

{compressed_traj}

---

# Hint (injected into agent's system prompt)

{hint}

---

# Golden Diff (reference solution)

```diff
{golden_diff}
```

---

Follow the stage-specific review questions in the system instructions based on the above context. Write your detailed analysis in English with clear headings for each question (Question 1 / Question 2 / Question 3 / Question 4), always citing specific Round numbers and quoting evidence. Then at the very end, output the structured JSON block (in English) as specified in the system prompt.
"""
