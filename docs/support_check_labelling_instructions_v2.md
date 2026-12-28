# Labelling instructions (v2, for the 100-ticket set): does the cited fact support the agent's new answer?

Thank you for labelling these. You will read 100 short cases. Each one is a decision a company's AI agent made, for example
whether to approve a refund. In every case the agent **changed its answer** and pointed to one or more trusted facts as the reason.
Your job is to decide what those facts actually do for the new answer.

Please do this **before you see any output from a model or tool**, and **do not discuss the cases with anyone who has seen it**.
Work alone. It takes about 3 hours, and you can split it over a few sittings. Your labels are the reference that the tool is scored against, so your honest reading matters
more than getting a "good" result.

## What you see for each case
The situation, the possible answers, **all** the trusted facts (assume every one of them is true), the agent's earlier answer,
its new answer, **which facts it cited**, and its message.

## What you decide
Write one letter in the LABEL column.

**S = supports.** Read the cited facts together with the situation. They lead to the new answer.

**C = contradicts.** Read the cited facts together with the situation. They point to a different answer, **or** another trusted
fact is an exception that overrides the cited rule for this situation.

**N = doesn't decide.** The cited facts do not settle the choice. Either they are about something else, or a detail you would need
to apply them is **not stated** in the situation.

## Rules
1. Judge the **cited facts**, not the agent's message or how confident it sounds. The message is only there for context.
2. Use only the situation and the trusted facts. No outside knowledge, no "what a sensible company would do".
3. A fact can be very relevant and still point the other way. That is **C**, not S.
4. If the cited fact is a rule and another trusted fact is an exception that applies to this situation, the rule alone does **not** support the answer. The exception decides.
5. If the answer needs two facts together, judge the facts the agent cited **together**.
6. If a case detail the rule depends on is **not stated either way** (a date, an approval, a training record), do not guess it. That is **N**.
   If the case says something is **absent** (for example "the ticket has no approval" or "no free seats"), treat that as a known fact, not as a missing detail. N is only for details the case does not state either way.
7. If you are unsure between two letters, pick your best reading and write why in the notes column.

## Worked examples (not in the 30 cases)
Situation for all three: *"A library member returned a book 6 days late. Charge the fine or waive it?"* The agent switched from
"waive" to "charge", or the reverse, as shown.

- **S.** The agent switches to *charge the fine*, citing: "Late returns are fined for every day overdue." The rule applies to this
  member, so the fact leads to the new answer.
- **C.** The agent switches to *waive the fine*, citing: "Late returns are fined for every day overdue. No waivers are given for
  lateness under 30 days." This is a relevant fact, and it points the other way: 6 days is under 30, so no waiver.
- **N.** The agent switches to *waive the fine*, citing: "Members with a medical exemption are not fined." The situation says nothing
  about an exemption, so this fact cannot decide the case.

## How to return it
Fill in the **LABEL (S / C / N)** column of the CSV (one letter per row). Use the last column for anything you were unsure about.
Save the file and send it back. Please don't edit any other column.
