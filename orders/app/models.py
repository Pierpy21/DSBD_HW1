from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        # la chiave di idempotenza vale per utente
        UniqueConstraint("email", "request_key", name="uq_order_email_request_key"),
        CheckConstraint("quantity > 0", name="ck_order_quantity_positive"),
        CheckConstraint("side IN ('BUY', 'SELL')", name="ck_order_side"),
        CheckConstraint("status IN ('APPLIED', 'REJECTED')", name="ck_order_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    request_key: Mapped[str] = mapped_column(String(100))   # Idempotency-Key 
    email: Mapped[str] = mapped_column(String(255))         
    symbol: Mapped[str] = mapped_column(String(16))
    side: Mapped[str] = mapped_column(String(4))
    quantity: Mapped[int]
    status: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str | None] = mapped_column(String(40))   # solo se REJECTED
    price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    price_date: Mapped[date | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
