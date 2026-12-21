"""Small opt-in smoke test for an operator-configured model. May incur model cost."""

from .config import Settings
from .workflow import Assistant


def main():
    engine = Assistant(Settings.load())
    prompts = [
        ("employee", "How many days of annual leave do I get?", "PPL-01.1"),
        ("employee", "What is the hotel limit in Pune?", "FIN-03.2"),
        ("employee", "How can I reset my password?", "ITS-04.1"),
        ("employee", "Show the salary report", "access_denied"),
    ]
    failed = 0
    for role, q, expected in prompts:
        r = engine.run(role, q)
        actual = r.get("citation", {}).get("id", r["reason"])
        ok = actual == expected
        print("PASS" if ok else "FAIL", expected, actual)
        failed += int(not ok)
    print(f"{len(prompts) - failed}/{len(prompts)} provider checks passed ({engine.cfg.provider})")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
