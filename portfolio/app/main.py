import logging
import uuid
from concurrent import futures
from contextlib import asynccontextmanager

import grpc
from fastapi import Depends, FastAPI, HTTPException, Request, status
from sqlalchemy.orm import Session

import portfolio_pb2_grpc                      # generato dal .proto nella build
from app import models, service
from app.config import GRPC_PORT
from app.db import Base, engine, get_session
from app.grpc_server import PortfolioService
from app.schemas import PortfolioCreate, PortfolioOut

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("portfolio-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    portfolio_pb2_grpc.add_PortfolioServicer_to_server(PortfolioService(), server)
    server.add_insecure_port(f"[::]:{GRPC_PORT}")
    server.start()
    yield
    server.stop(grace=5)


app = FastAPI(title="Portfolio Service", lifespan=lifespan)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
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


@app.post("/portfolios", response_model=PortfolioOut, status_code=status.HTTP_201_CREATED)
def open_portfolio(payload: PortfolioCreate, session: Session = Depends(get_session)):
    try:
        return service.open_portfolio(session, payload.email)
    except service.UserNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except service.PortfolioAlreadyExistsError as err:
        raise HTTPException(status_code=409, detail=str(err))
    except service.UsersUnavailableError as err:
        raise HTTPException(status_code=503, detail=str(err))


@app.get("/portfolios/{email}", response_model=PortfolioOut)
def get_portfolio(email: str, session: Session = Depends(get_session)):
    try:
        return service.get_portfolio(session, email)
    except service.PortfolioNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err))