from sqlalchemy.orm import Session 

from models import User 

def get_by_email(db: Session, email: str) -> User | None:
    return db.get(User, email)

def create(db: Session, email: str) -> User: 
    user = User(email=email)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def delete(db: Session, user: User) -> None: 
    db.delete(user)
    db.commit()

    