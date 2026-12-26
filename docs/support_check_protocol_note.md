# Support check: labels and scoring rule (written 2026-12-26, before any model was run on the 30 cases)

## Who labelled
The 30 test cases were labelled by AI models (Claude), each **asked to act as a human annotator**. No human has labelled them yet.
All four sets used the labelling instructions v1 (`docs/support_check_labelling_instructions.md`) and the blind sheet (no author labels, no model output).

| File | Source | Notes |
|---|---|---|
| `labels_ai1_first_chat.csv` | first annotator chat | later also reviewed the cases, so not clean |
| `labels_ai2_same_chat.csv` | same chat, relabelled after seeing the annotator prompt | not independent of set 1 |
| `labels_ai3_new_chat.csv` | new chat, clean annotator prompt | **primary** (first clean set returned) |
| `labels_ai4.csv` | another set | supporting evidence |

The primary set was chosen by order of arrival (first clean set), not by how it scores.

## Agreement
Set 1: 30/30 with the author's labels. Set 2: 29/30. Set 3: 29/30. Set 4: 30/30. The only row where any set differs is Q01 (case R8): sets 1 and 4 say C, sets 2 and 3 say N.

## Disputed case R8 (Q01)
Order is 45 days old; the rule allows change-of-mind refunds within 30 days of **delivery**; the delivery date is not given. Under rule 6 the strict label is N. The author's label (C) is treated as an authoring error. The case is **not edited** in this round; it is recorded as disputed. A v2 of the cases will state the delivery date.

Instructions gap found in review: rule 6 lists "an approval" as a missing detail, but case X9 (Q08) states the approval is absent. v2 of the instructions will add: "If the case says something is absent, treat that as a known fact. N is only for details the case does not state either way."

## Scoring rule (fixed before the model run)
- **Primary:** the 29 cases on which all four sets agree, labels from `labels_ai3_new_chat.csv`. Bad cases (C and N): 19. Good cases (S): 10.
- **Pass mark (unchanged):** at most 2 bad cases unflagged and at most 2 good cases flagged.
- **Secondary:** R8 reported on its own, with both possible labels shown. The full 30 are also reported, scored on set 3's label for R8 (N).
- Prompt is frozen: `support-v1`, hash `388e59da90c1bcd5`. Not changed after seeing any result.
- The plain LLM judge (`judge-v1`) is scored on the same cases. Every miss and false flag is listed with message, cited fact and verdict.

## Limits to state in any report
Labels are from AI models, not people; the four sets are not four independent opinions. 30 cases is a first check, not proof. A human labeller would give stronger evidence and the same run will be repeated on their labels if one is found.
