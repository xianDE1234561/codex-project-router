"""Read-only checks. Findings are evidence for review, never automatic changes."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import hashlib
import os
import re
from urllib.parse import unquote


def _grams(description):
    compact = re.sub(r"[\W_]+", "", description.casefold())
    return {compact[i:i + 3] for i in range(len(compact) - 2)}


def _fingerprint(folder):
    """Compare the complete skill tree, including policies and helper files."""
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            return None
        if path.is_file():
            digest.update(path.relative_to(folder).as_posix().encode() + b"\0")
            with path.open("rb") as stream:
                digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.digest()


def _duplicate(group):
    paths = {Path(e["path"]).resolve() for e in group}
    states = {e["status"] for e in group}
    if len(paths) == 1 and len(states) == 1:
        return "duplicate-path", "info"
    if all(e.get("source") == "plugin-cache" for e in group):
        # Unlisted copies count as cache only when they share the plugin's full key.
        active = [e for e in group if e["status"] in {"auto", "manual"}]
        if (len({e["key"] for e in group}) == 1 and len(active) <= 1
                and states <= {"auto", "manual", "cache"}):
            return "plugin-cache", "info"
    if states == {"disabled"} and all(path.is_file() for path in paths):
        try:
            hashes = {_fingerprint(path.parent) for path in paths}
            if len(hashes) == 1 and None not in hashes:
                managed = all(b"alma-managed-skill:" in path.read_bytes() for path in paths)
                return ("managed-copy" if managed else "disabled-copy"), "info"
        except OSError:
            pass  # Incomplete comparison stays visible as a warning.
    return "duplicate-name", "warning"


_LINK = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\n]+)\)")
_CODE = re.compile(r"\x60((?:\.\./[^/\s\x60]+/|\./)?(?:references|reference)/[^\x60\n]+\.md)\x60")


def _targets(manifest, system):
    """Read literal dependencies declared by a skill, never run or import them."""
    fence = None
    for line in manifest.read_text("utf-8-sig").splitlines():
        marker = re.match(r"^\s*(\x60{3,}|~{3,})", line)
        if marker:
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
            continue
        if fence:
            continue
        links = _LINK.findall(line)
        # System authoring guides include inline examples of hypothetical files.
        if not system:
            links.extend(_CODE.findall(line))
        for link in links:
            link = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", link)
            name = unquote(link.split("#", 1)[0].strip().strip("<>"))
            if not name or any(c in name for c in ":<>?*{}\\") or name.startswith("/"):
                continue
            if name.endswith("/") or not Path(name).suffix:
                continue
            parts = Path(name).parts
            if ".." in parts and (len(parts) < 3 or parts[0] != ".." or ".." in parts[1:]):
                continue
            yield name


def _dependencies(entries, add):
    references = defaultdict(set)
    for entry in entries:
        if entry["status"] in {"unreadable", "cache"}:
            continue
        active = entry["status"] in {"auto", "manual"}
        manifest = Path(entry["path"]).absolute()
        if not manifest.is_file():
            continue
        key = entry.get("key", entry["name"])
        try:
            links = sorted(set(_targets(manifest, entry.get("source") == "system")))
        except (OSError, UnicodeError) as exc:
            add("dependency-scan", key, str(exc), "error")
            continue
        for link in links:
            # Preserve the logical install path across junctions when resolving ../.
            target = Path(os.path.normpath(manifest.parent / link))
            if not active and not link.startswith("../"):
                continue
            if not target.is_file():
                if not active:
                    continue
                add("missing-dependency", key, f"{link} -> {target}", "error")
                continue
            if link.startswith("../"):
                peer = manifest.parent.parent / Path(link).parts[1]
                references[peer.resolve()].add(key if active else f"{key} ({entry['status']})")
                if not active:
                    continue
                physical = manifest.resolve().parent / link
                if not physical.is_file() or not physical.samefile(target):
                    add("link-dependent", key, f"{link} resolves differently via {manifest.resolve().parent}")
            add("dependency", key, str(target), "info")
    return references


def diagnose(entries, rules, roots=()):
    findings = []

    def add(code, subject, detail, severity="warning"):
        findings.append(dict(code=code, subject=subject, detail=detail, severity=severity))

    for issue in rules.get("issues", []):
        add("project-config", rules.get("path") or "PROJECT.md", issue,
            "error" if rules.get("invalid") else "warning")
    references = _dependencies(entries, add)
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            add("root-unavailable", str(root), "Skill directory is unavailable.", "error")
            continue
        for child in sorted(root.iterdir()):
            if child.name.startswith((".", "__")) or not child.is_dir():
                continue
            if not (child / "SKILL.md").is_file():
                users = references.get(child.resolve())
                if users and {f.name for f in child.iterdir()} == {"references"}:
                    add("reference-directory", str(child), "Used by " + ", ".join(sorted(users)), "info")
                else:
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
        if len(group) > 1:
            code, severity = _duplicate(group)
            details = sorted(f"{e['status']} {e['path']}" for e in group)
            add(code, name, " | ".join(details), severity)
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
