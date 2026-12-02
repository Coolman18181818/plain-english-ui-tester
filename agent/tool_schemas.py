"""Tool definitions sent to the LLM.

Each tool has a name, a description (the LLM reads this to decide when to use it)
and a JSON Schema for its inputs. strict=True makes the API guarantee that the
inputs the model sends always match the schema.
"""


def _tool(name, description, properties=None, required=None):
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties or {},
            "required": required or [],
            "additionalProperties": False,
        },
    }


TOOLS = [
    _tool("open_url", "Open a URL in the browser. Only the site under test is allowed.",
          {"url": {"type": "string", "description": "Full URL to open"}}, ["url"]),

    _tool("read_page", "Read the current page: URL, title, visible text and the CSS selectors "
          "of inputs, buttons and links. Call this before acting and after each important action."),

    _tool("type_text", "Type text into an input field.",
          {"selector": {"type": "string", "description": "CSS selector from read_page, e.g. #username"},
           "text": {"type": "string", "description": "Text to type"}},
          ["selector", "text"]),

    _tool("click", "Click a button or link.",
          {"selector": {"type": "string", "description": "CSS selector from read_page, e.g. #login-btn"}},
          ["selector"]),

    _tool("take_screenshot", "Save a screenshot of the current page as evidence.",
          {"name": {"type": "string", "description": "Short file name, e.g. after_login"}},
          ["name"]),

    # Structured output: the final verdict always comes back in the same JSON shape.
    _tool("finish_test", "Report the final result of the test case. Call this exactly once, at the end.",
          {"status": {"type": "string", "enum": ["pass", "fail"]},
           "reason": {"type": "string",
                      "description": "What you expected, what you actually observed, and why it passed or failed"}},
          ["status", "reason"]),
]
