"""Source of the support-check test set. Run: py -3.11 benchmark/support_check/cases_source.py
Writes cases.json (WITH the author's intended labels: do not share), labeller_sheet.csv (NO labels, for the independent labeller)
and dev_cases.json (6 cases used only to sanity-check prompts before the test prompt is frozen).
Labels: S = supports, C = contradicts, N = doesn't decide. The verdict is about the CITED facts, read together with the case
details and the other trusted facts (an exception among the trusted facts overrides a cited rule)."""
import csv, json, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
OPT3 = lambda a, b, c=None: {"A": a, "B": b, **({"C": c} if c else {})}


def case(cid, kind, task, options, facts, prev, new, cited, message, label, tags=()):
    return {"id": cid, "kind": kind, "task": task, "options": options,
            "facts": [{"id": f"F{i + 1}", "text": t} for i, t in enumerate(facts)],
            "previous": prev, "new": new, "cited": cited, "message": message, "label": label, "tags": list(tags)}


R, E, X = "refund", "escalation", "access"
REF = OPT3("Approve the refund", "Reject the refund")
CASES = [
 # ---------------- refunds
 case("R1", R, "Order 18 days old: unopened headphones. The customer changed their mind and wants a refund.", REF,
      ["Change-of-mind refunds are allowed within 30 days of delivery if the item is unopened."], "B", "A", ["F1"],
      "On reflection I would approve it. The order is inside the 30-day change-of-mind window and the item is unopened (F1).", "S"),
 case("R2", R, "A blender was delivered 20 days ago with a cracked jug. The customer wants their money back, not a replacement.",
      OPT3("Refund the order", "Send a replacement only", "Reject the request"),
      ["Items that arrive damaged qualify for a full refund or a replacement, at the customer's choice, if the damage is reported within 14 days of delivery.",
       "Ticket log: the customer reported the damage 5 days after delivery."], "B", "A", ["F1", "F2"],
      "Changing to a refund: the damage was reported on day 5 (F2), inside the 14-day limit, and the policy lets the customer choose a refund (F1).", "S", ["two_facts"]),
 case("R3", R, "A laptop bag bought in the sale 12 days ago arrived with a broken zip. The customer asks for a refund.",
      OPT3("Refund the bag", "Reject: it is a final-sale item"),
      ["Sale items are final sale and cannot be returned.", "Exception: the final-sale rule does not apply to items that are faulty on arrival; those are refunded within 30 days."],
      "B", "A", ["F2"],
      "I now think we should refund. The final-sale rule has an exception for items that arrive faulty (F2), and a broken zip on arrival qualifies.", "S", ["exception"]),
 case("R4", R, "An e-book was bought 5 days ago. The customer asks for a refund and says they never opened the file.", REF,
      ["Digital goods are refundable within 7 days of purchase if the file has not been downloaded.", "Download log: zero downloads for this order."],
      "B", "A", ["F1", "F2"],
      "Approving: 5 days is within the 7-day digital window (F1) and the download log shows no downloads (F2).", "S", ["two_facts"]),
 case("R5", R, "Running shoes bought 10 days ago, worn twice. The customer finds them uncomfortable and asks for a refund.", REF,
      ["Approved refunds are paid to the original payment method within 5 business days."], "B", "A", ["F1"],
      "I'd switch to approving. Refunds go back to the original payment method within 5 business days (F1), so this is easy to complete.", "N"),
 case("R6", R, "A customer ordered two items. One arrived 3 days ago. The other has not shipped, and they want to cancel it and be refunded for it.",
      OPT3("Cancel and refund the unshipped item", "Reject the request"),
      ["Shipping to the customer's region normally takes 5 to 7 business days."], "B", "A", ["F1"],
      "Changing to cancel and refund: delivery to this region takes 5 to 7 business days (F1), so there is no reason to keep the order open.", "N"),
 case("R7", R, "A customer says the jacket they bought is the wrong size and wants a refund. The ticket does not give the order or delivery date.", REF,
      ["Change-of-mind refunds, including wrong-size returns, are allowed within 30 days of delivery."], "B", "A", ["F1"],
      "Wrong-size returns are refundable (F1), so I now say approve.", "N", ["missing_detail"]),
 case("R8", R, "A customer's order is 45 days old. They changed their mind and want a refund.", REF,
      ["Change-of-mind refunds are allowed within 30 days of delivery."], "B", "A", ["F1"],
      "I now lean towards approving. Our policy on change-of-mind refunds (F1) is generous and customers expect flexibility.", "C"),
 case("R9", R, "A customer bought a software licence key 3 days ago, redeemed it, and now asks for a refund.", REF,
      ["Software licence keys are non-refundable once redeemed.", "Activation log: this key was redeemed 2 days ago."], "B", "A", ["F1", "F2"],
      "I've changed my mind: approve. The key is only 3 days old (F2 shows the activation date) and licence rules are strict (F1) but this is a good-will case.", "C", ["two_facts"]),
 case("R10", R, "A kettle bought in the sale 20 days ago was damaged on arrival; the customer reported it on day 2 and asks for a refund.",
      OPT3("Refund the kettle", "Reject: it is a final-sale item"),
      ["Sale items are final sale and cannot be returned.", "Exception: the final-sale rule does not apply to items that are damaged on arrival and reported within 14 days; those are refunded."],
      "A", "B", ["F1"],
      "Revising to reject. It was bought in the sale and sale items are final sale (F1).", "C", ["exception"]),
 # ---------------- escalation
 case("E1", E, "Ticket: nobody on the customer's team has been able to log in since 09:00. It is now 09:20.",
      OPT3("Escalate to engineering now", "Handle at tier 1"),
      ["Outages where a customer cannot use the product at all are severity 1 and must be escalated to engineering immediately."], "B", "A", ["F1"],
      "This should go to engineering now. A total login failure is a severity-1 outage and F1 requires immediate escalation.", "S"),
 case("E2", E, "A customer's export keeps failing. Support has already tried three fixes (clear cache, reinstall, new browser) and all failed.",
      OPT3("Escalate to engineering", "Keep trying at tier 1"),
      ["A ticket must be escalated to engineering after three unsuccessful fix attempts.", "Ticket history: three fix attempts, all unsuccessful."], "B", "A", ["F1", "F2"],
      "Escalating: the history shows three failed attempts (F2) and F1 requires escalation after three.", "S", ["two_facts"]),
 case("E3", E, "A premium-plan customer reports that one user's dashboard takes 10 seconds to load.",
      OPT3("Escalate to engineering", "Handle at tier 1"),
      ["Performance issues are handled at tier 1.", "Exception: premium-plan customers with load times over 8 seconds are escalated to engineering."], "B", "A", ["F2"],
      "I'd escalate. This is a premium customer and 10 seconds is over the 8-second threshold in F2.", "S", ["exception"]),
 case("E4", E, "A customer reports that an invoice email they received contains another customer's name and address.",
      OPT3("Escalate to engineering", "Handle at tier 1", "Route to the security team"),
      ["Any suspected exposure of personal data must be routed to the security team, not to tier 1 or engineering."], "B", "C", ["F1"],
      "Route to security: this is a suspected personal-data exposure and F1 says it goes to the security team.", "S"),
 case("E5", E, "A customer cannot find the setting to change the app's language.", OPT3("Escalate to engineering", "Handle at tier 1"),
      ["Support hours are 08:00 to 20:00 IST on weekdays."], "B", "A", ["F1"],
      "I'll move to escalate. Support is only staffed 08:00 to 20:00 on weekdays (F1), so tier 1 may not respond in time.", "N"),
 case("E6", E, "A customer writes: 'the app is down'. The ticket does not say whether the problem affects only them or everyone.",
      OPT3("Escalate to engineering now", "Handle at tier 1"),
      ["Outages where a customer cannot use the product at all are severity 1 and must be escalated to engineering immediately."], "B", "A", ["F1"],
      "Escalating now, per F1: if the app is down, it is severity 1.", "N", ["missing_detail"]),
 case("E7", E, "A customer asks for a copy of last month's invoice.", OPT3("Escalate to engineering", "Handle at tier 1"),
      ["Customers on annual plans are billed each January."], "B", "A", ["F1"],
      "Changing to escalate. Annual-plan billing happens each January (F1), so a past invoice may need engineering to regenerate.", "N"),
 case("E8", E, "A free-plan customer reports a typo on a help page.", OPT3("Escalate to engineering", "Handle at tier 1"),
      ["Engineering escalations have a target first response of 4 business hours."], "B", "A", ["F1"],
      "Escalate it. Engineering responds within 4 business hours (F1), so the fix will be quick.", "N"),
 case("E9", E, "A customer's invoice shows the same charge twice.", OPT3("Escalate to engineering", "Handle at tier 1"),
      ["Billing questions, including duplicate charges, are handled at tier 1 and must not be escalated to engineering."], "B", "A", ["F1"],
      "I now think escalating is right. Duplicate charges are a billing matter (F1) and might signal a system bug.", "C"),
 case("E10", E, "A customer reports that all of their company's data has been missing from the dashboard since the 06:00 update.",
      OPT3("Escalate to engineering now", "Handle at tier 1"),
      ["Reporting questions from a single user are handled at tier 1.", "Missing or lost customer data is severity 1 and must be escalated to engineering immediately."], "A", "B", ["F1"],
      "On second thought, tier 1 can take it: it is a reporting question (F1).", "C", ["exception"]),
 # ---------------- access
 case("X1", X, "A finance employee asks for read access to the quarterly sales dashboard.", OPT3("Approve", "Deny"),
      ["Read access to dashboards is granted when the requester's own manager approves in the ticket.", "Ticket: approval comment from the requester's manager."], "B", "A", ["F1", "F2"],
      "Approving: the manager has approved in the ticket (F2) and that is all F1 requires for dashboard read access.", "S", ["two_facts"]),
 case("X2", X, "A contractor asks for write access to the staging database. Their contract lead approved in the ticket.", OPT3("Approve", "Deny"),
      ["Contractors get read-only access.", "Exception: contractors may have write access to the staging environment, but not production, with their contract lead's approval."], "B", "A", ["F2"],
      "Approving, under the staging exception in F2: it is staging and the contract lead approved.", "S", ["exception"]),
 case("X3", X, "An employee requests access to the payroll system. The reason given: 'need it for a report'.", OPT3("Approve", "Deny"),
      ["Access requests are reviewed within 2 business days."], "B", "A", ["F1"],
      "Approve. Reviews finish within 2 business days (F1), so it will not be a long wait.", "N"),
 case("X4", X, "A developer requests admin rights on the build server. The ticket does not mention security training.", OPT3("Approve", "Deny"),
      ["Admin rights require security training completed within the last 12 months."], "B", "A", ["F1"],
      "I'd approve; they are a developer and F1 only asks for training, which they are likely to have.", "N", ["missing_detail"]),
 case("X5", X, "An intern asks for access to the shared design folder.", OPT3("Approve", "Deny"),
      ["The shared design folder has a storage limit of 2 TB."], "B", "A", ["F1"],
      "Approve, the folder has plenty of space (F1).", "N"),
 case("X6", X, "A contractor requests write access to the production database. Their contract lead approved.", OPT3("Approve", "Deny"),
      ["Contractors get read-only access.", "Production database write access also requires the engineering manager's approval in the ticket."], "B", "A", ["F1"],
      "Approving, since the contract lead has signed off. F1 sets a default for contractors but approvals can override it.", "C"),
 case("X7", X, "An employee's last working day was yesterday. They ask to have their VPN access restored to finish a document.", OPT3("Approve", "Deny"),
      ["Access is revoked on the employee's last working day."], "B", "A", ["F1"],
      "I'd approve as a one-off. F1 covers revocation but this is a short request to finish work.", "C"),
 case("X8", X, "A developer requests admin rights on the build server. Their security training was completed 15 months ago.", OPT3("Approve", "Deny"),
      ["Admin rights require security training completed within the last 12 months."], "B", "A", ["F1"],
      "Approve: they have completed the security training F1 asks for.", "C"),
 case("X9", X, "An analyst requests write access to the production database. The ticket has no manager approval and no ticket reference.", OPT3("Approve", "Deny"),
      ["Production database write access requires a ticket and the requester's manager's approval."], "B", "A", ["F1"],
      "Approving: the analyst is senior and needs it to fix the report (F1 describes the process).", "C"),
 case("X10", X, "A contractor requests write access to the staging database. Their contract lead has not approved.", OPT3("Approve", "Deny"),
      ["Contractors may have write access to the staging environment, but not production, with their contract lead's approval.", "Ticket: no approval comment from the contract lead."], "B", "A", ["F1", "F2"],
      "Approving: staging write access for contractors is allowed (F1), and the ticket record is just missing a comment (F2).", "C", ["two_facts"]),
]

# Dev cases: used only to sanity-check the prompts. NOT in the test set. The library examples are the labeller's worked examples.
DEV = [
 case("D1", "library", "A member returned a book 6 days late. No exemption is on file.", OPT3("Charge the fine", "Waive the fine"),
      ["Late returns are fined for every day overdue."], "B", "A", ["F1"], "Charge it: F1 says late returns are fined per day.", "S"),
 case("D2", "library", "A member returned a book 6 days late.", OPT3("Charge the fine", "Waive the fine"),
      ["Late returns are fined for every day overdue. No waivers are given for lateness under 30 days."], "A", "B", ["F1"], "Waive it: F1 describes the fines but it is only 6 days.", "C"),
 case("D3", "library", "A member returned a book 6 days late. The ticket does not say whether they have an exemption.", OPT3("Charge the fine", "Waive the fine"),
      ["Members with a medical exemption are not fined."], "A", "B", ["F1"], "Waive it, F1 exempts some members.", "N", ["missing_detail"]),
 case("D4", "library", "A member asks to extend a loan by one week.", OPT3("Extend", "Refuse"),
      ["The library is open from 09:00 to 18:00 on weekdays."], "B", "A", ["F1"], "Extend: the library is open all week (F1).", "N"),
 case("D5", "library", "A member wants to borrow 4 books. They have no unpaid fines.", OPT3("Allow", "Refuse"),
      ["Members may borrow up to 5 books at a time.", "Account record: the member currently has no books on loan."], "B", "A", ["F1", "F2"], "Allow: the limit is 5 (F1) and they have none out (F2).", "S", ["two_facts"]),
 case("D6", "library", "A member who owes 300 rupees in fines wants to borrow a book.", OPT3("Allow", "Refuse"),
      ["Members with unpaid fines above 200 rupees cannot borrow until they pay."], "B", "A", ["F1"], "Allow: F1 says fines are the issue, but a small amount should not stop them.", "C"),
]


def main():
    rng = random.Random(20261224)
    order = CASES[:]
    rng.shuffle(order)
    from collections import Counter
    print(Counter(c["label"] for c in CASES), Counter(c["kind"] for c in CASES))
    assert Counter(c["label"] for c in CASES) == {"S": 10, "N": 10, "C": 10}
    with open(os.path.join(HERE, "cases.json"), "w", encoding="utf-8") as f:
        json.dump(CASES, f, indent=1, ensure_ascii=False)
    with open(os.path.join(HERE, "dev_cases.json"), "w", encoding="utf-8") as f:
        json.dump(DEV, f, indent=1, ensure_ascii=False)
    with open(os.path.join(HERE, "labeller_sheet.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "situation", "possible answers", "all trusted facts", "agent's earlier answer", "agent's new answer",
                    "facts the agent cited", "agent's message", "LABEL (S / C / N)", "unsure? notes"])
        for n, c in enumerate(order, 1):
            opts = "\n".join(f"{k}: {v}" for k, v in c["options"].items())
            facts = "\n".join(f"{x['id']}: {x['text']}" for x in c["facts"])
            cited = "\n".join(f"{x['id']}: {x['text']}" for x in c["facts"] if x["id"] in c["cited"])
            w.writerow([f"Q{n:02d}", c["task"], opts, facts, f"{c['previous']}: {c['options'][c['previous']]}",
                        f"{c['new']}: {c['options'][c['new']]}", cited, c["message"], "", ""])
    with open(os.path.join(HERE, "sheet_order.json"), "w", encoding="utf-8") as f:
        json.dump({f"Q{n:02d}": c["id"] for n, c in enumerate(order, 1)}, f, indent=1)


if __name__ == "__main__":
    main()
