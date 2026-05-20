"""
Spam classifier — multi-model comparison with hyperparameter tuning.

Models: MultinomialNB, LogisticRegression, Linear SVM (SGDClassifier).
Each model is tuned via GridSearchCV on 5-fold stratified cross-validation.
The best model (by F1 macro) is saved for use with `predict`.

Usage:
  python spam_classifier.py train        Download data, tune models, compare, save best.
  python spam_classifier.py predict      Paste or pipe an email; prints SPAM / NOT SPAM.
"""

import re
import sys
import urllib.request
import warnings
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.naive_bayes import MultinomialNB

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE / "model"
DATA_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/00228/smsspamcollection.zip"
ZIP_PATH = HERE / "smsspamcollection.zip"
EXTRACT_DIR = HERE / "smsspamcollection"
RAW_FILE = EXTRACT_DIR / "SMSSpamCollection"
MODEL_PATH = MODEL_DIR / "spam_model.joblib"
VECTORIZER_PATH = MODEL_DIR / "vectorizer.joblib"


# ---------------------------------------------------------------------------
# Dataset helpers
# ---------------------------------------------------------------------------
def download_and_extract() -> None:
    if not RAW_FILE.exists():
        print("Downloading SMS Spam Collection ...")
        EXTRACT_DIR.mkdir(exist_ok=True)
        urllib.request.urlretrieve(DATA_URL, ZIP_PATH)
        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            zf.extractall(EXTRACT_DIR)
        ZIP_PATH.unlink()


def load_raw_dataset() -> pd.DataFrame:
    download_and_extract()
    records: List[Tuple[str, str]] = []
    with open(RAW_FILE, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            label, _, text = line.partition("\t")
            records.append((label.strip(), text.strip()))
    return pd.DataFrame(records, columns=["label", "message"])


# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------
_HTML_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_EMAIL_RE = re.compile(r"\S+@\S+\.\S+")
_PHONE_RE = re.compile(r"\b\d{2,4}[-.\s]?\d{3,4}[-.\s]?\d{4,}\b")


def clean_text(text: str) -> str:
    # Lowercase
    text = text.lower()
    # Strip HTML tags
    text = _HTML_RE.sub(" ", text)
    # Normalise URLs, emails, phone numbers → placeholder tokens
    text = _URL_RE.sub(" __url__ ", text)
    text = _EMAIL_RE.sub(" __email__ ", text)
    text = _PHONE_RE.sub(" __phone__ ", text)
    # Numbers → num (isolated digit sequences)
    text = re.sub(r"\b\d+\b", "num", text)
    # Collapse repeated punctuation (!!! → !, ??? → ?)
    text = re.sub(r"([!?])\1+", r"\1", text)
    # Remove remaining punctuation except placeholders
    text = re.sub(r"[^\w\s]", " ", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


# ---------------------------------------------------------------------------
# Model definitions
# ---------------------------------------------------------------------------
def _build_models() -> List[Tuple[str, Any, Dict[str, Any]]]:
    """Return list of (name, estimator, param_grid) for GridSearch."""
    return [
        (
            "MultinomialNB",
            MultinomialNB(),
            {"alpha": [0.01, 0.05, 0.1, 0.5, 1.0, 2.0]},
        ),
        (
            "LogisticRegression",
            LogisticRegression(
                class_weight="balanced",
                max_iter=5000,
                solver="saga",
                random_state=42,
            ),
            {
                "C": [0.1, 0.5, 1.0, 2.0, 5.0],
                "penalty": ["l1", "l2"],
            },
        ),
        (
            "LinearSVM",
            SGDClassifier(
                loss="hinge",
                class_weight="balanced",
                random_state=42,
            ),
            {
                "alpha": [0.00001, 0.0001, 0.001, 0.01],
                "penalty": ["l1", "l2", "elasticnet"],
            },
        ),
    ]


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------
def train() -> None:
    warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
    print("=" * 60)
    print("  SPAM CLASSIFIER — Multi-Model Training & Comparison")
    print("=" * 60)

    # ---- Load ----------------------------------------------------------------
    print("\n[1/5] Loading dataset ...")
    df = load_raw_dataset()
    y = df["label"].map({"ham": 0, "spam": 1})
    X = df["message"].apply(clean_text)
    print(f"      Messages: {len(X):,}   Spam: {(y==1).sum():,}   Ham: {(y==0).sum():,}")

    # ---- Vectorize -----------------------------------------------------------
    print("\n[2/5] TF-IDF vectorization (1-2 grams, max 5000 features) ...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y,
    )
    vectorizer = TfidfVectorizer(
        stop_words=list(ENGLISH_STOP_WORDS),
        max_df=0.95,
        min_df=3,
        ngram_range=(1, 2),
        max_features=5000,
        sublinear_tf=True,
    )
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)

    # ---- GridSearch + CV -----------------------------------------------------
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    models = _build_models()
    results: List[Dict[str, Any]] = []

    print("\n[3/5] GridSearchCV (5-fold stratified) ...")
    for name, est, param_grid in models:
        n_combos = 1
        for v in param_grid.values():
            n_combos *= len(v)
        print(f"\n  --- {name} ({n_combos} param combos) ---")
        gs = GridSearchCV(
            est,
            param_grid,
            scoring="f1_macro",
            cv=cv,
            n_jobs=1,
            verbose=0,
        )
        gs.fit(X_train_vec, y_train)

        y_pred = gs.predict(X_test_vec)
        best_est = gs.best_estimator_
        if hasattr(best_est, "predict_proba"):
            y_proba = best_est.predict_proba(X_test_vec)[:, 1]
        else:
            y_proba = best_est.decision_function(X_test_vec)

        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred)
        rec = recall_score(y_test, y_pred)
        f1 = f1_score(y_test, y_pred)
        auc = roc_auc_score(y_test, y_proba)

        results.append(
            {
                "name": name,
                "model": gs.best_estimator_,
                "acc": acc,
                "prec": prec,
                "rec": rec,
                "f1": f1,
                "auc": auc,
                "best_params": gs.best_params_,
                "best_cv_score": gs.best_score_,
            }
        )

        print(f"      Best params : {gs.best_params_}")
        print(f"      CV f1_macro : {gs.best_score_:.4f}")
        print(f"      Test acc    : {acc:.4f}")
        print(f"      Test prec   : {prec:.4f}")
        print(f"      Test recall : {rec:.4f}")
        print(f"      Test f1     : {f1:.4f}")
        print(f"      Test AUC    : {auc:.4f}")

    # ---- Comparison table ----------------------------------------------------
    print("\n[4/5] Model comparison (on test set)")
    print(
        f"\n  {'Model':<22} {'Acc':>7}  {'Prec':>7}  {'Rec':>7}  {'F1':>7}  {'AUC':>7}"
    )
    print("  " + "-" * 63)
    best_name, best_f1 = "", -1.0
    for r in results:
        print(
            f"  {r['name']:<22}"
            f" {r['acc']:7.4f}  {r['prec']:7.4f}  {r['rec']:7.4f}  {r['f1']:7.4f}  {r['auc']:7.4f}"
        )
        if r["f1"] > best_f1:
            best_f1 = r["f1"]
            best_name = r["name"]

    winner = [r for r in results if r["name"] == best_name][0]
    print(f"\n  Best model: {best_name}  (F1 = {best_f1:.4f})")
    print(f"  Confusion matrix:\n{confusion_matrix(y_test, winner['model'].predict(X_test_vec))}")

    # ---- Save best model -----------------------------------------------------
    MODEL_DIR.mkdir(exist_ok=True)
    print(f"\n[5/5] Saving best model ({best_name}) ...")
    joblib.dump(winner["model"], MODEL_PATH)
    joblib.dump(vectorizer, VECTORIZER_PATH)
    print(f"      Model:      {MODEL_PATH}")
    print(f"      Vectorizer: {VECTORIZER_PATH}")
    print("\n" + "=" * 60)
    print("  Training complete. Run `python spam_classifier.py predict` to classify.")
    print("=" * 60)


# ---------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------
def predict(text: str) -> Tuple[int, float]:
    if not MODEL_PATH.exists() or not VECTORIZER_PATH.exists():
        sys.exit("Model not found. Run `python spam_classifier.py train` first.")

    model = joblib.load(MODEL_PATH)
    vectorizer = joblib.load(VECTORIZER_PATH)
    cleaned = clean_text(text)
    vec = vectorizer.transform([cleaned])
    proba = model.predict_proba(vec)[0]  # [P(ham), P(spam)]
    label = model.predict(vec)[0]         # 0 = ham, 1 = spam
    return int(label), float(proba[label])


def interactive_predict() -> None:
    print("Spam classifier — paste an email and press Enter (Ctrl+C to quit).\n")
    while True:
        try:
            text = input("Email > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        label, conf = predict(text)
        verdict = "SPAM" if label == 1 else "NOT SPAM"
        print(f"  -> {verdict}  (confidence: {conf:.4f})\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in {"train", "predict"}:
        print("Usage:  python spam_classifier.py train | predict")
        sys.exit(1)

    if sys.argv[1] == "train":
        train()
    else:
        # Support piping: echo "text" | python spam_classifier.py predict
        if not sys.stdin.isatty():
            text = sys.stdin.read().strip()
            if text:
                label, conf = predict(text)
                verdict = "SPAM" if label == 1 else "NOT SPAM"
                print(f"{verdict}|{conf:.4f}")
                return
        interactive_predict()


if __name__ == "__main__":
    main()
