import logging
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import price_fetcher
import repository
import users_client
from db import SessionLocal
from models import WatchlistItem

logger = logging.getLogger("market-data-service")


class InvalidSymbolError(Exception):
    pass


class PriceNotFoundError(Exception):
    pass


class UserNotFoundError(Exception):
    pass


class WatchlistItemAlreadyExistsError(Exception):
    pass


class WatchlistItemNotFoundError(Exception):
    pass


def normalize_symbol(symbol: str) -> str:   #questa funzione mi serve per normalizzare il simbolo di un'azione, cioè trasformare il dato ricevuto in una rappresentazione standard
    normalized = symbol.strip().upper()  #con strip elimino gli spazi bianchi all'inizio e alla fine, con upper trasformo tutto in Maiuscolo
    if not normalized:
        raise InvalidSymbolError("Il simbolo non può essere vuoto")
    return normalized


def normalize_email(email: str) -> str:   #questa funzione normalizza un indirizzo email
    return email.strip().lower()   #uso lower per trasformare tutti i caratteri in minuscolo


def format_money(value: Decimal) -> str:    #questa funzione serve a formattare un valore monetario con due cifre decimali, 
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))   #quantize quantizza un numero Decimal rispetto a un altro valore decimale (0,01) quindi con 2 numeri dopo la virgola
    

def get_latest_price(db: Session, symbol: str) -> dict:    #questa funzione recupera dal database il prezzo più recente di un'azione
    normalized_symbol = normalize_symbol(symbol)
    record = repository.get_latest_price(db, normalized_symbol)    #richiamo il repository 
    if record is None:     #se il record è nullo lancio l'eccezione
        raise PriceNotFoundError(f"Nessun prezzo disponibile per {normalized_symbol}")

    return {
        "symbol": record.symbol,
        "close": format_money(record.close),
        "date": record.trade_date,
    }


def get_average_price(db: Session, symbol: str, days: int) -> dict:   #questa funzione calcola il prezzo medio di chiusura di un'azione considerando gli ultimi days
    normalized_symbol = normalize_symbol(symbol)
    records = repository.get_last_n_prices(db, normalized_symbol, days)   #recupero gli utlimi prezzi 
    if not records:     
        raise PriceNotFoundError(f"Nessun prezzo disponibile per {normalized_symbol}")

    total = sum((record.close for record in records), Decimal("0"))   #calcolo la somma di tutti i prezzi nel record
    average = total / Decimal(len(records))  #calcolo la media aritmetica 

    return {
        "symbol": normalized_symbol,
        "days": len(records),
        "average_close": format_money(average),  
    }


def refresh_symbol_prices(db: Session, symbol: str) -> dict:   #questa funzione collega il recupero dei dati esterni con il salvataggio nel database
    normalized_symbol = normalize_symbol(symbol)
    prices = price_fetcher.fetch_daily_closes(normalized_symbol)
    if not prices:
        raise PriceNotFoundError(
            f"Nessun prezzo trovato sul mercato per {normalized_symbol}"
        )

    saved_records = repository.upsert_prices(db, normalized_symbol, prices)
    return {
        "symbol": normalized_symbol,
        "saved_records": saved_records,
    }


def add_to_watchlist(
    db: Session,
    email: str,
    symbol: str,
    request_id: str | None = None,
) -> WatchlistItem:
    normalized_email = normalize_email(email)
    normalized_symbol = normalize_symbol(symbol)

    if not users_client.user_exists(normalized_email, request_id=request_id):
        raise UserNotFoundError(f"Utente {normalized_email} non trovato")

    if repository.get_watchlist_item(db, normalized_email, normalized_symbol) is not None:
        raise WatchlistItemAlreadyExistsError(
            f"{normalized_symbol} è già nella watchlist di {normalized_email}"
        )

    try:
        item = repository.add_watchlist_item(db, normalized_email, normalized_symbol)
    except IntegrityError as err:
        db.rollback()
        raise WatchlistItemAlreadyExistsError(
            f"{normalized_symbol} è già nella watchlist di {normalized_email}"
        ) from err

    # Se non abbiamo ancora prezzi in DB per questo simbolo, proviamo a scaricarli subito
    if repository.get_latest_price(db, normalized_symbol) is None:
        try:
            refresh_symbol_prices(db, normalized_symbol)
        except (price_fetcher.PriceFetchError, PriceNotFoundError) as err:
            logger.warning(
                "request_id=%s impossibile pre-caricare i prezzi di %s: %s",
                request_id,
                normalized_symbol,
                err,
            )

    return item


def get_watchlist(db: Session, email: str) -> dict:
    normalized_email = normalize_email(email)
    items = repository.get_watchlist_by_email(db, normalized_email)
    return {
        "email": normalized_email,
        "symbols": [item.symbol for item in items],
    }


def remove_from_watchlist(db: Session, email: str, symbol: str) -> None:
    normalized_email = normalize_email(email)
    normalized_symbol = normalize_symbol(symbol)

    item = repository.get_watchlist_item(db, normalized_email, normalized_symbol)
    if item is None:
        raise WatchlistItemNotFoundError(
            f"{normalized_symbol} non è nella watchlist di {normalized_email}"
        )

    repository.delete_watchlist_item(db, item)


def refresh_all_watched_symbols() -> None:
    db = SessionLocal()
    try:
        symbols = repository.get_all_watched_symbols(db)
        for symbol in symbols:
            try:
                result = refresh_symbol_prices(db, symbol)
                logger.info(
                    "Refresh periodico completato per %s (%s giorni salvati)",
                    symbol,
                    result["saved_records"],
                )
            except (price_fetcher.PriceFetchError, PriceNotFoundError) as err:
                logger.warning("Refresh periodico fallito per %s: %s", symbol, err)
    finally:
        db.close()