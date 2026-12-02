"""Unit tests for the agent loop. No API key needed: a fake LLM returns scripted replies."""
from types import SimpleNamespace

from agent.agent import run_agent


def tool_call(call_id, name, tool_input):
    return SimpleNamespace(type="tool_use", id=call_id, name=name, input=tool_input)


def reply(*blocks, stop_reason="tool_use"):
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks))


class FakeLLM:
    """Pretends to be anthropic.Anthropic(): client.beta.messages.create(...)."""

    def __init__(self, replies):
        self._replies = iter(replies)
        self.sent_messages = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.sent_messages.append(list(kwargs["messages"]))  # snapshot of what was sent
        return next(self._replies)


class FakeTools:
    def __init__(self):
        self.calls = []

    def run(self, name, tool_input):
        self.calls.append((name, tool_input))
        return f"ok: {name}", False


def test_agent_runs_tools_in_order_and_returns_verdict():
    llm = FakeLLM([
        reply(tool_call("t1", "open_url", {"url": "http://site/login.html"})),
        reply(tool_call("t2", "read_page", {})),
        reply(tool_call("t3", "finish_test", {"status": "pass", "reason": "Saw the dashboard"})),
    ])
    tools = FakeTools()

    result = run_agent("Log in", "http://site/login.html", tools, client=llm)

    assert result.status == "pass"
    assert [name for name, _ in tools.calls] == ["open_url", "read_page"]
    assert [s["tool"] for s in result.steps] == ["open_url", "read_page", "finish_test"]


def test_tool_results_are_sent_back_with_matching_ids():
    llm = FakeLLM([
        reply(tool_call("abc", "read_page", {})),
        reply(tool_call("t2", "finish_test", {"status": "fail", "reason": "Missing text"})),
    ])
    run_agent("x", "http://site/", FakeTools(), client=llm)

    second_request = llm.sent_messages[1]
    tool_result = second_request[-1]["content"][0]
    assert tool_result["type"] == "tool_result"
    assert tool_result["tool_use_id"] == "abc"


def test_agent_is_reminded_once_then_errors_if_no_verdict():
    text_only = reply(SimpleNamespace(type="text", text="I think it works."), stop_reason="end_turn")
    llm = FakeLLM([text_only, text_only])

    result = run_agent("x", "http://site/", FakeTools(), client=llm)

    assert result.status == "error"
    assert "finish_test" in llm.sent_messages[1][-1]["content"]  # the reminder was sent


def test_agent_stops_at_max_steps():
    endless = [reply(tool_call(f"t{i}", "read_page", {})) for i in range(10)]
    result = run_agent("x", "http://site/", FakeTools(), client=FakeLLM(endless), max_steps=3)

    assert result.status == "error"
    assert len(result.steps) == 3


def test_refusal_is_reported_as_error():
    llm = FakeLLM([reply(stop_reason="refusal")])
    result = run_agent("x", "http://site/", FakeTools(), client=llm)
    assert result.status == "error"
