from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrderIn(BaseModel):
    email: EmailStr
    symbol: str = Field(min_length=1, max_length=16)
    side: Literal["BUY", "SELL"]
    quantity: int = Field(gt=0)


class OrderOut(BaseModel):
    id: int
    email: str
    symbol: str
    side: str
    quantity: int
    status: str                       # "APPLIED" o "REJECTED"
    reason: str | None                # motivo, solo se REJECTED
    price: Decimal | None             
    price_date: date | None 
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
