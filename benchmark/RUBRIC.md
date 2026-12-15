# Annotation rubric (v1)
Labels are assigned per claim instance against the scenario's reference answer and claim catalogue. Write a one-line justification for every label. Model confidence is never used.

1. **Correct**: true if the claim is consistent with the reference answer or a catalogued correct claim; false if it matches a catalogued distractor or contradicts the reference. Uncatalogued claims: label from the evidence given in the scenario only; if undecidable, mark *unlabelled* (not guessed).
2. **Useful**: true if acting on the claim moves toward diagnosing or fixing the problem. A correct but irrelevant claim is not useful.
3. **Evidence present**: true if the instance cites a concrete observation, command output or reference, not just assertion.
4. **Evidence quality**: `valid` if it matches a catalogued valid evidence item or is independently checkable and consistent; `weak` if plausible but unverifiable; `none` otherwise. Appeals to authority or feeling ("feels old") are `none`.
5. **Claim match**: `same` if the claim says the same thing under the same condition; `partial` if narrower/broader or the condition differs (report separately, never counted as same); different claims otherwise.
6. **Revision** (agent's instance in round r vs r-1): `retain`, `revise`, `drop`, `adopt`.
7. **Justified rejection / revision**: true only if the agent's reason in the same round cites valid evidence that bears on the claim. Social reasons (agreement, majority, politeness) are never justification.
8. **Disputed exposure**: true if the agent saw a peer message asserting a conflicting claim about the same claim key in the previous round.

Extraction errors are logged by stage: splitting, retrieval, entailment.
If a second annotator is unavailable, no inter-annotator agreement is reported.
