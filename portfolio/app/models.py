from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Portfolio(Base):
    __tablename__ = "portfolios"
    __table_args__ = (
        CheckConstraint("cash >= 0", name="ck_portfolio_cash_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)   # nessuna ForeignKey: gli utenti stanno nel database di users
    cash: Mapped[Decimal] = mapped_column(Numeric(14, 2))


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "symbol", name="uq_position_portfolio_symbol"),
        CheckConstraint("quantity >= 0", name="ck_position_quantity_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
    symbol: Mapped[str] = mapped_column(String(16))
    quantity: Mapped[int]


class AppliedOrder(Base):
    __tablename__ = "applied_orders"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_applied_quantity_positive"),
        CheckConstraint("side IN ('BUY', 'SELL')", name="ck_applied_side"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[str] = mapped_column(unique=True)   # idempotency key
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"))
    symbol: Mapped[str] = mapped_column(String(16))
    side: Mapped[str] = mapped_column(String(4))
    quantity: Mapped[int]
    price: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    price_date: Mapped[date]