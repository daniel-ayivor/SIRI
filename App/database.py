from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
import urllib.parse



password = urllib.parse.quote_plus("Dannykeyz23?")
SQLALCHEMY_DB_URL = f"mysql+pymysql://root:{password}@localhost:3306/MusicSite"

# For MySQL+pymysql, don't pass SQLite-specific connect args
engine = create_engine(
    SQLALCHEMY_DB_URL,
    pool_pre_ping=True,
    pool_recycle=280,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        
        
        
def create_table ():
    # Ensure models are imported so tables are registered with SQLAlchemy metadata
    from App import models  # noqa: F401
    Base.metadata.create_all(bind=engine)       


        

