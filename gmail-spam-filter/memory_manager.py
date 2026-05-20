"""
Data file manager — reads/writes blacklist, whitelist, patterns.
Also tracks domain-level blacklist for auto-escalation (>=3 senders from same domain).

Usage:
  import memory_manager as mm
  mm.is_whitelisted("boss@company.com")
  mm.is_blacklisted("spam@bad.com")
  mm.add_blacklist("spam@bad.com", source="model", note="Viagra ads")
  mm.domains_ready_for_escalation() -> ["@bad.com"]  # domains with >=3 senders
  mm.escalate_domain("@bad.com")
"""

import re
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

BLACKLIST = DATA / "blacklist.md"
WHITELIST = DATA / "whitelist.md"
PATTERNS = DATA / "patterns.md"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _parse_section(filepath: Path, section: str) -> List[str]:
    """Extract lines from a named ## section in a markdown file."""
    if not filepath.exists():
        return []
    text = filepath.read_text(encoding="utf-8")
    in_section = False
    lines: List[str] = []
    for line in text.splitlines():
        if line.startswith("## ") and section.lower() in line.lower():
            in_section = True
            continue
        if in_section:
            if line.startswith("## "):
                break
            stripped = line.strip()
            if stripped and not stripped.startswith("<!--"):
                lines.append(stripped)
    return lines


def _parse_entries(filepath: Path, section: str) -> List[Tuple[str, str, str, str]]:
    """
    Parse entries in format: value | date | source | note
    Returns list of (value, date, source, note).
    """
    entries: List[Tuple[str, str, str, str]] = []
    for line in _parse_section(filepath, section):
        parts = [p.strip() for p in line.split("|")]
        if len(parts) >= 1:
            val = parts[0]
            dt = parts[1] if len(parts) > 1 else ""
            src = parts[2] if len(parts) > 2 else ""
            note = parts[3] if len(parts) > 3 else ""
            entries.append((val, dt, src, note))
    return entries


def _append_to_section(filepath: Path, section: str, line: str) -> None:
    """Append a line to a named ## section in a markdown file."""
    content = filepath.read_text(encoding="utf-8") if filepath.exists() else ""
    target_lower = section.lower()
    new_lines = []
    inserted = False
    in_target = False
    comment_ended = False

    for ln in content.splitlines():
        stripped = ln.strip()

        # Detect section headers
        if stripped.startswith("## "):
            if in_target:
                # Leaving target section — insert before this next section
                if not inserted:
                    new_lines.append(line)
                    inserted = True
                in_target = False
            # Check if this is our target section
            if target_lower in stripped.lower():
                in_target = True
                comment_ended = False

        new_lines.append(ln)

        # After comment lines in target section, insert
        if in_target and not comment_ended:
            if not stripped or stripped.startswith("<!--"):
                pass  # still in header/comment area
            else:
                comment_ended = True

    # If still in target section at end of file, or target not found
    if not inserted:
        if not in_target:
            new_lines.append(f"## {section}")
        new_lines.append(line)

    filepath.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Whitelist
# ---------------------------------------------------------------------------
def load_whitelist() -> List[str]:
    """Return list of whitelisted email addresses."""
    emails: List[str] = []
    for val, *_ in _parse_entries(WHITELIST, "白名单"):
        if val and "@" in val:
            emails.append(val.lower().strip())
    return emails


def is_whitelisted(email: str) -> bool:
    email_lower = email.lower().strip()
    for entry in load_whitelist():
        if entry == email_lower:
            return True
    return False


# ---------------------------------------------------------------------------
# Blacklist
# ---------------------------------------------------------------------------
def load_blacklist() -> Dict[str, List[str]]:
    """
    Returns dict with keys: 'senders', 'domains', 'keywords'.
    Each value is a list of the raw entry strings.
    """
    result: Dict[str, List[str]] = {
        "senders": [],
        "domains": [],
        "keywords": [],
    }
    for val, *_ in _parse_entries(BLACKLIST, "发件人黑名单"):
        if val:
            result["senders"].append(val.lower().strip())
    for val, *_ in _parse_entries(BLACKLIST, "域名黑名单"):
        if val:
            result["domains"].append(val.lower().replace("@", "").strip())
    for val, *_ in _parse_entries(BLACKLIST, "标题关键词"):
        if val:
            result["keywords"].append(val.strip())
    return result


def is_blacklisted(email: str) -> Tuple[bool, str]:
    """
    Check if an email is blacklisted.
    Returns (True, reason) or (False, "").
    Checks: exact sender match, domain match.
    """
    bl = load_blacklist()
    email_lower = email.lower().strip()

    for sender in bl["senders"]:
        if sender == email_lower:
            return True, f"sender in blacklist: {sender}"

    domain = email_lower.split("@")[-1] if "@" in email_lower else ""
    for d in bl["domains"]:
        if d and domain == d:
            return True, f"domain blacklisted: @{d}"

    return False, ""


def add_blacklist_sender(email: str, source: str = "model", note: str = "") -> None:
    """Add a sender to the blacklist (idempotent)."""
    email_lower = email.lower().strip()
    existing = [v for v, *_ in _parse_entries(BLACKLIST, "发件人黑名单")]
    if email_lower in [e.lower() for e in existing]:
        return
    today = date.today().isoformat()
    note_str = note[:80] if note else ""
    _append_to_section(BLACKLIST, "发件人黑名单（精确匹配邮箱）",
                       f"{email_lower} | {today} | {source} | {note_str}")


def add_blacklist_domain(domain: str, source: str = "auto", note: str = "") -> None:
    """Add a domain to the blacklist."""
    domain_clean = domain.lower().replace("@", "").strip()
    if not domain_clean:
        return
    existing = [v.lower() for v, *_ in _parse_entries(BLACKLIST, "域名黑名单")]
    if domain_clean in existing:
        return
    today = date.today().isoformat()
    _append_to_section(BLACKLIST, "域名黑名单（匹配 @ 后面的部分）",
                       f"@{domain_clean} | {today} | {source} | {note}")


def add_blacklist_keyword(pattern: str, note: str = "") -> None:
    """Add a regex keyword pattern to the blacklist."""
    existing = [v for v, *_ in _parse_entries(BLACKLIST, "标题关键词")]
    if pattern in existing:
        return
    today = date.today().isoformat()
    _append_to_section(BLACKLIST, "标题关键词（正则匹配）",
                       f"{pattern} | {today} | {note}")


def count_senders_per_domain() -> Dict[str, int]:
    """Count blacklisted senders per domain."""
    counts: Dict[str, int] = {}
    for val, *_ in _parse_entries(BLACKLIST, "发件人黑名单"):
        if "@" in val:
            domain = val.split("@")[-1].lower()
            counts[domain] = counts.get(domain, 0) + 1
    return counts


def domains_ready_for_escalation(threshold: int = 3) -> List[str]:
    """Return domains with >= threshold blacklisted senders, not yet domain-blacklisted."""
    bl_domains = {v.lower() for v, *_ in _parse_entries(BLACKLIST, "域名黑名单")}
    sender_counts = count_senders_per_domain()
    ready = []
    for domain, count in sender_counts.items():
        if count >= threshold and domain not in bl_domains:
            ready.append(domain)
    return ready


# ---------------------------------------------------------------------------
# Keyword matching
# ---------------------------------------------------------------------------
def match_keywords(subject: str) -> Tuple[bool, str]:
    """Check if subject matches any blacklisted keyword regex. Returns (True, pattern) or (False, '')."""
    bl = load_blacklist()
    for pattern in bl["keywords"]:
        try:
            if re.search(pattern, subject, re.IGNORECASE):
                return True, pattern
        except re.error:
            continue
    return False, ""


# ---------------------------------------------------------------------------
# Heuristic checks
# ---------------------------------------------------------------------------
def heuristic_spam(email: str, subject: str, snippet: str) -> Tuple[bool, str]:
    """
    Fast heuristic checks. Returns (True, reason) if likely spam.
    """
    # Random-looking sender (e.g., a7f3d2@domain.com)
    local = email.split("@")[0] if "@" in email else email
    if re.search(r"[a-z]{2,}\d{4,}[a-z]*\d*|^[a-f0-9]{8,}@", email, re.IGNORECASE):
        return True, "random-looking sender address"

    # All-caps subject with 3+ exclamation marks
    if subject.isupper() and subject.count("!") >= 3:
        return True, "all-caps subject with excessive exclamation"

    # All-caps subject with excessive $ signs
    if subject.count("$") >= 3 or subject.count("💰") >= 2:
        return True, "money symbols in subject"

    # Empty body (likely image-only spam)
    if len(snippet.strip()) < 10:
        return True, "near-empty email body"

    return False, ""


# ---------------------------------------------------------------------------
# Patterns management
# ---------------------------------------------------------------------------
def load_patterns() -> Dict[str, List[str]]:
    """Load confirmed and pending patterns."""
    text = PATTERNS.read_text(encoding="utf-8") if PATTERNS.exists() else ""
    result: Dict[str, List[str]] = {"confirmed": [], "pending": []}
    current = None
    for line in text.splitlines():
        if "已确认模式" in line:
            current = "confirmed"
            continue
        if "待确认模式" in line:
            current = "pending"
            continue
        if current and line.strip().startswith("- "):
            result[current].append(line.strip()[2:])
    return result


def add_pattern(pattern: str, confirmed: bool = False) -> None:
    section = "已确认模式" if confirmed else "待确认模式"
    _append_to_section(PATTERNS, section, f"- {pattern}")


# ---------------------------------------------------------------------------
# CLI / test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Quick smoke test
    print("=== Whitelist ===")
    print(load_whitelist())
    print("\n=== Blacklist ===")
    print(load_blacklist())
    print("\n=== Domain counts ===")
    print(count_senders_per_domain())
    print("\n=== Escalation candidates ===")
    print(domains_ready_for_escalation(threshold=3))
