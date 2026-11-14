#!/usr/bin/env python3
"""test_acceptance_spec.py —— 参考实现的单测（python3 -m unittest 直接跑）。"""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

import acceptance_spec as spec


class AcceptanceTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.body = "结论：闭环成立。\n"
        (self.base / "a.md").write_text(self.body, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # --- contains 两级匹配 ---
    def test_contains_literal_hit(self):
        res = spec.verify("a.md::contains=结论", exit_code=0, base_dir=self.base)
        self.assertTrue(res["ok"], res)
        self.assertIsNone(res["reason"])

    def test_contains_literal_miss(self):
        res = spec.verify("a.md::contains=不存在", exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_CRITERION_FAILED)

    def test_contains_strips_paired_quotes(self):
        """带成对引号的值：剥引号后命中 -> 通过，并留下审计字段。"""
        for quoted in ('"结论"', "'结论'", "「结论」", "“结论”", "‘结论’"):
            with self.subTest(quoted=quoted):
                res = spec.verify(f"a.md::contains={quoted}", exit_code=0, base_dir=self.base)
                self.assertTrue(res["ok"], (quoted, res))
                hit = [c for c in res["checks"] if c["name"] == "contains"][0]
                self.assertEqual(hit.get("matched"), "stripped_quotes")
                self.assertEqual(hit.get("matched_value"), "结论")

    def test_contains_unpaired_quote_not_stripped(self):
        """不成对引号不剥 -> 判不通过（不猜）。"""
        res = spec.verify('a.md::contains="结论', exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])

    def test_contains_empty_is_fail_closed(self):
        """空期望值不恒真。"""
        res = spec.verify("a.md::contains=", exit_code=0, base_dir=self.base)
        self.assertFalse(res["ok"])

    # --- min_bytes / sha256 / exit_code ---
    def test_min_bytes(self):
        n = len(self.body.encode("utf-8"))
        self.assertTrue(spec.verify(f"a.md::min_bytes={n}", base_dir=self.base)["ok"])
        self.assertFalse(spec.verify(f"a.md::min_bytes={n + 1}", base_dir=self.base)["ok"])

    def test_sha256(self):
        digest = hashlib.sha256(self.body.encode("utf-8")).hexdigest()
        self.assertTrue(spec.verify(f"a.md::sha256={digest}", base_dir=self.base)["ok"])
        self.assertTrue(spec.verify(f"a.md::sha256={digest.upper()}", base_dir=self.base)["ok"])
        self.assertFalse(spec.verify("a.md::sha256=deadbeef", base_dir=self.base)["ok"])

    def test_exit_code(self):
        self.assertTrue(spec.verify("a.md::exit_code=0", exit_code=0, base_dir=self.base)["ok"])
        self.assertFalse(spec.verify("a.md::exit_code=0", exit_code=1, base_dir=self.base)["ok"])
        self.assertFalse(spec.verify("a.md::exit_code=0", exit_code=None, base_dir=self.base)["ok"])

    # --- 路径与未知判据 ---
    def test_missing_artifact(self):
        res = spec.verify("nope.md::min_bytes=1", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_MISSING)

    def test_invalid_path(self):
        res = spec.verify("a b.md::min_bytes=1", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_INVALID)

    def test_unknown_criterion_fails_closed(self):
        res = spec.verify("a.md::lt=3", base_dir=self.base)
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], spec.REASON_UNKNOWN_CRITERION)

    def test_criteria_are_anded(self):
        res = spec.verify("a.md::min_bytes=1::contains=不存在", base_dir=self.base)
        self.assertFalse(res["ok"])

    def test_empty_acceptance_is_ok(self):
        self.assertTrue(spec.verify(None)["ok"])
        self.assertTrue(spec.verify("")["ok"])

    def test_artifact_ready_ignores_exit_code(self):
        self.assertTrue(spec.artifact_ready("a.md::exit_code=9", base_dir=self.base))
        self.assertFalse(spec.artifact_ready("a.md::contains=不存在", base_dir=self.base))


if __name__ == "__main__":
    unittest.main(verbosity=2)
