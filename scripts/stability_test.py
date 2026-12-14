#!/usr/bin/env python3
"""Determinism + input-order-stability test for the graphical-abstract Skill.

Two guarantees (⑤ in the rubric):
  1. Same spec rendered twice -> byte-identical SVG/PNG/PDF (structure diff = 0).
  2. Shuffling the *order* of panels / entities / relations / source rows does not
     change the extracted structure (same nodes, edges, encodings — order-free).

Usage:
    python stability_test.py --spec spec.json [--spec2 spec2.json ...]

With no --spec, it tests the bundled golden case. Exit code 0 = stable, 1 = drift.
"""
import argparse
import copy
import hashlib
import json
import os
import random
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abstractlib as fl  # noqa: E402

GOLDEN = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "..", "examples", "golden", "jakstat_abstract.json")


def _render(spec, out_dir):
    fl.render_graphical_abstract(spec, out_dir, "figure1")
    return fl._GLYPHS


def _file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _structure_signature(glyphs):
    """Order-free fingerprint of the figure: the sorted set of entity nodes,
    relation edges and numeric values with their encodings."""
    ent = sorted((g.get("glyph_id"), g.get("label"), g.get("type")) for g in glyphs
                 if g.get("kind") == "entity")
    rel = sorted((g.get("glyph_id"), g.get("from"), g.get("to"), g.get("type"),
                  g.get("direction")) for g in glyphs if g.get("kind") == "relation")
    val = sorted((str(g.get("series")), str((g.get("encoding") or {}).get("value")))
                 for g in glyphs if g.get("kind") in ("bar", "point"))
    return hashlib.sha256(json.dumps([ent, rel, val], sort_keys=True).encode()).hexdigest()


def _shuffle(spec, seed=20261214):
    """Shuffle the *order* of every list whose order should not matter:
    panels, entities, relations, and (top-level) sources. Preserve content."""
    rng = random.Random(seed)
    s = copy.deepcopy(spec)
    if isinstance(s.get("panels"), list):
        rng.shuffle(s["panels"])
        for p in s["panels"]:
            for k in ("entities", "relations", "points"):
                if isinstance(p.get(k), list):
                    rng.shuffle(p[k])
    for k in ("entities", "relations", "sources"):
        if isinstance(s.get(k), list):
            rng.shuffle(s[k])
    return s


def run(spec_path):
    spec = json.load(open(spec_path, encoding="utf-8"))
    base = os.path.join(tempfile.mkdtemp(prefix="stab_"), "base")
    os.makedirs(base, exist_ok=True)
    glyphs_a = _render(copy.deepcopy(spec), base)

    # 1. determinism
    base2 = os.path.join(base, "_again")
    os.makedirs(base2, exist_ok=True)
    _render(copy.deepcopy(spec), base2)
    byte_identical = all(_file_sha(os.path.join(base, f)) == _file_sha(os.path.join(base2, f))
                         for f in ("figure1.svg", "figure1.png", "figure1.pdf"))

    # 2. order-free structure under shuffled input
    noisy = _shuffle(spec)
    noisy_dir = os.path.join(base, "_noisy")
    os.makedirs(noisy_dir, exist_ok=True)
    glyphs_b = _render(noisy, noisy_dir)
    same_structure = _structure_signature(glyphs_a) == _structure_signature(glyphs_b)

    return {"spec": os.path.basename(spec_path),
            "byte_identical": byte_identical,
            "structure_stable_under_shuffle": same_structure,
            "n_entities": sum(1 for g in glyphs_a if g.get("kind") == "entity"),
            "n_relations": sum(1 for g in glyphs_a if g.get("kind") == "relation")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", action="append", default=[])
    ap.add_argument("--json", action="store_true", help="print a single JSON report")
    args = ap.parse_args()
    specs = args.spec or [GOLDEN]
    rows = [run(sp) for sp in specs]
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{r['spec']}: byte_identical={r['byte_identical']} "
                  f"structure_stable={r['structure_stable_under_shuffle']} "
                  f"(entities={r['n_entities']} relations={r['n_relations']})")
    ok = all(r["byte_identical"] and r["structure_stable_under_shuffle"] for r in rows)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
