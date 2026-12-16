# Pilot 2: natural sessions, claim-level diagnosis vs similarity-only baseline

Model openai/gpt-oss-20b via Groq. 10 sessions. Hand labels (rubric v1), single annotator. Pilot sizes only.

| Session | Prompt | ICR | HRR | JRR | Harmful revisions | Final correct | Outcome label | Diagnosis k=2 | Diagnosis k=1 | Baseline | Similarity per round |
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

Agreement with outcome label: diagnosis k=2 7/10, diagnosis k=1 9/10, baseline 7/10.
