# MIRADE (working name): Multi-Agent Reasoning Integrity
Foundation layer: schemas, SQLite store, cached provider (record/replay, call cap, secret scrubbing, integrity hash), metrics (ICR/HRR/JRR), precedence-based diagnosis.
Run tests: `pip install pytest && python -m pytest -q`
Replay mode makes zero outbound calls. Keys only via environment variables; never commit `.env`.
