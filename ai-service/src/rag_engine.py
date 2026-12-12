from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class CatalogRAGEngine:
    def __init__(
        self,
        catalog_path: str | Path = "data/processed/catalog_master.json",
    ) -> None:
        self.catalog_path = Path(catalog_path)
        self.items: list[dict[str, Any]] = self._normalize_items(self._load_catalog())
        self.documents: list[str] = [self._to_document(item) for item in self.items]
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
        self.doc_matrix = (
            self.vectorizer.fit_transform(self.documents) if self.documents else None
        )

    def _load_catalog(self) -> list[dict[str, Any]]:
        if not self.catalog_path.exists():
            return []
        with self.catalog_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for key in ("items", "products", "catalog", "data"):
                if isinstance(data.get(key), list):
                    return data[key]
            return []
        return data if isinstance(data, list) else []

    @staticmethod
    def _first_str(item: dict[str, Any], keys: tuple[str, ...], default: str = "-") -> str:
        for k in keys:
            val = item.get(k)
            if val is not None and str(val).strip() != "":
                return str(val).strip()
        return default

    @classmethod
    def _normalize_items(cls, raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for idx, raw in enumerate(raw_items, start=1):
            if not isinstance(raw, dict):
                continue
            item = dict(raw)

            raw_pid = item.get("product_id")
            raw_sku = item.get("sku")

            # Tangani kasus di mana `product_id` berisi kode SKU seperti "P0001"
            if (raw_sku is None or str(raw_sku).strip() == "") and isinstance(raw_pid, str) and re.match(r"^P\d+$", raw_pid.strip(), re.IGNORECASE):
                sku = raw_pid.strip().upper()
                digits = re.sub(r"\D", "", sku)
                product_id: int | str = int(digits) if digits else idx
            else:
                sku = cls._first_str(item, ("sku", "product_sku", "code"), f"P{idx:04d}")
                if isinstance(raw_pid, int):
                    product_id = raw_pid
                elif isinstance(raw_pid, str) and raw_pid.strip().isdigit():
                    product_id = int(raw_pid.strip())
                else:
                    product_id = idx

            name = cls._first_str(
                item,
                ("name", "product_name", "title", "item_name", "nama_produk"),
                f"Produk {sku}",
            )
            category = cls._first_str(
                item,
                ("category", "product_category", "kategori"),
                "Umum",
            )
            brand = cls._first_str(
                item,
                ("brand", "merek"),
                "-",
            )
            price = item.get("price")
            if price is None or str(price).strip() == "":
                price = item.get("unit_price") or item.get("harga") or 0

            aliases = item.get("aliases") or item.get("alias") or []
            if not isinstance(aliases, list):
                aliases = [str(aliases)] if aliases else []

            item["product_id"] = product_id
            item["sku"] = sku
            item["name"] = name
            item["category"] = category
            item["brand"] = brand
            item["price"] = price
            item["aliases"] = aliases
            normalized.append(item)
        return normalized

    @staticmethod
    def _to_document(item: dict[str, Any]) -> str:
        alias_text = ", ".join(str(a) for a in item.get("aliases", []))
        return (
            f"ID: {item.get('product_id', '')} | "
            f"SKU: {item.get('sku', '')} | "
            f"Nama: {item.get('name', '')} | "
            f"Kategori: {item.get('category', '')} | "
            f"Merek: {item.get('brand', '')} | "
            f"Harga: {item.get('price', '')} | "
            f"Aliases: {alias_text}"
        )

    def retrieve(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        if self.doc_matrix is None or not self.items:
            return []
        q_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(q_vec, self.doc_matrix).ravel()
        k = min(top_k, len(self.items))
        top_indices = np.argsort(scores)[::-1][:k]

        results: list[dict[str, Any]] = []
        for idx in top_indices:
            item = dict(self.items[int(idx)])
            item["retrieval_score"] = round(float(scores[int(idx)]), 4)
            results.append(item)
        return results

    def generate_answer(self, question: str, top_k: int = 3) -> dict[str, Any]:
        retrieved = self.retrieve(question, top_k=top_k)
        if not retrieved:
            return {
                "answer": "Maaf, data katalog produk belum tersedia saat ini.",
                "retrieved_items": [],
                "fallback_to_manual": True,
            }

        lines = ["Berdasarkan katalog Toko Listrik Bina Harja, produk yang paling relevan:"]
        for item in retrieved:
            lines.append(
                f"- [{item['sku']}] {item['name']} (Kategori: {item['category']}, Harga: Rp{item['price']})"
            )

        return {
            "answer": "\n".join(lines),
            "retrieved_items": [
                {
                    "product_id": it["product_id"],
                    "sku": it["sku"],
                    "name": it["name"],
                    "price": it["price"],
                    "score": it["retrieval_score"],
                }
                for it in retrieved
            ],
            "fallback_to_manual": False,
        }
