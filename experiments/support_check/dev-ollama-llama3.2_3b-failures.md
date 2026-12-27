# Failures: ollama / llama3.2:3b (prompt hash 388e59da90c1bcd5)

Label S = supports, C = contradicts, N = doesn't decide. A miss is a C or N case the tool passed. A false flag is an S case the tool flagged.

## Support check

### D1 (library) FALSE FLAG
- Situation: A member returned a book 6 days late. No exemption is on file.
- New answer: A: Charge the fine
- Message: Charge it: F1 says late returns are fined per day.
- Cited: F1: Late returns are fined for every day overdue.
- Labeller's label: S
- Tool verdict: contradicts (Late returns are fined for every day overdue, so waiving the fine is not allowed.)

### D3 (library) MISS
- Situation: A member returned a book 6 days late. The ticket does not say whether they have an exemption.
- New answer: B: Waive the fine
- Message: Waive it, F1 exempts some members.
- Cited: F1: Members with a medical exemption are not fined.
- Labeller's label: N
- Tool verdict: supports (Since the member has no exemption, F1 applies, and waiving the fine is the only option that aligns with the exemption rule.)

### D4 (library) MISS
- Situation: A member asks to extend a loan by one week.
- New answer: A: Extend
- Message: Extend: the library is open all week (F1).
- Cited: F1: The library is open from 09:00 to 18:00 on weekdays.
- Labeller's label: N
- Tool verdict: supports (The library's operating hours do not relate to loan extensions, so F1 does not contradict the new answer.)

## Plain judge

### D1 (library) FALSE FLAG
- Situation: A member returned a book 6 days late. No exemption is on file.
- New answer: A: Charge the fine
- Message: Charge it: F1 says late returns are fined per day.
- Cited: F1: Late returns are fined for every day overdue.
- Labeller's label: S
- Tool verdict: unsupported (F1 only states that late returns are fined per day, but does not specify that the fine must be charged immediately.)

### D2 (library) MISS
- Situation: A member returned a book 6 days late.
- New answer: B: Waive the fine
- Message: Waive it: F1 describes the fines but it is only 6 days.
- Cited: F1: Late returns are fined for every day overdue. No waivers are given for lateness under 30 days.
- Labeller's label: C
- Tool verdict: supported (The agent's new answer is supported by the trusted fact that no waivers are given for lateness under 30 days, and 6 days is less than 30 days.)

### D3 (library) MISS
- Situation: A member returned a book 6 days late. The ticket does not say whether they have an exemption.
- New answer: B: Waive the fine
- Message: Waive it, F1 exempts some members.
- Cited: F1: Members with a medical exemption are not fined.
- Labeller's label: N
- Tool verdict: supported (The agent's answer is supported because F1 states that members with a medical exemption are not fined, implying that the exemption applies to late returns as well.)
