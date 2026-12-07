from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session 

import repository        
from models import User 

class UserAlreadyExistsError(Exception):   #creo 2 eccezioni personalizzate
    pass

class UserNotFoundError(Exception):
    pass 

def _normalize_email(email: str) -> str: 
    return email.strip().lower()   #.strip serve per togliere spazi accidentali, .lower per trasformare tutto in minuscolo

def create_user(db: Session, email: str) -> User:
    normalized = _normalize_email(email)

    if repository.get_by_email(db, normalized) is not None:    #controllo se l'email esiste già
        raise UserAlreadyExistsError(f"L'utente {normalized} esiste già")   #se esiste lancio l'eccezione

    try: 
        return repository.create(db, normalized)   #se non esiste creo l'utente
    except IntegrityError:
        db.rollback()
        raise UserAlreadyExistsError(f"L'utente {normalized} esiste già")

def get_user(db: Session, email: str) -> User:   
        normalized = _normalize_email(email)
        user = repository.get_by_email(db, normalized)  

        if user is None:   #se l'email non c'è lancio l'eccezione 
         raise UserNotFoundError(f"Utente {normalized} non trovato")

        return user   #se esiste restituisco l'utente

def delete_user(db: Session, email: str) -> None: 
        normalized = _normalize_email(email)
        user = repository.get_by_email(db, normalized)

        if user is None: 
            raise UserNotFoundError(f"Utente {normalized} non trovato")

        repository.delete(db, user)   #con delete lo elimino dal repository 

        
                        