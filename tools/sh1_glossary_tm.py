#!/usr/bin/env python3
"""
Silent Hill 1 简中移植：术语表 + 译文库（TM）查重复用与批量打包校验工具。
- 零第三方依赖（仅 Python 标准库）
- 支持：
  1. apply-tm: 对待翻译 JSON 列表自动查重复用已有译文，输出剩余待翻条目；
  2. batch: 将待翻条目合并成批（降低 API 调用次数，适配每模型每日 500 次上限）；
  3. validate: 检查译文中的控制符（如 %s, %d, \n, ~C 等）是否丢失或错乱；
  4. merge-tm: 将已审校通过的译文合并回 tm.json。
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

CONTROL_TOKEN_RE = re.compile(r"(%[0-9.\-+]*[sdxXfu]|\\n|\{[^}]+\}|~[A-Za-z0-9]|\[[A-Z0-9_]+\])")


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_apply_tm(args) -> int:
    entries: List[Dict] = load_json(Path(args.input), [])
    tm: Dict[str, str] = load_json(Path(args.tm), {})

    reused = 0
    pending = []
    for item in entries:
        src = item.get("source", "")
        if item.get("target"):
            continue
        if src in tm and tm[src]:
            item["target"] = tm[src]
            item["status"] = "reused_from_tm"
            reused += 1
        else:
            pending.append(item)

    save_json(Path(args.output), entries)
    if args.pending_out:
        save_json(Path(args.pending_out), pending)

    print(f"[OK] 总条目: {len(entries)} | TM 复用: {reused} | 待翻译: {len(pending)}")
    return 0


def cmd_batch(args) -> int:
    pending: List[Dict] = load_json(Path(args.input), [])
    batches: List[List[Dict]] = []
    cur_batch: List[Dict] = []
    cur_chars = 0

    for item in pending:
        src = item.get("source", "")
        if cur_batch and (len(cur_batch) >= args.max_items or cur_chars + len(src) > args.max_chars):
            batches.append(cur_batch)
            cur_batch = []
            cur_chars = 0
        cur_batch.append({"id": item["id"], "source": src, "context": item.get("context", "")})
        cur_chars += len(src)
    if cur_batch:
        batches.append(cur_batch)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fp:
        for idx, b in enumerate(batches, 1):
            fp.write(json.dumps({"batch_id": idx, "items": b}, ensure_ascii=False) + "\n")

    print(f"[OK] 已将 {len(pending)} 条待翻文本打包为 {len(batches)} 个批次 -> {out_path.resolve()}")
    return 0


def cmd_validate(args) -> int:
    entries: List[Dict] = load_json(Path(args.input), [])
    issues = []
    for item in entries:
        src = item.get("source", "")
        tgt = item.get("target", "")
        if not tgt:
            issues.append({"id": item.get("id"), "type": "empty_target", "source": src})
            continue
        src_tokens = sorted(CONTROL_TOKEN_RE.findall(src))
        tgt_tokens = sorted(CONTROL_TOKEN_RE.findall(tgt))
        if src_tokens != tgt_tokens:
            issues.append(
                {
                    "id": item.get("id"),
                    "type": "control_token_mismatch",
                    "expected": src_tokens,
                    "actual": tgt_tokens,
                    "source": src,
                    "target": tgt,
                }
            )
    if args.report:
        save_json(Path(args.report), issues)
    print(f"[CHECK] 校验 {len(entries)} 条，发现异常 {len(issues)} 条。")
    return 0 if not issues else 2


def cmd_merge_tm(args) -> int:
    entries: List[Dict] = load_json(Path(args.input), [])
    tm: Dict[str, str] = load_json(Path(args.tm), {})
    added = 0
    for item in entries:
        src = item.get("source", "")
        tgt = item.get("target", "")
        if src and tgt and item.get("status") != "draft_unverified":
            if tm.get(src) != tgt:
                tm[src] = tgt
                added += 1
    save_json(Path(args.tm), tm)
    print(f"[OK] 译文库已更新（新增/更新 {added} 条，总计 {len(tm)} 条）-> {Path(args.tm).resolve()}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="SH1PC 术语表与译文库管理工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("apply-tm", help="查重复用已有译文库")
    p1.add_argument("--input", required=True)
    p1.add_argument("--tm", required=True)
    p1.add_argument("--output", required=True)
    p1.add_argument("--pending-out", help="可选：单独输出剩余未翻译条目")
    p1.set_defaults(func=cmd_apply_tm)

    p2 = sub.add_parser("batch", help="将待翻条目合并为 API 批次 JSONL")
    p2.add_argument("--input", required=True)
    p2.add_argument("--output", required=True)
    p2.add_argument("--max-items", type=int, default=40)
    p2.add_argument("--max-chars", type=int, default=3500)
    p2.set_defaults(func=cmd_batch)

    p3 = sub.add_parser("validate", help="校验译文控制符完整性")
    p3.add_argument("--input", required=True)
    p3.add_argument("--report", help="可选：输出异常报告 JSON")
    p3.set_defaults(func=cmd_validate)

    p4 = sub.add_parser("merge-tm", help="将已审校译文合并回译文库")
    p4.add_argument("--input", required=True)
    p4.add_argument("--tm", required=True)
    p4.set_defaults(func=cmd_merge_tm)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
