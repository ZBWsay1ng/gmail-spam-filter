# 垃圾邮件过滤日报

**运行时间**：2026-05-16 20:24
**判定引擎**：规则引擎 + 本地 scikit-learn (LogisticRegression F1=0.9565)

---

## 总览

| 指标 | 数值 |
|------|------|
| 扫描邮件总数 | 6 |
| 规则命中 (黑名单/关键词/启发式) | 2 |
| 模型判定垃圾 (>=85%置信) | 0 |
| 可疑标记 (待确认) | 3 |
| 保留正常 | 1 |

**操作统计**：删除 2 封 | 加星标 3 封 | 保留 1 封

---

## 已清理垃圾邮件

| 发件人 | 标题 | 判定方式 | 置信度 | 原因 |
|--------|------|----------|--------|------|
| winner@lotto-fake.com | CONGRATULATIONS!!! YOU WON $5,000,000 | heuristic | 1.00 | all-caps subject with excessive exclamat |
| a7f3d2x9@random-mail.xyz | CHEAP MEDS!!! BUY NOW!!! | heuristic | 1.00 | all-caps subject with excessive exclamat |

---

## 待确认邮件

| 发件人 | 标题 | 判定方式 | 置信度 | 原因 |
|--------|------|----------|--------|------|
| notifications@github.com | [repo] New pull request #42 | model | 0.53 | ML uncertain spam (conf=0.5257) |
| newsletter@medium.com | Weekly digest: top stories for you | model | 0.52 | ML uncertain spam (conf=0.5213) |
| phish@bank0famerica.com | URGENT: Your account has been suspended | model | 0.76 | ML uncertain spam (conf=0.7623) |

---

## 保留的正常邮件

| 发件人 | 标题 | 判定方式 | 置信度 | 原因 |
|--------|------|----------|--------|------|
| boss@mycompany.com | Q3 budget review meeting | model | - | ML classified as ham (conf=0.9476) |

---

## 重要邮件摘要

**Q3 budget review meeting**  
  发件人: boss@mycompany.com  
  摘要: Hi team, let's review the Q3 budget this Friday at 2pm...  


---

## 黑名单更新

_无更新_

---

## 域名统计

| 域名 | 邮件数 |
|------|--------|
| @mycompany.com | 1 |
| @lotto-fake.com | 1 |
| @random-mail.xyz | 1 |
| @github.com | 1 |
| @medium.com | 1 |
| @bank0famerica.com | 1 |

---

> 报告由 Gmail AI Spam Filter 自动生成 | 2026-05-16 20:24
