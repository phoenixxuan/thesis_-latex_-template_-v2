#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Count thesis body words in chapters 1--5:
- Chinese: each CJK character counts as 1
- English: each Latin word counts as 1
 - Punctuation: each punctuation symbol counts as 1
Excludes: LaTeX comments, math environments, inline/display math,
tabular/array content, includegraphics, cite/ref keys, and bare commands.
Includes: running text, section titles, figure/table captions (bicaption/caption).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Math / code-like environments to drop entirely
DROP_ENVS = (
    "equation",
    "equation*",
    "align",
    "align*",
    "gather",
    "gather*",
    "multline",
    "multline*",
    "eqnarray",
    "eqnarray*",
    "flalign",
    "flalign*",
    "cases",
    "matrix",
    "pmatrix",
    "bmatrix",
    "array",
    "tabular",
    "verbatim",
    "lstlisting",
    "minted",
)

# Float envs: strip structure but captions are extracted before removal
FLOAT_ENVS = ("figure", "figure*", "table", "table*")

CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufad9]")
# English token: letters possibly with hyphen/apostrophe inside word
ENG_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[-'][A-Za-z0-9]+)*")

# Punctuation: count each occurrence as 1
# (CJK punctuation + common ASCII punctuation + dash/ellipsis variants)
PUNCT_RE = re.compile(r"[，。！？；：：“”‘’（）【】《》、…\.\,\!\?\;\:\'\"\(\)\[\]\{\}\-\–—]")


def strip_percent_comments(text: str) -> str:
    out_lines = []
    for line in text.splitlines():
        i, buf = 0, []
        while i < len(line):
            c = line[i]
            if c == "%" and (i == 0 or line[i - 1] != "\\"):
                break
            buf.append(c)
            i += 1
        out_lines.append("".join(buf))
    return "\n".join(out_lines)


def find_matching_brace(s: str, open_idx: int) -> int | None:
    """s[open_idx] == '{', return index of matching '}' or None."""
    if open_idx >= len(s) or s[open_idx] != "{":
        return None
    depth = 0
    i = open_idx
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            i += 2
            continue
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def extract_bicaption_args(s: str) -> list[tuple[int, int, str, str]]:
    """Return list of (start, end, arg1, arg2) for each \\bicaption{...}{...}."""
    hits = []
    pos = 0
    while True:
        m = re.search(r"\\bicaption\s*\{", s[pos:])
        if not m:
            break
        start = pos + m.start()
        i1 = start + len(m.group(0)) - 1  # position of '{'
        e1 = find_matching_brace(s, i1)
        if e1 is None:
            pos = start + 1
            continue
        inner1 = s[i1 + 1 : e1]
        # second {
        j = e1 + 1
        while j < len(s) and s[j].isspace():
            j += 1
        if j >= len(s) or s[j] != "{":
            pos = start + 1
            continue
        e2 = find_matching_brace(s, j)
        if e2 is None:
            pos = start + 1
            continue
        inner2 = s[j + 1 : e2]
        hits.append((start, e2 + 1, inner1, inner2))
        pos = e2 + 1
    return hits


def extract_caption_arg(s: str) -> list[tuple[int, int, str]]:
    hits = []
    pos = 0
    while True:
        m = re.search(r"\\caption\s*(?:\[[^\]]*\])?\s*\{", s[pos:])
        if not m:
            break
        start = pos + m.start()
        brace = start + len(m.group(0)) - 1
        end = find_matching_brace(s, brace)
        if end is None:
            pos = start + 1
            continue
        hits.append((start, end + 1, s[brace + 1 : end]))
        pos = end + 1
    return hits


def remove_env_block(text: str, env: str) -> str:
    begin = re.compile(
        r"\\begin\{\s*" + re.escape(env) + r"\s*\}(?:\[[^\]]*\])?",
        re.DOTALL,
    )
    out = []
    i = 0
    while i < len(text):
        m = begin.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i : m.start()])
        depth = 1
        j = m.end()
        end_tag = re.compile(r"\\(begin|end)\{\s*" + re.escape(env) + r"\s*\}")
        while j < len(text) and depth:
            em = end_tag.search(text, j)
            if not em:
                j = len(text)
                break
            if em.group(1) == "begin":
                depth += 1
            else:
                depth -= 1
            j = em.end() if depth else em.end()
        i = j
    return "".join(out)


def replace_heading_with_title(text: str) -> str:
    """\\chapter{...}, \\section*{...} -> inner text only."""
    for cmd in ("chapter", "section", "subsection", "subsubsection"):
        star = r"(?:\s*\*)?"
        pat = re.compile(r"\\" + cmd + star + r"\s*\{")
        pos = 0
        out = []
        while pos < len(text):
            m = pat.search(text, pos)
            if not m:
                out.append(text[pos:])
                break
            out.append(text[pos : m.start()])
            b = m.end() - 1
            e = find_matching_brace(text, b)
            if e is None:
                out.append(text[m.start() : m.end()])
                pos = m.end()
                continue
            inner = text[b + 1 : e]
            out.append(" " + inner + " ")
            pos = e + 1
        text = "".join(out)
    return text


def strip_latex_commands_preserve_args(text: str) -> str:
    """Remove \\cmd{arg} -> arg for common text commands; drop others."""
    text = replace_heading_with_title(text)
    # Iteratively unwrap \textbf \textit \emph \songti \wuhao in args... simplified: repeated pass
    text_cmds = (
        "textbf",
        "textit",
        "emph",
        "songti",
        "heiti",
        "kaishu",
        "fangsong",
        "wuhao",
        "xiaosi",
        "xiaowu",
        "liuhao",
        "zh",
        "en",
    )
    for _ in range(30):
        changed = False
        for cmd in text_cmds:
            pat = re.compile(r"\\" + cmd + r"\s*\{")
            m = pat.search(text)
            if m:
                b = m.end() - 1
                e = find_matching_brace(text, b)
                if e is not None:
                    inner = text[b + 1 : e]
                    text = text[: m.start()] + inner + text[e + 1 :]
                    changed = True
                    break
        if not changed:
            break

    # Remove citation/ref/label/includegraphics
    text = re.sub(r"\\supercite(?:\s*\[[^\]]*\])?\s*\{[^}]*\}", " ", text)
    text = re.sub(r"\\cite(?:\s*\[[^\]]*\])?\s*\{[^}]*\}", " ", text)
    text = re.sub(r"\\(ref|label|eqref|pageref)\s*\{[^}]*\}", " ", text)
    text = re.sub(r"\\includegraphics\s*(?:\[[^\]]*\])?\s*\{[^}]*\}", " ", text)
    # Drop remaining \command{...} single-arg where command is unknown -> remove whole
    text = re.sub(r"\\[a-zA-Z@]+\s*\{[^}]*\}", " ", text)
    # Drop \command without brace (spacing commands)
    text = re.sub(r"\\[a-zA-Z@]+(?:\[[^\]]*\])?", " ", text)
    return text


def preprocess_chapter(raw: str) -> str:
    s = strip_percent_comments(raw)

    # Save caption snippets to append later as plain text
    caption_chunks: list[str] = []
    for a, b, c1, c2 in extract_bicaption_args(s):
        caption_chunks.append(c1 + " " + c2)
    for a, b, c in extract_caption_arg(s):
        # skip if inside bicaption already double-counted — crude: still may duplicate; bicaption uses \bicaption not \caption usually
        caption_chunks.append(c)

    # Remove figure/table floats entirely (captions extracted above)
    for env in FLOAT_ENVS:
        while True:
            t2 = remove_env_block(s, env)
            if t2 == s:
                break
            s = t2

    # Drop math/code environments
    for env in DROP_ENVS:
        while True:
            t2 = remove_env_block(s, env)
            if t2 == s:
                break
            s = t2

    # Inline / display math
    s = re.sub(r"\\\[[\s\S]*?\\\]", " ", s)
    s = re.sub(r"\\\([\s\S]*?\\\)", " ", s)
    s = re.sub(r"\$\$[\s\S]*?\$\$", " ", s)
    # $...$ non-greedy (no nested $ in typical thesis)
    s = re.sub(r"\$[^$\n]+\$", " ", s)

    s = s + "\n" + "\n".join(caption_chunks)
    s = strip_latex_commands_preserve_args(s)

    # Remove leftover braces content? Often empty pairs
    s = re.sub(r"\{[^}]*\}", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s


def count_cjk_english_and_punct(s: str) -> tuple[int, int, int, int]:
    cjk = len(CJK_RE.findall(s))
    eng = len(ENG_RE.findall(s))
    punct = len(PUNCT_RE.findall(s))
    return cjk, eng, punct, cjk + eng + punct


def main() -> None:
    ap = argparse.ArgumentParser(description="Count CJK chars + English words in thesis chapters.")
    ap.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Project root (parent of chapters/)",
    )
    ap.add_argument("--chapters", default="1,2,3,4,5", help="Comma-separated chapter numbers")
    args = ap.parse_args()
    root: Path = args.root
    chs = [c.strip() for c in args.chapters.split(",") if c.strip()]

    total_cjk, total_eng, total_punct = 0, 0, 0
    rows = []
    for n in chs:
        path = root / "chapters" / f"{n}.tex"
        if not path.exists():
            print(f"Missing: {path}", file=sys.stderr)
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        clean = preprocess_chapter(raw)
        cjk, eng, punct, sub = count_cjk_english_and_punct(clean)
        total_cjk += cjk
        total_eng += eng
        total_punct += punct
        rows.append((n, path.name, cjk, eng, punct, sub))

    print("Chapter | file   | Chinese chars | English words | Punct | Subtotal (CJK+EN+Punct)")
    print("-" * 72)
    for n, name, cjk, eng, punct, sub in rows:
        print(f"  {n:>5} | {name:6} | {cjk:>13} | {eng:>13} | {punct:>6} | {sub:>17}")
    print("-" * 72)
    print(
        f"{'TOTAL':>7} |        | {total_cjk:>13} | {total_eng:>13} | {total_punct:>6} | {total_cjk + total_eng + total_punct:>17}"
    )


if __name__ == "__main__":
    main()
