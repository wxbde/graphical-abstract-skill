#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""harbor_run.py — Playground/Harbor 评测运行时入口（图形摘要 Skill）。

评测约定：输入 /input/case.json + task.md；工作 /app/work；产物 /app/output，
其中 result.json 必须含 case_id 与 output_contract 全部字段（字段平铺顶层）。

流程：Agent 已按 SKILL.md 从材料抽取 spec.json（科学判断留在 LLM），本脚本
探测 case.json 的 case_id / output_contract / 源材料，调用 run_case.py 渲染并
真校验，再把 output_contract 逐字段填成实际产物路径与 present/missing 状态。

用法：
  python harbor_run.py --case-json /input/case.json --spec spec.json \
      --out-dir /app/output [--work-dir /app/work] [--case-id ID]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPTS = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS.parent
DATA_EXTS = {".csv", ".tsv", ".json", ".xlsx", ".xlsm", ".xls", ".pdf", ".txt", ".md"}
PATH_KEYS = (
    "source", "source_file", "material", "material_path", "input", "input_path",
    "file", "data", "data_file", "paper", "paper_path", "article", "text", "text_path",
)

# contract key -> actual artifact path produced by run_case.py
ARTIFACT_MAP = {
    "editable_source": "figure1.svg", "editable": "figure1.svg", "svg": "figure1.svg",
    "source": "figure1.svg", "vector": "figure1.svg", "editable_file": "figure1.svg",
    "figure": "figure1.svg", "diagram": "figure1.svg", "graphical_abstract": "figure1.svg",
    "pathway": "figure1.svg", "abstract": "figure1.svg",
    "png": "figure1.png", "preview": "figure1.png", "preview_png": "figure1.png",
    "render": "figure1.png", "rendered_png": "figure1.png",
    "pdf": "figure1.pdf", "export": "figure1.pdf", "export_pdf": "figure1.pdf",
    "rendered_pdf": "figure1.pdf",
    "evidence": "figure1_glyph_map.json", "evidence_map": "figure1_glyph_map.json",
    "source_mapping": "figure1_glyph_map.json", "glyph_map": "figure1_glyph_map.json",
    "data_mapping": "figure1_glyph_map.json",
    "provenance": "provenance.json", "panel_plan": "panel_plan.json",
    "encoding_map": "encoding_map.json",
    "spec": "figure1_spec.json", "diagram_spec": "figure1_spec.json",
    "validation": "result.json", "check": "result.json", "self_check": "result.json",
    "verification": "result.json", "result": "result.json",
    "edit_report": "edit_report.json", "edit": "edit_report.json",
    "revision_diff": "revision_diff.json", "diff": "revision_diff.json",
    "revisions": "revisions/", "snapshots": "revisions/",
}


def _walk_strings(obj: Any) -> List[tuple]:
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.extend(_walk_strings(v))
            if isinstance(v, str):
                out.append((str(k), v))
            elif isinstance(v, dict):
                for ik in ("path", "file", "filename", "file_path", "url"):
                    if isinstance(v.get(ik), str):
                        out.append((f"{k}.{ik}", v[ik]))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_walk_strings(v))
            if isinstance(v, str):
                out.append((f"[{i}]", v))
    elif isinstance(obj, str):
        out.append(("", obj))
    return out


def _looks_like_path(value: str) -> bool:
    v = value.strip()
    if not v:
        return False
    if v.startswith(("/", "./", "../", "C:", "D:", "file:")):
        return True
    return "/" in v or "\\" in v


def _candidate_bases(value: str, case_file: Path) -> List[Path]:
    v = value[5:] if value.strip().startswith("file:") else value.strip()
    raw = Path(v).expanduser()
    bases: List[Path] = []
    if raw.is_absolute():
        bases.append(raw)
    elif _looks_like_path(v) or raw.suffix.lower() in DATA_EXTS:
        bases.extend([(case_file.parent / raw).resolve(), raw.resolve(),
                      (Path("/input") / raw).resolve(), (Path.cwd() / raw).resolve(),
                      (SKILL_ROOT / raw).resolve()])
    seen, out = set(), []
    for b in bases:
        if str(b) not in seen:
            seen.add(str(b))
            out.append(b)
    return out


def _scan_directory(root: Path, sources: List[Path]) -> None:
    if not root.is_dir():
        return
    try:
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.suffix.lower() in DATA_EXTS and p.name != "case.json":
                sources.append(p)
    except Exception:
        pass


def probe_case(case: Dict[str, Any], case_file: Path) -> Dict[str, Any]:
    case_id = case.get("case_id") or case.get("caseId") or case.get("id")
    contract = case.get("output_contract") or case.get("outputContract") or {}
    if not isinstance(contract, dict):
        contract = {"value": contract}
    sources: List[Path] = []
    for key, value in _walk_strings(case):
        lk = key.lower()
        for p in _candidate_bases(value, case_file):
            if any(t in lk for t in PATH_KEYS) and p.suffix.lower() in DATA_EXTS and p.exists():
                sources.append(p)
    for _, value in _walk_strings(case):
        for p in _candidate_bases(value, case_file):
            if p.suffix.lower() in DATA_EXTS and p.exists() and p != case_file:
                sources.append(p)
    if not sources:
        for root in (case_file.parent, Path("/input"), Path("/app/work")):
            _scan_directory(root, sources)
    seen, uniq = set(), []
    for p in sources:
        if str(p) not in seen:
            seen.add(str(p))
            uniq.append(str(p))
    return {"case_id": str(case_id) if case_id is not None else None,
            "output_contract": contract, "source_candidates": uniq}


def _infer_target(key: str, value: Any) -> Optional[str]:
    lk = str(key).lower()
    if lk in ARTIFACT_MAP:
        return ARTIFACT_MAP[lk]
    for token, target in (
        ("svg", "figure1.svg"), ("editable", "figure1.svg"), ("vector", "figure1.svg"),
        ("diagram", "figure1.svg"), ("pathway", "figure1.svg"),
        ("png", "figure1.png"), ("preview", "figure1.png"), ("render", "figure1.png"),
        ("pdf", "figure1.pdf"),
        ("provenance", "provenance.json"), ("panel", "panel_plan.json"),
        ("encoding", "encoding_map.json"), ("evidence", "figure1_glyph_map.json"),
        ("mapping", "figure1_glyph_map.json"), ("glyph", "figure1_glyph_map.json"),
        ("spec", "figure1_spec.json"), ("valid", "result.json"), ("check", "result.json"),
        ("verif", "result.json"),
    ):
        if token in lk:
            return target
    text = json.dumps(value, ensure_ascii=False).lower()
    for suf, target in ((".svg", "figure1.svg"), (".png", "figure1.png"),
                        (".pdf", "figure1.pdf"), (".json", "provenance.json")):
        if suf in text:
            return target
    return None


def _fill_contract(contract: Dict[str, Any], out_dir: Path) -> Dict[str, Any]:
    """Fill the platform's output_contract keys with the actual artifact path +
    present/missing status. Only the *explicit* contract keys are filled; no
    extra artifact keys are invented, so the result's own rich fields are never
    clobbered."""
    result: Dict[str, Any] = {}

    def exists(t: str) -> bool:
        return (out_dir / t).exists()

    for key, value in contract.items():
        target = _infer_target(key, value)
        if isinstance(value, dict):
            out = dict(value)
            if target:
                out["path"] = target
                out["status"] = "present" if exists(target) else "missing"
            result[key] = out
        elif isinstance(value, str) and value.strip():
            result[key] = target if target else value
        else:
            result[key] = value
    return result


def _fill_contract_in_place(result: Dict[str, Any], contract: Dict[str, Any],
                            out_dir: Path) -> None:
    """Fill the contract and flatten its keys to the top level, but never
    overwrite a rich field (dict/list) the driver already produced."""
    filled = _fill_contract(contract, out_dir)
    result["output_contract"] = dict(filled)
    for k, v in filled.items():
        if k not in result:
            result[k] = v


def _add_summary(result: Dict[str, Any]) -> None:
    st = {"success": "完成", "partial": "部分完成", "failed": "失败"}.get(
        result.get("status", ""), result.get("status", ""))
    bits = [st]
    verif = result.get("verification")
    if isinstance(verif, dict):
        bits.append("真校验 " + str(verif.get("summary", "")))
    summary = "；".join(bits) + "。"
    result["result_summary"] = summary
    oc = result.get("output_contract")
    if isinstance(oc, dict) and "result_summary" in oc:
        oc["result_summary"] = summary


def _sha256(path: Path) -> str:
    import hashlib
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return ""


def run(args: argparse.Namespace) -> Dict[str, Any]:
    case_file = Path(args.case_json).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    case = json.load(open(case_file, encoding="utf-8"))
    if not isinstance(case, dict):
        raise RuntimeError("case.json 顶层不是对象")
    probe = probe_case(case, case_file)
    case_id = args.case_id or probe["case_id"] or "unknown"

    spec_file = Path(args.spec).resolve()
    if not spec_file.exists():
        raise FileNotFoundError(f"spec 未找到：{spec_file}")

    sources = []
    for p in probe["source_candidates"]:
        sources.append({"kind": "material", "path": p, "sha256": _sha256(Path(p))})
    sources.append({"kind": "case", "path": str(case_file), "sha256": _sha256(case_file)})

    cmd = [sys.executable, str(SCRIPTS / "run_case.py"),
           "--spec", str(spec_file), "--out", str(out_dir),
           "--name", "figure1", "--case-id", str(case_id)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=880, check=False)

    result_path = out_dir / "result.json"
    result = json.load(open(result_path, encoding="utf-8")) if result_path.exists() else {}
    result["case_id"] = case_id
    result["sources"] = result.get("sources") or sources
    result["source_candidates"] = probe["source_candidates"]
    result["harbor_returncode"] = proc.returncode
    if proc.returncode != 0:
        result.setdefault("uncertainty", []).append(
            f"run_case.py 退出码 {proc.returncode}: {(proc.stderr or '')[-400:]}")

    _fill_contract_in_place(result, probe["output_contract"], out_dir)
    _add_summary(result)
    json.dump(result, open(result_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    verif = result.get("verification")
    print(f"[harbor_run] status={result.get('status')} case_id={case_id} "
          f"verification={verif.get('summary') if isinstance(verif, dict) else ''}")
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Harbor 运行时入口（图形摘要）")
    ap.add_argument("--case-json", required=True)
    ap.add_argument("--spec", required=True, help="Agent 抽取后的 spec.json")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--work-dir")
    ap.add_argument("--case-id")
    args = ap.parse_args(argv)
    res = run(args)
    return 0 if res.get("status") in ("success", "partial") else 1


if __name__ == "__main__":
    raise SystemExit(main())
