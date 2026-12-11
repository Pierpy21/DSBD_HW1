import time
from urllib.parse import quote

import httpx

from app.config import CALL_ATTEMPTS, CALL_TIMEOUT, PAUSE, USERS_URL


class UsersUnavailableError(Exception):
    pass


def user_exists(email: str, request_id: str | None = None) -> bool:
    """True se users conosce l'utente, False se non esiste (più).

    È una GET, quindi si può ripetere senza rischi: timeout e retry con pausa crescente.
    """
    url = f"{USERS_URL}/users/{quote(email, safe='')}"
    headers = {"X-Request-ID": request_id} if request_id else {}
    for attempt in range(1, CALL_ATTEMPTS + 1):
        try:
            response = httpx.get(url, timeout=CALL_TIMEOUT, headers=headers)
            if response.status_code == 404:
                return False
            if response.status_code < 500:
                response.raise_for_status()
                return True
        except httpx.TransportError:
            pass                                   # timeout o connessione rifiutata: si ritenta
        if attempt == CALL_ATTEMPTS:
            raise UsersUnavailableError("il servizio users non risponde")
        time.sleep(PAUSE * attempt)                # pausa crescente
