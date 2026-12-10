from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr


class PortfolioCreate(BaseModel):
    email: EmailStr


class PositionOut(BaseModel):
    symbol: str
    quantity: int

    model_config = ConfigDict(from_attributes=True)


class PortfolioOut(BaseModel):
    email: str
    cash: Decimal
    positions: list[PositionOut]