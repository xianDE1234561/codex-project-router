"""Separate the current request from references, exclusions and later work."""
import re


NAME = r"[a-zA-Z][a-zA-Z0-9_-]*(?::[a-zA-Z][a-zA-Z0-9_-]*)?"
MENTION = re.compile(r"\$(" + NAME + r")|(?<![\w$])(" + NAME + r")(?![\w:-])", re.ASCII)
NEG = r"(?:请勿|勿|不要|不用|不必|不许|不准|不需要|无需|禁止|别|暂不|不再|不)(?:再|去|继续)?\s*"
DENY = NEG + r"|(?:don't|do not|never|without|avoid|no longer|skip)\s+"
USE = r"调用|使用|启用|用|通过|借助|use|invoke|run|with|via"
JOIN = r"(?:和|及|、|或|以及|或者|and|or|,|，)\s*$"
REFERENCE = r"为什么|为何|上次|举例|举个|例子|示例|引用|提到|介绍|解释|什么用|是什么|怎么用|如何使用|是否|能不能用|用过|用法|区别|意思|说明一下|why\b|how\b|what\b|example|mention|last time"
REVIEW = r"检查|审查|复核|审阅|审核|复查|排查|定位|报错|故障|挑错|挑挑错|找问题|有(?:没有|啥|什么|哪些)问题|有啥毛病|有问题|是否符合|还缺什么|看错在哪里|哪里不对|过一眼|review|inspect|check|audit"
OBJECT = r"verilog|rtl|状态机|论文|实验报告|报告|技能|skills?|lab report|paper"
EDIT = r"修改|改|写|修|动|做|润色|生成|安装|操作|查|看|编辑|排版|制作|审|继续|运行|转换|导出|验证|仿真|下载|创建|更新"
PAUSE = r"暂停|停一下|停下|停止|先别动了|先停(?:一停)?|别继续|暂停一下|\b(?:pause|stop|hold off|cancel)\b"
PLAN = (r"只改错别字|只查错别字|先讨论怎么|先只说说.*?思路|(?:只|仅|先)(?>要|给我|给|列个|列|说一下|说说|说明|说|看|做|讨论|讲|解释|分析)*"
        r"(?:一下|个)?(?:思路|方案|计划)|(?:只|就|先只)(?:给|列|写|做)(?:我|个|一份)*[^，。；,\n]*?(?:思路|提纲|大纲|方案|计划)"
        r"|别做文件|不生成文件|(?:only|just)\s+(?:a |an )?(?:plan|outline|proposal)\b")
STAGE = (r"(?:等|待|经|得到|获得|通过|收到|征得|需要|必须|先等)(?:我|你|用户|老师|对方|我的|你的|用户的)?"
         r"(?:确认|同意|点头|批准|审批|授权|回复|反馈|审核|验收|通过|答复)(?:之后|以后|后|再|才|了)?"
         r"|(?:确认|同意|批准|审批|授权|验收|审核|通过|核对完|完成|检查完|审阅完|验证完)(?:之后|以后|后)(?:再|才)?"
         r"|(?:后续|以后|之后|晚点|稍后|下一步|下次|到时候|接下来|然后)再|(?<!不)再(?:做|写|用|改|生成|制作|导出|翻译|检查|排版|审查|修改|转换|下载)"
         r"|\b(?:then|after|once|until|pending)\s+(?:i|we|you|my|your|the|approval|confirmation|review|that|checking|reading|writing|making|creating|approved|confirmed)\b"
         r"|,\s*then\b|\bthen\s+(?:make|write|create|use|generate|build|convert|edit|fix|export|produce)\b")


# A condition at the end governs the action immediately before it. Keep a
# separate earlier step, e.g. "Review the PDF, then make slides only if I approve".
CONDITIONAL = re.compile(
    r"\b(?:only\s+)?(?:if|when|once|after|until|unless)\s+(?:i|we|you)\s+"
    r"(?:approve|agree|confirm|authorize|give (?:my |the )?go-ahead)\b"
    r"|\b(?:only\s+)?(?:after|upon|with|pending)\s+(?:my |our |your )?(?:approval|permission|confirmation|go-ahead)\b"
    r"|\bwait for (?:my |our |your )?(?:approval|permission|confirmation|go-ahead)\b"
    r"|(?:收到|得到|获得|征得|等到|等|未经)(?:我|我的|用户|用户的)?(?:许可|准许|允许|首肯)"
    r"|(?:只有|除非)(?:我|用户)(?:同意|确认|允许|许可|批准)", re.I)


def _current(task):
    """Apply corrections and keep work that is authorized now."""
    correction = (r"我说错了|说错了|算了|我说的是|我的意思是|其实我要的是|而是|实际只|这回"
                  r"|[，,。；;！!]\s*(?:改成|改为|改做|换成|现在|这次改成|恢复执行)"
                  r"|(?:\binstead|\bactually),")
    task = re.split(correction, task, flags=re.I)[-1]
    task = re.sub(r"^(?:不是|不是让你|不是要你)[^，。；,]+[，,]\s*(?:而?是|我要|我想)", "", task)
    task = re.sub(r"^(?:刚才|之前|上次)[^，。；,]*[，,]\s*(?=继续|恢复|重新开始)", "", task)
    task = re.sub(r"^[^，,。；;]+(?:不用了|算了)[，,。；;]", "", task)
    gate = CONDITIONAL.search(task)
    if gate:
        prefix = task[:gate.start()].rstrip()
        if prefix.endswith((",", "，", "。", ";", "；")) or gate[0].startswith("等"):
            task = prefix.rstrip(",，。;；")
        else:
            steps = re.split(r"[，,。；;]\s*(?:then\s+)?|\b(?:and )?then\b", prefix, flags=re.I)
            task = " ".join(steps[:-1])
        if not task.strip():
            return "", "deferred"
    before = re.search(r"^(.+?)(?:之前|以前|前)[，, ]*先(.+)", task)
    if before:
        task = before[2]
    before = re.search(r"\bbefore\s+(?:writing|making|creating|editing|generating|converting|exporting)\b", task, re.I)
    if before:
        task = task[:before.start()]
    task = re.split(STAGE, task, maxsplit=1, flags=re.I)[0].strip(" ，,。；;")
    if re.search(r"还没(?:确认|批准|同意)|尚未(?:确认|批准|同意)|待批准|未经(?:确认|批准)|not yet approved", task, re.I):
        return "", "deferred"
    if not task or re.search(PLAN, task, re.I):
        return "", "deferred"
    # A pause with a named object can coexist with a new, independent task.
    scoped = re.match(r"^(?:先|暂时)?(?:暂停|停止|停下)[^，,。；;]+[，,。；;]\s*(?:先|现在|改为|改成|换成|改做|接着|继续)(.+)", task)
    if scoped:
        task = scoped[1]
        if re.search(REVIEW, task) and not re.search(OBJECT, task):
            task += " " + " ".join(re.findall(OBJECT, scoped[0][:scoped.start(1)], re.I))
    if re.search(PAUSE, task, re.I):
        return "", "paused"
    return task, "request"


def _mentions(clause, explicit, excluded):
    """Treat quoted names as references unless a direct instruction governs them."""
    def unquote(match):
        if re.fullmatch(r"\$?" + NAME, match[1]) and re.search(
                rf"(?:{USE}|{DENY}|{JOIN})\s*$", clause[:match.start()], re.I):
            return match[1]
        return " "

    clause = re.sub(r"(?<![A-Za-z])[\x60“「『\"']([^”」』\"\x60'\n]+)[\x60”」』\"']", unquote, clause)
    parts = []
    last = 0
    mode = None
    for match in MENTION.finditer(clause):
        name = match[1] or match[2]
        prefix = clause[:match.start()].strip()
        suffix = clause[match.end():].strip()
        named = bool(match[1] or "-" in name or ":" in name)
        invoked = re.search(rf"(?:{USE})\s*$", prefix, re.I)
        denied = re.search(rf"(?:{DENY})(?:(?:{USE})\s*)?$", prefix, re.I)
        joined = re.search(JOIN, prefix, re.I)
        if not named and not (denied or joined and mode):
            continue
        if not joined:
            mode = None
        if denied or mode == "excluded":
            excluded.add(name)
            mode = "excluded"
        elif mode == "explicit" or (
            (invoked or not prefix and match[1]) and not re.search(REFERENCE, prefix, re.I)
            and not re.match(r"(?:是|有|能|会|可以|用于|的|被|会不会|要不要|吗|is\b|does\b|can\b)", suffix, re.I)
        ):
            explicit.append(name)
            mode = "explicit"
        elif not named:
            continue
        else:
            mode = "reference"
        parts.append(clause[last:match.start()])
        last = match.end()
    return "".join(parts) + clause[last:]


def _positive(clause, context):
    """Keep a denied action's object only for a separate, affirmative review."""
    parts = re.split(rf"(?=(?:请勿|勿|不要|不用|不必|不许|不准|不需要|无需|禁止|暂不|不再|[别不](?={EDIT})|"
                     r"\b(?:don't|do not|never|without|avoid|no longer|skip)\b))", clause, flags=re.I)
    positive = []
    for part in parts:
        if re.match(DENY, part, re.I):
            context.extend(re.findall(OBJECT, part, re.I))
        else:
            positive.append(part)
    return " ".join(positive)


def parse_intent(task):
    """Return active text, requested skill names, excluded names and the intent code."""
    explicit, excluded, context, positive = [], set(), [], []
    # Normalize typographic apostrophes in contractions while retaining quoted names.
    task = re.sub(r"(?<=[A-Za-z])[’‘](?=[A-Za-z])", "'", task)
    task, reason = _current(task.strip())
    if not task:
        return "", explicit, excluded, reason
    reference = False
    for clause in re.split(r"[，,。；;！!？?\n]+", task):
        clause = clause.strip()
        if not clause:
            continue
        if re.search(r"^(?:举个|举例|示例|例如|引用|文档提到|上次提到|example|for example|quoted)", clause, re.I):
            continue
        if re.search(r"\$|[a-zA-Z]+[-:][a-zA-Z]|(?:不用|别用|不要用|不要使用|禁止使用|do not use|don't use)\s*[`$]?[a-zA-Z]", clause, re.I):
            if re.search(REFERENCE, clause, re.I) and not re.search(rf"(?:{USE})\s*[\x60“「『\"']?\$\w+.*(?:解释|explain)", clause, re.I):
                if not re.search(DENY, clause, re.I):
                    reference = True
                    continue
            clause = _mentions(clause, explicit, excluded)
        positive.append(_positive(clause, context))
    text = " ".join(positive).lower().strip()
    if reference and not text and not explicit:
        return "", [], excluded, "explanation"
    if context and not re.search(OBJECT + r"|pdf|ppt|word|excel|模板", text):
        if re.search(REVIEW + r"|看看有什么|有哪些|盘点|看下|看看|找错", text):
            text += " " + " ".join(context).lower()
    if re.search(r"(?:只|仅|先|帮忙|帮我|请)?(?:查看|看一?下|看看)(?:这份|这篇|我的)?(?:实验报告|论文|报告)", text):
        text = "检查 " + text
    if explicit:
        return text, explicit, excluded, reason
    explain = re.search(r"^(?:请|帮我|先|只|仅|你|我只想知道|我只是想知道|我想知道|就|please\s+|just\s+|only\s+)*(?:解释|讲讲|说明|说说原因|分析原因|为什么|如何|怎么|到底怎么|what\b|why\b|how\b|explain\b)", text)
    if explain or re.search(r"我只是想知道|只想知道.*怎么", text):
        if re.search(r"verilog|rtl|状态机", text) and re.search(r"报错|故障|排查|定位|error|fail", text):
            return "verilog 报错", [], excluded, "explanation"
        return "", [], excluded, "explanation"
    if re.search(REVIEW, text):
        reason = "review"
    if re.search(r"(?:只|仅|先)(?:帮我)?(?:审查|检查|审核|复核|审阅|复查)", text):
        if re.search(r"verilog|rtl|状态机", text) and not re.search(r"报错|故障|排查|定位", text):
            return "检查 rtl", [], excluded, "review"
        if re.search(r"论文|报告", text) and not re.search(r"引文|引用|参考文献|pdf|ppt", text):
            return "检查报告", [], excluded, "review"
    return text, explicit, excluded, reason


def intent(task):
    return parse_intent(task)[:3]


RULES = [
    (r"(?:创建|新建|编写|修改|更新)(?:一个|这个|现有的)?\s*(?:技能|skills?)|\b(?:create|write|update|edit|modify|build) (?:a |the )?(?:new |existing )?skill\b", "skill-creator"),
    (r"安装(?:一个|这个)?\s*(?:技能|skills?)|\binstall (?:a |the )?skill\b", "skill-installer"),
    (r"技能|\bskills?\b|自动调用", "skill-router"),
    (r"开题|研究计划|项目申请书", "researchwrite"),
    (r"文献检索|参考文献核|(?:核对|核验|验证|查证).*(?:参考文献|引文|引用)|文献追踪|引文核验|查找论文|文献筛选", "nature-academic-search"),
    (r"论文下载|下载论文|下载全文|下载文献|download.*(?:paper|article)", "nature-downloader"),
    (r"精读卡|精读笔记|论文卡片|论文.*(?:整理|做成|写成).*笔记", "nature-paper-card"),
    (r"翻译论文|论文翻译|中英对照|全文翻译|翻译这篇|translate.*(?:paper|article|thesis)", "nature-reader"),
    (r"论文.*(?:推导|讲给我听|逐式讲解)|(?:讲懂|讲透|讲解).*论文", "nature-paper-xray"),
    (r"英文.*润色|学术英语|论文中译英", "nature-polishing"),
    (r"本科.*润色|中文论文润色|润色.*(?:中文|本科)|(?:改写|修改).*中文摘要", "undergraduate-prose-polish"),
    (r"论文写作|起草.*论文|写.*论文正文", "nature-writing"),
    (r"统计报告|统计方法小节|图注统计", "nature-statistics"),
    (r"科研图|论文配图", "nature-figure"),
    (r"答辩练习|模拟答辩|答辩追问|答辩评分", "defense-beating-simulator"),
    (r"波形图|wavedrom|waveform", "vlsit-wavedrom-waveform"),
    (r"模块层次图|rtl层次", "vlsit-rtl-hierarchy-diagram"),
    (r"fpga|quartus|vivado|引脚约束", "fpga-development"),
    (r"pdf", "pdf"),
    (r"excel|(?<![a-z])(?:xlsx?|csv|tsv)(?![a-z])|电子表格|表格文件", "Spreadsheets"),
    (r"\bword\b|docx|文档排版", "documents"),
    (r"openai.*文档|codex.*官方", "openai-docs"),
]


def page_target(task):
    if re.search(r"(?:不|不要|别|无需|不需要)(?:再)?(?:用|使用|在|存到|写入|上传到|创建)?\s*(?:chatgpt\s*)?(?:pages|spaces?|在线)|(?:仅|只)(?:保存在|用|写入|写)?本地|(?:写入|保存到|保存在)本地|apple\s+pages", task, re.I):
        return []
    if not re.search(r"\b(?:chatgpt\s+)?(?:pages|spaces)\b|chatgpt\s+space\b|在线协作空间|在线协作页面|在线页面|共享页面", task, re.I | re.ASCII):
        return []
    for pattern, name in [
        (r"定时|周期|计划任务|定期|日程", "manage-schedules"),
        (r"评论|回复讨论", "page-comments"),
        (r"整理|移动|归类|重组", "organize-space"),
        (r"维护|保持更新|自动更新", "maintain-space"),
        (r"新建|撰写|创建|编辑|写入|修改|保存", "write-page"),
    ]:
        if re.search(pattern, task):
            return [name]
    return []


def task_targets(task):
    task = task.lower()
    pages = page_target(task)
    if pages:
        return pages
    if re.search(r"pdf\s*(?:转换?|改成)(?:成|为)?\s*(?:word|docx)|pdf.*\b(?:into|to|as) (?:a )?(?:word|docx)", task):
        return ["documents"]
    if re.search(r"(?:改成|导出|转换?|另存)(?:成|为|到)?\s*pdf|\b(?:to|as|into) (?:a )?pdf", task):
        if not re.search(r"(?:撰写|编写|写一份|生成).*(?:报告|论文)", task):
            return ["pdf"]
    if re.search(r"ppt|幻灯片|演示文稿|powerpoint|\b(?:slides?|slide deck|presentation)\b", task):
        if re.search(r"模板解析|解析.*模板|提取母版|svg|动画检查|交付检查|ppt-master|template|slide master", task):
            return ["ppt-master"]
        if re.search(r"论文|\b(?:paper|article|thesis)\b", task):
            return ["nature-paper2ppt", "Presentations"]
        return ["Presentations"]
    if re.search(r"模拟审稿|同行评审|期刊审稿|peer review|mock review", task):
        return ["nature-reviewer"]
    if re.search(r"中英文标点|中文专项排版|中英文空格", task):
        return ["document-format-skills"]
    if re.search(r"文献检索|参考文献核|(?:核对|核验|验证|查证).*(?:参考文献|引文|引用)|文献追踪|引文核验|查找论文|找几篇.*论文|文献筛选|检索.*论文|\b(?:find|search for|look up) (?:related |research )?papers?\b|(?:verify|check|validate).*(?:references|citations)", task):
        return ["nature-academic-search"]
    if re.search(r"排个版", task):
        return ["documents"]
    if re.search(r"论文|报告|word|docx|\b(?:paper|report|thesis)\b", task):
        if re.search(r"排版|只调格式|格式转换|仅调整格式|\bformat\b", task) and not re.search(r"(?:检查|审查|审阅|复查).*排版", task):
            return ["documents"]
        if re.search(r"论文|报告|\b(?:paper|report|thesis)\b", task) and re.search(REVIEW, task):
            return ["paper-review"]
    if re.search(r"(?:翻译.*(?:报告|论文)|(?:报告|论文).*翻译|translate.*report)", task):
        return ["nature-reader"]
    if re.search(r"实验报告|课程实验成稿|\blab(?:oratory)? report\b", task):
        return ["course-lab-report"]
    if "excel" in task and re.search(r"实时控制|控制已打开|控制打开的|不要操作文件|什么是\s*excel|live control|control (?:the )?open", task):
        return []
    if re.search(r"verilog|rtl|状态机|modelsim|testbench|仿真", task):
        if re.search(r"仿真|验证|modelsim|testbench|对拍|simulate|simulation|verify|test\b", task):
            return ["readable-verilog-verify", "modelsim-headless"] if "modelsim" in task else ["readable-verilog-verify"]
        for pattern, suffix in [
            (r"报错|定位|排查|故障|出错|debug|troubleshoot", "debug"),
            (r"修改|修复|优化|注释|\b(?:fix|edit|modify|refactor|update)\b", "edit"),
            (REVIEW + r"|找错|看下|看看", "review"),
            (r"实现|设计|生成|写|\b(?:implement|design|generate|write|create)\b", "generator"),
        ]:
            if re.search(pattern, task):
                return ["readable-verilog-" + suffix]
        return []
    return [name for pattern, name in RULES if re.search(pattern, task)][:1]
