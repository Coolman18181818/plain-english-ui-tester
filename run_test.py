"""Command line entry point.

Examples:
    python run_test.py testcases/01_login_success.md
    python run_test.py --all
    python run_test.py --all --show-browser
"""
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

import anthropic

from agent.agent import DEFAULT_MODEL, run_agent
from agent.browser_tools import BrowserTools
from agent.demo_server import start_demo_server
from agent.report import save_report

ROOT = Path(__file__).resolve().parent


def run_one(test_file: Path, start_url: str, allowed_prefix: str, show_browser: bool, model: str):
    test_case = test_file.read_text(encoding="utf-8")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = ROOT / "reports" / f"{stamp}_{test_file.stem}"

    tools = BrowserTools(allowed_prefix, out_dir, headless=not show_browser)
    try:
        result = run_agent(test_case, start_url, tools, model=model)
    finally:
        tools.close()  # always close Chrome, even if something failed

    report = save_report(result, test_file.stem, test_case, out_dir)
    print(f"[{result.status.upper():5}] {test_file.name}  ->  {report.relative_to(ROOT)}")
    print(f"        {result.reason}\n")
    return result


def main():
    parser = argparse.ArgumentParser(description="Run UI tests written in plain English.")
    parser.add_argument("test_file", nargs="?", help="Path to a test case (.md)")
    parser.add_argument("--all", action="store_true", help="Run every test case in testcases/")
    parser.add_argument("--url", help="Start URL of your own site (default: the built-in demo site)")
    parser.add_argument("--show-browser", action="store_true", help="Watch Chrome while the agent works")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Model to use (default: {DEFAULT_MODEL})")
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Set ANTHROPIC_API_KEY first. See README -> Quick start.")

    if args.all:
        files = sorted((ROOT / "testcases").glob("*.md"))
    elif args.test_file:
        files = [Path(args.test_file)]
    else:
        parser.error("give a test file or use --all")

    server = None
    if args.url:
        start_url = args.url
        allowed_prefix = args.url.rsplit("/", 1)[0] + "/"
    else:
        server, base_url = start_demo_server()
        start_url, allowed_prefix = base_url + "login.html", base_url

    results = []
    try:
        for f in files:
            try:
                results.append(run_one(f, start_url, allowed_prefix, args.show_browser, args.model))
            except anthropic.AuthenticationError:
                sys.exit("Your API key was rejected. Check ANTHROPIC_API_KEY.")
            except anthropic.RateLimitError:
                sys.exit("Rate limited by the API. Wait a minute and try again.")
            except anthropic.APIConnectionError:
                sys.exit("Could not reach the API. Check your internet connection.")
    finally:
        if server:
            server.shutdown()

    passed = sum(r.status == "pass" for r in results)
    print(f"Summary: {passed}/{len(results)} passed")


if __name__ == "__main__":
    main()
