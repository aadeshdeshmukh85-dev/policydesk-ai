"""No prompt or model output has an execution path to the mock enterprise ledger."""

from fastapi import HTTPException

from .db import identifier, log, now
from .guards import Proposal, permitted

DRAFT_LIFETIME = 900


def draft(con, uid, plan, trace):
    if not permitted(plan, uid):
        raise HTTPException(403, "Tool not available for this account.")
    key = identifier()
    stamp = now()
    con.execute(
        """INSERT INTO actions(id,owner,kind,category,amount,state,created,updated,trace)
        VALUES(?,?,?,?,?,'draft',?,?,?)""",
        (key, uid, plan.kind, plan.category, plan.amount, stamp, stamp, trace),
    )
    return read(con, key)


def read(con, key):
    row = con.execute(
        """SELECT a.*,r.receipt FROM actions a
        LEFT JOIN receipts r ON r.action_id=a.id WHERE a.id=?""",
        (key,),
    ).fetchone()
    return dict(row) if row else None


def listing(db, uid):
    with db.open(True) as con:
        con.execute(
            "UPDATE actions SET state='expired',updated=? WHERE state='draft' AND created<=?",
            (now(), now() - DRAFT_LIFETIME),
        )
        rows = con.execute(
            """SELECT a.*, r.receipt FROM actions a LEFT JOIN receipts r ON a.id=r.action_id
                WHERE a.owner=? OR (?='finance' AND a.kind='expense' AND a.state IN ('pending','approved','rejected'))
                ORDER BY a.updated DESC,a.rowid DESC""",
            (uid, uid),
        )
        return [dict(x) for x in rows]


def transition(db, uid, key, command):
    """Compare and set one transition under a write lock. No network side effects."""
    with db.open(True) as con:
        item = read(con, key)
        target = None
        error = None
        if not item:
            error = (404, "Request unavailable.")
        else:
            own = uid == item["owner"]
            reviewer = uid == "finance" and not own and item["kind"] == "expense"
            can_review = reviewer and item["state"] in {"pending", "approved", "rejected"}
            if not (own or can_review):
                error = (404, "Request unavailable.")
            elif item["state"] == "draft" and now() >= item["created"] + DRAFT_LIFETIME:
                con.execute("UPDATE actions SET state='expired',updated=? WHERE id=?", (now(), key))
                error = (409, "Draft expired. Create a new request.")
            elif command in {"approve", "reject"} and not reviewer:
                error = (403, "Only an independent finance reviewer can do that.")
            elif command in {"confirm", "cancel"} and not own:
                error = (403, "Only the requester can do that.")
            elif not permitted(
                Proposal(item["kind"], item["category"], item["amount"]), item["owner"]
            ):
                error = (403, "The tool policy no longer permits this operation.")
            elif item["state"] == "draft" and command == "confirm":
                target = "pending" if item["kind"] == "expense" else "submitted"
            elif item["state"] == "draft" and command == "cancel":
                target = "cancelled"
            elif item["state"] == "pending" and command in {"approve", "reject"}:
                target = "approved" if command == "approve" else "rejected"
            else:
                error = (409, "This step has already been handled or is out of sequence.")
        if error:
            log(con, uid, "tool", "blocked", "transition_denied")
        else:
            reviewer_id = uid if command in {"approve", "reject"} else None
            updated = con.execute(
                "UPDATE actions SET state=?,updated=?,reviewer=? WHERE id=? AND state=?",
                (target, now(), reviewer_id, key, item["state"]),
            )
            if updated.rowcount != 1:
                raise HTTPException(409, "The request changed. Refresh and retry.")
            if target in {"approved", "submitted"}:
                con.execute(
                    "INSERT INTO receipts VALUES(?,?,?)",
                    (key, "CG-" + identifier()[:12].upper(), now()),
                )
            log(
                con,
                uid,
                "tool",
                "allowed",
                target,
                stages=[
                    {"name": "Permission check", "status": "passed", "detail": item["kind"], "ms": 0},
                    {"name": "State change", "status": "passed", "detail": target, "ms": 0},
                ],
                sources=[item["trace"]],
            )
            return read(con, key)
    # Raising after commit retains the denial audit event.
    raise HTTPException(*error)
