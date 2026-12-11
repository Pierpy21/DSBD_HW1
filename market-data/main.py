import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

import models  # noqa: F401
import price_fetcher
import service
import users_client
from db import Base, engine, get_db
from schemas import (
    AveragePriceOut,
    LatestPriceOut,
    RefreshOut,
    WatchlistCreate,
    WatchlistItemOut,
    WatchlistOut,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("market-data-service")

REPLY_DELAY = float(os.getenv("REPLY_DELAY", "0"))
REFRESH_INTERVAL = int(os.getenv("REFRESH_INTERVAL", "86400"))


async def periodic_price_refresh() -> None:
    while True:
        await asyncio.sleep(REFRESH_INTERVAL)
        try:
            await asyncio.to_thread(service.refresh_all_watched_symbols)
        except Exception as err:
            logger.warning("Errore nel refresh periodico: %s", err)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    refresh_task = asyncio.create_task(periodic_price_refresh())
    yield
    refresh_task.cancel()
    with suppress(asyncio.CancelledError):
        await refresh_task


app = FastAPI(title="Market Data Service", lifespan=lifespan)


@app.middleware("http")
async def request_id_and_logging_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    request.state.request_id = request_id

    if REPLY_DELAY > 0 and request.url.path != "/health":
        await asyncio.sleep(REPLY_DELAY)

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id

    logger.info(
        "request_id=%s method=%s path=%s status=%s",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
    )
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/prices/{symbol}/latest", response_model=LatestPriceOut)
def get_latest_price(symbol: str, db: Session = Depends(get_db)):
    try:
        return service.get_latest_price(db, symbol)
    except service.InvalidSymbolError as err:
        raise HTTPException(status_code=422, detail=str(err))
    except service.PriceNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err))


@app.get("/prices/{symbol}/average", response_model=AveragePriceOut)
def get_average_price(
    symbol: str,
    days: int = Query(5, ge=1, le=365),
    db: Session = Depends(get_db),
):
    try:
        return service.get_average_price(db, symbol, days)
    except service.InvalidSymbolError as err:
        raise HTTPException(status_code=422, detail=str(err))
    except service.PriceNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err))


@app.post("/prices/{symbol}/refresh", response_model=RefreshOut)
def refresh_prices(symbol: str, db: Session = Depends(get_db)):
    try:
        return service.refresh_symbol_prices(db, symbol)
    except service.InvalidSymbolError as err:
        raise HTTPException(status_code=422, detail=str(err))
    except service.PriceNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err))
    except price_fetcher.PriceFetchError as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(err),
        )


@app.post(
    "/watchlist",
    response_model=WatchlistItemOut,
    status_code=status.HTTP_201_CREATED,
)
def add_to_watchlist(
    payload: WatchlistCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    try:
        return service.add_to_watchlist(
            db,
            payload.email,
            payload.symbol,
            request_id=request.state.request_id,
        )
    except service.InvalidSymbolError as err:
        raise HTTPException(status_code=422, detail=str(err))
    except service.UserNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err))
    except service.WatchlistItemAlreadyExistsError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err))
    except users_client.UsersServiceUnavailableError as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(err),
        )


@app.get("/watchlist/{email}", response_model=WatchlistOut)
def get_watchlist(email: str, db: Session = Depends(get_db)):
    return service.get_watchlist(db, email)


@app.delete("/watchlist/{email}/{symbol}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_watchlist(email: str, symbol: str, db: Session = Depends(get_db)):
    try:
        service.remove_from_watchlist(db, email, symbol)
    except service.InvalidSymbolError as err:
        raise HTTPException(status_code=422, detail=str(err))
    except service.WatchlistItemNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err))