"""Simula guasti e verifica che il retry con la stessa Idempotency-Key applichi l'ordine una volta sola.

Ricrea i container portfolio e market-data con un ritardo, poi li ripristina.
Prerequisito: `docker compose up -d --build`. Uso: python3 scripts/failure_scenarios.py
"""
import os
import subprocess
import time
import uuid

from common import ORDERS, call, check, finish, new_user, order, portfolio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def compose(*args, env=None):
    subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True, capture_output=True,
                   env={**os.environ, **(env or {})})


def wait_healthy(service):
    for _ in range(40):
        out = subprocess.run(["docker", "compose", "ps", service, "--format", "{{.Status}}"],
                             cwd=ROOT, capture_output=True, text=True).stdout
        if "(healthy)" in out:
            return
        time.sleep(2)
    raise SystemExit(f"{service} non è tornato healthy")


def restart(service, env=None):
    compose("up", "-d", service, env=env)
    wait_healthy(service)


def n_orders(email):
    return len(call("GET", f"{ORDERS}/orders?email={email}")[1])


email = f"fail-{uuid.uuid4().hex[:8]}@test.it"
new_user(email)
try:
    print("--- A) portfolio lento: la risposta si perde (ritardo 3 s > deadline 2 s)")
    restart("portfolio", {"PORTFOLIO_REPLY_DELAY": "3"})
    status, body, secs = order(email, "key-A", 2)
    check("il client riceve 503 (esito incerto)", status == 503, f"{secs:.1f}s")
    time.sleep(3)
    cash_after = portfolio(email)["cash"]
    check("l'ordine però è stato applicato da portfolio", cash_after != "10000.00", cash_after)
    check("orders non ha salvato nulla", n_orders(email) == 0)
    restart("portfolio")
    status, body, _ = order(email, "key-A", 2)
    check("retry con la stessa chiave: APPLIED", status == 201 and body["status"] == "APPLIED")
    check("il portafoglio non cambia al retry", portfolio(email)["cash"] == cash_after)
    check("un solo ordine salvato", order(email, "key-A", 2)[1]["id"] == body["id"] and n_orders(email) == 1)

    print("--- B) portfolio fermo")
    compose("stop", "portfolio")
    status, body, secs = order(email, "key-B", 1)
    check("503 con portfolio fermo", status == 503, f"{secs:.1f}s")
    restart("portfolio")
    check("retry con la stessa chiave: APPLIED", order(email, "key-B", 1)[1]["status"] == "APPLIED")
    check("un ordine in più, non due", n_orders(email) == 2)

    print("--- C) market-data lento (5 s)")
    cash_before = portfolio(email)["cash"]
    restart("market-data", {"MARKET_DATA_REPLY_DELAY": "5"})
    status, body, secs = order(email, "key-C", 1)
    check("503 se market-data non risponde", status == 503, f"{secs:.1f}s")
    check("nulla salvato e portafoglio invariato", n_orders(email) == 2 and portfolio(email)["cash"] == cash_before)
    restart("market-data")
    check("retry con la stessa chiave: APPLIED", order(email, "key-C", 1)[1]["status"] == "APPLIED")
finally:
    restart("portfolio")      # lascia lo stack con i valori normali
    restart("market-data")
finish()
