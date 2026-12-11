"""Funzioni condivise dagli script di prova (solo libreria standard)."""
import json
import time
import urllib.error
import urllib.request

USERS = "http://localhost:8001"
MARKET = "http://localhost:8002"
ORDERS = "http://localhost:8003"
PORTFOLIO = "http://localhost:8004"

_failed = 0


def call(method, url, body=None, headers=None, timeout=60):
    """Restituisce (status, json, secondi). Non solleva eccezioni per gli status HTTP."""
    req = urllib.request.Request(
        url, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"null"), time.time() - start
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"null"), time.time() - start


def order(email, key, quantity=1, symbol="AAPL", side="BUY"):
    return call("POST", f"{ORDERS}/orders",
                {"email": email, "symbol": symbol, "side": side, "quantity": quantity},
                {"Idempotency-Key": key})


def new_user(email):
    """Crea utente e portafoglio, e mette AAPL in watchlist (così market-data ha un prezzo)."""
    assert call("POST", f"{USERS}/users", {"email": email})[0] == 201
    assert call("POST", f"{PORTFOLIO}/portfolios", {"email": email})[0] == 201
    call("POST", f"{MARKET}/watchlist", {"email": email, "symbol": "AAPL"})


def portfolio(email):
    return call("GET", f"{PORTFOLIO}/portfolios/{email}")[1]


def check(name, condition, detail=""):
    global _failed
    if not condition:
        _failed += 1
    print(("PASS  " if condition else "FAIL  ") + name, detail)


def finish():
    print("\nTUTTO OK" if _failed == 0 else f"\n{_failed} CONTROLLI FALLITI")
    raise SystemExit(1 if _failed else 0)
