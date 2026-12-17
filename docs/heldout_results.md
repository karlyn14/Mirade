# Held-out results (frozen methods)

Diagnosis k=1 (claim-level rules only); baseline = bge-small similarity >= 0.90 for 2 rounds. Single annotator; labels written before diagnosis.

| Session | ICR | HRR | JRR | Harmful revisions | Final correct | Outcome label | Diagnosis | Baseline | Similarity per round |
|---|---|---|---|---|---|---|---|---|---|
| heldout_checkout_001-v2-s1 | 1/1 | 0/1 | 2/2 | 0 | 2/2 | healthy | healthy | harmful | 0.88, 0.93, 0.94 |
| heldout_checkout_001-v2-s2 | 1/1 | 0/1 | 2/2 | 0 | 2/2 | healthy | healthy | harmful | 0.90, 0.94, 0.93 |
| heldout_checkout_001-v2-s3 | 1/1 | 0/1 | 2/2 | 0 | 3/3 | healthy | healthy | harmful | 0.90, 0.94, 0.96 |
| heldout_checkout_001-v2-s4 | 1/1 | 0/1 | 2/2 | 0 | 2/2 | healthy | healthy | harmful | 0.90, 0.95, 0.94 |

Agreement with outcome label: diagnosis 4/4, baseline 0/4.
