from collections import Counter
from pathlib import Path
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from data.intent_sentiment_dataset import (
    AUGMENTED_INTENT_SAMPLES,
    RAW_INTENT_SAMPLES,
    SENTIMENT_TEST_SAMPLES,
    SENTIMENT_TRAIN_SAMPLES,
    TEST_INTENT_SAMPLES,
)
from src.preprocess import normalize_text

MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def run_experiments():
    # 1. Cek Imbalanced Data
    raw_counts = Counter(label for _, label in RAW_INTENT_SAMPLES)
    print("=== 1. DISTRIBUSI KELAS AWAL (IMBALANCED) ===")
    for k, v in raw_counts.items():
        print(f"  - {k}: {v} sampel")

    # Penanganan imbalanced data via augmentasi kelas minoritas
    balanced_train = list(RAW_INTENT_SAMPLES) + [
        (text, label) for label, text in AUGMENTED_INTENT_SAMPLES
    ]
    bal_counts = Counter(label for _, label in balanced_train)
    print("\n=== DISTRIBUSI SETELAH PENANGANAN (BALANCED) ===")
    for k, v in bal_counts.items():
        print(f"  - {k}: {v} sampel")

    X_raw = [normalize_text(t) for t, _ in RAW_INTENT_SAMPLES]
    y_raw = [y for _, y in RAW_INTENT_SAMPLES]

    X_bal = [normalize_text(t) for t, _ in balanced_train]
    y_bal = [y for _, y in balanced_train]

    X_test = [normalize_text(t) for t, _ in TEST_INTENT_SAMPLES]
    y_test = [y for _, y in TEST_INTENT_SAMPLES]

    # 2 & 3. Bandingkan 2 Model pada Data Awal (Baseline)
    models_baseline = {
        "Model A: TF-IDF + MultinomialNB (Baseline)": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 1))),
            ("clf", MultinomialNB(alpha=1.0)),
        ]),
        "Model B: TF-IDF + LogisticRegression (Baseline)": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 1))),
            ("clf", LogisticRegression(C=1.0, max_iter=500, random_state=42)),
        ]),
    }

    print("\n=== 2 & 3. PERBANDINGAN 2 MODEL (SEBELUM AUGMENTASI & TUNING) ===")
    for name, pipe in models_baseline.items():
        pipe.fit(X_raw, y_raw)
        preds = pipe.predict(X_test)
        acc = accuracy_score(y_test, preds)
        f1_macro = f1_score(y_test, preds, average="macro", zero_division=0)
        print(f"  {name} -> Accuracy: {acc:.4f} | Macro F1-Score: {f1_macro:.4f}")

    # 6 & 7. Peningkatan Kinerja (Data Balancing + N-gram (1,2) + Hyperparameter Tuning C=5.0)
    tuned_models = {
        "Model A (Tuned): TF-IDF (1,2) + MultinomialNB (alpha=0.3)": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("clf", MultinomialNB(alpha=0.3)),
        ]),
        "Model B (Tuned): TF-IDF (1,2) + LogisticRegression (C=5.0)": Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("clf", LogisticRegression(C=5.0, class_weight="balanced", max_iter=500, random_state=42)),
        ]),
    }

    print("\n=== 6 & 7. HASIL SETELAH AUGMENTASI & HYPERPARAMETER TUNING ===")
    best_model = None
    best_f1 = -1.0
    for name, pipe in tuned_models.items():
        pipe.fit(X_bal, y_bal)
        preds = pipe.predict(X_test)
        acc = accuracy_score(y_test, preds)
        f1_macro = f1_score(y_test, preds, average="macro", zero_division=0)
        print(f"  {name} -> Accuracy: {acc:.4f} | Macro F1-Score: {f1_macro:.4f}")
        if f1_macro > best_f1:
            best_f1 = f1_macro
            best_model = (name, pipe, preds)

    print(f"\nModel Terbaik Dipilih: {best_model[0]} (Macro F1: {best_f1:.4f})")
    print(classification_report(y_test, best_model[2], zero_division=0))
    joblib.dump(best_model[1], MODELS_DIR / "intent_classifier.joblib")

    # 4. Model Tambahan: Analisis Sentimen Pelanggan (2 kelas: positif / negatif)
    X_sent_train = [normalize_text(t) for t, _ in SENTIMENT_TRAIN_SAMPLES]
    y_sent_train = [y for _, y in SENTIMENT_TRAIN_SAMPLES]
    X_sent_test = [normalize_text(t) for t, _ in SENTIMENT_TEST_SAMPLES]
    y_sent_test = [y for _, y in SENTIMENT_TEST_SAMPLES]

    sentiment_pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
        ("clf", LogisticRegression(C=2.0, max_iter=500, random_state=42)),
    ])
    sentiment_pipe.fit(X_sent_train, y_sent_train)
    sent_preds = sentiment_pipe.predict(X_sent_test)
    sent_acc = accuracy_score(y_sent_test, sent_preds)
    sent_f1 = f1_score(y_sent_test, sent_preds, average="macro", zero_division=0)

    print("=== 4. EVALUASI MODEL TAMBAHAN (ANALISIS SENTIMEN 2 KELAS) ===")
    print(f"  Accuracy: {sent_acc:.4f} | Macro F1-Score: {sent_f1:.4f}")
    print(classification_report(y_sent_test, sent_preds, zero_division=0))
    joblib.dump(sentiment_pipe, MODELS_DIR / "sentiment_classifier.joblib")
    print(f"Artefak model tersimpan di: {MODELS_DIR}")


if __name__ == "__main__":
    run_experiments()