from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from config import PROJECT_ROOT

DB_PATH = str(PROJECT_ROOT / "data" / "jingming.db")
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
