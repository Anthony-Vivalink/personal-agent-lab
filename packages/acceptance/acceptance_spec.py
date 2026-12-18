#!/usr/bin/env python3
"""验收判据参考实现：解析任务卡中的条件并逐条检查文件。

来源与定位
----------
本模块按 DeepSeek Harness（DSH）部署中的判定规则独立实现，
用于示范如何解释验收结果。对应的部署模块为
``<HOME>/astrbot/data/tasks/acceptance_spec.py``。
部署模块与 ``foreman_plane.acceptance`` 处理引号和空串的方式不同，
详见下方「与 foreman_plane 的已知差异」。

判据语法
--------
    path::key=value::key=value

判据含义
--------
    min_bytes=N    文件字节数 >= N
    sha256=<hex>   文件内容 sha256 等于该摘要（大小写不敏感）
    contains=<sub> 文件内容包含该子串（UTF-8 解码，非法字节替换）
    exit_code=N    执行体退出码等于 N

多条判据是 **AND** 关系；未知判据 **fail-closed**（判失败，不放行）。

contains 的**两级匹配**
----------------------
第 1 级：原样匹配（大小写敏感），命中即通过；
第 2 级：仅当第 1 级未命中时，把 expected 两端的**成对**引号剥掉再匹配一次
        （ASCII 双引号 " "、ASCII 单引号 ' '、中文书名号 「 」、
          中文双引号 “ ”、中文单引号 ‘ ’），剥后长度必须 >= 1 才参与匹配。

为什么要有第 2 级：任务卡常把中文子串写成 ``contains="谱系矩阵"``，旧逻辑把
引号当字面量去匹配 → 0 命中 → 产物明明合格却被判 fail（假失败）。

如何查看命中证据（2026-11-14 增加）
--------------------------------------
``checks`` 里那条 contains 判据**无论哪一级命中**，都回填可审计字段：

    matched="literal"          原样命中（值逐字出现在产物里）
    matched="stripped_quotes"  剥掉两端成对引号后命中
    matched="none"             没命中（显式记录「没命中」，不静默）

    matched_value=<实际用于匹配的子串>   仅在命中时出现

动机：foreman 侧那份实现的 contains 分支里 ``actual`` 是**恒为 None** 的展示层
字段（真正的判断是 ``passed = str(expected) in text``），所以「actual=None 且
ok=True」不是假通过，但**命中证据不可见** —— 与 docs/incidents.md 案例 ②「判定逻辑凭空造
证据」同族风险：读者看到 ok=True 却拿不出「到底命中了什么」。

与 dsh_task 部署版的审计差异：部署版只在剥引号命中时写入 ``matched`` 和
``matched_value``。这里还显式记录原样命中（``literal`` 和原值）及未命中
（``none``），便于区分没找到与没记录。``parity_check.py`` 按期望值和通过
状态补齐缺失的命中级别再比较；这些字段不改变 ``ok`` 或 ``reason``。

另有一处**收紧**：expected 为空串（``contains=`` 后面什么都没有）判不通过 ——
旧行为是空串恒真（vacuous pass），属于畸形判据静默放行，按 fail-closed 处理。

与 foreman_plane 的已知差异
--------------------------------------------------
``foreman_plane.acceptance`` 的 contains 是**严格匹配**（不剥引号）、空串按
「恒真」处理。本实现比它**宽松一档**、**收紧一档**：带成对引号时剥引号后能命中
就算通过；空串判不通过。DSH 任务采用这里的语义。历史部署中的
foreman 流程不调用 acceptance.verify，当时这处差异只影响比对。

reason 取值
-----------
    acceptance_invalid          验收串本身格式非法（路径段不合法 / 空）
    artifact_missing            产物不存在
    artifact_not_a_file         产物不是普通文件（目录等）
    artifact_unreadable         产物读不了（权限 / IO 错误）
    acceptance_criterion_failed 已识别判据没过
    acceptance_unknown_criterion 未识别判据（fail-closed）
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

__all__ = [
    "ACCEPT_PATH_RE",
    "REASON_INVALID",
    "REASON_MISSING",
    "REASON_NOT_A_FILE",
    "REASON_UNREADABLE",
    "REASON_CRITERION_FAILED",
    "REASON_UNKNOWN_CRITERION",
    "REASONS",
    "REASON_TEXT",
    "parse_acceptance",
    "split_acceptance",
    "has_criteria",
    "verify",
    "artifact_ready",
]

#: 验收路径段允许的字符集（与 foreman_plane.contract.ACCEPT_PATH_RE 同款）。
ACCEPT_PATH_RE = r"^[A-Za-z0-9_\-./~]{1,200}$"

REASON_INVALID = "acceptance_invalid"
REASON_MISSING = "artifact_missing"
REASON_NOT_A_FILE = "artifact_not_a_file"
REASON_UNREADABLE = "artifact_unreadable"
REASON_CRITERION_FAILED = "acceptance_criterion_failed"
REASON_UNKNOWN_CRITERION = "acceptance_unknown_criterion"

REASONS = (
    REASON_INVALID,
    REASON_MISSING,
    REASON_NOT_A_FILE,
    REASON_UNREADABLE,
    REASON_CRITERION_FAILED,
    REASON_UNKNOWN_CRITERION,
)

#: reason -> 一句话中文说明
REASON_TEXT = {
    REASON_INVALID: "验收串格式非法",
    REASON_MISSING: "产物不存在",
    REASON_NOT_A_FILE: "产物不是普通文件",
    REASON_UNREADABLE: "产物读不了",
    REASON_CRITERION_FAILED: "内容判据未命中",
    REASON_UNKNOWN_CRITERION: "未知判据（fail-closed）",
}

#: contains 兜底匹配允许剥掉的**成对**引号（左, 右）。只认成对的、只剥一次。
_QUOTE_PAIRS = (('"', '"'), ("'", "'"), ('「', '」'), ('“', '”'), ('‘', '’'))


def _as_int(value) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _strip_paired_quotes(value) -> str | None:
    """剥掉 value 两端的**成对**引号；不成对或剥完为空则返回 None。"""
    text = str(value)
    for left, right in _QUOTE_PAIRS:
        if len(text) >= 2 and text.startswith(left) and text.endswith(right):
            inner = text[1:-1]
            return inner if len(inner) >= 1 else None
    return None


def split_acceptance(value):
    """把 ``path::key=value::key=value`` 拆成 ``(path, [(key, value)])``。

    * 第一段是路径（strip 过）；
    * 其余每段是 ``key=value``，按第一个 ``=`` 切开；没有 ``=`` 的段当成
      ``(段名, "")``；空段直接跳过；value **不 strip**。
    """
    if value is None:
        return None, []
    raw = str(value).strip()
    if not raw:
        return None, []
    parts = raw.split("::")
    path = parts[0].strip()
    criteria = []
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


#: 别名（对外统一叫 parse_acceptance）
parse_acceptance = split_acceptance


def has_criteria(acceptance) -> bool:
    """验收串里有没有内容判据（``::`` 形式）。"""
    _path, criteria = split_acceptance(acceptance)
    return bool(criteria)


def _resolve(raw_path, base_dir):
    """相对路径按 base_dir 解析；绝对路径原样用。base_dir 缺省 = 当前目录。"""
    target = Path(str(raw_path)).expanduser()
    if not target.is_absolute():
        base = Path(str(base_dir)).expanduser() if base_dir else Path.cwd()
        target = base / target
    return target


def _check_path(raw_path) -> bool:
    return bool(raw_path) and bool(re.match(ACCEPT_PATH_RE, str(raw_path)))


def _verify_impl(raw_path, criteria, exit_code, base_dir):
    """核心校验：路径 -> 读文件 -> 逐条判据。返回 dict。"""
    if not raw_path or not _check_path(raw_path):
        return {"ok": False, "path": raw_path, "checks": [], "reason": REASON_INVALID}

    target = _resolve(raw_path, base_dir)

    checks = []
    if not target.exists():
        checks.append({"name": "exists", "expected": True, "actual": False, "ok": False})
        return {"ok": False, "path": str(target), "checks": checks, "reason": REASON_MISSING}
    checks.append({"name": "exists", "expected": True, "actual": True, "ok": True})

    if not target.is_file():
        return {"ok": False, "path": str(target), "checks": checks, "reason": REASON_NOT_A_FILE}

    try:
        data = target.read_bytes()
    except OSError:
        return {"ok": False, "path": str(target), "checks": checks, "reason": REASON_UNREADABLE}
    text = data.decode("utf-8", errors="replace")

    ok = True
    reason = None
    for name, expected in criteria:
        key = str(name).strip().lower()
        check_extra: dict = {}
        if key == "min_bytes":
            wanted = _as_int(expected)
            actual = len(data)
            passed = wanted is not None and actual >= wanted
            record_expected = wanted
        elif key == "sha256":
            actual = hashlib.sha256(data).hexdigest()
            passed = actual.lower() == str(expected).strip().lower()
            record_expected = str(expected).strip().lower()
        elif key == "contains":
            actual = None
            raw = str(expected)
            record_expected = raw
            if not raw:
                # 畸形判据：期望值为空（contains= 后面什么都没有）→ 空串恒真，
                # 判不通过（fail-closed），不让畸形判据静默放行。
                passed = False
                check_extra = {
                    "matched": "none",
                    "note": "期望值为空（畸形判据），fail-closed 判不通过",
                }
            else:
                # 第一级：原样匹配（与旧行为逐字一致）
                passed = raw in text
                if passed:
                    # 命中也要留痕：原样命中（literal）
                    check_extra = {"matched": "literal", "matched_value": raw}
                else:
                    # 第二级：剥掉两端成对引号再匹配一次（任务卡常写 contains="中文串"）
                    stripped = _strip_paired_quotes(raw)
                    if stripped is not None and stripped in text:
                        passed = True
                        check_extra = {"matched": "stripped_quotes", "matched_value": stripped}
                    else:
                        # 显式记录「没命中」，不留空白让人猜
                        check_extra = {"matched": "none"}
        elif key == "exit_code":
            wanted = _as_int(expected)
            actual = exit_code
            passed = wanted is not None and exit_code is not None and int(exit_code) == wanted
            record_expected = wanted
        else:
            checks.append({"name": key, "expected": str(expected), "actual": None, "ok": False})
            ok = False
            reason = reason or REASON_UNKNOWN_CRITERION
            continue
        check = {"name": key, "expected": record_expected, "actual": actual, "ok": bool(passed)}
        check.update(check_extra)
        checks.append(check)
        if not passed:
            ok = False
            reason = reason or REASON_CRITERION_FAILED

    return {"ok": ok, "path": str(target), "checks": checks, "reason": reason}


def verify(acceptance, exit_code=None, base_dir=None):
    """按验收串校验产物。

    参数
      acceptance : 验收串（``path`` 或 ``path::key=value::...``）；None/空 -> ok=True
      exit_code  : 执行体退出码（给 ``exit_code=N`` 判据用）；None -> 该判据不过
      base_dir   : 相对路径的基准目录（= 任务 workdir）

    返回 dict：``{"ok": bool, "path": str|None, "checks": [...], "reason": str|None}``
    """
    if acceptance is None or not str(acceptance).strip():
        return {"ok": True, "path": None, "checks": [], "reason": None}
    raw_path, criteria = split_acceptance(acceptance)
    return _verify_impl(raw_path, criteria, exit_code, base_dir)


def artifact_ready(acceptance, base_dir=None):
    """「产物是否就位」视图：**忽略 exit_code 判据**（没有 rc 上下文时用）。

    * 裸路径：路径存在即 True（含目录，不做路径正则校验）；
    * 含判据：产物在 + 其它判据全过（exit_code 判据跳过）。
    """
    if acceptance is None or not str(acceptance).strip():
        return True
    raw_path, criteria = split_acceptance(acceptance)
    if not criteria:
        if not raw_path:
            return False
        try:
            return _resolve(raw_path, base_dir).exists()
        except OSError:
            return False
    kept = [(k, v) for k, v in criteria if str(k).strip().lower() != "exit_code"]
    res = _verify_impl(raw_path, kept, None, base_dir)
    return bool(res["ok"])


if __name__ == "__main__":
    import json
    import sys

    acc = sys.argv[1] if len(sys.argv) > 1 else None
    rc = int(sys.argv[2]) if len(sys.argv) > 2 else None
    base = sys.argv[3] if len(sys.argv) > 3 else None
    res = verify(acc, rc, base)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["ok"] else 1)
