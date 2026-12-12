from contextlib import asynccontextmanager
import json
from pathlib import Path
from typing import Any, Literal, Optional, cast

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import joblib
from pydantic import BaseModel, Field

from src.intent_extractor import (
    OUT_OF_SCOPE_KEYWORDS,
    classify_intent,
    extract_payment_method,
    match_catalog_items,
)
from src.preprocess import CATALOG_OUTPUT_PATH, build_product_catalog, normalize_text
from src.rag_engine import CatalogRAGEngine

SENTIMENT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "sentiment_classifier.joblib"

CATALOG_CACHE: list[dict] = []
SENTIMENT_MODEL: Any = None
RAG_ENGINE: Optional[CatalogRAGEngine] = None


def _get_sentiment_model() -> Any:
    global SENTIMENT_MODEL
    if SENTIMENT_MODEL is not None:
        return SENTIMENT_MODEL
    if not SENTIMENT_MODEL_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="Model sentimen belum dilatih. Jalankan `python -m src.train_models` terlebih dahulu.",
        )
    SENTIMENT_MODEL = joblib.load(SENTIMENT_MODEL_PATH)
    return SENTIMENT_MODEL


def _get_rag_engine() -> CatalogRAGEngine:
    global RAG_ENGINE
    if RAG_ENGINE is not None:
        return RAG_ENGINE
    catalog_file = CATALOG_OUTPUT_PATH if CATALOG_OUTPUT_PATH.exists() else Path("data/processed/catalog_master.json")
    RAG_ENGINE = CatalogRAGEngine(catalog_path=catalog_file)
    return RAG_ENGINE


@asynccontextmanager
async def lifespan(app: FastAPI):
    global CATALOG_CACHE, RAG_ENGINE
    if not CATALOG_OUTPUT_PATH.exists():
        CATALOG_CACHE = build_product_catalog()
    else:
        with open(CATALOG_OUTPUT_PATH, "r", encoding="utf-8") as f:
            CATALOG_CACHE = json.load(f)
    RAG_ENGINE = CatalogRAGEngine(
        catalog_path=CATALOG_OUTPUT_PATH if CATALOG_OUTPUT_PATH.exists() else Path("data/processed/catalog_master.json")
    )
    yield


app = FastAPI(
    title="Toko Listrik Bina Harja - AI Service (A26-CS300)",
    version="0.2.1",
    description="REST API layanan Smart Text-to-Transaction, Guardrails, Asisten Katalog (RAG), dan Analisis Sentimen Alat Listrik.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StoreContext(BaseModel):
    merchant_name: str = "Toko Listrik Bina Harja"
    allowed_payment_methods: list[str] = ["Tunai", "QRIS"]


class ParseTransactionRequest(BaseModel):
    raw_text: str = Field(
        ...,
        min_length=1,
        examples=["jual 2 Philip LED 3W dan 5 Broco Plafon, bayar QRIS"],
    )
    store_context: Optional[StoreContext] = Field(default_factory=StoreContext)


class ParsedItem(BaseModel):
    raw_item_text: str
    product_id: int
    sku: str
    canonical_product_name: str
    category: str
    quantity: Optional[int]
    unit_price: int
    subtotal: Optional[int]
    confidence: float
    needs_review: bool = False
    warning_message: Optional[str] = None


class TransactionData(BaseModel):
    transaction_type: Literal["sale"] = "sale"
    payment_method: Optional[str] = None
    items: list[ParsedItem] = []
    total_amount: Optional[int] = None


class ParseTransactionResponse(BaseModel):
    status: Literal["parsed", "incomplete", "out_of_scope"]
    is_complete: bool
    needs_confirmation: bool
    message: str
    data: Optional[TransactionData] = None
    missing_fields: list[str] = []
    fallback_to_manual: bool = False


class CatalogAskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        examples=["Ada lampu LED apa saja dan berapa harganya?"],
    )


class CatalogAskResponse(BaseModel):
    status: Literal["answered", "out_of_scope"]
    answer: str
    matched_products: list[dict] = []
    fallback_to_manual: bool = False


class SentimentRequest(BaseModel):
    review_text: str = Field(
        ...,
        min_length=2,
        examples=["Lampu LED terang banget dan pelayanan kasir ramah"],
        description="Teks ulasan atau masukan pelanggan",
    )


class SentimentResponse(BaseModel):
    status: Literal["analyzed"]
    review_text: str
    sentiment: Literal["positif", "negatif"]
    confidence: float


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "bina-harja-ai-service",
        "version": "0.2.1",
        "catalog_items_loaded": len(CATALOG_CACHE),
    }


@app.get("/api/v1/ai/catalog")
def get_canonical_catalog():
    return {"total": len(CATALOG_CACHE), "items": CATALOG_CACHE}


@app.post("/api/v1/ai/parse-transaction", response_model=ParseTransactionResponse)
def parse_transaction(payload: ParseTransactionRequest):
    clean_text = normalize_text(payload.raw_text)
    if not clean_text:
        raise HTTPException(status_code=400, detail="Input raw_text tidak boleh kosong.")

    matched_dicts = match_catalog_items(clean_text, CATALOG_CACHE)
    intent = classify_intent(clean_text, len(matched_dicts))

    if intent == "out_of_scope" or not matched_dicts:
        return ParseTransactionResponse(
            status="out_of_scope",
            is_complete=False,
            needs_confirmation=False,
            message="Maaf, produk tidak dikenali dalam katalog Toko Listrik Bina Harja atau input di luar konteks transaksi.",
            data=None,
            missing_fields=[],
            fallback_to_manual=True,
        )

    allowed_methods = (
        payload.store_context.allowed_payment_methods
        if payload.store_context
        else ["Tunai", "QRIS"]
    )
    payment_method = extract_payment_method(clean_text, allowed_methods)

    matched_items: list[ParsedItem] = []
    missing_fields: list[str] = []

    for idx, item in enumerate(matched_dicts):
        if item["quantity"] is None:
            missing_fields.append(f"items[{idx}].quantity")
        matched_items.append(ParsedItem(**item))

    if missing_fields:
        return ParseTransactionResponse(
            status="incomplete",
            is_complete=False,
            needs_confirmation=True,
            message="Jumlah barang belum lengkap. Mohon lengkapi kuantitas sebelum transaksi disimpan.",
            data=TransactionData(
                payment_method=payment_method,
                items=matched_items,
                total_amount=None,
            ),
            missing_fields=missing_fields,
            fallback_to_manual=True,
        )

    total_amount = sum(item.subtotal or 0 for item in matched_items)
    has_review = any(item.needs_review for item in matched_items)

    return ParseTransactionResponse(
        status="parsed",
        is_complete=True,
        needs_confirmation=True,
        message=(
            "Draf transaksi berhasil diekstrak dengan catatan verifikasi pada beberapa item."
            if has_review
            else "Berhasil mengekstrak draf transaksi. Silakan periksa sebelum disimpan."
        ),
        data=TransactionData(
            payment_method=payment_method,
            items=matched_items,
            total_amount=total_amount,
        ),
        missing_fields=[],
        fallback_to_manual=False,
    )


@app.post("/api/v1/ai/ask-catalog", response_model=CatalogAskResponse)
def ask_catalog(payload: CatalogAskRequest):
    clean_q = normalize_text(payload.question)
    if not clean_q:
        raise HTTPException(status_code=400, detail="Pertanyaan tidak boleh kosong.")

    if any(kw in clean_q for kw in OUT_OF_SCOPE_KEYWORDS):
        return CatalogAskResponse(
            status="out_of_scope",
            answer="Maaf, saya hanya dapat membantu menjawab informasi katalog dan transaksi di Toko Listrik Bina Harja.",
            matched_products=[],
            fallback_to_manual=False,
        )

    engine = _get_rag_engine()
    rag_out = engine.generate_answer(clean_q, top_k=5)
    retrieved = rag_out.get("retrieved_items", [])

    # Jika tidak ada produk yang cukup relevan (skor sangat rendah / kosong), tolak sopan sebagai out_of_scope
    top_score = max((float(it.get("score", 0.0)) for it in retrieved), default=0.0)
    if not retrieved or top_score <= 0.0:
        return CatalogAskResponse(
            status="out_of_scope",
            answer="Maaf, pertanyaan tersebut di luar konteks produk alat listrik Toko Listrik Bina Harja.",
            matched_products=[],
            fallback_to_manual=False,
        )

    matched_products: list[dict] = []
    for it in retrieved:
        sku = it.get("sku")
        matched_full = next(
            (p for p in CATALOG_CACHE if str(p.get("product_id", "")).upper() == str(sku).upper()),
            None,
        )
        if matched_full:
            merged = dict(matched_full)
            merged["retrieval_score"] = it.get("score")
            matched_products.append(merged)
        else:
            matched_products.append(it)

    return CatalogAskResponse(
        status="answered",
        answer=rag_out["answer"],
        matched_products=matched_products,
        fallback_to_manual=bool(rag_out.get("fallback_to_manual", False)),
    )


@app.post("/api/v1/ai/analyze-sentiment", response_model=SentimentResponse)
def analyze_sentiment(payload: SentimentRequest):
    clean_review = normalize_text(payload.review_text)
    if not clean_review:
        raise HTTPException(status_code=400, detail="Teks ulasan tidak boleh kosong.")

    model = _get_sentiment_model()
    pred = cast(Literal["positif", "negatif"], model.predict([clean_review])[0])
    proba = float(max(model.predict_proba([clean_review])[0]))

    return SentimentResponse(
        status="analyzed",
        review_text=payload.review_text,
        sentiment=pred,
        confidence=round(proba, 2),
    )
