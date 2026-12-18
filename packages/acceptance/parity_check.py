#!/usr/bin/env python3
"""parity_check.py —— 把本仓库的参考实现与一份**外部**实现逐样本比对。

用途：验收判据一旦有「两份实现」，就必须有一道防漂移的护栏。本脚本直接比对：

    本仓库 packages/acceptance/acceptance_spec.py   （参考实现）
    --reference 指向的外部模块                        （默认：本机生产侧那份）

用法：
    python3 parity_check.py --reference /path/to/acceptance_spec.py \
        --base-dir /path/to/some/dir

比对口径（2026-11-14 第二轮加严）
--------------------------------
除了比 ``ok`` / ``reason`` / 每条判据的通过与否，还比**命中级别**
（``matched``）：本仓库在 contains 分支回填 ``matched`` 与 ``matched_value``，
外部基准只在「剥引号命中」时回填 ``matched="stripped_quotes"``。归一规则：

    外部侧 matched 缺失时 —— 该条 contains 判据 ok=True 且期望值非空 -> 记 "literal"
                              期望值为空（畸形判据）            -> 记 "none"

这样「本仓库多回填了审计字段」不会被当成语义差异，而「本仓库把命中级别判错了」
会被当场抓住。

退出码：0 = 与外部实现逐样本一致；1 = 有差异；2 = 外部实现或样本文件缺失。
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import acceptance_spec as mine  # noqa: E402


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location("ref_acceptance_spec", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def normalize(result: dict) -> tuple:
    """把两边的结果压成可比对的元组（忽略 path 差异与附加字段）。"""
    checks = tuple(
        (str(c.get("name")), bool(c.get("ok"))) for c in (result.get("checks") or [])
    )
    return (bool(result.get("ok")), result.get("reason"), checks, matched_levels(result))


def matched_levels(result: dict) -> tuple:
    """取出 contains 判据的**命中级别**，并把两侧归一到同一套词上。

    归一规则见模块 docstring：外部实现只在剥引号命中时给 ``matched``，
    其余情况由「是否通过 + 期望值是否为空」反推，保证两侧可比。
    """
    out = []
    for c in (result.get("checks") or []):
        if str(c.get("name")) != "contains":
            continue
        level = c.get("matched")
        if level is None:
            expected = str(c.get("expected") or "")
            level = "literal" if (bool(c.get("ok")) and expected) else "none"
        out.append((bool(c.get("ok")), str(level)))
    return tuple(out)


def describe(result: dict) -> str:
    """把命中级别拼成一行可读的摘要（本仓库侧）。"""
    levels = matched_levels(result)
    if not levels:
        return "-"
    return "/".join(f"{lv}" for _ok, lv in levels)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True, help="外部 acceptance_spec.py 的路径")
    ap.add_argument("--base-dir", default=None, help="相对路径基准目录")
    args = ap.parse_args()

    ref_path = Path(args.reference)
    if not ref_path.is_file():
        print(f"[skip] 外部实现不存在：{ref_path}")
        return 2
    ref = load_module(ref_path)

    samples = [
        # —— 基础组（第一轮就有，数字保持不变，便于第一轮证据指针继续成立）——
        ("plain", "out/analysis_note.md::min_bytes=400::contains=结论::contains=闭环", 0),
        ("quoted", 'out/analysis_note.md::contains="结论"', 0),
        ("quoted_cn", "out/analysis_note.md::contains=「结论」", 0),
        ("empty_contains", "out/analysis_note.md::contains=", 0),
        ("missing_file", "out/nope.md::min_bytes=1", 0),
        ("sha_mismatch", "out/analysis_note.md::sha256=deadbeef", 0),
        ("unknown_criterion", "out/analysis_note.md::lt=3", 0),
        ("exit_code_ok", "out/analysis_note.md::exit_code=0", 0),
        ("exit_code_bad", "out/analysis_note.md::exit_code=1", 0),
        ("bare_path", "out/analysis_note.md", 0),
        # —— 扩展组（第二轮补：五种引号 / 空引号值 / min_bytes 边界 / 未命中）——
        ("quoted_ascii_single", "out/analysis_note.md::contains='结论'", 0),
        ("quoted_cjk_double", "out/analysis_note.md::contains=“结论”", 0),
        ("quoted_cjk_single", "out/analysis_note.md::contains=‘结论’", 0),
        ("empty_quoted_value", 'out/analysis_note.md::contains=""', 0),
        ("contains_miss", "out/analysis_note.md::contains=谱系矩阵", 0),
        ("min_bytes_exact", "out/analysis_note.md::min_bytes=449", 0),
        ("min_bytes_over", "out/analysis_note.md::min_bytes=450", 0),
        ("sha_match", "out/analysis_note.md::sha256=__SHA__", 0),
    ]

    # sha_match 样本需要真实摘要，就地替换
    import hashlib

    target = Path(args.base_dir) / "out" / "analysis_note.md" if args.base_dir else None
    if not target or not target.is_file() or target.stat().st_size != 449:
        print("需要本轮 449 字节的 analysis_note.md，请先跑 run_demo.sh 并指定 --base-dir", file=sys.stderr)
        return 2
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    samples = [(name, acc.replace("__SHA__", digest), rc) for name, acc, rc in samples]

    diffs = 0
    print(f"{'sample':<20} {'ok':<6} {'reason':<28} {'命中级别':<12} 一致")
    for name, acc, rc in samples:
        a = mine.verify(acc, exit_code=rc, base_dir=args.base_dir)
        b = ref.verify(acc, exit_code=rc, base_dir=args.base_dir)
        same = normalize(a) == normalize(b)
        if not same:
            diffs += 1
        print(
            f"{name:<20} {str(a['ok']):<6} {str(a['reason']):<28} "
            f"{describe(a):<12} {'Y' if same else 'N'}"
        )

    print(f"\n样本 {len(samples)} 条，差异 {diffs} 条")
    if diffs:
        print("→ 两份实现已经漂移，必须同步后重跑。")
        return 1
    print("→ 与外部实现逐样本一致（含命中级别归一比对）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
