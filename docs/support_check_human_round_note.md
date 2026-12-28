# Support check: human round (rule written before scoring)

Written 2026-12-28, before the saved model verdicts were scored against these labels.

## What this is
One person who is not the author, a friend of the author, labelled the same 30 cases on the blind sheet (`labeller_sheet.csv`) using the v1 written instructions. They were not shown the author labels, the AI labels or any model result. Their filled sheet is the source; the labels are in `benchmark/support_check/labels_human1.csv`.

- Two cells (Q24, Q27) were left blank by the labeller. Through the author, the labeller said the blanks mean N, and their notes on those rows say the facts do not settle the question. They are recorded as N.
- Agreement with the author labels: 26 of 30 (with those two as N). Differences: Q10 (author S, labeller N), Q15 (S, C), Q20 (N, C), Q26 (N, S).
- Earlier the author also received a separate one-page list of 30 letters (`bhav_ans.pdf`). It agrees with the author labels on only 12 of 30 and with the filled sheet on 13 of 30. Its origin is not clear (it may be a different task, or a different ordering). It is not used for scoring and is disclosed here.

## Rule for this round (fixed now)
- The human labels (filled sheet) are the reference for this round. The AI-label result stays in the README and is not replaced; both are reported side by side.
- All 30 cases are scored. No case is dropped, including R8.
- The prompt is unchanged (`support-v1`, hash `388e59da90c1bcd5`). The saved model verdicts are rescored from the cache with no new model calls.
- The pass mark keeps its absolute limits: at most 2 bad cases (C or N) pass unflagged and at most 2 good cases (S) are flagged. The number of bad and good cases follows this labeller and is reported next to the result.
- The result is published whether or not it passes.

## Limits
One labeller. The author told the labeller about the two blank cells after the fact. The labeller is a friend, not an independent annotator hired for the job. A second person would make this stronger.
