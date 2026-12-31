import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]


@unittest.skipIf(os.name == "nt", "exercises the Unix compatibility scripts")
class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        for name in ("install.py", "install.sh", "uninstall.sh"):
            shutil.copy2(PROJECT / name, self.repo / name)
        for name in ("codex", "opencode", "kimi", "claude", "scripts", "src"):
            shutil.copytree(PROJECT / name, self.repo / name)

        self.profile = root / "Codex & Work"
        self.home = root / "home"
        # Fake package installation, launchd and CLI for an isolated macOS installation.
        venv_bin = self.repo / ".venv/bin"
        venv_bin.mkdir(parents=True)
        mocks = root / "bin"
        mocks.mkdir()
        for path in (venv_bin / "pip", venv_bin / "supermemory", mocks / "launchctl"):
            path.write_text("#!/bin/sh\nexit 0\n")
            path.chmod(0o755)
        (venv_bin / "python").symlink_to(sys.executable)
        (mocks / "python3").symlink_to(sys.executable)
        self.env = {
            "PATH": os.pathsep.join((str(mocks), os.defpath)),
            "HOME": str(self.home),
            "CODEX_HOME": str(self.profile),
        }

    def run_script(self, name, *args):
        return subprocess.run(
            ["/bin/bash", str(self.repo / name), *args], env=self.env,
            capture_output=True, text=True, timeout=10,
        )

    @unittest.skipUnless(sys.platform == "darwin", "uses launchd")
    def test_mixed_selector_forms_and_custom_launchd_profile(self):
        installed = self.run_script("install.sh", "--harness", "codex", "--harness=kimi")
        self.assertEqual(installed.returncode, 0, installed.stderr)
        codex_skill = self.profile / "skills/super-memory/SKILL.md"
        kimi_skill = self.home / ".kimi-code/skills/super-memory/SKILL.md"
        self.assertTrue(codex_skill.is_file())
        self.assertTrue(kimi_skill.is_file())
        plist = self.home / "Library/LaunchAgents/com.supermemory.digest.plist"
        config = plistlib.loads(plist.read_bytes())
        self.assertEqual(config["EnvironmentVariables"]["CODEX_HOME"], str(self.profile))

        removed = self.run_script("uninstall.sh", "--harness=codex", "--harness", "kimi")
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertFalse(codex_skill.exists())
        self.assertFalse(kimi_skill.exists())
        self.assertTrue(plist.exists())

    def test_team_contribution_workflow_installed_for_every_harness(self):
        result = self.run_script("install.sh", "--no-launchd", "--harness=codex", "--harness=claude",
                                 "--harness=kimi", "--harness=opencode")
        self.assertEqual(result.returncode, 0, result.stderr)
        for profile in (self.profile, self.home / ".config/opencode", self.home / ".kimi-code",
                        self.home / ".claude"):
            with self.subTest(profile=profile):
                skill = (profile / "skills/super-memory/SKILL.md").read_text()
                self.assertIn("worktree add -b", skill)
                self.assertIn("等用户确认", skill)
                self.assertNotIn("@SUPERMEMORY_CLI@", skill)
                instructions = profile / ("CLAUDE.md" if profile.name == ".claude" else "AGENTS.md")
                self.assertIn("grant no permissions", instructions.read_text())

    def test_missing_or_unknown_selector_fails_before_install_or_removal(self):
        for script in ("install.sh", "uninstall.sh"):
            for args in (("--harness",), ("--harness", "--purge"), ("--harness=all", "--harness", "unknown")):
                with self.subTest(script=script, args=args):
                    result = self.run_script(script, *args)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertFalse(self.profile.exists())


class SkillTextTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(PROJECT))
        self.addCleanup(lambda: sys.path.remove(str(PROJECT)))
        import install
        self.install = install

    def test_runtime_keeps_scheduler_self_check_with_repo_path(self):
        text = self.install.skill_text("codex", True)
        self.assertIn("super-memory:runtime-check", text)
        self.assertNotIn("@SUPERMEMORY_REPO@", text)
        self.assertIn(f"bash {self.install.REPO}/install.sh --resume", text)

    def test_non_runtime_strips_scheduler_self_check(self):
        text = self.install.skill_text("codex", False)
        self.assertNotIn("super-memory:runtime-check", text)
        self.assertNotIn("runtime-loop", text)
        self.assertNotIn("install.sh --resume", text)
        self.assertNotIn("@SUPERMEMORY_REPO@", text)

    def test_other_harnesses_have_no_self_check(self):
        for worker in ("kimi", "opencode", "claude"):
            with self.subTest(worker=worker):
                self.assertNotIn("super-memory:runtime-check", self.install.skill_text(worker, True))
