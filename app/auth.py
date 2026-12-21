"""A single-process identity provider for the local lab."""

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

import jwt
from fastapi import HTTPException

from .config import DEMO_PASSWORD, PEOPLE
from .db import identifier, log, now


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


class Limiter:
    def __init__(self):
        self.history = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key, maximum, seconds=60):
        with self.lock:
            stamp = time.monotonic()
            calls = self.history[key]
            while calls and calls[0] <= stamp - seconds:
                calls.popleft()
            if len(calls) >= maximum:
                raise HTTPException(
                    429, "Too many attempts. Retry in a minute.", headers={"Retry-After": "60"}
                )
            calls.append(stamp)


def profile(uid):
    name, label = PEOPLE[uid]
    return {"id": uid, "name": name, "role": uid, "label": label}


class Sessions:
    def __init__(self, cfg, db):
        self.cfg, self.db = cfg, db
        self.limiter = Limiter()
        self.passwords = {}
        for uid in PEOPLE:
            salt = secrets.token_bytes(16)
            self.passwords[uid] = (
                salt,
                derive(DEMO_PASSWORD if cfg.demo else cfg.passwords[uid], salt),
            )

    def login(self, uid, password, ip, old_cookie=None):
        self.limiter.check(("login", ip), 24)
        salt, expected = self.passwords.get(uid, self.passwords["employee"])
        if not hmac.compare_digest(derive(password, salt), expected) or uid not in PEOPLE:
            with self.db.open(True) as con:
                log(con, "anonymous", "login", "blocked", "invalid_credentials")
            raise HTTPException(401, "Check the account and password.")
        issued = now()
        sid = identifier()
        payload = {
            "sub": uid,
            "iss": "policydesk",
            "aud": "workbench",
            "iat": issued,
            "exp": issued + self.cfg.ttl,
            "jti": sid,
        }
        token = jwt.encode(payload, self.cfg.session_key, algorithm="HS256")
        old = self.decode(old_cookie)
        with self.db.open(True) as con:
            if old:
                con.execute("DELETE FROM sessions WHERE sid=?", (old["jti"],))
            con.execute("DELETE FROM sessions WHERE expires<=?", (issued,))
            con.execute("INSERT INTO sessions VALUES(?,?,?)", (sid, uid, payload["exp"]))
            log(con, uid, "login", "allowed", "signed_in")
        return token

    def decode(self, token):
        if not token:
            return None
        try:
            return jwt.decode(
                token,
                self.cfg.session_key,
                algorithms=["HS256"],
                issuer="policydesk",
                audience="workbench",
                options={"require": ["iss", "aud", "iat", "sub", "jti", "exp"]},
            )
        except jwt.InvalidTokenError:
            return None

    def require(self, token):
        claims = self.decode(token)
        if claims and claims["sub"] in PEOPLE:
            with self.db.open() as con:
                active = con.execute(
                    "SELECT 1 FROM sessions WHERE sid=? AND uid=? AND expires>?",
                    (claims["jti"], claims["sub"], now()),
                ).fetchone()
            if active:
                return claims["sub"]
        raise HTTPException(401, "Sign in again to continue.")

    def logout(self, token, uid):
        claims = self.decode(token)
        if not claims:
            return
        with self.db.open(True) as con:
            con.execute("DELETE FROM sessions WHERE sid=? AND uid=?", (claims["jti"], uid))
            log(con, uid, "logout", "allowed", "signed_out")
