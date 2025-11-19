from pydantic import BaseModel, HttpUrl
from typing import Optional, Dict, Any


class PaymentInfo(BaseModel):
    token: str
    gateway_amount: int
    gateway_currency: str
    ip: str
    merchant_private_key: str
    redirect_success_url: HttpUrl
    redirect_fail_url: HttpUrl


class SettingsParams(BaseModel):
    auth_token: str
    callback_token: str
    method: str
    wrapped_to_json_response: bool = False


class ParamsObject(BaseModel):
    customer: Optional[Dict[str, Any]]
    extra_return_param: Optional[str] = None


class PaymentRequest(BaseModel):
    settings: SettingsParams
    payment: PaymentInfo
    processing_url: Optional[HttpUrl]
    charge_page_url: Optional[HttpUrl]
    callback_url: Optional[HttpUrl]
    method_name: Optional[str]
    params: ParamsObject