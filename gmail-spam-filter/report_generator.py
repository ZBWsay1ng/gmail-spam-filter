"""
Daily report generator — produces spam-report-YYYY-MM-DD.md in reports/.

Usage:
  python report_generator.py results.json           # from email_processor output
  python report_generator.py results.json --dry-run  # print to stdout
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
REPORTS = HERE / "reports"

TEMPLATE = """# 垃圾邮件过滤日报

**运行时间**：{run_time}
**判定引擎**：规则引擎 + 本地 scikit-learn (LogisticRegression F1=0.9565)

---

## 总览

| 指标 | 数值 |
|------|------|
| 扫描邮件总数 | {total} |
| 规则命中 (黑名单/关键词/启发式) | {spam_rule} |
| 模型判定垃圾 (>=85%置信) | {spam_model} |
| 可疑标记 (待确认) | {suspicious} |
| 保留正常 | {normal} |

**操作统计**：删除 {to_delete} 封 | 加星标 {to_star} 封 | 保留 {to_keep} 封

---

## 已清理垃圾邮件

{deleted_section}

---

## 待确认邮件

{suspicious_section}

---

## 保留的正常邮件

{normal_section}

---

## 重要邮件摘要

{important_section}

---

## 黑名单更新

{blacklist_section}

---

## 域名统计

{domain_section}

---

> 报告由 Gmail AI Spam Filter 自动生成 | {run_time}
"""


def _format_email_table(emails: List[Dict], include_confidence: bool = True) -> str:
    if not emails:
        return "_无_"

    lines = ["| 发件人 | 标题 | 判定方式 | 置信度 | 原因 |",
             "|--------|------|----------|--------|------|"]
    for e in emails:
        sender = e.get("sender", "")[:40]
        subject = e.get("subject", "")[:50].replace("|", "\\|")
        method = e.get("method", "")
        conf = f"{e.get('confidence', 1.0):.2f}" if include_confidence else "-"
        reason = e.get("reason", "")[:40]
        lines.append(f"| {sender} | {subject} | {method} | {conf} | {reason} |")
    return "\n".join(lines)


def _extract_important(emails: List[Dict]) -> str:
    """Extract key info from important (NORMAL+high confidence) emails."""
    normals = [e for e in emails if e["verdict"] == "NORMAL"]
    if not normals:
        return "_无重要邮件_"

    lines = []
    for e in normals[:10]:
        sender = e.get("sender", "")
        subject = e.get("subject", "")
        snippet = e.get("snippet", "")[:150]
        lines.append(f"**{subject}**  \n"
                     f"  发件人: {sender}  \n"
                     f"  摘要: {snippet}  \n")
    return "\n".join(lines) if lines else "_无重要邮件_"


def _domain_stats(emails: List[Dict]) -> str:
    """Count emails per domain for spam analysis."""
    from collections import Counter
    domains = Counter()
    for e in emails:
        sender = e.get("sender", "")
        if "@" in sender:
            domain = sender.split("@")[-1].lower()
            domains[domain] += 1

    if not domains:
        return "_无数据_"

    lines = ["| 域名 | 邮件数 |",
             "|------|--------|"]
    for domain, count in domains.most_common(10):
        lines.append(f"| @{domain} | {count} |")
    return "\n".join(lines)


def generate_report(process_result: Dict[str, Any], blacklist_updates: List[str] = None) -> str:
    """Generate the full markdown report."""
    stats = process_result.get("stats", {})
    emails = process_result.get("emails", [])

    deleted = [e for e in emails if e["action"] == "DELETE"]
    suspicious = [e for e in emails if e["action"] == "STAR"]
    normal = [e for e in emails if e["action"] == "KEEP"]

    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    return TEMPLATE.format(
        run_time=now,
        total=stats.get("total", 0),
        spam_rule=stats.get("spam_rule", 0),
        spam_model=stats.get("spam_model", 0),
        suspicious=stats.get("suspicious", 0),
        normal=stats.get("normal", 0),
        to_delete=stats.get("to_delete", 0),
        to_star=stats.get("to_star", 0),
        to_keep=stats.get("to_keep", 0),
        deleted_section=_format_email_table(deleted),
        suspicious_section=_format_email_table(suspicious),
        normal_section=_format_email_table(normal, include_confidence=False),
        important_section=_extract_important(emails),
        blacklist_section="\n".join(f"- {u}" for u in (blacklist_updates or [])) or "_无更新_",
        domain_section=_domain_stats(emails),
    )


def save_report(content: str, date_str: str = None) -> Path:
    """Save report to reports/ directory. Returns the file path."""
    REPORTS.mkdir(exist_ok=True)
    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")
    filename = f"spam-report-{date_str}.md"
    filepath = REPORTS / filename
    filepath.write_text(content, encoding="utf-8")
    return filepath


def main():
    if len(sys.argv) < 2:
        print("Usage: python report_generator.py <results.json> [--dry-run]", file=sys.stderr)
        sys.exit(1)

    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)

    bku = data.get("blacklist_updates", [])
    report = generate_report(data, blacklist_updates=bku)

    if "--dry-run" in sys.argv:
        print(report)
    else:
        path = save_report(report)
        print(f"Report saved to: {path}")


if __name__ == "__main__":
    main()
