---
name: skill-router
description: 审核技能安装状态、排查误调用、按当前项目和交付目标选择最少的适用技能。用于明确要求技能盘点、配置检查或选择建议。Inspect skill availability and explain recommendations for the current project.
---

# 技能选择

先读本项目主记录的当前状态与技能配置，按用户当次目标和限制选择最少的适用技能。暂停就停止。只审查、解释或给方案时不转入修改。区分明确调用、否定、引用、举例和询问。只有明确要求使用时才选手动技能。项目禁用和全局停用项始终排除。

只处理当下获准的阶段，确认后再做的任务留待确认。结合核心与按需项的触发条件、技能描述和交付物判断。条件不符时不强选，必要时临时补充项目外技能。脚本只给候选，未命中时仍按语义判断。多项目不混用配置，局部任务不联动整套流程。

## 只读检查

在项目目录运行以下命令，路径指向本技能实际安装位置。需要 Python 3.11+ 和 PyYAML，PowerShell 负责转发参数。

```powershell
& "$HOME/.codex/skills/skill-router/scripts/skill-router.ps1" -Action list
& "$HOME/.codex/skills/skill-router/scripts/skill-router.ps1" -Action doctor -Project ./PROJECT.md
& "$HOME/.codex/skills/skill-router/scripts/skill-router.ps1" -Action recommend -Task "用 ModelSim 验证 Verilog 状态机" -Explain
```

用 `-Project` 指明主记录。路径或格式错误时检查诊断，避免丢失项目禁用项。doctor 默认显示警告和错误。加 `-Verbose` 查看同源链接、停用副本、插件来源和共享资料依赖。用 `-Live` 核实可用副本。遇到相对路径差异时，分别检查安装入口和真实目录，确认依赖后再处理。推荐理由用 `-Explain`，自动化解析用 `-Json`。支持中英文请求及模板，第四列可填逗号分隔的字面触发短语。

list 逐项显示配置、实测和会话状态，recommend 只推荐可用候选。插件名含命名空间，按实际路径区分同名副本。用 `-Live` 查询本机 Codex 的 skills/list。可用 `-SessionPaths` 传入本轮完整可见清单的 SKILL.md 路径数组。缺少清单时会话状态为 unknown，直接与本轮清单核对。unlisted 只表示未列出。short-off 是旧短名称停用意图。conflict、unverified、停用和仅缓存的入口不参与推荐。配置停用却仍可见时，遵守停用意图并报告差异。

调整配置是单独的授权动作。先核对目标、作用域和备份，按用户批准清单定点操作。共享库、系统及插件按对应管理方式处理。更改后刷新清单，核对实际状态。脚本只提供只读查询。
