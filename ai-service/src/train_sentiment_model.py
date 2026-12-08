import json
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from src.preprocess import normalize_text

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

REVIEWS = [
    ("lampu philip led 3w terang banget dan awet", "positif"),
    ("pelayanan toko listrik bina harja ramah dan cepat", "positif"),
    ("kabel supreme asli tembaga tebal mantap", "positif"),
    ("saklar broco kualitas bagus pas dipasang", "positif"),
    ("harga alat listrik murah dan stok lengkap", "positif"),
    ("mcb schneider berfungsi normal aman", "positif"),
    ("belanja praktis kasir langsung proses cepat", "positif"),
    ("stop kontak dan steker kokoh tidak goyang", "positif"),
    ("fitting lampu broco rapi dan kuat", "positif"),
    ("solder cepat panas hasil solderan rapi", "positif"),
    ("lampu baru dipakai dua hari sudah mati", "negatif"),
    ("kabel tipis tidak sesuai deskripsi mengecewakan", "negatif"),
    ("saklar macet susah ditekan rusak", "negatif"),
    ("antrean lama pencatatan kasir sering salah hitung", "negatif"),
    ("stok barang sering kosong padahal butuh cepat", "negatif"),
    ("steker longgar mudah lepas saat dicolok", "negatif"),
    ("baterai cepat habis padahal baru beli", "negatif"),
    ("harga kurang sesuai dengan nota manual", "negatif"),
    ("remote multi tidak konek ke tv kecewa", "negatif"),
    ("barang cacat kemasan penyok tidak dicek", "negatif"),
]


def main():
    X = [normalize_text(text) for text, _ in REVIEWS]
    y = [label for _, label in REVIEWS]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
        ("clf", LogisticRegression(C=1.5, random_state=42)),
    ])
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)

    acc = round(float(accuracy_score(y_test, preds)), 4)
    f1 = round(float(f1_score(y_test, preds, pos_label="positif")), 4)

    joblib.dump(pipe, MODELS_DIR / "sentiment_classifier.joblib")
    result = {"model": "TF-IDF + LogisticRegression (Sentiment 2-Class)", "accuracy": acc, "f1_score": f1}
    (MODELS_DIR / "sentiment_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("=== MODEL TAMBAHAN: ANALISIS SENTIMEN ULASAN PELANGGAN ===")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()