from datetime import date
from decimal import Decimal

from sqlalchemy import select  #mi serve per costruire istruzioni SQL di selezione per recuperare informazioni 
from sqlalchemy.orm import Session

from models import DailyPrice, WatchlistItem


def get_latest_price(db: Session, symbol: str) -> DailyPrice | None:  #funzione che mi serve per recuperare l'ultimo prezzo dispobibile di uno strumento finanziario
    stmt = (
        select(DailyPrice)
        .where(DailyPrice.symbol == symbol)
        .order_by(DailyPrice.trade_date.desc())
        .limit(1)
    )
    return db.scalars(stmt).first()  #questa istruzione esegue la query e restituisce il risultato


def get_last_n_prices(db: Session, symbol: str, days: int) -> list[DailyPrice]:  #questa funzione mi restituisce gli ultimi N prezzi registrati 
    stmt = (
        select(DailyPrice)
        .where(DailyPrice.symbol == symbol)
        .order_by(DailyPrice.trade_date.desc())
        .limit(days)
    )
    return list(db.scalars(stmt).all())


def upsert_prices(db: Session, symbol: str, prices: list[dict]) -> int:
    for row in prices:
        db.merge(
            DailyPrice(
                symbol=symbol,
                trade_date=row["trade_date"],
                open=row["open"],
                high=row["high"],
                low=row["low"],
                close=row["close"],
                volume=row["volume"],
            )
        )
    db.commit()
    return len(prices)


def get_watchlist_item(db: Session, email: str, symbol: str) -> WatchlistItem | None:  #questa funzione serve a verificare se un determinato strumento finanziario è già presente nella Watchlist di uno specifico utente
    return db.get(WatchlistItem, (email, symbol))


def add_watchlist_item(db: Session, email: str, symbol: str) -> WatchlistItem:  #questa funzione serve ad agggiungere un nuovo strumento finanziario alla Watchlist di un utente
    item = WatchlistItem(email=email, symbol=symbol)   #stiamo creando un oggetto Python della classe Watchlist
    db.add(item)        #aggiungo l'oggetto nella sessione SQLAlchemy
    db.commit()   #confermo la transazione
    db.refresh(item)     #ricarico i vaori dell'oggetto nel database
    return item      #restituisco l'oggetto 


def delete_watchlist_item(db: Session, item: WatchlistItem) -> None:    #questa funzione serve a eliminare un elemento dalla Watchlist
    db.delete(item)    #indico a SQLAlchemy che l'ogetto deve essere eliminato 
    db.commit()    #confermo la transazione


def get_watchlist_by_email(db: Session, email: str) -> list[WatchlistItem]:  #questa funzione serve a recuperare tutti gli strumenti finanziari presenti nella Watchlist di un utente 
    stmt = (
        select(WatchlistItem)    #seleziono tutti gli oggetti della tabella watchlist
        .where(WatchlistItem.email == email)   #filtro i record considerando solo quelli che appartengo all'email specifica
        .order_by(WatchlistItem.symbol)  #li ordino in base al simbolo
    )
    return list(db.scalars(stmt).all())  

def get_all_watched_symbols(db: Session) -> list[str]:     #questa funzione serve a recuperare tutti i titoli finanziari presenti nelle Watchist degli utenti, senza ripetizioni 
    stmt = select(WatchlistItem.symbol).distinct().order_by(WatchlistItem.symbol)  #uso distinct per eliminare i valori duplicati 
    return list(db.scalars(stmt).all())