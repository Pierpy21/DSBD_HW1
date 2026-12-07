from pydantic import BaseModel, ConfigDict, EmailStr

class UserCreate(BaseModel):
    email: EmailStr


class UserOut(BaseModel):
    email: str 

    model_config = ConfigDict(from_attributes=True) 