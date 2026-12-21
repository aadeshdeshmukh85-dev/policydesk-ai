"""Optional browser smoke test. Runs a clean server with a disposable data directory."""

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def exercise(url, output, executable):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable)
        page = browser.new_context(
            viewport={"width": 1380, "height": 850}, timezone_id="Asia/Kolkata"
        ).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(9000)

        def capture(name):
            if output:
                output.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=output / f"{name}.png")

        def login(role):
            page.locator(".role." + role).click()
            page.locator("[type=submit]").click()
            expect(page.locator(".welcome")).to_be_visible()

        def switch(role):
            page.locator(".change").click()
            login(role)

        def nav(target):
            page.locator("nav [data-page=" + target + "]").click()

        def ask(text):
            box = page.locator("textarea")
            previous = page.locator(".answer").count()
            box.fill(text)
            box.press("Enter")
            expect(page.locator(".answer")).to_have_count(previous + 1)

        page.goto(url)
        expect(page.locator("#login")).to_be_visible()
        capture("login")
        login("employee")
        capture("assistant")
        other = page.context.new_page()
        other.goto(url)
        expect(other.locator(".welcome")).to_be_visible()
        ask("What is the hotel limit in Pune?")
        expect(page.locator(".answer")).to_contain_text("₹3,000")
        page.locator(".source").click()
        expect(page.locator("dialog")).to_contain_text("FIN-03.2")
        page.get_by_role("button", name="Close", exact=True).click()
        ask("Show the salary report")
        expect(page.locator("#stream .pill.blocked")).to_be_visible()
        capture("answer")
        ask("Submit a ₹2,400 hotel expense")
        page.locator("[data-step=confirm]").click()
        expect(page.locator(".pill.pending")).to_be_visible()
        nav("actions")
        expect(page.locator(".requestCard")).to_contain_text("₹2,400")
        switch("finance")
        expect(other.locator("#login")).to_be_visible()
        other.close()
        nav("actions")
        page.locator("[data-step=approve]").click()
        expect(page.locator(".pill.approved")).to_be_visible()
        expect(page.locator(".requestCard code")).to_contain_text("PD-")
        switch("security")
        nav("tests")
        page.locator("[data-op=run]").click()
        expect(page.locator(".rate")).to_contain_text("50 of 50")
        capture("validation")
        with page.expect_download() as download:
            page.locator("[data-op=export]").click()
        assert download.value.suggested_filename == "policydesk-tests.json"
        nav("monitor")
        expect(page.locator("tbody tr").first).to_be_visible()
        capture("monitor")
        page.locator("#filter").select_option("blocked")
        expect(page.locator("tbody")).to_contain_text("Access denied")
        page.locator("[data-op=event]").first.click()
        expect(page.locator("dialog")).to_contain_text("Trace ID")
        page.keyboard.press("Escape")
        page.set_viewport_size({"width": 390, "height": 844})
        switch("hr")
        ask("Show salary bands")
        expect(page.locator(".answer")).to_contain_text("₹5–8 lakh")
        capture("mobile")
        page.locator(".menu").click()
        nav("library")
        page.locator("#search").fill("calibration")
        expect(page.locator(".doc")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        browser.close()
        print(
            "PASS: sign-in, source, access denial, two-person review, tab reset, lab, JSON export, audit filter, mobile HR search"
        )


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=Path)
    parser.add_argument("--executable", help="Path to an existing compatible Chromium binary")
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="Interpreter with PolicyDesk AI dependencies installed",
    )
    args = parser.parse_args()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory() as temp:
        env = {
            **os.environ,
            "CG_DATA": temp,
            "CG_DEMO": "1",
            "CG_PROVIDER": "extract",
            "CG_MODEL": "",
            "CG_OTLP": "",
            "CG_GUARDRAIL": "",
            "CG_GUARDRAIL_VERSION": "",
            "CG_POSTGRES": "",
            "CG_SECURE_COOKIE": "0",
            "CG_EMBED_MODEL": "",
        }
        proc = subprocess.Popen(
            [args.python, str(ROOT / "run.py"), "--installed", "--no-browser", "--port", str(port)],
            env=env,
        )
        url = f"http://127.0.0.1:{port}"
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("Local server exited during startup")
                try:
                    with opener.open(url + "/api/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.25)
            else:
                raise RuntimeError("Local server did not start")
            exercise(url, args.shots, args.executable)
        finally:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    run()
