---
name: skill-router
description: 审核技能安装状态、排查误调用、按当前项目和交付目标选择最少的适用技能。用于明确要求技能盘点、配置检查或选择建议。
---

# 技能选择

先读本项目主记录，按用户当次目标和限制选择最少的适用技能。暂停就停止。只审查、解释或给方案时不转入修改。区分明确调用、否定、引用、举例和询问。只有明确要求使用时才选手动技能。项目禁用和全局停用项始终排除。

结合核心与按需项的触发条件、技能描述和交付物判断。条件不符时不强选，必要时临时补充项目外技能。脚本只给候选，未命中时仍按语义判断。多项目不混用配置，局部任务不联动整套流程。

## 只读检查

在项目目录运行以下命令，路径指向本技能实际安装位置。需要 Python 3.11+ 和 PyYAML，PowerShell 负责转发参数。

```powershell
& "$HOME/.codex/skills/skill-router/scripts/skill-router.ps1" -Action list
& "$HOME/.codex/skills/skill-router/scripts/skill-router.ps1" -Action recommend -Task "用 ModelSim 验证 Verilog 状态机"
```

用 `-Project` 指明主记录。list 逐项显示配置、实测和会话状态，recommend 只推荐可用候选。插件名含命名空间，按实际路径区分同名副本。用 `-Live` 查询本机 Codex 的 skills/list。可用 `-SessionPaths` 传入本轮完整可见清单的 SKILL.md 路径数组。缺少清单时会话状态为 unknown，直接与本轮清单核对。unlisted 只表示未列出。short-off 是旧短名称停用意图。conflict、unverified、停用和仅缓存的入口不参与推荐。配置停用却仍可见时，遵守停用意图并报告差异。

调整配置是单独的授权动作。先核对目标、作用域和备份，按用户批准清单定点操作。共享库、系统及插件按对应管理方式处理。更改后刷新清单，核对实际状态。脚本只提供只读查询。
