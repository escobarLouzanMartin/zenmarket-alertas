"""Busca publicaciones nuevas en Mercari y se las pasa al Worker de Cloudflare,
que filtra, recuerda lo ya visto y avisa por Telegram."""

import base64
import json
import os
import time
import uuid

import requests
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

WORKER_URL = os.environ["WORKER_URL"].rstrip("/")
INGEST_KEY = os.environ["INGEST_KEY"]
CHECKS = int(os.environ.get("CHECKS", "1"))
WAIT_SECONDS = 15 * 60
SEARCH_URL = "https://api.mercari.jp/v2/entities:search"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_dpop(url: str, method: str) -> str:
    key = ec.generate_private_key(ec.SECP256R1())
    nums = key.public_key().public_numbers()
    header = {
        "typ": "dpop+jwt",
        "alg": "ES256",
        "jwk": {"crv": "P-256", "kty": "EC", "x": b64url(nums.x.to_bytes(32, "big")), "y": b64url(nums.y.to_bytes(32, "big"))},
    }
    payload = {"iat": int(time.time()), "jti": str(uuid.uuid4()), "htu": url, "htm": method, "uuid": str(uuid.uuid4())}
    signing_input = f"{b64url(json.dumps(header).encode())}.{b64url(json.dumps(payload).encode())}"
    r, s = decode_dss_signature(key.sign(signing_input.encode(), ec.ECDSA(hashes.SHA256())))
    return f"{signing_input}.{b64url(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def search(keyword: str) -> list[dict]:
    body = {
        "userId": "",
        "pageSize": 60,
        "pageToken": "",
        "searchSessionId": uuid.uuid4().hex,
        "indexRouting": "INDEX_ROUTING_UNSPECIFIED",
        "thumbnailTypes": [],
        "searchCondition": {
            "keyword": keyword, "excludeKeyword": "", "sort": "SORT_CREATED_TIME", "order": "ORDER_DESC",
            "status": ["STATUS_ON_SALE"], "sizeId": [], "categoryId": [], "brandId": [], "sellerId": [],
            "priceMin": 0, "priceMax": 0, "itemConditionId": [], "shippingPayerId": [], "shippingFromArea": [],
            "shippingMethod": [], "colorId": [], "hasCoupon": False, "attributes": [], "itemTypes": [], "skuIds": [],
        },
        "defaultDatasets": ["DATASET_TYPE_MERCARI", "DATASET_TYPE_BEYOND"],
        "serviceFrom": "suruga",
        "withAuction": True,
    }
    headers = {"DPoP": make_dpop(SEARCH_URL, "POST"), "X-Platform": "web", "Content-Type": "application/json", "User-Agent": UA}
    resp = requests.post(SEARCH_URL, json=body, headers=headers, timeout=30)
    resp.raise_for_status()
    items = []
    for x in resp.json().get("items", []):
        shop = x.get("itemType") == "ITEM_TYPE_BEYOND"
        item_id = x["id"]
        items.append({
            "id": item_id,
            "title": x.get("name", ""),
            "price": int(x.get("price") or 0),
            "img": (x.get("thumbnails") or [None])[0],
            "url": f"https://jp.mercari.com/shops/product/{item_id}" if shop else f"https://jp.mercari.com/item/{item_id}",
            "zen": f"https://zenmarket.jp/en/product.aspx?shop=mercari&itemCode={item_id}",
            "auction": bool(x.get("auction")),
        })
    return items


def check() -> None:
    hdr = {"x-key": INGEST_KEY}
    keywords = requests.get(f"{WORKER_URL}/mercari-keywords", headers=hdr, timeout=30).json()["keywords"]
    results, errors = {}, {}
    for kw in keywords:
        try:
            results[kw] = search(kw)
            print(f"{kw}: {len(results[kw])} items")
        except Exception as e:  # noqa: BLE001
            errors[kw] = f"mercari: {e}"[:200]
            print(f"{kw}: ERROR {e}")
        time.sleep(1)
    out = requests.post(f"{WORKER_URL}/ingest", headers=hdr, json={"results": results, "errors": errors}, timeout=60)
    print("worker:", out.status_code, out.text[:500])
    if errors and not results:
        raise RuntimeError("Mercari no respondió a ninguna búsqueda")


def main() -> None:
    failed = 0
    for n in range(CHECKS):
        if n:
            time.sleep(WAIT_SECONDS)
        print(f"--- revisión {n + 1} de {CHECKS}", flush=True)
        try:
            check()
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"revisión fallida: {e}", flush=True)
    if failed == CHECKS:
        raise SystemExit("Fallaron todas las revisiones")


if __name__ == "__main__":
    main()
