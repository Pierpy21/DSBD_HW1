# CONTRACT.md — contratto tra i servizi (Homework 1, Paper Trading)

Stato: **proposta**. Ogni riga con `[?]` va confermata o cambiata da chi possiede il servizio.

## 1. Convenzioni comuni

| Tema | Regola proposta |
|---|---|
| Linguaggio | Python 3.11, immagine `python:3.11-slim` |
| Nomi dei servizi in Compose | `users`, `market-data`, `portfolio`, `orders` |
| Porte (HTTP) | users 8001, market-data 8002, orders 8003, portfolio 8004; gRPC di portfolio 50051 |
| Variabili d'ambiente | `USERS_URL`, `MARKET_DATA_URL`, `PORTFOLIO_URL`, `PORTFOLIO_GRPC` (es. `portfolio:50051`) |
| Formato errori | JSON `{"detail": "messaggio"}` (FastAPI) |
| Request id | header `X-Request-ID`: se manca lo genera il primo servizio; ogni servizio lo logga e lo inoltra (HTTP: header, gRPC: metadata `x-request-id`) |
| Soldi | stringhe decimali (`"189.45"`), mai float; nel database `NUMERIC` |
| Date | ISO `YYYY-MM-DD` (giorno di borsa), orari in UTC |
| `503` | una dipendenza non risponde (timeout o connessione rifiutata) |
| Timeout | 2 secondi per le chiamate tra servizi; solo le GET si ritentano (3 tentativi, pausa crescente) |
| Database | un database per servizio, mai condiviso |
| Healthcheck | ogni servizio espone `GET /health` → `200 {"status":"ok"}` |

## 2. users (Alberto)

| Chiamata | Esito |
|---|---|
| `POST /users` body `{"email": "a@b.it"}` | `201` creato; `409` se l'email esiste già |
| `GET /users/{email}` | `200 {"email": "a@b.it"}`; `404` se non esiste |
| `DELETE /users/{email}` | `204`; `404` se non esiste |

L'email è l'identificativo. Nel path va codificata in URL (`@` → `%40`).

## 3. market-data (Alberto)

| Chiamata | Esito |
|---|---|
| `GET /prices/{symbol}/latest` | `200 {"symbol":"AAPL","close":"189.45","date":"2026-12-04"}`; `404` se per il simbolo non c'è ancora alcun prezzo |
| `GET /prices/{symbol}/average?days=N` | `200 {"symbol":"AAPL","days":N,"average_close":"187.10"}`; `404` se non ci sono prezzi |
| Watchlist `[?]` | da concordare (non serve a orders), es. `POST /watchlist` body `{"email","symbol"}` |

- `latest` restituisce l'ultima chiusura disponibile, anche se è di venerdì e si è nel weekend: orders salva la data che riceve.

## 4. portfolio (Pierpaolo)

REST:

| Chiamata | Esito |
|---|---|
| `POST /portfolios` body `{"email": "a@b.it"}` | verifica l'utente con `users`; `201` con capitale iniziale 10000.00 USD; `404` utente inesistente; `409` portafoglio già aperto; `503` se users non risponde |
| `GET /portfolios/{email}` | `200 {"email","cash":"10000.00","positions":[{"symbol","quantity"}]}`; `404` |

gRPC (chiamato da orders), file `portfolio.proto`:

```proto
syntax = "proto3";
package portfolio;

service Portfolio {
  rpc ApplyOrder(ApplyOrderRequest) returns (ApplyOrderReply);
}

message ApplyOrderRequest {
  string order_id = 1;   // idempotency key
  string email    = 2;
  string symbol   = 3;
  string side     = 4;   // "BUY" o "SELL"
  int32  quantity = 5;
  string price    = 6;   // prezzo letto da market-data, stringa decimale
  string price_date = 7; // data del prezzo, YYYY-MM-DD
}

message ApplyOrderReply {
  string status         = 1;   // "APPLIED"
  string executed_price = 2;   // prezzo effettivamente usato
  string price_date     = 3;
}
```

Esiti gRPC: `OK` applicato (anche se è la ripetizione di un ordine già applicato: stessa risposta); `NOT_FOUND` utente senza portafoglio; `FAILED_PRECONDITION` cash o quantità non bastano; `INVALID_ARGUMENT` campi non validi; `UNAVAILABLE` / `DEADLINE_EXCEEDED` problemi di rete (orders ritenta con lo stesso `order_id`).

## 5. orders (Pierpaolo)

| Chiamata | Esito |
|---|---|
| `POST /orders` header `Idempotency-Key: <uuid>`, body `{"email","symbol","side":"BUY\|SELL","quantity":3}` | `201` ordine con esito `APPLIED` o `REJECTED` (con motivo), prezzo e data usati; ripetendo la stessa chiave si riottiene lo stesso ordine; `422` campi non validi; `503` dipendenza non raggiungibile |
| `GET /orders/{id}` | `200` ordine; `404` |
| `GET /orders?email=a@b.it` | `200` lista degli ordini dell'utente |

Un ordine è `REJECTED` se: cash o quantità non bastano, oppure per il simbolo non c'è alcun prezzo (`404` di market-data).

## 6. Decisioni da prendere insieme

- [ ] **Cancellazione di un utente:** che cosa succede al suo portafoglio?
- [ ] Chi controlla che l'utente esista per un ordine: proposta, solo portfolio (orders riceve `NOT_FOUND`).
- [ ] Prezzo "vecchio" (weekend).

