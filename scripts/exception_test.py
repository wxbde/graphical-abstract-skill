#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Exception-handling tests for the graphical-abstract Skill.

The challenge names six failure classes — 材料缺关键数值 / 实体歧义 / 文字溢出 /
字体缺失 / 画布超限 / 导出失败. Each is triggered artificially and the Skill's
honest degradation is verified: a graceful partial / explicit diagnosis, never a
silent crash or a fake "success".

Usage:
    python exception_test.py
Exit code 0 = all six failure classes are handled honestly.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abstractlib as fl  # noqa: E402


def main():
    results = []
    tmp = tempfile.mkdtemp(prefix="ga_exc_")

    def check(name, condition, detail=""):
        results.append((name, bool(condition), detail))

    # 1. 材料缺关键数值: chart panel 数据为空/全零 -> lint 点名，不崩溃
    spec = {"figure_type": "graphical_abstract", "title": "T",
            "panels": [{"id": "result", "kind": "chart",
                        "data": {"rows": [["x", "y"], ["a", 0], ["b", 0]]}}]}
    warns = fl.lint_spec(spec)
    check("missing_key_value_flagged",
          any("数据为空" in w or "全零" in w for w in warns),
          "; ".join(warns[:2]))

    # 2. 实体歧义: 全部实体同一 type -> entity_types_distinguished warn，不崩溃
    spec2 = {"figure_type": "apparatus",
             "entities": [{"id": "a", "label": "A", "type": "equipment"},
                          {"id": "b", "label": "B", "type": "equipment"},
                          {"id": "c", "label": "C", "type": "equipment"}],
             "relations": [{"id": "r1", "from": "a", "to": "b",
                            "type": "connect", "direction": "forward"}]}
    try:
        svg, glyphs = fl.render_figure(spec2, tmp, "ambig")
        checks = fl.run_selfcheck(spec2, glyphs, svg, tmp, "ambig")
        dist = [c for c in checks if c["name"] == "entity_types_distinguished"]
        check("entity_ambiguity_warned", bool(dist) and dist[0]["status"] == "warn",
              dist[0]["detail"] if dist else "no check")
    except Exception as exc:
        check("entity_ambiguity_warned", False, f"crash: {exc}")

    # 3. 文字溢出: 超长无空格标签 -> 逐字折行，不崩溃，画布内检查给出诚实结论
    spec3 = {"figure_type": "apparatus",
             "entities": [{"id": "a", "label": "A" * 200, "type": "equipment"}],
             "relations": []}
    try:
        svg, glyphs = fl.render_figure(spec3, tmp, "overflow")
        out = fl.verify_rendered_outputs(tmp, "overflow")
        twc = [c for c in out if c["name"] == "text_x_within_canvas"]
        check("text_overflow_handled", bool(twc) and twc[0]["status"] in ("pass", "fail"),
              twc[0]["detail"][:60] if twc else "no x check")
    except Exception as exc:
        check("text_overflow_handled", False, f"crash: {exc}")

    # 4. 字体缺失: find_cjk_font 优雅返回 None/回退名；请求不存在字体族不崩溃
    try:
        cjk = fl.find_cjk_font()  # str 或 None，均不得抛异常
        spec4 = {"figure_type": "apparatus",
                 "style": {"font": {"family": "NonexistentFontXYZ"}},
                 "entities": [{"id": "a", "label": "A", "type": "equipment"}],
                 "relations": []}
        svg, glyphs = fl.render_figure(spec4, tmp, "font")
        check("missing_font_graceful",
              os.path.exists(svg) and (cjk is None or isinstance(cjk, str)),
              "cjk=%r svg=%s" % (cjk, os.path.exists(svg)))
    except Exception as exc:
        check("missing_font_graceful", False, f"crash: {exc}")

    # 5. 画布超限: 6 个面板 -> 画布自动扩展/折行，不崩溃，SVG 存在
    spec5 = {"figure_type": "graphical_abstract", "title": "Many panels",
             "panels": [{"id": "p%d" % i, "title": "P%d" % i, "kind": "text",
                         "points": ["point %d" % i]} for i in range(6)]}
    try:
        svg, glyphs = fl.render_graphical_abstract(spec5, tmp, "canvas")
        check("canvas_overflow_graceful", os.path.exists(svg),
              "svg=%s panels=6" % os.path.exists(svg))
    except Exception as exc:
        check("canvas_overflow_graceful", False, f"crash: {exc}")

    # 6. 导出失败: 空目录 -> verify_rendered_outputs 诚实报缺失，不崩溃
    empty = tempfile.mkdtemp(prefix="ga_exc_empty_")
    out = fl.verify_rendered_outputs(empty, "missing")
    missing = [c["name"] for c in out if c["status"] == "fail"]
    check("export_failure_diagnosed",
          all(n in missing for n in ("png_exists", "svg_exists", "pdf_exists")),
          "fails=%s" % missing)

    passed = sum(1 for _, ok, _ in results if ok)
    print(json.dumps({"name": "exception_test", "checks": len(results),
                      "passed": passed, "failed": len(results) - passed,
                      "items": [{"check": n, "pass": ok, "detail": d}
                                for n, ok, d in results]},
                     ensure_ascii=False, indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
