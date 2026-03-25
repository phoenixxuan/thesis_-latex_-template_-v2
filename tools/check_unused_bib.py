#!/usr/bin/env python3
"""List ref.bib entries not cited in project .tex files (and keys cited but missing)."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BIB_KEY_RE = re.compile(r"^@[A-Za-z]+\s*\{\s*([^,\s]+)\s*,", re.MULTILINE)
CITE_RE = re.compile(
    r"\\(?:supercite|cite|citep|citet|nocite)(?:\[[^\]]*\])?\{([^}]*)\}"
)


def main() -> None:
    ap = argparse.ArgumentParser(description="Find unused bibliography keys.")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument(
        "--tex-dirs",
        default="chapters,latex_settings",
        help="Comma-separated dirs under root to scan (default: chapters,latex_settings)",
    )
    args = ap.parse_args()
    root: Path = args.root
    bib_path = root / "ref.bib"
    if not bib_path.is_file():
        print(f"Missing {bib_path}", file=sys.stderr)
        sys.exit(1)

    text = bib_path.read_text(encoding="utf-8", errors="replace")
    bib_keys = set(BIB_KEY_RE.findall(text))

    cited: set[str] = set()
    dirs = [d.strip() for d in args.tex_dirs.split(",") if d.strip()]
    for d in dirs:
        p = root / d
        if not p.is_dir():
            continue
        for tex in p.rglob("*.tex"):
            t = tex.read_text(encoding="utf-8", errors="replace")
            for m in CITE_RE.finditer(t):
                for part in m.group(1).split(","):
                    k = part.strip()
                    if k and not re.match(r"^#\d$", k):
                        cited.add(k)

    unused = sorted(bib_keys - cited)
    missing = sorted(cited - bib_keys)

    print(f"ref.bib entries: {len(bib_keys)}")
    print(f"Unique citation keys in .tex: {len(cited)}")
    print(f"Unused in ref.bib (never \\cite/\\supercite): {len(unused)}")
    for k in unused:
        print(f"  {k}")
    if missing:
        print(f"\nCited in .tex but missing from ref.bib: {len(missing)}")
        for k in missing:
            print(f"  {k}")


if __name__ == "__main__":
    main()
