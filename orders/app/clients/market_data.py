import time
from datetime import date
from decimal import Decimal

import httpx

from app.config import CALL_ATTEMPTS, CALL_TIMEOUT, MARKET_DATA_URL, PAUSE


class MarketDataUnavailableError(Exception):
    pass


def get_latest(symbol: str, request_id: str | None = None) -> tuple[Decimal, date] | None:
    """Ultima chiusura del simbolo e la sua data; None se non c'è ancora alcun prezzo.

    È una GET, quindi si può ripetere senza rischi: timeout e retry con pausa crescente.
    """
    url = f"{MARKET_DATA_URL}/prices/{symbol}/latest"
    headers = {"X-Request-ID": request_id} if request_id else {}
    for attempt in range(1, CALL_ATTEMPTS + 1):
        try:
            response = httpx.get(url, timeout=CALL_TIMEOUT, headers=headers)
            if response.status_code == 404:
                return None
            if response.status_code < 500:
                response.raise_for_status()
                body = response.json()
                return Decimal(body["close"]), date.fromisoformat(body["date"])
        except httpx.TransportError:
            pass                                   # timeout o connessione rifiutata: si ritenta
        if attempt == CALL_ATTEMPTS:
            raise MarketDataUnavailableError("il servizio market-data non risponde")
        time.sleep(PAUSE * attempt)                # pausa crescente
