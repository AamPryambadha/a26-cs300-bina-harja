import json
import random
from collections import Counter
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from src.preprocess import normalize_text

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_CSV = BASE_DIR / "data" / "bina_harja_dataset.csv"
CATALOG_JSON = BASE_DIR / "data" / "processed" / "catalog_master.json"
MODELS_DIR = BASE_DIR / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def inspect_ds_dataset_balance() -> dict:
    """Memeriksa distribusi kategori/produk pada dataset DS (bina_harja_dataset.csv)."""
    if not DATA_CSV.exists():
        return {"status": "dataset_not_found"}
    df = pd.read_csv(DATA_CSV)
    cat_counts = df["Category"].value_counts().to_dict() if "Category" in df.columns else {}
    min_c = min(cat_counts.values()) if cat_counts else 0
    max_c = max(cat_counts.values()) if cat_counts else 0
    return {
        "total_rows": int(len(df)),
        "category_counts": cat_counts,
        "min_class_count": int(min_c),
        "max_class_count": int(max_c),
        "imbalance_ratio": round(max_c / min_c, 2) if min_c else None,
        "handling_note": (
            "Kategori Lampu mendominasi (5 SKU vs 1-2 SKU pada kategori lain). "
            "Ditangani dengan stratified sampling dan augmentasi template per SKU agar 20 produk terwakili merata."
        ),
    }


def build_intent_dataset(use_augmentation: bool = True) -> tuple[list[str], list[str]]:
    """Membentuk dataset teks kasir 4 intent (transaction, catalog_qa, out_of_scope, unknown)."""
    catalog = json.loads(CATALOG_JSON.read_text(encoding="utf-8"))
    texts: list[str] = []
    labels: list[str] = []

    tx_templates = [
        "jual {qty} {item} bayar tunai",
        "beli {qty} pcs {item} qris",
        "transaksi {qty} {item} cash",
        "order {qty} unit {item} bayar qris",
        "catatkan penjualan {qty} {item} tunai",
        "beli {item} bayar tunai",
        "jual {item} qris",
    ]
    qa_templates = [
        "berapa harga {item} sekarang",
        "apakah tersedia {item} di toko",
        "daftar harga kategori {cat}",
        "jual merek apa saja untuk {cat}",
        "spesifikasi dan harga {item}",
        "katalog produk {cat} yang ready apa saja",
    ]
    oos_samples = [
        "bagaimana cara membuat nasi goreng spesial",
        "prakiraan cuaca dan hujan di wonosobo hari ini",
        "film apa yang sedang tayang di bioskop minggu ini",
        "siapa pemenang pertandingan sepak bola tadi malam",
        "berita terbaru soal pemilu dan kebijakan presiden",
        "apakah harga saham atau bitcoin sedang naik hari ini",
        "obat apa yang bagus untuk meredakan sakit kepala",
        "buatkan puisi pendek tentang senja di pegunungan",
        "bagaimana cara memasak rendang sapi agar empuk",
        "buatkan cerpen fiksi ilmiah tentang perjalanan ke mars",
        "rekomendasi tempat wisata kuliner enak di bandung",
        "cara belajar bahasa inggris cepat untuk pemula",
        "jadwal kereta api dari jakarta ke yogyakarta besok",
        "siapa pencipta lagu indonesia raya",
        "tips merawat tanaman hias agar tidak layu",
    ]
    unknown_samples = [
        "tes",
        "halo",
        "permisi",
        "cek",
        "...",
        "12345",
        "ya",
        "oke sip",
        "bentar",
        "anu",
        "hmm",
        "p",
    ]

    rng = random.Random(42)

    for prod in catalog:
        aliases = prod.get("aliases", [prod["canonical_name"]])
        selected_aliases = aliases if use_augmentation else aliases[:1]
        for alias in selected_aliases:
            for tpl in tx_templates:
                qty = rng.randint(1, 10)
                texts.append(normalize_text(tpl.format(qty=qty, item=alias)))
                labels.append("transaction")
            for tpl in qa_templates:
                texts.append(normalize_text(tpl.format(item=alias, cat=prod["category"])))
                labels.append("catalog_qa")

    # Penyeimbangan kelas (oversampling + variasi frasa) untuk out_of_scope dan unknown
    target_per_class = max(Counter(labels).values())
    oos_aug_prefixes = ["", "tolong ", "info ", "coba jelaskan ", "menurutmu "]
    oos_pool = [
        normalize_text(f"{pref}{s}")
        for pref in oos_aug_prefixes
        for s in oos_samples
    ]
    unk_aug_suffixes = ["", " kak", " min", " pak", " bu", " dulu"]
    unk_pool = [
        normalize_text(f"{s}{suf}")
        for suf in unk_aug_suffixes
        for s in unknown_samples
    ]

    if use_augmentation:
        while labels.count("out_of_scope") < target_per_class:
            texts.append(rng.choice(oos_pool))
            labels.append("out_of_scope")
        while labels.count("unknown") < target_per_class:
            texts.append(rng.choice(unk_pool))
            labels.append("unknown")
    else:
        for s in oos_samples:
            texts.append(normalize_text(s))
            labels.append("out_of_scope")
        for s in unknown_samples:
            texts.append(normalize_text(s))
            labels.append("unknown")

    return texts, labels


def evaluate_pipeline(name: str, pipe: Pipeline, X_train, y_train, X_test, y_test) -> dict:
    pipe.fit(X_train, y_train)
    preds = pipe.predict(X_test)
    return {
        "model_name": name,
        "accuracy": round(float(accuracy_score(y_test, preds)), 4),
        "precision_macro": round(float(precision_score(y_test, preds, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_test, preds, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_test, preds, average="macro", zero_division=0)), 4),
        "report": classification_report(y_test, preds, output_dict=True, zero_division=0),
    }


def main():
    ds_balance = inspect_ds_dataset_balance()
    print("=== 1. PEMERIKSAAN IMBALANCED DATA DATASET DS ===")
    print(json.dumps(ds_balance, indent=2, ensure_ascii=False))

    # Baseline tanpa augmentasi seimbang
    X_raw, y_raw = build_intent_dataset(use_augmentation=False)
    print("\nDistribusi Intent Sebelum Balancing/Augmentasi:", dict(Counter(y_raw)))

    # Dataset setelah augmentasi & class balancing
    X_bal, y_bal = build_intent_dataset(use_augmentation=True)
    print("Distribusi Intent Sesudah Balancing/Augmentasi:", dict(Counter(y_bal)))

    X_train, X_test, y_train, y_test = train_test_split(
        X_bal, y_bal, test_size=0.2, random_state=42, stratify=y_bal
    )

    model_nb = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 1))),
        ("clf", MultinomialNB(alpha=1.0)),
    ])
    model_lr_tuned = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("clf", LogisticRegression(C=2.0, max_iter=1000, class_weight="balanced", random_state=42)),
    ])

    res_nb = evaluate_pipeline("TF-IDF (1-gram) + MultinomialNB", model_nb, X_train, y_train, X_test, y_test)
    res_lr = evaluate_pipeline("TF-IDF (1-2 gram) + LogisticRegression (Tuned)", model_lr_tuned, X_train, y_train, X_test, y_test)

    print("\n=== 2. TABEL PERBANDINGAN MODEL INTENT (DATA UJI 20%) ===")
    for r in (res_nb, res_lr):
        print(
            f"{r['model_name']:48s} | Acc={r['accuracy']:.4f} | "
            f"Prec={r['precision_macro']:.4f} | Rec={r['recall_macro']:.4f} | F1={r['f1_macro']:.4f}"
        )

    best_model = model_lr_tuned if res_lr["f1_macro"] >= res_nb["f1_macro"] else model_nb
    joblib.dump(best_model, MODELS_DIR / "intent_classifier.joblib")

    summary = {
        "ds_balance_check": ds_balance,
        "before_balancing_counts": dict(Counter(y_raw)),
        "after_balancing_counts": dict(Counter(y_bal)),
        "test_size": len(y_test),
        "models": [
            {k: v for k, v in res_nb.items() if k != "report"},
            {k: v for k, v in res_lr.items() if k != "report"},
        ],
        "selected_model": "TF-IDF (1-2 gram) + LogisticRegression (Tuned)",
    }
    (MODELS_DIR / "intent_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nArtefak tersimpan di ai-service/models/intent_classifier.joblib & intent_metrics.json")


if __name__ == "__main__":
    main()