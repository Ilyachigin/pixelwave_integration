from pydantic import BaseModel, ConfigDict


class GatewayCallback(BaseModel):
    model_config = ConfigDict(extra='allow')
    orderId: str
    amount: int
    currency: str
    status: str
