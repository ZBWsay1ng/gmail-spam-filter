# Gmail AI Spam Filter

Chrome 自动化获取邮件 -> 规则引擎粗筛 -> 本地 AI 模型精准判定 -> 自动清理 -> 日报 + AI记忆。

**所有判定在本地完成，邮件内容不出你的电脑。AI 会记住每个拉黑的发件人。**

## 架构

```
用户: "每天清理垃圾邮件"
         |
         v
Claude Code (AI 总控) + SKILL.md
    |                |
    v                v
Chrome MCP        Python Scripts
(浏览器自动化)     (ML模型 + 规则引擎)
    |                |
    v                v
Gmail 操作         email_processor.py
(读/删/星标)       report_generator.py
                   memory_manager.py
```

## 项目结构

```
gmail-spam-filter/
├── SKILL.md                <- CC Skill 总控指令
├── .mcp.json               <- Chrome DevTools MCP 配置
├── spam_classifier.py      <- 本地分类器 (训练+预测)
├── predict_email.py        <- 预测包装脚本
├── email_processor.py      <- 规则引擎 + ML 判定管线
├── report_generator.py     <- Markdown 日报生成
├── memory_manager.py       <- 数据文件管理
├── data/
│   ├── blacklist.md        <- 黑名单 (AI自动维护)
│   ├── patterns.md         <- 垃圾特征模式库
│   └── whitelist.md        <- 白名单
├── model/                  <- 训练好的模型
└── reports/                <- 每日报告
```

## 快速开始

### 1. 环境准备

```bash
pip install pandas scikit-learn joblib
```

### 2. 训练模型

```bash
cd gmail-spam-filter
python spam_classifier.py train
```

模型会对比 MultinomialNB / LogisticRegression / LinearSVM，选 F1 最高的保存。

### 3. 配置 Chrome MCP

**启动 Chrome 调试端口（一次性）：**
```
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
```

如果 Chrome 已在运行，关闭后重新用上述命令启动。首次在 Chrome 中登录 Gmail，后续 MCP 会自动保留登录态。

**安装 MCP 服务器：**
```bash
claude mcp add chrome-devtools --scope project npx chrome-devtools-mcp@latest
```

重启 Claude Code 后，输入 `/mcp` 确认出现 `chrome-devtools (29 tools)`。

### 4. 运行

在 Claude Code 中输入：
```
每天清理垃圾邮件
```

或直接调用 SKILL：
```
/gmail-filter
```

### 5. 定时运行

```
/loop 1440m /gmail-filter
```

每天自动运行一次。

## 判定流程

```
未读邮件
    |
    v
白名单? ----是--> 保留
    |否
    v
黑名单/关键词/启发式? ----是--> 删除 (SPAM_RULE)
    |否
    v
本地 ML 模型 predict
    |
    +--> SPAM 高置信 (>=85%) --> 删除 (SPAM_MODEL)
    +--> NOT_SPAM 高置信 (>=85%) --> 保留 (NORMAL)
    +--> 低置信 --> 加星标 (SUSPICIOUS)
    |
    v
更新黑名单 + 域名自动升级 + 生成日报 + AI记忆
```

## 判定引擎

| 层级 | 引擎 | 说明 |
|------|------|------|
| 第一层 | 白名单 | 精确匹配，永不过滤 |
| 第二层 | 黑名单 | 发件人+域名+关键词匹配 |
| 第三层 | 启发式规则 | 随机发件人、全大写感叹号、空内容等 |
| 第四层 | 本地 ML | TF-IDF + LogisticRegression (F1=0.9565) |

## AI 记忆功能

- 每次判定为垃圾的陌生发件人 -> 自动写入黑名单 + CC memory
- 同一域名 >=3 个垃圾发件人 -> 自动域名黑名单
- 每次运行后 AI 会"记住"新发现的垃圾模式
- 误判反馈会被记录用于校准

## 自定义规则

编辑 `data/whitelist.md` 添加永不过滤的发件人：
```
boss@company.com | 老板
notifications@github.com | GitHub通知
```

编辑 `data/blacklist.md` 手动添加黑名单：
```
## 发件人黑名单
spam@example.com | 2026-05-16 | manual | 天天广告

## 域名黑名单
@fakestore-xyz.com | 2026-05-16 | manual | 钓鱼域名

## 标题关键词
/恭喜.*中奖/ | 2026-05-16 | 诈骗关键词
```

## 注意事项

- 模型基于英文短信数据集训练，对中文邮件需换中文数据集
- 可疑邮件只加星标不删除
- 白名单发件人永不过滤
- 所有删除操作有日志可回溯
- 需要 Chrome 保持开启（带调试端口）
