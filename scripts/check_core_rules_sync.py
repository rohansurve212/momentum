"""Fail if the core-rules block differs between CLAUDE.md and AGENTS.md."""

import difflib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FILES = ("CLAUDE.md", "AGENTS.md")
START = "<!-- core-rules:start -->"
END = "<!-- core-rules:end -->"


def core_rules_block(name: str) -> str:
    """Return the text between the markers, requiring exactly one ordered pair."""
    text = (REPO_ROOT / name).read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        sys.exit(f"{name}: expected exactly one '{START}' followed by one '{END}'")
    return text.split(START)[1].split(END)[0]


def main() -> None:
    claude, agents = (core_rules_block(name) for name in FILES)
    if claude != agents:
        diff = difflib.unified_diff(
            claude.splitlines(), agents.splitlines(), *FILES, lineterm=""
        )
        print("\n".join(diff))
        sys.exit("Core-rules blocks differ between CLAUDE.md and AGENTS.md")
    print("Core-rules blocks match")


if __name__ == "__main__":
    main()
