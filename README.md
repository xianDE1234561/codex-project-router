# Codex Project Router

**简体中文** · [English](README.en.md)

每个项目用一份 `PROJECT.md` 记录进度、约束和技能选择。切换项目或恢复会话时，先看上次停在哪里，再按任务选择技能。可选的只读工具 `skill-router` 支持常见中英文请求，能解释推荐理由和检查配置。

> “先审查 RTL，不要修复。”
>
> 审查和修改技能都可用时，路由只推荐 `readable-verilog-review`。
>
> “为什么上次用了 $course-lab-report？”
>
> 这句话询问以往的选择，路由不会据此推荐撰写实验报告。

## 安装与使用

| 文件 | 用途 | 使用方法 |
| --- | --- | --- |
| [AGENTS.md 规则](templates/AGENTS.md) | 约定任务范围、技能选择和更新时机 | 将需要的段落合并到项目或个人规则 |
| [PROJECT.md 模板](templates/PROJECT.md) | 记录当前状态、技能和关键决定 | 放在独立项目根目录，已有主记录就沿用 |
| [填写示例](examples/PROJECT.md) | 课堂演示与讲义 | 查看技能条件、验证依据和待确认事项 |
| [skill-router](skills/skill-router/SKILL.md) | 盘点技能、诊断配置、推荐候选 | 可单独运行 |

只使用两份 Markdown 模板时无需 Python。英文模板 [AGENTS.en.md](templates/AGENTS.en.md) 和 [PROJECT.en.md](templates/PROJECT.en.md) 复制到项目后分别命名为 `AGENTS.md` 和 `PROJECT.md`。已有同名文件时先合并内容。

## 恢复项目进度

```mermaid
flowchart TD
    A[进入或恢复项目] --> B[读当前状态和技能配置]
    B --> C{需要核实旧决定或证据吗}
    C -->|需要| D[查相关历史和文件]
    D --> E[按当前请求处理任务]
    C -->|无需| E
    E --> F[阶段结束时更新主记录]
```

- 首次维护时集中确认核心、按需和禁用技能。没有适用项的类别可以留空。
- 中断、换会话或上下文压缩后，先核对目标、阶段、上次停点、未验证事项、下一步和需确认事项。可以直接说“读一下 PROJECT.md，先告诉我上次哪里没验证”。
- 阶段结束时写明实际结果和依据，合并重复项，压缩过期历史。临时要求到期后移出当前状态。只读审阅、一次性任务和限制写入时跳过记录更新。

`AGENTS.md` 指导助手读取和维护记录。路由脚本只解析技能配置。恢复进度依靠主记录，模型上下文长度由运行环境决定。

## 运行只读路由

需要 Python 3.11+ 和 PyYAML。建议在独立虚拟环境中从仓库根目录运行。

```bash
git clone https://github.com/xianDE1234561/codex-project-router.git
cd codex-project-router
python -m pip install -r requirements.txt
python -B -X utf8 skills/skill-router/scripts/router.py recommend --root skills --project examples/PROJECT.md --task "盘点技能"
```

没有额外禁用设置时，最后一条命令会列出仓库内的 `skill-router`。去掉 `--root skills` 可检查当前环境。默认从工作目录向上查找最近的 `PROJECT.md`。其他记录用 `--project` 指定，显式指定的记录缺失或无效时报错。

个人安装时，将整个 [skills/skill-router](skills/skill-router/) 目录复制到 `~/.codex/skills/skill-router/`。同名目录已存在时先比较差异并备份。示例中的其他技能需要另行提供。只检查仓库内的 `skills` 时，`doctor` 会提示找不到 `pdf`、`Presentations` 和 `pages:write-page`。

```bash
python -B -X utf8 skills/skill-router/scripts/router.py list
python -B -X utf8 skills/skill-router/scripts/router.py doctor --verbose --project examples/PROJECT.md
python -B -X utf8 skills/skill-router/scripts/router.py recommend --project examples/PROJECT.md --task "核对讲义页码" --explain --json
```

PowerShell 也支持这些操作。

```powershell
& ./skills/skill-router/scripts/skill-router.ps1 -Action list
& ./skills/skill-router/scripts/skill-router.ps1 -Action doctor -Verbose -Project ./examples/PROJECT.md -Json
& ./skills/skill-router/scripts/skill-router.ps1 -Action recommend -Project ./examples/PROJECT.md -Task '为什么上次用了 $course-lab-report？' -Explain
```

- `list` 显示技能状态。`doctor` 检查同名技能、相似描述、失效引用、手动调用与自动触发冲突、缺失文件和清单差异。
- `doctor --json` 输出 `project`、`checked` 和 `findings`。有错误时退出码为 1，只有警告时为 0。
- `recommend --explain` 说明推荐或排除的理由。加上 `--json` 可查看 `recommendations`、`intent`、`project`、`reasons` 和 `excluded`。复杂否定和多目标请求可能误判。结果仅供参考，实际调用由当前会话决定。
- 安装 Codex CLI 后可用 `list --live` 或 `doctor --live` 查询本机清单。插件缓存、CLI 与当前会话的可见技能可能不同。未列出仅表示该清单没有此项。

## 如何看诊断结果

默认只显示警告和错误。用 `doctor --verbose`（PowerShell 用 `-Action doctor -Verbose`）查看信息项及依赖路径。加 `--live` 可区分本机 CLI 列出的插件副本和其他缓存。JSON 遵循同样的过滤规则，完整清单保留各个入口。

| 级别 | 常见情况 |
| --- | --- |
| 信息 | 同状态的多个入口指向同一文件、内容相同且全部停用的副本、同一插件技能至多一个副本可用 |
| 警告 | 同名技能竞争、已停用副本出现内容差异、未知目录缺少说明、链接路径与实际目录的引用结果不同 |
| 错误 | 可用技能依赖的本地文件缺失、技能说明格式错误、实际清单和停用设置冲突 |

检查范围包括 `SKILL.md` 的相对 Markdown 文件链接，以及 `../shared/references/guide.md` 等行内参考路径。跳过围栏代码示例、网址和系统指南的行内示例。仅含 `references/` 的同级目录有真实文件被引用时，会识别为共享资料。详细结果可能包含本机路径。

## 配置技能与触发短语

使用 `## Skills 配置` 或 `## Skills Configuration`。类别分别为核心、按需、项目禁用、特殊要求，英文对应 `Core`、`On demand`、`Disabled`、`Special requirements`。技能名称和大小写以清单为准，插件技能保留命名空间。

| 类别 | 技能 | 使用条件 | 触发短语 |
| --- | --- | --- | --- |
| 按需 | `pdf` | 核对讲义页码 | 核对讲义页码，检查讲义页码 |

每行写一个技能。旧表中同一行的多个技能默认共用条件，按“前者……，后者……”明确区分时分别读取。核心与按需影响排序，视频剪辑、双语学习、科研选题和 FPGA 等任务有专门规则。

第四列可选，用中文或英文逗号分隔一个或多个字面量短语。上例中“请核对讲义页码”可触发 `pdf`。提及、引用、举例、询问和否定要结合语境判断。项目禁用、全局停用和请求中的排除条件优先，手动技能仍需明确调用。

## 升级与回退

升级到 v2.1.0 前备份个人技能目录、规则和项目记录。更新仓库后重新安装依赖，整体替换已安装的 `skill-router` 目录，新版脚本会导入同目录的模块。逐项目把当前状态移到开头，保留原有三列表格，按需添加触发短语。用 `doctor` 检查配置，再用 `recommend --explain` 复核常用请求。

回退时恢复备份中的技能目录和规则。先保存升级后的进度，再将新增记录合并回旧格式。版本变更见 [CHANGELOG.md](CHANGELOG.md)。

## 测试与隐私

```bash
python -B -X utf8 -m unittest discover -s tests -v
```

[138 条中文回归样例](tests/cases.json)覆盖日常请求、否定、手动调用和项目差异。新增测试覆盖中英文意图、配置解析和异常处理。测试使用模拟清单和临时项目，无需登录 Codex。[GitHub Actions](.github/workflows/ci.yml) 在 Python 3.11 和 3.13 上运行同一套测试。

脚本默认读取本地配置、技能说明、策略和项目记录。它不会执行候选技能、修改配置或向外部服务发送任务。`--live` 会启动本机 Codex 服务，网络行为取决于客户端。依赖安装会访问配置的软件包源。分享清单、解释或 JSON 输出前，检查本机路径和项目内容。

项目采用 [MIT 许可证](LICENSE)。
