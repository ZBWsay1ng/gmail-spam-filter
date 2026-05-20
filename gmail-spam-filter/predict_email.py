"""
Thin wrapper for spam_classifier.py — callable from bash with stdin or args.

Usage:
  echo "buy now!!!" | python predict_email.py
  python predict_email.py "some email text here"

Output (one line):  SPAM|0.9500  or  NOT_SPAM|0.8700
Exit code 0 on success, 1 if model not found, 2 on other errors.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

try:
    from spam_classifier import predict
except ImportError as e:
    print(f"ERROR: Cannot import spam_classifier: {e}", file=sys.stderr)
    sys.exit(2)


def main():
    # Check model files exist
    if not (HERE / "model" / "spam_model.joblib").exists():
        print("ERROR: Model not found. Run: python spam_classifier.py train", file=sys.stderr)
        sys.exit(1)

    # Get input text
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
    elif not sys.stdin.isatty():
        text = sys.stdin.read().strip()
    else:
        print("Usage: echo 'text' | python predict_email.py", file=sys.stderr)
        sys.exit(2)

    if not text:
        print("ERROR: empty input", file=sys.stderr)
        sys.exit(2)

    try:
        label, confidence = predict(text)
        verdict = "SPAM" if label == 1 else "NOT_SPAM"
        print(f"{verdict}|{confidence:.4f}")
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
