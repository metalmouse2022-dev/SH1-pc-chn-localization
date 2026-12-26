#!/usr/bin/env python3
"""
Gemini API 批量初翻调度器（支持配额计数与故障自动降级）
- 模型优先级：Gemini 4 Hydrogen -> gemini-3.5-flash-lite -> gemini-3.1（可通过命令行覆盖实际 API 模型名）
- 每模型每日 500 次请求上限计数持久化
- 连续 2 次失败自动标记暂停并记录 5 分钟探测冷却，提示切回人工/Agent 翻译
- 仅使用 Python 标准库（urllib.request），无需额外 pip 安装
"""

import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_MODELS = [
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash",
]
DAILY_LIMIT_PER_MODEL = 500
COOLDOWN_SECONDS = 300  # 5 分钟


def load_state(state_path: Path) -> Dict:
    today = datetime.date.today().isoformat()
    if state_path.exists():
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if data.get("date") == today:
            return data
    return {
        "date": today,
        "counts": {},
        "consecutive_failures": 0,
        "paused_until": 0,
    }


def save_state(state_path: Path, state: Dict) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def call_gemini(api_key: str, model: str, prompt: str, timeout: int = 45) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    candidates = body.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Empty candidates from {model}: {body}")
    return candidates[0]["content"]["parts"][0]["text"]


def build_prompt(items: List[Dict], glossary: Dict[str, str]) -> str:
    glossary_lines = "\n".join(f"- {k} => {v}" for k, v in glossary.items())
    return (
        "你是经典恐怖游戏《寂静岭1》(Silent Hill) 的简体中文初翻助手。\n"
        "请将以下 JSON 数组中的 `source` 字段翻译为自然流畅的简体中文，严格遵守：\n"
        "1. 保持所有控制符/占位符/换行符（如 \\n, %s, %d, ~C, {btn} 等）原样不变；\n"
        "2. 严格遵循下方术语表；\n"
        "3. 返回纯 JSON 数组，每个元素包含 `id` 与 `target` 两个字段，不要输出多余说明。\n\n"
        f"【术语表】\n{glossary_lines}\n\n"
        f"【待翻条目】\n{json.dumps(items, ensure_ascii=False)}"
    )


def pick_model(models: List[str], state: Dict) -> Optional[str]:
    counts = state.setdefault("counts", {})
    for m in models:
        if counts.get(m, 0) < DAILY_LIMIT_PER_MODEL:
            return m
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="SH1PC Gemini API 批量初翻脚本")
    parser.add_argument("--batches", required=True, help="由 sh1_glossary_tm.py batch 生成的 JSONL 路径")
    parser.add_argument("--glossary", required=True, help="术语表 JSON 路径")
    parser.add_argument("--out", required=True, help="初译结果 JSON 输出路径")
    parser.add_argument("--state", required=True, help="配额与故障状态持久化 JSON 路径")
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS, help="按优先级排列的模型名称")
    parser.add_argument("--api-key-env", default="GEMINI_API_KEY", help="存放 API Key 的环境变量名")
    args = parser.parse_args()

    api_key = os.environ.get(args.api_key_env, "").strip()
    if not api_key:
        print(f"[ERROR] 未检测到环境变量 {args.api_key_env}，请先设置 API Key。", file=sys.stderr)
        return 1

    state_path = Path(args.state)
    state = load_state(state_path)
    now = time.time()
    if state.get("paused_until", 0) > now:
        remain = int(state["paused_until"] - now)
        print(f"[PAUSED] API 处于 5 分钟故障冷却期（剩余 {remain}s），请先由 Agent 直接翻译。", file=sys.stderr)
        return 3

    glossary_raw = json.loads(Path(args.glossary).read_text(encoding="utf-8"))
    flat_glossary: Dict[str, str] = {}
    if isinstance(glossary_raw, dict):
        for k, v in glossary_raw.items():
            if isinstance(v, dict):
                flat_glossary.update(v)
            elif isinstance(v, str):
                flat_glossary[k] = v

    results = []
    with Path(args.batches).open("r", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            batch = json.loads(line)
            model = pick_model(args.models, state)
            if not model:
                print("[STOP] 所有配置模型均已达到今日 500 次上限。", file=sys.stderr)
                break

            prompt = build_prompt(batch["items"], flat_glossary)
            try:
                raw_text = call_gemini(api_key, model, prompt)
                parsed = json.loads(raw_text)
                state["counts"][model] = state["counts"].get(model, 0) + 1
                state["consecutive_failures"] = 0
                save_state(state_path, state)
                for row in parsed:
                    row["status"] = "draft_needs_review"
                    row["model"] = model
                    results.append(row)
                print(f"[OK] Batch #{batch['batch_id']} 完成 ({model}, 今日已用 {state['counts'][model]}/{DAILY_LIMIT_PER_MODEL})")
            except Exception as exc:
                state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
                print(f"[WARN] Batch #{batch['batch_id']} 调用 {model} 失败 ({state['consecutive_failures']}/2): {exc}", file=sys.stderr)
                if state["consecutive_failures"] >= 2:
                    state["paused_until"] = time.time() + COOLDOWN_SECONDS
                    save_state(state_path, state)
                    print("[FALLBACK] API 连续 2 次不通，已切换 5 分钟冷却；请由 Agent 自行翻译并在 5 分钟后重试探测。", file=sys.stderr)
                    break
                save_state(state_path, state)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] 已输出 {len(results)} 条初译稿（标记 needs_review）-> {out_path.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
