from datetime import date, datetime, timezone    #importo pure date che mi serve per il formato YYYY-MM-DD
from decimal import Decimal  #il tipo numerico esatto in Python per i soldi 

from sqlalchemy import BigInteger, Date, DateTime, Numeric, String 
from sqlalchemy.orm import Mapped, mapped_column 

from db import Base 

class DailyPrice(Base):   #memorizzo il prezzo di chiusura di uno strumento finanziario in una determinata giornata
    __tablename__ = "daily_prices"

    symbol: Mapped[str] = mapped_column(String(20), primary_key =True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key= True)  #chiave primaria composta "non può esistere la registrazione dellostesso strumento finanziario con la stessa data"
    open: Mapped[Decimal] = mapped_column(Numeric(12,4), nullable=False)
    high: Mapped[Decimal]= mapped_column(Numeric(12,4), nullable = False)
    low: Mapped[Decimal]= mapped_column(Numeric(12,4), nullable = False)
    close: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable= False)  #ogni registrazione deve avere un prezzo di chiusura
    volume: Mapped[int] = mapped_column(BigInteger, nullable = False)

class WatchlistItem(Base):  #memorizzo quali strumenti finanziari un utente ha inserito nella propria lista di osservazione
    __tablename__ = "watchlist"
    email: Mapped[str] = mapped_column(String(255), primary_key = True)
    symbol: Mapped[str] = mapped_column(String(20), primary_key = True)  #chiave primaria composta in modo che un utente non può inserire nella propria lista 2 volte lo stesso strumento finanziario con la propria email
    created_at: Mapped[datetime] = mapped_column(  #salvo nella colonna created_at il momento esatto di inserimento nella lista di uno strumento tramite Datetime 
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),   #quando viene inserito un elemento nella tabella e non viene specificato created_at inserisco automaticamente la data e l'ora correnti in UTC 
        nullable = False,
    )
