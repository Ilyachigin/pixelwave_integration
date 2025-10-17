from datetime import datetime
import copy

from typing import Dict
import config

BANK_NAME = "Бакай Банк (Кыргызстан)"  # client requirement


def gateway_pay_body(business_data: Dict) -> Dict:
    return {
        "orderId": business_data.get("payment", {}).get("token"),
        "amount": business_data.get("payment", {}).get("amount") / 100,
        "currency": business_data.get("payment", {}).get("currency"),
        "webhook_url": f"{config.BASE_URL}/callback"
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
            "gateway": "Metricengine",
            "request": {
                "url": request_url,
                "params": mask_data(request_data)
            },
            "status": response.get("status_code"),
            "response": mask_data(gateway_response),
            "kind": kind,
            "created_at": datetime.now().isoformat(),
            "duration": response.get("duration")
        }
    ]


def mask_data(data: dict) -> dict:
    masked = copy.deepcopy(data)

    if "card_number" in masked:
        pan = masked.get("card_number", "")
        if len(pan) >= 10:
            masked["card_number"] = f"{pan[:6]}******{pan[-4:]}"
        else:
            masked["card_number"] = "************"

    return masked


def gateway_status_param(data: dict) -> dict:
    return {
        "orderId" :data.get("payment").get("gateway_token")
    }


def gateway_callback_body(data: dict) -> tuple[str | None, dict[str, str | int]]:
    token = data.get("orderId")
    response = {
        "response": "ok",
        "duration": 0.01, # dummy value for duration
        "status_code": 200
    }

    callback_body = {
        "status": status_mapping(data.get("status")),
        "currency": data.get("currency"),
        "amount": data.get("amount") * 100,
        "logs": response_logs_params("callback", f"{config.BASE_URL}/callback", data, response)
    }

    return token, callback_body


def gateway_pay_response(request_type: str, response: dict, request_url: str, request_data: dict, redirect_data: dict) -> Dict:
    gateway_response = response.get("response")
    token = gateway_response.get("orderId")
    result = status_mapping(gateway_response.get("status"))
    requisite_object = requisite_data(gateway_response)

    response = {
        "status": "OK",
        "gateway_token": token,
        "result": result,
        "requisites": requisite_object,
        "redirectRequest": response_redirect_params(redirect_data),
        "logs": response_logs_params(request_type, request_url, request_data, response)
    }

    return response


def requisite_data(response: dict) -> dict:
        return {
            "card": response.get("card_number", ""),
            "holder": response.get("name", ""),
            "bank_name": BANK_NAME
        }


def gateway_status_response(response: dict, request_url: str, request_data: dict):
    payment = response.get("response", {})
    status = status_mapping(payment.get("status"))
    amount = payment.get("amount") * 100
    currency = payment.get("currency")

    if status == 'declined':
        details = payment.get("message")
    else:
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
    gateway_response = response.get("body")
    reason = gateway_response.get("message") or response.get("reason")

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
    approved_status = "approved"
    declined_status = "declined"

    mapping = {
        "success": approved_status,
        "failed": declined_status,
        "error": declined_status
    }

    return mapping.get(status, "pending")
