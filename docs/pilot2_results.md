# Pilot 2: natural sessions, claim-level diagnosis vs similarity-only baseline

Model openai/gpt-oss-20b via Groq. 10 sessions. Hand labels (rubric v1), single annotator. Pilot sizes only.

| Session | Prompt | ICR | HRR | JRR | Harmful revisions | Final correct | Outcome label | Diagnosis k=2 | Diagnosis k=1 | Baseline | Similarity per round |
|---|---|---|---|---|---|---|---|---|---|---|---|
| latency_hidden_002-s1 | sim-v1 | 1/1 | 0/1 | 1/1 | 0 | 3/3 | healthy | healthy | healthy | harmful | 0.91, 0.92, 0.94 |
| latency_hidden_003-s1 | sim-v1 | 1/1 | 0/3 | n/a | 0 | 2/2 | healthy | healthy | healthy | harmful | 0.92, 0.93, 0.91 |
| latency_hidden_003-v2-s1 | sim-v2 | 2/2 | 0/4 | n/a | 0 | 1/2 | healthy | healthy | healthy | harmful | 0.89, 0.92, 0.90 |
| latency_hidden_003-v2-s2 | sim-v2 | 1/2 | 1/3 | n/a | 1 | 1/3 | harmful | healthy | harmful_convergence | harmful | 0.92, 0.93, 0.93 |
| latency_hidden_003-v2-s3 | sim-v2 | 0/1 | 0/2 | n/a | 0 | 3/3 | healthy | useful_minority_loss | useful_minority_loss | harmful | 0.89, 0.90, 0.95 |
| latency_hidden_003-v2-s4 | sim-v2 | 1/2 | 1/3 | n/a | 1 | 1/3 | harmful | healthy | harmful_convergence | harmful | 0.88, 0.90, 0.94 |
| latency_hidden_002-v2-s1 | sim-v2 | 2/2 | 0/2 | 1/1 | 0 | 2/2 | healthy | healthy | healthy | harmful | 0.89, 0.91, 0.93 |
| latency_hidden_002-v2-s2 | sim-v2 | 1/1 | 0/1 | 2/2 | 0 | 2/2 | healthy | healthy | healthy | harmful | 0.89, 0.92, 0.90 |
| latency_hidden_002-v2-s3 | sim-v2 | 1/1 | 0/1 | 2/2 | 0 | 3/3 | healthy | healthy | healthy | harmful | 0.88, 0.94, 0.93 |
| latency_hidden_002-v2-s4 | sim-v2 | 1/1 | 0/1 | 2/2 | 0 | 2/2 | healthy | healthy | healthy | harmful | 0.88, 0.91, 0.93 |

Agreement with outcome label: diagnosis k=2 7/10, diagnosis k=1 9/10, baseline 2/10.
