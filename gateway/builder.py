import json
from datetime import datetime, timezone
import copy

from typing import Dict
import config

METHOD_LIST = {"card": "toCard", "sbp": "sbp"}


def gateway_pay_body(business_data: Dict) -> Dict:

    settings = business_data.get("settings", {})
    customer = business_data.get("params", {}).get("customer")
    payment = business_data.get("payment", {})
    extra_return_param = business_data.get("params", {}).get("extra_return_param")

    return {
        "clientID": customer.get("email"),
        "clientIP": customer.get("ip") or payment.get("ip"),
        "clientDateCreated": datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
        "paymentMethod": METHOD_LIST.get(extra_return_param.lower(), settings.get("method")),
        "idTransactionMerchant": payment.get("token"),
        "amount": payment.get("gateway_amount") / 100,
        "integrationMerhcnatData": {
            "webHook": f"{config.BASE_URL}/callback"
        }
    }


def response_redirect_params(redirect_data: dict) -> Dict:
    is_wrapped = redirect_data.get("wrapped_to_json_response")

    redirect_url = (
        redirect_data.get("processing_url")
        if is_wrapped
        else redirect_data.get("charge_page_url")
    )

    redirect_type = "get_with_processing" if is_wrapped else "post"

    return {
        "url": redirect_url,
        "type": redirect_type
    }


def response_logs_params(kind: str, request_url: str, request_data: dict, response: dict) -> list:
    gateway_response = response.get("response") or response.get("body") or response
    return [
        {
            "gateway": "Pixelwave",
            "request": {
                "url": request_url,
                "params": mask_data(request_data),
            },
            "status": response.get("status_code"),
            "response": mask_data(gateway_response),
            "kind": kind,
            "created_at": datetime.now().isoformat(),
            "duration": response.get("duration")
        }
    ]


def mask_data(data: dict | str) -> dict:
    masked = copy.deepcopy(data)

    if isinstance(masked, str):
        try:
            masked = json.loads(masked)
        except json.decoder.JSONDecodeError:
            return data

    data = masked.get("data", {})

    if data:
        payment_details = masked.get("data", {}).get("paymentDetailsData", {})

        if "number" in payment_details:
            pan = payment_details.get("number", "")
            if len(pan) >= 10:
                payment_details["number"] = f"{pan[:6]}******{pan[-4:]}"
            else:
                payment_details["number"] = "************"

    return masked


def gateway_status_param(data: dict) -> dict:
    return data.get("payment").get("gateway_token")


def gateway_callback_body(data: dict) -> tuple[str | None, dict[str, str | int]]:
    token = data.get("id")

    response = {
        "response": "ok",
        "duration": 0.01, # dummy value for duration
        "status_code": 200
    }

    callback_body = {
        "status": status_mapping(data.get("status")),
        "currency": data.get("currency"),
        "amount": int(data.get("amount") * 100),
        "logs": response_logs_params("callback", f"{config.BASE_URL}/callback", data, response)
    }

    return token, callback_body


def gateway_pay_response(request_type: str, response: dict, request_url: str, request_data: dict, redirect_data: dict) -> Dict:
    gateway_response = response.get("response", {})
    gateway_data = gateway_response.get("data", {})
    gateway_token = gateway_data.get("id")

    result = status_mapping(gateway_data.get("status"))
    requisite_object = requisite_data(gateway_response)

    response = {
        "status": "OK",
        "gateway_token": gateway_token,
        "result": result,
        "requisites": requisite_object,
        "redirectRequest": response_redirect_params(redirect_data),
        "logs": response_logs_params(request_type, request_url, request_data, response)
    }

    return response


def requisite_data(response: dict) -> dict:
    payment_details = response.get("data", {}).get("paymentDetailsData")

    requisite_details = {
        "holder": payment_details.get("nameMediator", ""),
        "bank_name": payment_details.get("bankName", "")
    }
    if payment_details.get("paymentMethod") == METHOD_LIST.get('card'):
        requisite_details["card"] = payment_details.get("number", "")
    else:
        requisite_details["pan"] = payment_details.get("number", "")
    return requisite_details



def gateway_status_response(response: dict, request_url: str, request_data: dict):
    payment_data = response.get("response", {}).get("data", {})
    status = status_mapping(payment_data.get("status"))
    amount = payment_data.get("amount") * 100
    currency = payment_data.get("currency")

    details = f'Transaction is {status}'

    response = {
        "result": "OK",
        "status": status,
        "details": details,
        "amount": amount,
        "currency": currency,
        "logs": response_logs_params('status', request_url, request_data, response)
    }
    return response


def gateway_decline_response(response: dict, request_url: str, request_data: dict):
    gateway_response = response.get("response", {})
    reason = gateway_response.get("result", {}).get("message")

    result = {
        "result": "OK",
        "status": 'declined',
        "details":  reason,
        "amount": request_data.get("amount"),
        "currency": request_data.get("currency"),
        "logs": response_logs_params('pay', request_url, request_data, response)
    }
    return result


def status_mapping(status: str) -> str:
    mapping = {
        "success": "approved",
        "failed": "declined"
    }

    return mapping.get(status, "pending")
