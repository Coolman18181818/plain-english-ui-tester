"""Save each run as report.json (for machines/CI) and report.md (for humans)."""
import json
from pathlib import Path


def save_report(result, test_name: str, test_case: str, out_dir: Path) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    data = {
        "test": test_name,
        "status": result.status,
        "reason": result.reason,
        "steps": result.steps,
    }
    (out_dir / "report.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    icon = {"pass": "PASS ✅", "fail": "FAIL ❌"}.get(result.status, "ERROR ⚠️")
    lines = [
        f"# {test_name}: {icon}",
        "",
        "## Test case",
        test_case.strip(),
        "",
        "## Verdict",
        result.reason,
        "",
        "## Steps taken by the agent",
        "| # | Tool | Input | Result |",
        "|---|---|---|---|",
    ]
    for i, step in enumerate(result.steps, 1):
        tool_input = json.dumps(step["input"], ensure_ascii=False)
        first_line = (step["result"].splitlines() or [""])[0][:80]
        mark = " ⚠️" if step["is_error"] else ""
        lines.append(f"| {i} | `{step['tool']}` | `{tool_input}` | {first_line}{mark} |")

    screenshots = sorted(out_dir.glob("*.png"))
    if screenshots:
        lines += ["", "## Screenshots"] + [f"![{p.stem}]({p.name})" for p in screenshots]

    report_path = out_dir / "report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path
