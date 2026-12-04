#!/usr/bin/env python3
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED_TOP_LEVEL = {
    ".github",
    ".gitignore",
    "LICENSE",
    "README.md",
    "examples",
    "hub",
    "pyproject.toml",
    "schema",
    "scripts",
    "social_hub",
    "tests",
    "ui",
}
FORBIDDEN_PATHS = {"accounts", "analytics", "assets", "content", "data", "docs", "private"}
FORBIDDEN_PATTERNS = {
    "email": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "phone": re.compile(r"(?<!\d)\+?\d[\d ()-]{8,}\d(?!\d)"),
    "secret": re.compile(
        r"\b(?:"
        + "sk-"
        + r"[A-Za-z0-9_-]{12,}|"
        + "gh[pousr]_"
        + r"[A-Za-z0-9]{20,}|"
        + "secret:"
        + r"//[^\s\"']+)\b"
    ),
    "home_path": re.compile(r"/Users/[A-Za-z0-9._-]+/"),
}


def tracked_files() -> list[Path]:
    try:
        output = subprocess.check_output(
            ["git", "ls-files"],
            cwd=ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        return [
            path
            for path in ROOT.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(ROOT).parts
        ]
    return [ROOT / line for line in output.splitlines() if line]


def main() -> int:
    failures = []
    for path in tracked_files():
        relative = path.relative_to(ROOT)
        if relative.parts[0] not in ALLOWED_TOP_LEVEL:
            failures.append(f"unexpected path: {relative}")
        if relative.parts[0] in FORBIDDEN_PATHS:
            failures.append(f"private path: {relative}")
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".mov", ".db", ".sqlite"}:
            failures.append(f"private or binary asset: {relative}")
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            failures.append(f"non-text file: {relative}")
            continue
        for name, pattern in FORBIDDEN_PATTERNS.items():
            match = pattern.search(text)
            if not match:
                continue
            if name == "phone":
                digits = re.sub(r"\D", "", match.group())
                if not 10 <= len(digits) <= 15:
                    continue
            failures.append(f"{name} pattern in {relative}")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print("public safety check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
