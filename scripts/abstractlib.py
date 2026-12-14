"""Graphical abstract (科研图形摘要) figure library.

Turns a structured `spec` into an editable SVG (text as <text>), an embedded-font
PDF, a high-DPI PNG, a glyph map linking every node/edge/bar/point back to its
source, and a real-evidence validation layer.

The single source of truth is a `spec` dict (see SKILL.md Step 1). Four figure
kinds are supported, chosen by `figure_type`:

  * "graphical_abstract" — a single-page composite: title + panels (question →
    method → result → conclusion) in reading order; each panel is a mini diagram
    (biological / scientific entities + causal / spatial relations), a bar chart
    (source data), or text key points.
  * "apparatus"  — equipment / instrument / component / material nodes,
                   connect / flow / split / merge / recycle / waste relations,
                   laid out left-to-right along the material path.
  * "flowchart"  — numbered step nodes, sequence / branch / loop relations,
                   laid out top-to-bottom with step numbers.
  * "roadmap"    — stage / milestone / method / target / input-output nodes,
                   dependency / sequence relations, stages left-to-right.
  * "chart"      — bar / line / scatter from tabular source data (reused).

Every glyph carries a `source` (file + quote) or an explicit inferred marker.
"""

import json
import os
import re
import textwrap
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.patches import (Rectangle, FancyBboxPatch, Ellipse, Circle,
                                RegularPolygon, FancyArrowPatch, Polygon)  # noqa: E402

__version__ = "1.21.0"

# --------------------------------------------------------------------------- #
# Semantic tables
# --------------------------------------------------------------------------- #

# entity kind -> shape + fill + stroke + italic + legend gloss
ENTITY_TYPES: Dict[str, Dict[str, Any]] = {
    "equipment":   {"shape": "rounded_rect", "fill": "#eaf2fb", "stroke": "#2c5f8a",
                    "italic": False, "gloss": "equipment"},
    "instrument":  {"shape": "rect",         "fill": "#eafaf1", "stroke": "#1e8449",
                    "italic": False, "gloss": "instrument"},
    "component":   {"shape": "circle",       "fill": "#fef9e7", "stroke": "#b7950b",
                    "italic": False, "gloss": "component"},
    "material":    {"shape": "ellipse",      "fill": "#fdeaea", "stroke": "#b03a2e",
                    "italic": False, "gloss": "material"},
    "waste":       {"shape": "ellipse",      "fill": "#f2f3f4", "stroke": "#5d6d7e",
                    "italic": False, "gloss": "waste"},
    "energy":      {"shape": "ellipse",      "fill": "#fef9e7", "stroke": "#b7950b",
                    "italic": False, "gloss": "energy"},
    "stage":       {"shape": "rounded_rect", "fill": "#f5eef8", "stroke": "#6c3483",
                    "italic": False, "gloss": "stage"},
    "milestone":   {"shape": "diamond",      "fill": "#fdf2e9", "stroke": "#a04000",
                    "italic": False, "gloss": "milestone"},
    "method":      {"shape": "rect",         "fill": "#eafaf1", "stroke": "#117864",
                    "italic": False, "gloss": "method"},
    "target":      {"shape": "ellipse",      "fill": "#fdeaea", "stroke": "#b03a2e",
                    "italic": False, "gloss": "target"},
    "input":       {"shape": "parallelogram", "fill": "#fef9e7", "stroke": "#b7950b",
                    "italic": False, "gloss": "input"},
    "output":      {"shape": "parallelogram", "fill": "#fef9e7", "stroke": "#b7950b",
                    "italic": False, "gloss": "output"},
    "decision":    {"shape": "diamond",      "fill": "#fdf2e9", "stroke": "#a04000",
                    "italic": False, "gloss": "decision"},
    "step":        {"shape": "rounded_rect", "fill": "#eaf2fb", "stroke": "#2c5f8a",
                    "italic": False, "gloss": "step"},
    # biological / scientific entities for graphical abstracts
    "molecule":    {"shape": "hexagon",      "fill": "#fdeef4", "stroke": "#7d3c98",
                    "italic": False, "gloss": "molecule"},
    "protein":     {"shape": "rounded_rect", "fill": "#eaf2fb", "stroke": "#154360",
                    "italic": False, "gloss": "protein"},
    "gene":        {"shape": "rounded_rect", "fill": "#e8f8f5", "stroke": "#148f77",
                    "italic": False, "gloss": "gene"},
    "cell":        {"shape": "ellipse",      "fill": "#eafaf1", "stroke": "#1e8449",
                    "italic": False, "gloss": "cell"},
    "tissue":      {"shape": "rounded_rect", "fill": "#fef9e7", "stroke": "#b7950b",
                    "italic": False, "gloss": "tissue"},
    "organelle":   {"shape": "circle",       "fill": "#fdf2e9", "stroke": "#ca6f1e",
                    "italic": False, "gloss": "organelle"},
    "receptor":    {"shape": "circle",       "fill": "#fdeaea", "stroke": "#7b241c",
                    "italic": False, "gloss": "receptor"},
    "ligand":      {"shape": "circle",       "fill": "#fef9e7", "stroke": "#d4ac0d",
                    "italic": False, "gloss": "ligand"},
    "device":      {"shape": "rect",         "fill": "#eafaf1", "stroke": "#1e8449",
                    "italic": False, "gloss": "device"},
    "sample":      {"shape": "ellipse",      "fill": "#fdeaea", "stroke": "#7b241c",
                    "italic": False, "gloss": "sample"},
    "phenotype":   {"shape": "diamond",      "fill": "#fdf2e9", "stroke": "#a04000",
                    "italic": False, "gloss": "phenotype"},
    "process":     {"shape": "hexagon",      "fill": "#f5eef8", "stroke": "#85929e",
                    "italic": False, "gloss": "process"},
}

# relation kind -> endpoint + linestyle + gloss (endpoint: arrow/tbar/none)
RELATION_TYPES: Dict[str, Dict[str, str]] = {
    "connect":    {"endpoint": "none",  "linestyle": "solid",  "gloss": "connects"},
    "flow":       {"endpoint": "arrow", "linestyle": "solid",  "gloss": "flows to"},
    "split":      {"endpoint": "arrow", "linestyle": "solid",  "gloss": "splits"},
    "merge":      {"endpoint": "arrow", "linestyle": "solid",  "gloss": "merges"},
    "recycle":    {"endpoint": "arrow", "linestyle": "dashed", "gloss": "recycles"},
    "waste_out":  {"endpoint": "arrow", "linestyle": "solid",  "gloss": "discharges"},
    "sequence":   {"endpoint": "arrow", "linestyle": "solid",  "gloss": "then"},
    "branch":     {"endpoint": "arrow", "linestyle": "solid",  "gloss": "branches"},
    "loop":       {"endpoint": "arrow", "linestyle": "dashed", "gloss": "loops"},
    "dependency": {"endpoint": "arrow", "linestyle": "dashed", "gloss": "depends"},
    "signal":     {"endpoint": "arrow", "linestyle": "dotted", "gloss": "signals"},
    "unknown":    {"endpoint": "arrow", "linestyle": "dashed", "gloss": "uncertain"},
    # causal / spatial / molecular relations for graphical abstracts
    "activation":   {"endpoint": "arrow", "linestyle": "solid",  "gloss": "activates"},
    "inhibition":   {"endpoint": "tbar",  "linestyle": "solid",  "gloss": "inhibits"},
    "binding":      {"endpoint": "none",  "linestyle": "solid",  "gloss": "binds"},
    "interaction":  {"endpoint": "arrow", "linestyle": "dotted", "gloss": "interacts"},
    "transport":    {"endpoint": "arrow", "linestyle": "solid",  "gloss": "transports"},
    "catalysis":    {"endpoint": "arrow", "linestyle": "solid",  "gloss": "catalyzes"},
    "regulation":   {"endpoint": "arrow", "linestyle": "dashed", "gloss": "regulates"},
    "transformation": {"endpoint": "arrow", "linestyle": "solid", "gloss": "converts"},
    "localization": {"endpoint": "arrow", "linestyle": "dashed", "gloss": "localizes"},
}

# group field name per figure kind (compartments-like grouping)
GROUP_KEY = {"apparatus": "zones", "flowchart": "phases", "roadmap": "stages",
             "graphical_abstract": "panels"}

# Chinese legend glosses: used automatically when the figure text is Chinese
GLOSS_ZH: Dict[str, str] = {
    # relation glosses
    "connects": "连接", "flows to": "流向", "splits": "分流", "merges": "汇合",
    "recycles": "循环", "discharges": "排放", "then": "随后", "branches": "分支",
    "loops": "循环", "depends": "依赖", "signals": "信号", "uncertain": "不确定",
    "activates": "激活", "inhibits": "抑制", "binds": "结合", "interacts": "相互作用",
    "transports": "转运", "catalyzes": "催化", "regulates": "调控", "converts": "转化",
    "localizes": "定位",
    # entity glosses
    "equipment": "设备", "instrument": "仪器", "component": "组件", "material": "材料",
    "waste": "废物", "energy": "能量", "stage": "阶段", "milestone": "里程碑",
    "method": "方法", "target": "目标", "input": "输入", "output": "输出",
    "decision": "判定", "step": "步骤", "molecule": "分子", "protein": "蛋白",
    "gene": "基因", "cell": "细胞", "tissue": "组织", "organelle": "细胞器",
    "receptor": "受体", "ligand": "配体", "device": "装置", "sample": "样本",
    "phenotype": "表型", "process": "过程",
}

PLACEHOLDER_TOKENS = ("lorem", "placeholder", "xxx", "???", "待填", "todo", "fixme")


# --------------------------------------------------------------------------- #
# Fonts, style, helpers
# --------------------------------------------------------------------------- #

def find_cjk_font() -> Optional[str]:
    candidates = ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC",
                  "Source Han Sans CN", "WenQuanYi Micro Hei", "Arial Unicode MS"]
    available = {f.name for f in fm.fontManager.ttflist}
    for name in candidates:
        if name in available:
            return name
    for f in fm.fontManager.ttflist:
        if any(k in f.name for k in ("CJK", "Hei", "Song", "YaHei")):
            return f.name
    return None


def apply_style(style: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    base = {
        "font": {"family": "sans-serif", "size": 10},
        "entity": {"width": 200, "height": 56, "rx": 10},
        "line": {"width": 2.0},
        "figure": {"dpi": 300, "transparent": False},
        "legend": {"show": True},
        "save": {"svg_fonttype": "none", "pdf_fonttype": 42},
    }
    if not style:
        return base
    for k, v in style.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k].update(v)
        else:
            base[k] = v
    return base


MAX_NODE_W = 460.0
LINE_H = 50.0  # vertical space per wrapped line at fs=10 (=1.2× font height, scales with fs)


def _text_width(label: Any, fs: int) -> float:
    """Measured text width in data units. CJK glyphs are full-width (≈1 em);
    ASCII averages ≈0.57 em. em = fontsize points × (300/72) data units."""
    em = fs * (300.0 / 72.0)
    total = 0.0
    for ch in str(label):
        total += em if ord(ch) > 0x2E80 else 0.57 * em
    return total


def _has_cjk(text: Any) -> bool:
    return any(ord(ch) > 0x2E80 for ch in str(text))


def _svg_text_flat(svg: str) -> str:
    """Extract the concatenated visible text of an SVG (XML tags and numeric
    entities removed, whitespace collapsed). Wrapped labels split across several
    <text> elements still appear as one contiguous string here."""
    txt = re.sub(r"<[^>]+>", "", svg)
    txt = txt.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    txt = txt.replace("&#39;", "'").replace("&quot;", '"')
    return "".join(txt.split())


def _label_lines(label: Any, fs: int, max_w: float = MAX_NODE_W):
    """Wrap a label into lines that each fit within max_w (width-based).
    An explicit newline is preserved as a hard line break. Space-separated
    words wrap on spaces; a single word (or CJK text with no spaces) wider
    than one line is broken character-by-character so it never overflows."""
    label = str(label)
    avail = max_w - 30.0
    out: List[str] = []
    for segment in label.split("\n"):
        if _text_width(segment, fs) <= avail:
            out.append(segment)
            continue
        words = segment.split()
        lines, cur = [], ""
        for w in words:
            candidate = (cur + " " + w) if cur else w
            if _text_width(candidate, fs) <= avail:
                cur = candidate
            else:
                if cur:
                    lines.append(cur)
                    cur = ""
                # a single token wider than one line (CJK with no spaces, a
                # long URL/identifier): break it greedily by character
                if _text_width(w, fs) > avail:
                    chunk = ""
                    for ch in w:
                        if _text_width(chunk + ch, fs) <= avail:
                            chunk += ch
                        else:
                            if chunk:
                                lines.append(chunk)
                            chunk = ch
                    cur = chunk
                else:
                    cur = w
        if cur:
            lines.append(cur)
        out.extend(lines or [segment])
    return out or [label]


def _label_metrics(label: Any, fs: int, left_margin: float = 0.0) -> Tuple[float, float]:
    """(node width, node height) that fits the (possibly wrapped) label.
    `left_margin` reserves width for a left badge (flowchart step number)."""
    label = str(label)
    avail = MAX_NODE_W - left_margin
    lines = _label_lines(label, fs, max_w=avail)
    w = min(MAX_NODE_W, max(60.0, _text_width(label, fs) + 30.0 + left_margin))
    line_h = LINE_H * (fs / 10.0)
    h = max(56.0, len(lines) * line_h + 16.0)
    return w, h


def _shape_patch(shape: str, x: float, y: float, ew: float, eh: float,
                 fill: str, stroke: str, rx: float):
    if shape == "circle":
        return Circle((x + ew / 2, y + eh / 2), min(ew, eh) / 2,
                      fill=True, facecolor=fill, edgecolor=stroke, lw=1.5, zorder=3)
    if shape == "ellipse":
        return Ellipse((x + ew / 2, y + eh / 2), ew, eh,
                       fill=True, facecolor=fill, edgecolor=stroke, lw=1.5, zorder=3)
    if shape == "diamond":
        pts = [(x + ew / 2, y), (x + ew, y + eh / 2),
               (x + ew / 2, y + eh), (x, y + eh / 2)]
        return Polygon(pts, closed=True, facecolor=fill, edgecolor=stroke,
                       lw=1.5, zorder=3)
    if shape == "parallelogram":
        skew = min(ew, eh) * 0.45
        pts = [(x + skew, y), (x + ew, y), (x + ew - skew, y + eh), (x, y + eh)]
        return Polygon(pts, closed=True, facecolor=fill, edgecolor=stroke, lw=1.5, zorder=3)
    if shape == "hexagon":
        n = min(ew, eh) * 0.3
        pts = [(x + n, y), (x + ew - n, y), (x + ew, y + eh / 2),
               (x + ew - n, y + eh), (x + n, y + eh), (x, y + eh / 2)]
        return Polygon(pts, closed=True, facecolor=fill, edgecolor=stroke, lw=1.5, zorder=3)
    if shape in ("rounded_rect", "step"):
        return FancyBboxPatch((x, y), ew, eh, boxstyle=f"round,pad=0,rounding_size={rx}",
                              fill=True, facecolor=fill, edgecolor=stroke, lw=1.5, zorder=3)
    return Rectangle((x, y), ew, eh, fill=True, facecolor=fill, edgecolor=stroke,
                     lw=1.5, zorder=3)


# --------------------------------------------------------------------------- #
# Layout
# --------------------------------------------------------------------------- #

def layout(spec: Dict[str, Any]) -> Tuple[Dict[str, Tuple[float, float]], Dict[str, Dict[str, float]], Dict[str, float], Dict[str, float]]:
    """Return (positions, group_boxes, widths, heights). Groups run left->right;
    members stack vertically inside each group. Explicit x/y always wins."""
    style = apply_style(spec.get("style"))
    ew, eh = style["entity"]["width"], style["entity"]["height"]
    fs = style["font"]["size"]
    entities = spec.get("entities") or []
    ftype = spec.get("figure_type", "apparatus")
    gkey = GROUP_KEY.get(ftype, "zones")
    groups = spec.get(gkey) or []
    if not groups:
        groups = sorted({e.get("group", "main") for e in entities}) or ["main"]

    # per-entity width/height: box must fit its (wrapped) label
    widths: Dict[str, float] = {}
    heights: Dict[str, float] = {}
    for e in entities:
        is_step = ftype == "flowchart" and e.get("type") == "step"
        margin = 36.0 if is_step else 0.0
        w, h = _label_metrics(e.get("label", e["id"]), fs, left_margin=margin)
        widths[e["id"]] = max(ew, w)
        heights[e["id"]] = max(eh, h)

    pos: Dict[str, Tuple[float, float]] = {}
    boxes: Dict[str, Dict[str, float]] = {}
    gap_y = 30
    x = 70
    explicit = lambda e: isinstance(e.get("x"), (int, float)) and isinstance(e.get("y"), (int, float))
    # first pass: group boxes and node positions, top-aligned
    for g in groups:
        members = [e for e in entities if e.get("group", "main") == g]
        n = max(1, len(members))
        bw = max([widths.get(e["id"], ew) for e in members] or [ew]) + 80
        bh = sum(heights.get(e["id"], eh) for e in members) + (n - 1) * gap_y + 60
        boxes[g] = {"x": x, "y": 70, "w": bw, "h": bh, "_members": [e["id"] for e in members]}
        y_cursor = 70 + 40
        for e in members:
            w = widths[e["id"]]
            h = heights[e["id"]]
            if explicit(e):
                pos[e["id"]] = (float(e["x"]), float(e["y"]))
            else:
                pos[e["id"]] = (x + (bw - w) / 2, y_cursor)
            y_cursor += h + gap_y
        x += bw + 60
    # second pass: vertically centre each group around the tallest group so a
    # short group's nodes sit near the middle of its neighbours (shorter edges,
    # fewer diagonal crossings)
    if boxes:
        max_h = max(b["h"] for b in boxes.values())
        for g, b in boxes.items():
            shift = (max_h - b["h"]) / 2
            b["y"] = 70 + shift
            for eid in b.get("_members", []):
                e = next((e for e in entities if e["id"] == eid), None)
                if e and not explicit(e):
                    px, py = pos[eid]
                    pos[eid] = (px, py + shift)
            b.pop("_members", None)
    return pos, boxes, widths, heights


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #

_GLYPHS: List[Dict[str, Any]] = []


def _reset_glyphs() -> None:
    _GLYPHS.clear()


def _set_rc(style: Dict[str, Any]) -> None:
    cjk = find_cjk_font()
    if cjk:
        plt.rcParams["font.sans-serif"] = [cjk, "DejaVu Sans"]
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["svg.fonttype"] = style["save"]["svg_fonttype"]
    plt.rcParams["pdf.fonttype"] = style["save"]["pdf_fonttype"]
    plt.rcParams["svg.hashsalt"] = "graphical-abstract"


def _edge(x1, y1, x2, y2, offset: float) -> Tuple[float, float]:
    dx, dy = x2 - x1, y2 - y1
    L = float(np.hypot(dx, dy)) or 1.0
    return x2 - dx / L * offset, y2 - dy / L * offset


def _node_radius(w: float, h: float, dx: float, dy: float) -> float:
    """Distance from a w×h rectangle's centre to its boundary along (dx,dy)."""
    a, b = w / 2.0, h / 2.0
    denom = float(np.hypot(b * dx, a * dy))
    if denom == 0:
        return 0.0
    return (a * b) / denom


def render_figure(spec: Dict[str, Any], out_dir: str, base_name: str) -> Tuple[str, List[Dict[str, Any]]]:
    """Render apparatus / flowchart / roadmap; return (svg_path, glyphs)."""
    _reset_glyphs()
    style = apply_style(spec.get("style"))
    _set_rc(style)
    fs = style["font"]["size"]
    ew, eh = style["entity"]["width"], style["entity"]["height"]
    rx = style["entity"]["rx"]
    dpi = style["figure"]["dpi"]
    ftype = spec.get("figure_type", "apparatus")

    pos, boxes, widths, heights = layout(spec)
    entities = spec.get("entities") or []
    relations = spec.get("relations") or []
    ebyid = {e["id"]: e for e in entities}

    right = max((b["x"] + b["w"] for b in boxes.values()), default=760)
    bottom = max((b["y"] + b["h"] for b in boxes.values()), default=500)
    legend_col = 300 if (relations or entities) else 0
    width = right + 60 + legend_col
    height = bottom + 140

    fig, ax = plt.subplots(figsize=(width / dpi, height / dpi), dpi=dpi)
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    # fill the whole figure so 1 data unit == 1 px == 1/dpi inch; this is what
    # _text_width() (em = fs * dpi/72) assumes when it wraps labels
    fig.subplots_adjust(left=0, bottom=0, right=1, top=1)

    # group boxes
    for g, b in boxes.items():
        ax.add_patch(Rectangle((b["x"], b["y"]), b["w"], b["h"], fill=False,
                               edgecolor="#95a5a6", lw=1, ls=(0, (5, 4)), zorder=0))
        ax.text(b["x"] + 8, b["y"] + 16, g, fontsize=fs - 1, color="#566573",
                ha="left", va="center")

    # relations first (under nodes)
    for i, r in enumerate(relations):
        frm, to = r.get("from"), r.get("to")
        if frm not in pos or to not in pos:
            continue
        c1, c2 = pos[frm], pos[to]
        rt = RELATION_TYPES.get(r.get("type", "unknown"), RELATION_TYPES["unknown"])
        direction = r.get("direction", "unknown")
        if direction == "backward":
            c1, c2 = c2, c1
        color = r.get("color", "#333333")
        lw = style["line"]["width"]
        ls = ":" if rt["linestyle"] == "dashed" else ("-." if rt["linestyle"] == "dotted" else "-")
        if r.get("evidence") in ("uncertain", "inferred"):
            ls = ":"
        endpoint = rt["endpoint"]

        # node centers (per-entity size) and edge endpoints on node boundaries
        h1 = heights.get(frm, eh)
        h2 = heights.get(to, eh)
        n1 = (pos[frm][0] + widths.get(frm, ew) / 2, pos[frm][1] + h1 / 2)
        n2 = (pos[to][0] + widths.get(to, ew) / 2, pos[to][1] + h2 / 2)
        dx, dy = n2[0] - n1[0], n2[1] - n1[1]
        L = float(np.hypot(dx, dy)) or 1.0
        ux, uy = dx / L, dy / L
        r1 = _node_radius(widths.get(frm, ew), h1, dx, dy)
        r2 = _node_radius(widths.get(to, ew), h2, dx, dy)
        pad = 12.0 if endpoint != "none" else 4.0
        ex1, ey1 = n1[0] + ux * (r1 + 4), n1[1] + uy * (r1 + 4)
        ex2, ey2 = n2[0] - ux * (r2 + pad), n2[1] - uy * (r2 + pad)

        if direction == "unknown":
            # 方向未定：不画单向箭头，画无箭头虚线并保留 neutral 端点，避免臆造因果方向
            ax.plot([ex1, ex2], [ey1, ey2], color=color, lw=lw, ls=":", zorder=1)
        elif endpoint == "arrow":
            arrowstyle = "<|-|>" if direction == "bidirectional" else "-|>"
            ax.add_patch(FancyArrowPatch((ex1, ey1), (ex2, ey2), arrowstyle=arrowstyle,
                                         mutation_scale=15, color=color, lw=lw, ls=ls, zorder=1))
        else:  # none (plain connection)
            ax.plot([ex1, ex2], [ey1, ey2], color=color, lw=lw, ls=ls, zorder=1)

        _GLYPHS.append({"glyph_id": r.get("id", f"r{i}"), "kind": "relation",
                        "from": frm, "to": to, "type": r.get("type"),
                        "direction": direction, "evidence": r.get("evidence"),
                        "source": dict(r.get("source") or {}) or {"inferred": True},
                        "encoding": {"endpoint": endpoint, "linestyle": rt["linestyle"]}})

    # entities
    for i, e in enumerate(entities):
        x, y = pos[e["id"]]
        w = widths.get(e["id"], ew)
        h = heights.get(e["id"], eh)
        t = ENTITY_TYPES.get(e.get("type", "equipment"), ENTITY_TYPES["equipment"])
        shape = e.get("shape") or t["shape"]
        fill = e.get("color") or t["fill"]
        stroke = t["stroke"]
        ax.add_patch(_shape_patch(shape, x, y, w, h, fill, stroke, rx))
        italic = "italic" if t.get("italic") else "normal"
        is_step = ftype == "flowchart" and e.get("type") == "step"
        wrap_w = MAX_NODE_W - 36 if is_step else MAX_NODE_W
        lines = _label_lines(e.get("label", e["id"]), fs, max_w=wrap_w)
        line_h = LINE_H * (fs / 10.0)
        cy0 = y + h / 2 - (len(lines) - 1) * line_h / 2
        if is_step:
            # numbered step: badge on the left edge, text left-aligned after it
            num = str(e.get("step_number") or (i + 1))
            bx, by = x + 16, y + h / 2
            ax.add_patch(Circle((bx, by), 11, fill=True, facecolor="#2c3e50",
                                edgecolor="none", zorder=5))
            ax.text(bx, by, num, fontsize=fs - 1, color="white",
                    ha="center", va="center", zorder=6)
            text_x, text_ha = x + 36, "left"
        else:
            text_x, text_ha = x + w / 2, "center"
        for j, ln in enumerate(lines):
            ax.text(text_x, cy0 + j * line_h, ln, fontsize=fs,
                    style=italic, ha=text_ha, va="center", zorder=4)
        _GLYPHS.append({"glyph_id": e["id"], "kind": "entity", "type": e.get("type"),
                        "label": e.get("label", e["id"]), "group": e.get("group", "main"),
                        "source": dict(e.get("source") or {}) or {"inferred": True},
                        "encoding": {"shape": shape, "fill": fill}})

    if style["legend"].get("show", True) and (relations or entities):
        _draw_legend(ax, relations, entities, right + 60, fs, spec.get("legend", {}))

    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, f"{base_name}.svg")
    fig.savefig(svg_path, format="svg", metadata={"Date": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.pdf"), format="pdf",
                metadata={"CreationDate": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.png"), dpi=dpi)
    plt.close(fig)
    _inject_svg_layers(svg_path, base_name,
                       {"groups": len(boxes), "entities": len(entities),
                        "relations": len(relations)}, spec)
    return svg_path, _GLYPHS


# --------------------------------------------------------------------------- #
# Graphical abstract (composite multi-panel figure)
# --------------------------------------------------------------------------- #

def _panel_diagram(ax, panel: Dict[str, Any], px: float, py: float, pw: float, ph: float,
                   fs: int, style: Dict[str, Any]) -> Tuple[int, int]:
    """Draw a mini diagram (entities + relations) inside a panel region, scaled
    to fit. Returns (n_entities, n_relations)."""
    ents = panel.get("entities") or []
    rels = panel.get("relations") or []
    if not ents:
        return 0, 0
    sub = {"figure_type": "apparatus", "entities": ents, "relations": rels,
           "zones": panel.get("zones") or panel.get("groups") or [],
           "style": {"entity": {"width": 150, "height": 42},
                     "font": {"size": max(6, fs - 1)}}}
    pos, boxes, widths, heights = layout(sub)
    if not boxes:
        return 0, 0
    min_x = min(b["x"] for b in boxes.values())
    min_y = min(b["y"] for b in boxes.values())
    max_x = max(b["x"] + b["w"] for b in boxes.values())
    max_y = max(b["y"] + b["h"] for b in boxes.values())
    nat_w = max(max_x - min_x, 1.0)
    nat_h = max(max_y - min_y, 1.0)
    content_w, content_h = pw - 46, ph - 62
    scale = min(content_w / nat_w, content_h / nat_h, 1.2)
    ox = px + (pw - nat_w * scale) / 2 - min_x * scale
    oy = py + 46 + (content_h - nat_h * scale) / 2 - min_y * scale
    fs2 = max(6, int((fs - 1) * scale)) if scale < 1.0 else fs - 1

    def tx(x): return ox + x * scale
    def ty(y): return oy + y * scale

    for r in rels:
        frm, to = r.get("from"), r.get("to")
        if frm not in pos or to not in pos:
            continue
        rt = RELATION_TYPES.get(r.get("type", "unknown"), RELATION_TYPES["unknown"])
        direction = r.get("direction", "unknown")
        c1, c2 = pos[frm], pos[to]
        if direction == "backward":
            c1, c2 = c2, c1
        h1 = heights.get(frm, 42); h2 = heights.get(to, 42)
        w1 = widths.get(frm, 150); w2 = widths.get(to, 150)
        n1 = (c1[0] + w1 / 2, c1[1] + h1 / 2)
        n2 = (c2[0] + w2 / 2, c2[1] + h2 / 2)
        dx, dy = n2[0] - n1[0], n2[1] - n1[1]
        L = float(np.hypot(dx, dy)) or 1.0
        ux, uy = dx / L, dy / L
        r1 = _node_radius(w1, h1, dx, dy) * scale
        r2 = _node_radius(w2, h2, dx, dy) * scale
        endpoint = rt["endpoint"]
        pad = 10.0 if endpoint != "none" else 3.0
        ex1 = tx(n1[0]) + ux * (r1 + 3)
        ey1 = ty(n1[1]) + uy * (r1 + 3)
        ex2 = tx(n2[0]) - ux * (r2 + pad)
        ey2 = ty(n2[1]) - uy * (r2 + pad)
        ls = ":" if rt["linestyle"] == "dashed" else ("-." if rt["linestyle"] == "dotted" else "-")
        if direction == "unknown":
            # 方向未定：不画单向箭头，画无箭头虚线，避免臆造因果方向
            line = ax.plot([ex1, ex2], [ey1, ey2], color=r.get("color", "#333333"),
                           lw=style["line"]["width"], ls=":", zorder=1)[0]
            line.set_gid(f"relation:{panel.get('id','p')}:{r.get('id','r')}")
        elif endpoint == "arrow":
            arrowstyle = "<|-|>" if direction == "bidirectional" else "-|>"
            arr = FancyArrowPatch((ex1, ey1), (ex2, ey2), arrowstyle=arrowstyle,
                                  mutation_scale=11, color=r.get("color", "#333333"),
                                  lw=style["line"]["width"], ls=ls, zorder=1)
            arr.set_gid(f"relation:{panel.get('id','p')}:{r.get('id','r')}")
            ax.add_patch(arr)
        else:
            line = ax.plot([ex1, ex2], [ey1, ey2], color=r.get("color", "#333333"),
                           lw=style["line"]["width"], ls=ls, zorder=1)[0]
            line.set_gid(f"relation:{panel.get('id','p')}:{r.get('id','r')}")
        _GLYPHS.append({"glyph_id": f"{panel.get('id','p')}:{r.get('id','r')}", "kind": "relation",
                        "from": frm, "to": to, "type": r.get("type"),
                        "direction": direction, "evidence": r.get("evidence"),
                        "panel": panel.get("id"),
                        "source": dict(r.get("source") or {}) or {"inferred": True},
                        "encoding": {"endpoint": endpoint, "linestyle": rt["linestyle"]}})

    for e in ents:
        x, y = pos[e["id"]]
        w = widths.get(e["id"], 150) * scale
        h = heights.get(e["id"], 42) * scale
        t = ENTITY_TYPES.get(e.get("type", "equipment"), ENTITY_TYPES["equipment"])
        shape = e.get("shape") or t["shape"]
        fill = e.get("color") or t["fill"]
        epatch = _shape_patch(shape, tx(x), ty(y), w, h, fill, t["stroke"], 6)
        epatch.set_gid(f"entity:{panel.get('id','p')}:{e['id']}:shape")
        ax.add_patch(epatch)
        lines = _label_lines(e.get("label", e["id"]), fs2, max_w=max(40.0, w + 30))
        if len(lines) > 4:  # cap: keep the node compact in a panel
            lines = lines[:4]
            lines[-1] = (lines[-1][:-1] + "…") if lines[-1] else "…"
        line_h = LINE_H * (fs2 / 10.0)
        cy0 = ty(y) + h / 2 - (len(lines) - 1) * line_h / 2
        for j, ln in enumerate(lines):
            ax.text(tx(x) + w / 2, cy0 + j * line_h, ln, fontsize=fs2,
                    ha="center", va="center", zorder=4,
                    gid=f"entity:{panel.get('id','p')}:{e['id']}:label")
        _GLYPHS.append({"glyph_id": f"{panel.get('id','p')}:{e['id']}", "kind": "entity",
                        "type": e.get("type"), "label": e.get("label", e["id"]),
                        "panel": panel.get("id"),
                        "source": dict(e.get("source") or {}) or {"inferred": True},
                        "encoding": {"shape": shape, "fill": fill}})
    return len(ents), len(rels)


def _panel_chart(ax, panel: Dict[str, Any], px: float, py: float, pw: float, ph: float,
                 fs: int) -> int:
    """Draw a bar chart from panel data inside a panel region. Returns n bars."""
    data = panel.get("data") or {}
    xcol = (panel.get("x") or {}).get("column")
    ycol = (panel.get("y") or {}).get("column")
    if not xcol or not ycol:
        raise ValueError(f"panel '{panel.get('id')}' chart needs x.column and y.column")
    table = _get_table(data)
    if table:
        keys = set(table[0].keys())
        missing = [c for c in (xcol, ycol) if c not in keys]
        if missing:
            raise ValueError(f"panel '{panel.get('id')}' chart column(s) not in data: {missing}; available: {sorted(keys)}")
    labels = [str(r.get(xcol, "")) for r in table]
    raw = [_num(r.get(ycol)) for r in table]
    values = [v if v is not None else float("nan") for v in raw]
    data_ref = data.get("path") if isinstance(data, dict) else None
    err = panel.get("error") or {}
    err_lows, err_highs, err_kind = _error_offsets(err, table, values)

    cx0, cx1 = px + 40, px + pw - 40
    cy0, cy1 = py + ph - 30, py + 96
    n = len(values)
    if n == 0:
        return 0
    slot = (cx1 - cx0) / max(n, 1)
    bw = slot * 0.6
    vmax = max((v for v in values if v == v), default=1.0)  # ignore NaN
    vmax = vmax if vmax > 0 else 1.0
    ctype = (panel.get("chart_type") or "bar").lower()
    if ctype in ("line", "point", "scatter"):
        xs = [cx0 + slot * i + slot / 2 for i in range(n)]
        ys = [cy0 - (v / vmax) * (cy0 - cy1) if v == v else None for v in values]
        # thin value labels for dense series so they do not overlap: first,
        # every ceil(n/6)-th, and the last point keep a printed value
        label_step = max(1, -(-n // 6))  # ceil(n/6)
        for i in range(n):
            x, y = xs[i], ys[i]
            show_val = (i % label_step == 0) or (i == n - 1)
            if y is not None:
                ax.plot(x, y, "o", color="#2c5f8a", ms=5, zorder=4)
                if show_val:
                    ax.text(x, y - 10, f"{values[i]:g}", fontsize=max(6, fs - 3),
                            ha="center", va="bottom", zorder=5)
                if err_lows and err_lows[i] is not None:
                    eh_lo = (err_lows[i] / vmax) * (cy0 - cy1)
                    eh_hi = (err_highs[i] / vmax) * (cy0 - cy1)
                    ax.plot([x, x], [y - eh_hi, y + eh_lo], color="#333333", lw=1.0, zorder=4)
            # thin x labels the same way; thinned labels get label_step × the room
            if show_val:
                lab = str(labels[i])
                char_w = 0.57 * (fs - 3) * (300.0 / 72.0)
                max_chars = max(3, int((slot * label_step * 0.85) / char_w))
                if len(lab) > max_chars:
                    lab = lab[: max(1, max_chars - 1)] + "…"
                ax.text(x, cy0 + 8, lab, fontsize=max(6, fs - 3), ha="center", va="top", zorder=4)
            _GLYPHS.append({"glyph_id": f"{panel.get('id','p')}:pt_{i}", "kind": "point",
                            "series": labels[i], "panel": panel.get("id"),
                            "source": {"file": data_ref or "inline", "column": ycol,
                                       "row": i, "value": raw[i],
                                       "error_lower": err_lows[i] if err_lows else None,
                                       "error_upper": err_highs[i] if err_highs else None,
                                       "error_kind": err_kind if (err_lows or err_highs) else None},
                            "encoding": {"x": x, "y": y, "value": values[i],
                                         "value_label": show_val}})
        valid = [(xs[i], ys[i]) for i in range(n) if ys[i] is not None]
        if len(valid) > 1:
            ax.plot([p[0] for p in valid], [p[1] for p in valid], color="#2c5f8a",
                    lw=1.5, zorder=3)
        # shaded confidence band between lower/upper bounds (line chart CI)
        if err_lows and any(l is not None for l in err_lows):
            band_x, band_lo, band_hi = [], [], []
            for i in range(n):
                if ys[i] is not None and err_lows[i] is not None:
                    eh_lo = (err_lows[i] / vmax) * (cy0 - cy1)
                    eh_hi = (err_highs[i] / vmax) * (cy0 - cy1)
                    band_x.append(xs[i])
                    band_lo.append(ys[i] + eh_lo)   # lower value bound (larger y)
                    band_hi.append(ys[i] - eh_hi)   # upper value bound (smaller y)
            if len(band_x) > 1:
                ax.fill_between(band_x, band_hi, band_lo, color="#2c5f8a", alpha=0.15,
                                lw=0, zorder=2)
    else:
        for i, v in enumerate(values):
            bx = cx0 + slot * i + (slot - bw) / 2
            bh = (v / vmax) * (cy0 - cy1) if v == v else 0.0
            rect = Rectangle((bx, cy0 - bh), bw, bh, fill=True,
                             facecolor="#4477aa", edgecolor="#2c5f8a", lw=0.8, zorder=3)
            rect.set_gid(f"bar:{panel.get('id','p')}:{i}:shape")
            ax.add_patch(rect)
            # error bars (mean ± SD/SEM, or asymmetric lower/upper CI) scaled to the axis
            if err_lows and err_lows[i] is not None and v == v:
                eh_lo = (err_lows[i] / vmax) * (cy0 - cy1)
                eh_hi = (err_highs[i] / vmax) * (cy0 - cy1)
                top = cy0 - bh - eh_hi
                bot = cy0 - bh + eh_lo
                ax.plot([bx + bw / 2, bx + bw / 2], [top, bot], color="#333333", lw=1.0, zorder=4)
                ax.plot([bx + bw / 2 - 3.5, bx + bw / 2 + 3.5], [top, top], color="#333333", lw=1.0, zorder=4)
                ax.plot([bx + bw / 2 - 3.5, bx + bw / 2 + 3.5], [bot, bot], color="#333333", lw=1.0, zorder=4)
            # truncate a category label that would overflow its slot
            lab = str(labels[i])
            char_w = 0.57 * (fs - 3) * (300.0 / 72.0)
            max_chars = max(2, int(slot * 0.85 / char_w))
            if len(lab) > max_chars:
                lab = lab[: max(1, max_chars - 1)] + "…"
            ax.text(bx + bw / 2, cy0 + 8, lab, fontsize=max(6, fs - 3),
                    ha="center", va="top", zorder=4)
            if v == v:  # draw the numeric value above each bar (data encoding)
                vt = ax.text(bx + bw / 2, cy0 - bh - 6, f"{v:g}", fontsize=max(6, fs - 3),
                             ha="center", va="bottom", zorder=5)
                vt.set_gid(f"bar:{panel.get('id','p')}:{i}:value")
            _GLYPHS.append({"glyph_id": f"{panel.get('id','p')}:bar_{i}", "kind": "bar",
                            "series": labels[i], "panel": panel.get("id"),
                            "source": {"file": data_ref or "inline", "column": ycol,
                                       "row": i, "value": raw[i],
                                       "error_lower": err_lows[i] if err_lows else None,
                                       "error_upper": err_highs[i] if err_highs else None,
                                       "error_kind": err_kind if (err_lows or err_highs) else None},
                            "encoding": {"height": bh, "value": v}})
    # significance brackets (group comparisons): drawn above the highest error
    # bar, scaled to the panel so small effects don't blow up the layout
    sig_specs = panel.get("significance") or []
    if sig_specs and n:
        centers = [cx0 + slot * i + slot / 2 for i in range(n)]
        tops = []
        for i, v in enumerate(values):
            bh = (v / vmax) * (cy0 - cy1) if v == v else 0.0
            top = cy0 - bh
            if err_highs and err_highs[i] is not None and v == v:
                top -= (err_highs[i] / vmax) * (cy0 - cy1)
            tops.append(top)
        max_top = min(tops) if tops else cy0
        step = max((cy0 - cy1) * 0.09, 6.0)
        bracket_h = step * 0.4
        for si, s in enumerate(sig_specs):
            between = s.get("between") or s.get("pair") or []
            if len(between) != 2:
                continue
            try:
                i1 = labels.index(str(between[0]))
                i2 = labels.index(str(between[1]))
            except ValueError:
                continue
            x1, x2 = centers[i1], centers[i2]
            y0 = max_top - step * (si + 1)
            ax.plot([x1, x1, x2, x2], [y0, y0 - bracket_h, y0 - bracket_h, y0],
                    color="#333333", lw=1.2, zorder=5)
            ax.text((x1 + x2) / 2, y0 - bracket_h, s.get("label", "*"),
                    ha="center", va="bottom", fontsize=max(6, fs - 2), zorder=5)
            src = dict(s.get("source") or {})
            if s.get("p") is not None:
                src.setdefault("p", s.get("p"))
            _GLYPHS.append({"glyph_id": f"{panel.get('id','p')}:sig_{si}", "kind": "significance",
                            "series": f"{between[0]} vs {between[1]}", "panel": panel.get("id"),
                            "source": src, "p": s.get("p"),
                            "encoding": {"between": between, "label": s.get("label", "*")}})
    ax.plot([cx0, cx1], [cy0, cy0], color="#333333", lw=1, zorder=2)
    ylabel = (panel.get("y") or {}).get("label", ycol)
    if (panel.get("y") or {}).get("unit"):
        ylabel += f" ({panel['y']['unit']})"
    ax.text(px + 14, py + 56, ylabel, fontsize=max(6, fs - 3), ha="left",
            va="center", color="#333333")
    return n


def _panel_text(ax, panel: Dict[str, Any], px: float, py: float, pw: float, ph: float,
                fs: int) -> int:
    """Draw bullet key points inside a panel region. Returns n points."""
    points = panel.get("points") or ([panel["text"]] if panel.get("text") else [])
    if not points:
        return 0
    max_chars = max(4, int(pw / (fs * 0.55)))
    y = py + 66
    n = 0
    for pt in points:
        src = panel.get("source") if isinstance(pt, str) else pt.get("source") if isinstance(pt, dict) else None
        text = pt.get("text") if isinstance(pt, dict) else pt
        text = str(text)
        lines = _label_lines(text, fs - 1, max_w=pw - 60)
        ax.add_patch(Circle((px + 26, y + 4), 3, fill=True, facecolor="#2c3e50",
                            edgecolor="none", zorder=3))
        for j, ln in enumerate(lines):
            ax.text(px + 40, y + j * (LINE_H * ((fs - 1) / 10.0)), ln,
                    fontsize=fs - 1, ha="left", va="center", zorder=4)
        y += max(len(lines), 1) * (LINE_H * ((fs - 1) / 10.0)) + 12
        _GLYPHS.append({"glyph_id": f"{panel.get('id','p')}:pt_{n}", "kind": "bullet",
                        "label": text, "panel": panel.get("id"),
                        "source": dict(src or {}) or {"inferred": True}})
        n += 1
        if y > py + ph - 20:
            break
    return n


def _draw_scale_bar(ax, scale: Dict[str, Any], x0: float, y0: float, length: float = 120.0) -> None:
    """Draw a scale bar with end ticks and a 'value unit' label (spatial figures:
    microscopy, cell/tissue anatomy). `scale` = {"value": 10, "unit": "µm"}."""
    val = scale.get("value")
    unit = str(scale.get("unit", ""))
    ax.plot([x0, x0 + length], [y0, y0], color="#111111", lw=2, zorder=5)
    ax.plot([x0, x0], [y0 - 6, y0 + 6], color="#111111", lw=1.5, zorder=5)
    ax.plot([x0 + length, x0 + length], [y0 - 6, y0 + 6], color="#111111", lw=1.5, zorder=5)
    label = f"{val:g} {unit}".strip() if isinstance(val, (int, float)) else f"{val} {unit}".strip()
    ax.text(x0 + length / 2, y0 - 10, label, fontsize=8, ha="center", va="top", color="#111111")


def render_graphical_abstract(spec: Dict[str, Any], out_dir: str, base_name: str) -> Tuple[str, List[Dict[str, Any]]]:
    """Render a single-page graphical abstract: title + panels (question → method
    → result → conclusion) in reading order. Each panel is a diagram, a chart or
    text key points. Returns (svg_path, glyphs)."""
    _reset_glyphs()
    style = apply_style(spec.get("style"))
    _set_rc(style)
    fs = style["font"]["size"]
    dpi = style["figure"]["dpi"]
    panels = spec.get("panels") or []
    title = spec.get("title", "")
    n = len(panels)
    if n == 0:
        raise ValueError("graphical_abstract needs at least one panel")

    cols = 2 if n >= 2 else 1
    rows = (n + cols - 1) // cols
    PW, PH = 560.0, 400.0
    GAPX, GAPY = 40.0, 40.0
    MARGIN = 50.0
    legend_col = 300.0 if any((p.get("entities") or p.get("relations")) for p in panels) else 0.0

    panels_w = cols * PW + (cols - 1) * GAPX
    title_lines = _label_lines(title, fs + 5, max_w=panels_w - 20) if title else [""]
    line_h_t = LINE_H * ((fs + 5) / 10.0)
    TITLE_H = max(64.0, len(title_lines) * line_h_t + 28)

    W = MARGIN + cols * PW + (cols - 1) * GAPX + legend_col + MARGIN
    H = TITLE_H + rows * PH + (rows - 1) * GAPY + 2 * MARGIN

    # localize the legend when the figure's own text is Chinese
    zh = _has_cjk(title) or any(
        _has_cjk(p.get("title") or "")
        or any(_has_cjk(e.get("label", "")) for e in (p.get("entities") or []))
        or any(_has_cjk(str(pt)) for pt in (p.get("points") or []))
        for p in panels)
    tr = (lambda g: GLOSS_ZH.get(g, g)) if zh else (lambda g: g)

    # the legend sits in the right column and extends downward from y=30; extend
    # the canvas so a long legend (many node/edge types, wrapped glosses,
    # data-encoding rows) never clips at the bottom or the right edge
    if legend_col:
        used_rels = {}
        for p in panels:
            for r in (p.get("relations") or []):
                rt = RELATION_TYPES.get(r.get("type", "unknown"), RELATION_TYPES["unknown"])
                used_rels.setdefault(r.get("type", "unknown"), tr(rt["gloss"]))
        used_ent = {}
        for p in panels:
            for e in (p.get("entities") or []):
                et = ENTITY_TYPES.get(e.get("type", "equipment"), ENTITY_TYPES["equipment"])
                used_ent.setdefault(e.get("type", "equipment"), tr(et["gloss"]))
        rel_line_h = LINE_H * ((fs - 3) / 10.0)
        ent_line_h = LINE_H * ((fs - 4) / 10.0)
        rel_body = sum(len(_label_lines(g, fs - 3, max_w=max(60.0, legend_col - 96.0))) * rel_line_h + 16
                       for g in used_rels.values())
        ent_body = sum(len(_label_lines(g, fs - 4, max_w=max(60.0, legend_col - 64.0))) * ent_line_h + 14
                       for g in used_ent.values())
        de = (spec.get("legend") or {}).get("data_encoding") or []
        de_lines = sum(len(_label_lines(s, fs - 4, max_w=legend_col - 64)) for s in de)
        legend_body = 52 + rel_body + 18 + 40 + ent_body
        if de:
            legend_body += 8 + 36 + de_lines * 30 + 6
        H = max(H, 30 + legend_body + MARGIN)

    fig, ax = plt.subplots(figsize=(W / dpi, H / dpi), dpi=dpi)
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    # fill the whole figure so 1 data unit == 1 px == 1/dpi inch; this is what
    # _text_width() (em = fs * dpi/72) assumes when it wraps labels
    fig.subplots_adjust(left=0, bottom=0, right=1, top=1)

    title_cx = MARGIN + panels_w / 2
    ty0 = TITLE_H / 2 - (len(title_lines) - 1) * line_h_t / 2
    for j, ln in enumerate(title_lines):
        ax.text(title_cx, ty0 + j * line_h_t, ln, fontsize=fs + 5,
                ha="center", va="center", weight="bold", color="#111111")

    for pi, p in enumerate(panels):
        r, c = divmod(pi, cols)
        px = MARGIN + c * (PW + GAPX)
        py = TITLE_H + MARGIN + r * (PH + GAPY)
        ax.add_patch(Rectangle((px, py), PW, PH, fill=False, edgecolor="#7f8c8d",
                               lw=1.4, zorder=0, gid=f"panel:{p.get('id', pi)}:frame"))
        ptitle = p.get("title") or p.get("id") or f"panel {pi + 1}"
        if spec.get("panel_labels", True) and n > 1 and p.get("panel_label", True):
            ptitle = f"{'abcdefghijklmnopqrstuvwxyz'[pi % 26]}) {ptitle}"
        ax.add_patch(Rectangle((px, py), PW, 40, fill=True, facecolor="#2c3e50",
                               edgecolor="none", zorder=1, gid=f"panel:{p.get('id', pi)}:header"))
        ax.text(px + 14, py + 20, ptitle, fontsize=fs, color="white",
                ha="left", va="center", zorder=2, gid=f"panel:{p.get('id', pi)}:title")
        kind = (p.get("kind") or "diagram").lower()
        if kind in ("diagram", "mechanism", "flow"):
            ne, nr = _panel_diagram(ax, p, px, py, PW, PH, fs, style)
        elif kind in ("chart", "bar", "line"):
            ne, nr = _panel_chart(ax, p, px, py, PW, PH, fs), 0
        elif kind in ("text", "points", "note"):
            ne, nr = _panel_text(ax, p, px, py, PW, PH, fs), 0
        else:
            ne, nr = 0, 0
        if p.get("source"):
            _GLYPHS.append({"glyph_id": f"panel:{p.get('id', pi)}", "kind": "panel",
                            "title": ptitle, "kind_of": kind, "panel": p.get("id"),
                            "source": dict(p.get("source") or {}) or {"inferred": True}})
        if p.get("scale"):
            _draw_scale_bar(ax, p["scale"], px + 24, py + PH - 20)

    # legend across all panels
    all_rels, all_ents = [], []
    for p in panels:
        all_rels += p.get("relations") or []
        all_ents += p.get("entities") or []
    if legend_col and (all_rels or all_ents):
        _draw_legend(ax, all_rels, all_ents, W - legend_col + 20, fs, spec.get("legend", {}),
                     legend_col, zh)

    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, f"{base_name}.svg")
    fig.savefig(svg_path, format="svg", metadata={"Date": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.pdf"), format="pdf",
                metadata={"CreationDate": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.png"), dpi=dpi)
    plt.close(fig)
    _inject_svg_layers(svg_path, base_name,
                       {"groups": n, "entities": sum(len(p.get("entities") or []) for p in panels),
                        "relations": sum(len(p.get("relations") or []) for p in panels)}, spec)
    return svg_path, _GLYPHS


def _xml_attr(s: Any) -> str:
    """Escape a value for use inside an XML/SVG attribute (quotes, &, <, >)."""
    return (str(s).replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def _bar_rows(data: Dict[str, Any], x_spec: Dict[str, Any],
              y_spec: Dict[str, Any]) -> List[Tuple[str, Any]]:
    """Return [(series, value), ...] from a chart data spec, or [] if malformed."""
    rows = (data or {}).get("rows") or []
    xcol = (x_spec or {}).get("column")
    ycol = (y_spec or {}).get("column")
    if not xcol or not ycol or len(rows) < 2:
        return []
    hdr = [str(c) for c in rows[0]]
    if xcol not in hdr or ycol not in hdr:
        return []
    xi, yi = hdr.index(xcol), hdr.index(ycol)
    out = []
    for row in rows[1:]:
        v = row[yi] if yi < len(row) else None
        out.append((str(row[xi]) if xi < len(row) else "", v if isinstance(v, (int, float)) else None))
    return out


def inject_data_attrs(svg: str, spec: Dict[str, Any]) -> str:
    """Attach data-* provenance attributes directly onto each drawn glyph so the
    SVG is self-describing: a reviewer can open the SVG alone and read, per shape
    or edge, its entity/relation id, type, direction and source (file, quote,
    sha256), and per bar its series and numeric value. The full quote also lives
    in `provenance.json`; this layer makes the traceability live inside the
    figure itself. Returns the rewritten SVG text."""
    import hashlib as _hl

    def _sha(fp: str) -> str:
        if fp and os.path.exists(fp):
            try:
                h = _hl.sha256()
                with open(fp, "rb") as fh:
                    for chunk in iter(lambda: fh.read(65536), b""):
                        h.update(chunk)
                return h.hexdigest()
            except Exception:
                return ""
        return ""

    def _src_attrs(src: Dict[str, Any]) -> str:
        src = src or {}
        f = src.get("file") or src.get("path") or ""
        q = src.get("quote") or ""
        return (f' data-source-file="{_xml_attr(f)}"'
                f' data-source-quote="{_xml_attr(q)}"'
                f' data-source-sha256="{_sha(f)}"')

    out = svg

    def _patch_entities(sv: str, ents: List[Dict[str, Any]], scope: str) -> str:
        for e in ents:
            eid = e.get("id", "?")
            gid_prefix = f"entity:{scope}:{eid}" if scope else f"entity:{eid}"
            attrs = (f' data-entity-id="{_xml_attr(eid)}"'
                     f' data-entity-type="{_xml_attr(e.get("type", ""))}"')
            attrs += _src_attrs(e.get("source"))
            for part in ("shape", "label"):
                sv = sv.replace(f'<g id="{gid_prefix}:{part}">',
                                f'<g id="{gid_prefix}:{part}"{attrs}>')
        return sv

    def _patch_relations(sv: str, rels: List[Dict[str, Any]], scope: str) -> str:
        for r in rels:
            rid = r.get("id", "?")
            gid = f"relation:{scope}:{rid}" if scope else f"relation:{rid}"
            attrs = (f' data-relation="{_xml_attr(rid)}"'
                     f' data-relation-type="{_xml_attr(r.get("type", ""))}"'
                     f' data-direction="{_xml_attr(r.get("direction", "unknown"))}"')
            attrs += _src_attrs(r.get("source"))
            sv = sv.replace(f'<g id="{gid}">', f'<g id="{gid}"{attrs}>')
        return sv

    for p in (spec.get("panels") or []):
        pid = p.get("id", "?")
        out = _patch_entities(out, p.get("entities") or [], pid)
        out = _patch_relations(out, p.get("relations") or [], pid)
    # single-figure form (render_figure): top-level entities/relations
    out = _patch_entities(out, spec.get("entities") or [], "")
    out = _patch_relations(out, spec.get("relations") or [], "")

    # chart bars: data-value + data-series on each bar shape and value label
    charts: List[Tuple[str, List[Tuple[str, Any]]]] = []
    for p in (spec.get("panels") or []):
        if p.get("data"):
            charts.append((p.get("id", ""), _bar_rows(p.get("data"), p.get("x"), p.get("y"))))
    if spec.get("data"):
        charts.append(("", _bar_rows(spec.get("data"), spec.get("x"), spec.get("y"))))
    for scope, rows in charts:
        for i, (series, value) in enumerate(rows):
            if value is None:
                continue
            prefix = f"bar:{scope}:{i}" if scope else f"bar:{i}"
            attrs = (f' data-series="{_xml_attr(series)}"'
                     f' data-value="{_xml_attr(value)}"')
            for part in ("shape", "value"):
                out = out.replace(f'<g id="{prefix}:{part}">',
                                  f'<g id="{prefix}:{part}"{attrs}>')
    return out


def _inject_svg_layers(svg_path: str, base_name: str, counts: Dict[str, int],
                       spec: Optional[Dict[str, Any]] = None) -> None:
    """Annotate the SVG with a layer manifest so reviewers can see the figure's
    layers (groups / entities / relations) and the authoritative layered source.
    When `spec` is given, also inject per-glyph data-* provenance attributes."""
    with open(svg_path, encoding="utf-8") as fh:
        svg = fh.read()
    if spec is not None:
        svg = inject_data_attrs(svg, spec)
    manifest = (f"<!-- figure-layers: groups={counts.get('groups', 0)} "
                f"entities={counts.get('entities', 0)} relations={counts.get('relations', 0)}; "
                "semantic gids: panel:<id>:{frame,header,title}, entity:<panel>:<id>:{shape,label}, "
                f"relation:<panel>:<id>; layered source: {base_name}_spec.json "
                "(edit a label/shape/edge and re-run) -->")
    if "<metadata" in svg:
        svg = svg.replace("<metadata", manifest + "\n<metadata", 1)
    else:
        svg = svg.replace("<svg", "<svg\n" + manifest, 1)
    with open(svg_path, "w", encoding="utf-8") as fh:
        fh.write(svg)


def _draw_legend(ax, relations, entities, x0: float, fs: int, cfg: Dict[str, Any],
                 legend_col: float = 260.0, zh: bool = False) -> float:
    """Draw the legend and return its bottom y. Glosses wrap to the legend column
    width so a long gloss can never overflow the canvas. When `zh` is set (the
    figure text is Chinese), section headers and glosses are localized."""
    cfg = cfg or {}
    tr = (lambda g: GLOSS_ZH.get(g, g)) if zh else (lambda g: g)
    used_rels = {}
    for r in relations:
        t = r.get("type", "unknown")
        used_rels.setdefault(t, tr(RELATION_TYPES.get(t, RELATION_TYPES["unknown"])["gloss"]))
    used_ent = {}
    for e in entities:
        t = e.get("type", "equipment")
        used_ent.setdefault(t, tr(ENTITY_TYPES.get(t, ENTITY_TYPES["equipment"])["gloss"]))
    y = 30
    ax.text(x0, y, "图例" if zh else "Legend", fontsize=fs, fontweight="bold", color="#333333")
    y += 52
    # relation text sits at x0+56; leave a right margin inside the column
    rel_line_h = LINE_H * ((fs - 3) / 10.0)
    rel_max_w = max(60.0, legend_col - 96.0)
    for t, gloss in sorted(used_rels.items()):
        rt = RELATION_TYPES.get(t, RELATION_TYPES["unknown"])
        ls = ":" if rt["linestyle"] == "dashed" else ("-." if rt["linestyle"] == "dotted" else "-")
        lines = _label_lines(gloss, fs - 3, max_w=rel_max_w)
        first_y = y + rel_line_h / 2
        if rt["endpoint"] == "arrow":
            a = FancyArrowPatch((x0, first_y), (x0 + 46, first_y), arrowstyle="-|>",
                                mutation_scale=12, color="#333333", lw=1.5, ls=ls)
        else:
            a = FancyArrowPatch((x0, first_y), (x0 + 46, first_y), arrowstyle="-",
                                color="#333333", lw=1.5, ls=ls)
        ax.add_patch(a)
        for j, ln in enumerate(lines):
            ax.text(x0 + 56, y + j * rel_line_h, ln, fontsize=fs - 3,
                    color="#333333", va="center")
        y += len(lines) * rel_line_h + 16
    y += 18
    ax.text(x0, y, "节点形状" if zh else "Node shapes", fontsize=fs - 1, fontweight="bold", color="#333333")
    y += 40
    # entity text sits at x0+24; leave a right margin inside the column
    ent_line_h = LINE_H * ((fs - 4) / 10.0)
    ent_max_w = max(60.0, legend_col - 64.0)
    for t, gloss in sorted(used_ent.items()):
        info = ENTITY_TYPES.get(t, ENTITY_TYPES["equipment"])
        shape = info["shape"]
        lines = _label_lines(gloss, fs - 4, max_w=ent_max_w)
        first_y = y + ent_line_h / 2
        if shape == "circle":
            ax.add_patch(Circle((x0 + 9, first_y), 7.5, fill=True, facecolor=info["fill"],
                                edgecolor=info["stroke"], lw=1.2))
        elif shape == "ellipse":
            ax.add_patch(Ellipse((x0 + 9, first_y), 22, 14, fill=True, facecolor=info["fill"],
                                 edgecolor=info["stroke"], lw=1.2))
        elif shape == "diamond":
            ax.add_patch(RegularPolygon((x0 + 9, first_y), 4, radius=9, orientation=np.pi / 4,
                                        fill=True, facecolor=info["fill"],
                                        edgecolor=info["stroke"], lw=1.2))
        elif shape == "parallelogram":
            ax.add_patch(Polygon([(x0, first_y + 7), (x0 + 5, first_y - 7), (x0 + 18, first_y - 7),
                                  (x0 + 13, first_y + 7)],
                                 closed=True, facecolor=info["fill"], edgecolor=info["stroke"], lw=1.2))
        elif shape == "hexagon":
            ax.add_patch(Polygon([(x0, first_y), (x0 + 4, first_y - 7), (x0 + 14, first_y - 7),
                                  (x0 + 18, first_y), (x0 + 14, first_y + 7), (x0 + 4, first_y + 7)],
                                 closed=True, facecolor=info["fill"], edgecolor=info["stroke"], lw=1.2))
        elif shape in ("rounded_rect", "step"):
            ax.add_patch(FancyBboxPatch((x0, first_y - 7), 18, 14, boxstyle="round,pad=0,rounding_size=4",
                                        fill=True, facecolor=info["fill"], edgecolor=info["stroke"], lw=1.2))
        else:
            ax.add_patch(Rectangle((x0, first_y - 7), 18, 14, fill=True, facecolor=info["fill"],
                                   edgecolor=info["stroke"], lw=1.2))
        for j, ln in enumerate(lines):
            ax.text(x0 + 24, y + j * ent_line_h, ln, fontsize=fs - 4,
                    color="#333333", va="center")
        y += len(lines) * ent_line_h + 14
    # data-encoding legend: render the declared visual-channel -> value mappings
    de = cfg.get("data_encoding") or []
    if de:
        y += 8
        ax.text(x0, y, "数据编码" if zh else "Data encoding", fontsize=fs - 1, fontweight="bold", color="#333333")
        y += 36
        for s in de:
            for ln in _label_lines(s, fs - 4, max_w=legend_col - 64):
                ax.text(x0, y, "• " + ln, fontsize=fs - 4, color="#333333", va="center")
                y += 30
        y += 6
    return y


def _data_encoding_rendered(spec: Dict[str, Any], svg_content: str,
                            legend_de: List[str]) -> bool:
    """True if the Data encoding legend section is drawn and each declared mapping
    string's first rendered (wrapped) line actually appears in the SVG. Using the
    first wrapped line (not the full string or a fixed prefix) survives line
    wrapping that splits a mapping across <text> elements."""
    if "Data encoding" not in svg_content and "数据编码" not in svg_content:
        return False
    fs = (spec.get("style") or {}).get("font", {}).get("size", 10)
    for s in legend_de:
        lines = _label_lines(str(s), fs - 4, max_w=236)
        first = lines[0].strip() if lines else ""
        if not first or first not in svg_content:
            return False
    return True


# --------------------------------------------------------------------------- #
# Chart support (reused)
# --------------------------------------------------------------------------- #

def _inline_table(data: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    """Turn an inline data spec (rows/values) into a list of row dicts."""
    rows = data.get("rows")
    values = data.get("values")
    if rows is None and values is not None:
        rows = values
    if rows is None:
        return None
    if isinstance(rows, dict):
        # {"col": [v1, v2, ...]} form: broadcast to rows
        cols = {k: (v if isinstance(v, list) else [v]) for k, v in rows.items()}
        n = max((len(v) for v in cols.values()), default=0)
        return [dict(zip(cols.keys(), (v[i] if i < len(v) else None for v in cols.values())))
                for i in range(n)]
    if not isinstance(rows, list) or not rows:
        return []
    if all(isinstance(r, dict) for r in rows):
        return [dict(r) for r in rows]
    # list-of-lists: first row is the header if it looks like strings
    if all(isinstance(r, (list, tuple)) for r in rows):
        headers = [str(h) for h in rows[0]]
        return [dict(zip(headers, [v for v in r])) for r in rows[1:]]
    return []


def _get_table(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Read the chart data from an inline spec or a file."""
    if isinstance(data, dict) and ("rows" in data or "values" in data):
        return _inline_table(data) or []
    path = data.get("path") if isinstance(data, dict) else data
    if not path:
        raise ValueError("chart data needs a path or inline rows/values")
    return load_table(path, data.get("sheet") if isinstance(data, dict) else None)


def _num(v: Any) -> Optional[float]:
    """Coerce a cell to float, returning None for null/empty/non-numeric."""
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _error_offsets(err: Dict[str, Any], table: List[Dict[str, Any]],
                   values: List[float]) -> Tuple[Optional[List[float]], Optional[List[float]], Optional[str]]:
    """Return (lowers, uppers, kind): per-point downward/upward error offsets.
    - `column` (symmetric): lowers[i] == uppers[i] == value (SD/SEM/CI half-width).
    - `lower_column` + `upper_column` (asymmetric): absolute lower/upper bounds,
      converted to offsets from the point estimate (max 0 guards a bad bound)."""
    kind = err.get("kind")
    col = err.get("column")
    lo_col = err.get("lower_column")
    hi_col = err.get("upper_column")
    if lo_col and hi_col:
        lo_raw = [_num(r.get(lo_col)) for r in table]
        hi_raw = [_num(r.get(hi_col)) for r in table]
        lowers, uppers = [], []
        for v, lo, hi in zip(values, lo_raw, hi_raw):
            if v != v or lo is None or hi is None:
                lowers.append(None); uppers.append(None); continue
            lowers.append(max(0.0, v - lo))
            uppers.append(max(0.0, hi - v))
        return lowers, uppers, kind
    if col:
        vals = [_num(r.get(col)) for r in table]
        return vals, list(vals), kind
    return None, None, kind


def load_table(path: str, sheet: Optional[str] = None) -> List[Dict[str, Any]]:
    import csv
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        data = json.load(open(path, encoding="utf-8"))
        return data if isinstance(data, list) else data.get("rows", [])
    if ext in (".xlsx", ".xlsm", ".xls"):
        try:
            import openpyxl  # type: ignore
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            ws = wb[sheet] if sheet else wb.worksheets[0]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                return []
            headers = [str(h) if h is not None else "" for h in rows[0]]
            return [dict(zip(headers, [v for v in r])) for r in rows[1:]]
        except ImportError:
            try:
                import pandas as pd  # type: ignore
                df = pd.read_excel(path, sheet_name=sheet or 0)
                return df.to_dict("records")
            except ImportError:
                raise RuntimeError("reading .xlsx needs openpyxl or pandas; transcribe to CSV first")
    delim = "\t" if ext in (".tsv", ".txt") else ","
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [dict(r) for r in csv.DictReader(fh, delimiter=delim)]


def render_bar_chart(spec: Dict[str, Any], out_dir: str, base_name: str) -> Tuple[str, List[Dict[str, Any]], List[float]]:
    _reset_glyphs()
    _set_rc(apply_style(spec.get("style")))
    table = _get_table(spec.get("data") or {})
    data_ref = spec["data"].get("path") if isinstance(spec.get("data"), dict) else None
    xcol = spec.get("x", {}).get("column")
    ycol = spec.get("y", {}).get("column")
    if not xcol or not ycol:
        raise ValueError("bar chart spec needs x.column and y.column")
    if table:
        keys = set(table[0].keys())
        missing = [c for c in (xcol, ycol) if c not in keys]
        if missing:
            raise ValueError(f"chart column(s) not in data: {missing}; available: {sorted(keys)}")
    labels = [str(r.get(xcol, "")) for r in table]
    raw_values = [_num(r.get(ycol)) for r in table]
    values = [v if v is not None else float("nan") for v in raw_values]
    err = spec.get("error") or {}
    err_lows, err_highs, err_kind = _error_offsets(err, table, values)
    yerr = None
    if err_lows is not None:
        yerr = [[v if v is not None else 0.0 for v in err_lows],
                [v if v is not None else 0.0 for v in err_highs]]

    fig, ax = plt.subplots(figsize=tuple(spec.get("figsize", [4.5, 3.2])))
    bars = ax.bar(labels, values, yerr=yerr, capsize=4, color="#4477aa",
                  error_kw={"elinewidth": 1.4})
    for i, b in enumerate(bars):
        b.set_gid(f"bar:{i}:shape")
    ax.set_xlabel((spec.get("x") or {}).get("label", xcol))
    ylabel = (spec.get("y") or {}).get("label", ycol)
    if (spec.get("y") or {}).get("unit"):
        ylabel += f" ({spec['y']['unit']})"
    ax.set_ylabel(ylabel)
    # wrap a long title so it can never overflow the canvas right edge
    _title = str(spec.get("title", ""))
    ax.set_title("\n".join(textwrap.wrap(_title, width=42)) if _title else "")
    # print the numeric value above each bar (data encoding: readable + checkable)
    for i, v in enumerate(values):
        if v == v:
            t = ax.text(i, v, f"{v:g}", ha="center", va="bottom", fontsize=8)
            t.set_gid(f"bar:{i}:value")
    fig.tight_layout()

    glyphs = [{"glyph_id": f"bar_{i}", "kind": "bar", "series": str(r.get(xcol, "")),
               "source": {"file": data_ref or "inline", "column": ycol, "row": i,
                          "value": raw_values[i],
                          "error_lower": err_lows[i] if err_lows else None,
                          "error_upper": err_highs[i] if err_highs else None,
                          "error_kind": err_kind if (err_lows or err_highs) else None},
               "encoding": {"x": str(r.get(xcol, "")), "height": values[i]}}
              for i, r in enumerate(table)]

    sig_specs = spec.get("significance") or []
    if sig_specs:
        bar_x = {str(lbl): float(b.get_x()) + float(b.get_width()) / 2 for lbl, b in zip(labels, bars)}
        top = max(v + (h if h else 0.0) for v, h in zip(values, err_highs)) if err_highs else max(values)
        # bracket spacing scales with the data range, so small values don't push
        # the brackets far above the bars (and don't blow up the y-axis)
        step = max(top * 0.15, 0.3)
        bracket_h = max(step * 0.4, 0.15)
        for i, s in enumerate(sig_specs):
            between = s.get("between") or s.get("pair") or []
            if len(between) == 2 and str(between[0]) in bar_x and str(between[1]) in bar_x:
                x1, x2 = bar_x[str(between[0])], bar_x[str(between[1])]
                y0 = top + step * (i + 1)
                ax.plot([x1, x1, x2, x2], [y0, y0 + bracket_h, y0 + bracket_h, y0],
                        color="#333333", lw=1.2)
                ax.text((x1 + x2) / 2, y0 + bracket_h, s.get("label", "*"),
                        ha="center", va="bottom", fontsize=10)
                src = dict(s.get("source") or {})
                if s.get("p") is not None:
                    src.setdefault("p", s.get("p"))
                glyphs.append({"glyph_id": f"sig_{i}", "kind": "significance",
                               "series": f"{between[0]} vs {between[1]}",
                               "source": src, "p": s.get("p"),
                               "encoding": {"between": between, "label": s.get("label", "*")}})
    bar_heights = [float(b.get_height()) for b in bars]
    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, f"{base_name}.svg")
    fig.savefig(svg_path, format="svg", metadata={"Date": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.pdf"), format="pdf",
                metadata={"CreationDate": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.png"), dpi=300)
    plt.close(fig)
    _inject_svg_layers(svg_path, base_name,
                       {"bars": len(bars),
                        "significance": sum(1 for g in glyphs if g.get("kind") == "significance")},
                       spec)
    return svg_path, glyphs, bar_heights


def render_line_chart(spec: Dict[str, Any], out_dir: str, base_name: str) -> Tuple[str, List[Dict[str, Any]], Optional[List[float]]]:
    _reset_glyphs()
    _set_rc(apply_style(spec.get("style")))
    table = _get_table(spec.get("data") or {})
    data_ref = spec["data"].get("path") if isinstance(spec.get("data"), dict) else None
    xcol = spec.get("x", {}).get("column")
    ycol = spec.get("y", {}).get("column")
    if not xcol or not ycol:
        raise ValueError("line chart spec needs x.column and y.column")
    if table:
        keys = set(table[0].keys())
        missing = [c for c in (xcol, ycol) if c not in keys]
        if missing:
            raise ValueError(f"chart column(s) not in data: {missing}; available: {sorted(keys)}")
    x_raw = [r.get(xcol, "") for r in table]
    try:
        xs = [float(x or 0) for x in x_raw]
        categorical = False
    except (TypeError, ValueError):
        xs = [float(i) for i in range(len(x_raw))]
        categorical = True
    raw_ys = [_num(r.get(ycol)) for r in table]
    ys = [y if y is not None else float("nan") for y in raw_ys]
    err = spec.get("error") or {}
    err_lows, err_highs, err_kind = _error_offsets(err, table, ys)
    yerr = None
    if err_lows is not None:
        yerr = [[v if v is not None else 0.0 for v in err_lows],
                [v if v is not None else 0.0 for v in err_highs]]

    is_scatter = (spec.get("chart_type") or "").lower() == "scatter"
    fig, ax = plt.subplots(figsize=tuple(spec.get("figsize", [4.5, 3.2])))
    # shaded confidence band between lower/upper bounds (non-inverted axis)
    if err_lows and any(l is not None for l in err_lows):
        bx, blo, bhi = [], [], []
        for i, y in enumerate(ys):
            if y == y and err_lows[i] is not None:
                bx.append(xs[i])
                blo.append(y - err_lows[i])
                bhi.append(y + err_highs[i])
        if len(bx) > 1:
            ax.fill_between(bx, blo, bhi, color="#4477aa", alpha=0.15, lw=0)
    ax.errorbar(xs, ys, yerr=yerr, marker="o", linestyle="none" if is_scatter else "-",
                capsize=3, color="#4477aa", markersize=5, linewidth=1.6)
    if categorical:
        ax.set_xticks(xs)
        ax.set_xticklabels([str(x) for x in x_raw])
    ax.set_xlabel((spec.get("x") or {}).get("label", xcol))
    ylabel = (spec.get("y") or {}).get("label", ycol)
    if (spec.get("y") or {}).get("unit"):
        ylabel += f" ({spec['y']['unit']})"
    ax.set_ylabel(ylabel)
    # wrap a long title so it can never overflow the canvas right edge
    _title = str(spec.get("title", ""))
    ax.set_title("\n".join(textwrap.wrap(_title, width=42)) if _title else "")
    fig.tight_layout()

    glyphs = [{"glyph_id": f"point_{i}", "kind": "point", "series": str(x_raw[i]),
               "source": {"file": data_ref or "inline", "column": ycol, "row": i,
                          "x": x_raw[i], "x_pos": xs[i], "value": raw_ys[i],
                          "error_lower": err_lows[i] if err_lows else None,
                          "error_upper": err_highs[i] if err_highs else None,
                          "error_kind": err_kind if (err_lows or err_highs) else None},
               "encoding": {"x": xs[i], "y": ys[i]}}
              for i in range(len(table))]
    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, f"{base_name}.svg")
    fig.savefig(svg_path, format="svg", metadata={"Date": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.pdf"), format="pdf",
                metadata={"CreationDate": None})
    fig.savefig(os.path.join(out_dir, f"{base_name}.png"), dpi=300)
    plt.close(fig)
    _inject_svg_layers(svg_path, base_name, {"points": len(table)}, spec)
    return svg_path, glyphs, None


# --------------------------------------------------------------------------- #
# Validation (real evidence)
# --------------------------------------------------------------------------- #

def verify_rendered_outputs(out_dir: str, base_name: str) -> List[Dict[str, str]]:
    checks: List[Dict[str, str]] = []

    def check(name, ok, detail):
        checks.append({"name": name, "status": "pass" if ok else "fail", "detail": detail})

    png_path = os.path.join(out_dir, f"{base_name}.png")
    if not os.path.exists(png_path):
        check("png_exists", False, "PNG missing")
    else:
        check("png_exists", True, f"{os.path.getsize(png_path)} bytes")
        try:
            arr = plt.imread(png_path)
            rgb = arr[..., :3] if arr.ndim >= 3 else arr
            frac = float((rgb.max(axis=-1) < 0.95).mean())
            check("png_not_blank", frac > 0.005, f"non-white pixel fraction {frac:.4f}")
        except Exception as exc:
            check("png_not_blank", False, f"cannot read PNG: {exc}")

    pdf_path = os.path.join(out_dir, f"{base_name}.pdf")
    check("pdf_exists", os.path.exists(pdf_path), "PDF present" if os.path.exists(pdf_path) else "PDF missing")
    if os.path.exists(pdf_path):
        with open(pdf_path, "rb") as fh:
            pdf_bytes = fh.read()
        # a blank matplotlib page is ~1.2 KB with no font resource; a real
        # figure is much larger and references an embedded font (/F<number>).
        has_font = bool(re.search(rb"/F\d+", pdf_bytes)) or (b"TJ" in pdf_bytes) or (b"Tj" in pdf_bytes)
        check("pdf_non_trivial", len(pdf_bytes) > 2000 and has_font,
              f"PDF {len(pdf_bytes)} bytes, font-reference {'present' if has_font else 'MISSING'}")

    svg_path = os.path.join(out_dir, f"{base_name}.svg")
    check("svg_exists", os.path.exists(svg_path), "SVG present" if os.path.exists(svg_path) else "SVG missing")
    if os.path.exists(svg_path):
        with open(svg_path, encoding="utf-8") as fh:
            svg = fh.read()
        check("svg_has_text", svg.count("<text") > 0, f"{svg.count('<text')} <text> elements")
        # no text may fall outside the canvas: detects legend/panel overflow
        # (both the bottom edge and the right edge, which a long unwrapped gloss
        #  can exceed)
        m = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg)
        if m:
            w, h = float(m.group(1)), float(m.group(2))
            ys = [float(y) for y in re.findall(r'<text[^>]*\by="([-\d.]+)"', svg)]
            if ys:
                max_y = max(ys)
                check("text_within_canvas", max_y <= h + 1.0,
                      f"max text y {max_y:.1f} within canvas height {h:.1f}"
                      if max_y <= h + 1.0 else
                      f"max text y {max_y:.1f} exceeds canvas height {h:.1f}")
            else:
                check("text_within_canvas", True, "no text y found")
            # horizontal overflow: estimate each text's right edge from its
            # font-size, anchor and content, then compare with the canvas width
            rights, worst = [], ("", 0.0, "")
            for tm in re.finditer(r'<text([^>]*)>', svg):
                tag = tm.group(1)
                xm = re.search(r'\bx="([-\d.]+)"', tag)
                if not xm:
                    continue
                x = float(xm.group(1))
                fsm = re.search(r'font-size:\s*([\d.]+)px', tag)
                fs = float(fsm.group(1)) if fsm else 10.0
                am = re.search(r'text-anchor:\s*(\w+)', tag)
                anchor = am.group(1) if am else "start"
                close = svg.find("</text>", tm.end())
                content = re.sub(r"<[^>]+>", "", svg[tm.end():close])
                tw = sum((1.0 if ord(c) > 0x2E80 else 0.57) for c in content) * fs
                right = x + (0.0 if anchor == "end" else tw / 2.0 if anchor == "middle" else tw)
                rights.append(right)
                if right > worst[1]:
                    worst = (content.strip(), right, anchor)
            if rights:
                max_right = max(rights)
                check("text_x_within_canvas", max_right <= w + 1.0,
                      f"max text right edge {max_right:.1f} within canvas width {w:.1f}"
                      if max_right <= w + 1.0 else
                      f"text '{worst[0][:40]}' right edge {max_right:.1f} exceeds canvas width {w:.1f}")
            else:
                check("text_x_within_canvas", True, "no text x found")
        else:
            check("text_within_canvas", True, "no viewBox to check")
            check("text_x_within_canvas", True, "no viewBox to check")
    return checks


def validate_figure(spec: Dict[str, Any], glyphs: List[Dict[str, Any]], svg_path: str) -> List[Dict[str, str]]:
    checks: List[Dict[str, str]] = []

    def check(name, ok, detail, status=None):
        st = status or ("pass" if ok else "fail")
        checks.append({"name": name, "status": st, "detail": detail})

    entities = spec.get("entities") or []
    relations = spec.get("relations") or []
    eids = {e["id"] for e in entities}

    check("entities_present", len(entities) > 0, f"{len(entities)} entities")
    bad_ent = [e.get("id") for e in entities if e.get("type") not in ENTITY_TYPES]
    check("entity_types_valid", not bad_ent, f"invalid entity types: {bad_ent or 'none'}")
    check("relations_present", len(relations) > 0, f"{len(relations)} relations")
    bad_rel = [r.get("id", i) for i, r in enumerate(relations) if r.get("type") not in RELATION_TYPES]
    check("relation_types_valid", not bad_rel, f"invalid relation types: {bad_rel or 'none'}")

    # diversity guard: every node the same kind / every edge the same kind
    if len(entities) >= 3 and len({e.get("type") for e in entities}) == 1:
        check("entity_types_distinguished", False,
              f"all {len(entities)} entities are one type; confirm equipment/material/stage/step are not collapsed",
              status="warn")
    if len(relations) >= 3 and len({r.get("type") for r in relations}) == 1:
        check("relation_types_distinguished", False,
              f"all {len(relations)} relations are one kind; confirm connect/flow/sequence/dependency are not collapsed",
              status="warn")

    no_dir = [r.get("id", i) for i, r in enumerate(relations) if not r.get("direction")]
    check("relations_have_direction", not no_dir, f"relations missing direction: {no_dir or 'none'}")
    dangling = [r.get("id", i) for i, r in enumerate(relations)
                if r.get("from") not in eids or r.get("to") not in eids]
    check("relations_resolve_entities", not dangling, f"dangling endpoints: {dangling or 'none'}")
    no_src_e = [e["id"] for e in entities if not (e.get("source") or e.get("inferred"))]
    check("entities_have_source", not no_src_e, f"entities without source: {no_src_e or 'none'}")
    no_src_r = [r.get("id", i) for i, r in enumerate(relations) if not (r.get("source") or r.get("inferred"))]
    check("relations_have_source", not no_src_r, f"relations without source: {no_src_r or 'none'}")

    # arrow endpoint matches relation type (from glyph encoding)
    for g in glyphs:
        if g.get("kind") == "relation":
            rt = RELATION_TYPES.get(g.get("type"), RELATION_TYPES["unknown"])
            enc = g.get("encoding", {})
            if enc.get("endpoint") != rt["endpoint"] or enc.get("linestyle") != rt["linestyle"]:
                check("arrow_matches_relation", False,
                      f"relation {g['glyph_id']} ({g.get('type')}) encoding mismatch")
                break
    else:
        check("arrow_matches_relation", True, "relation endpoints/linestyles match their types")

    # every entity appears as a rendered glyph, and glyphs carry source
    n_ent_glyph = sum(1 for g in glyphs if g.get("kind") == "entity")
    check("glyphs_match_entities", n_ent_glyph == len(entities),
          f"{n_ent_glyph} entity glyphs vs {len(entities)} entities")
    no_src_g = [g.get("glyph_id") for g in glyphs if g.get("kind") in ("entity", "relation")
                and not (g.get("source"))]
    check("glyphs_have_source", not no_src_g, f"glyphs without source: {no_src_g or 'none'}")

    # every entity's label is actually drawn in the SVG (not an empty box).
    # Labels may wrap across lines/<text> elements, so compare after flattening.
    with open(svg_path, encoding="utf-8") as fh:
        svg_content = fh.read()
    flat = _svg_text_flat(svg_content)
    missing_labels = []
    for e in entities:
        label = str(e.get("label", e["id"])).strip()
        token = "".join(label.split())
        if not token or token not in flat:
            missing_labels.append(e["id"])
    check("entity_labels_in_svg", not missing_labels,
          f"entity labels not drawn in SVG: {missing_labels or 'none'}")

    # placeholder text guard
    texts = [str(spec.get("title") or "")]
    texts += [str(e.get("label", "")) for e in entities]
    bad = [t for t in texts if any(tok in t.lower() for tok in PLACEHOLDER_TOKENS)]
    check("no_placeholder_labels", not bad, f"placeholders: {bad or 'none'}")

    # legend presence
    legend_on = (spec.get("legend") or {}).get("show", True)
    if legend_on and (entities or relations):
        svg = open(svg_path, encoding="utf-8").read()
        has_legend = (">Legend<" in svg) or (">图例<" in svg)
        check("legend_present", has_legend,
              "legend block drawn" if has_legend else "legend missing from SVG")

    # data encoding: a custom color/size or an explicit encoding overrides the
    # type's default visual, so it encodes a value and needs a legend mapping.
    coded = [e["id"] for e in entities
             if e.get("color") or e.get("encoding") or e.get("size") or e.get("width")]
    coded_edges = [r.get("id") for r in relations
                   if r.get("color") or r.get("width")]
    legend_de = (spec.get("legend") or {}).get("data_encoding") or []
    if coded or coded_edges:
        drawn = _data_encoding_rendered(spec, svg_content, legend_de)
        check("data_encoding_declared", bool(legend_de) and drawn,
              f"coded {coded or coded_edges} -> data_encoding declared={bool(legend_de)} rendered={drawn}")
    elif legend_de:
        drawn = _data_encoding_rendered(spec, svg_content, legend_de)
        check("data_encoding_declared", drawn,
              "data-encoding legend declared and rendered" if drawn else "declared but not rendered in SVG")

    # flowchart: step numbering present when steps exist
    steps = [e for e in entities if e.get("type") == "step"]
    if steps and spec.get("figure_type") == "flowchart":
        check("steps_numbered", all(e.get("step_number") for e in steps),
              f"{sum(1 for e in steps if e.get('step_number'))}/{len(steps)} steps numbered")
    return checks


def validate_chart(spec: Dict[str, Any], glyphs: List[Dict[str, Any]],
                   bar_heights: Optional[List[float]] = None) -> List[Dict[str, str]]:
    checks: List[Dict[str, str]] = []

    def check(name, ok, detail):
        checks.append({"name": name, "status": "pass" if ok else "fail", "detail": detail})

    data_glyphs = [g for g in glyphs if g.get("kind") in ("bar", "point")]
    n_val = sum(1 for g in data_glyphs if isinstance(g.get("source", {}).get("value"), (int, float)))
    check("glyphs_have_source_value", n_val == len(data_glyphs) and n_val > 0,
          f"{n_val}/{len(data_glyphs)} data glyphs carry a numeric source value")
    n_null = sum(1 for g in data_glyphs if g.get("source", {}).get("value") is None)
    check("no_null_glyphs", n_null == 0, f"{n_null} data glyphs have a null value")

    if bar_heights:
        src_vals = [float(g["source"]["value"]) for g in glyphs
                    if isinstance(g.get("source", {}).get("value"), (int, float))]
        ok = (len(bar_heights) == len(src_vals)
              and all(abs(a - b) <= 1e-6 * max(1.0, abs(b)) for a, b in zip(bar_heights, src_vals)))
        check("bar_heights_match_source", ok,
              f"rendered {len(bar_heights)} bar heights vs {len(src_vals)} source values: "
              f"{'MATCH' if ok else 'MISMATCH'}")

    sig_glyphs = [g for g in glyphs if g.get("kind") == "significance"]
    if sig_glyphs:
        n_sig_src = sum(1 for g in sig_glyphs if g.get("source"))
        check("significance_has_source", n_sig_src == len(sig_glyphs),
              f"{n_sig_src}/{len(sig_glyphs)} significance marks carry a source")

    y = spec.get("y") or {}
    if y.get("unit"):
        check("y_unit_or_declared", True, f"y unit: {y.get('unit')}")
    elif y.get("dimensionless"):
        check("y_unit_or_declared", True, "y dimensionless (explicitly declared)")
    else:
        check("y_unit_or_declared", False, "y unit missing (confirm dimensionless vs omitted)")

    if spec.get("error"):
        ek = (spec.get("error") or {}).get("kind")
        check("error_kind_recorded", bool(ek),
              f"error kind: {ek or 'MISSING (error column declared but kind not stated)'}")

    texts = [str(spec.get("title") or "")]
    texts += [str((spec.get("x") or {}).get("label") or ""), str((spec.get("y") or {}).get("label") or "")]
    bad = [t for t in texts if any(tok in t.lower() for tok in PLACEHOLDER_TOKENS)]
    check("no_placeholder_labels", not bad, f"placeholders: {bad or 'none'}")
    return checks


def validate_abstract(spec: Dict[str, Any], glyphs: List[Dict[str, Any]],
                      svg_path: str) -> List[Dict[str, str]]:
    """Panel-level self-check for graphical abstracts (question → method →
    result → conclusion reading order)."""
    checks: List[Dict[str, str]] = []

    def check(name, ok, detail, status=None):
        st = status or ("pass" if ok else "fail")
        checks.append({"name": name, "status": st, "detail": detail})

    panels = spec.get("panels") or []
    check("panels_present", len(panels) > 0, f"{len(panels)} panels")
    check("panels_have_content", all(
        (p.get("entities") or p.get("relations") or p.get("data") or p.get("points")
         or p.get("text")) for p in panels),
        f"{sum(1 for p in panels if p.get('entities') or p.get('relations') or p.get('data') or p.get('points') or p.get('text'))}/{len(panels)} panels have content")

    # four elements coverage (question / method / result / conclusion). The
    # graphical-abstract rubric requires all four in reading order, so a missing
    # element is a hard failure (honest "partial"), not a silent pass.
    titles = " ".join(str(p.get("title", "")) + " " + str(p.get("id", "")) for p in panels).lower()
    elem_keys = {
        "question": ("question", "research question", "问题", "研究问题", "objective", "goal"),
        "method": ("method", "methods", "approach", "workflow", "mechanism", "pathway",
                   "diagram", "方法", "路线", "机制", "通路", "示意图", "strategy"),
        "result": ("result", "results", "finding", "data", "结果", "数据"),
        "conclusion": ("conclusion", "conclusions", "takeaway", "significance", "结论", "意义"),
    }
    for name, keys in elem_keys.items():
        ok = any(k in titles for k in keys)
        check(f"element_{name}", ok,
              f"'{name}' panel detected" if ok else f"'{name}' panel not declared")

    all_ents, all_rels = [], []
    for p in panels:
        all_ents += p.get("entities") or []
        all_rels += p.get("relations") or []

    if len(all_ents) > 0:
        check("entities_present", True, f"{len(all_ents)} entities across panels")
    else:
        check("entities_present", False, "0 entities (text/chart-only abstract is allowed)",
              status="warn")
    bad_ent = [(p.get("id"), e.get("id")) for p in panels for e in (p.get("entities") or [])
               if e.get("type") not in ENTITY_TYPES]
    check("entity_types_valid", not bad_ent, f"invalid entity types: {bad_ent or 'none'}")
    bad_rel = [(p.get("id"), r.get("id", "?")) for p in panels for r in (p.get("relations") or [])
               if r.get("type") not in RELATION_TYPES]
    check("relation_types_valid", not bad_rel, f"invalid relation types: {bad_rel or 'none'}")
    if len(all_rels) > 0:
        check("relations_present", True, f"{len(all_rels)} relations across panels")
    else:
        check("relations_present", False, "0 relations (chart/text-only abstract is allowed)",
              status="warn")

    # per-panel direction + dangling-endpoint + arrow-encoding checks
    no_dir = []
    dangling = []
    for p in panels:
        eids = {e["id"] for e in (p.get("entities") or [])}
        for r in (p.get("relations") or []):
            if not r.get("direction"):
                no_dir.append(f"{p.get('id')}:{r.get('id', '?')}")
            if r.get("from") not in eids or r.get("to") not in eids:
                dangling.append(f"{p.get('id')}:{r.get('id', '?')}")
    check("relations_have_direction", not no_dir, f"relations missing direction: {no_dir or 'none'}")
    check("relations_resolve_entities", not dangling, f"dangling endpoints: {dangling or 'none'}")
    for g in glyphs:
        if g.get("kind") == "relation":
            rt = RELATION_TYPES.get(g.get("type"), RELATION_TYPES["unknown"])
            enc = g.get("encoding", {})
            if enc.get("endpoint") != rt["endpoint"] or enc.get("linestyle") != rt["linestyle"]:
                check("arrow_matches_relation", False,
                      f"relation {g['glyph_id']} ({g.get('type')}) encoding mismatch")
                break
    else:
        check("arrow_matches_relation", True, "relation endpoints/linestyles match their types")

    no_src_e = [(p.get("id"), e["id"]) for p in panels for e in (p.get("entities") or [])
                if not (e.get("source") or e.get("inferred"))]
    check("entities_have_source", not no_src_e, f"entities without source: {no_src_e or 'none'}")
    no_src_r = [(p.get("id"), r.get("id", "?")) for p in panels for r in (p.get("relations") or [])
                if not (r.get("source") or r.get("inferred"))]
    check("relations_have_source", not no_src_r, f"relations without source: {no_src_r or 'none'}")

    n_ent_glyph = sum(1 for g in glyphs if g.get("kind") == "entity")
    check("glyphs_match_entities", n_ent_glyph == len(all_ents),
          f"{n_ent_glyph} entity glyphs vs {len(all_ents)} entities")
    no_src_g = [g.get("glyph_id") for g in glyphs
                if g.get("kind") in ("entity", "relation", "bar", "point", "bullet") and not g.get("source")]
    check("glyphs_have_source", not no_src_g, f"glyphs without source: {no_src_g or 'none'}")

    with open(svg_path, encoding="utf-8") as fh:
        svg_content = fh.read()

    # chart-panel data checks (numbers must trace to source, no nulls)
    bar_glyphs = [g for g in glyphs if g.get("kind") in ("bar", "point")]
    if bar_glyphs:
        n_val = sum(1 for g in bar_glyphs if isinstance(g.get("source", {}).get("value"), (int, float)))
        check("glyphs_have_source_value", n_val == len(bar_glyphs) and n_val > 0,
              f"{n_val}/{len(bar_glyphs)} bars carry a numeric source value")
        n_null = sum(1 for g in bar_glyphs if g.get("source", {}).get("value") is None)
        check("no_null_glyphs", n_null == 0, f"{n_null} bars have a null value")
        # drawn bar value must equal the recorded source value (glyph-map consistency)
        mismatch = [g["glyph_id"] for g in bar_glyphs
                    if isinstance(g.get("source", {}).get("value"), (int, float))
                    and abs(float(g["encoding"].get("value", float("nan"))) - float(g["source"]["value"])) > 1e-9]
        check("bar_heights_match_source", not mismatch,
              f"{len(bar_glyphs) - len(mismatch)}/{len(bar_glyphs)} bars match their source value; mismatch={mismatch or 'none'}")
        # the numeric value must actually be printed on the figure, not only in the
        # glyph map; dense line series thin their labels, so only require the
        # points that were marked `value_label: true`
        not_printed = [g["glyph_id"] for g in bar_glyphs
                       if g.get("encoding", {}).get("value_label", True)
                       and isinstance(g.get("source", {}).get("value"), (int, float))
                       and f"{g['source']['value']:g}" not in svg_content]
        check("bar_values_in_svg", not not_printed,
              f"{len(bar_glyphs) - len(not_printed)}/{len(bar_glyphs)} bar/point values printed on the figure; missing={not_printed or 'none'}")
    # error bars must record their kind (SD / SEM / CI)
    for p in panels:
        errspec = p.get("error") or {}
        has_err = bool(errspec.get("column") or (errspec.get("lower_column") and errspec.get("upper_column")))
        if p.get("kind") in ("chart", "bar") and has_err:
            ek = errspec.get("kind")
            check("error_kind_recorded", bool(ek),
                  f"panel '{p.get('id')}' error declared but kind not stated")
            break

    # significance declared must actually produce a bracket glyph
    sig_declared = [p.get("id") for p in panels if p.get("significance")]
    if sig_declared:
        sig_glyphs = [g for g in glyphs if g.get("kind") == "significance"]
        check("significance_recorded", len(sig_glyphs) > 0,
              f"{len(sig_glyphs)} significance bracket(s) drawn for {sig_declared or 'none'}")

    # placeholder guard across title, panel titles, entity labels, text points
    texts = [str(spec.get("title") or "")]
    for p in panels:
        texts.append(str(p.get("title") or ""))
        for e in (p.get("entities") or []):
            texts.append(str(e.get("label", "")))
        for pt in (p.get("points") or []):
            texts.append(str(pt if isinstance(pt, str) else pt.get("text", "")))
    bad = [t for t in texts if any(tok in t.lower() for tok in PLACEHOLDER_TOKENS)]
    check("no_placeholder_labels", not bad, f"placeholders: {bad or 'none'}")

    # entity labels drawn in SVG. Labels may wrap across lines/<text> elements,
    # so compare against the flattened visible text.
    flat = _svg_text_flat(svg_content)
    missing_labels = []
    for p in panels:
        for e in (p.get("entities") or []):
            label = str(e.get("label", e["id"])).strip()
            token = "".join(label.split())
            if not token or token not in flat:
                missing_labels.append(e["id"])
    check("entity_labels_in_svg", not missing_labels,
          f"entity labels not drawn: {missing_labels or 'none'}")

    # layered source: the SVG must carry semantic layer ids (not a flat bitmap)
    has_semantic_gid = ('id="entity:' in svg_content or 'id="panel:' in svg_content
                        or 'id="relation:' in svg_content)
    check("layers_present", has_semantic_gid,
          "semantic layer gids present (panel/entity/relation)" if has_semantic_gid
          else "no semantic layer gids in the SVG")

    # per-glyph provenance: each drawn entity/relation/bar must carry data-*
    # attributes so the SVG alone is traceable to the source material.
    needs_data_attrs = bool(all_ents or all_rels or
                            any(p.get("data") for p in panels) or spec.get("data"))
    has_data_attrs = ('data-entity-id="' in svg_content or 'data-relation="' in svg_content
                      or 'data-value="' in svg_content)
    check("data_attrs_present", (not needs_data_attrs) or has_data_attrs,
          "per-glyph data-* provenance attributes present"
          if has_data_attrs else "data-* provenance attributes missing from SVG")

    legend_on = (spec.get("legend") or {}).get("show", True)
    if legend_on and (all_ents or all_rels):
        has_legend = (">Legend<" in svg_content) or (">图例<" in svg_content)
        check("legend_present", has_legend,
              "legend block drawn" if has_legend else "legend missing from SVG")

    # scale bar: a panel declaring a spatial scale must actually render its
    # "value unit" label (covers the 比例尺 auxiliary-information requirement)
    scale_panels = [p for p in panels if p.get("scale")]
    if scale_panels:
        labels = []
        for p in scale_panels:
            s = p["scale"]
            v = s.get("value")
            lbl = f"{v:g} {s.get('unit', '')}".strip() if isinstance(v, (int, float)) else f"{v} {s.get('unit', '')}".strip()
            labels.append(lbl)
        missing = [l for l in labels if l and l not in svg_content]
        check("scale_rendered", not missing,
              f"scale bars drawn: {labels} (missing={missing or 'none'})")

    coded = [(p.get("id"), e["id"]) for p in panels for e in (p.get("entities") or [])
             if e.get("color") or e.get("encoding") or e.get("size") or e.get("width")]
    coded_edges = [(p.get("id"), r.get("id")) for p in panels for r in (p.get("relations") or [])
                   if r.get("color") or r.get("width")]
    legend_de = (spec.get("legend") or {}).get("data_encoding") or []
    if coded or coded_edges:
        drawn = _data_encoding_rendered(spec, svg_content, legend_de)
        check("data_encoding_declared", bool(legend_de) and drawn,
              f"coded {coded or coded_edges} -> data_encoding declared={bool(legend_de)} rendered={drawn}")
    elif legend_de:
        drawn = _data_encoding_rendered(spec, svg_content, legend_de)
        check("data_encoding_declared", drawn,
              "data-encoding legend declared and rendered" if drawn else "declared but not rendered in SVG")

    # colour accessibility: same-shape entities must stay distinguishable under
    # deuteranopia and grayscale (shape is the redundant channel; colour is only
    # required to discriminate within a shape group).
    all_ents = [e for p in panels for e in (p.get("entities") or [])]
    if all_ents:
        ok_col, col_problems = color_accessibility(all_ents)
        check("colors_distinguishable", ok_col,
              "same-shape entities distinguishable under deuteranopia/grayscale"
              if ok_col else "; ".join(col_problems))
    return checks


def _canon_entity_type(t: Any) -> Optional[str]:
    if t in ENTITY_TYPES:
        return t
    if isinstance(t, str):
        low = t.lower()
        for k in ENTITY_TYPES:
            if k == low:
                return k
    return None


def _canon_relation_type(t: Any) -> Optional[str]:
    if t in RELATION_TYPES:
        return t
    if isinstance(t, str):
        low = t.lower()
        for k in RELATION_TYPES:
            if k == low:
                return k
    return None


def auto_repair_spec(spec: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Fill recoverable spec gaps *before* rendering so a well-intentioned spec
    does not degrade to ``partial`` for mechanical omissions the model could not
    know were required.

    Repairs are strictly non-fabricating:
      * a missing ``direction`` is set to ``unknown`` (never ``forward``), so a
        relation whose orientation the material does not state is drawn without
        a one-way arrowhead and is flagged for review instead of asserting a
        causal direction;
      * an unknown entity/relation ``type`` is normalized to the canonical
        lower-case key, or to a safe default (``process`` / ``connect``) — it
        only changes shape/linestyle, never the scientific content;
      * a missing ``source`` is inherited from the nearest real source object
        already present (endpoint entities -> relation; panel -> entity/text);
      * a placeholder entity label is neutralized to ``Node <id>`` and flagged,
        never replaced by an invented biological term.

    Anything that would require inventing a fact (a source quote, a biological
    label, a scale value, a numeric datum) is left untouched and still fails the
    real self-check.  Returns ``(spec, repairs)``.
    """
    repairs: List[str] = []

    def _src(o: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(o, dict):
            return None
        s = o.get("source")
        if isinstance(s, dict) and (s.get("file") or s.get("quote") or s.get("ref")):
            return s
        if isinstance(s, str) and s.strip():
            return {"quote": s}
        return None

    def _valid(s: Any) -> bool:
        return isinstance(s, dict) and bool(s.get("file") or s.get("quote") or s.get("ref"))

    def _attach_ptr(o: Dict[str, Any], cands: List[Any], why: str) -> None:
        """Inherit only a file/ref pointer (entity/text). A panel- or figure-level
        quote is not specific to the object, so it is never copied verbatim."""
        for s in cands:
            if _valid(s):
                ptr = {k: v for k, v in s.items() if k in ("file", "ref", "path")}
                if ptr:
                    o["source"] = ptr
                    repairs.append(why)
                    return
        o["inferred"] = True
        repairs.append(f"{why} (no file pointer available -> inferred)")

    def _attach_full(o: Dict[str, Any], cands: List[Any], why: str) -> None:
        """Inherit the full source object (relation from its endpoint entities).
        Prefer a candidate that carries a specific quote over a bare file pointer."""
        for s in cands:
            if _valid(s) and s.get("quote"):
                o["source"] = dict(s)
                repairs.append(why)
                return
        for s in cands:
            if _valid(s):
                o["source"] = dict(s)
                repairs.append(why)
                return
        o["inferred"] = True
        repairs.append(f"{why} (no source available -> inferred)")

    fig_src: Optional[Dict[str, Any]] = None
    for s in (spec.get("sources") or []):
        if _valid(s):
            fig_src = s
            break

    def fix_entity(e: Dict[str, Any], cands: List[Any], scope: str) -> None:
        eid = e.get("id", "?")
        ct = _canon_entity_type(e.get("type"))
        if ct is None:
            e["type"] = "process"
            repairs.append(f"{scope} entity {eid}: unknown type -> process")
        elif ct != e.get("type"):
            e["type"] = ct
            repairs.append(f"{scope} entity {eid}: type normalized to {ct}")
        if not (e.get("source") or e.get("inferred")):
            _attach_ptr(e, cands, f"{scope} entity {eid}: source inherited")
        lab = str(e.get("label", ""))
        if any(tok in lab.lower() for tok in PLACEHOLDER_TOKENS):
            e["label"] = f"Node {eid}".strip()
            e["uncertainty"] = "placeholder label neutralized; real label not extracted"
            repairs.append(f"{scope} entity {eid}: placeholder label neutralized")

    def fix_relation(r: Dict[str, Any], emap: Dict[str, Dict[str, Any]],
                     cands: List[Any], scope: str) -> None:
        rid = r.get("id", "?")
        ct = _canon_relation_type(r.get("type"))
        if ct is None:
            r["type"] = "connect"
            repairs.append(f"{scope} relation {rid}: unknown type -> connect")
        elif ct != r.get("type"):
            r["type"] = ct
            repairs.append(f"{scope} relation {rid}: type normalized to {ct}")
        if not r.get("direction"):
            r["direction"] = "unknown"
            repairs.append(f"{scope} relation {rid}: direction defaulted to unknown (not forward)")
        if not (r.get("source") or r.get("inferred")):
            ep_cands = [_src(emap.get(r.get("from"))), _src(emap.get(r.get("to")))]
            _attach_full(r, ep_cands + cands, f"{scope} relation {rid}: source inherited")

    # single-figure form (render_figure): top-level entities/relations
    if spec.get("entities") or spec.get("relations"):
        top_cands = [fig_src]
        emap = {e.get("id"): e for e in (spec.get("entities") or []) if isinstance(e, dict)}
        for e in (spec.get("entities") or []):
            if isinstance(e, dict):
                fix_entity(e, top_cands, "figure")
        for r in (spec.get("relations") or []):
            if isinstance(r, dict):
                fix_relation(r, emap, top_cands, "figure")

    # graphical-abstract / panel form
    for p in (spec.get("panels") or []):
        if not isinstance(p, dict):
            continue
        scope = f"panel {p.get('id', '?')}"
        cands = [_src(p), fig_src]
        emap = {e.get("id"): e for e in (p.get("entities") or []) if isinstance(e, dict)}
        for e in (p.get("entities") or []):
            if isinstance(e, dict):
                fix_entity(e, cands, scope)
        for r in (p.get("relations") or []):
            if isinstance(r, dict):
                fix_relation(r, emap, cands, scope)
        for pt in (p.get("points") or []):
            if isinstance(pt, dict):
                if not (pt.get("source") or pt.get("inferred")):
                    _attach_ptr(pt, cands, f"{scope} text point: source inherited")
                txt = str(pt.get("text", ""))
                if any(tok in txt.lower() for tok in PLACEHOLDER_TOKENS):
                    pt["text"] = ""
                    repairs.append(f"{scope} text point: placeholder cleared")

    return spec, repairs


def run_selfcheck(spec: Dict[str, Any], glyphs: List[Dict[str, Any]],
                  svg_path: str, out_dir: str, base_name: str) -> List[Dict[str, str]]:
    if spec.get("figure_type") == "graphical_abstract":
        return validate_abstract(spec, glyphs, svg_path) + verify_rendered_outputs(out_dir, base_name)
    return validate_figure(spec, glyphs, svg_path) + verify_rendered_outputs(out_dir, base_name)


def apply_rubric(rubric: List[Dict[str, Any]], checks: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """Fill a self-check rubric's machine-checkable points from real check
    results. Points with `judgement` stay `review` for the LLM to settle."""
    status_by_name = {c["name"]: c["status"] for c in checks}
    out = []
    for p in rubric:
        p = dict(p)
        mc = p.get("machine_check", "")
        if mc and not p.get("judgement"):
            names = [n.strip() for n in mc.split(",") if n.strip()]
            statuses = [status_by_name.get(n) for n in names]
            if not statuses or any(s is None for s in statuses):
                p["verdict"] = "n/a"
            elif all(s in ("pass", "warn") for s in statuses):
                p["verdict"] = "pass"
            else:
                p["verdict"] = "fail"
            p["evidence"] = "; ".join(f"{n}={status_by_name.get(n)}" for n in names)
        else:
            p.setdefault("verdict", "review")
        out.append(p)
    return out


def load_rubric(path: str) -> List[Dict[str, Any]]:
    """Load a rubric from JSON: a bare list, {"rubric": [...]}, or {"points": [...]}."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("rubric", "points"):
            if isinstance(data.get(key), list):
                return data[key]
    return []


def write_result(result: Dict[str, Any], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)


def validate_spec(spec: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Pre-flight structural validation with clear, actionable errors, so a
    malformed spec fails with a named reason instead of a cryptic crash.
    Returns (ok, errors)."""
    errors: List[str] = []
    if not isinstance(spec, dict):
        return False, ["spec 顶层必须是 JSON 对象"]

    ftype = spec.get("figure_type")
    if ftype not in ("graphical_abstract", "apparatus", "flowchart", "roadmap",
                     "chart", "figure", None):
        errors.append(f"未知 figure_type '{ftype}'（可用：graphical_abstract / "
                      f"apparatus / flowchart / roadmap / chart）")

    if ftype == "graphical_abstract":
        panels = spec.get("panels")
        if not isinstance(panels, list) or not panels:
            errors.append("graphical_abstract 需要非空的 panels 列表")
        else:
            for i, p in enumerate(panels):
                tag = f"panels[{i}]"
                if not isinstance(p, dict):
                    errors.append(f"{tag} 不是对象")
                    continue
                if not p.get("id"):
                    errors.append(f"{tag} 缺少 id")
                kind = p.get("kind")
                if kind == "diagram" and not p.get("entities"):
                    errors.append(f"panel '{p.get('id')}' kind=diagram 但无 entities")
                if kind == "chart" and not p.get("data"):
                    errors.append(f"panel '{p.get('id')}' kind=chart 但无 data")
                if kind not in ("diagram", "chart", "text", "figure", None):
                    errors.append(f"panel '{p.get('id')}' kind='{kind}' 非法"
                                  f"（可用：diagram / chart / text）")

    if ftype == "chart":
        xcol = (spec.get("x") or {}).get("column")
        ycol = (spec.get("y") or {}).get("column")
        if not xcol or not ycol:
            errors.append("chart 需要 x.column 和 y.column")
        if not spec.get("data"):
            errors.append("chart 需要 data（rows 或 path）")

    if ftype in ("apparatus", "flowchart", "roadmap"):
        if not spec.get("entities"):
            errors.append(f"{ftype} 需要 entities")

    return (not errors), errors


def lint_spec(spec: Dict[str, Any]) -> List[str]:
    """Pre-render lint: actionable warnings for the most common *extraction*
    mistakes (empty labels, missing source quotes, placeholders, dangling edges,
    empty data, unknown types). Non-blocking — run_case.py records these under
    `spec_lint` so the Agent can fix them in one pass before re-rendering."""
    warnings: List[str] = []
    if not isinstance(spec, dict):
        return ["spec 不是对象"]

    def _ph(v: Any) -> bool:
        s = str(v or "").strip().strip("?。.…").lower()
        return (not s) or (s in PLACEHOLDER_TOKENS)

    def _collect_entities(panels_or_spec: Dict[str, Any]) -> List[Dict[str, Any]]:
        out = []
        for p in (spec.get("panels") or []):
            if isinstance(p, dict):
                out.extend(p.get("entities") or [])
        out.extend(spec.get("entities") or [])
        return out

    def _collect_relations(spec_: Dict[str, Any]) -> List[Dict[str, Any]]:
        out = []
        for p in (spec_.get("panels") or []):
            if isinstance(p, dict):
                out.extend(p.get("relations") or [])
        out.extend(spec_.get("relations") or [])
        return out

    if not _ph(spec.get("title")):
        pass
    else:
        warnings.append("缺 title：请填图的标题")

    entities = _collect_entities(spec)
    ids = {e.get("id") for e in entities if isinstance(e, dict) and e.get("id")}
    for e in entities:
        if not isinstance(e, dict):
            continue
        eid = e.get("id") or "?"
        if _ph(e.get("label")):
            warnings.append(f"实体 {eid} 的 label 为空/占位：请填节点名称")
        if not e.get("source") or _ph((e.get("source") or {}).get("quote")):
            warnings.append(f"实体 {eid} 缺 source.quote：请补原文引用")
        if e.get("type") not in ENTITY_TYPES:
            warnings.append(f"实体 {eid} 的 type '{e.get('type')}' 不在类型表："
                            f"请查 references/biological-entities.md")

    for r in _collect_relations(spec):
        if not isinstance(r, dict):
            continue
        rid = r.get("id") or "?"
        if r.get("from") not in ids:
            warnings.append(f"关系 {rid} 的 from '{r.get('from')}' 不是任何实体 id：请核对拼写")
        if r.get("to") not in ids:
            warnings.append(f"关系 {rid} 的 to '{r.get('to')}' 不是任何实体 id：请核对拼写")
        if not r.get("type") or r.get("type") not in RELATION_TYPES:
            warnings.append(f"关系 {rid} 缺 type 或 type 非法：请查 references/causal-relations.md")

    for p in (spec.get("panels") or []):
        if not isinstance(p, dict):
            continue
        if p.get("kind") == "chart":
            rows = ((p.get("data") or {}).get("rows") or [])
            if len(rows) < 2 or all(not any(v not in (None, "", 0) for v in row[1:]) for row in rows[1:]):
                warnings.append(f"panel '{p.get('id')}' 图表数据为空/全零：请核对数值")
        if p.get("kind") == "text" and not (p.get("points") or []):
            warnings.append(f"panel '{p.get('id')}' 文本面板无 points：请填内容")

    if not entities and spec.get("figure_type") not in ("chart",):
        warnings.append("没有抽取到任何实体：请检查是否漏了方法面板的 nodes")
    return warnings


# --- colour accessibility (③) ------------------------------------------------- #
_DEUTAN = [[0.29031, 0.70969, 0.0], [0.29031, 0.70969, 0.0], [-0.02197, 0.02197, 1.0]]


def _hex_rgb(h: str) -> List[float]:
    h = (h or "").lstrip("#")
    if len(h) != 6:
        return [0.0, 0.0, 0.0]
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def _srgb_to_lin(c: List[float]) -> List[float]:
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def _lin_to_srgb(c: List[float]) -> List[float]:
    out = []
    for x in c:
        y = 1.055 * (x ** (1 / 2.4)) - 0.055 if x > 0.0031308 else 12.92 * x
        out.append(max(0.0, min(1.0, y)))
    return out


def _deuteranopia(rgb: List[float]) -> List[float]:
    lin = _srgb_to_lin(rgb)
    return _lin_to_srgb([sum(_DEUTAN[i][j] * lin[j] for j in range(3)) for i in range(3)])


def _grayscale(rgb: List[float]) -> float:
    lin = _srgb_to_lin(rgb)
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def color_accessibility(entities: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """Check that entities of *different types* sharing the same shape remain
    distinguishable by stroke colour under deuteranopia and grayscale. Shape is
    the redundant channel; entities of the same type share one legend entry and
    are not compared against each other. Returns (ok, problems)."""
    # distinct visual category per type: (shape, colour)
    cats: Dict[str, Tuple[str, str]] = {}
    for e in entities:
        typ = str(e.get("type"))
        t = ENTITY_TYPES.get(typ, ENTITY_TYPES["equipment"])
        shape = e.get("shape") or t["shape"]
        col = e.get("color") or t["stroke"]
        cats.setdefault(typ, (shape, col))

    by_shape: Dict[str, Dict[str, List[float]]] = {}
    for typ, (shape, col) in cats.items():
        by_shape.setdefault(shape, {})[typ] = _hex_rgb(col)

    problems: List[str] = []
    for shape, members in by_shape.items():
        types = list(members)
        for i in range(len(types)):
            for j in range(i + 1, len(types)):
                a, b = members[types[i]], members[types[j]]
                d_gray = abs(_grayscale(a) - _grayscale(b))
                d_deut = sum((_deuteranopia(a)[k] - _deuteranopia(b)[k]) ** 2 for k in range(3)) ** 0.5
                if d_gray < 0.10 or d_deut < 0.15:
                    problems.append(
                        f"type '{types[i]}' vs '{types[j]}' share shape '{shape}' and their "
                        f"colours collapse under deuteranopia/grayscale (gray_d={d_gray:.3f}, "
                        f"deutan_d={d_deut:.3f})")
    return (not problems), problems


def build_encoding_map(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Derive `encoding_map.json`: every visual channel (shape, colour, endpoint,
    line style, bar length, point position) is mapped back to the data field it
    encodes, with its unit and legend id, so the legend count equals the encoded
    field count (one-to-one data encoding)."""
    fields: List[Dict[str, Any]] = []
    panels = spec.get("panels") or []

    for p in panels:
        for e in (p.get("entities") or []):
            t = ENTITY_TYPES.get(e.get("type"), ENTITY_TYPES["equipment"])
            fields.append({
                "field": "entity.type", "value": e.get("type"),
                "channel": "shape+color", "shape": e.get("shape") or t["shape"],
                "color": e.get("color") or t["stroke"],
                "legend_id": "node_shapes", "panel": p.get("id"),
            })
        for r in (p.get("relations") or []):
            rt = RELATION_TYPES.get(r.get("type"), RELATION_TYPES["unknown"])
            fields.append({
                "field": "relation.type", "value": r.get("type"),
                "channel": "endpoint+linestyle", "endpoint": rt["endpoint"],
                "linestyle": rt["linestyle"],
                "legend_id": "legend", "panel": p.get("id"),
            })
        if p.get("data"):
            y = p.get("y") or {}
            fields.append({
                "field": "data." + str(y.get("column", "value")),
                "channel": "length" if (p.get("chart_type") or "bar") != "line" else "position",
                "unit": y.get("unit") or ("dimensionless" if y.get("dimensionless") else None),
                "scale": "linear",
                "legend_id": "y_axis", "panel": p.get("id"),
            })

    return {
        "figure_type": spec.get("figure_type"),
        "fields": fields,
        "legend_count": len({f["legend_id"] for f in fields}),
        "encoded_field_count": len({(f.get("field"), f.get("value", f.get("field"))) for f in fields}),
    }


_ROLE_KEYS = {
    "problem": ("question", "research question", "问题", "研究问题", "objective", "goal",
                "problem", "aim"),
    "method": ("method", "methods", "approach", "workflow", "mechanism", "pathway",
               "diagram", "方法", "路线", "机制", "通路", "示意图", "strategy"),
    "result": ("result", "results", "finding", "data", "结果", "数据"),
    "conclusion": ("conclusion", "conclusions", "takeaway", "significance", "结论", "意义"),
}


def _role_of(panel: Dict[str, Any]) -> Optional[str]:
    """Return the reading-order role of a panel from its explicit `role` field,
    its id/title keywords, or its `kind` (diagram→method, chart→result)."""
    if panel.get("role") in _ROLE_KEYS:
        return panel["role"]
    txt = " ".join(str(panel.get(k, "")) for k in ("id", "title")).lower()
    for role, keys in _ROLE_KEYS.items():
        if any(k in txt for k in keys):
            return role
    kind = panel.get("kind")
    if kind == "diagram":
        return "method"
    if kind == "chart":
        return "result"
    return None


def build_panel_plan(spec: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Derive `panel_plan.json` from the spec — one entry per panel with
    `role` (problem|method|result|conclusion), `must_show` (what must be drawn)
    and `caption_only` (what goes in the caption, not the figure) — and validate
    the two structural invariants: every reading-order role is covered, and no
    entity id is shared by two panels. Returns (plan, problems)."""
    panels = spec.get("panels") or []
    plan: Dict[str, Any] = {"figure_type": spec.get("figure_type"), "panels": []}
    problems: List[str] = []
    role_panels: Dict[str, List[str]] = {}
    entity_panel: Dict[str, str] = {}

    for p in panels:
        pid = p.get("id", "?")
        role = _role_of(p)
        if role:
            role_panels.setdefault(role, []).append(pid)
        must_show: List[Dict[str, Any]] = []
        caption_only: List[Dict[str, Any]] = []
        for e in (p.get("entities") or []):
            eid = e.get("id", "?")
            must_show.append({"id": eid, "label": e.get("label", eid),
                              "type": e.get("type")})
            if eid in entity_panel and entity_panel[eid] != pid:
                problems.append(
                    f"entity '{eid}' assigned to both panel '{entity_panel[eid]}' "
                    f"and '{pid}' (each entity must belong to exactly one panel)")
            entity_panel[eid] = pid
        for r in (p.get("relations") or []):
            must_show.append({"relation": r.get("id", "?"), "from": r.get("from"),
                              "to": r.get("to"), "type": r.get("type"),
                              "direction": r.get("direction", "unknown")})
        if p.get("data"):
            must_show.append({"data": True, "x": (p.get("x") or {}).get("column"),
                              "y": (p.get("y") or {}).get("column")})
        if p.get("points") or p.get("text"):
            must_show.append({"text": len(p.get("points") or []) or 1})
        plan["panels"].append({
            "id": pid, "title": p.get("title", ""), "kind": p.get("kind"),
            "role": role, "must_show": must_show, "caption_only": caption_only,
        })

    if spec.get("figure_type") == "graphical_abstract":
        for role in ("problem", "method", "result", "conclusion"):
            if role not in role_panels:
                problems.append(
                    f"reading-order role '{role}' has no panel "
                    f"(required for a graphical_abstract)")
    return plan, problems


def build_provenance(spec: Dict[str, Any], glyphs: List[Dict[str, Any]],
                     source_versions: Dict[str, str]) -> Dict[str, Any]:
    """Assemble `provenance.json`: every entity, relation and numeric value with
    its source file + quote and the sha256 of that file (three-way traceability:
    glyph ↔ spec ↔ source material)."""
    panels = {p.get("id"): p for p in (spec.get("panels") or [])}

    def _sha(src: Dict[str, Any]) -> str:
        f = src.get("file") or src.get("path")
        return source_versions.get(f, "") if f else ""

    entities = []
    for g in glyphs:
        if g.get("kind") != "entity":
            continue
        src = dict(g.get("source") or {})
        entities.append({"id": g.get("glyph_id"), "label": g.get("label"),
                         "type": g.get("type"), "panel": g.get("panel"),
                         "source": src, "source_sha256": _sha(src)})

    relations = []
    for g in glyphs:
        if g.get("kind") != "relation":
            continue
        src = dict(g.get("source") or {})
        relations.append({"id": g.get("glyph_id"), "from": g.get("from"),
                          "to": g.get("to"), "type": g.get("type"),
                          "direction": g.get("direction"), "panel": g.get("panel"),
                          "source": src, "source_sha256": _sha(src)})

    values = []
    for g in glyphs:
        if g.get("kind") not in ("bar", "point"):
            continue
        enc = g.get("encoding") or {}
        src = dict(g.get("source") or {})
        panel_src = (panels.get(g.get("panel")) or {}).get("source")
        values.append({"value": enc.get("value"), "x": g.get("series"),
                       "panel": g.get("panel"), "glyph_id": g.get("glyph_id"),
                       "source": src, "panel_source": panel_src,
                       "source_sha256": _sha(src)})

    return {"entities": entities, "relations": relations, "values": values,
            "source_versions": source_versions}


def write_glyph_map(glyphs: List[Dict[str, Any]], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(glyphs, fh, ensure_ascii=False, indent=2)
