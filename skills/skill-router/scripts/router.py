"""Read-only Codex skill inventory and outcome-based recommendations."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tomllib
import threading

import yaml

RULES = [
    (r"(?:创建|新建|编写|修改|更新)(?:一个|这个|现有的)?\s*(?:技能|skills?)", "skill-creator"),
    (r"安装(?:一个|这个)?\s*(?:技能|skills?)", "skill-installer"),
    (r"技能|skills?|自动调用", "skill-router"),
    (r"开题|研究计划|项目申请书", "researchwrite"),
    (r"文献检索|参考文献核|(?:核对|核验|验证|查证).*(?:参考文献|引文|引用)|文献追踪|引文核验|查找论文|文献筛选", "nature-academic-search"),
    (r"论文下载|下载论文|下载全文|下载文献", "nature-downloader"),
    (r"精读卡|精读笔记|论文卡片|论文.*(?:整理|做成|写成).*笔记", "nature-paper-card"),
    (r"翻译论文|论文翻译|中英对照|全文翻译|翻译这篇", "nature-reader"),
    (r"论文.*(?:推导|讲给我听|逐式讲解)|(?:讲懂|讲透|讲解).*论文", "nature-paper-xray"),
    (r"英文.*润色|学术英语|论文中译英", "nature-polishing"),
    (r"本科.*润色|中文论文润色|润色.*(?:中文|本科)|(?:改写|修改).*中文摘要", "undergraduate-prose-polish"),
    (r"论文写作|起草.*论文|写.*论文正文", "nature-writing"),
    (r"统计报告|统计方法小节|图注统计", "nature-statistics"),
    (r"科研图|论文配图", "nature-figure"),
    (r"答辩练习|模拟答辩|答辩追问|答辩评分", "defense-beating-simulator"),
    (r"波形图|wavedrom", "vlsit-wavedrom-waveform"),
    (r"模块层次图|rtl层次", "vlsit-rtl-hierarchy-diagram"),
    (r"fpga|quartus|vivado|引脚约束", "fpga-development"),
    (r"pdf", "pdf"),
    (r"excel|(?<![a-z])(?:xlsx?|csv|tsv)(?![a-z])|电子表格|表格文件", "Spreadsheets"),
    (r"word|docx|文档排版", "documents"),
    (r"openai.*文档|codex.*官方", "openai-docs"),
]


def resolved(path):
    return os.path.normcase(str(Path(path).expanduser().resolve()))


def inspect(path, source, config, plugins=None):
    text = path.read_text(encoding="utf-8-sig")
    head = yaml.safe_load(text.split("---", 2)[1])
    name = head["name"]
    policy_path = path.parent / "agents/openai.yaml"
    policy = {}
    plugin = path.parents[3].name if source == "plugin-cache" else None
    key = f"{plugin}:{name}" if plugin else name
    owner = f"{plugin}@{path.parents[4].name}" if plugin else None
    matched = [rule for rule in config if rule.get("name") == key or
               (rule.get("path") and resolved(rule["path"]) == resolved(path))]
    legacy = bool(plugin and any(rule.get("name") == name and rule.get("enabled") is False for rule in config))
    off = (plugins or {}).get(owner, {}).get("enabled") is False or any(
        rule.get("enabled") is False for rule in matched)
    if not off and policy_path.is_file():
        policy = (yaml.safe_load(policy_path.read_text(encoding="utf-8-sig")) or {}).get("policy") or {}
    manual = policy.get("allow_implicit_invocation") is False
    return dict(name=name, key=key, source=source, path=str(path),
                configured="disabled" if off else "short-off" if legacy else "enabled" if matched else "default",
                manual=manual, live="unchecked", session="unknown", loaded=None,
                linked=resolved(path) != os.path.normcase(str(path.absolute())),
                description=str(head.get("description", "")).strip())


def classify(entries, session_paths=None):
    visible = None if session_paths is None else {resolved(p) for p in session_paths}
    for e in entries:
        if e.get("status") == "unreadable":
            continue
        if visible is not None:
            e["session"] = "visible" if resolved(e["path"]) in visible else "absent"
        seen = e["session"] == "visible"
        e["conflict"] = []
        if e["configured"] in ("disabled", "short-off"):
            if e["live"] == "enabled":
                e["conflict"].append("live-enabled")
            if seen:
                e["conflict"].append("session-visible")
            e["status"] = "conflict" if e["conflict"] else ("unverified" if e["configured"] == "short-off" and e["live"] != "disabled" else "disabled")
        elif e["live"] == "disabled":
            e["status"] = "conflict" if seen else "disabled"
            if seen:
                e["conflict"].append("session-visible")
        elif e["session"] == "absent":
            e["status"] = "cache" if e["source"] == "plugin-cache" and e["live"] != "enabled" else "not-visible"
        elif not seen and e["live"] != "enabled" and e["source"] == "plugin-cache":
            e["status"] = "cache"
        elif not seen and e["live"] == "unlisted":
            e["status"] = "unlisted"
        else:
            e["status"] = "manual" if e["manual"] else "auto"
    return entries


def inventory(args):
    home = Path.home()
    codex = Path(os.getenv("CODEX_HOME", home / ".codex"))
    cfg = codex / "config.toml"
    settings = tomllib.loads(cfg.read_text("utf-8-sig")) if cfg.is_file() else {}
    config = settings.get("skills", {}).get("config", [])
    roots = [(Path(p), "custom") for p in args.root]
    if not roots:
        roots = [(codex / "skills", "personal"), (home / ".agents/skills", "personal"),
                 (codex / "skills/.system", "system")]
        for folder in (Path.cwd(), *Path.cwd().parents):
            roots.append((folder / ".agents/skills", "project"))
    entries = []
    seen = set()
    for root, source in roots:
        for path in root.glob("*/SKILL.md"):
            if path in seen or path.parent.name.startswith("."):
                continue
            seen.add(path)
            try:
                entries.append(inspect(path, source, config))
            except (OSError, ValueError, KeyError, IndexError, yaml.YAMLError) as exc:
                entries.append(dict(name=path.parent.name, path=str(path), source=source,
                                    status="unreadable", linked=False, description=type(exc).__name__))
    if not args.root:
        cache = codex / "plugins/cache"
        for path in cache.glob("*/*/*/skills/*/SKILL.md"):
            try:
                entries.append(inspect(path, "plugin-cache", config, settings.get("plugins")))
            except (OSError, ValueError, KeyError, IndexError, yaml.YAMLError) as exc:
                entries.append(dict(name=path.parent.name, source="plugin-cache", path=str(path),
                                    status="unreadable", linked=False, description=type(exc).__name__))
    return classify(entries)


def refresh(entries):
    exe = shutil.which("codex.cmd") or shutil.which("codex")
    if not exe:
        raise SystemExit("Codex executable unavailable")
    messages = [
        dict(id=1, method="initialize", params={"clientInfo": {"name": "skill-router", "version": "1.0"}}),
        dict(method="initialized", params={}),
        dict(id=2, method="skills/list", params={"cwds": [str(Path.cwd())], "forceReload": True}),
    ]
    with subprocess.Popen([exe, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        timer = threading.Timer(45, proc.kill)
        timer.start()
        try:
            for request in messages:
                proc.stdin.write((json.dumps(request) + "\n").encode())
                proc.stdin.flush()
                if "id" not in request:
                    continue
                for line in proc.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == request["id"]:
                        break
                else:
                    raise SystemExit("Codex did not reply. Live state unknown. Check CLI access.")
                if "result" not in reply:
                    raise SystemExit("Codex skill query failed")
            result = reply["result"]["data"][0]
            if result.get("errors"):
                raise SystemExit("Codex reported skill load errors")
        except (OSError, ValueError, KeyError, IndexError) as exc:
            raise SystemExit("Codex live state unavailable: " + type(exc).__name__) from exc
        finally:
            timer.cancel()
            try:
                proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.terminate()
    return reconcile(entries, result["skills"])


def reconcile(entries, skills):
    by_path = {resolved(item["path"]): item for item in skills}
    for entry in entries:
        item = by_path.get(resolved(entry["path"]))
        entry["loaded"] = item["enabled"] if item else None
        entry["live"] = ("enabled" if item["enabled"] else "disabled") if item else "unlisted"
        if item:
            entry["live_name"] = item["name"]
    return classify(entries)


def project_rules(request):
    rules = {"核心": set(), "按需": set(), "项目禁用": set(), "条件": {}}
    records = [Path(request)] if request else [p / "PROJECT.md" for p in (Path.cwd(), *Path.cwd().parents)]
    record = next((p for p in records if p.is_file()), None)
    if not record:
        return rules
    heading = re.search(r"(?m)^#{1,6}\s+Skills\s*配置.*$", record.read_text("utf-8-sig"))
    if not heading:
        return rules
    body = re.split(r"(?m)^#{1,2}\s+", heading.string[heading.end():], 1)[0]
    for line in body.splitlines():
        label = re.match(r"^\s*(?:[-*]\s*|\|\s*)?(核心|按需|项目禁用)(?:项)?\s*(?:[|:：]|$)", line)
        if label:
            cells = [s.strip() for s in line.strip().strip("|").split("|")]
            field = cells[1] if len(cells) > 1 else line
            names = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]*(?::[a-zA-Z][a-zA-Z0-9_-]*)?", field)
            rules[label[1]].update(names)
            if len(cells) >= 3 and label[1] != "项目禁用":
                cues = re.split(r"[，,]\s*后者", cells[2]) if "前者" in cells[2] else [cells[2]]
                if len(cues) == len(names):
                    rules["条件"].update(zip(names, cues))
    return rules


def page_target(task):
    if re.search(r"(?:不|不要|别|无需|不需要)(?:再)?(?:用|使用|在|存到|写入|上传到|创建)?\s*(?:chatgpt\s*)?(?:pages|spaces?|在线)|(?:仅|只)(?:保存在|用|写入|写)?本地|(?:写入|保存到|保存在)本地|apple\s+pages", task, re.I):
        return []
    if not re.search(r"\b(?:chatgpt\s+)?(?:pages|spaces)\b|chatgpt\s+space\b|在线协作空间|在线协作页面|在线页面|共享页面", task, re.I | re.ASCII):
        return []
    for pattern, name in [
        (r"定时|周期|计划任务|定期|日程", "manage-schedules"),
        (r"评论|回复讨论", "page-comments"),
        (r"整理|移动|归类|重组", "organize-space"),
        (r"维护|保持更新|自动更新", "maintain-space"),
        (r"新建|撰写|创建|编辑|写入|修改|保存", "write-page"),
    ]:
        if re.search(pattern, task):
            return [name]
    return []


def task_targets(task):
    pages = page_target(task)
    if pages:
        return pages
    if re.search(r"(?:改成|导出|转换?|另存)(?:成|为|到)?\s*pdf", task) and not re.search(r"(?:撰写|编写|写一份|生成).*(?:报告|论文)", task):
        return ["pdf"]
    if re.search(r"pdf\s*(?:转换?|改成)(?:成|为)?\s*(?:word|docx)", task):
        return ["documents"]
    if re.search(r"ppt|幻灯片|演示文稿|powerpoint", task):
        if re.search(r"模板解析|提取母版|svg|动画检查|交付检查|ppt-master", task):
            return ["ppt-master"]
        if "论文" in task:
            return ["nature-paper2ppt", "Presentations"]
        return ["Presentations"]
    if re.search(r"模拟审稿|同行评审|期刊审稿", task):
        return ["nature-reviewer"]
    if re.search(r"中英文标点|中文专项排版|中英文空格", task):
        return ["document-format-skills"]
    if re.search(r"论文|报告|word|docx", task):
        if re.search(r"排版|只调格式|格式转换|仅调整格式", task) and not re.search(r"(?:检查|审查|审阅|复查).*排版", task):
            return ["documents"]
        if re.search(r"检查|审阅|审查|复查|复核|审核", task) and re.search(r"论文|报告", task):
            return ["paper-review"]
    if re.search(r"实验报告|课程实验成稿", task):
        return ["course-lab-report"]
    if "excel" in task and re.search(r"实时控制|控制已打开|控制打开的|不要操作文件|什么是\s*excel", task):
        return []
    if re.search(r"verilog|rtl|状态机|modelsim|testbench|仿真", task):
        if re.search(r"仿真|验证|modelsim|testbench|对拍", task):
            return ["readable-verilog-verify", "modelsim-headless"] if "modelsim" in task else ["readable-verilog-verify"]
        for pattern, suffix in [(r"报错|定位|排查|故障", "debug"), (r"修改|修复|优化|注释", "edit"),
                                (r"检查|审查|复核|审核|审阅|复查", "review"), (r"实现|设计|生成|写", "generator")]:
            if re.search(pattern, task):
                return ["readable-verilog-" + suffix]
        return []
    return [name for pattern, name in RULES if re.search(pattern, task)][:1]


def matches(entry, names):
    return entry["name"] in names or entry.get("key", entry["name"]) in names


SKILL = re.compile(r"\$([a-zA-Z][a-zA-Z0-9_-]*(?::[a-zA-Z][a-zA-Z0-9_-]*)?)")
NEG = r"(?:不要|不用|不必|不许|不准|不需要|无需|禁止|别|暂不|不再|不)(?:再|去|继续)?\s*"
REVIEW = r"检查|审查|复核|审阅|审核|复查|排查|定位|报错|故障"


def intent(task):
    """Separate requested actions from references. Never treat suggestions as permission."""
    positive, explicit, excluded, context = [], [], set(), []
    if re.search(r"(?:^|[，,。；;！!\s])(?:请|先|现在|你|给我|\s)*(?:暂停|停一下|停下|停止|别继续)", task):
        return "", [], excluded
    explain = review = False
    task = re.sub(r"[\x60“「『\"'][^”」』\"\x60'\n]*\$[\w:-]+[^”」』\"\x60'\n]*[\x60”」』\"']", " ", task)
    for clause in re.split(r"[，,。；;！!？?\n]+", task):
        clause = clause.strip()
        if re.search(r"只改错别字|(?:只|仅|先)(?:要|给我|给|列个|列|说|看|做|讨论|讲|解释|说明|分析)*(?:一下|个)?(?:思路|方案|计划)|别做文件|不生成文件", clause):
            return "", [], excluded
        refs = SKILL.findall(clause)
        if refs and re.search(r"为什么|为何|上次|举例|举个|例子|示例|引用|提到|介绍|解释|什么用|是什么|怎么用|如何使用|是否|能不能用|用过|用法|区别|意思|说明一下", clause):
            continue
        explain |= bool(re.search(r"^(?:请|帮我|先|只|仅|你)*(?:解释|讲讲|说明|说说原因|分析原因|为什么|如何|怎么)", clause))
        review |= bool(re.search(r"(?:只|仅|先)(?:帮我)?(?:审查|检查|审核|复核|审阅|复查)", clause))
        if refs:
            denied = False
            for ref in SKILL.finditer(clause):
                before = clause[:ref.start()].strip()
                joined = before.endswith(("和", "、", "及"))
                if (joined and denied) or re.search(NEG + r"(?:(?:调用|使用|启用|用)\s*)?$", before):
                    denied = True
                    excluded.add(ref[1])
                elif ((not before and not re.match(r"\s*(?:是|有|能|会|可以|用于|的|被|会不会|要不要|吗)", clause[ref.end():])) or re.search(r"(?:调用|使用|启用|用|通过|借助)$", before)
                      or (joined and explicit)):
                    denied = False
                    explicit.append(ref[1])
            clause = SKILL.sub("", clause)
        # Preserve the object of a prohibited edit only for an affirmative review.
        for part in re.split(r"(?=不要|不用|不必|不许|不准|不需要|无需|禁止|暂不|不再|[别不](?=修改|改|写|修|用|动|做|润色|生成|安装|操作|查))", clause):
            if re.match(NEG, part):
                context.extend(re.findall(r"verilog|rtl|状态机|论文|实验报告|报告|技能|skills?", part, re.I))
            else:
                positive.append(part)
    text = " ".join(positive).lower().strip()
    if context and not re.search(r"verilog|rtl|状态机|论文|报告|技能|skills?", text):
        if re.search(REVIEW + r"|看看有什么|有哪些|盘点", text):
            text += " " + " ".join(context).lower()
    if explain:
        if re.search(r"verilog|rtl|状态机", text) and re.search(r"报错|故障|排查|定位", text):
            return "verilog 报错", [], excluded
        return "", [], excluded
    if review and not explicit:
        if re.search(r"verilog|rtl|状态机", text) and not re.search(r"报错|故障|排查|定位", text):
            return "检查 rtl", [], excluded
        if re.search(r"论文|报告", text):
            return "检查报告", [], excluded
    return text, explicit, excluded


def project_targets(task, rules, usable):
    """Require both a task match and supporting evidence from the current project."""
    for name, subject, action, cue in [
        ("edit-game-highlights", r"cs2|游戏|录像|高光|集锦", r"剪|卡点|配音|混音|选段|导出成片", r"高光|卡点|成片|集锦"),
        ("bilingual-video-study-kit", r"视频|字幕|演讲|公开课", r"(?:中英|双语|双栏).*(?:对照|精读|逐句|逐段|播放)|逐段播放", r"精读|中英|逐段"),
        ("idea-evaluator", r"研究想法|科研想法|研究方向|研究思路|选题|idea", r"评估|评价|创新性|可行性|值得做|打分", r"创新性|可行性|novelty|feasibility"),
        ("fpga-development", r"板级|时序|引脚|综合", r"检查|约束|验证|分析|配置", r"时序|板级|约束"),
    ]:
        if not (re.search(subject, task) and re.search(action, task)):
            continue
        for e in usable:
            if e["name"] == name and matches(e, rules["核心"] | rules["按需"]):
                evidence = rules.get("条件", {}).get(name, "") or e.get("description", "")
                if re.search(cue, evidence, re.I):
                    return [name]
    return []


def recommend(entries, task, rules):
    text, explicit, excluded = intent(task)
    usable = [e for e in entries if not matches(e, rules["项目禁用"] | excluded) and (
        e["status"] == "auto" or e["status"] == "manual" and matches(e, explicit))]
    names = explicit or task_targets(text)
    if not explicit:
        if not names or names == ["nature-reader"]:
            names = project_targets(text, rules, usable) or names
        if "Presentations" in names and not any(e["name"] == "Presentations" for e in usable):
            names = ["ppt-master" if n == "Presentations" else n for n in names]
    result = []
    for name in names:
        row = next((e for e in usable if matches(e, {name})), None)
        if row and row not in result:
            result.append(row)
    result.sort(key=lambda e: (not matches(e, rules["核心"]), not matches(e, rules["按需"])))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "recommend"])
    parser.add_argument("--task", default="")
    parser.add_argument("--project")
    parser.add_argument("--root", action="append", default=[])
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--visible-path", action="append")
    args = parser.parse_args()
    if args.action == "recommend" and not args.task:
        parser.error("Provide --task")
    entries = inventory(args)
    if args.live:
        refresh(entries)
    classify(entries, args.visible_path)
    rules = project_rules(args.project)
    for entry in entries:
        if matches(entry, rules["项目禁用"]) and entry["status"] in ("auto", "manual"):
            entry["status"] = "project-disabled"
    if args.action == "recommend":
        entries = recommend(entries, args.task, rules)
    if args.json:
        print(json.dumps(entries, ensure_ascii=False))
    elif not entries:
        print("当前任务可直接处理，或按需要明确指定可用技能。")
    else:
        for entry in entries:
            print(entry.get("key", entry["name"]), entry["status"], entry["source"],
                  "cfg=" + entry.get("configured", "?"), "live=" + entry.get("live", "?"),
                  "session=" + entry.get("session", "?"), "linked" if entry["linked"] else "-", entry["path"])


if __name__ == "__main__":
    main()
