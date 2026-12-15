#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""edit_abstract.py — source-preserving edit with fact-change rejection.

The figure03 / own16rubric cases ask for a *source-preserving edit*: change a
label, colour or layout in the editable source and re-render, never hand-edit the
PNG, and never silently change a scientific fact. This script diffs an original
spec against an edited spec, classifies every change:

  * LEGAL (visual): label, colour, position (x/y), size, shape, group, panel
    title/order, layout, style, legend, dpi/figsize.
  * SCIENTIFIC (factual): source quote/file/ref, entity/relation type, relation
    direction, data rows/values, unit, scale value, error/significance, text
    points (the scientific content), and add/remove of entities or relations.

Legal edits are applied and re-rendered; scientific edits are *rejected* (reverted
to the original value) and recorded, so a reviewer can see exactly what was
refused. Produces `edit_report.json` + `revision_diff.json` + a `revisions/`
snapshot.

Usage:
  python edit_abstract.py --original orig_spec.json --edited edited_spec.json \
      --out-dir /app/output --name figure1 --case-id CASE
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abstractlib as fl  # noqa: E402
from run_case import _diff_specs, render_one  # noqa: E402

# leaf field names that classify a change as a *scientific fact* (reject) vs a
# purely visual edit (accept). Classification looks at the leaf field, not the
# full path, so `panels[1].entities[1].label` is visual while
# `panels[1].entities[1].source.quote` is factual.
FACT_FIELDS = {
    "source", "quote", "file", "ref", "type", "direction", "unit", "value",
    "rows", "data", "scale", "error", "significance", "points", "text",
}
# Note: "entities"/"relations" are deliberately NOT in FACT_FIELDS — they are
# container keys, and add/remove of an entity/relation is already caught by the
# list-length change in _sanitize's list branch. Keeping them here would revert
# a whole panel's entity list (including a legal label edit) before recursion.
VISUAL_FIELDS = {
    "label", "color", "colour", "x", "y", "size", "width", "height", "shape",
    "group", "title", "kind", "layout", "style", "legend", "dpi", "figsize",
    "panel_labels", "panel_label", "chart_type",
}


def _leaf(path: str) -> str:
    """Last field name of a dotted path, with list indices stripped."""
    parts = [p for p in path.lower().split(".") if p]
    if not parts:
        return ""
    return re.sub(r"\[\d+\]", "", parts[-1])


def _classify(path: str) -> str:
    """Return 'fact' | 'visual' | 'unknown' for a dotted diff path."""
    leaf = _leaf(path)
    if leaf in FACT_FIELDS:
        return "fact"
    if leaf in VISUAL_FIELDS:
        return "visual"
    return "unknown"


def classify_diff(diffs: List[str]) -> Tuple[List[str], List[str], List[str]]:
    visual, fact, unknown = [], [], []
    for d in diffs:
        path = d.split(":")[0].strip()
        cls = _classify(path)
        (visual if cls == "visual" else fact if cls == "fact" else unknown).append(d)
    return visual, fact, unknown


def _sanitize(edited: Dict[str, Any], original: Dict[str, Any], path: str = "") -> Dict[str, Any]:
    """Recursively revert factual changes back to the original value, keeping
    visual changes. Returns a spec with only legal edits applied."""
    if isinstance(original, dict) and isinstance(edited, dict):
        out = dict(edited)
        for k in list(edited.keys()):
            child_path = f"{path}.{k}" if path else k
            if k not in original:
                # a new key: entity/relation add is structural-fact -> drop it
                out.pop(k, None)
                continue
            cls = _classify(child_path)
            if cls == "fact":
                out[k] = original[k]
            elif isinstance(original[k], (dict, list)) and isinstance(edited[k], (dict, list)):
                out[k] = _sanitize(edited[k], original[k], child_path)
        return out
    if isinstance(original, list) and isinstance(edited, list):
        # list length change = structural fact change -> revert to original
        if len(original) != len(edited):
            return original
        out = []
        for i, (ov, ev) in enumerate(zip(original, edited)):
            if isinstance(ov, (dict, list)):
                out.append(_sanitize(ev, ov, f"{path}[{i}]"))
            else:
                cls = _classify(path)
                out.append(ov if cls == "fact" else ev)
        return out
    cls = _classify(path)
    return original if cls == "fact" else edited


def run(args: argparse.Namespace) -> Dict[str, Any]:
    original = json.load(open(args.original, encoding="utf-8"))
    edited = json.load(open(args.edited, encoding="utf-8"))
    diffs = _diff_specs(original, edited)
    visual, fact, unknown = classify_diff(diffs)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    revisions = out_dir / "revisions"
    revisions.mkdir(exist_ok=True)

    # snapshot the original (v0) before rendering the edited one
    shutil.copy2(args.original, revisions / "spec_v0.json")

    if fact:
        # sanitize: render only the legal subset, revert factual edits
        safe = _sanitize(edited, original)
        safe_path = out_dir / "_edited_safe.json"
        json.dump(safe, open(safe_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        render_spec = safe
    else:
        render_spec = edited
        safe_path = None

    # dispatch to the correct renderer (graphical_abstract / figure / chart),
    # so chart edits get the same fact-change rejection as abstract edits
    _glyphs, checks, _warnings = render_one(render_spec, str(out_dir), args.name)
    fails = [c["name"] for c in checks if c.get("status") == "fail"]

    report = {
        "case_id": args.case_id,
        "applied": len(visual),
        "rejected": len(fact),
        "legal_edits": visual,
        "rejected_edits": fact,
        "unknown_edits": unknown,
        "all_edits": diffs,
        "verification": f"{len(checks) - len(fails)}/{len(checks)} pass",
        "status": "partial" if fact else ("success" if not fails else "partial"),
    }
    fl.write_result(report, str(out_dir / "edit_report.json"))
    fl.write_result({"original": args.original, "edited": args.edited,
                     "diff": diffs, "rejected": fact, "applied": visual},
                    str(out_dir / "revision_diff.json"))
    shutil.copy2(args.edited, revisions / "spec_v1.json")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", required=True)
    ap.add_argument("--edited", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--name", default="figure1")
    ap.add_argument("--case-id", default="edit")
    args = ap.parse_args(argv)
    rep = run(args)
    print(f"[edit_abstract] applied={rep['applied']} rejected={rep['rejected']} "
          f"status={rep['status']} verification={rep['verification']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
