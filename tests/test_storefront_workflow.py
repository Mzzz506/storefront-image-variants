from pathlib import Path
from typing import Any

from storefront_workflow import (
    CheckoutItem,
    CheckoutRequest,
    CheckoutWorkflow,
    ProductImageTransformation,
)


class RecordingInfrai:
    def __init__(self) -> None:
        self.crops: list[str] = []
        self.uploaded_receipt = b""

    def smart_crop(self, image_path: Path, aspect: str) -> dict[str, Any]:
        self.crops.append(aspect)
        return {"asset_id": f"crop-{aspect}"}

    def presign_receipt_put(
        self, bucket: str, key: str, idempotency_key: str
    ) -> dict[str, Any]:
        assert bucket == "receipts"
        assert key == "receipts/order-7.json"
        assert idempotency_key == "receipt-order-7"
        return {"url": "https://uploads.example.test/receipt", "method": "POST", "fields": {"key": key}}

    def put_presigned(self, signed: dict[str, Any], content: bytes) -> None:
        assert signed["method"] == "POST"
        assert signed["fields"] == {"key": "receipts/order-7.json"}
        self.uploaded_receipt = content


def test_checkout_crops_unique_aspects_before_fulfillment_and_receipt() -> None:
    recorder = RecordingInfrai()
    workflow = CheckoutWorkflow(
        recorder, ProductImageTransformation(recorder), bucket="receipts"
    )

    result = workflow.fulfill(
        CheckoutRequest(
            order_id="order-7",
            customer_email="reader@example.com",
            image_path=Path("catalog-shirt.jpg"),
            items=[CheckoutItem(sku="shirt", quantity=2)],
            aspects=["1:1", "3:4", "1:1"],
        )
    )

    assert recorder.crops == ["1:1", "3:4"]
    assert result.fulfillment_state == "fulfilled"
    assert result.customer_update.state == "fulfilled"
    assert result.receipt_key == "receipts/order-7.json"
    assert b'"variant_aspects":["1:1","3:4"]' in recorder.uploaded_receipt
