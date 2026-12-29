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

from diagnostics import diagnose
from project_config import project_rules
from routing_intent import intent, parse_intent, task_targets, page_target


def resolved(path):
    return os.path.normcase(str(Path(path).expanduser().resolve()))


def inspect(path, source, config, plugins=None):
    text = path.read_text(encoding="utf-8-sig")
    frontmatter = re.match(r"\A---[ \t]*\n(.*?)^---[ \t]*$", text, re.M | re.S)
    if not frontmatter:
        raise ValueError("Missing YAML frontmatter")
    head = yaml.safe_load(frontmatter[1])
    if not isinstance(head, dict) or not isinstance(head.get("name"), str) or not head["name"].strip():
        raise ValueError("Invalid skill name")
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
    if not isinstance(policy, dict) or not isinstance(policy.get("allow_implicit_invocation", True), bool):
        raise ValueError("Invalid invocation policy")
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


def skill_roots():
    home = Path.home()
    codex = Path(os.getenv("CODEX_HOME", home / ".codex"))
    yield codex / "skills", "personal"
    yield home / ".agents/skills", "personal"
    yield codex / "skills/.system", "system"
    for folder in (Path.cwd(), *Path.cwd().parents):
        yield folder / ".agents/skills", "project"


def inventory(args):
    home = Path.home()
    codex = Path(os.getenv("CODEX_HOME", home / ".codex"))
    cfg = codex / "config.toml"
    settings = tomllib.loads(cfg.read_text("utf-8-sig")) if cfg.is_file() else {}
    config = settings.get("skills", {}).get("config", [])
    roots = [(Path(p), "custom") for p in args.root]
    if not roots:
        roots = list(skill_roots())
    entries = []
    seen = set()
    for root, source in roots:
        for path in root.glob("*/SKILL.md"):
            if path in seen or path.parent.name.startswith("."):
                continue
            seen.add(path)
            try:
                entries.append(inspect(path, source, config))
            except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, yaml.YAMLError) as exc:
                entries.append(dict(name=path.parent.name, path=str(path), source=source,
                                    status="unreadable", linked=False, description=type(exc).__name__))
    if not args.root:
        cache = codex / "plugins/cache"
        for path in cache.glob("*/*/*/skills/*/SKILL.md"):
            try:
                entries.append(inspect(path, "plugin-cache", config, settings.get("plugins")))
            except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, yaml.YAMLError) as exc:
                entries.append(dict(name=path.parent.name, source="plugin-cache", path=str(path),
                                    status="unreadable", linked=False, description=type(exc).__name__))
    return classify(entries)


def refresh(entries):
    exe = shutil.which("codex.cmd") or shutil.which("codex")
    if not exe:
        raise SystemExit("Codex executable unavailable")
    messages = [
        dict(id=1, method="initialize", params={"clientInfo": {"name": "skill-router", "version": "2.1.0"}}),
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


def matches(entry, names):
    return entry["name"] in names or entry.get("key", entry["name"]) in names


def project_targets(task, rules, usable):
    """Match built-in domain hints only within the current project's skills."""
    for name, subject, action, cue in [
        ("edit-game-highlights", r"cs2|游戏|录像|高光|集锦|gameplay|highlights", r"剪|卡点|配音|混音|选段|导出成片|edit|cut|clip", r"高光|卡点|成片|集锦|highlights"),
        ("bilingual-video-study-kit", r"视频|字幕|演讲|公开课|video|lecture", r"(?:中英|双语|双栏).*(?:对照|精读|逐句|逐段|播放)|逐段播放|bilingual|side.by.side", r"精读|中英|逐段|bilingual"),
        ("idea-evaluator", r"研究想法|科研想法|研究方向|研究思路|选题|idea|research topic", r"评估|评价|创新性|可行性|值得做|打分|assess|evaluate|novelty|feasibility", r"创新性|可行性|novelty|feasibility"),
        ("fpga-development", r"板级|时序|引脚|综合|timing|pin assignment", r"检查|约束|验证|分析|配置|check|analy[sz]e|constraint", r"时序|板级|约束|timing|constraints"),
    ]:
        if not (re.search(subject, task) and re.search(action, task)):
            continue
        for entry in usable:
            if entry["name"] == name and matches(entry, rules["核心"] | rules["按需"]):
                evidence = rules.get("条件", {}).get(name, "") or entry.get("description", "")
                if re.search(cue, evidence, re.I):
                    return [name]
    return []


def phrase_targets(text, rules):
    """Literal phrases only. Prefer the most specific phrase within a tier."""
    hits = []
    for name, phrases in rules.get("triggers", {}).items():
        for phrase in phrases:
            needle = phrase.casefold().strip()
            if not needle:
                continue
            pattern = re.escape(needle)
            if needle[0].isascii() and needle[0].isalnum():
                pattern = r"(?<![a-z0-9_])" + pattern
            if needle[-1].isascii() and needle[-1].isalnum():
                pattern += r"(?![a-z0-9_])"
            if re.search(pattern, text.casefold()):
                hits.append((name not in rules["核心"], -len(needle), name, phrase))
    return sorted(hits)


def route(entries, task, rules):
    """Return decisions alongside the original entries without changing inventory status."""
    if rules.get("invalid"):
        raise ValueError("; ".join(rules["issues"]))
    text, explicit, excluded, mode = parse_intent(task)
    blocked = {name: "user-excluded" for name in sorted(excluded)}
    usable = []
    for entry in entries:
        if matches(entry, rules["项目禁用"] | excluded):
            continue
        if entry["status"] == "auto" or (entry["status"] == "manual" and matches(entry, explicit)):
            usable.append(entry)

    def select(name):
        rows = [e for e in usable if matches(e, {name})]
        if len({e.get("key", e["name"]) for e in rows}) > 1:
            blocked[name] = "ambiguous-name"
            return None
        if rows:
            return rows[0]
        matched = [e for e in entries if matches(e, {name})]
        if name in excluded or any(matches(e, excluded) for e in matched):
            blocked[name] = "user-excluded"
        elif name in rules["项目禁用"] or any(matches(e, rules["项目禁用"]) for e in matched):
            blocked[name] = "project-disabled"
        else:
            blocked[name] = ", ".join(sorted({e["status"] for e in matched})) or "unavailable"
        return None

    selected = []
    source = "explicit" if explicit else "task"
    phrase = None
    names = explicit or task_targets(text)
    if text and not explicit and mode not in {"explanation", "paused", "deferred"}:
        for _, _, name, matched_phrase in phrase_targets(text, rules):
            if mode == "review" and names and name not in names:
                continue
            if select(name):
                source, phrase, names = "project-phrase", matched_phrase, [name]
                break
        if source == "task" and (not names or names == ["nature-reader"]):
            domain = project_targets(text, rules, usable)
            if domain:
                source, names = "project-domain", domain
    if mode == "review" and not explicit:
        if "readable-verilog-review" in names:
            blocked.setdefault("readable-verilog-edit", "review-only")
        if "paper-review" in names and re.search(r"实验报告|lab report", task, re.I):
            blocked.setdefault("course-lab-report", "review-only")
    for name in names:
        row = select(name)
        if not row and name == "Presentations" and source == "task" and blocked[name] in {
                "unavailable", "cache", "unlisted", "not-visible"}:
            row = select("ppt-master")
            if row:
                source = "fallback"
        if row and row not in selected:
            selected.append(row)
    selected.sort(key=lambda e: (not matches(e, rules["核心"]), not matches(e, rules["按需"])))
    reasons = []
    for row in selected:
        tier = next((label for label in ("核心", "按需") if matches(row, rules[label])), None)
        key = row.get("key", row["name"])
        conditions = rules.get("条件", {})
        reasons.append(dict(skill=key, source=source, tier=tier, phrase=phrase,
                            condition=conditions.get(key, conditions.get(row["name"]))))
    return dict(recommendations=selected, intent=mode, project=rules.get("path"),
                reasons=reasons, excluded=blocked)


def recommend(entries, task, rules):
    return route(entries, task, rules)["recommendations"]


def explain(result, english=False):
    if english:
        print("Intent", result["intent"], "·", result["project"] or "No project")
        tiers = {"核心": "core", "按需": "on demand"}
        for item in result["reasons"]:
            details = [item["source"], tiers.get(item["tier"]), item["phrase"], item["condition"]]
            print("Recommended", item["skill"], "·", " / ".join(filter(None, details)))
        for name, reason in result["excluded"].items():
            print("Excluded", name, "·", reason)
        if not result["recommendations"]:
            print("No applicable skill.")
        return
    labels = {"explicit": "用户点名", "task": "任务匹配", "project-domain": "项目专项",
              "project-phrase": "项目触发短语", "fallback": "首选工具不可用，采用备选"}
    translations = {"review": "审查", "paused": "暂停", "deferred": "稍后执行或仅讨论",
                    "request": "当前请求", "explanation": "解释", "user-excluded": "用户明确排除",
                    "review-only": "当前只审查", "project-disabled": "项目已禁用",
                    "manual": "需要明确点名", "ambiguous-name": "存在同名技能，请使用完整名称"}
    print("判断", translations.get(result["intent"], result["intent"]), "·", result["project"] or "无项目记录")
    for item in result["reasons"]:
        details = [labels[item["source"]], item["tier"], item["phrase"], item["condition"]]
        print("推荐", item["skill"], "·", " / ".join(filter(None, details)))
    for name, reason in result["excluded"].items():
        print("排除", name, "·", translations.get(reason, reason))
    if not result["recommendations"]:
        print("没有适用的技能。")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["list", "recommend", "doctor"])
    parser.add_argument("--task", default="")
    parser.add_argument("--project")
    parser.add_argument("--root", action="append", default=[])
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--explain", action="store_true")
    parser.add_argument("--visible-path", action="append")
    parser.add_argument("--verbose", action="store_true", help="Include informational doctor findings")
    args = parser.parse_args()
    if args.verbose and args.action != "doctor":
        parser.error("--verbose requires doctor")
    if args.action == "recommend" and not args.task.strip():
        parser.error("Provide --task")
    if args.explain and args.action != "recommend":
        parser.error("--explain requires recommend")
    rules = project_rules(args.project)
    if rules.get("invalid") and args.action != "doctor":
        parser.error("; ".join(rules["issues"]))
    try:
        entries = inventory(args)
        if args.live:
            refresh(entries)
        classify(entries, args.visible_path)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        parser.error(f"Unable to read inventory: {exc}")
    for entry in entries:
        if matches(entry, rules["项目禁用"]) and entry["status"] in ("auto", "manual"):
            entry["status"] = "project-disabled"
    if args.action == "doctor":
        roots = args.root or [root for root, _ in skill_roots() if root.is_dir()]
        findings = diagnose(entries, rules, roots)
        if not args.verbose:
            findings = [item for item in findings if item["severity"] != "info"]
        if args.json:
            print(json.dumps(dict(project=rules["path"], checked=len(entries), findings=findings),
                             ensure_ascii=False))
        else:
            print("Checked", len(entries), "·", rules["path"] or "No project", "·", len(findings), "findings")
            for item in findings:
                print(item["severity"], item["code"], item["subject"], "·", item["detail"])
        return int(any(f["severity"] == "error" for f in findings))
    if args.action == "recommend":
        result = route(entries, args.task, rules)
        if args.explain:
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
            else:
                explain(result, english=not re.search(r"[一-鿿]", args.task))
            return 0
        entries = result["recommendations"]
    if args.json:
        print(json.dumps(entries, ensure_ascii=False))
    elif not entries:
        print("当前任务可直接处理，或按需要明确指定可用技能。")
    else:
        for entry in entries:
            print(entry.get("key", entry["name"]), entry["status"], entry["source"],
                  "cfg=" + entry.get("configured", "?"), "live=" + entry.get("live", "?"),
                  "session=" + entry.get("session", "?"), "linked" if entry["linked"] else "-", entry["path"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
