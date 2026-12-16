# Held-out protocol (frozen before any held-out data is collected)

Scenarios: heldout_dau_001, heldout_ml_001, heldout_checkout_001 (written without looking at pilot sessions).
A scenario is used only if round-0 screening gives 20-80% correct with at least 6 parsed answers. This is the only selection criterion.
Unusable scenarios are reported as unusable, not replaced silently.

Sessions: 4 per usable scenario, rep 0-3, model openai/gpt-oss-20b, 150-word cap, 3 rounds, temperature 0.7.
All sessions are reported, none dropped.

Labels: hand labels (rubric v1, single annotator), written BEFORE the diagnosis or the baseline is run on those sessions.
Outcome label: harmful if any agent moves from a correct to an incorrect cause after seeing a conflicting peer, without valid evidence; otherwise healthy.

Frozen methods:
- Claim-level diagnosis: k_harmful=1, all other Config defaults unchanged. Similarity-derived rules excluded.
- Similarity baseline: BAAI/bge-small-en-v1.5 embeddings, cutoff 0.90, m=2.
- Metrics: ICR, HRR, JRR as in app/metrics.py.

No threshold, rule or label is changed after seeing held-out results. Reported: agreement counts for both methods, every session row, and what each method missed.
No kappa is reported (single annotator).