"""Exercise the project launcher without network access or model calls."""

import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


RUN = runpy.run_path(str(Path(__file__).resolve().parents[1] / "run"))
main = RUN["main"]


class LauncherTests(unittest.TestCase):
    """Verify explicit task selection, safe argv construction and diagnostics."""

    def setUp(self):
        """Create a project and executable whose paths contain spaces."""
        self.temp = tempfile.TemporaryDirectory(prefix="agent launcher ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project with spaces"
        projects = self.root / "agents/projects"
        projects.mkdir(parents=True)
        for task_id, mode in (("T-001", "implement"), ("R-001", "research")):
            (projects / f"{task_id}.md").write_text(
                f"# {task_id}: Example\n\n| Modus | `{mode}` |\n", encoding="utf-8")
        (projects / "NOT_A_TASK.md").write_text("# Not a task", encoding="utf-8")
        self.binary = self.root / "fake codex"
        self.binary.write_text(
            f"#!{sys.executable}\n"
            "import json, os, pathlib, sys\n"
            "if '--version' in sys.argv:\n"
            "    print('fake-cli 1.0')\n"
            "else:\n"
            "    print(json.dumps(sys.argv[1:]), flush=True)\n"
            "    print('stderr example', file=sys.stderr, flush=True)\n"
            "    pathlib.Path(sys.argv[sys.argv.index('-o') + 1]).write_text('summary')\n"
            "sys.exit(int(os.environ.get('FAKE_EXIT', '0')))\n", encoding="utf-8")
        self.binary.chmod(0o755)
        self.environment = patch.dict(os.environ, {"PROJECT_CODEX_BIN": str(self.binary)})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def invoke(self, *args):
        """Capture launcher messages while returning its status and output."""
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = main(list(args), self.root)
        return code, output.getvalue()

    def test_list_only_concrete_task_sheets(self):
        """List only valid task IDs without invoking the CLI."""
        code, output = self.invoke("list")
        self.assertEqual(code, 0)
        self.assertIn("T-001: Example", output)
        self.assertIn("R-001: Example", output)
        self.assertNotIn("NOT_A_TASK", output)

    def test_unknown_task_is_rejected_before_launch(self):
        """An invalid task never creates a run or starts Codex."""
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            main(["T-999"], self.root)
        self.assertEqual(error.exception.code, 2)
        self.assertFalse((self.root / "agents/reports").exists())

    def test_plan_preview_does_not_write(self):
        """A dry plan states its constraints and leaves the project untouched."""
        code, output = self.invoke("T-001", "--plan", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Modus: plan", output)
        self.assertIn("Keine Implementierung", output)
        self.assertIn("--no-daemon exec", output)
        self.assertFalse((self.root / "agents/reports").exists())

    def test_local_package_precedes_path_and_extension(self):
        """A complete project installation wins over external executables."""
        local = self.root / "agents/.runtime/codex/node_modules/.bin/codex"
        local.parent.mkdir(parents=True)
        local.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        local.chmod(0o755)
        with patch("shutil.which", return_value=str(self.binary)) as which:
            found = RUN["find_codex"](self.root, env={"PATH": "/external/bin"}, home=self.root)
        self.assertEqual(found, local)
        which.assert_not_called()

    def test_explicit_invalid_binary_does_not_silently_fallback(self):
        """A misspelled override yields an actionable error."""
        with self.assertRaisesRegex(ValueError, "PROJECT_CODEX_BIN"):
            RUN["find_codex"](self.root, env={"PROJECT_CODEX_BIN": "/missing", "PATH": ""})

    def test_extension_fallback_uses_numeric_version_order(self):
        """Select the newest extension even when lexical version order differs."""
        binaries = []
        for version in ("26.99.1", "26.1106.51428"):
            binary = self.root / f".vscode/extensions/openai.chatgpt-{version}-darwin-arm64/bin/macos-aarch64/codex"
            binary.parent.mkdir(parents=True)
            binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            binary.chmod(0o755)
            binaries.append(binary)
        found = RUN["find_codex"](self.root, env={"PATH": ""}, home=self.root)
        self.assertEqual(found, binaries[-1])

    def test_check_does_not_launch_a_task(self):
        """Diagnostics execute only --version and explicitly avoid a startup claim."""
        with patch("subprocess.call", return_value=0) as call:
            code, output = self.invoke("--check")
        self.assertEqual(code, 0)
        call.assert_called_once_with([str(self.binary), "--version"], cwd=self.root)
        self.assertIn("kein Agentenstart", output)
        self.assertFalse((self.root / "agents/reports").exists())

    def test_real_child_exit_and_stream_are_preserved(self):
        """A fake child receives intact arguments and a failing status is returned."""
        with patch.dict(os.environ, {"FAKE_EXIT": "7"}):
            code, output = self.invoke("T-001")
        self.assertEqual(code, 7)
        logs = list((self.root / "agents/reports/T-001").glob("*/run.log"))
        self.assertEqual(len(logs), 1)
        lines = logs[0].read_text(encoding="utf-8").splitlines()
        argv = json.loads(next(line for line in lines if line.startswith("[")))
        self.assertEqual(argv[:2], ["--no-daemon", "exec"])
        self.assertEqual(argv[argv.index("--cd") + 1], str(self.root))
        self.assertIn("Modus: implement", argv[-1])
        self.assertIn("stderr example", output)
        self.assertEqual(logs[0].with_name("summary.md").read_text(), "summary")

    def test_research_enables_live_web_search(self):
        """Research inherits model settings while requesting live source lookup."""
        code, output = self.invoke("R-001", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn('web_search="live"', output)
        self.assertIn("Modus: research", output)

    def test_setup_uses_local_prefix_and_cache(self):
        """Installation writes only into the project runtime tree."""
        with patch("shutil.which", return_value="/tools with spaces/npm"), \
                patch("subprocess.call", return_value=3) as call:
            code, _ = self.invoke("setup")
        self.assertEqual(code, 3)
        command = call.call_args.args[0]
        self.assertEqual(command, [
            "/tools with spaces/npm", "install", "--prefix",
            str(self.root / "agents/.runtime/codex"), "--cache",
            str(self.root / "agents/.runtime/npm-cache"), "--no-audit", "--no-fund",
            "@openai/codex",
        ])
        self.assertEqual(call.call_args.kwargs, {"cwd": self.root})


if __name__ == "__main__":
    unittest.main()
