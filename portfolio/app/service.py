from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import users_client
from app.config import INITIAL_CASH
from app.models import AppliedOrder, Portfolio, Position
from app.schemas import PortfolioOut, PositionOut
from app.users_client import UsersUnavailableError


class UserNotFoundError(Exception):
    pass


class PortfolioAlreadyExistsError(Exception):
    pass


class PortfolioNotFoundError(Exception):
    pass


def _normalize_email(email: str) -> str:
    return email.strip().lower()          # stessa regola di users


def _to_out(session: Session, portfolio: Portfolio) -> PortfolioOut:
    rows = session.scalars(
        select(Position)
        .where(Position.portfolio_id == portfolio.id, Position.quantity > 0)
        .order_by(Position.symbol)
    ).all()
    return PortfolioOut(
        email=portfolio.email,
        cash=portfolio.cash,
        positions=[PositionOut.model_validate(row) for row in rows],
    )


def open_portfolio(session: Session, email: str) -> PortfolioOut:
    normalized = _normalize_email(email)

    # prima la chiamata remota, poi il database
    canonical = users_client.get_user_email(normalized)
    if canonical is None:
        raise UserNotFoundError(f"Utente {normalized} non trovato")

    if session.scalar(select(Portfolio).where(Portfolio.email == canonical)) is not None:
        raise PortfolioAlreadyExistsError(f"Il portafoglio di {canonical} esiste già")

    portfolio = Portfolio(email=canonical, cash=INITIAL_CASH)
    session.add(portfolio)
    try:
        session.commit()
    except IntegrityError:                # vincolo unique per concorrenza
        session.rollback()
        raise PortfolioAlreadyExistsError(f"Il portafoglio di {canonical} esiste già")
    session.refresh(portfolio)
    return _to_out(session, portfolio)


def get_portfolio(session: Session, email: str) -> PortfolioOut:
    normalized = _normalize_email(email)
    portfolio = session.scalar(select(Portfolio).where(Portfolio.email == normalized))
    if portfolio is None:
        raise PortfolioNotFoundError(f"Portafoglio di {normalized} non trovato")
    return _to_out(session, portfolio)


# ---------------------------------------------------------------- apply_order

class InvalidOrderError(Exception):
    pass


@dataclass
class ApplyResult:
    status: str          # "APPLIED" o "REJECTED"
    reason: str          # vuoto se APPLIED
    price: Decimal
    price_date: date


PRICE_STEP = Decimal("0.0001")   # i prezzi si salvano e si restituiscono con 4 decimali
CENT = Decimal("0.01")           # l'importo di un ordine si arrotonda al centesimo


def _applied_result(done: AppliedOrder) -> ApplyResult:
    return ApplyResult("APPLIED", "", done.price, done.price_date)


def _reject(session: Session, reason: str, price: Decimal, price_date: date) -> ApplyResult:
    session.rollback()                       # niente è cambiato: si rilascia anche il lock
    return ApplyResult("REJECTED", reason, price, price_date)


def apply_order(session: Session, order_id: str, email: str, symbol: str, side: str,
                quantity: int, price: Decimal, price_date: date) -> ApplyResult:
    """Applica un ordine al portafoglio al massimo una volta, in una sola transazione."""
    normalized = _normalize_email(email)
    symbol = symbol.strip().upper()
    side = side.strip().upper()
    if not order_id.strip():
        raise InvalidOrderError("order_id mancante")
    if not symbol:
        raise InvalidOrderError("simbolo mancante")
    if side not in ("BUY", "SELL"):
        raise InvalidOrderError("side deve essere BUY o SELL")
    if quantity <= 0:
        raise InvalidOrderError("la quantità deve essere maggiore di zero")
    if not price.is_finite() or price <= 0:
        raise InvalidOrderError("il prezzo deve essere un numero positivo")
    price = price.quantize(PRICE_STEP)
    amount = (price * quantity).quantize(CENT, rounding=ROUND_HALF_UP)

    # Blocco la riga del portafoglio: da qui gli ordini dello stesso utente passano uno alla volta.
    portfolio = session.scalar(
        select(Portfolio).where(Portfolio.email == normalized).with_for_update() 
    )
    if portfolio is None:
        return _reject(session, "NO_PORTFOLIO", price, price_date)

    # Duplicate filtering: se order_id c'è già un'altra richiesta l'ha applicato.
    # Si restituisce lo stesso risultato senza toccare il portafoglio.
    done = session.scalar(select(AppliedOrder).where(AppliedOrder.order_id == order_id))
    if done is not None:
        session.rollback()
        return _applied_result(done)

    # Regole di dominio: cash e quantità non diventano mai negativi.
    position = session.scalar(
        select(Position).where(Position.portfolio_id == portfolio.id, Position.symbol == symbol)
    )
    if side == "BUY":
        if portfolio.cash < amount:
            return _reject(session, "INSUFFICIENT_CASH", price, price_date)
        portfolio.cash -= amount
        if position is None:
            session.add(Position(portfolio_id=portfolio.id, symbol=symbol, quantity=quantity))
        else:
            position.quantity += quantity
    else:
        if position is None or position.quantity < quantity:
            return _reject(session, "INSUFFICIENT_QUANTITY", price, price_date)
        position.quantity -= quantity
        portfolio.cash += amount

    # Il registro e le modifiche al portafoglio vengono salvati insieme: o tutto o niente.
    session.add(AppliedOrder(
        order_id=order_id, portfolio_id=portfolio.id, symbol=symbol, side=side,
        quantity=quantity, price=price, price_date=price_date,
    ))
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        done = session.scalar(select(AppliedOrder).where(AppliedOrder.order_id == order_id))
        if done is not None:
            return _applied_result(done)
        raise
    return ApplyResult("APPLIED", "", price, price_date)