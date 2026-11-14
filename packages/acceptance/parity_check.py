#!/usr/bin/env python3
"""parity_check.py —— 把本仓库的参考实现与一份**外部**实现逐样本比对。

用途：验收判据一旦有「两份实现」，就必须有一道防漂移的护栏。本脚本直接比对：

    本仓库 packages/acceptance/acceptance_spec.py   （参考实现）
    --reference 指向的外部模块                        （默认：本机生产侧那份）

用法：
    python3 parity_check.py --reference /path/to/acceptance_spec.py \
        --base-dir /path/to/some/dir [--foreman-src /path/to/foreman-plane/src]

退出码：0 = 与外部实现逐样本一致；1 = 有差异；2 = 外部实现找不到（跳过）。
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
    return (bool(result.get("ok")), result.get("reason"), checks)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True, help="外部 acceptance_spec.py 的路径")
    ap.add_argument("--base-dir", default=None, help="相对路径基准目录")
    ap.add_argument("--foreman-src", default=None, help="foreman-plane 的 src 目录（可选，用于差异表）")
    args = ap.parse_args()

    ref_path = Path(args.reference)
    if not ref_path.is_file():
        print(f"[skip] 外部实现不存在：{ref_path}")
        return 2
    ref = load_module(ref_path)

    samples = [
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
    ]

    diffs = 0
    print(f"{'sample':<20} {'ok':<6} {'reason':<28} 一致")
    for name, acc, rc in samples:
        a = mine.verify(acc, exit_code=rc, base_dir=args.base_dir)
        b = ref.verify(acc, exit_code=rc, base_dir=args.base_dir)
        same = normalize(a) == normalize(b)
        if not same:
            diffs += 1
        print(f"{name:<20} {str(a['ok']):<6} {str(a['reason']):<28} {'Y' if same else 'N'}")

    print(f"\n样本 {len(samples)} 条，差异 {diffs} 条")
    if diffs:
        print("→ 两份实现已经漂移，必须同步后重跑。")
        return 1
    print("→ 与外部实现逐样本一致。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
