"""Offline examples. No dependency on the user's Codex installation or projects."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/skill-router/scripts"))
import router

AUTO = """
Presentations Spreadsheets bilingual-video-study-kit course-lab-report
document-format-skills documents edit-game-highlights fpga-development
idea-evaluator modelsim-headless nature-academic-search nature-downloader
nature-paper-card nature-paper-xray nature-paper2ppt nature-polishing
nature-reader nature-reviewer paper-review pdf ppt-master
readable-verilog-debug readable-verilog-edit readable-verilog-review
readable-verilog-verify readable-verilog-generator skill-creator skill-installer
skill-router undergraduate-prose-polish vlsit-wavedrom-waveform
pages:maintain-space pages:manage-schedules pages:organize-space
pages:page-comments pages:write-page
""".split()
DISABLED = """
sites:sites sites:sites-remix work-pets:create-pet work-pets:pets
work-pets:update-pet spreadsheets:excel-live-control template-creator:template-creator
""".split()
PROJECTS = {
    "default": "| 核心 | skill-router | 盘点技能 |",
    "video": "| 核心 | edit-game-highlights | 剪辑高光、卡点和导出成片 |",
    "language": "| 按需 | bilingual-video-study-kit | 制作视频中英精读材料 |",
    "research": "| 按需 | nature-academic-search、idea-evaluator | 前者检索论文，后者评估创新性 |",
    "hardware": "| 核心 | fpga-development | 板级验证、时序分析和引脚约束 |",
}


def entry(key, status):
    name = key.split(":")[-1]
    key = {"Spreadsheets": "spreadsheets:Spreadsheets",
           "Presentations": "presentations:Presentations"}.get(key, key)
    return dict(key=key, name=name, status=status)


ENTRIES = ([entry(key, "auto") for key in AUTO]
           + [entry(key, "disabled") for key in DISABLED]
           + [entry("ruisibai-writing", "manual")])


class RouterTests(unittest.TestCase):
    def test_examples(self):
        cases = json.loads(Path(__file__).with_name("cases.json").read_text("utf-8"))
        cases.extend(json.loads(Path(__file__).with_name("intent_cases.json").read_text("utf-8")))
        rules = {}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "PROJECT.md"
            for project, row in PROJECTS.items():
                path.write_text("## Skills 配置\n" + row + "\n", encoding="utf-8")
                rules[project] = router.project_rules(path)
        for project, task, expected in cases:
            with self.subTest(project=project, task=task):
                result = router.recommend(ENTRIES, task, rules[project])
                self.assertEqual([e["name"] for e in result], expected)

    def test_project_exclusion(self):
        rules = router.project_rules(ROOT / "examples/PROJECT.md")
        self.assertIn("pages:write-page", rules["项目禁用"])
        for task in ["$pages:write-page", "在 Pages 创建页面"]:
            self.assertFalse(router.recommend(ENTRIES, task, rules))

    def test_status_filters(self):
        rules = router.project_rules(ROOT / "templates/PROJECT.md")
        for status in ["cache", "disabled", "conflict", "unverified", "not-visible"]:
            with self.subTest(status=status):
                self.assertFalse(router.recommend([entry("pdf", status)], "$pdf", rules))


if __name__ == "__main__":
    unittest.main()
