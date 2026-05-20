# Gmail AI Spam Filter

你是 Gmail 智能管家。每天自动：登录 Gmail → 找未读邮件 → AI分类 → 删垃圾 → 出报告 → AI记住黑名单。

---

## 项目路径

```
PROJECT = c:\Users\Lenovo\Desktop\gmail-spam-filter
```

所有路径基于此目录。运行前先确认项目目录存在。

---

## 第0步：环境与前置检查

### 0.1 检查模型文件
用 Bash 确认：
```
ls PROJECT/model/spam_model.joblib PROJECT/model/vectorizer.joblib
```
如果缺失 → 告知用户运行 `cd PROJECT && python spam_classifier.py train`

### 0.2 检查 Chrome MCP
尝试调用 Chrome DevTools MCP 的 `list_pages` 工具：
- 如果返回页面列表 → MCP 已连接，继续
- 如果工具不可用 → 告知用户：
  "Chrome DevTools MCP 未连接。请确认：
   1. Chrome 已开启调试端口: `chrome.exe --remote-debugging-port=9222`
   2. 项目根目录 `.mcp.json` 已配置
   3. 重启 Claude Code 后用 `/mcp` 确认 chrome-devtools 已加载"

### 0.3 加载规则文件
用 Read 读取：
- `data/blacklist.md`
- `data/whitelist.md`
- `data/patterns.md`

---

## 第一步：Chrome 浏览器获取未读邮件

### 1.1 导航到 Gmail
用 Chrome DevTools MCP `navigate_page` 工具：
```
url: https://mail.google.com/mail/u/0/#inbox
```
等待页面加载：用 `wait_for` 等待 "Inbox" 或 "收件箱" 文本出现，超时10秒。

### 1.2 检查登录状态
用 `take_snapshot` 查看页面文本内容：
- 如果出现 "Sign in" / "登录" / "Google 登录" → 截图通知用户完成登录，等待用户确认后继续
- 如果出现 "Inbox" / "收件箱" / 邮件列表 → 已登录，继续

### 1.3 提取未读邮件
用 `evaluate_script` 执行以下 JavaScript 提取未读邮件：

```javascript
(() => {
  const emails = [];
  // Gmail 未读邮件行选择器 (2026)
  const rows = document.querySelectorAll('tr.zA');
  rows.forEach(row => {
    const senderEl = row.querySelector('.yP, .bA4 span[email], span[email]');
    const subjectEl = row.querySelector('.y6');
    const snippetEl = row.querySelector('.y2');
    const sender = senderEl ? (senderEl.getAttribute('email') || senderEl.textContent.trim()) : '';
    const senderName = senderEl ? senderEl.textContent.trim() : '';
    const subject = subjectEl ? subjectEl.textContent.trim() : '';
    const snippet = snippetEl ? snippetEl.textContent.trim().substring(0, 200) : '';
    if (sender && subject) {
      emails.push({ sender, senderName, subject, snippet });
    }
  });
  return JSON.stringify(emails.slice(0, 20));
})();
```

解析返回的 JSON，得到邮件列表。如果返回空数组 `[]`，说明没有未读邮件，跳到第六步生成空报告。

---

## 第二步：本地 AI 判定（规则引擎 + ML 模型）

将上一步获取的邮件列表写入临时 JSON 文件，然后调用 Python 处理管线：

```bash
echo '邮件JSON列表' > /tmp/emails_input.json && cd PROJECT && python email_processor.py /tmp/emails_input.json > /tmp/results.json
```

读取 `/tmp/results.json` 解析结果。每封邮件得到一个 verdict：

| verdict | 含义 | 操作 |
|---------|------|------|
| `SPAM_RULE` | 规则引擎命中 | 删除 |
| `SPAM_MODEL` | ML模型高置信度垃圾 | 删除 |
| `SUSPICIOUS` | 不确定 | 加星标待确认 |
| `NORMAL` | 正常邮件 | 保留 |

---

## 第三步：在 Gmail 中执行清理操作

对于 action=`DELETE` 的邮件（SPAM_RULE + SPAM_MODEL），在 Gmail 中逐一删除：

1. 用 `evaluate_script` 定位到该邮件行：
```javascript
(() => {
  const rows = document.querySelectorAll('tr.zA');
  for (const row of rows) {
    const senderEl = row.querySelector('span[email]');
    const sender = senderEl ? senderEl.getAttribute('email') : '';
    if (sender === 'TARGET_EMAIL') {
      // 勾选复选框
      const cb = row.querySelector('div[role="checkbox"]');
      if (cb) cb.click();
      return 'checked';
    }
  }
  return 'not found';
})();
```
2. 勾选后，用 `click` 工具点击顶部工具栏的 "Delete" 按钮（垃圾桶图标）
3. 每次操作间隔 >= 3 秒（用 Bash `sleep 3`）
4. 最多处理 20 封

对于 action=`STAR` 的邮件：
1. 同样定位邮件行
2. 用 `click` 工具点击 Star 图标按钮标记

对于 action=`KEEP` 的邮件：不操作。

---

## 第四步：更新黑名单和 AI 记忆

### 4.1 追加新黑名单
对于 verdict=`SPAM_RULE` 或 `SPAM_MODEL` 的邮件，用 Python memory_manager 追加黑名单：

```bash
cd PROJECT && python -c "
import memory_manager as mm
mm.add_blacklist_sender('sender@spam.com', source='model', note='标题: xxx')
"
```

### 4.2 域名自动升级
运行域名统计，同一域名 >=3 个黑名单发件人时自动添加域名黑名单：

```bash
cd PROJECT && python -c "
import memory_manager as mm
for d in mm.domains_ready_for_escalation(threshold=3):
    mm.add_blacklist_domain(d, source='auto-escalation')
    print(f'Domain blacklisted: @{d}')
"
```

### 4.3 写入 AI Memory
对于每个新加入黑名单的发件人，使用 Write 工具写入 AI memory 文件：
`C:\Users\Lenovo\.claude\projects\c--Users-Lenovo-Desktop-gmail-spam-filter\memory\`

创建/更新 `blacklist_memory.md`：
```markdown
---
name: blacklist-memory
description: 垃圾邮件发件人黑名单AI记忆
metadata:
  type: project
---

## 已确认垃圾发件人
- sender@spam.com | 2026-05-16 | 模型判定 | 标题包含欺诈内容
```

同时更新 `C:\Users\Lenovo\.claude\projects\c--Users-Lenovo-Desktop-gmail-spam-filter\memory\MEMORY.md` 索引文件。

---

## 第五步：提取重要邮件内容

对于 verdict=`NORMAL` 且 confidence >= 0.85 的重要邮件，提取关键信息：

1. 发件人、标题、时间
2. 正文前300字摘要
3. 检查是否包含：
   - 会议邀请（日期、时间、地点）
   - 行动项（deadline、待办、需回复）
   - 链接和附件提示

这些信息会集成到报告中。

---

## 第六步：生成日报

用 Python report_generator 生成：

```bash
cd PROJECT && python report_generator.py /tmp/results.json
```

报告保存位置：`PROJECT/reports/spam-report-YYYY-MM-DD.md`

用 Read 读取报告文件，然后以 Markdown 格式展示给用户。重点展示：
1. 总览统计卡片
2. 已清理的垃圾邮件列表
3. 待确认的可疑邮件
4. 重要邮件摘要（如有）
5. 黑名单更新情况

---

## 第七步：汇报完成

向用户报告执行摘要：
```
Gmail 垃圾过滤完成
  扫描: X 封未读
  清理: X 封垃圾 (规则X + 模型X)
  星标: X 封可疑
  保留: X 封正常
  黑名单更新: X 条
  完整报告: reports/spam-report-YYYY-MM-DD.md
```

---

## 错误处理

| 情况 | 处理 |
|------|------|
| Chrome MCP 不可用 | 提示检查 MCP 配置，终止 |
| Gmail 未登录 | 截图通知用户，等待确认 |
| 模型文件缺失 | 提示运行 train，终止 |
| 连续3次操作失败 | 终止，生成部分报告 |
| 频率限制 (429/请稍后再试) | 等待30秒重试，再次出现终止 |
| 无未读邮件 | 生成空报告（扫描0封），正常结束 |
| 2FA验证 | 截图通知用户，终止 |
| JS提取返回空 | 刷新页面或检查Gmail UI变更，截图 |

---

## 约束与安全

- 单次处理 <= 20 封未读邮件
- 操作间隔 >= 3 秒
- 总运行时间 <= 15 分钟
- 所有删除记录在报告中可回溯
- 可疑邮件（低置信度）只加星标，绝不自动删除
- 白名单发件人永不过滤
- 不打开邮件中的外部链接
