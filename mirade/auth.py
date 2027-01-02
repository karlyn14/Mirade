"""Local accounts for the MIRADE website. Everything stays on this computer.
Passwords are stored only as scrypt hashes with a random salt. Sessions are random tokens kept only as SHA-256 hashes.
There is exactly one account: once it exists nobody can register another. No roles, no email, no network calls.
Forgot the password? Run scripts/reset_password.py in the terminal; it changes only the password and keeps all monitors."""
from __future__ import annotations
import hashlib, hmac, os, re, secrets, sqlite3, threading, time

SESSION_SECONDS = 8 * 3600
MAX_FAILS, LOCK_SECONDS = 5, 300
USER_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
_N, _R, _P = 2 ** 14, 8, 1


class AuthError(Exception):
    """Message is safe to show to the person."""


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024, dklen=32)


class Accounts:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.fails: dict = {}
        self._dummy = (secrets.token_bytes(16), None)
        self._dummy = (self._dummy[0], _hash("dummy", self._dummy[0]))
        with self.lock, self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, salt BLOB, hash BLOB, created REAL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS sessions(sid TEXT PRIMARY KEY, user_id INTEGER, expires REAL)")

    def count(self) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def _check_password(self, username: str, password) -> None:
        if not isinstance(password, str) or not 10 <= len(password) <= 128:
            raise AuthError("Password must be 10 to 128 characters.")
        if username and password.lower() == username.lower():
            raise AuthError("Password must not be the same as the username.")

    def register(self, username: str, password: str) -> dict:
        username = (username or "").strip()
        if not USER_RE.match(username):
            raise AuthError("Username must be 3 to 32 characters: letters, digits, dot, dash or underscore.")
        self._check_password(username, password)
        salt = os.urandom(16)
        digest = _hash(password, salt)
        with self.lock, self.db:
            if self.db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
                raise AuthError("An account already exists on this computer. Sign in instead.")
            cur = self.db.execute("INSERT INTO users(name,salt,hash,created) VALUES(?,?,?,?)", (username, salt, digest, time.time()))
            return {"id": cur.lastrowid, "name": username}

    def reset_password(self, new_password: str) -> str:
        """Terminal-only recovery: sets a new password for the one account, signs it out everywhere, keeps everything else."""
        with self.lock:
            row = self.db.execute("SELECT id,name FROM users ORDER BY id LIMIT 1").fetchone()
        if not row:
            raise AuthError("There is no account to reset yet.")
        self._check_password(row[1], new_password)
        salt = os.urandom(16)
        with self.lock, self.db:
            self.db.execute("UPDATE users SET salt=?, hash=? WHERE id=?", (salt, _hash(new_password, salt), row[0]))
            self.db.execute("DELETE FROM sessions")
        self.fails.clear()
        return row[1]

    def _key(self, username: str, ip: str):
        return (username.strip().lower(), ip)

    def login(self, username: str, password: str, ip: str = "") -> dict:
        key = self._key(username or "", ip)
        now = time.time()
        n, until = self.fails.get(key, (0, 0))
        if n >= MAX_FAILS and until > now:
            raise AuthError(f"Too many wrong attempts. Try again in {int(until - now) + 1} seconds.")
        with self.lock:
            row = self.db.execute("SELECT id,name,salt,hash FROM users WHERE name=?", ((username or "").strip(),)).fetchone()
        salt, digest = (row[2], row[3]) if row else self._dummy
        ok = hmac.compare_digest(_hash(password if isinstance(password, str) else "", salt), digest) and row is not None
        if not ok:
            n = n + 1 if until > now or n < MAX_FAILS else 1
            self.fails[key] = (n, now + LOCK_SECONDS)
            raise AuthError("Wrong username or password.")
        self.fails.pop(key, None)
        return {"id": row[0], "name": row[1]}

    def new_session(self, user_id: int) -> str:
        tok = secrets.token_urlsafe(32)
        with self.lock, self.db:
            self.db.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
            self.db.execute("INSERT INTO sessions(sid,user_id,expires) VALUES(?,?,?)", (hashlib.sha256(tok.encode()).hexdigest(), user_id, time.time() + SESSION_SECONDS))
        return tok

    def user_for(self, tok: str | None):
        if not tok:
            return None
        with self.lock:
            row = self.db.execute("SELECT u.id,u.name FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.sid=? AND s.expires>?",
                                  (hashlib.sha256(tok.encode()).hexdigest(), time.time())).fetchone()
        return {"id": row[0], "name": row[1]} if row else None

    def end_session(self, tok: str | None):
        if tok:
            with self.lock, self.db:
                self.db.execute("DELETE FROM sessions WHERE sid=?", (hashlib.sha256(tok.encode()).hexdigest(),))
