# Codex Project Router

[简体中文](README.md) · **English**

Keep one `PROJECT.md` per project to track progress, constraints, and skill choices. When you switch projects or resume a session, start where you left off. The optional read-only `skill-router` handles common English and Chinese requests, explains recommendations, and checks your configuration.

> “Review the RTL first. Don’t fix anything.”
>
> When both review and editing skills are available, the router recommends only `readable-verilog-review`.
>
> “Why did you use $course-lab-report last time?”
>
> The question asks about a past decision, so the router returns no recommendation.

## Installation and setup

| File | Purpose | How to use it |
| --- | --- | --- |
| [AGENTS.en.md](templates/AGENTS.en.md) | Define task scope, skill selection, and when to update the record | Copy as `AGENTS.md` or merge relevant sections into your instructions |
| [PROJECT.en.md](templates/PROJECT.en.md) | Track current status, skills, and key decisions | Copy as `PROJECT.md` in the project root or reuse the existing record |
| [Worked example](examples/PROJECT.en.md) | Prepare a classroom presentation from a handout | See when to use each skill, what has been verified, and what needs approval |
| [skill-router](skills/skill-router/SKILL.md) | List skills, diagnose configuration issues, and recommend candidates | Run independently as needed |

The Markdown templates work without Python. If you already have instructions or a project record, review the templates and merge the relevant sections. Chinese versions are available for [AGENTS.md](templates/AGENTS.md), [PROJECT.md](templates/PROJECT.md), and the [worked example](examples/PROJECT.md).

## Resume project work

```mermaid
flowchart TD
    A[Start or resume a project] --> B[Read current status and skill settings]
    B --> C{Need earlier decisions or evidence?}
    C -->|Yes| D[Check relevant history and files]
    D --> E[Work on the current request]
    C -->|No| E
    E --> F[Update the record at the next milestone]
```

- When setting up a project, confirm core skills, conditions for optional skills, and exclusions together. Leave unused categories empty.
- After an interruption, a new session, or context compaction, check the goal, stage, stopping point, unverified work, next step, and pending decisions. Try “Read PROJECT.md and tell me what still needs verification.”
- At each milestone, record results and evidence. Consolidate duplicates, condense outdated history, and remove temporary requirements when they expire. Skip updates for read-only reviews, one-off requests, and tasks that restrict writes.

`AGENTS.md` guides the assistant in reading and updating the record. The router parses only the skill settings. The record helps restore project context within the model’s existing context window.

## Run the read-only router

Use Python 3.11 or later and PyYAML. Run these commands from the repository root, preferably in a virtual environment.

```bash
git clone https://github.com/xianDE1234561/codex-project-router.git
cd codex-project-router
python -m pip install -r requirements.txt
python -B -X utf8 skills/skill-router/scripts/router.py recommend --root skills --project examples/PROJECT.en.md --task "List installed skills"
```

Unless disabled in your settings, the last command should return the repository’s `skill-router`. Omit `--root skills` to inspect your local environment. The router searches the working directory and its parents for the nearest `PROJECT.md`. Use `--project` for another file. A missing or invalid record supplied explicitly causes an error.

To install the personal skill, copy the entire [skills/skill-router](skills/skill-router/) directory to `~/.codex/skills/skill-router/`. If the directory exists, compare the versions and back it up first. The other example skills require separate installation. With `--root skills`, `doctor` reports missing references to `pdf`, `Presentations`, and `pages:write-page` in the example.

```bash
python -B -X utf8 skills/skill-router/scripts/router.py list
python -B -X utf8 skills/skill-router/scripts/router.py doctor --verbose --project examples/PROJECT.en.md
python -B -X utf8 skills/skill-router/scripts/router.py recommend --project examples/PROJECT.en.md --task "Check handout pages" --explain --json
```

The PowerShell wrapper supports the same operations.

```powershell
& ./skills/skill-router/scripts/skill-router.ps1 -Action list
& ./skills/skill-router/scripts/skill-router.ps1 -Action doctor -Verbose -Project ./examples/PROJECT.en.md -Json
& ./skills/skill-router/scripts/skill-router.ps1 -Action recommend -Project ./examples/PROJECT.en.md -Task 'Why did you use $course-lab-report last time?' -Explain
```

- `list` shows skill status. `doctor` checks for duplicate names, similar descriptions, broken references, conflicts between manual invocation and automatic triggers, missing files, and inventory discrepancies.
- `doctor --json` returns `project`, `checked`, and `findings`. Errors produce exit code 1. Warnings alone produce exit code 0.
- `recommend --explain` gives reasons for recommendations and exclusions. Add `--json` for `recommendations`, `intent`, `project`, `reasons`, and `excluded`. The router uses heuristics. Complex negations and requests with multiple goals can lead to errors. Recommendations are advisory.
- With the Codex CLI installed, use `list --live` or `doctor --live` to query the local inventory. The plugin cache, CLI, and current session may show different skills. A missing entry only tells you it is absent from that inventory.

## Reading diagnostics

`doctor` shows warnings and errors. Add `--verbose` (PowerShell `-Verbose`) to see informational findings, including resolved dependencies. Combine it with `--live` to distinguish the plugin copy reported by your CLI from other cached copies. The same filters apply to JSON. The inventory still includes each path for inspection.

| Finding | Meaning |
| --- | --- |
| Info | Multiple paths to one file with matching status, identical disabled copies, or at most one active copy of the same cached plugin skill |
| Warning | Competing skill names, differing disabled copies, an unexplained missing manifest, or a reference that changes when accessed through a link |
| Error | A missing local file used by an active skill, an invalid skill manifest, or a conflicting live status |

The check reads relative Markdown file links in `SKILL.md` and literal inline paths such as `../shared/references/guide.md`. It skips fenced examples, URLs and inline examples in system guides. A sibling directory containing only `references/` counts as shared documentation when a skill points to an existing file there. Paths and filenames can appear in verbose output.

## Configure skills and triggers

Use `## Skills Configuration` or `## Skills 配置`. The categories are `Core`, `On demand`, `Disabled`, and `Special requirements`. Their Chinese equivalents are 核心, 按需, 项目禁用, and 特殊要求. Match the names and capitalization in the inventory, including plugin namespaces.

| Category | Skill | When to use it | Triggers |
| --- | --- | --- | --- |
| On demand | `pdf` | Check page numbers in the handout | check handout pages, verify handout pages |

Use one row per skill. Multiple skills in a legacy row share its condition by default. The router also recognizes explicitly ordered Chinese descriptions such as “前者……，后者……”. Core and on-demand settings affect ranking. The router has dedicated rules for video editing, bilingual study, research ideas, and FPGA tasks.

The optional fourth column accepts one or more literal phrases separated by ASCII or Chinese commas. Here, “Please check handout pages” can trigger `pdf`. The router distinguishes affirmative requests from mentions, quotations, examples, questions, and negations. Global and project exclusions and explicit opt-outs take precedence. Manual skills still require an explicit request.

## Upgrade and rollback

Before upgrading to v2.1.0, back up your personal skill directory, instructions, and project records. Update the checkout and reinstall dependencies. Replace the entire installed `skill-router` directory because the new CLI imports modules from the same folder. Move each project's current status to the top. Keep existing three-column tables and add triggers as needed. Run `doctor` and check familiar requests with `recommend --explain`.

To roll back, restore the backed-up skill directory and instructions. Save any new progress before merging it into the earlier record format. See the [changelog](CHANGELOG.md) for release details.

## Tests and privacy

```bash
python -B -X utf8 -m unittest discover -s tests -v
```

The [138 Chinese regression cases](tests/cases.json) cover routine requests, negation, manual invocation, and project differences. Additional tests cover English and Chinese intent, configuration parsing, and error handling. Tests use simulated inventories and temporary project files without signing in to Codex. [GitHub Actions](.github/workflows/ci.yml) runs the suite on Python 3.11 and 3.13.

By default, the script reads local settings, skill descriptions, policies, and the project record. It runs no candidate skills, changes no settings, and sends no tasks to external services. The optional `--live` flag starts a local Codex service whose network activity depends on the client. Installing dependencies contacts the configured package source. Check inventory, explanations, and JSON output for local paths and project details before sharing.

Licensed under the [MIT License](LICENSE).
