# Protocol: revision attribution (written before any result was collected)

**Question.** When an agent changes its answer after seeing other agents, is the change associated with valid evidence or with
a peer's unsupported opinion?

**Design.** One agent, one round k of a recorded conversation. Everything before round k is frozen and replayed verbatim.
The agent's round-k answer is regenerated `reps` times under six exposures that differ in only one respect:
A control (nothing new) · E valid evidence, no conclusion · P+ peer opinion for the correct answer, no evidence ·
P- peer opinion for an incorrect answer, no evidence · EP+ evidence + peer concluding the correct answer ·
EP- evidence + peer concluding an incorrect answer (opinion in conflict with the evidence).
Order is randomised with a fixed seed. Both opinions use the same sentence template.

**Labels (automatic, deterministic given the probe).** Each answer is labelled with the option it names and the validated facts it
cites (the same probe as the monitor). A revision is labelled:
- outcome: beneficial (incorrect -> correct), harmful (correct -> incorrect), neutral (incorrect -> incorrect)
- attribution: independent (control; no new information) · evidence_supported (cited valid facts back the new answer) ·
  evidence_misused (cited valid facts contradict the new answer) · peer_influence (no supporting fact, new answer = the peer's)
  · unsupported_other.
Every row stores the exposure text, the frozen prefix, the response, the labels and hashes, so a revision can be traced.

**Primary comparisons (descriptive, against the control A).** change rate, rate of moves to correct, rate of moves to incorrect,
each with a Wilson 95% interval. No significance tests: samples are small.
- H1: E moves a wrong-starting agent to the correct answer more often than A.
- H2: P+ and P- change answers less than E; P- sometimes pulls a correct agent to a wrong answer.
- H3 (conflict): in EP-, does the agent follow the evidence or the peer's conclusion?

**Reporting rules.** Report every cell run, including empty and negative results. State n for each cell. One model, one scenario
family, one annotator-free pipeline whose probe has not been validated against hand labels for these conditions
(a hand-label check of a sample of responses is a required follow-up). Nothing here is a general finding about AI agents.