import logging 
import uuid 
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from sqlalchemy.orm import Session 

import service 
from db import Base, engine, get_db 
from schemas import UserCreate, UserOut 

logging.basicConfig(
    level= logging.INFO, 
    format= "%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("users-service")

@asynccontextmanager        
async def lifespan(app: FastAPI):     #questa funzione viene eseguita automaticamente da FastAPI quando accendo il server
    Base.metadata.create_all(bind=engine)  #guardo tutte le tabelle su Base e le crea automaticamente nel database se non esistono ancora
    yield


app = FastAPI(title="Users Service", lifespan=lifespan)  #creo l'applicazione web. è questo oggetto app che avvio con Uvicorn

@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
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


@app.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    try:
        return service.create_user(db, payload.email)
    except service.UserAlreadyExistsError as err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(err),
        )


@app.get("/users/{email}", response_model=UserOut)
def get_user(email: str, db: Session = Depends(get_db)):
    try:
        return service.get_user(db, email)
    except service.UserNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        )


@app.delete("/users/{email}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(email: str, db: Session = Depends(get_db)):
    try:
        service.delete_user(db, email)
    except service.UserNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        )