# Plain-English UI Tester

![tests](https://github.com/Coolman18181818/plain-english-ui-tester/actions/workflows/tests.yml/badge.svg)

**Describe a UI test in everyday English and watch it run in a real Chrome browser, with a pass/fail report and screenshots as proof.**

```text
"Log in as student / intern2026. Expected: dashboard shows 'Welcome, student'."
        │
        ▼
  ┌──────────────┐  decides next step   ┌──────────────────┐  Selenium   ┌─────────┐
  │  Language     │ ───────────────────▶ │ Python tool layer │ ──────────▶ │ Chrome  │
  │  model (LLM)  │ ◀─────────────────── │  open/type/click/ │ ◀────────── │         │
  └──────────────┘   tool result (text)  │  read/screenshot  │  page state └─────────┘
        │                                 └──────────────────┘
        ▼
  finish_test → {"status": "pass" | "fail", "reason": "..."} → report.md + report.json + screenshots
```

## Why I built this

While building Selenium bots I kept hitting the same problem: the scripts broke every time a page changed,
and writing them took longer than testing by hand. So I tried a different approach. You write down
**what** you want to check, the way a tester would explain it to a colleague, and a language-model agent
works out **how**: it reads the page, picks the right elements, clicks and types, then checks the result.

## What it demonstrates

| Concept | Where |
|---|---|
| **Agent loop** (LLM decides → code runs a tool → result goes back → repeat) | [`agent/agent.py`](agent/agent.py) |
| **Tool use / function calling** with strict JSON Schemas | [`agent/tool_schemas.py`](agent/tool_schemas.py) |
| **Prompt engineering** (role, method, rules, anti-hallucination) | [`agent/prompts.py`](agent/prompts.py) |
| **Structured output**: verdict always returned as `{status, reason}` via a `finish_test` tool | [`agent/tool_schemas.py`](agent/tool_schemas.py) |
| **Guardrails**: URL allowlist, step limit, page text treated as data (prompt-injection defence), refusal handling | [`agent/browser_tools.py`](agent/browser_tools.py), [`agent/agent.py`](agent/agent.py) |
| **Selenium** with explicit waits and error handling | [`agent/browser_tools.py`](agent/browser_tools.py) |
| **Testing without an API key**: a fake LLM drives the loop in unit tests; real headless Chrome tests the tools | [`tests/`](tests/) |
| **CI**: GitHub Actions runs all tests on every push | [`.github/workflows/tests.yml`](.github/workflows/tests.yml) |

## Demo site and test cases

The repo includes a small **Intern Portal** website ([`demo_site/`](demo_site/)) served on localhost, and three plain-English test cases:

| Test case | Expected agent verdict |
|---|---|
| [`01_login_success.md`](testcases/01_login_success.md) | ✅ pass |
| [`02_login_wrong_password.md`](testcases/02_login_wrong_password.md) | ✅ pass (error message is shown) |
| [`03_logout_returns_to_login.md`](testcases/03_logout_returns_to_login.md) | ❌ **fail** — the demo site has a planted logout bug, to show the agent reports real failures instead of always saying "pass" |

## Quick start (Windows PowerShell)

```powershell
git clone https://github.com/Coolman18181818/plain-english-ui-tester.git
cd plain-english-ui-tester
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Run the tests (no API key needed)
pytest -v

# Run the agent (needs an Anthropic API key from https://console.anthropic.com)
$env:ANTHROPIC_API_KEY = "your-key"
python run_test.py --all                 # run every test case
python run_test.py testcases/01_login_success.md --show-browser   # watch Chrome
```

Requires Python 3.10+ and Google Chrome. Selenium Manager downloads the matching ChromeDriver automatically.
Each run writes `reports/<time>_<test>/report.md`, `report.json` and screenshots.
Use `--model` to choose a different model, or `--url` to point the agent at your own site.

## Project structure

```text
agent/
  agent.py          # the agent loop
  browser_tools.py  # Selenium tools + URL guardrail
  tool_schemas.py   # tool definitions sent to the LLM
  prompts.py        # system prompt
  report.py         # report.md / report.json writer
  demo_server.py    # serves demo_site on localhost
demo_site/          # Intern Portal (login + dashboard)
testcases/          # plain-English test cases
tests/              # pytest: fake-LLM loop tests + headless Chrome tool tests
run_test.py         # command-line entry point
```

## Design decisions

- **The LLM never touches the browser directly.** It can only request one of six tools; Python code validates and runs them. This keeps the agent's power limited and auditable.
- **`read_page` returns selectors**, so the model uses real element IDs instead of guessing them.
- **The verdict is a tool call, not free text**, so results are machine-readable and CI-friendly.
- **Tool errors are returned to the model** (`is_error: true`) instead of crashing, so it can recover (e.g. try another selector).
- **A hard step limit** stops runaway loops and runaway cost.

## Next steps

- Add a RAG step: retrieve requirements/user stories so the agent can generate test cases itself
- Support Playwright as a second browser backend
- Expose the tools over MCP (Model Context Protocol) so other assistants and tools can use them
- Run test suites in CI on a schedule and publish the HTML report
