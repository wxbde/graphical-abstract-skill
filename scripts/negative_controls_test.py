#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Negative-control test for the graphical-abstract Skill.

Every machine-verifiable gate must have a proven-fail counterexample: if the
control passes, the gate is not actually catching the mistake. This script is a
self-contained evidence file (no network, no hidden data).

Usage:
    python negative_controls_test.py
Exit code 0 = all controls behave as expected.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_case as rc  # noqa: E402


def _local_source(tmp, text):
    p = os.path.join(tmp, "paper.txt")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def _spec(src_path, quote_egfr="EGFR activates RAS", quote_val="The value is 3.7"):
    return {
        "figure_type": "graphical_abstract",
        "panels": [{
            "id": "m", "kind": "diagram",
            "entities": [
                {"id": "egfr", "label": "EGFR", "type": "protein",
                 "source": {"file": src_path, "quote": quote_egfr}},
                {"id": "ras", "label": "RAS", "type": "protein",
                 "source": {"file": src_path, "quote": quote_val}},
            ],
            "relations": [
                {"id": "r1", "from": "egfr", "to": "ras", "type": "activation",
                 "direction": "forward", "source": {"file": src_path, "quote": "EGFR activates RAS"}},
            ],
        }],
        "sources": [{"path": src_path, "role": "primary"}],
    }


def main():
    failures = []
    checks = 0
    tmp = tempfile.mkdtemp(prefix="ga_neg_")
    src = _local_source(tmp, "EGFR activates RAS. The value is 3.7 percent.")

    # 1. verbatim quote -> pass
    r = rc._check_quotes_verbatim(_spec(src))
    checks += 1
    if r["status"] != "pass":
        failures.append("verbatim quotes should pass, got %s" % r["status"])

    # 2. fabricated quote (source readable, quote not in material) -> fail
    r2 = rc._check_quotes_verbatim(_spec(src, quote_val="NOT IN THE PAPER XYZ"))
    checks += 1
    if r2["status"] != "fail":
        failures.append("fabricated quote should fail, got %s" % r2["status"])

    # 3. citation-bracket / whitespace normalization does not break verbatim match
    src2 = _local_source(tmp, "EGFR activates RAS [12,13]. The value is 3.7.")
    r3 = rc._check_quotes_verbatim(_spec(src2, quote_val="The value is  3.7"))
    checks += 1
    if r3["status"] != "pass":
        failures.append("bracket/whitespace-normalised quote should pass, got %s" % r3["status"])

    # 4. no quote at all -> warn (unverifiable, not a silent pass)
    spec4 = {"figure_type": "chart", "data": {"rows": [["x", "y"], [1, 2]]}}
    r4 = rc._check_quotes_verbatim(spec4)
    checks += 1
    if r4["status"] not in ("warn", "fail"):
        failures.append("missing quotes should be warn/fail, got %s" % r4["status"])

    # 5. non-local source reference (URL/name only) -> warn, never false-fail
    spec5 = _spec("PMC1483830")
    r5 = rc._check_quotes_verbatim(spec5)
    checks += 1
    if r5["status"] == "fail":
        failures.append("unreadable source should not false-fail, got fail")

    # 6-9. source-preserving edit red-line: visual edit applied, fact edit reverted
    import edit_abstract as ea
    orig = {"figure_type": "graphical_abstract", "panels": [{
        "id": "m", "kind": "diagram",
        "entities": [{"id": "a", "label": "A", "type": "protein",
                      "source": {"file": src, "quote": "EGFR activates RAS"}}],
        "relations": [{"id": "r1", "from": "a", "to": "b", "type": "activation",
                       "direction": "forward"}],
    }]}

    # 6. label change -> visual, applied (was over-blocked before the fix)
    ed = json.loads(json.dumps(orig)); ed["panels"][0]["entities"][0]["label"] = "A2"
    safe = ea._sanitize(ed, orig)
    checks += 1
    if safe["panels"][0]["entities"][0]["label"] != "A2":
        failures.append("edit: visual label edit should be applied")

    # 7. entity type change -> fact, reverted
    ed = json.loads(json.dumps(orig)); ed["panels"][0]["entities"][0]["type"] = "molecule"
    safe = ea._sanitize(ed, orig)
    checks += 1
    if safe["panels"][0]["entities"][0]["type"] != "protein":
        failures.append("edit: entity type edit should be reverted")

    # 8. relation direction change -> fact, reverted
    ed = json.loads(json.dumps(orig)); ed["panels"][0]["relations"][0]["direction"] = "backward"
    safe = ea._sanitize(ed, orig)
    checks += 1
    if safe["panels"][0]["relations"][0]["direction"] != "forward":
        failures.append("edit: relation direction edit should be reverted")

    # 9. add entity (list length change) -> fact, reverted
    ed = json.loads(json.dumps(orig))
    ed["panels"][0]["entities"].append({"id": "c", "label": "C", "type": "protein"})
    safe = ea._sanitize(ed, orig)
    checks += 1
    if len(safe["panels"][0]["entities"]) != len(orig["panels"][0]["entities"]):
        failures.append("edit: adding an entity should be reverted")

    # 10-12. own16rubric: 16 points -> 11 machine-checkable (pass), 5 judgement (review)
    import abstractlib as fl
    rub_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates", "rubric16.json")
    rub = fl.load_rubric(rub_path)
    checks += 1
    if len(rub) != 16:
        failures.append("rubric: should have 16 points, got %d" % len(rub))
    names = set()
    for p in rub:
        names.update(n.strip() for n in p.get("machine_check", "").split(",") if n.strip())
    synthetic = [{"name": n, "status": "pass"} for n in sorted(names)]
    verdicts = fl.apply_rubric(rub, synthetic)
    vmap = {p["id"]: p.get("verdict") for p in verdicts}
    machine = [p for p in rub if p.get("machine_check") and not p.get("judgement")]
    checks += 1
    if any(vmap[p["id"]] != "pass" for p in machine):
        failures.append("rubric: machine-checkable points should map to pass")
    judge = [p for p in rub if p.get("judgement")]
    checks += 1
    if any(vmap[p["id"]] != "review" for p in judge):
        failures.append("rubric: judgement points should stay review")

    result = {"name": "negative_controls_test", "checks": checks,
              "passed": checks - len(failures), "failed": len(failures),
              "failures": failures}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
