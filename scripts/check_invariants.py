"""Verifica gli invarianti dell'homework con richieste ripetute e concorrenti.

Prerequisito: `docker compose up -d --build`. Uso: python3 scripts/check_invariants.py
"""
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import ROUND_HALF_UP, Decimal

from common import ORDERS, USERS, call, check, finish, new_user, order, portfolio

email = f"inv-{uuid.uuid4().hex[:8]}@test.it"
new_user(email)

# Invariante 2: un ordine modifica il portafoglio al massimo una volta
key = "same-" + uuid.uuid4().hex
first = order(email, key, 3)[1]
check("BUY applicato", first["status"] == "APPLIED", first["price"])
check("stessa chiave: stesso ordine", order(email, key, 3)[1]["id"] == first["id"])
check("stessa chiave con ordine diverso: 409", order(email, key, 4)[0] == 409)

key = "par-" + uuid.uuid4().hex
with ThreadPoolExecutor(20) as pool:
    results = list(pool.map(lambda _: order(email, key, 1), range(20)))
check("20 richieste parallele con la stessa chiave: un solo ordine",
      all(r[0] == 201 for r in results) and len({r[1]["id"] for r in results}) == 1)

# Invariante 1: con ordini diversi in parallelo i saldi non vanno sotto zero
with ThreadPoolExecutor(30) as pool:
    results = list(pool.map(lambda i: order(email, f"mix-{i}-{uuid.uuid4().hex}", 5), range(30)))
check("30 ordini concorrenti senza errori", all(r[0] == 201 for r in results),
      f"{sum(r[1]['status'] == 'APPLIED' for r in results)} applicati")

# Invariante 3: cash = capitale iniziale - acquisti + vendite, ricalcolato dagli ordini salvati
orders = call("GET", f"{ORDERS}/orders?email={email}")[1]
cash, qty = Decimal("10000.00"), 0
for o in orders:
    if o["status"] != "APPLIED":
        continue
    amount = (Decimal(o["price"]) * o["quantity"]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = 1 if o["side"] == "BUY" else -1
    cash -= sign * amount
    qty += sign * o["quantity"]
state = portfolio(email)
check("invariante 3: cash coerente con gli ordini", Decimal(state["cash"]) == cash >= 0,
      f"portfolio={state['cash']} ricalcolato={cash}")
check("quantità coerente con gli ordini e non negativa", state["positions"][0]["quantity"] == qty >= 0)

# Cancellazione utente: i dati restano, i nuovi ordini sono rifiutati
call("DELETE", f"{USERS}/users/{email}")
check("utente cancellato: nuovo ordine rifiutato",
      order(email, "after-delete", 1)[1]["reason"] == "USER_NOT_FOUND")
check("utente cancellato: retry di un vecchio ordine uguale", order(email, key, 1)[1]["status"] == "APPLIED")
check("utente cancellato: portafoglio conservato", portfolio(email)["cash"] == state["cash"])
finish()
