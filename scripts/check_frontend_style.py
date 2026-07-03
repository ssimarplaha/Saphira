from __future__ import annotations

import re
import sys
from pathlib import Path


FRONTEND_SRC = Path("frontend/src")
FRONTEND_HTML = Path("frontend/index.html")
INLINE_HANDLER_RE = re.compile(r"\son[a-z]+\s=", re.IGNORECASE)
BROAD_ANY_RE = re.compile(r"(:\s*any\b|\bas\s+any\b|<\s*any\b|,\s*any\b)")
VAR_RE = re.compile(r"\bvar\s+")
DEFAULT_EXPORT_RE = re.compile(r"\bexport\s+default\b")


def main() -> int:
    errors: list[str] = []
    for path in sorted(FRONTEND_SRC.rglob("*.ts")):
        text = path.read_text(encoding="utf-8")
        if "@ts-nocheck" in text:
            errors.append(f"{path}: remove @ts-nocheck")
        if VAR_RE.search(text):
            errors.append(f"{path}: use const/let instead of var")
        if DEFAULT_EXPORT_RE.search(text):
            errors.append(f"{path}: app source should use named exports")
        if BROAD_ANY_RE.search(strip_comments(text)):
            errors.append(f"{path}: avoid broad any; use precise types or unknown")

    html = FRONTEND_HTML.read_text(encoding="utf-8")
    if INLINE_HANDLER_RE.search(html):
        errors.append(f"{FRONTEND_HTML}: inline event handler attributes are not allowed")

    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    return 1 if errors else 0


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"//.*", "", text)


if __name__ == "__main__":
    raise SystemExit(main())
