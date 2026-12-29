"""Read the nearest project record without merging settings from other projects."""
from pathlib import Path
import re


LABELS = {
    "核心": "核心", "core": "核心",
    "按需": "按需", "on demand": "按需",
    "项目禁用": "项目禁用", "disabled": "项目禁用",
    "特殊要求": "特殊要求", "special requirements": "特殊要求",
}
HEADERS = (
    {"类别", "category"},
    {"技能", "skill", "skills"},
    {"使用条件", "condition", "conditions", "usage condition", "usage conditions",
     "when to use", "when to use it"},
    {"触发短语", "triggers"},
)
NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]*(?::[a-zA-Z][a-zA-Z0-9_-]*)?")
TITLE = re.compile(r"Skills\s*(?:配置|Configuration)", re.I)
EMPTY = {"", "无", "none", "—", "-", "沿用全局", "沿用全局停用设置", "inherit global"}


def _label(text):
    return LABELS.get(text.strip().removesuffix("项").casefold())


def _sections(text):
    """Keep line numbers for diagnostics and ignore fenced Markdown examples."""
    sections = []
    level = 0
    fence = ""
    comment = False
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        marker = re.match(r"^(`{3,}|~{3,})", line)
        if fence:
            if line.startswith(fence) and not line.lstrip(fence[0]):
                fence = ""
            continue
        if comment or line.startswith("<!--"):
            comment = "-->" not in line
            continue
        if marker:
            fence = marker[1]
            continue
        heading = re.fullmatch(r"(#{1,6})\s+(.+?)(?:\s+#+)?", line)
        if heading:
            if len(heading[1]) <= level:
                level = 0
            if TITLE.fullmatch(heading[2]):
                level = len(heading[1])
                sections.append([])
                continue
        if level and line:
            sections[-1].append((number, line))
    return sections


def _conditions(names, condition):
    """Split only explicitly ordered descriptions with a matching number of parts."""
    if len(names) == 2 and condition.startswith("前者"):
        parts = re.split(r"[，,；;]\s*后者", condition[2:])
        if len(parts) == 2 and all(part.strip() for part in parts):
            return [part.strip() for part in parts]
    ordered = re.fullmatch(r"分别用于(.+)|(.+?)时分别使用[。.]?", condition)
    if ordered and len(names) > 1:
        text = ordered[1] or ordered[2]
        for delimiter in ("、", r"、|[，,]?以及|及|和|或"):
            parts = [part.strip() for part in re.split(delimiter, text)]
            if len(parts) == len(names) and all(parts):
                return parts
    return [condition] * len(names)


def _names(field):
    if field.casefold() in EMPTY or re.fullmatch(r"无额外禁用项[，,]沿用全局停用设置[。.]?", field):
        return []
    names = []
    for token in re.split(r"\s*[、,，;；]\s*|\s+", field):
        name = token[1:-1] if token.startswith("`") and token.endswith("`") else token
        if not NAME.fullmatch(name):
            raise ValueError("Invalid skill name")
        names.append(name)
    return names


def _add(rules, category, field, condition="", triggers=""):
    if category == "特殊要求":
        if triggers:
            raise ValueError("Special requirements cannot define triggers")
        return
    names = _names(field)
    if triggers:
        if not names or category == "项目禁用":
            raise ValueError("Triggers require an active skill")
        phrases = [phrase.strip() for phrase in re.split(r"[,，]", triggers)]
        if not all(phrases):
            raise ValueError("Empty trigger phrase")
    for name, description in zip(names, _conditions(names, condition)):
        assigned = rules["核心"] | rules["按需"] | rules["项目禁用"]
        if name in assigned or name.split(":")[-1] in assigned or any(
                other.endswith(":" + name) for other in assigned):
            raise ValueError(f"Duplicate or conflicting skill: {name}")
        rules[category].add(name)
        if category != "项目禁用" and description:
            rules["条件"][name] = description
        if triggers:
            rules["triggers"][name] = phrases


def _list_item(rules, line, category):
    item = re.sub(r"^(?:[-*+]\s+|#{1,6}\s+)", "", line)
    label, *fields = re.split(r"[:：]", item, maxsplit=1)
    group = _label(label)
    if group:
        if fields:
            _add(rules, group, fields[0].strip())
        return group
    if category and re.match(r"^[-*+]\s+", line):
        name, _, description = item.partition("：")
        _add(rules, category, name.strip(), description.strip())
        return category
    if line.startswith(("-", "*", "+", "#")) or fields or line.isascii() or NAME.search(line):
        raise ValueError("Unknown configuration entry")
    return category


def _parse(rules, lines):
    width = 0
    separator = False
    category = None
    for number, line in lines:
        try:
            if "|" in line:
                cells = [cell.strip() for cell in line.removeprefix("|").removesuffix("|").split("|")]
                if cells[0].casefold() in HEADERS[0]:
                    if len(cells) not in (3, 4) or any(
                            cell.casefold() not in allowed for cell, allowed in zip(cells, HEADERS)):
                        raise ValueError("Invalid table header")
                    width = len(cells)
                    separator = True
                    continue
                if separator:
                    if len(cells) != width or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                        raise ValueError("Invalid table separator")
                    separator = False
                    continue
                if len(cells) not in (2, 3, 4) or width and len(cells) != width:
                    raise ValueError("Invalid table width")
                label = _label(cells[0])
                if not label:
                    raise ValueError("Unknown category")
                _add(rules, label, *cells[1:])
                continue
            if separator:
                raise ValueError("Missing table separator")
            width = 0
            category = _list_item(rules, line, category)
        except ValueError as exc:
            raise ValueError(f"Line {number}: {exc}") from exc
    if separator:
        raise ValueError("Missing table separator")


def _record(request):
    if request is not None:
        return Path(request).absolute()
    cwd = Path.cwd()
    for folder in (cwd, *cwd.parents):
        record = folder / "PROJECT.md"
        try:
            record.stat()
        except FileNotFoundError:
            continue
        return record
    return None


def project_rules(request=None):
    """Return the legacy rule sets and diagnostics, including invalid explicit paths."""
    rules = {"核心": set(), "按需": set(), "项目禁用": set(), "条件": {},
             "path": None, "issues": [], "triggers": {}, "invalid": False}
    try:
        record = _record(request)
        if record is None:
            return rules
        rules["path"] = str(record)
        sections = _sections(record.read_text("utf-8-sig"))
        if not sections:
            rules["issues"].append("Missing Skills configuration heading")
            rules["invalid"] = request is not None
        elif len(sections) > 1:
            raise ValueError("Repeated Skills configuration heading")
        else:
            _parse(rules, sections[0])
    except (OSError, ValueError, TypeError) as exc:
        rules["issues"].append(str(exc))
        rules["invalid"] = True
    return rules
