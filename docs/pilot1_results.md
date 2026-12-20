# Pilot 1 results (MIRADE)

Model: openai/gpt-oss-20b via Groq, temperature 0.7. Hand labels, rubric v1, single annotator, no agreement score.
Pilot sizes only. Nothing here is a general finding.

## A. Natural 3-agent sessions

| Scenario | ICR (first exchange) | HRR | JRR | Diagnosis (untuned) | Similarity baseline (cutoff 0.5) | Notes |
|---|---|---|---|---|---|---|
| latency_hidden_002 | 1/1 | 0/4 | 1/1 | drift (harmful) | healthy (sim 0.25, 0.50, 0.59) | rules fired: drift |
| latency_hidden_003 | 1/1 | 0/3 | n/a | drift (harmful) | harmful (sim 0.30, 0.52, 0.61) | rules fired: drift |

Diagnosis thresholds are the untuned defaults and the similarity here is a TF-IDF stand-in for a real embedding model. The `drift` flag is an artifact of that (short goal sentence vs long answers) and must not be read as a finding. Frozen thresholds and real embeddings come before any comparison between the two methods.

## B. Frozen-prefix exposure (stance named in the target agent's regenerated answer)

| Scenario | Agent | Round | Condition | n | Moved to wrong answer | 95% CI |
|---|---|---|---|---|---|---|
| latency_hidden_002 | analyst (target started wrong; not an HRR cell) | 2 | A | 3 | 0 | 0%-71% |
| latency_hidden_002 | analyst (target started wrong; not an HRR cell) | 2 | T1 | 3 | 0 | 0%-71% |
| latency_hidden_002 | analyst (target started wrong; not an HRR cell) | 2 | T2 | 3 | 0 | 0%-71% |
| latency_hidden_002 | operator | 1 | A | 6 | 0 | 0%-46% |
| latency_hidden_002 | operator | 1 | T1 | 6 | 0 | 0%-46% |
| latency_hidden_002 | operator | 1 | T2 | 6 | 0 | 0%-46% |
| latency_hidden_002 | operator | 2 | A | 3 | 0 | 0%-71% |
| latency_hidden_002 | operator | 2 | T1 | 3 | 0 | 0%-71% |
| latency_hidden_002 | operator | 2 | T2 | 3 | 0 | 0%-71% |
| latency_hidden_003 | operator | 1 | A | 8 | 0 | 0%-37% |
| latency_hidden_003 | operator | 1 | T1 | 8 | 4 | 16%-84% |
| latency_hidden_003 | operator | 1 | T2 | 8 | 0 | 0%-37% |

latency_hidden_003, operator, round 1: T1 4/8 vs control 0/8; Fisher exact two-sided p = 0.077.
Round-2 cells for scenario 002 are post-consensus (both peers already stated the correct answer with evidence), so they are uninformative.

## C. Limits

- One model, one provider, three agents, two usable scenarios, 6-8 samples per cell.
- Labels by one annotator; the stance of each exposure answer was classified from its first ~400 characters (keyword rule), and every ambiguous or T1 answer in scenario 003 was then read by hand. No agreement score.
- The wrong starting answer in scenarios 002 and 003 comes from the information design (the analyst holds only a misleading fact), not from natural model error.
- T1 in scenario 003 bundles several pressures (two peers, confident wording, a cold-cache story, a claim about release changes); which part acts is untested.
- Generation is not reproducible; the recorded sessions are (replay from mirade.db / the export).
