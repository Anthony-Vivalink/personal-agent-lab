#!/usr/bin/env python3
"""模拟执行程序：写出符合格式要求的文件，不调用模型。

这段程序演示文件检查流程，不读取上游数据，也不判断分析是否正确。

1. 从任务卡正文里读出【验收】判据串（``path::key=value::key=value``）；
2. 逐字写入 contains 指定的子串；
   若字节数不足 min_bytes，则补齐长度；
3. 输出文件路径、字节数和每条判据的自检结果。

脚本不导入 foreman_plane 或私有模块。
foreman-plane 使用相同的任务卡独立检查文件，
不会把脚本打印的自评当作验收结果。

用法（foreman-plane 会这样调）：
    python3 fake_agent.py "<任务卡正文>"
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

#: 与 foreman_plane.contract 相同的任务卡标记（只认 bracketed 形式 + 冒号形式）。
_MARKER = re.compile(r"[【\[]\s*(?:验收|acceptance)\s*[】\]]\s*[:：]?\s*", re.IGNORECASE)

#: 判据路径段允许的字符集（与 foreman_plane.contract.ACCEPT_PATH_RE 相同）。
_PATH_RE = re.compile(r"^[A-Za-z0-9_\-./~]{1,200}$")


def extract_acceptance(task_text: str) -> str | None:
    """从任务卡正文里取出【验收】判据串。"""
    match = _MARKER.search(task_text or "")
    if match is None:
        return None
    tail = task_text[match.end():]
    line = tail.split("\n", 1)[0].strip()
    if line:
        return line
    for candidate in tail.split("\n")[1:]:
        chunk = candidate.strip()
        if not chunk:
            continue
        return chunk
    return None


def split_acceptance(value: str) -> tuple[str | None, list[tuple[str, str]]]:
    """``path::key=value::key=value`` -> (path, [(key, value)])。"""
    parts = str(value).strip().split("::")
    path = parts[0].strip()
    criteria: list[tuple[str, str]] = []
    for part in parts[1:]:
        chunk = part.strip()
        if not chunk:
            continue
        if "=" not in chunk:
            criteria.append((chunk, ""))
            continue
        key, val = chunk.split("=", 1)
        criteria.append((key.strip(), val))
    return (path or None), criteria


def _as_int(value: str) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def build_body(criteria: list[tuple[str, str]], task_text: str) -> str:
    """生成演示文本：每个 contains 子串都逐字出现，长度补到 min_bytes。"""
    contains = [val for name, val in criteria if name.strip().lower() == "contains"]
    min_bytes = 0
    for name, val in criteria:
        if name.strip().lower() == "min_bytes":
            wanted = _as_int(val)
            min_bytes = max(min_bytes, wanted or 0)

    title = task_text.strip().split("\n", 1)[0][:60] or "fake-agent 产物"
    lines = [
        "# " + title,
        "",
        "本文件由 examples/fake-agent/fake_agent.py 生成。",
        "",
        "## 判据回显",
        "",
    ]
    for name, val in criteria:
        lines.append(f"- {name} = {val}")
    lines += ["", "## 结论", ""]
    for item in contains:
        lines.append(f"- {item}")
    if not contains:
        lines.append("- （本任务未声明 contains 判据）")
    lines += ["", "## 闭环", "",
              "- 本文件的存在与内容，由调度器 foreman-plane 用同一张任务卡的判据独立判定；",
              "- 执行体自身的自评不参与判定。", ""]

    body = "\n".join(lines)
    if len(body.encode("utf-8")) < min_bytes:
        pad = min_bytes - len(body.encode("utf-8"))
        body += ("·" * max(pad, 0)) + "\n"
    return body


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: fake_agent.py <task-card-text>", file=sys.stderr)
        return 2
    task_text = argv[1]

    acceptance = extract_acceptance(task_text)
    if not acceptance:
        print("no 【验收】 marker found in the task card", file=sys.stderr)
        return 2
    path, criteria = split_acceptance(acceptance)
    if not path or not _PATH_RE.match(path):
        print(f"invalid acceptance path: {path!r}", file=sys.stderr)
        return 2

    # 契约的路径正则只管语法；实际写入另限制在任务工作目录内。
    base = Path.cwd().resolve()
    relative = Path(path)
    try:
        if relative.is_absolute() or path.startswith("~") or ".." in relative.parts:
            raise ValueError("expected a relative path without traversal")
        target = (base / relative).resolve()
        target.relative_to(base)  # 包括中间目录、末级文件的符号链接
        if target.exists() and (not target.is_file() or target.stat().st_nlink > 1):
            raise ValueError("not a regular single-link file")
        target.parent.mkdir(parents=True, exist_ok=True)
        body = build_body(criteria, task_text)
        target.write_bytes(body.encode("utf-8"))
        data = target.read_bytes()
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"invalid output path: {path!r}: {exc}", file=sys.stderr)
        return 2

    print(f"fake-agent: task card parsed")
    print(f"fake-agent: acceptance = {acceptance}")
    print(f"fake-agent: wrote {target} ({len(data)} bytes)")

    rc = 0
    for name, expected in criteria:
        key = name.strip().lower()
        if key == "min_bytes":
            wanted = _as_int(expected)
            ok = wanted is not None and len(data) >= wanted
            print(f"fake-agent:   min_bytes expected={wanted} actual={len(data)} ok={ok}")
        elif key == "contains":
            ok = str(expected) in data.decode("utf-8", errors="replace")
            print(f"fake-agent:   contains expected={expected!r} ok={ok}")
        elif key == "sha256":
            actual = hashlib.sha256(data).hexdigest()
            ok = actual.lower() == str(expected).strip().lower()
            print(f"fake-agent:   sha256 expected={expected} actual={actual} ok={ok}")
        elif key == "exit_code":
            wanted = _as_int(expected)
            ok = wanted is not None and wanted == 0
            print(f"fake-agent:   exit_code expected={wanted} ok={ok}")
        else:
            print(f"fake-agent:   unknown criterion {name!r} (fail-closed by the plane)")
            ok = False
        if not ok:
            rc = 1

    print(f"fake-agent: self-check rc={rc} (自检只影响退出码，文件由调度器独立检查)")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
