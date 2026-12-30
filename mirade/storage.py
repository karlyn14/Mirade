"""SQLite store: provider cache (with integrity hash), claim instances, events."""
from __future__ import annotations
import hashlib, json, sqlite3, time
from typing import Iterable, Optional
from .schemas import ClaimInstance, ClaimEvent, to_dict


class TamperError(Exception):
    pass


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


SCHEMA = """
CREATE TABLE IF NOT EXISTS cache(
  key TEXT PRIMARY KEY, request_json TEXT NOT NULL, response_json TEXT NOT NULL,
  sha256 TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS claims(session_id TEXT, agent TEXT, round INTEGER, claim_key TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS sessions(session_id TEXT PRIMARY KEY, scenario_id TEXT, goal TEXT, transcript TEXT);
CREATE TABLE IF NOT EXISTS events(session_id TEXT, agent TEXT, round INTEGER, claim_key TEXT, data TEXT);
"""


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(SCHEMA)

    # cache
    def cache_put(self, key: str, request: dict, response: dict) -> None:
        body = canonical(response)
        self.db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?,?,?)",
                        (key, canonical(request), body, sha256(body), time.time()))
        self.db.commit()

    def cache_get(self, key: str) -> Optional[dict]:
        row = self.db.execute("SELECT response_json, sha256 FROM cache WHERE key=?", (key,)).fetchone()
        if row is None:
            return None
        body, digest = row
        if sha256(body) != digest:
            raise TamperError(f"cache entry {key[:12]} failed integrity check")
        return json.loads(body)

    # claims / events
    def add_claims(self, items: Iterable[ClaimInstance]) -> None:
        self.db.executemany("INSERT INTO claims VALUES(?,?,?,?,?)",
            [(c.session_id, c.agent, c.round, c.claim_key, canonical(to_dict(c))) for c in items])
        self.db.commit()

    def add_events(self, items: Iterable[ClaimEvent]) -> None:
        self.db.executemany("INSERT INTO events VALUES(?,?,?,?,?)",
            [(e.session_id, e.agent, e.round, e.claim_key, canonical(to_dict(e))) for e in items])
        self.db.commit()

    def claims(self, session_id: str) -> list[ClaimInstance]:
        rows = self.db.execute("SELECT data FROM claims WHERE session_id=? ORDER BY round", (session_id,))
        return [ClaimInstance(**json.loads(r[0])) for r in rows]

    def events(self, session_id: str) -> list[ClaimEvent]:
        rows = self.db.execute("SELECT data FROM events WHERE session_id=? ORDER BY round", (session_id,))
        return [ClaimEvent(**json.loads(r[0])) for r in rows]

    # sessions
    def add_session(self, session_id: str, scenario_id: str, goal: str, transcript: list) -> None:
        self.db.execute("INSERT OR REPLACE INTO sessions VALUES(?,?,?,?)", (session_id, scenario_id, goal,
                        canonical([{"round": m.round, "agent": m.agent, "text": m.text} for m in transcript])))
        self.db.commit()

    def sessions(self) -> list:
        return [dict(session_id=r[0], scenario_id=r[1]) for r in
                self.db.execute("SELECT session_id, scenario_id FROM sessions ORDER BY session_id")]

    def session(self, session_id: str):
        r = self.db.execute("SELECT scenario_id, goal, transcript FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        if r is None:
            return None
        return dict(session_id=session_id, scenario_id=r[0], goal=r[1], transcript=json.loads(r[2]))
