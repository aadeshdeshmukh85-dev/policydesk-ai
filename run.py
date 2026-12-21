"""Cross-platform entry point. Bootstrap a project-local virtual environment once."""

import argparse
import hashlib
import os
import subprocess
import sys
import threading
import time
import urllib.request
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"


def bootstrap(extras):
    if sys.version_info < (3, 11):  # noqa: UP036 - pre-install check
        raise SystemExit("Use 64-bit Python 3.11 or newer. Python 3.12 is recommended.")
    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("Creating .venv in your project folder ...", flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    required = ROOT / "requirements.txt"
    opt = ROOT / "requirements-extras.txt"
    stamp = ENV / (".extras-ready" if extras else ".core-ready")
    base = hashlib.sha256(required.read_bytes()).hexdigest()
    digest = base + (hashlib.sha256(opt.read_bytes()).hexdigest() if extras else "")
    if not stamp.exists() or stamp.read_text() != digest:
        print("Installing Python packages. Internet is needed on first launch ...", flush=True)
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                str(opt if extras else required),
            ],
            check=True,
        )
        stamp.write_text(digest)
        (ENV / ".core-ready").write_text(base)
    if Path(sys.prefix).resolve() != ENV.resolve():
        try:
            return subprocess.call([str(python), str(ROOT / "run.py"), *sys.argv[1:]], cwd=ROOT)
        except KeyboardInterrupt:
            return 130
    return None


def launch(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(90):
        try:
            with opener.open(url + "/api/health", timeout=0.5) as check:
                if check.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.3)


def main():
    parser = argparse.ArgumentParser(description="PolicyDesk AI local workspace")
    parser.add_argument("--port", default=8000, type=int)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--test", action="store_true", help="Run the tests in temporary databases, then exit"
    )
    parser.add_argument(
        "--check", action="store_true", help="Run the 50 baseline scenarios, then exit"
    )
    parser.add_argument(
        "--extras", action="store_true", help="Also install PostgreSQL, AWS and OpenTelemetry clients"
    )
    parser.add_argument(
        "--evaluate",
        action="store_true",
        help="Evaluate configured provider on sample questions. May incur charges.",
    )
    parser.add_argument("--setup", action="store_true", help="Only install packages")
    parser.add_argument(
        "--installed",
        action="store_true",
        help="Use the current interpreter as-is (CI, Docker or manual install)",
    )
    args = parser.parse_args()
    os.chdir(ROOT)
    if not args.installed:
        status = bootstrap(args.extras)
        if status is not None:
            return status
    if args.setup:
        print("PolicyDesk AI packages installed.")
        return 0
    if args.test:
        return subprocess.call([sys.executable, "-m", "pytest", "-q"])
    if args.check:
        return subprocess.call([sys.executable, "-m", "app.validation"])
    if args.evaluate:
        return subprocess.call([sys.executable, "-m", "app.evaluate"])
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port between 1024 and 65535.")
    import uvicorn

    from app.main import create_app

    app = create_app()
    url = f"http://127.0.0.1:{args.port}"
    print(f"\nPolicyDesk AI | {url} | Press Ctrl+C to stop.\n", flush=True)
    if not args.no_browser:
        threading.Thread(target=launch, args=(url,), daemon=True).start()
    uvicorn.run(
        app, host="127.0.0.1", port=args.port, access_log=False, proxy_headers=False, log_level="info"
    )


if __name__ == "__main__":
    raise SystemExit(main())
