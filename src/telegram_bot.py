import os
import time
import requests

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "9210839484:AAGudXXpZtj2yGc0YPN_uUem4q5QPJ3sfKQ")
API_BASE = os.getenv("AI_SERVICE_URL", "http://127.0.0.1:8000")
POLL_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


def route_message(text: str) -> str:
    # 1. Coba parsing transaksi terlebih dahulu
    try:
        tx_res = requests.post(
            f"{API_BASE}/api/v1/ai/parse-transaction",
            json={"raw_text": text},
            timeout=10,
        )
        if tx_res.status_code == 200:
            tx = tx_res.json()
            status = tx.get("status")
            if status == "parsed":
                data = tx.get("data") or {}
                items = data.get("items") or []
                lines = ["Draf Transaksi Terdeteksi:"]
                for it in items:
                    lines.append(
                        f"- {it.get('canonical_product_name')} x{it.get('quantity')} = Rp{it.get('subtotal')}"
                    )
                lines.append(f"Metode: {data.get('payment_method') or '-'}")
                lines.append(f"Total: Rp{data.get('total_amount') or 0}")
                return "\n".join(lines)
            if status == "incomplete":
                missing = ", ".join(tx.get("missing_fields") or [])
                return (
                    f"Data transaksi belum lengkap ({missing}). "
                    "Silakan lengkapi jumlah barang atau gunakan input manual."
                )
    except Exception:
        pass

    # 2. Jika bukan transaksi lengkap, arahkan ke tanya jawab katalog (RAG)
    try:
        cat_res = requests.post(
            f"{API_BASE}/api/v1/ai/ask-catalog",
            json={"question": text},
            timeout=10,
        )
        if cat_res.status_code == 200:
            cat = cat_res.json()
            return cat.get("answer") or "Maaf, tidak ada jawaban katalog."
    except Exception:
        return "Layanan AI sedang tidak dapat dihubungi. Pastikan server FastAPI aktif atau gunakan input manual."

    return "Maaf, pesan tidak dapat diproses."


def send_message(chat_id: int, text: str) -> None:
    requests.post(
        f"{POLL_URL}/sendMessage",
        json={"chat_id": chat_id, "text": text},
        timeout=10,
    )


def run_polling() -> None:
    if not BOT_TOKEN.strip() or "MASUKKAN_TOKEN" in BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN belum diatur.")

    offset = None
    print("Bot Telegram @bina_harja_ai_bot aktif (polling)...")
    while True:
        try:
            params = {"timeout": 25}
            if offset is not None:
                params["offset"] = offset
            resp = requests.get(f"{POLL_URL}/getUpdates", params=params, timeout=30).json()
            for upd in resp.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                text = (msg.get("text") or "").strip()
                chat_id = (msg.get("chat") or {}).get("id")
                if chat_id and text:
                    if text == "/start":
                        send_message(
                            chat_id,
                            "Halo! Kirim catatan transaksi (contoh: 'jual 2 Philip LED 3W bayar tunai') atau tanya produk/harga katalog Toko Listrik Bina Harja.",
                        )
                    else:
                        reply = route_message(text)
                        send_message(chat_id, reply)
        except Exception as exc:
            print("Polling error:", exc)
            time.sleep(3)


if __name__ == "__main__":
    run_polling()
