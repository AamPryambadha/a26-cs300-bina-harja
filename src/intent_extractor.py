import re
from typing import Literal, Optional

from src.preprocess import normalize_text

IntentType = Literal["transaction", "catalog_qa", "out_of_scope", "unknown"]

OUT_OF_SCOPE_KEYWORDS = [
    "resep",
    "masak",
    "nasi goreng",
    "cuaca",
    "hujan",
    "film",
    "bioskop",
    "sepak bola",
    "bola",
    "presiden",
    "pemilu",
    "saham",
    "bitcoin",
    "obat",
    "sakit kepala",
    "puisi",
    "cerpen",
]

CATALOG_QA_KEYWORDS = [
    "apa saja",
    "daftar",
    "katalog",
    "harga",
    "berapa",
    "spesifikasi",
    "merk",
    "merek",
    "kategori",
    "rekomendasi",
    "tersedia",
    "ada apa",
    "jual apa",
    "tipe",
]

TRANSACTION_KEYWORDS = [
    "jual",
    "beli",
    "transaksi",
    "bayar",
    "qris",
    "tunai",
    "cash",
    "pesan",
    "order",
]


def sku_to_backend_product_id(sku: str) -> int:
    """Mengonversi SKU 'P0001'-'P0020' menjadi integer product_id 1-20 sesuai konvensi DB/DS."""
    match = re.search(r"(\d+)$", sku or "")
    return int(match.group(1)) if match else 0


def classify_intent(clean_text: str, matched_count: int) -> IntentType:
    """Mengklasifikasikan intent input kasir/pengguna sebelum diproses lebih lanjut."""
    if not clean_text:
        return "unknown"
    if any(kw in clean_text for kw in OUT_OF_SCOPE_KEYWORDS):
        return "out_of_scope"
    if matched_count > 0:
        if any(kw in clean_text for kw in CATALOG_QA_KEYWORDS) and not any(
            kw in clean_text for kw in TRANSACTION_KEYWORDS
        ):
            return "catalog_qa"
        return "transaction"
    if any(kw in clean_text for kw in CATALOG_QA_KEYWORDS):
        return "catalog_qa"
    if any(kw in clean_text for kw in TRANSACTION_KEYWORDS):
        return "transaction"
    return "out_of_scope"


def extract_payment_method(clean_text: str, allowed_methods: list[str]) -> Optional[str]:
    """Mendeteksi metode pembayaran yang diizinkan dari teks input."""
    allowed_lower = {m.lower(): m for m in allowed_methods}
    if "qris" in clean_text and "qris" in allowed_lower:
        return allowed_lower["qris"]
    if ("tunai" in clean_text or "cash" in clean_text) and "tunai" in allowed_lower:
        return allowed_lower["tunai"]
    return None


def extract_quantity_near_alias(clean_text: str, alias: str) -> Optional[int]:
    """Mencari angka kuantitas di sekitar alias produk yang cocok."""
    unit_pattern = r"(?:pcs|pc|unit|buah|bh|meter|m|roll|pack|box)?"
    patterns = [
        rf"\b(\d+)\s*{unit_pattern}\s*x?\s*{re.escape(alias)}\b",
        rf"\b{re.escape(alias)}\s*x?\s*(\d+)\s*{unit_pattern}\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, clean_text)
        if match:
            qty = int(match.group(1))
            if qty > 0:
                return qty
    return None


def _build_item_record(
    product: dict,
    raw_label: str,
    qty: Optional[int],
    confidence: float,
) -> dict:
    """Menyusun dictionary item hasil pencocokan katalog."""
    sku = product["product_id"]
    backend_pid = sku_to_backend_product_id(sku)
    unit_price = int(product["price"])
    needs_review = confidence < 0.80
    warning_message = (
        "Perlu verifikasi kasir: kecocokan nama produk atau jumlah di bawah ambang batas 0.80."
        if needs_review
        else None
    )
    return {
        "raw_item_text": f"{qty} {raw_label}".strip() if qty else raw_label,
        "product_id": backend_pid,
        "sku": sku,
        "canonical_product_name": product["canonical_name"],
        "category": product["category"],
        "quantity": qty,
        "unit_price": unit_price,
        "subtotal": qty * unit_price if qty is not None else None,
        "confidence": round(confidence, 2),
        "needs_review": needs_review,
        "warning_message": warning_message,
    }


def match_catalog_items(clean_text: str, catalog: list[dict]) -> list[dict]:
    """Mencocokkan produk pada katalog kanonikal dengan prioritas alias terpanjang."""
    candidates: list[tuple[str, dict]] = []
    for product in catalog:
        for alias in product.get("aliases", []):
            norm_alias = normalize_text(alias)
            if norm_alias:
                candidates.append((norm_alias, product))

    candidates.sort(key=lambda item: len(item[0]), reverse=True)

    used_skus: set[str] = set()
    occupied_spans: list[tuple[int, int]] = []
    matches: list[dict] = []

    for alias, product in candidates:
        sku = product.get("product_id", "")
        if not sku or sku in used_skus:
            continue

        matched_for_alias = False
        for match in re.finditer(rf"(?<!\w){re.escape(alias)}(?!\w)", clean_text):
            start, end = match.span()
            if any(not (end <= s or start >= e) for s, e in occupied_spans):
                continue

            qty = extract_quantity_near_alias(clean_text, alias)
            is_exact_canonical = alias == normalize_text(product.get("canonical_name", ""))
            confidence = (0.92 if is_exact_canonical else 0.84) if qty is not None else (
                0.72 if is_exact_canonical else 0.62
            )

            used_skus.add(sku)
            occupied_spans.append((start, end))
            matches.append(_build_item_record(product, alias, qty, confidence))
            matched_for_alias = True
            break

        if not matched_for_alias:
            alias_words = alias.split()
            if len(alias_words) >= 2 and len(alias) >= 8:
                short_prefix = " ".join(alias_words[:-1])
                if len(short_prefix) >= 8:
                    prefix_match = re.search(
                        rf"(?<!\w){re.escape(short_prefix)}(?!\w)", clean_text
                    )
                    if prefix_match:
                        start, end = prefix_match.span()
                        if not any(not (end <= s or start >= e) for s, e in occupied_spans):
                            qty = extract_quantity_near_alias(clean_text, short_prefix)
                            confidence = 0.78 if qty is not None else 0.65
                            used_skus.add(sku)
                            occupied_spans.append((start, end))
                            matches.append(
                                _build_item_record(
                                    product, prefix_match.group(0), qty, confidence
                                )
                            )

    return matches