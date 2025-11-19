from pydantic import BaseModel, ConfigDict


class GatewayCallback(BaseModel):
    model_config = ConfigDict(extra='allow')
    id: str
    dateAdded: str
    dateUpdated: str
    typeOperation: str
    status: str
    idTransactionMerchant: str
    amount: float
    amountComission: float
    currency: str
    amountInCurrencyBalance: float
    amountComissionInCurrencyBalance: float
    exchangeRate: float