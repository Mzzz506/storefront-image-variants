from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from .infrai_client import InfraiClient, InfraiError
from .storefront_workflow import (
    CheckoutRequest,
    CheckoutResult,
    CheckoutWorkflow,
    ProductImageTransformation,
)

BUCKET = os.environ.get("INFRAI_RECEIPT_BUCKET", "storefront-receipts")
client: InfraiClient | None = None
workflow: CheckoutWorkflow | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global client, workflow
    api_key = os.environ["INFRAI_API_KEY"]
    client = InfraiClient(api_key=api_key, base_url="https://api.infrai.cc")
    client.create_bucket(BUCKET)
    workflow = CheckoutWorkflow(client, ProductImageTransformation(client), BUCKET)
    yield
    client.close()


app = FastAPI(title="Storefront image and receipt workflow", lifespan=lifespan)


@app.post("/checkout/fulfill", response_model=CheckoutResult)
def fulfill_checkout(checkout: CheckoutRequest) -> CheckoutResult:
    if workflow is None:
        raise HTTPException(status_code=503, detail="Service is starting")
    try:
        return workflow.fulfill(checkout)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except InfraiError as exc:
        status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(
            status_code=status,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
