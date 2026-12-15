from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from src.infrai_client import InfraiClient
from src.storefront_workflow import (
    CheckoutItem,
    CheckoutRequest,
    CheckoutWorkflow,
    ProductImageTransformation,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fulfill one checkout with image variants")
    parser.add_argument("image", type=Path)
    parser.add_argument("--order-id", default="order-1042")
    parser.add_argument("--customer-email", required=True)
    args = parser.parse_args()

    bucket = os.environ.get("INFRAI_RECEIPT_BUCKET", "storefront-receipts")
    client = InfraiClient(
        api_key=os.environ["INFRAI_API_KEY"], base_url="https://api.infrai.cc"
    )
    try:
        client.create_bucket(bucket)
        workflow = CheckoutWorkflow(client, ProductImageTransformation(client), bucket)
        result = workflow.fulfill(
            CheckoutRequest(
                order_id=args.order_id,
                customer_email=args.customer_email,
                image_path=args.image,
                items=[CheckoutItem(sku="linen-shirt-blue", quantity=1)],
                aspects=["1:1", "3:4", "16:9"],
            )
        )
        print(json.dumps(result.model_dump(), indent=2, default=str))
    finally:
        client.close()


if __name__ == "__main__":
    main()

