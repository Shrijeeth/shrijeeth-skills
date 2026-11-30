from sqlalchemy import Column, String, Date
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class OrderRow(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    status = Column(String)
    paid_on = Column(Date)
