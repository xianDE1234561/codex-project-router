# Changelog / 更新记录

## v2.0.0

- Resume from the current status in one project record. Added English templates and a worked example.
- Parse Chinese and English settings, including legacy multi-skill rows and optional literal triggers. An invalid explicit project now stops recommendations.
- Recognize staged requests, exclusions, pauses, corrections and common English tasks.
- Inspect the decision with `recommend --explain` and check inventory and project consistency with `doctor`. The default JSON list format is preserved.
- Added regression tests, a three-platform CI workflow, an issue template and the MIT license.

单份记录优先读取当前状态。支持双语配置、旧表多技能、项目触发短语及分阶段请求。指定的项目配置无效时停止推荐。新增推荐解释、只读诊断、跨平台持续集成、反馈模板和 MIT 许可。

### Upgrade / 升级

Back up the installed directory and replace the **entire** `skills/skill-router` folder. The CLI now imports sibling modules. Merge the relevant template sections into your existing rules. Roll back by restoring the saved directory and rules together.

先备份已安装的技能目录与规则，再整体替换 `skills/skill-router`。新版命令行依赖同目录的多个模块。按需合并模板，回退时一并还原目录与规则。

## Initial release · 13820ec

Chinese workflow, read-only skill inventory, 138 routing examples and bilingual instructions.

中文项目工作流、只读技能清单、138 条路由样例及双语说明。
