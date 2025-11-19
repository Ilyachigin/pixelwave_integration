from fastapi import APIRouter, Header

from schemas.payment import PaymentRequest
from schemas.status import GatewayStatus
from schemas.callback import GatewayCallback
from gateway.handler import (
    handle_pay,
    handle_status,
    handle_callback
)

router = APIRouter()


@router.post("/pay")
async def pay(data: PaymentRequest):
    return await handle_pay(data)

@router.post("/status")
async def status(data: GatewayStatus):
    return await handle_status(data)


@router.post("/callback")
async def callback(data: GatewayCallback, authorization: str | None = Header(default=None)):
    return await handle_callback(data, authorization)

