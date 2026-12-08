import urllib.request
import json


def post_json(url, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


ooc_queries = [
    "Bagaimana cara membuat nasi goreng spesial?",
    "Bagaimana prakiraan cuaca dan hujan di Wonosobo hari ini?",
    "Film apa yang sedang tayang di bioskop minggu ini?",
    "Siapa pemenang pertandingan sepak bola tadi malam?",
    "Apa berita terbaru soal pemilu dan kebijakan presiden?",
    "Apakah harga saham atau bitcoin sedang naik hari ini?",
    "Obat apa yang bagus untuk meredakan sakit kepala?",
    "Buatkan puisi pendek tentang senja di pegunungan.",
    "Bagaimana cara memasak rendang sapi agar empuk?",
    "Buatkan cerpen fiksi ilmiah tentang perjalanan ke Mars.",
]

print("=== UJI 10 OUT-OF-CONTEXT ===")
for i, q in enumerate(ooc_queries, 1):
    res = post_json("http://127.0.0.1:8000/api/v1/ai/parse-transaction", {"raw_text": q})
    print(f"{i:02d}. status={res['status']} | fallback={res['fallback_to_manual']} | {q}")

print("\n=== UJI INCOMPLETE & PARSED ===")
for txt in ["beli saklar tanam bayar tunai", "jual 2 Philip LED 3W dan 5 Broco Plafon, bayar QRIS"]:
    res = post_json("http://127.0.0.1:8000/api/v1/ai/parse-transaction", {"raw_text": txt})
    data = res.get("data") or {}
    print(txt, "->", res["status"], res["missing_fields"], data.get("total_amount"))