"""Tests for install.sh, run against a fake `claude` and a local tarball."""

import io
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "install.sh"
SKILL_NAME = "gen0sec-management-api"
PLUGIN_NAME = "gen0sec"
SENTINEL = "g0s-sentinel-0123456789abcdef"
SYSTEM_PATH = "/usr/bin:/bin"

FAKE_CLAUDE = """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_LOG"
if [ "$1 $2" = "mcp get" ]; then
    [ -e "$FAKE_STATE/mcp" ] && exit 0
    exit 1
fi
if [ "$1 $2" = "mcp add" ]; then
    : > "$FAKE_STATE/mcp"
fi
exit 0
"""

# `marketplace add` does not refetch a known marketplace: `install` finds the
# plugin only after `marketplace update`.
STALE_CLAUDE = """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_LOG"
if [ "$1 $2 $3" = "plugin marketplace update" ]; then
    : > "$FAKE_STATE/fresh"
fi
if [ "$1 $2" = "plugin install" ] && [ ! -e "$FAKE_STATE/fresh" ]; then
    echo "Plugin not found in marketplace" >&2
    exit 1
fi
exit 0
"""


class InstallCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.cwd = self.tmp / "cwd"
        self.cwd.mkdir()
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.log = self.tmp / "claude.log"
        self.tmpdir = self.tmp / "tmpdir"
        self.tmpdir.mkdir()
        fake = self.bin / "claude"
        fake.write_text(FAKE_CLAUDE)
        fake.chmod(0o755)

    def run_install(self, *args, with_claude=True, extra_env=None):
        path = f"{self.bin}:{SYSTEM_PATH}" if with_claude else SYSTEM_PATH
        env = {
            "PATH": path,
            "HOME": str(self.home),
            "TMPDIR": str(self.tmpdir),
            "FAKE_LOG": str(self.log),
            "FAKE_STATE": str(self.state),
            "GEN0SEC_API_KEY": SENTINEL,
        }
        env.update(extra_env or {})
        proc = subprocess.run(
            ["sh", str(INSTALL), *args],
            check=False,
            env=env,
            cwd=self.cwd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertNotIn(SENTINEL, proc.stdout + proc.stderr)
        return proc

    def assert_temp_dir_removed(self):
        self.assertEqual(list(self.tmpdir.iterdir()), [])

    def calls(self):
        if not self.log.exists():
            return []
        return self.log.read_text().splitlines()

    def make_tarball(self, body="skill v1\n", names=(SKILL_NAME,)):
        path = self.tmp / "repo.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            data = body.encode()
            for name in names:
                info = tarfile.TarInfo(f"skills-main/skills/{name}/SKILL.md")
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        return path


class PluginInstallTest(InstallCase):
    def test_default_installs_marketplace_and_plugin(self):
        proc = self.run_install()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            self.calls(),
            [
                "plugin marketplace add gen0sec/skills --scope user",
                "plugin marketplace update gen0sec-skills",
                f"plugin install {PLUGIN_NAME}@gen0sec-skills --scope user",
            ],
        )

    def test_a_stale_marketplace_is_refreshed_before_the_install(self):
        (self.bin / "claude").write_text(STALE_CLAUDE)
        proc = self.run_install()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            [c.split()[1] for c in self.calls() if c.startswith("plugin ")],
            ["marketplace", "marketplace", "install"],
        )

    def test_default_does_not_add_the_bundled_mcp_server_twice(self):
        self.run_install()
        self.assertFalse([c for c in self.calls() if c.startswith("mcp ")])

    def test_second_run_issues_the_same_idempotent_commands(self):
        first = self.run_install()
        self.run_install()
        self.assertEqual(first.returncode, 0)
        calls = self.calls()
        self.assertEqual(calls[: len(calls) // 2], calls[len(calls) // 2 :])

    def test_next_steps_name_the_key_variable_and_mcp_sign_in(self):
        out = self.run_install().stdout
        self.assertIn("GEN0SEC_API_KEY", out)
        self.assertIn("/mcp", out)
        self.assertIn("never", out.lower())

    def test_scope_project(self):
        proc = self.run_install("--scope", "project")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            self.calls(),
            [
                "plugin marketplace add gen0sec/skills --scope project",
                "plugin marketplace update gen0sec-skills",
                f"plugin install {PLUGIN_NAME}@gen0sec-skills --scope project",
            ],
        )

    def test_scope_equals_form(self):
        self.run_install("--scope=project")
        self.assertIn("--scope project", self.calls()[0])

    def test_bad_scope_is_a_usage_error(self):
        proc = self.run_install("--scope", "local")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Usage", proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_no_mcp_still_installs_the_plugin_and_says_the_server_is_bundled(self):
        proc = self.run_install("--no-mcp")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(len(self.calls()), 3)
        self.assertIn("bundles", proc.stdout)

    def test_dry_run_prints_commands_and_runs_none(self):
        proc = self.run_install("--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.calls(), [])
        self.assertIn("claude plugin marketplace add gen0sec/skills", proc.stdout)
        self.assertIn("claude plugin marketplace update gen0sec-skills", proc.stdout)
        self.assertIn(
            f"claude plugin install {PLUGIN_NAME}@gen0sec-skills", proc.stdout
        )

    def test_help(self):
        proc = self.run_install("-h")
        self.assertEqual(proc.returncode, 0)
        for flag in ("--no-mcp", "--no-skill", "--scope", "--dry-run", "--force"):
            self.assertIn(flag, proc.stdout)

    def test_unknown_flag_exits_2_with_usage(self):
        proc = self.run_install("--bogus")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Usage", proc.stderr)
        self.assertIn("--bogus", proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_failing_claude_command_fails_the_installer(self):
        (self.bin / "claude").write_text("#!/bin/sh\nexit 7\n")
        proc = self.run_install()
        self.assertNotEqual(proc.returncode, 0)


class McpOnlyTest(InstallCase):
    def test_no_skill_adds_the_mcp_server(self):
        proc = self.run_install("--no-skill")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            self.calls(),
            [
                "mcp get gen0sec",
                (
                    "mcp add --transport http --scope user gen0sec "
                    "https://mcp.gen0sec.com/mcp"
                ),
            ],
        )

    def test_no_skill_is_idempotent(self):
        self.run_install("--no-skill")
        self.log.unlink()
        proc = self.run_install("--no-skill")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.calls(), ["mcp get gen0sec"])
        self.assertIn("already", proc.stdout)

    def test_no_skill_scope_project(self):
        self.run_install("--no-skill", "--scope", "project")
        self.assertIn("--scope project gen0sec", self.calls()[1])

    def test_no_skill_dry_run_runs_nothing(self):
        proc = self.run_install("--no-skill", "--dry-run")
        self.assertEqual(self.calls(), [])
        self.assertIn(
            "claude mcp add --transport http --scope user gen0sec", proc.stdout
        )

    def test_nothing_to_install(self):
        proc = self.run_install("--no-skill", "--no-mcp")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertIn("Nothing to install", proc.stdout)


class NoClaudeTest(InstallCase):
    def setUp(self):
        super().setUp()
        if shutil.which("claude", path=SYSTEM_PATH):
            self.skipTest("a claude binary sits in the system PATH")

    def test_no_claude_with_no_skill_is_an_error(self):
        proc = self.run_install("--no-skill", with_claude=False)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("claude", proc.stderr)
        self.assertIn("https://claude.com/product/claude-code", proc.stderr)

    def test_no_claude_copies_the_skill_from_the_tarball(self):
        tar = self.make_tarball()
        proc = self.run_install(
            with_claude=False, extra_env={"GEN0SEC_SKILLS_TARBALL": str(tar)}
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        skill = self.home / ".claude" / "skills" / SKILL_NAME / "SKILL.md"
        self.assertEqual(skill.read_text(), "skill v1\n")
        self.assertIn(
            "https://claude.com/product/claude-code", proc.stdout + proc.stderr
        )
        self.assertIn("GEN0SEC_API_KEY", proc.stdout)
        self.assert_temp_dir_removed()

    def test_no_claude_copies_every_skill_of_the_plugin(self):
        tar = self.make_tarball(names=(SKILL_NAME, "gen0sec-rules"))
        proc = self.run_install(
            with_claude=False, extra_env={"GEN0SEC_SKILLS_TARBALL": str(tar)}
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for name in (SKILL_NAME, "gen0sec-rules"):
            skill = self.home / ".claude" / "skills" / name / "SKILL.md"
            self.assertEqual(skill.read_text(), "skill v1\n", name)

    def test_one_different_skill_stops_the_copy_before_any_write(self):
        dest = self.home / ".claude" / "skills" / "gen0sec-rules"
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("my edits\n")
        tar = self.make_tarball(names=(SKILL_NAME, "gen0sec-rules"))
        proc = self.run_install(
            with_claude=False, extra_env={"GEN0SEC_SKILLS_TARBALL": str(tar)}
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--force", proc.stderr)
        self.assertFalse((self.home / ".claude" / "skills" / SKILL_NAME).exists())

    def test_copy_is_idempotent(self):
        env = {"GEN0SEC_SKILLS_TARBALL": str(self.make_tarball())}
        self.run_install(with_claude=False, extra_env=env)
        proc = self.run_install(with_claude=False, extra_env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("up to date", proc.stdout)

    def test_copy_refuses_to_overwrite_a_different_copy(self):
        dest = self.home / ".claude" / "skills" / SKILL_NAME
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("my edits\n")
        env = {"GEN0SEC_SKILLS_TARBALL": str(self.make_tarball())}
        proc = self.run_install(with_claude=False, extra_env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--force", proc.stderr)
        self.assertEqual((dest / "SKILL.md").read_text(), "my edits\n")
        self.assert_temp_dir_removed()

    def test_force_overwrites(self):
        dest = self.home / ".claude" / "skills" / SKILL_NAME
        dest.mkdir(parents=True)
        (dest / "SKILL.md").write_text("my edits\n")
        env = {"GEN0SEC_SKILLS_TARBALL": str(self.make_tarball())}
        proc = self.run_install("--force", with_claude=False, extra_env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((dest / "SKILL.md").read_text(), "skill v1\n")

    def test_copy_project_scope(self):
        env = {"GEN0SEC_SKILLS_TARBALL": str(self.make_tarball())}
        proc = self.run_install("--scope", "project", with_claude=False, extra_env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(
            (self.cwd / ".claude" / "skills" / SKILL_NAME / "SKILL.md").is_file()
        )
        self.assertFalse((self.home / ".claude").exists())

    def test_copy_dry_run_writes_nothing(self):
        env = {"GEN0SEC_SKILLS_TARBALL": str(self.make_tarball())}
        proc = self.run_install("--dry-run", with_claude=False, extra_env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse((self.home / ".claude").exists())

    def test_tarball_without_the_skill_fails(self):
        path = self.tmp / "bad.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            info = tarfile.TarInfo("skills-main/README.md")
            info.size = 0
            tar.addfile(info, io.BytesIO(b""))
        proc = self.run_install(
            with_claude=False, extra_env={"GEN0SEC_SKILLS_TARBALL": str(path)}
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((self.home / ".claude").exists())
        self.assert_temp_dir_removed()


class PluginManifestTest(unittest.TestCase):
    def test_the_plugin_bundles_the_mcp_server(self):
        import json

        data = json.loads((ROOT / ".mcp.json").read_text())
        server = data["mcpServers"]["gen0sec"]
        self.assertEqual(server["type"], "http")
        self.assertEqual(server["url"], "https://mcp.gen0sec.com/mcp")
        self.assertNotIn("headers", server)
        self.assertNotIn("env", server)


if __name__ == "__main__":
    os.environ.setdefault("LC_ALL", "C")
    unittest.main()
