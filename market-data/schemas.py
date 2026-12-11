from datetime import date
from pydantic import BaseModel, ConfigDict, EmailStr, Field 

class LatestPriceOut(BaseModel):  #questa classe definisce la struttura della risposta che il servizio restituisce quando vuole comunicare l'ultimo prezzo disponibile di uno strumento finanziario
    symbol: str
    close: str   #utilizo la stringa per preservare il valore quando viene restituito tramite JSON
    date: date 

class AveragePriceOut(BaseModel):  #restituisce il prezzo medio di uno strumento finanziario su un determinato intervallo di giorni 
    symbol: str 
    days: int 
    average_close: str

class WatchlistCreate(BaseModel):  #questa classe descrive i dati necesssari per aggiungere un nuovo elemento alla Watchlist
    email: EmailStr
    symbol: str = Field(..., min_length=1, max_length=20)

class WatchlistItemOut(BaseModel):  #questa classe rappresenta un elemento della Watchlist che il servizio restituisce al client
    email: str
    symbol: str

    model_config = ConfigDict(from_attributes= True)

class WatchlistOut(BaseModel):  #questa classe rappresenta una risposta contenente tutti gli strumenti finanziari monitorati da un determinato utente
    email: str
    symbols: list[str]  #symbols è una lista contenente elementi di tipo stringa

class RefreshOut(BaseModel):
    symbol: str
    saved_records: int                 