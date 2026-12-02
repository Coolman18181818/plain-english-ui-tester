"""The agent loop: LLM decides -> our code runs the tool -> result goes back -> repeat."""
import os
from dataclasses import dataclass, field

import anthropic

from agent.prompts import SYSTEM_PROMPT, build_user_message
from agent.tool_schemas import TOOLS

DEFAULT_MODEL = os.environ.get("AGENT_MODEL", "claude-opus-5-5")


@dataclass
class TestResult:
    status: str                                  # "pass", "fail" or "error"
    reason: str
    steps: list = field(default_factory=list)   # every tool call the agent made


def run_agent(test_case: str, start_url: str, tools, client=None,
              model: str = DEFAULT_MODEL, max_steps: int = 20) -> TestResult:
    """Run one plain-English test case and return the verdict.

    `tools` is anything with a .run(name, input) -> (text, is_error) method
    (BrowserTools in real runs, a fake in unit tests).
    """
    client = client or anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    messages = [{"role": "user", "content": build_user_message(test_case, start_url)}]
    steps = []
    reminded = False

    for _ in range(max_steps):  # safety limit so the loop can never run forever
        # 1) Ask the LLM what to do next. This is a REST call: POST /v1/messages.
        response = client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            output_config={"effort": "medium"},
            # If the model declines a request, the API retries it on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=messages,
        )

        if response.stop_reason == "refusal":
            return TestResult("error", "The model declined to run this test case.", steps)

        # Keep the full assistant turn (thinking + text + tool calls) in the history.
        messages.append({"role": "assistant", "content": response.content})
        tool_calls = [block for block in response.content if block.type == "tool_use"]

        if not tool_calls:
            # The model stopped talking without a verdict. Remind it once.
            if reminded:
                return TestResult("error", "The agent stopped without calling finish_test.", steps)
            reminded = True
            messages.append({"role": "user", "content": "Please report the result by calling finish_test."})
            continue

        # 2) Run every tool the model asked for, and collect the results.
        tool_results = []
        for call in tool_calls:
            if call.name == "finish_test":
                steps.append({"tool": "finish_test", "input": call.input, "result": "", "is_error": False})
                return TestResult(call.input["status"], call.input["reason"], steps)

            result_text, is_error = tools.run(call.name, call.input)
            steps.append({"tool": call.name, "input": call.input,
                          "result": result_text, "is_error": is_error})
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": call.id,   # links this result to the model's request
                "content": result_text,
                "is_error": is_error,
            })

        # 3) Send all results back in ONE user message, then loop.
        messages.append({"role": "user", "content": tool_results})

    return TestResult("error", f"Stopped after {max_steps} steps without a verdict.", steps)
