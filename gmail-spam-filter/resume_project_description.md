**项目名称**：Gmail AI 智能垃圾邮件过滤系统

**项目描述**：本项目是一个基于多层判定架构的 Gmail 全自动垃圾邮件治理系统，核心通过本地 ML 模型（TF-IDF + LogisticRegression，F1=0.9565）实现高精度垃圾邮件识别，并辅以规则引擎（白名单/黑名单/关键词/启发式）进行快速粗筛，形成"规则兜底 + ML 精准判定 + AI 深度分析"三级递进分类管线。系统封装为 Claude Code Skill 指令，集成 Chrome MCP 协议实现浏览器自动化（自动登录、未读邮件提取、删除/星标操作），支持定时触发与单次手动运行，并具备 AI 持续记忆能力——每次运行后自动将判定的垃圾发件人写入黑名单，同一域名累计 3 个发件人触发自动升级为域名级屏蔽。

**技术栈**：Python, scikit-learn, TF-IDF, LogisticRegression, GridSearchCV, Chrome DevTools MCP, Claude Code Skill, Markdown, Bash, Cron

**个人职责**：

- **多层判定引擎设计与实现**：构建五层递进式垃圾过滤管线——第一层白名单保底（永不过滤可信发件人）、第二层黑名单精确匹配（发件人邮箱 + 域名 + 标题正则关键词）、第三层启发式规则（随机字符发件人检测、全大写感叹号识别、空内容/纯图片判定）、第四层本地 ML 模型（TF-IDF 特征提取 + GridSearchCV 对比 MultinomialNB / LogisticRegression / LinearSVM 三模型，择优保存 F1 最高者）、第五层 Claude AI 深度语义分析，实现对不同难度垃圾邮件的分层精准打击，平衡效率与准确率。

- **Chrome MCP 浏览器自动化集成**：通过 Chrome DevTools MCP 协议实现 Gmail 的全自动操作闭环——自动导航至收件箱、JavaScript 注入提取未读邮件列表（发件人/标题/摘要）、逐封执行删除或星标操作并内置 3 秒操作间隔防频率限制、登录态检测与 2FA 安全兜底，将原本需人工逐封处理的繁琐流程压缩为一条指令自动完成。

- **Skill 封装与定时调度**：将完整过滤流程（环境检查 → 浏览器自动化 → 规则+模型判定 → Gmail 清理执行 → 黑名单更新 → 报告生成）封装为单一 Claude Code Skill（SKILL.md），支持 `/gmail-filter` 一键执行或 `cron` 定时每日自动运行，实现"配置一次、每天自动"的零人工介入体验。

- **AI 持续记忆机制**：设计三层记忆持久化架构——黑名单数据层（`data/blacklist.md`，记录发件人/域名/关键词规则，支持 Python `memory_manager.py` 程序化读写）、特征模式库（`data/patterns.md`，区分已确认模式与待确认模式，支持误判记录校准）、AI 上下文记忆（Claude Memory 系统，跨会话保留垃圾邮件发件人认知），实现系统随时间推移越来越精准的持续学习效果。

- **日报自动生成与信息提取**：编写 `report_generator.py` 自动生成结构化 Markdown 日报——包含扫描总数、规则命中/模型判定/可疑标记分类统计、已清理垃圾邮件明细表、待确认可疑邮件列表、重要正常邮件内容摘要（会议邀请、行动项、链接附件识别）、域名分布统计及黑名单更新记录，每次运行后输出完整可回溯的操作审计报告。

- **多模型训练与对比管线**：基于 UCI SMS Spam Collection 数据集搭建 `spam_classifier.py` 训练管线，实现自动下载数据、文本预处理（HTML清洗、URL/邮箱/电话占位符归一化、标点折叠、n-gram 特征工程）、5 折分层交叉验证 GridSearchCV 超参搜索、多指标对比（Accuracy/Precision/Recall/F1/AUC）、最优模型与向量化器双文件持久化（joblib），最终选用 LogisticRegression（saga solver, class_weight=balanced）达到 F1=0.9565。

- **安全约束与容错设计**：单次处理上限 20 封、操作间隔 3 秒防频率限制、15 分钟总超时熔断、可疑邮件仅加星标不自动删除、白名单永不过滤、不打开外部链接、所有删除操作记录可回溯恢复，确保自动化治理的安全性可控。
