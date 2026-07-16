import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DATABASE_URL = "sqlite:///./criclogistics.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String, unique=True, index=True)
    items = Column(Integer, nullable=False) # Represents "Runs Needed"
    region = Column(String, nullable=False)
    priority = Column(String, nullable=False) # "Express", "Standard", "Low"
    status = Column(String, nullable=False) # "Unpacked", "Packed", "Shipped", "Breakdown"
    hours_remaining = Column(Float, nullable=False) # Represents "Overs Left" (SLA hours)
    commentary = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)

def init_db():
    Base.metadata.create_all(bind=engine)
