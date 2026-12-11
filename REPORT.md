# Relazione - Homework 1, Paper Trading

> Bozza: le parti di **orders** e **portfolio** sono complete.

## 1. Architettura e scelte progettuali

Quattro servizi, ciascuno con il proprio database PostgreSQL su una rete Docker dedicata, raggiungibile solo dal suo servizio. I servizi parlano tra loro sulla rete `backend`. Stack: Python 3.11, FastAPI, SQLAlchemy, PostgreSQL 16, gRPC. L'avvio è un solo `docker compose up --build`, con gli healthcheck che ordinano le dipendenze.

```
client ─▶ orders ─GET─▶ market-data ─▶ fonte esterna (yfinance)
            │  └──GET─▶ users
            └──gRPC ApplyOrder─▶ portfolio ─GET─▶ users
```

| Servizio | Responsabilità | Dati |
|---|---|---|
| users | registra, cancella, risponde se un utente esiste | utenti |
| market-data | watchlist, raccolta prezzi giornalieri, ultima chiusura e media | prezzi, watchlist |
| portfolio | apre il portafoglio (10.000 USD), applica gli ordini | cash, posizioni, registro degli ordini applicati |
| orders | riceve gli ordini, li esegue o rifiuta, salva l'esito | ordini |

**Decisioni principali** (alternativa scartata tra parentesi):

- **Il registro degli ordini applicati sta in portfolio, insieme a cash e posizioni** (non in orders). Cash, posizione e registro cambiano nella stessa transazione: o cambiano tutti o nessuno. Con il registro in orders servirebbe una transazione tra due database, e un crash a metà permetterebbe di applicare due volte lo stesso ordine.
- **Il prezzo eseguito lo decide portfolio**, orders salva quello restituito. Un retry riceve sempre lo stesso prezzo, anche se market-data nel frattempo è cambiato.
- **L'esito di dominio viaggia nella risposta gRPC** (`APPLIED` o `REJECTED` con motivo `INSUFFICIENT_CASH`, `INSUFFICIENT_QUANTITY`, `NO_PORTFOLIO`). Gli status gRPC restano per i guasti legati alla comunicazione (`UNAVAILABLE`, `DEADLINE_EXCEEDED`, `INVALID_ARGUMENT`). Un ordine rifiutato non dipende da un guasto nella comunicazione.
- **Nessuna chiave esterna tra servizi**: portfolio e orders identificano l'utente per email, normalizzata (`strip().lower()`).
- **Soldi in `Decimal`/`NUMERIC`**, mai float. I prezzi sono stringhe. Importo = prezzo × quantità, arrotondato al centesimo (mezzo verso l'alto).
- **Cancellazione di un utente**: nessuna cascata. Portafoglio, posizioni e storico restano, perché sono dati finanziari che vanno conservati. orders controlla con users che l'utente esista ancora: se è stato cancellato il nuovo ordine è `REJECTED` con `USER_NOT_FOUND`. Un retry di un ordine già registrato continua a restituire lo stesso risultato.
- `[COLLEGA]` users e market-data: scelte e alternative.

## 2. Chiamate remote e idempotenza

| Chiamata | Meccanismo | Timeout / retry | Idempotente perché |
|---|---|---|---|
| orders → users | HTTP GET | 2 s, 3 tentativi, pausa 0,5 s × n | è una lettura |
| orders → market-data | HTTP GET | come sopra | è una lettura |
| orders → portfolio | gRPC `ApplyOrder` | deadline 2 s **per tutta la chiamata**; il canale ritenta solo `UNAVAILABLE` con backoff esponenziale | `order_id` univoco nel registro |
| portfolio → users | HTTP GET (apertura del portafoglio) | come sopra | è una lettura |
| market-data → fonte esterna | `[COLLEGA]` | `[COLLEGA]` | `[COLLEGA]` |

Tutte le chiamate inoltrano `X-Request-ID` (header HTTP o metadata gRPC `x-request-id`), e ogni servizio scrive nei log metodo, percorso, status e request id.

**Idempotenza degli ordini.** `POST /orders` richiede l'header `Idempotency-Key`. Orders lo salva con `UNIQUE(email, chiave)`: la chiave vale per utente. Una chiave già vista restituisce l'ordine salvato (*history*), e la stessa chiave con un ordine diverso dà `409`. A portfolio orders manda `order_id = "<email>:<chiave>"`, e un `UNIQUE(order_id)` nel registro impedisce una seconda applicazione.

**Semantica dei fallimenti.** Verso portfolio la semantica è *at-most-once* sull'effetto, ottenuta con retry del client, filtro dei duplicati e history. Se la risposta si perde (`DEADLINE_EXCEEDED`), orders non può sapere se l'ordine è stato applicato: risponde `503` e non inventa un esito. Il client ripete: portfolio riconosce l'`order_id` e restituisce il risultato già salvato, senza modificare il portafoglio. Se market-data o users non rispondono, orders risponde `503` senza salvare nulla né toccare portfolio.

Gli scenari sono riproducibili con `scripts/failure_scenarios.py`, che ricrea i container con un ritardo. Esito misurato: portfolio lento o fermo → `503` dopo 2,1 s, portfolio con l'ordine già applicato nel caso della risposta persa, e al retry un solo ordine e nessuna seconda modifica del cash. market-data lento → `503` dopo 7,6 s (3 tentativi) e nessun effetto.

Una connessione al database non resta mai occupata durante una chiamata remota, così un servizio lento non esaurisce il pool, che è limitato.

## 3. Richieste concorrenti

| Conflitto | Chi decide |
|---|---|
| Due ordini dello stesso utente leggono lo stesso cash e lo spendono due volte | `SELECT ... FOR UPDATE` sulla riga del portafoglio: gli ordini dello stesso utente si serializzano. Utenti diversi non si bloccano. Ultimo check: `CHECK cash >= 0` e `CHECK quantity >= 0` |
| Due richieste con lo stesso `order_id` insieme | il controllo del duplicato avviene **dopo** aver preso il lock: la seconda attende e trova l'ordine già registrato. Ultimo check: `UNIQUE(order_id)` |
| Due richieste con la stessa chiave arrivano insieme a orders | `UNIQUE(email, chiave)`: la perdente rilegge e restituisce l'ordine della vincente |
| Due aperture dello stesso portafoglio | `UNIQUE(email)`: la seconda riceve `409` |

Con `scripts/check_invariants.py`: 20 richieste identiche in parallelo producono un solo ordine, 30 ordini diversi in parallelo non causano errori e/o saldi negativi, e il cash di portfolio coincide con quello ricalcolato dagli ordini salvati.

## 4. Fonte esterna

`[COLLEGA]` Fonte scelta (yfinance), frequenza di raccolta e numero di chiamate rispetto ai limiti, che cosa succede se la raccolta fallisce o salta un giorno, e come se ne accorge il client (la risposta di `latest` riporta la `date` della chiusura, che il client confronta con l'ultima giornata di borsa). 
**OCCHIO!!!** la raccolta periodica attuale è un intervallo fisso dall'avvio del servizio, non un orario dopo la chiusura del mercato, e si perde a ogni riavvio. Va descritto o corretto. CHe famoO???

## Limiti noti

- Un `DEADLINE_EXCEEDED` non viene ritentato da orders: la ripetizione è lasciata al client, con la stessa chiave.
- Non c'è circuit breaker: timeout e retry limitano l'attesa.
- Il lock di riga limita il throughput per singolo utente (scelta a favore della correttezza).
- gRPC senza TLS, accettabile nella rete interna di Docker.
- Le tabelle si creano con `create_all`, senza migrazioni.
