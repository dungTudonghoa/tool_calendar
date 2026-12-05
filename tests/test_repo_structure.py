"""Repository policy: code first, docs discoverable, short Python functions."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"


def test_document_contract_exists_and_agent_has_requested_length():
    required = [
        "AGENT.md", "README.md", "docs/architect.md", "docs/requirement.md",
        "docs/design.md", "docs/api.md", "docs/data-format.md",
        "docs/use-cases.md", "docs/deployment.md",
        "docs/decisions/README.md", "conversations/README.md",
    ]
    assert all((ROOT / name).is_file() for name in required)
    lines = (ROOT / "AGENT.md").read_text(encoding="utf-8").splitlines()
    assert 150 <= len(lines) <= 200


def test_agents_required_read_order_matches_contributor_contract():
    content = (ROOT / "AGENT.md").read_text(encoding="utf-8")
    order = [
        "AGENT.md", "docs/architect.md", "src/", "tests/",
        "docs/decisions/", "docs/api.md", "docs/data-format.md",
        "docs/use-cases.md", "docs/deployment.md", "conversations/",
    ]
    heading = content.split("## B. Mandatory reading order", 1)[1]
    heading = heading.split("## C.", 1)[0]
    offsets = [heading.index(f"`{name}`") if f"`{name}`" in heading
               else heading.index(name) for name in order]
    assert offsets == sorted(offsets)


def test_python_functions_at_most_fifty_physical_lines():
    offenders = []
    for path in sorted(SOURCE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = node.end_lineno - node.lineno + 1
                if length > 50:
                    offenders.append(f"{path.relative_to(ROOT)}:{node.lineno} "
                                     f"{node.name} ({length} lines)")
    assert not offenders, "Split long functions into focused helpers:\n" + "\n".join(offenders)


def test_frontend_is_framework_free_with_only_three_product_panels():
    html = (SOURCE / "tool_calendar/static/index.html").read_text(encoding="utf-8")
    js = (SOURCE / "tool_calendar/static/app.js").read_text(encoding="utf-8")
    assert all(f'data-tab="{tab}"' in html for tab in ("chatgpt", "data", "learning"))
    assert 'data-tab="planning"' not in html
    assert 'data-tab="existing"' not in html
    assert "react-dom" not in js.lower()
