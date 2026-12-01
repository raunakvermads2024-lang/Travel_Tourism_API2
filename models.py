
from sqlalchemy import Column, Integer, String, Text, Float
from database import Base

class Destination(Base):

    __tablename__ = "destinations"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    city = Column(String(100), nullable=False)

    state = Column(String(100), nullable=False)

    country = Column(String(100), default="India")

    description = Column(Text)

    famous_for = Column(String(100))

    entry_fee = Column(Float, default=0) 


from sqlalchemy import Column, Integer, String, Float, Text
from database import Base

class TouristPlace(Base):
    __tablename__ = "tourist_places"

    id = Column(Integer, primary_key=True, index=True)
    city = Column(String(100), index=True)
    category = Column(String(100))
    name = Column(String(200))
    address = Column(String(300))
    latitude = Column(Float)
    longitude = Column(Float)
    categories = Column(Text)
