from __future__ import annotations

import base64
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx


@dataclass(frozen=True)
class InfraiError(Exception):
    code: str
    detail: dict[str, Any]
    status_code: int

    def __str__(self) -> str:
        return f"{self.code}: {self.detail.get('message', 'request rejected')}"


class InfraiClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.infrai.cc",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30.0,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        for attempt in range(4):
            response = self._client.request(method=method, url=path, **kwargs)
            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError("Infrai returned a non-JSON response")

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if response.status_code == 429 and attempt < 3:
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                raise InfraiError(
                    code=str(error.get("code", "REQUEST_REJECTED")),
                    detail=error,
                    status_code=response.status_code,
                )
            response.raise_for_status()
            return envelope.get("data") or {}
        raise RuntimeError("retry loop ended unexpectedly")

    def create_bucket(self, name: str) -> dict[str, Any]:
        return self._request(
            "POST", "/v1/storage/bucket/create", json={"name": name}
        )

    def smart_crop(self, image_path: Path, aspect: str) -> dict[str, Any]:
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        return self._request(
            "POST",
            "/v1/image/smart_crop",
            json={"image": {"base64": encoded}, "aspect": aspect},
        )

    def presign_receipt_put(
        self, bucket: str, key: str, idempotency_key: str
    ) -> dict[str, Any]:
        bucket_segment = quote(bucket, safe="")
        key_segment = quote(key, safe="")
        return self._request(
            "POST",
            f"/v1/storage/object/presign/{bucket_segment}/{key_segment}",
            json={
                "op": "put",
                "expires_seconds": 900,
                "content_type": "application/json",
                "max_bytes": 65536,
                "idempotency_key": idempotency_key,
            },
        )

    def put_presigned(self, signed: dict[str, Any], content: bytes) -> None:
        method = str(signed.get("method", "PUT")).upper()
        if method == "POST":
            response = httpx.request(
                method=method,
                url=str(signed["url"]),
                data=signed.get("fields", {}),
                files={"file": ("receipt.json", content, "application/json")},
                timeout=30.0,
            )
        else:
            response = httpx.request(
                method=method,
                url=str(signed["url"]),
                content=content,
                headers={"Content-Type": "application/json"},
                timeout=30.0,
            )
        response.raise_for_status()
