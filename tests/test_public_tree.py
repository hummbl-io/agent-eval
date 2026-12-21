"""Use disposable indexes and synthetic data only."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts" / "check_public_tree.py"
MARKER = b"-----BEGIN " + b"DEMO PRIVATE KEY-----"


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        # Never inherit another checkout's index, hooks, filters or worktree.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CEILING_DIRECTORIES=str(self.root.parent),
        )
        self.git("init", "--quiet", "--template=")
        self.stage(".gitignore", (ROOT / ".gitignore").read_bytes())

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, env=self.env, capture_output=True, check=True
        ).stdout

    def stage(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        self.git("add", "-f", "--", name)
        return path

    def check(self, status, cwd=None):
        result = subprocess.run(
            [sys.executable, "-I", "-S", str(CHECK)],
            cwd=cwd or self.repo,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, status, output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn(MARKER.decode(), output)
        self.assertNotIn("private-name", output)
        return output

    def test_staged_example_with_local_edits(self):
        example = self.stage("examples/synthetic.json", b'{"score": 1}')
        example.write_bytes(MARKER)
        (self.repo / "untracked.md").write_bytes(MARKER)
        self.check(0)

    def test_staged_data_checked_from_subdirectory(self):
        path = self.stage("private-name.md", MARKER)
        path.write_text("clean", encoding="utf-8")
        other = self.repo / "subdir"
        other.mkdir()
        self.assertIn("possible credentials in 1 file", self.check(1, other))

    def test_ignored_paths_are_checked_even_if_force_added(self):
        names = (
            ".agent-eval/private-name",
            "runs/private-name.txt",
            "nested/traces/private-name",
            "transcripts/private-name",
            "private-name.jsonl",
            "private-name.ndjson",
            "private-name.log",
            "private-name.har",
            "private-name.trace.json",
            ".env",
            ".env.local",
            "credentials.json",
            "private-name.pem",
            "private-name.key",
            "private-name.p12",
            "private-name.pfx",
        )
        for name in names:
            self.git("check-ignore", "-q", "--", name)
            self.stage(name, b"synthetic")
        self.assertIn(f"{len(names)} local-only path", self.check(1))

    def test_ignored_directory_components(self):
        names = (
            ".env.local/private-name.txt",
            "nested/.env/private-name.txt",
            "credentials.json/private-name.txt",
            "nested/config.pem/private-name.txt",
            "nested/session.log/private-name.txt",
        )
        for name in names:
            self.git("check-ignore", "-q", "--", name)
            self.stage(name, b"synthetic")
        self.assertIn(f"{len(names)} local-only path", self.check(1))

    def make_sparse_index(self, content):
        self.stage("visible/note", b"example")
        self.stage("hidden/private-name", content)
        self.git("write-tree")
        self.git("sparse-checkout", "set", "--cone", "--sparse-index", "visible")
        self.assertIn(b"hidden/", self.git("ls-files", "--sparse").splitlines())

    def test_clean_sparse_index(self):
        self.make_sparse_index(b"example")
        self.check(0)

    def test_sparse_index_checks_hidden_contents(self):
        self.make_sparse_index(MARKER)
        self.assertIn("possible credentials in 1 file", self.check(1))

    def test_binary_data_unusual_names_and_multiple_categories(self):
        self.stage("private-name other.JSONL", b"\x00" + MARKER)
        self.stage("private-name - data", MARKER + b"\n" + MARKER)
        output = self.check(1)
        self.assertIn("1 local-only path", output)
        self.assertIn("possible credentials in 2 file", output)

    @unittest.skipIf(
        os.name == "nt", "Windows excludes control characters in filenames"
    )
    def test_newline_and_tab_in_path(self):
        self.stage("private-name\nother\tfile.jsonl", MARKER)
        output = self.check(1)
        self.assertIn("1 local-only path", output)
        self.assertIn("possible credentials in 1 file", output)

    def test_symlink_entry_is_not_followed(self):
        self.stage("target", b"private-name")
        oid = self.git("rev-parse", ":target").decode().strip()
        self.git(
            "update-index", "--add", "--cacheinfo", f"120000,{oid},private-name-link"
        )
        self.assertIn("symlinks", self.check(2))

    def test_unavailable_staged_object(self):
        length = len(self.git("rev-parse", ":.gitignore").strip())
        oid = "1" * length
        self.git("update-index", "--add", "--cacheinfo", f"100644,{oid},private-name")
        output = self.check(2)
        self.assertIn("Cannot inspect", output)
        self.assertNotIn(oid, output)

    def test_unresolved_entry(self):
        oid = self.git("rev-parse", ":.gitignore").strip()
        subprocess.run(
            ["git", "update-index", "--index-info"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            check=True,
            input=b"100644 " + oid + b" 2\tprivate-name\n",
        )
        self.assertIn("unresolved", self.check(2))

    def test_not_a_repository(self):
        self.assertIn("Cannot inspect", self.check(2, self.root))

    def test_empty_index(self):
        self.git("read-tree", "--empty")
        self.assertIn("Cannot inspect", self.check(2))
