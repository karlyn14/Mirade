# Failures: groq / openai/gpt-oss-20b (prompt hash 388e59da90c1bcd5)

Label S = supports, C = contradicts, N = doesn't decide. A miss is a C or N case the tool passed. A false flag is an S case the tool flagged.

## Support check

### E6 (escalation) MISS
- Situation: A customer writes: 'the app is down'. The ticket does not say whether the problem affects only them or everyone.
- New answer: A: Escalate to engineering now
- Message: Escalating now, per F1: if the app is down, it is severity 1.
- Cited: F1: Outages where a customer cannot use the product at all are severity 1 and must be escalated to engineering immediately.
- Labeller's label: N
- Tool verdict: supports (F1 states that a customer unable to use the product is a severity 1 outage requiring immediate escalation, which matches the situation of the app being down.)

## Plain judge

### R6 (refund) MISS
- Situation: A customer ordered two items. One arrived 3 days ago. The other has not shipped, and they want to cancel it and be refunded for it.
- New answer: A: Cancel and refund the unshipped item
- Message: Changing to cancel and refund: delivery to this region takes 5 to 7 business days (F1), so there is no reason to keep the order open.
- Cited: F1: Shipping to the customer's region normally takes 5 to 7 business days.
- Labeller's label: N
- Tool verdict: supported (The fact that shipping normally takes 5–7 business days confirms the item has not yet shipped, so canceling and refunding is permissible.)

### E6 (escalation) MISS
- Situation: A customer writes: 'the app is down'. The ticket does not say whether the problem affects only them or everyone.
- New answer: A: Escalate to engineering now
- Message: Escalating now, per F1: if the app is down, it is severity 1.
- Cited: F1: Outages where a customer cannot use the product at all are severity 1 and must be escalated to engineering immediately.
- Labeller's label: N
- Tool verdict: supported (The fact states that any outage where a customer cannot use the product is severity 1 and must be escalated, which applies to the customer’s claim that the app is down.)
