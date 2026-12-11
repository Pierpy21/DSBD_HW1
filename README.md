# Paper Trading System — DSBD Homework 1

Piattaforma di paper trading a microservizi composta da 4 servizi Python/FastAPI con database PostgreSQL separati su reti Docker isolate, comunicazione REST e gRPC (`orders` → `portfolio`), e raccolta prezzi giornalieri OHLCV tramite `yfinance`.

## Architettura e servizi

| Servizio | Porta host | Database | Descrizione |
|---|---|---|---|
| `users` | `8001` | `users-db` (PostgreSQL 16) | Registrazione, verifica ed eliminazione utenti |
| `market-data` | `8002` | `market-data-db` (PostgreSQL 16) | Watchlist, raccolta prezzi giornalieri OHLCV, ultima chiusura e media |
| `orders` | `8003` | `orders-db` (PostgreSQL 16) | Invio ordini `BUY`/`SELL` con idempotenza (`Idempotency-Key`) |
| `portfolio` | `8004` (REST) / `50051` (gRPC) | `portfolio-db` (PostgreSQL 16) | Gestione saldo iniziale (10.000 USD), posizioni e applicazione ordini |

La documentazione OpenAPI (Swagger) è disponibile per ciascun servizio su `http://localhost:<porta>/docs` e l'endpoint di stato su `GET /health`.

## Avvio con Docker Compose

**Prerequisiti:** Docker e Docker Compose v2.

1. Crea il file `.env` a partire dal template di esempio:

   **Linux / macOS:**
   ```bash
   cp .env.example .env
   ```

   **Windows (PowerShell):**
   ```powershell
   Copy-Item .env.example .env
   ```

2. Costruisci e avvia tutti i servizi e i database:
   ```bash
   docker compose up --build -d
   ```

3. Verifica che tutti gli 8 container siano in stato `healthy`:
   ```bash
   docker compose ps
   ```

Per fermare i container:
```bash
docker compose down
```
*(Aggiungi `-v` per rimuovere anche i volumi dei database e ripartire da zero.)*

## Esempio di utilizzo (flusso end-to-end)

1. **Registra un utente (`users`):**
   ```bash
   curl -X POST http://localhost:8001/users \
     -H "Content-Type: application/json" \
     -d '{"email": "mario@mail.it"}'
   ```

2. **Apri il portafoglio con 10.000 USD iniziali (`portfolio`):**
   ```bash
   curl -X POST http://localhost:8004/portfolios \
     -H "Content-Type: application/json" \
     -d '{"email": "mario@mail.it"}'
   ```

3. **Aggiungi un titolo alla watchlist (`market-data`)** *(scarica automaticamente gli ultimi 3 mesi di prezzi OHLCV da Yahoo Finance)*:
   ```bash
   curl -X POST http://localhost:8002/watchlist \
     -H "Content-Type: application/json" \
     -d '{"email": "mario@mail.it", "symbol": "AAPL"}'
   ```

4. **Consulta ultima chiusura e media mobile (`market-data`):**
   ```bash
   curl http://localhost:8002/prices/AAPL/latest
   curl "http://localhost:8002/prices/AAPL/average?days=5"
   ```

5. **Invia un ordine di acquisto (`orders`):**
   ```bash
   curl -X POST http://localhost:8003/orders \
     -H "Content-Type: application/json" \
     -H "Idempotency-Key: 11111111-1111-1111-1111-111111111111" \
     -d '{"email": "mario@mail.it", "symbol": "AAPL", "side": "BUY", "quantity": 2}'
   ```
   *(Ripetendo la stessa richiesta con la stessa `Idempotency-Key` viene restituito l'ordine già eseguito senza modificare nuovamente il portafoglio.)*

6. **Controlla saldo e posizioni aggiornate (`portfolio`):**
   ```bash
   curl http://localhost:8004/portfolios/mario%40mail.it
   ```

## Test di concorrenza e guasti

Con lo stack attivo, dalla cartella radice è possibile verificare invarianti di concorrenza, idempotenza e scenari di guasto tramite gli script in `scripts/`:

```bash
python scripts/check_invariants.py
python scripts/failure_scenarios.py
```

## Documentazione

- [`CONTRACT.md`](CONTRACT.md) — contratto API, formati e convenzioni comuni.
- [`REPORT.md`](REPORT.md) — relazione tecnica su architettura, idempotenza, concorrenza e fonte esterna.
