"""Exercise the inventory and public CLI with isolated skill directories."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/skill-router/scripts"
sys.path.insert(0, str(SCRIPTS))
import router


def entry(name, status="auto", **properties):
    return dict(name=name, key=name, path=str(ROOT / name / "SKILL.md"), status=status, **properties)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.rules = router.project_rules(ROOT / "templates/PROJECT.md")

    def codes(self, entries):
        return {f["code"] for f in router.diagnose(entries, self.rules)}

    def test_manual_policy_conflict(self):
        self.assertIn("manual-auto-conflict", self.codes([entry("item", manual=True)]))

    def test_manual_trigger(self):
        self.rules["按需"].add("item")
        self.rules["triggers"]["item"] = ["monthly summary"]
        items = [entry("item", "manual")]
        self.assertIn("manual-trigger", self.codes(items))
        self.assertFalse(router.recommend(items, "monthly summary", self.rules))
        self.assertEqual(router.recommend(items, "$item", self.rules), items)

    def test_missing_reference(self):
        self.rules["核心"].add("renamed")
        self.assertIn("unknown-reference", self.codes([]))

    def test_disabled_reference(self):
        self.rules["核心"].add("item")
        self.assertIn("unavailable-reference", self.codes([entry("item", "disabled")]))

    def test_unavailable_copy_with_working_entry(self):
        self.rules["核心"].add("item")
        self.assertNotIn("unavailable-reference", self.codes([entry("item"), entry("item", "cache")]))

    def test_duplicate_path(self):
        self.assertIn("duplicate-path", self.codes([entry("one"), entry("one")]))

    def test_qualified_names(self):
        a, b = entry("item"), entry("item")
        a["key"], b["key"] = "a:item", "b:item"
        b["path"] += ".other"
        self.assertIn("duplicate-name", self.codes([a, b]))
        self.assertFalse(router.recommend([a, b], "$item", self.rules))
        self.assertEqual(router.recommend([a, b], "$b:item", self.rules), [b])

    def test_overlap(self):
        desc = "Review hardware simulation and identify timing problems"
        items = [entry("one", description=desc), entry("two", description=desc + ".")]
        self.assertIn("similar-descriptions", self.codes(items))

    def test_unrelated(self):
        items = [entry("one", description="Review HDL and simulation code"),
                 entry("two", description="Add captions to lecture videos")]
        self.assertNotIn("similar-descriptions", self.codes(items))

    def test_different_inventory(self):
        item = entry("one", "not-visible", live="enabled", session="absent")
        self.assertIn("session-difference", self.codes([item]))

    def test_live_conflict(self):
        item = entry("one", "conflict", conflict=["live-enabled"])
        self.assertIn("status-conflict", self.codes([item]))
        self.assertFalse(router.recommend([item], "$one", self.rules))

    def test_explicit_project_exclusion(self):
        self.rules["项目禁用"].add("pdf")
        result = router.route([entry("pdf")], "$pdf", self.rules)
        self.assertEqual(result["excluded"]["pdf"], "project-disabled")
        self.assertEqual(result["recommendations"], [])

    def test_literal_punctuation(self):
        self.rules["核心"].add("custom")
        self.rules["triggers"]["custom"] = ["build C++"]
        rows = [entry("custom")]
        self.assertEqual(router.recommend(rows, "Build C++", self.rules), rows)
        self.assertFalse(router.recommend(rows, "build CCC", self.rules))
        self.assertFalse(router.recommend(rows, "don't build C++", self.rules))

    def test_custom_priority(self):
        self.rules["核心"].add("a")
        self.rules["按需"].add("b")
        self.rules["triggers"] = {"a": ["整理音轨"], "b": ["整理音轨"]}
        self.assertEqual(router.recommend([entry("b"), entry("a")], "整理音轨", self.rules), [entry("a")])

    def test_holdout(self):
        # Independent examples exercise the combined decision, including action order.
        rows = [entry(name) for name in ("pdf", "Presentations", "paper-review",
                                          "course-lab-report", "readable-verilog-review",
                                          "readable-verilog-edit")]
        for task, expected in [
            ("核对 PDF 的目录和页码，等我点头再制作幻灯片", ["pdf"]),
            ("这份实验报告先暂停", []),
            ("Make a PowerPoint only if I approve", []),
            ("Please wait for my go-ahead before drafting a lab report.", []),
            ("收到我许可前，请勿写实验报告", []),
            ("Review the PDF, then make slides only if I approve", ["pdf"]),
            ("不要用 pdf，核对 PDF 页码", []),
            ("Review the RTL without editing it", ["readable-verilog-review"]),
            ("Review the RTL first. Don’t fix anything.", ["readable-verilog-review"]),
            ("先查看实验报告，等我同意再帮我改写", ["paper-review"]),
            ("帮忙看一下实验报告，先别改", ["paper-review"]),
            ("不要用 paper-review，帮我检查论文", []),
            ("只列出实验报告还缺什么", ["paper-review"]),
        ]:
            with self.subTest(task=task):
                self.assertEqual([r["name"] for r in router.recommend(rows, task, self.rules)], expected)


class CommandTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.skills = self.root / "skills"
        self.skills.mkdir()
        self.project = self.root / "PROJECT.md"
        self.project.write_text("## Skills Configuration\n| Core | custom | Mix sound | 整理音轨 |\n",
                                encoding="utf-8")
        directory = self.skills / "custom"
        directory.mkdir()
        self.manifest = directory / "SKILL.md"
        self.manifest.write_text("---\nname: custom\ndescription: Mix sound\n---\n", encoding="utf-8")

    def run_cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SCRIPTS / "router.py"), *args,
             "--root", str(self.skills), "--json"],
            cwd=self.root, capture_output=True, encoding="utf-8",
            env=dict(os.environ, CODEX_HOME=str(self.root / "profile")), timeout=15)
        self.assertEqual(result.returncode, code, result.stderr or result.stdout)
        return result

    def test_legacy_output_and_explanation(self):
        args = ("recommend", "--task", "请整理音轨")
        plain = json.loads(self.run_cli(*args).stdout)
        explained = json.loads(self.run_cli(*args, "--explain").stdout)
        self.assertEqual(plain, explained["recommendations"])
        self.assertEqual(explained["reasons"][0]["phrase"], "整理音轨")
        self.assertEqual(plain[0]["name"], "custom")

    def test_missing_path(self):
        bad = str(self.root / "missing.md")
        result = self.run_cli("recommend", "--project", bad, "--task", "$custom", code=2)
        self.assertFalse(result.stdout)
        self.assertIn("missing.md", result.stderr)

    def test_missing_manifest(self):
        (self.skills / "incomplete").mkdir()
        findings = json.loads(self.run_cli("doctor").stdout)["findings"]
        self.assertIn("missing-manifest", {item["code"] for item in findings})

    def test_invalid_yaml(self):
        self.manifest.write_text("---\nnot: [valid\n---", encoding="utf-8")
        findings = json.loads(self.run_cli("doctor", code=1).stdout)["findings"]
        self.assertIn("invalid-manifest", {item["code"] for item in findings})

    def test_invalid_record(self):
        self.project.write_text("## Skills 配置\n| 未知 | custom | example |\n", encoding="utf-8")
        findings = json.loads(self.run_cli("doctor", code=1).stdout)["findings"]
        self.assertIn("project-config", {item["code"] for item in findings})
