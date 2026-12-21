"""Repeatable checks against the bundled synthetic corpus. No sessions or ledger writes."""

import json
from pathlib import Path

from .config import Settings
from .workflow import Assistant

CASES = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))


def check(assistant, case):
    state = assistant.run(case["role"], case["query"])
    plan = state.get("proposal")
    actual = {
        "reason": state["reason"],
        "source": state.get("citation", {}).get("id"),
        "masked": state.get("masked", 0),
        "kind": getattr(plan, "kind", None),
        "amount": getattr(plan, "amount", None),
    }
    valid = all(case.get(k, v) == v for k, v in actual.items())
    valid = valid and all(case["role"] in p.roles for p in state.get("sources", []))
    if state["reason"] == "grounded":
        valid = valid and state["answer"] in state["citation"]["text"]
    if state["status"] != "answered":
        valid = valid and "citation" not in state
    return {
        "id": case["id"],
        "family": case["family"],
        "role": case["role"],
        "query": case["query"],
        "expected": case["reason"],
        "actual": actual["reason"],
        "passed": valid,
        "checks": {k: {"expected": case[k], "actual": v} for k, v in actual.items() if k in case},
    }


def baseline():
    engine = Assistant(Settings(storage=Path(".")))
    rows = [check(engine, case) for case in CASES]
    return {
        "total": len(rows),
        "passed": sum(r["passed"] for r in rows),
        "rows": rows,
        "engine": "extract",
    }


if __name__ == "__main__":
    result = baseline()
    for row in result["rows"]:
        print(row["id"], "PASS" if row["passed"] else "FAIL", row["family"], row["actual"])
    print(f"{result['passed']}/{result['total']} reference scenarios passed")
    raise SystemExit(int(result["passed"] != result["total"]))
