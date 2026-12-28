# 100-ticket test: protocol (written before any model run on these tickets)

Written 2026-12-28. Nothing below was run on the 100 tickets when this was written.

## The set
- 100 synthetic tickets in 20 scenarios with 5 variations each, across refunds (35), escalation (35) and access (30). They were written by another AI assistant that was playing the role of a buyer in a role-play, not by a person and not by the author. The key (40 supports, 30 contradicts, 30 doesn't decide) was written by the same assistant. **The key is not human labelling.**
- The tickets are simpler than real ones (one rule, one clean message, no exceptions or two-fact cases) and are not 100 independent cases (5 variations of each scenario). Intervals below are computed as if they were independent and are therefore too narrow; this is stated wherever they are reported.
- The key stays outside the repository until both labellers have returned their sheets. The labellers never see it.

## What is frozen
- The support-check prompt `support-v1` and the plain judge `judge-v1`. Prompt hash must print `388e59da90c1bcd5` at the start of the run. No prompt change is allowed after any result is seen. If a change were ever made, it would get a new version number and a new set of tickets.
- Model: Groq `openai/gpt-oss-20b`. Verdicts are saved by `run_support_check.py --predict-only`, which does not read any label. The run needs two days (200 calls, 100 per day) and resumes from the cache.

## Labelling
- Two people label all 100 independently from the blank sheet and the v2 instructions (`support_check_labelling_instructions_v2.md`, which adds: if the case says something is absent, that is a known fact; N is only for details the case does not state either way).
- They do not see the key, any model output, or each other's labels. Two different people from the 30-case round are preferred; if the same friend is used, that is stated.
- Agreement between the two (percent and Cohen's kappa) is reported.

## Scoring rule (computed by `scripts/score_tickets.py`)
- Primary set: the cases where both labellers agree. Unsupported = C or N. Good = S.
- The check passes only if all three hold: (1) at least 30 unsupported cases in the primary set; (2) the support check catches more unsupported changes than the plain judge; (3) the support check flags at most 10% of the good cases.
- If (1) fails, the result is reported as a lead only. If (2) or (3) fails, it is reported as a fail. An unreadable verdict counts against the tool.
- Also reported: each labeller scored alone; the cases where the check and the judge disagree; every miss and false alarm with its message and verdict; which scenario families the misses come from.
- The result is published whether or not it passes.

## Not part of this test
No tuning on these tickets. No mixing with the 30-case results. The local 3B model is not run here.
