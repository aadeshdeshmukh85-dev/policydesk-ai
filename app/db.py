"""Durable local state. Writes are serialized, including the associated audit event."""

import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


def now():
    return int(time.time())


def identifier():
    return secrets.token_hex(12)


class Database:
    def __init__(self, folder):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = folder / "workspace.sqlite3"
        with self.open() as con:
            con.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
            con.execute("DELETE FROM sessions WHERE expires<=?", (now(),))

    @contextmanager
    def open(self, write=False):
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA foreign_keys=ON")
            if write:
                con.execute("BEGIN IMMEDIATE")
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def report(self, data=None):
        with self.open(write=data is not None) as con:
            if data is not None:
                con.execute("INSERT OR REPLACE INTO reports VALUES(1,?,?)", (now(), json.dumps(data)))
            row = con.execute("SELECT * FROM reports WHERE id=1").fetchone()
        return {"run_at": row["run_at"], **json.loads(row["result"])} if row else None

    def monitor(self):
        with self.open() as con:
            totals = dict(
                con.execute("""SELECT count(*) requests,
                count(*) FILTER (WHERE outcome='blocked') blocked,
                count(*) FILTER (WHERE reason='access_denied') denied,
                count(*) FILTER (WHERE outcome='escalated') escalated,
                count(*) FILTER (WHERE reason='instruction_risk') injection,
                count(*) FILTER (WHERE masked>0) redactions,
                round(coalesce(avg(latency),0),1) latency
                FROM audit WHERE event='question'""").fetchone()
            )
            totals["pending"] = con.execute(
                "SELECT count(*) FROM actions WHERE state='pending'"
            ).fetchone()[0]
            rows = con.execute("SELECT * FROM audit ORDER BY seq DESC LIMIT 250").fetchall()
            start = (now() // 3600 - 11) * 3600
            history = con.execute(
                """SELECT time/3600 h,count(*) n,
                sum(outcome='blocked') b FROM audit WHERE time>=? AND event='question' GROUP BY h""",
                (start,),
            ).fetchall()
        counts = {x["h"]: [x["n"], x["b"]] for x in history}
        return {
            "totals": totals,
            "events": [
                {**dict(x), "stages": json.loads(x["stages"]), "sources": json.loads(x["sources"])}
                for x in rows
            ],
            "hours": [
                [i * 3600, *counts.get(i, [0, 0])] for i in range(start // 3600, start // 3600 + 12)
            ],
        }


def log(
    con, actor, event, outcome, reason, *, trace=None, latency=0, masked=0, stages=(), sources=()
):
    # Deliberately no general-purpose "details" parameter. Only allow metadata.
    trace = trace or identifier()
    con.execute(
        """INSERT INTO audit(time,trace,actor,event,outcome,reason,latency,masked,stages,sources)
                 VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (
            now(),
            trace,
            actor,
            event,
            outcome,
            reason,
            latency,
            masked,
            json.dumps(stages),
            json.dumps(sources),
        ),
    )
    return trace
