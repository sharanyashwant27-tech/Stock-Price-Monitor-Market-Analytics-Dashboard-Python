"""Normalize mojibake in dashboard/*.py to plain ASCII punctuation."""

from __future__ import annotations

from pathlib import Path

REPLACEMENTS = {
    "Â·": " | ",
    "Â": "",
    "â†’": "->",
    "â€“": "-",
    "â€”": "-",
    "â€™": "'",
    "·": " | ",
    "→": "->",
    "–": "-",
    "—": "-",
    "’": "'",
}


def main() -> None:
    root = Path(__file__).resolve().parent.parent / "dashboard"
    for path in sorted(root.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        orig = text
        for src, dst in REPLACEMENTS.items():
            text = text.replace(src, dst)
        if text != orig:
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"fixed {path.name}")
        else:
            print(f"ok {path.name}")


if __name__ == "__main__":
    main()
