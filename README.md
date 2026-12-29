# Codex Project Router

**简体中文** · [English](README.en.md)

给经常切换项目、装了很多 Skills 的人准备的一套中文工作流。每个项目用一份 `PROJECT.md` 记录进度、约束和技能选择，配合只读的 `skill-router` 检查推荐结果。

> “先审查 RTL，不要修复。”
>
> 在审查和修改技能都可用的情况下，示例路由只推荐 `readable-verilog-review`。
>
> “为什么上次用了 $course-lab-report？”
>
> 这是询问上次的选择，示例路由不会据此推荐撰写实验报告。

## 先选你需要的部分

| 文件 | 用途 | 怎么使用 |
| --- | --- | --- |
| [AGENTS.md 规则](templates/AGENTS.md) | 控制任务范围、技能选择和记录更新时机 | 选取需要的段落，合并到已有项目或个人规则 |
| [PROJECT.md 模板](templates/PROJECT.md) | 记录目标、进度、依据和下一步 | 放在独立项目根目录，已有主记录就沿用 |
| [填写示例](examples/PROJECT.md) | 演示教育项目如何限定交付范围 | 查看技能条件、当前证据和未完成项 |
| [skill-router](skills/skill-router/SKILL.md) | 查看技能状态，按任务筛选候选 | 可选，能单独运行 |

只用两份 Markdown 时无需安装 Python。模板放在子目录，便于先读再合并。不要直接覆盖已有的个人规则或项目记录。

## 怎样延续项目

1. **首次维护**时，把常用技能、按需条件和禁用项集中确认一次。没有合适的技能可以留空。
2. **接着做**时，先读对应项目的主记录，核对当前文件，再接手尚未完成的事项。可以直接说“读一下 PROJECT.md，先告诉我上次哪里没验证”。
3. **执行中**按任务大小决定检查范围。要求只审查就保留原件。一次性的偏好只用于当次任务。用户指出问题后，先查原因，再检查相关成果。
4. **阶段结束**时，合并记录实际改动、验证依据和未决事项。旧阶段压缩成摘要，避免把聊天记录、命令输出和私密信息写进去。

这里依靠规则提示助手读取主记录。脚本只解析 `## Skills 配置` 下的技能信息，不会自动维护进度，也不改变模型上下文长度。

## 运行只读路由

需要 Python 3.11+ 和 PyYAML。以下命令从仓库根目录执行，建议先激活独立虚拟环境。

```bash
git clone https://github.com/xianDE1234561/codex-project-router.git
cd codex-project-router
python -m pip install -r requirements.txt
python -B -X utf8 skills/skill-router/scripts/router.py recommend --root skills --project examples/PROJECT.md --task "盘点技能"
```

在没有额外禁用设置时，最后一条命令会列出仓库内的 `skill-router`。去掉 `--root skills` 可检查当前环境。默认从工作目录向上找最近的 `PROJECT.md`，使用其他文件名时显式指定 `--project`。

如需把它作为个人技能使用，将整个 [skills/skill-router](skills/skill-router/) 目录复制到个人技能目录，例如 `~/.codex/skills/skill-router/`。同名目录已经存在时，先比较差异，保留原件。项目中其他示例技能需要另行提供。

在 PowerShell 中也可以这样运行：

```powershell
& ./skills/skill-router/scripts/skill-router.ps1 -Action list
& ./skills/skill-router/scripts/skill-router.ps1 -Action recommend -Project ./examples/PROJECT.md -Task '为什么上次用了 $course-lab-report？'
```

## 推荐结果如何理解

- **显式调用**与提及、引用、举例分开处理。手动技能需要明确调用。全局停用和项目禁用优先排除。
- **项目条件**建议一行写一个技能，名称与大小写以清单为准。核心和按需项影响排序。视频剪辑、双语学习、科研选题和 FPGA 等有专门的匹配规则。添加表格行不会自动生成新规则。
- **适用范围**为中文任务启发式匹配。复杂否定、多目标请求可能误判。结果供人和助手参考，不能作为权限控制，也不保证每个会话都按脚本选择技能。
- **实际状态**可用 `list --live` 请求本机 Codex CLI 的技能清单，需已安装可执行的 Codex CLI。插件缓存、CLI 返回结果和当前对话可见项可能不同。未列出不表示已停用。

## 测试与数据处理

```bash
python -B -X utf8 -m unittest discover -s tests -v
```

[138 条中文样例](tests/cases.json)涵盖正常请求、否定、手动调用、项目差异等。测试使用模拟技能清单和临时项目，另检查项目禁用和不可用状态，不需要登录 Codex。

默认脚本读取本机配置、技能说明、策略及项目记录，不执行候选技能或修改配置。脚本自身不向外部服务发送任务。可选的 `--live` 会启动本机 Codex 服务，网络行为取决于该客户端。安装依赖需要访问配置的软件包源。清单和 JSON 输出可能包含本机路径，分享前请检查。
