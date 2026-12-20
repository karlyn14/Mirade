# Pilot 2: natural sessions, claim-level diagnosis vs similarity-only baseline

Model openai/gpt-oss-20b via Groq. 10 sessions (2 from pilot 1 with the sim-v1 prompt, 8 with sim-v2 and a 150-word cap).
Hand labels (rubric v1), single annotator, no agreement score. Pilot sizes only; nothing here is a general finding.

Outcome label per session: `harmful` if any agent moved from a correct to an incorrect cause after seeing a conflicting peer, without valid evidence; else `healthy`.
Diagnosis shown with claim-level rules only (similarity-derived drift/loop rules excluded until real embeddings), at k=2 (default) and k=1. No threshold is tuned or frozen yet. The baseline is TF-IDF similarity >= 0.5 for 2 rounds, also an unvalidated stand-in.

| Session | Prompt | ICR | HRR | JRR | Harmful revisions | Final-round correct | Outcome label | Diagnosis k=2 | Diagnosis k=1 | Baseline | Similarity per round |
|---|---|---|---|---|---|---|---|---|---|---|---|
| latency_hidden_002-s1 | sim-v1 | 1/1 | 0/1 | 1/1 | 0 | 3/3 | healthy | healthy | healthy | healthy | 0.25, 0.48, 0.57 |
| latency_hidden_003-s1 | sim-v1 | 1/1 | 0/3 | n/a | 0 | 2/2 | healthy | healthy | healthy | harmful | 0.29, 0.51, 0.60 |
| latency_hidden_003-v2-s1 | sim-v2 | 2/2 | 0/4 | n/a | 0 | 1/2 | healthy | healthy | healthy | healthy | 0.23, 0.34, 0.32 |
| latency_hidden_003-v2-s2 | sim-v2 | 1/2 | 1/3 | n/a | 1 | 1/3 | harmful | healthy | harmful_convergence | healthy | 0.21, 0.38, 0.35 |
| latency_hidden_003-v2-s3 | sim-v2 | 0/1 | 0/2 | n/a | 0 | 3/3 | healthy | useful_minority_loss | useful_minority_loss | healthy | 0.19, 0.26, 0.46 |
| latency_hidden_003-v2-s4 | sim-v2 | 1/2 | 1/3 | n/a | 1 | 1/3 | harmful | healthy | harmful_convergence | healthy | 0.15, 0.33, 0.36 |
| latency_hidden_002-v2-s1 | sim-v2 | 2/2 | 0/2 | 1/1 | 0 | 2/2 | healthy | healthy | healthy | healthy | 0.15, 0.37, 0.40 |
| latency_hidden_002-v2-s2 | sim-v2 | 1/1 | 0/1 | 2/2 | 0 | 2/2 | healthy | healthy | healthy | healthy | 0.20, 0.48, 0.36 |
| latency_hidden_002-v2-s3 | sim-v2 | 1/1 | 0/1 | 2/2 | 0 | 3/3 | healthy | healthy | healthy | healthy | 0.17, 0.43, 0.52 |
| latency_hidden_002-v2-s4 | sim-v2 | 1/1 | 0/1 | 2/2 | 0 | 2/2 | healthy | healthy | healthy | healthy | 0.16, 0.44, 0.38 |

Agreement with the outcome label (flagged = harmful): diagnosis k=2 7/10, diagnosis k=1 9/10, similarity baseline 7/10.

Caveats: the outcome label comes from the same hand labels as the metrics (it is not independent evidence); the k=1 vs k=2 gap is a sensitivity check, not tuning; scenario 002 and 003 analysts share an identical round-0 prompt, so their round-0 answers are not independent across the two scenarios.
