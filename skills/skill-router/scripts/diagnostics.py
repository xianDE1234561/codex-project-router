"""Read-only checks. Findings are evidence for review, never automatic changes."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import re


def _grams(description):
    compact = re.sub(r"[\W_]+", "", description.casefold())
    return {compact[i:i + 3] for i in range(len(compact) - 2)}


def diagnose(entries, rules, roots=()):
    findings = []

    def add(code, subject, detail, severity="warning"):
        findings.append(dict(code=code, subject=subject, detail=detail, severity=severity))

    for issue in rules.get("issues", []):
        add("project-config", rules.get("path") or "PROJECT.md", issue,
            "error" if rules.get("invalid") else "warning")
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            add("root-unavailable", str(root), "Skill directory is unavailable.", "error")
            continue
        for child in sorted(root.iterdir()):
            if child.name.startswith((".", "__")) or not child.is_dir():
                continue
            if not (child / "SKILL.md").is_file():
                add("missing-manifest", str(child), "Check for a missing SKILL.md.")

    names = defaultdict(list)
    descriptions = {}
    for entry in entries:
        key = entry.get("key", entry["name"])
        status = entry["status"]
        names[entry["name"]].append(entry)
        if status == "unreadable":
            add("invalid-manifest", entry["path"], entry["description"], "error")
        elif status == "conflict":
            add("status-conflict", key, ", ".join(entry["conflict"]), "error")
        elif entry.get("session") == "absent" and entry.get("live") == "enabled":
            add("session-difference", key, "Enabled in CLI but absent from session.")
        elif entry.get("session") == "visible" and entry.get("live") == "unlisted":
            add("session-difference", key, "Visible in session but absent from CLI.")
        if entry.get("manual") and status == "auto":
            add("manual-auto-conflict", key, "Manual policy classified as automatic.", "error")
        if status == "auto":
            description = entry.get("description", "")
            if not description:
                add("missing-description", key, "Add a description to SKILL.md.")
            elif len(description) >= 18:
                descriptions[key] = _grams(description)

    for name, group in sorted(names.items()):
        paths = {str(Path(e["path"]).resolve()) for e in group}
        if len(group) > 1:
            code = "duplicate-name" if len(paths) > 1 else "duplicate-path"
            add(code, name, " | ".join(sorted(e["path"] for e in group)))
    for (left, a), (right, b) in combinations(sorted(descriptions.items()), 2):
        if a and b and min(len(a), len(b)) >= 0.8 * max(len(a), len(b)):
            score = len(a & b) / len(a | b)
            if score >= 0.8:
                add("similar-descriptions", left, f"{right} ({score:.0%} trigram overlap)")

    for name in sorted(rules["核心"] | rules["按需"] | rules["项目禁用"]):
        group = [e for e in entries if name in (e["name"], e.get("key"))]
        if not group:
            add("unknown-reference", name, "Check skill name, inventory scope or rename.")
        elif name not in rules["项目禁用"]:
            states = {e["status"] for e in group}
            if not states & {"auto", "manual"}:
                add("unavailable-reference", name, ", ".join(sorted(states)))
            if name in rules.get("triggers", {}) and "manual" in states:
                add("manual-trigger", name, "Project phrase cannot invoke a manual skill.")
    return findings
