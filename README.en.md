# Codex Project Router

[简体中文](README.md) · **English**

If you switch between projects and have many Codex skills installed, this workflow helps you pick up where you left off. Keep one `PROJECT.md` per project to track progress, constraints, and skill choices. Use the read-only `skill-router` to see which skills fit the current task.

The workflow and routing rules are designed for Chinese prompts. The examples below show the original prompts alongside their English translations.

> 先审查 RTL，不要修复。
>
> “Review the RTL first. Don’t fix anything.”
>
> When both review and editing skills are available, the router recommends only `readable-verilog-review`.

> 为什么上次用了 $course-lab-report？
>
> “Why did you use $course-lab-report last time?”
>
> The user is asking about a past decision. The router returns no recommendation.

## Choose what you need

| File | Purpose | How to use it |
| --- | --- | --- |
| [AGENTS.md instructions](templates/AGENTS.md) | Define task scope, skill selection, and when to update the project record | Merge the relevant sections into your existing project or personal instructions |
| [PROJECT.md template](templates/PROJECT.md) | Track goals, progress, evidence, and next steps | Place it in the project root or reuse your existing project record |
| [Worked example](examples/PROJECT.md) | Show how a course project defines its deliverables | See when to use each skill, what has been verified, and what remains open |
| [skill-router](skills/skill-router/SKILL.md) | Inspect skill status and find candidates for a task | Run it independently when you need a recommendation |

The templates and worked example are in Chinese. You can use the two Markdown templates without installing Python. Review the templates before merging them into your existing files.

## Pick up where you left off

1. **Set up the project.** Agree on core skills, when to use optional skills, and which skills to exclude. Leave any category empty if it has no suitable skills.
2. **Resume work.** Read the project record and check the current files before continuing. You can ask “读一下 PROJECT.md，先告诉我上次哪里没验证” (“Read PROJECT.md and tell me what still needs verification”).
3. **Match the checks to the task.** Keep the original files intact for review-only requests. Apply one-off preferences to the current task. When the user points out a problem, identify the cause and check other work affected by it.
4. **Update the record at the end of each stage.** Summarize changes, verification results, and open questions. Condense older entries and omit full chat transcripts, command logs, and private information.

The instructions guide the assistant to read the project record. The script reads only the skill settings under `## Skills 配置`. It leaves progress updates to the assistant and has no effect on the model’s context window.

## Run the read-only router

You need Python 3.11 or later and PyYAML. Run these commands from the repository root, preferably in a virtual environment.

```bash
git clone https://github.com/xianDE1234561/codex-project-router.git
cd codex-project-router
python -m pip install -r requirements.txt
python -B -X utf8 skills/skill-router/scripts/router.py recommend --root skills --project examples/PROJECT.md --task "盘点技能"
```

The prompt means “List the installed skills.” Unless your settings disable it, the last command should return the repository’s `skill-router`. Omit `--root skills` to inspect your local environment. By default, the router searches the working directory and then its parents for the nearest `PROJECT.md`. Use `--project` to specify a different file.

To install the router as a personal skill, copy the entire [skills/skill-router](skills/skill-router/) directory to your personal skills directory, for example `~/.codex/skills/skill-router/`. If that directory already exists, compare the versions and keep a backup. The other skills in the examples require separate installation.

In PowerShell, you can list skills and try the question about a previous skill choice.

```powershell
& ./skills/skill-router/scripts/skill-router.ps1 -Action list
& ./skills/skill-router/scripts/skill-router.ps1 -Action recommend -Project ./examples/PROJECT.md -Task '为什么上次用了 $course-lab-report？'
```

## Interpret the recommendations

- **Explicit requests.** The router distinguishes requests to use a skill from mentions, quotations, and examples. Manual skills require an explicit request. Global and project exclusions take precedence.
- **Project settings.** Use one row per skill and match the spelling and capitalization in the inventory. Core and optional skills affect ranking. The router has specific matching rules for video editing, bilingual learning, research ideas, and FPGA work. Adding a row alone does not create a new matching rule.
- **Scope.** The router uses heuristics for Chinese prompts. Complex negations and requests with multiple goals can lead to errors. Recommendations are advisory. They cannot enforce permissions or guarantee which skills a session will use.
- **Live status.** Run `list --live` with the Codex CLI installed to query its skill inventory. The plugin cache, CLI inventory, and skills visible in the current conversation can differ. A missing entry alone does not establish that a skill is disabled.

## Tests and data handling

```bash
python -B -X utf8 -m unittest discover -s tests -v
```

The [138 Chinese test cases](tests/cases.json) cover routine requests, negation, manual invocation, and differences between projects. The tests use a simulated inventory and temporary project files. They also check project exclusions and unavailable skills. You can run them without signing in to Codex.

By default, the script reads local settings, skill descriptions, policies, and the project record. It runs no candidate skills, changes no settings, and sends no tasks to external services. The optional `--live` flag starts a local Codex service whose network activity depends on the client. Installing dependencies requires access to your configured package source. Check inventory and JSON output for local paths before sharing them.
