#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_text.py — read the case material into plain text for the Agent.

The graphical-abstract extraction is a semantic task (which entities, which
causal relations, which numbers), so it stays with the LLM; this helper only
removes the mechanical step of getting the text out of a PDF/txt/md. It uses
`pdftotext` when present, and falls back to a raw text read otherwise.

Usage:
  python extract_text.py --input /input/paper.pdf [--out work/paper.txt]
"""
import argparse
import os
import subprocess
import sys


def read_pdf(path: str) -> str:
    for tool in ("pdftotext", "pdf-text-tool"):
        try:
            proc = subprocess.run([tool, path, "-"], capture_output=True, text=True,
                                  timeout=120, check=False)
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return ""


def read_text(path: str) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            with open(path, encoding=enc) as fh:
                return fh.read()
        except (UnicodeDecodeError, OSError):
            continue
    return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    src = args.input
    ext = os.path.splitext(src)[1].lower()
    text = read_pdf(src) if ext == ".pdf" else read_text(src)
    if not text.strip():
        print(f"[extract_text] 未能从 {src} 提取文本（PDF 需 pdftotext）", file=sys.stderr)
        return 1
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"[extract_text] {src} -> {args.out} ({len(text)} chars, "
              f"{text.count(chr(10)) + 1} lines)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
