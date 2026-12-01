
from pydantic import BaseModel
from typing import Optional


class DestinationCreate(BaseModel):

    name: str
    city: str
    state: str
    country: str = "India"
    description: Optional[str] = None
    famous_for: Optional[str] = None
    entry_fee: float = 0


class DestinationResponse(BaseModel):

    id: int
    name: str
    city: str
    state: str
    country: str
    description: Optional[str] = None
    famous_for: Optional[str] = None
    entry_fee: float

    class Config:
        from_attributes = True
