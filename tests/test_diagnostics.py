"""End-to-end and classification regressions for doctor."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/skill-router/scripts"
sys.path.insert(0, str(SCRIPTS))
import diagnostics


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = self.root / "first"
        self.b = self.root / "second"
        for folder in (self.a, self.b):
            folder.mkdir()
            (folder / "SKILL.md").write_text("---\nname: sample\ndescription: Example\n---\n",
                                             encoding="utf8")
        self.rules = {"核心": set(), "按需": set(), "项目禁用": set()}

    def row(self, folder, status="auto", source="personal", key="sample"):
        return dict(name="sample", key=key, status=status, source=source, description="Example",
                    path=str(folder / "SKILL.md"))

    def duplicate(self, left, right):
        findings = diagnostics.diagnose([left, right], self.rules)
        self.assertEqual(len(findings), 1, findings)
        item = findings[0]
        return item["code"], item["severity"]

    def test_same_target_single_info(self):
        item = self.row(self.a)
        self.assertEqual(self.duplicate(item, item), ("duplicate-path", "info"))

    def test_disagreeing_aliases_stay_visible(self):
        self.assertEqual(self.duplicate(self.row(self.a), self.row(self.a, "disabled")),
                         ("duplicate-name", "warning"))

    def test_identical_disabled_copies_and_policy_drift(self):
        rows = [self.row(d, "disabled") for d in (self.a, self.b)]
        self.assertEqual(self.duplicate(*rows), ("disabled-copy", "info"))
        for folder in (self.a, self.b):
            with (folder / "SKILL.md").open("a", encoding="utf8") as stream:
                stream.write("<!-- alma-managed-skill: managed -->")
        self.assertEqual(self.duplicate(*rows), ("managed-copy", "info"))
        (self.a / "agents").mkdir()
        (self.a / "agents/openai.yaml").write_text("policy: {}", encoding="utf8")
        self.assertEqual(self.duplicate(*rows), ("duplicate-name", "warning"))

    def test_cache_needs_matching_identity(self):
        active = self.row(self.a, "auto", "plugin-cache", "plug:sample")
        cached = self.row(self.b, "cache", "plugin-cache", "plug:sample")
        self.assertEqual(self.duplicate(active, cached), ("plugin-cache", "info"))
        self.assertEqual(self.duplicate(active, dict(cached, status="manual")),
                         ("duplicate-name", "warning"))
        self.assertEqual(self.duplicate(active, dict(cached, key="other:sample")),
                         ("duplicate-name", "warning"))

    def test_multiple_active_versions(self):
        (self.a / "SKILL.md").write_text("different", encoding="utf8")
        self.assertEqual(self.duplicate(self.row(self.a), self.row(self.b)),
                         ("duplicate-name", "warning"))

    def run_doctor(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "router.py"),
             "doctor", "--root", str(self.root), "--json", *args],
            env=dict(os.environ, CODEX_HOME=str(self.root / ".profile")), cwd=self.root,
            text=True, encoding="utf8", capture_output=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)["findings"]

    def test_shared_reference_and_breakage(self):
        (self.b / "SKILL.md").unlink()
        refs = self.b / "references"
        refs.mkdir()
        source = refs / "证据.md"
        source.write_text("# Evidence", encoding="utf8")
        with (self.a / "SKILL.md").open("a", encoding="utf8") as stream:
            stream.write("[Read](../second/references/证据.md#evidence)\n")
            stream.write("\x60../second/references/证据.md\x60\n")
            stream.write("~~~md\n[Example](references/dummy.md)\n~~~\n")
            stream.write("[Web](https://example.org/not-local.md)\n")
        self.assertEqual(self.run_doctor(), [])
        info = self.run_doctor("--verbose")
        self.assertCountEqual([i["code"] for i in info], ["reference-directory", "dependency"])
        self.assertTrue(all(i["severity"] == "info" for i in info))
        source.unlink()
        errors = self.run_doctor(code=1)
        self.assertEqual([i["code"] for i in errors if i["severity"] == "error"],
                         ["missing-dependency"])

    def test_titled_link_and_disabled_consumer(self):
        (self.b / "SKILL.md").unlink()
        refs = self.b / "references"
        refs.mkdir()
        (refs / "实验 01.md").write_text("evidence", encoding="utf8")
        with (self.a / "SKILL.md").open("a", encoding="utf8") as stream:
            stream.write('[Guide](<../second/references/实验 01.md> "Read this")')
        self.assertEqual(self.run_doctor(), [])
        (self.root / "PROJECT.md").write_text("## Skills Configuration\n- Disabled: sample\n",
                                               encoding="utf8")
        self.assertEqual(self.run_doctor(), [])
        self.assertEqual(self.run_doctor("--verbose")[0]["code"], "reference-directory")

    def test_unused_references_do_not_hide_incomplete_skills(self):
        (self.b / "SKILL.md").unlink()
        (self.b / "references").mkdir()
        self.assertEqual(self.run_doctor()[0]["code"], "missing-manifest")

    def test_relative_path_through_directory_alias(self):
        original = self.a / "sample"
        original.mkdir()
        manifest = original / "SKILL.md"
        manifest.write_text("\x60../shared/references/notes.md\x60", encoding="utf8")
        alias = self.b / "sample"
        alias.mkdir()
        (alias / "SKILL.md").write_bytes(manifest.read_bytes())
        target = self.b / "shared/references/notes.md"
        target.parent.mkdir(parents=True)
        target.write_text("notes", encoding="utf8")
        # Simulate a junction without requiring link creation privileges on Windows.
        resolve = Path.resolve

        def resolved(path, *args, **kwargs):
            if path == alias / "SKILL.md":
                return manifest
            return resolve(path, *args, **kwargs)

        with patch.object(Path, "resolve", resolved):
            findings = diagnostics.diagnose([self.row(alias)], self.rules)
        self.assertIn("link-dependent", {f["code"] for f in findings})
        self.assertFalse(any(item["severity"] == "error" for item in findings))
