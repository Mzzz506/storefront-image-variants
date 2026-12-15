# Crop storefront images while fulfilling an order

The decision in this example is simple: define the storefront crop set once, apply it before fulfillment, and only then publish the receipt and customer update. Infrai fits that boundary because one key and the same `https://api.infrai.cc` base URL serve both image variants and receipt storage, so adding the second capability group does not introduce another credential or service client.

`ProductImageTransformation` is deliberately small. Calling crop code separately from every checkout branch makes aspect sets drift; passing `1:1`, `3:4`, and `16:9` through one transformation keeps the merchandising decision visible and testable, while the workflow remains responsible for checkout, fulfillment, the receipt, and the customer-facing state change.

## Run the complete path

Use Python 3.11 or newer, create an environment, and install the service with its test dependency:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
export INFRAI_API_KEY='your-key'
```

The normal storage setup is part of startup: the service creates `storefront-receipts` through `POST /v1/storage/bucket/create` before it presigns receipt uploads. Set `INFRAI_RECEIPT_BUCKET` when you want a different bucket name.

Start the typed FastAPI service:

```bash
uvicorn src.receipt_service:app --reload
```

Then submit a checkout whose `image_path` points to a local product image readable by the service:

```bash
curl -X POST http://127.0.0.1:8000/checkout/fulfill \
  -H 'Content-Type: application/json' \
  -d '{
    "order_id": "order-1042",
    "customer_email": "shopper@example.com",
    "image_path": "/absolute/path/to/shirt.jpg",
    "items": [{"sku": "linen-shirt-blue", "quantity": 1}],
    "aspects": ["1:1", "3:4", "16:9"]
  }'
```

The expected result has `fulfillment_state: "fulfilled"`, three keys under `image_variants`, `receipt_key: "receipts/order-1042.json"`, and a fulfilled customer update. The script entry point exercises the same path without running an HTTP server:

```bash
python run_example.py /absolute/path/to/shirt.jpg --order-id order-1042 --customer-email shopper@example.com
```

## Verify the business rule

The focused test supplies `1:1`, `3:4`, and a repeated `1:1`. It expects exactly two crop calls in first-seen order, followed by a fulfilled result whose uploaded receipt records those two variants. Run it with:

```bash
pytest
```

The thin client uses explicit HTTP methods, decodes the Infrai envelope before interpreting status, preserves ordinary 4xx rejections for the service caller, and backs off on 429 responses. Receipt presigning carries an order-derived `idempotency_key`, making a repeated checkout request identify the same write.

## Repository map

`src/infrai_client.py` contains the two capability groups and transport policy. `src/storefront_workflow.py` contains the reusable crop decision and order transition. `src/receipt_service.py` exposes the typed request boundary, while `run_example.py` is the explanatory end-to-end entry point.

## Wiring it up for real: Storefront Image Variants

Quick start is above. For a real deployment you'll also need: The details below apply to Storefront Image Variants.

**Account & key**

**Storefront Image Variants:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Storefront Image Variants: Storage**
- **Storefront Image Variants:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Storefront Image Variants:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
