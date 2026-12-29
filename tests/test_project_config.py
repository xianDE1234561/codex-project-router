"""Project parsing fixtures use only temporary records and the shipped examples."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/skill-router/scripts"))
from project_config import project_rules


TITLE = "## Skills 配置\n"
HEADER = "| 类别 | 技能 | 使用条件 | 触发短语 |\n| --- | --- | --- | --- |\n"


class ProjectConfigTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "PROJECT.md"

    def read(self, text):
        self.path.write_text(text, encoding="utf-8-sig")
        return project_rules(self.path)

    def test_legacy_and_custom_settings(self):
        cases = [
            ("| 核心 | pdf | 核对页码 |", {"核心": {"pdf"}, "条件": {"pdf": "核对页码"}}),
            ("| 按需 | `pdf`、`documents` | 整理讲义 |",
             {"按需": {"pdf", "documents"}, "条件": {"pdf": "整理讲义", "documents": "整理讲义"}}),
            ("| 按需 | pdf、documents | 前者核页，后者排版 |",
             {"按需": {"pdf", "documents"}, "条件": {"pdf": "核页", "documents": "排版"}}),
            ("| 按需 | pdf、documents | 分别用于核页、排版。 |",
             {"按需": {"pdf", "documents"}, "条件": {"pdf": "核页", "documents": "排版。"}}),
            ("| 核心 | pdf、documents | 核页及排版时分别使用 |",
             {"核心": {"pdf", "documents"}, "条件": {"pdf": "核页", "documents": "排版"}}),
            ("| 按需 | alpha、beta | 检查、整理、归档 |",
             {"按需": {"alpha", "beta"}, "条件": {"alpha": "检查、整理、归档", "beta": "检查、整理、归档"}}),
            ("| 项目禁用 | pages:write-page | 本地交付 |", {"项目禁用": {"pages:write-page"}}),
            ("| 特殊要求 | 教师课件 | 按课件核对 |", {}),
            ("| 核心 | 无 | |\n| 项目禁用 | 沿用全局 | |", {}),
            ("- 核心项：pdf、documents\n* 按需: Presentations", {
                "核心": {"pdf", "documents"}, "按需": {"Presentations"}}),
            ("- 项目禁用项：无额外禁用项，沿用全局停用设置。", {}),
            ("### On demand\n- pages:write-page\n### Disabled\n- pdf",
             {"按需": {"pages:write-page"}, "项目禁用": {"pdf"}}),
            ("- Core: alpha\n- On demand: beta\n- Disabled: gamma\n- Special requirements: local",
             {"核心": {"alpha"}, "按需": {"beta"}, "项目禁用": {"gamma"}}),
            (HEADER + "| 核心 | pdf | 复核 | 核对页码，检查页码, Cross-check |",
             {"核心": {"pdf"}, "条件": {"pdf": "复核"},
              "triggers": {"pdf": ["核对页码", "检查页码", "Cross-check"]}}),
            (HEADER + "| 按需 | alpha、beta | | A+B, [test] |",
             {"按需": {"alpha", "beta"}, "triggers": {"alpha": ["A+B", "[test]"],
                                                     "beta": ["A+B", "[test]"]}}),
            ("| Core | `tools:Editor` | Edit | |", {"核心": {"tools:Editor"},
                                                  "条件": {"tools:Editor": "Edit"}}),
            ("- 核心：pdf\n## 工作记录\n- 项目禁用：pdf", {"核心": {"pdf"}}),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                result = self.read(TITLE + body)
                self.assertEqual(result, {"核心": set(), "按需": set(), "项目禁用": set(), "条件": {},
                                          "path": str(self.path), "issues": [], "invalid": False,
                                          "triggers": {}, **expected})

    def test_shipped_records(self):
        for suffix, phrases in [(".md", ["核对讲义页码", "检查讲义页码"]),
                                (".en.md", ["check handout pages", "verify handout pages"])]:
            with self.subTest(suffix=suffix):
                template = project_rules(ROOT / "templates" / ("PROJECT" + suffix))
                self.assertFalse(template["invalid"], template["issues"])
                self.assertFalse(template["核心"] or template["按需"] or template["项目禁用"])
                example = project_rules(ROOT / "examples" / ("PROJECT" + suffix))
                self.assertFalse(example["invalid"], example["issues"])
                self.assertEqual(example["triggers"], {"pdf": phrases})
                self.assertEqual(example["项目禁用"], {"pages:write-page"})

    def test_project_boundaries(self):
        child = self.root / "nested"
        child.mkdir()
        record = child / "PROJECT.md"
        self.read(TITLE + "- 核心：alpha")
        with patch("pathlib.Path.cwd", return_value=child):
            with self.subTest("inherit nearest parent"):
                self.assertEqual(project_rules()["核心"], {"alpha"})
            record.write_text(TITLE + "- 按需：beta", encoding="utf-8")
            with self.subTest("child overrides parent"):
                rules = project_rules()
                self.assertEqual(rules["按需"], {"beta"})
                self.assertFalse(rules["核心"])
            with self.subTest("explicit path overrides discovery"):
                self.assertEqual(project_rules(self.path)["核心"], {"alpha"})
            with self.subTest("empty child does not inherit"):
                record.write_text(TITLE + "- 核心：无", encoding="utf-8")
                self.assertFalse(project_rules()["核心"])
            with self.subTest("unconfigured child keeps its boundary"):
                record.write_text("# Project", encoding="utf-8")
                rules = project_rules()
                self.assertEqual(rules["path"], str(record))
                self.assertTrue(rules["issues"])
                self.assertFalse(rules["invalid"] or rules["核心"])
        with self.subTest("no project"), patch("pathlib.Path.stat", side_effect=FileNotFoundError):
            rules = project_rules()
            self.assertIsNone(rules["path"])
            self.assertFalse(rules["invalid"] or rules["issues"])

    def test_invalid_settings(self):
        cases = [
            "# Project",
            "```md\n" + TITLE + "- 核心：alpha\n```",
            TITLE + "- 核心：alpha\n" + TITLE + "- 按需：beta",
            TITLE + "| 未知 | alpha | |",
            TITLE + "- Invalid: alpha",
            TITLE + "| 核心 | bad/name | |",
            TITLE + "| 核心 | `alpha | |",
            TITLE + HEADER + "| 核心 | alpha | 说明 |",
            TITLE + "| 类别 | 技能 | 使用条件 | 未知 |",
            TITLE + "| 类别 | 技能 | 使用条件 |\n| 按需 | alpha | 核对 |",
            TITLE + HEADER + "| 按需 | alpha | 说明 | 复核，，检查 |",
            TITLE + HEADER + "| 核心 | | | 复核 |",
            TITLE + HEADER + "| 项目禁用 | alpha | | 复核 |",
            TITLE + "- 核心：alpha\n- 项目禁用：alpha",
            TITLE + "- 核心：alpha\n- 按需：alpha",
            TITLE + "- 按需：alpha\n- 项目禁用：tools:alpha",
        ]
        for record in cases:
            with self.subTest(record=record):
                self.assert_invalid(self.read(record))

    def test_invalid_paths(self):
        with self.subTest("nonexistent"):
            self.assert_invalid(project_rules(self.path))
        with self.subTest("directory"):
            self.assert_invalid(project_rules(self.root))
        with self.subTest("empty path"):
            self.assert_invalid(project_rules(""))
        with self.subTest("invalid UTF-8"):
            self.path.write_bytes(b"\xff")
            self.assert_invalid(project_rules(self.path))

    def assert_invalid(self, result):
        self.assertTrue(result["invalid"])
        self.assertTrue(result["issues"])
        self.assertTrue(all(isinstance(issue, str) for issue in result["issues"]))


if __name__ == "__main__":
    unittest.main()
