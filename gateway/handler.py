import jwt
import base64
from fastapi import Response
from fastapi.encoders import jsonable_encoder
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes

import config
from client.http import send_request
from utils.db import DatabaseStorage
from schemas.payment import PaymentRequest
from schemas.callback import GatewayCallback
from schemas.status import GatewayStatus

from gateway.builder import (
    gateway_pay_body,
    gateway_status_param,
    gateway_pay_response,
    gateway_status_response,
    gateway_callback_body,
    gateway_decline_response
)

db = DatabaseStorage()


async def handle_pay(data: PaymentRequest):
    url = f"{config.GATEWAY_URL}/v1/get-card"
    raw_data = data.model_dump(exclude_none=True)

    gateway_payload = gateway_pay_body(raw_data)
    bearer_token = raw_data.get("payment", {}).get("merchant_private_key")

    settings_param = raw_data.get("settings", {})
    api_key = settings_param.get("api_key")
    headers = headers_param(api_key)

    response = send_request('POST', url, headers, jsonable_encoder(gateway_payload))
    if response.get('status') == 'ok':
        database_insert(response.get('response'), bearer_token)

    redirect_data = {
        "wrapped_to_json_response": settings_param.get("wrapped_to_json_response"),
        "processing_url": raw_data.get("processing_url"),
        "charge_page_url": raw_data.get("charge_page_url")
    }

    return response_handler('pay', response, url, gateway_payload, redirect_data)


async def handle_status(data: GatewayStatus):
    raw_data = data.model_dump(exclude_none=True)
    gateway_token = gateway_status_param(raw_data)
    url = f"{config.GATEWAY_URL}/v1/order/check"

    api_key = raw_data.get("settings").get("api_key")
    headers = headers_param(api_key)

    response = send_request('POST', url, headers, gateway_token)

    return response_handler('status', response, url, gateway_token)


async def handle_callback(data: GatewayCallback):
    raw_data = data.model_dump(exclude_none=True)
    bearer_token = db.get_token(raw_data.get("orderId"))

    if bearer_token:
        gateway_token, callback_body = gateway_callback_body(raw_data)

        secure_data = merchant_token_encrypt(bearer_token, config.SIGN_KEY)
        jwt_payload = {
            **callback_body,
            "secure": secure_data
        }
        jwt_token = callback_jwt(jwt_payload, config.SIGN_KEY)
        callback_headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/json"
        }

        url = f"{config.BUSINESS_URL}/callbacks/v2/gateway_callbacks/{gateway_token}"
        send_request('POST', url, callback_headers, callback_body)
    return Response(content="ok", status_code=200)


def callback_jwt(callback_body: dict, sign_key: str) -> str:
    return jwt.encode(
        payload=callback_body,
        key=sign_key,
        algorithm="HS512"
    )


def merchant_token_encrypt(merchant_token: str, sign_key: str) -> dict:
    def pad(data: bytes) -> bytes:
        pad_len = 16 - (len(data) % 16)
        return data + bytes([pad_len] * pad_len)

    key = sign_key.encode('utf-8')[:32]
    iv = get_random_bytes(16)

    cipher = AES.new(key, AES.MODE_CBC, iv)
    padded_data = pad(merchant_token.encode('utf-8'))
    encrypted = cipher.encrypt(padded_data)

    return {
        "encrypted_data": base64.b64encode(encrypted).decode('utf-8'),
        "iv_value": base64.b64encode(iv).decode('utf-8')
    }


def headers_param(api_key) -> dict:
    return {
        "api-key": api_key,
        "Content-Type": "application/json"
    }


def response_handler(request_type, response, url, body, redirect_data=None):
    if response["status"] == "ok":
        if request_type == "pay":
            return gateway_pay_response(request_type, response, url, body, redirect_data)
        elif request_type == "status":
            return gateway_status_response(response, url, body)
        return None
    else:
        return gateway_decline_response(response, url, body)


def database_insert(data, bearer_token):
    token = data.get("orderId")
    if token:
        db.insert_token(token, bearer_token)
        db.delete_old_tokens()

