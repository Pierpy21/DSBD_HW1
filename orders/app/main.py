import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models
from app.clients import market_data, portfolio, users
from app.config import REPLY_DELAY
from app.db import Base, engine, get_session
from app.models import Order
from app.schemas import OrderIn, OrderOut

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("orders-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Orders Service", lifespan=lifespan)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id          # lo leggono gli endpoint, per inoltrarlo
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        logger.info("request_id=%s method=%s path=%s status=%s",
                    request_id, request.method, request.url.path, status_code)


@app.get("/health")
def health():
    return {"status": "ok"}


def find_by_key(session: Session, email: str, request_key: str) -> Order | None:
    return session.scalar(
        select(Order).where(Order.email == email, Order.request_key == request_key)
    )


def same_request(order: Order, email: str, symbol: str, side: str, quantity: int) -> Order:
    """La stessa chiave con un ordine diverso è un errore del client, non un retry."""
    if (order.email, order.symbol, order.side, order.quantity) != (email, symbol, side, quantity):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Idempotency-Key già usata per un ordine diverso",
        )
    return order


@app.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderIn,
    request: Request,
    idempotency_key: Annotated[str, Header(min_length=1, max_length=100)],
    session: Session = Depends(get_session),
):
    request_id = request.state.request_id
    email = payload.email.strip().lower()          # stessa regola di users e portfolio
    symbol = payload.symbol.strip().upper()

    # Duplicate filtering e history
    done = find_by_key(session, email, idempotency_key)
    if done is not None:
        return same_request(done, email, symbol, payload.side, payload.quantity)

    # chiamate remote: la connessione al database non resta occupata
    session.close()

    # L'utente deve esistere ancora: se è stato cancellato, i suoi dati restano (storico) ma non
    # si accettano nuovi ordini. Il controllo sta dopo la history: un retry di un ordine già
    # registrato continua a ricevere la stessa risposta.
    try:
        known_user = users.user_exists(email, request_id)
    except users.UsersUnavailableError as err:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(err))

    # prezzo: ultima chiusura da market-data
    latest = None
    if known_user:
        try:
            latest = market_data.get_latest(symbol, request_id)
        except market_data.MarketDataUnavailableError as err:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(err))

    if not known_user:
        reply = portfolio.ApplyReply("REJECTED", "USER_NOT_FOUND", None, None)
    elif latest is None:
        reply = portfolio.ApplyReply("REJECTED", "NO_PRICE", None, None)    # nessun prezzo: rifiutato
    else:
        price, price_date = latest
        #  La chiave identifica l'ordine anche per portfolio:
        #  se la risposta si perde e il client ripete, portfolio restituisce lo stesso risultato.
        try:
            reply = portfolio.apply_order(
                order_id=f"{email}:{idempotency_key}", email=email, symbol=symbol,
                side=payload.side, quantity=payload.quantity,
                price=price, price_date=price_date, request_id=request_id,
            )
        except portfolio.PortfolioUnavailableError as err:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"{err}: esito incerto, ripeti con la stessa Idempotency-Key",
            )

    # Se due richieste con la stessa chiave arrivano insieme, decide il vincolo unique.
    order = Order(
        request_key=idempotency_key, email=email, symbol=symbol, side=payload.side,
        quantity=payload.quantity, status=reply.status, reason=reply.reason or None,
        price=reply.price, price_date=reply.price_date,
    )
    session.add(order)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        done = find_by_key(session, email, idempotency_key)
        if done is not None:
            return same_request(done, email, symbol, payload.side, payload.quantity)
        raise
    session.refresh(order)
    logger.info("request_id=%s order=%s %s %s %s x%s -> %s %s", request_id, order.id, email,
                order.side, order.symbol, order.quantity, order.status, order.reason or "")

    # Simulazione di una risposta persa
    time.sleep(REPLY_DELAY)
    return order


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, session: Session = Depends(get_session)):
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Ordine {order_id} non trovato")
    return order


@app.get("/orders", response_model=list[OrderOut])
def list_orders(email: str, session: Session = Depends(get_session)):
    normalized = email.strip().lower()
    return session.scalars(
        select(Order).where(Order.email == normalized).order_by(Order.id)
    ).all()
