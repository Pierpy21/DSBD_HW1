import logging    
import os
import time
from urllib.parse import quote

import httpx

logger = logging.getLogger("market-data-service") #creo un legger per registrare gli eventi che si verificano durante la comunicazione con il server users

USERS_URL = os.getenv("USERS_URL", "http://localhost:8001").rstrip("/")  #leggo una variabile d'ambiente USERS_URL se esiste viene utilizzato il suo valore, altrimenti viene utilizzato http://localhost:8001
CALL_TIMEOUT = float(os.getenv("CALL_TIMEOUT", "2"))  #indico il tempo massimo di attesa previsto per una richiesta HTTP e con float leggo il valore letto dall'ambiente in un numero decimale
CALL_ATTEMPTS = int(os.getenv("CALL_ATTEMPTS", "3"))  #indico il numero massimo di tentativi di comunicazione
PAUSE = float(os.getenv("PAUSE", "0.5"))  #indica il tempo di pausa utilizzato tra i tentativi falliti 


class UsersServiceUnavailableError(Exception):   #defisco un'eccezione specifica
    pass


def user_exists(email: str, request_id: str | None = None) -> bool:    #definisco questa funzione per verificare se un determinato indirizzo email esiste nel servizio users
    encoded_email = quote(email, safe="")   #codifico l'indirizzo email per inserirlo in un URL e con safe indico che non deveno essere lasciati caratteri aggiuntivi non codificati
    url = f"{USERS_URL}/users/{encoded_email}"  #costruisco l'indirizzo a cui inviare la richiesta HTTP
    headers = {"X-Request-ID": request_id} if request_id else {} 

    last_error: Exception | None = None   #dichiaro una variabile che conterrà l'ultimo errore verificatosi durante i tentativi di comunicazione, quindi può contenere un oggetto eccezione oppure None

    for attempt in range(1, CALL_ATTEMPTS + 1):   #avvio un ciclo for, range() genera una sequenza di numeri, con il valore predefinito, il ciclo verrà eseguito al massimo 3 volte
        try:   #il blocco try contiene e istruzioni che potrebbero generare un errore
            response = httpx.get(url, headers=headers, timeout=CALL_TIMEOUT) #effettuo una richiesta HTTP GET verso l'URL, la risposta la salvo nella variabile response

            if response.status_code == 200: #se la risposta è 200 indica che la richiesta è andata a buon fine
                return True
            if response.status_code == 404: #se la risposta è 404 inidica che la risorsa richiesta non è stata trovata 
                return False
            if response.status_code >= 500:  #se la risposta è unn codice >=500 indica generalmente errori lato server, in questo caso non restituisce immediatamente il risultato, salva invece un errore nella variabile last_error
                last_error = RuntimeError(f"users ha risposto {response.status_code}")
            else:  #se invece la risposta è diversa da 200, 404 o codici >=500, si solleva un'eccezione presonalizzata
                raise UsersServiceUnavailableError(
                    f"Risposta inattesa da users: {response.status_code}"
                )
        except (httpx.TimeoutException, httpx.RequestError) as err:   #questo blocco intercetta 2 categorie di errori
            last_error = err

        if attempt < CALL_ATTEMPTS:   #verifico se ci sono altri tentativi disponibili, se sono terminati non ha senso aspettare
            wait = PAUSE * attempt  #se ci sono ancora tentativi, calcolo il tempo di attesa
            logger.warning(  #viene registrato un messaggio di livello WARNING che segnala una situazione anomala che non ha ancora necessariamente causato un fallimento definitivo dell'operazione
                "request_id=%s tentativo %s/%s verso users fallito (%s), riprovo tra %.1fs",
                request_id,
                attempt,
                CALL_ATTEMPTS,
                last_error,
                wait,
            )
            time.sleep(wait)  #sospendo l'esecuzione per il numero di secondi indicato da wait

    raise UsersServiceUnavailableError("Servizio users non raggiungibile") from last_error  #questa istruzione viene raggiunta se il ciclo termina senza aver ottenuto una risposta valida, significa che tutti i tentativi sono falliti, viene quindi sollevata l'eccezione personalizzata