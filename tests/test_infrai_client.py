import base64
import json

import httpx

from infrai_client import InfraiClient


def test_smart_crop_sends_local_image_as_json(tmp_path):
    image = tmp_path / "product.png"
    image.write_bytes(b"image bytes")
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(200, json={"ok": True, "data": {"asset_id": "crop"}})

    client = InfraiClient("test", transport=httpx.MockTransport(respond))
    try:
        assert client.smart_crop(image, "4:5") == {"asset_id": "crop"}
    finally:
        client.close()

    request = requests[0]
    assert request.method == "POST"
    assert request.url.path == "/v1/image/smart_crop"
    assert request.headers["Content-Type"] == "application/json"
    payload = json.loads(request.content)
    assert set(payload) == {"image", "aspect"}
    assert payload["aspect"] == "4:5"
    assert set(payload["image"]) == {"base64"}
    assert base64.b64decode(payload["image"]["base64"]) == image.read_bytes()


def test_presigned_post_upload_preserves_fields_and_file(monkeypatch):
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(204)

    def upload(**kwargs):
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            return client.request(**kwargs)

    monkeypatch.setattr(httpx, "request", upload)
    client = InfraiClient("test")
    try:
        client.put_presigned(
            {"url": "https://uploads.example.test/receipt", "method": "POST",
             "fields": {"key": "receipts/order.json", "policy": "signed-policy"}},
            b'{"order_id":"order"}',
        )
    finally:
        client.close()
    request = requests[0]
    assert request.method == "POST"
    assert request.headers["Content-Type"].startswith("multipart/form-data;")
    assert b'name="key"\r\n\r\nreceipts/order.json' in request.content
    assert b'name="policy"\r\n\r\nsigned-policy' in request.content
    assert b'{"order_id":"order"}' in request.content
    assert "authorization" not in request.headers
