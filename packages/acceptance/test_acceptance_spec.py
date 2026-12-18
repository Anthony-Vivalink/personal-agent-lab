#!/usr/bin/env python3
"""test_acceptance_spec.py —— 参考实现的单测。

跑法（本机 pytest 未装，见 docs/99-delivery-selfcheck.md）：

    python3 -m unittest test_acceptance_spec -v            # 在 packages/acceptance 下
    python3 -m unittest discover -s packages/acceptance -p 'test_*.py' -v   # 在仓库根下

为什么用标准库 unittest 而不是 pytest
--------------------------------------
本机 ``python3 -m pytest --version`` 的真实输出是 ``No module named pytest``，
而本轮授权范围明确禁止安装依赖（不 pip / 不 apt / 不装 venv 凑假输出）。
所以这批用例写成标准库 ``unittest.TestCase``、文件名 ``test_*.py`` ——
**将来装上 pytest，同一批用例可以被 pytest 直接收集**，不需要改写。
本文件的断言只依赖标准库。

覆盖矩阵（第二轮补齐的用例见 ``# ── 第二轮补齐 ──`` 分隔线）
------------------------------------------------------------
    contains 原样命中 / 不命中 / 五种引号各一条 / 不成对引号 / 空值 / 空引号值
    contains 命中回填 matched + matched_value（literal 与 stripped_quotes 各一）
    contains 未命中显式记 matched="none"
    min_bytes 达标 / 差 1 字节边界
    sha256 匹配 / 大小写不敏感 / 不匹配
    exit_code 0 / 非 0 / 缺失
    exists 存在 / 缺失
    路径非法 / 目录当产物 / 未知判据 fail-closed / 多判据 AND / 空验收串 /
    artifact_ready
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

# 允许从仓库根目录直接跑（unittest discover / 未来 pytest 收集都成立）
sys.path.insert(0, str(Path(__file__).resolve().parent))

import acceptance_spec as spec  # noqa: E402


def _contains_check(result: dict) -> dict:
    """从 verify() 的返回里取出那一条 contains 判据记录。"""
    hits = [c for c in result["checks"] if c.get("name") == "contains"]
    assert len(hits) == 1, f"期望恰好一条 contains 记录，实际 {result['checks']!r}"
    return hits[0]


class AcceptanceTest(unittest.TestCase):
    """验收判据实现的全部用例。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.body = "结论：闭环成立。\n"
        (self.base / "a.md").write_text(self.body, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # ── contains 两级匹配 ──
    def test_contains_literal_hit(self):
        """原样命中：值逐字出现在产物里。"""
        res = spec.verify("a.md::contains=结论", exit_code=0, base_dir=self.base)
        self.assertTrue(res["ok"], res)
        self.assertIsNone(res["reason"])

    def test_contains_literal_miss(self):
        """原样不命中 -> 判不通过。"""
        res = spec.verify("a.md::contains=不存在", exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    def test_contains_strips_paired_quotes(self):
        """带成对引号的值：剥引号后命中 -> 通过，并留下审计字段（总览）。"""
        for quoted in ('"结论"', "'结论'", "「结论」", "“结论”", "‘结论’"):
            with self.subTest(quoted=quoted):
                res = spec.verify(f"a.md::contains={quoted}", exit_code=0, base_dir=self.base)
                self.assertTrue(res["ok"], (quoted, res))
                hit = _contains_check(res)
                self.assertEqual(hit.get("matched"), "stripped_quotes")
                self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_quoted_ascii_double_quote(self):
        """五种引号之一：ASCII 双引号（独立用例）。"""
        res = spec.verify('a.md::contains="结论"', exit_code=0, base_dir=self.base)
        self.assertTrue(res["ok"], res)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "stripped_quotes")
        self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_quoted_ascii_single_quote(self):
        """五种引号之二：ASCII 单引号（独立用例）。"""
        res = spec.verify("a.md::contains='结论'", exit_code=0, base_dir=self.base)
        self.assertTrue(res["ok"], res)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "stripped_quotes")
        self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_quoted_cjk_corner_bracket(self):
        """五种引号之三：中文书名号「」（独立用例）。"""
        res = spec.verify("a.md::contains=「结论」", exit_code=0, base_dir=self.base)
        self.assertTrue(res["ok"], res)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "stripped_quotes")
        self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_quoted_cjk_double_quote(self):
        """五种引号之四：中文双引号“”（独立用例）。"""
        res = spec.verify("a.md::contains=“结论”", exit_code=0, base_dir=self.base)
        self.assertTrue(res["ok"], res)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "stripped_quotes")
        self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_quoted_cjk_single_quote(self):
        """五种引号之五：中文单引号‘’（独立用例）。"""
        res = spec.verify("a.md::contains=‘结论’", exit_code=0, base_dir=self.base)
        self.assertTrue(res["ok"], res)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "stripped_quotes")
        self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_unpaired_quote_not_stripped(self):
        """不成对引号不剥 -> 判不通过（不猜）。"""
        res = spec.verify('a.md::contains="结论', exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    def test_contains_empty_is_fail_closed(self):
        """空期望值（contains= 后面什么都没有）不恒真。"""
        res = spec.verify("a.md::contains=", exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    def test_contains_empty_after_stripping_fails(self):
        """值只剩一对引号 -> 剥完为空，不参与兜底匹配 -> 判不通过。"""
        res = spec.verify('a.md::contains=""', exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    def test_contains_missing_substring_fails(self):
        """产物里确实没有该子串 -> 判否（反向用例，独立）。"""
        res = spec.verify("a.md::contains=谱系矩阵", exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    # ── contains 命中证据回填（第二轮补齐）──
    def test_contains_literal_hit_reports_matched_literal(self):
        """原样命中必须回填 matched="literal" 与非空 matched_value。"""
        res = spec.verify("a.md::contains=结论", exit_code=0, base_dir=self.base)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "literal")
        self.assertTrue(hit.get("matched_value"))
        self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_stripped_quotes_reports_matched_value(self):
        """剥引号命中必须回填 matched="stripped_quotes" 与剥后的子串。"""
        res = spec.verify('a.md::contains="结论"', exit_code=0, base_dir=self.base)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "stripped_quotes")
        self.assertTrue(hit.get("matched_value"))
        self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_matched_value_non_empty_on_any_hit(self):
        """任何一级命中，matched_value 都非空（可审计：拿得出命中了什么）。"""
        for value in ("结论", '"结论"', "'结论'", "「结论」", "“结论”", "‘结论’"):
            with self.subTest(value=value):
                res = spec.verify(f"a.md::contains={value}", exit_code=0, base_dir=self.base)
                self.assertTrue(res["ok"], (value, res))
                hit = _contains_check(res)
                self.assertIn(hit.get("matched"), ("literal", "stripped_quotes"))
                self.assertTrue((hit.get("matched_value") or "").strip())

    def test_contains_miss_reports_matched_none(self):
        """未命中显式记 matched="none"（不留空白让人猜）。"""
        res = spec.verify("a.md::contains=不存在", exit_code=0, base_dir=self.base)
        hit = _contains_check(res)
        self.assertEqual(hit.get("matched"), "none")
        self.assertIsNone(hit.get("matched_value"))

    # ── min_bytes ──
    def test_min_bytes(self):
        """达标即通过。"""
        n = len(self.body.encode("utf-8"))
        self.assertTrue(spec.verify(f"a.md::min_bytes={n}", base_dir=self.base)["ok"])

    def test_min_bytes_boundary_off_by_one(self):
        """差 1 字节的边界：正好 N 字节通过，N+1 判否（独立用例）。"""
        n = len(self.body.encode("utf-8"))
        self.assertEqual((self.base / "a.md").stat().st_size, n)
        res_ok = spec.verify(f"a.md::min_bytes={n}", base_dir=self.base)
        self.assertTrue(res_ok["ok"], res_ok)
        res_bad = spec.verify(f"a.md::min_bytes={n + 1}", base_dir=self.base)
        self.assertFalse(res_bad["ok"], res_bad)
        self.assertEqual(res_bad["reason"], spec.REASON_CRITERION_FAILED)
        # 边界往下一档：少 1 字节的判据必须也通过（防 off-by-one 反向）
        res_lower = spec.verify(f"a.md::min_bytes={n - 1}", base_dir=self.base)
        self.assertTrue(res_lower["ok"], res_lower)

    # ── sha256 ──
    def test_sha256(self):
        """摘要匹配即通过。"""
        digest = hashlib.sha256(self.body.encode("utf-8")).hexdigest()
        self.assertTrue(spec.verify(f"a.md::sha256={digest}", base_dir=self.base)["ok"])

    def test_sha256_uppercase_matches(self):
        """大小写不敏感。"""
        digest = hashlib.sha256(self.body.encode("utf-8")).hexdigest().upper()
        self.assertTrue(spec.verify(f"a.md::sha256={digest}", base_dir=self.base)["ok"])

    def test_sha256_mismatch(self):
        """摘要不匹配 -> 判否（反向用例，独立）。"""
        res = spec.verify("a.md::sha256=deadbeef", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    # ── exit_code ──
    def test_exit_code(self):
        """exit_code=0 且实际 rc=0 -> 通过。"""
        self.assertTrue(spec.verify("a.md::exit_code=0", exit_code=0, base_dir=self.base)["ok"])

    def test_exit_code_nonzero_fails(self):
        """exit_code=0 但实际 rc 非 0 -> 判否（反向用例，独立）。"""
        res = spec.verify("a.md::exit_code=0", exit_code=1, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)
        # 判据写非 0、实际也是那个非 0 -> 通过
        self.assertTrue(spec.verify("a.md::exit_code=2", exit_code=2, base_dir=self.base)["ok"])

    def test_exit_code_missing_fails(self):
        """没有 rc 上下文 -> exit_code 判据不过（不编造 rc）。"""
        res = spec.verify("a.md::exit_code=0", exit_code=None, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    # ── exists ──
    def test_exists_present(self):
        """产物存在 -> checks 里有一条 exists=True 的记录（独立用例）。"""
        res = spec.verify("a.md::min_bytes=1", base_dir=self.base)
        self.assertTrue(res["ok"], res)
        ex = [c for c in res["checks"] if c.get("name") == "exists"]
        self.assertEqual(len(ex), 1)
        self.assertTrue(ex[0]["ok"])
        self.assertTrue(ex[0]["actual"])

    def test_exists_missing(self):
        """产物缺失 -> exists=False + reason=artifact_missing（独立用例）。"""
        res = spec.verify("nope.md::min_bytes=1", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_MISSING)
        ex = [c for c in res["checks"] if c.get("name") == "exists"]
        self.assertEqual(len(ex), 1)
        self.assertFalse(ex[0]["ok"])
        self.assertFalse(ex[0]["actual"])

    # ── 路径与未知判据 ──
    def test_missing_artifact(self):
        res = spec.verify("nope.md::min_bytes=1", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_MISSING)

    def test_invalid_path(self):
        """路径含空格 -> 判非法（路径段正则只收 [A-Za-z0-9_\\-./~]）。"""
        res = spec.verify("a b.md::min_bytes=1", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_INVALID)

    def test_artifact_not_a_file(self):
        """路径是目录 -> artifact_not_a_file。"""
        (self.base / "dir").mkdir()
        res = spec.verify("dir::min_bytes=1", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_NOT_A_FILE)

    def test_unknown_criterion_fails_closed(self):
        """未知判据 fail-closed（不放行）。"""
        res = spec.verify("a.md::lt=3", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_UNKNOWN_CRITERION)

    def test_criteria_are_anded(self):
        """多条判据是 AND 关系：一条不过就整体不过。"""
        res = spec.verify("a.md::min_bytes=1::contains=不存在", base_dir=self.base)
        self.assertFalse(res["ok"])

    def test_empty_acceptance_is_ok(self):
        """没有验收串 -> ok=True（不凭空造失败）。"""
        self.assertTrue(spec.verify(None)["ok"])
        self.assertTrue(spec.verify("")["ok"])

    def test_artifact_ready_ignores_exit_code(self):
        """artifact_ready 视图忽略 exit_code 判据。"""
        self.assertTrue(spec.artifact_ready("a.md::exit_code=9", base_dir=self.base))
        self.assertFalse(spec.artifact_ready("a.md::contains=不存在", base_dir=self.base))


if __name__ == "__main__":
    unittest.main(verbosity=2)
