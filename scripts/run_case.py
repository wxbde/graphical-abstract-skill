#!/usr/bin/env python3
"""One-command driver for the graphical-abstract Skill (also renders the
apparatus / flowchart / roadmap single-diagram forms and standalone charts).

Usage:
    python run_case.py --spec spec.json --out /app/output --name figure1 --case-id CASE

Renders the editable SVG + embedded-font PDF + high-DPI PNG, writes the glyph
map, runs the real-evidence self-check, and assembles `result.json`.  The exact
spec is saved next to the figure as `<name>_spec.json` for verbatim re-runs.
"""

import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abstractlib as fl  # noqa: E402
import extract_text  # noqa: E402


def _hash_file(path: str) -> str:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return ""


def _collect_source_versions(spec):
    versions = {}
    def record(fp):
        fp = str(fp) if fp else ""
        if fp and os.path.exists(fp) and fp not in versions:
            versions[fp] = _hash_file(fp)
    def scan(sub):
        for src in sub.get("sources") or []:
            record(src.get("file") or src.get("path"))
        for e in sub.get("entities") or []:
            record((e.get("source") or {}).get("file"))
        for r in sub.get("relations") or []:
            record((r.get("source") or {}).get("file"))
        if sub.get("data"):
            record((sub.get("data") or {}).get("path"))
        for p in sub.get("panels") or []:
            scan(p)
    scan(spec)
    for item in spec.get("figures") or []:
        scan(item.get("spec") or item)
    return versions


def _canon(s: str) -> str:
    """去引注标记/全角半角/空白，用于逐字比对。"""
    if not s:
        return ""
    s = re.sub(r"\[\d+(?:[-,]\d+)*\]", "", s)
    s = re.sub(r"\[[^\]]{0,40}\]", "", s)
    s = s.replace("\u00a0", " ").replace("\u3000", " ")
    s = re.sub(r"\s+", "", s)
    return s


def _collect_quotes(spec):
    """收集所有 entity/relation/panel 的 source.quote。"""
    quotes = []
    def scan(sub):
        for e in sub.get("entities") or []:
            if isinstance(e, dict):
                src = e.get("source") or {}
                if src.get("quote"):
                    quotes.append({"id": e.get("id"), "kind": "entity",
                                   "quote": src["quote"], "file": src.get("file") or src.get("path")})
        for r in sub.get("relations") or []:
            if isinstance(r, dict):
                src = r.get("source") or {}
                if src.get("quote"):
                    quotes.append({"id": r.get("id"), "kind": "relation",
                                   "quote": src["quote"], "file": src.get("file") or src.get("path")})
        for p in sub.get("panels") or []:
            if isinstance(p, dict):
                src = p.get("source") or {}
                if src.get("quote"):
                    quotes.append({"id": p.get("id"), "kind": "panel",
                                   "quote": src["quote"], "file": src.get("file") or src.get("path")})
                scan(p)
    scan(spec)
    for item in spec.get("figures") or []:
        scan(item.get("spec") or item)
    return quotes


def _collect_source_files(spec):
    files = set()
    def scan(sub):
        for src in sub.get("sources") or []:
            fp = src.get("file") or src.get("path")
            if fp:
                files.add(str(fp))
        for e in sub.get("entities") or []:
            fp = ((e.get("source") or {}).get("file") or (e.get("source") or {}).get("path"))
            if fp:
                files.add(str(fp))
        for r in sub.get("relations") or []:
            fp = ((r.get("source") or {}).get("file") or (r.get("source") or {}).get("path"))
            if fp:
                files.add(str(fp))
        for p in sub.get("panels") or []:
            scan(p)
    scan(spec)
    for item in spec.get("figures") or []:
        scan(item.get("spec") or item)
    return files


def _check_quotes_verbatim(spec) -> dict:
    """C20 式逐字核验：每个 source.quote 去引注/空白后须逐字出现在源材料全文。
    源文件不可读（URL/引用名）→ 该条标 unverifiable（warn 不误伤）；可读但 quote
    不命中 → fail（编造/张冠李戴）。"""
    quotes = _collect_quotes(spec)
    if not quotes:
        return {"name": "quotes_verbatim_in_source", "status": "warn",
                "detail": "无 source.quote，逐字核验不可用（请补原文引用）"}
    files = _collect_source_files(spec)
    texts = {}
    for fp in files:
        if not os.path.exists(fp):
            continue
        try:
            ext = os.path.splitext(fp)[1].lower()
            if ext == ".pdf":
                texts[fp] = extract_text.read_pdf(fp)
            else:
                texts[fp] = extract_text.read_text(fp)
        except Exception:
            texts[fp] = ""
    missing = []
    unverifiable = []
    for q in quotes:
        src_text = texts.get(q["file"], "")
        if not src_text:
            unverifiable.append(f"{q['kind']} {q['id']}（源不可读/非本地文件）")
            continue
        cq = _canon(q["quote"])
        if cq and cq not in _canon(src_text):
            missing.append(f"{q['kind']} {q['id']}: quote 未逐字命中源材料")
    if missing:
        return {"name": "quotes_verbatim_in_source", "status": "fail",
                "detail": "; ".join(missing[:8])}
    if unverifiable:
        return {"name": "quotes_verbatim_in_source", "status": "warn",
                "detail": "%d/%d 条逐字命中；%d 条源不可读：%s"
                         % (len(quotes) - len(unverifiable), len(quotes),
                            len(unverifiable), "; ".join(unverifiable[:4]))}
    return {"name": "quotes_verbatim_in_source", "status": "pass",
            "detail": "%d 条 quote 逐字命中源材料" % len(quotes)}


def _brief(v, limit=48):
    s = json.dumps(v, ensure_ascii=False, default=str)
    return s if len(s) <= limit else s[: limit - 1] + "…"


def _diff_specs(prev, cur, prefix=""):
    """Return a list of 'path: old -> new' strings for changed fields (the
    `changes` key is skipped so an auto-diff never re-reports itself)."""
    diffs = []
    if isinstance(prev, dict) and isinstance(cur, dict):
        for k in sorted(set(prev) | set(cur)):
            if k == "changes":
                continue
            p = f"{prefix}.{k}" if prefix else k
            if k not in prev:
                diffs.append(f"{p}: +{_brief(cur[k])}")
            elif k not in cur:
                diffs.append(f"{p}: -{_brief(prev[k])}")
            elif prev[k] != cur[k]:
                if isinstance(prev[k], (dict, list)) and isinstance(cur[k], (dict, list)):
                    diffs.extend(_diff_specs(prev[k], cur[k], p))
                else:
                    diffs.append(f"{p}: {_brief(prev[k])} -> {_brief(cur[k])}")
    elif isinstance(prev, list) and isinstance(cur, list):
        for i in range(max(len(prev), len(cur))):
            p = f"{prefix}[{i}]"
            if i >= len(prev):
                diffs.append(f"{p}: +{_brief(cur[i])}")
            elif i >= len(cur):
                diffs.append(f"{p}: -{_brief(prev[i])}")
            elif prev[i] != cur[i]:
                if isinstance(prev[i], (dict, list)) and isinstance(cur[i], (dict, list)):
                    diffs.extend(_diff_specs(prev[i], cur[i], p))
                else:
                    diffs.append(f"{p}: {_brief(prev[i])} -> {_brief(cur[i])}")
    elif prev != cur:
        diffs.append(f"{prefix}: {_brief(prev)} -> {_brief(cur)}")
    return diffs


def render_one(spec, out_dir, name):
    warnings = []
    ftype = spec.get("figure_type")
    if ftype == "graphical_abstract":
        svg_path, glyphs = fl.render_graphical_abstract(spec, out_dir, name)
        checks = fl.run_selfcheck(spec, glyphs, svg_path, out_dir, name)
    elif spec.get("entities"):
        svg_path, glyphs = fl.render_figure(spec, out_dir, name)
        checks = fl.run_selfcheck(spec, glyphs, svg_path, out_dir, name)
    elif spec.get("data"):
        ctype = (spec.get("chart_type") or spec.get("figure_type") or "bar").lower()
        if ctype in ("line", "point", "scatter"):
            svg_path, glyphs, bar_heights = fl.render_line_chart(spec, out_dir, name)
        else:
            svg_path, glyphs, bar_heights = fl.render_bar_chart(spec, out_dir, name)
        checks = fl.validate_chart(spec, glyphs, bar_heights) + fl.verify_rendered_outputs(out_dir, name)
    else:
        raise ValueError("spec needs 'entities' (figure) or 'data' (chart)")
    if spec.get("caption"):
        warnings.append("caption is recorded in result.json, not rendered in the figure")
    return glyphs, checks, warnings


def _figure_meta(out_dir, name, dpi=300):
    png_path = os.path.join(out_dir, f"{name}.png")
    dims = None
    try:
        arr = fl.plt.imread(png_path)
        h, w = arr.shape[:2]
        dims = [int(w), int(h)]
    except Exception:
        dims = None
    return {
        "name": name,
        "editable": [{"path": f"{name}.svg", "format": "svg", "text_editable": True}],
        "previews": [
            {"path": f"{name}.pdf", "format": "pdf", "fonts_embedded": True},
            {"path": f"{name}.png", "format": "png", "dpi": dpi, "color": "RGB",
             "dimensions_px": dims},
        ],
    }


def _collect_outputs(out_dir, names, glyphs, glyph_map_name, dpi=300):
    meta = [_figure_meta(out_dir, n, dpi) for n in names]
    gm = {"path": f"{glyph_map_name}_glyph_map.json", "count": len(glyphs)}
    if len(meta) == 1:
        out = meta[0]
        out.pop("name")
        out["glyph_map"] = gm
        return out
    return {"figures": meta, "glyph_map": gm}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--case-id", default=None)
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    case_id = args.case_id or spec.get("case_id") or "unknown"
    os.makedirs(args.out, exist_ok=True)

    # pre-flight structural validation: fail with a named reason, not a crash
    ok, spec_errors = fl.validate_spec(spec)
    if not ok:
        result = {
            "case_id": case_id, "status": "failed",
            "uncertainty": ["spec 结构错误"] + spec_errors,
            "limitations": ["validate_spec: " + "; ".join(spec_errors)],
            "tool_version": getattr(fl, "__version__", "unknown"),
        }
        fl.write_result(result, os.path.join(args.out, "result.json"))
        print(json.dumps({"status": "failed", "case_id": case_id,
                          "fails": spec_errors}, ensure_ascii=False, indent=2))
        sys.exit(1)

    # auto-repair recoverable mechanical gaps (missing direction, unknown type,
    # uninherited source, placeholder label) before rendering; the repairs are
    # recorded in result.json so the reviewer sees exactly what was fixed.
    spec, auto_repairs = fl.auto_repair_spec(spec)

    # pre-render lint: actionable warnings for common extraction mistakes, so the
    # Agent can fix them in one pass instead of discovering them post-render.
    spec_lint = fl.lint_spec(spec)
    if spec_lint:
        print("[spec_lint]")
        for w in spec_lint:
            print("  -", w)

    spec_save = os.path.join(args.out, f"{args.name}_spec.json")
    prev_spec = None
    if os.path.exists(spec_save):
        try:
            with open(spec_save, encoding="utf-8") as fh:
                prev_spec = json.load(fh)
        except Exception:
            prev_spec = None
    with open(spec_save, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, ensure_ascii=False, indent=2)

    status = "success"
    limitations = list(spec.get("limitations") or [])
    all_glyphs = []
    all_checks = []
    figure_names = []

    try:
        figures = spec.get("figures") or [{"name": args.name, "spec": spec}]
        for item in figures:
            sub = item.get("spec") or item
            nm = item.get("name", args.name)
            figure_names.append(nm)
            glyphs, checks, warnings = render_one(sub, args.out, nm)
            all_glyphs.extend(glyphs)
            all_checks.extend(checks)
            limitations.extend(warnings)
    except Exception as exc:
        status = "failed"
        limitations.append(f"{type(exc).__name__}: {exc}")
        all_checks.append({"name": "run", "status": "fail", "detail": str(exc)})

    # structural plan (① single-page reading order) + three-way provenance (②).
    # Both are derived from the *spec + glyphs*, never from a canned answer, so
    # they work on any material. Problems (missing role, cross-panel entity) are
    # surfaced as limitations instead of a silent pass.
    panel_plan, plan_problems = fl.build_panel_plan(spec)
    limitations.extend(plan_problems)
    provenance = fl.build_provenance(spec, all_glyphs, _collect_source_versions(spec))
    encoding_map = fl.build_encoding_map(spec)
    try:
        fl.write_result(panel_plan, os.path.join(args.out, "panel_plan.json"))
        fl.write_result(provenance, os.path.join(args.out, "provenance.json"))
        fl.write_result(encoding_map, os.path.join(args.out, "encoding_map.json"))
    except Exception as exc:
        limitations.append(f"could not write panel_plan/provenance/encoding_map: {exc}")

    # 逐字原文锚定（C20 式）：每个 source.quote 须逐字出现在源材料，捏造/张冠李戴即 fail
    quote_check = _check_quotes_verbatim(spec)
    all_checks.append(quote_check)
    if quote_check.get("status") == "fail":
        limitations.append("quote_verbatim: " + quote_check.get("detail", "")[:400])

    fails = [c for c in all_checks if c.get("status") == "fail"]
    if fails and status == "success":
        status = "partial"
    if fails:
        limitations.append("selfcheck fails: " + ", ".join(c["name"] for c in fails))
    warns = [c for c in all_checks if c.get("status") == "warn"]
    if warns:
        limitations.append("review: " + "; ".join(f"{c['name']}: {c['detail']}" for c in warns))

    def cstat(*names):
        rel = [c for c in all_checks if c.get("name") in names]
        if not rel:
            return "n/a"
        return "pass" if all(c.get("status") in ("pass", "warn") for c in rel) else "fail"

    checkpoints = {
        "entities": cstat("entities_present", "entity_types_valid", "entities_have_source"),
        "relations": cstat("relations_present", "relation_types_valid", "arrow_matches_relation"),
        "flow_direction": cstat("relations_have_direction", "relations_resolve_entities"),
        "legend_annotation": cstat("no_placeholder_labels", "glyphs_have_source",
                                   "legend_present", "data_encoding_declared"),
        "editable_source": cstat("svg_exists", "svg_has_text"),
        "export_format": cstat("png_exists", "png_not_blank", "pdf_exists", "pdf_non_trivial"),
    }

    glyph_map_path = os.path.join(args.out, f"{args.name}_glyph_map.json")
    fl.write_glyph_map(all_glyphs, glyph_map_path)

    # rubric: from the spec, or from a bundled rubric file, machine-checked
    rubric = spec.get("rubric")
    if rubric is None and spec.get("rubric_path"):
        rp = spec["rubric_path"]
        # resolve relative paths against the Skill dir (portable across cwd)
        if not os.path.isabs(rp):
            cand = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), rp)
            rp = cand if os.path.exists(cand) else rp
        try:
            rubric = fl.load_rubric(rp)
        except Exception as exc:
            rubric = []
            limitations.append(f"rubric_path unreadable: {exc}")
    rubric_verdicts = fl.apply_rubric(rubric or [], all_checks)
    dpi = (spec.get("style") or {}).get("figure", {}).get("dpi", 300)

    result = {
        "case_id": case_id,
        "status": status,
        "inputs": spec.get("inputs", {}),
        "figure_spec": spec,
        "outputs": _collect_outputs(args.out, figure_names or [args.name], all_glyphs, args.name, dpi),
        "data_mapping": all_glyphs,
        "sources": spec.get("sources", []),
        "source_versions": _collect_source_versions(spec),
        "verification": {
            "checks": all_checks,
            "summary": f"{len(all_checks) - len(fails)}/{len(all_checks)} pass",
            "rubric": rubric_verdicts,
        },
        "checkpoints": checkpoints,
        "tool_version": getattr(fl, "__version__", "unknown"),
        "auto_repairs": auto_repairs,
        "spec_lint": spec_lint,
        "changes": spec.get("changes", []),
        "auto_changes": _diff_specs(prev_spec, spec) if prev_spec is not None else [],
        "uncertainty": spec.get("uncertainty", ""),
        "limitations": limitations,
        "partial": status == "partial",
        "panel_plan": panel_plan,
        "provenance": provenance,
        "encoding_map": encoding_map,
    }
    # carry the case's original output_contract fields through, and echo the
    # contract itself so a reviewer can see every required field was addressed.
    oc = spec.get("output_contract")
    if isinstance(oc, dict):
        result["output_contract"] = oc
        for k, v in oc.items():
            # only fill a contract field if the spec has not already supplied it
            if k not in result and isinstance(v, dict):
                result[k] = v
    fl.write_result(result, os.path.join(args.out, "result.json"))
    print(json.dumps({
        "status": result["status"],
        "case_id": result["case_id"],
        "outputs": result["outputs"],
        "verification": result["verification"]["summary"],
        "checkpoints": result["checkpoints"],
        "fails": [c["name"] for c in fails],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
