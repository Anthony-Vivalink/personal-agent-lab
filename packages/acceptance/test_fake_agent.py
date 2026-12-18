"""Test the executable boundary from isolated workdirs, without foreman-plane."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


DEMO = Path(__file__).resolve().parents[2] / "examples" / "fake-agent"


class FakeAgentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root / "work"
        self.work.mkdir()

    def agent(self, spec, rc):
        result = subprocess.run(
            [sys.executable, str(DEMO / "fake_agent.py"), f"【验收】{spec}"],
            cwd=self.work, env={**os.environ, "HOME": str(self.root)},
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, rc, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_relative_output(self):
        self.agent("out/sub/note.md::contains=结论", 0)
        self.assertIn("结论", (self.work / "out/sub/note.md").read_text(encoding="utf-8"))

    def test_absolute_even_inside_workdir(self):
        target = self.work / "note.md"
        self.agent(str(target), 2)
        self.assertFalse(target.exists())

    def test_parent_traversal(self):
        self.agent("../outside/note.md", 2)
        self.assertFalse((self.root / "outside").exists())

    def test_home_expansion(self):
        self.agent("~/note.md", 2)
        self.assertFalse((self.root / "note.md").exists())

    def test_symlink_escape(self):
        (self.work / "out").symlink_to(self.root, target_is_directory=True)
        (self.work / "file.md").symlink_to(self.root / "note.md")
        for path in ("out/note.md", "file.md"):
            with self.subTest(path=path):
                self.agent(path, 2)
                self.assertFalse((self.root / "note.md").exists())

    def test_hard_link_cannot_overwrite_external_file(self):
        target = self.root / "note.md"
        target.write_bytes(b"original")
        os.link(target, self.work / "file.md")
        self.agent("file.md", 2)
        self.assertEqual(target.read_bytes(), b"original")

    def test_unknown_first_and_after_success(self):
        for criteria in ("unknown=x", "contains=ok::unknown=x"):
            with self.subTest(criteria=criteria):
                output = self.agent(f"out/note.md::{criteria}", 1)
                self.assertIn("unknown criterion", output)
                self.assertIn("self-check rc=1", output)

    def demo(self, cli="/bin/true"):
        for name in ("run_demo.sh", "agents.json"):
            shutil.copy(DEMO / name, self.work)
        return subprocess.run(
            ["bash", "run_demo.sh"], cwd=self.work, capture_output=True, text=True,
            env={**os.environ, "FOREMAN_HOME": str(self.root / "external"),
                 "FOREMAN_PLANE_CLI": str(cli)},
        )

    def test_demo_rejects_false_success_and_clears_stale_output(self):
        outside = self.root / "external"
        outside.mkdir()
        sentinel = outside / "keep"
        sentinel.touch()
        stale = self.work / "out/analysis_note.md"
        stale.parent.mkdir()
        stale.write_bytes(b"stale")
        result = self.demo()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expected exit_code=2 got 0", result.stderr)
        self.assertFalse(stale.exists())
        self.assertTrue(sentinel.exists())
        self.assertFalse((outside / "agents.json").exists())

    def test_demo_rejects_wrong_reason_despite_exit_two(self):
        cli = self.work / "stub-cli"
        for step, expected, wrong in ((3, "duplicate_task", "dependency_unknown"),
                                      (4, "dependency_unknown", "duplicate_task"),
                                      (5, "dependency_unknown", "dependency_unknown_extra")):
            with self.subTest(step=step):
                cli.write_text(f"""#!/usr/bin/env bash
[[ $1 == dispatch ]] || exit 0
counter="$FOREMAN_HOME/dispatch-count"
n=0
if [[ -f $counter ]]; then read -r n < "$counter"; fi
echo $((++n)) > "$counter"
if (( n < 3 )); then exit 0; fi
reason=dependency_unknown
if (( n == 3 )); then reason=duplicate_task; fi
if (( n == {step} )); then reason={wrong}; fi
echo "blocked: $reason"
exit 2
""", encoding="utf-8")
                cli.chmod(0o700)
                result = self.demo(cli)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(f"blocked: {wrong}\n[exit_code=2]", result.stdout)
                self.assertIn(f"[UNEXPECTED] expected blocked: {expected}", result.stderr)

    def test_demo_refuses_linked_cleanup_directory(self):
        (self.work / "out").symlink_to(self.root, target_is_directory=True)
        result = self.demo()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("拒绝清理", result.stderr)
        self.assertTrue((self.work / "out").is_symlink())
