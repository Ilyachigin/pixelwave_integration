from pydantic import BaseModel


class StatusParams(BaseModel):
    gateway_token: str

class SettingsParams(BaseModel):
    auth_token: str

class GatewayStatus(BaseModel):
    settings: SettingsParams
    payment: StatusParams
    method_name: str

