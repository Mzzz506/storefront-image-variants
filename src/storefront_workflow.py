from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field


class CheckoutItem(BaseModel):
    sku: str
    quantity: int = Field(gt=0)


class CheckoutRequest(BaseModel):
    order_id: str
    customer_email: str
    image_path: Path
    items: list[CheckoutItem] = Field(min_length=1)
    aspects: list[str] = Field(default=["1:1", "3:4", "16:9"], min_length=1)


class CustomerOrderUpdate(BaseModel):
    order_id: str
    state: Literal["fulfilled"]
    message: str


class CheckoutResult(BaseModel):
    order_id: str
    fulfillment_state: Literal["fulfilled"]
    image_variants: dict[str, dict[str, Any]]
    receipt_key: str
    customer_update: CustomerOrderUpdate


class ProductImageTransformation:
    def __init__(self, cropper: Any) -> None:
        self._cropper = cropper

    def render(self, image_path: Path, aspects: list[str]) -> dict[str, dict[str, Any]]:
        return {
            aspect: self._cropper.smart_crop(image_path, aspect)
            for aspect in dict.fromkeys(aspects)
        }


class CheckoutWorkflow:
    def __init__(self, client: Any, transformation: ProductImageTransformation, bucket: str) -> None:
        self._client = client
        self._transformation = transformation
        self._bucket = bucket

    def fulfill(self, checkout: CheckoutRequest) -> CheckoutResult:
        variants = self._transformation.render(checkout.image_path, checkout.aspects)
        receipt_key = f"receipts/{checkout.order_id}.json"
        update = CustomerOrderUpdate(
            order_id=checkout.order_id,
            state="fulfilled",
            message=f"Order {checkout.order_id} is fulfilled; your receipt is ready.",
        )
        receipt = {
            "order_id": checkout.order_id,
            "customer_email": checkout.customer_email,
            "items": [item.model_dump() for item in checkout.items],
            "fulfillment_state": update.state,
            "variant_aspects": list(variants),
        }
        signed = self._client.presign_receipt_put(
            self._bucket,
            receipt_key,
            idempotency_key=f"receipt-{checkout.order_id}",
        )
        self._client.put_presigned(
            signed,
            json.dumps(receipt, separators=(",", ":")).encode("utf-8"),
        )
        return CheckoutResult(
            order_id=checkout.order_id,
            fulfillment_state="fulfilled",
            image_variants=variants,
            receipt_key=receipt_key,
            customer_update=update,
        )
