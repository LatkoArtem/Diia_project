import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_FILE = Path(os.getenv("DATABASE_FILE") or Path(__file__).resolve().parent / "contracts.db").resolve()

# connect_args={"check_same_thread": False} - це обов'язково для SQLite
engine = create_engine(f"sqlite:///{DATABASE_FILE.as_posix()}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
