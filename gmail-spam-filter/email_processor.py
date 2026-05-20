"""
Unified email processing pipeline — rules engine + ML model.

Input: JSON list of emails: [{"sender": "...", "subject": "...", "snippet": "..."}]
Output: JSON with classification + action per email.

Usage:
  python email_processor.py emails.json          # process file
  echo '[{...}]' | python email_processor.py -   # process stdin
  python email_processor.py --test               # run with sample data
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from spam_classifier import predict
import memory_manager as mm


class Action:
    DELETE = "DELETE"
    STAR = "STAR"
    KEEP = "KEEP"


def classify_single(email: Dict[str, str]) -> Dict[str, Any]:
    """Classify a single email. Returns verdict dict."""
    sender = email.get("sender", "").strip()
    subject = email.get("subject", "").strip()
    snippet = email.get("snippet", "").strip()

    result = {
        "sender": sender,
        "subject": subject[:120],
        "snippet": snippet[:200],
        "verdict": "NORMAL",
        "action": Action.KEEP,
        "method": "whitelist",
        "confidence": 1.0,
        "reason": "",
    }

    # --- Layer 1: Whitelist ---
    if sender and mm.is_whitelisted(sender):
        result["reason"] = "sender in whitelist"
        return result

    # --- Layer 2: Blacklist ---
    is_bl, reason = mm.is_blacklisted(sender)
    if is_bl:
        result["verdict"] = "SPAM_RULE"
        result["action"] = Action.DELETE
        result["method"] = "blacklist"
        result["reason"] = reason
        return result

    # --- Layer 3: Keyword match on subject ---
    is_kw, pattern = mm.match_keywords(subject)
    if is_kw:
        result["verdict"] = "SPAM_RULE"
        result["action"] = Action.DELETE
        result["method"] = "keyword"
        result["reason"] = f"subject matches pattern: {pattern}"
        return result

    # --- Layer 4: Heuristic rules ---
    is_heu, heu_reason = mm.heuristic_spam(sender, subject, snippet)
    if is_heu:
        result["verdict"] = "SPAM_RULE"
        result["action"] = Action.DELETE
        result["method"] = "heuristic"
        result["reason"] = heu_reason
        return result

    # --- Layer 5: ML model ---
    text = f"{subject} {snippet}"
    try:
        label, confidence = predict(text)
        if label == 1:  # SPAM
            if confidence >= 0.85:
                result["verdict"] = "SPAM_MODEL"
                result["action"] = Action.DELETE
                result["method"] = "model"
                result["confidence"] = confidence
                result["reason"] = f"ML classified as spam (conf={confidence:.4f})"
            elif confidence >= 0.50:
                result["verdict"] = "SUSPICIOUS"
                result["action"] = Action.STAR
                result["method"] = "model"
                result["confidence"] = confidence
                result["reason"] = f"ML uncertain spam (conf={confidence:.4f})"
            else:
                result["verdict"] = "SUSPICIOUS"
                result["action"] = Action.STAR
                result["method"] = "model"
                result["confidence"] = confidence
                result["reason"] = f"ML low-confidence spam (conf={confidence:.4f})"
        else:  # NOT SPAM
            if confidence >= 0.85:
                result["verdict"] = "NORMAL"
                result["action"] = Action.KEEP
                result["method"] = "model"
                result["confidence"] = confidence
                result["reason"] = f"ML classified as ham (conf={confidence:.4f})"
            else:
                result["verdict"] = "SUSPICIOUS"
                result["action"] = Action.STAR
                result["method"] = "model"
                result["confidence"] = confidence
                result["reason"] = f"ML uncertain ham (conf={confidence:.4f})"
    except Exception as e:
        result["verdict"] = "SUSPICIOUS"
        result["action"] = Action.STAR
        result["method"] = "error"
        result["reason"] = f"model error: {e}"

    return result


def process_all(emails: List[Dict[str, str]]) -> Dict[str, Any]:
    """Process a batch of emails and return summary + details."""
    results = [classify_single(e) for e in emails]

    stats = {
        "total": len(results),
        "spam_rule": sum(1 for r in results if r["verdict"] == "SPAM_RULE"),
        "spam_model": sum(1 for r in results if r["verdict"] == "SPAM_MODEL"),
        "suspicious": sum(1 for r in results if r["verdict"] == "SUSPICIOUS"),
        "normal": sum(1 for r in results if r["verdict"] == "NORMAL"),
        "to_delete": sum(1 for r in results if r["action"] == Action.DELETE),
        "to_star": sum(1 for r in results if r["action"] == Action.STAR),
        "to_keep": sum(1 for r in results if r["action"] == Action.KEEP),
    }

    return {"stats": stats, "emails": results}


def _sample_emails() -> List[Dict[str, str]]:
    """Sample data for testing."""
    return [
        {"sender": "boss@mycompany.com", "subject": "Q3 budget review meeting", "snippet": "Hi team, let's review the Q3 budget this Friday at 2pm..."},
        {"sender": "winner@lotto-fake.com", "subject": "CONGRATULATIONS!!! YOU WON $5,000,000", "snippet": "Click here to claim your prize now!!! Limited time offer!!!"},
        {"sender": "a7f3d2x9@random-mail.xyz", "subject": "CHEAP MEDS!!! BUY NOW!!!", "snippet": "Best prices on pharmaceuticals..."},
        {"sender": "notifications@github.com", "subject": "[repo] New pull request #42", "snippet": "user123 opened a new pull request in your repository..."},
        {"sender": "newsletter@medium.com", "subject": "Weekly digest: top stories for you", "snippet": "Here are the top 10 stories we picked for you this week..."},
        {"sender": "phish@bank0famerica.com", "subject": "URGENT: Your account has been suspended", "snippet": "Dear customer, your account needs verification. Login here: http://bit.ly/3xYz..."},
    ]


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        emails = _sample_emails()
    elif len(sys.argv) > 1 and sys.argv[1] == "-":
        emails = json.load(sys.stdin)
    elif len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8") as f:
            emails = json.load(f)
    else:
        print("Usage: python email_processor.py <file.json> | - | --test", file=sys.stderr)
        sys.exit(1)

    result = process_all(emails)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
