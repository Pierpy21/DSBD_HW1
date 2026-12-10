from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,   # prima di usare una connessione controlla che sia viva
    pool_size=5,          # connessioni tenute aperte
    max_overflow=5,       # connessioni in più nei picchi (limite totale: 10)
    pool_timeout=3,       # secondi di attesa per una connessione libera, poi errore
)
SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass

def get_session():
    with SessionLocal() as session:
        yield session
        