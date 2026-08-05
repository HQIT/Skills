#!/usr/bin/env python3
"""Audit Markdown/text/PDF deliverables for required and forbidden strings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


DEFAULT_FORBIDDEN = [
    "\u9ed1\u6e56",
    "blacklake",
    "internal-api-drive-stream",
    "authcode=",
]


def read_document(path: Path) -> tuple[str, list[str]]:
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise SystemExit("pypdf is required to audit PDF files") from exc
        pages = [(page.extract_text() or "") for page in PdfReader(str(path)).pages]
        return "\n".join(pages), pages

    text = path.read_text(encoding="utf-8")
    return text, [text]


def load_lines(path: str | None) -> list[str]:
    if not path:
        return []
    return [
        line.strip()
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--forbid", action="append", default=[])
    parser.add_argument("--forbid-file")
    parser.add_argument("--require", action="append", default=[])
    parser.add_argument("--min-page-chars", type=int, default=80)
    parser.add_argument("--no-default-forbidden", action="store_true")
    args = parser.parse_args()

    if not args.input.is_file():
        raise SystemExit(f"input not found: {args.input}")

    text, pages = read_document(args.input)
    lowered = text.lower()
    forbidden = [] if args.no_default_forbidden else list(DEFAULT_FORBIDDEN)
    forbidden += args.forbid + load_lines(args.forbid_file)

    matches = {
        term: lowered.count(term.lower())
        for term in forbidden
        if term and term.lower() in lowered
    }
    missing = [term for term in args.require if term not in text]
    thin_pages = [
        {"page": i + 1, "chars": len(page.strip())}
        for i, page in enumerate(pages)
        if len(page.strip()) < args.min_page_chars
    ]

    result = {
        "ok": not matches and not missing,
        "input": str(args.input.resolve()),
        "pages": len(pages),
        "characters": len(text),
        "forbidden_matches": matches,
        "missing_required": missing,
        "thin_pages": thin_pages,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
