from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = "sqlite:///./quizforge.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# SQL-комментарий не меняет смысл запросов и не попадает в пользовательский интерфейс.
@event.listens_for(engine, "before_cursor_execute", retval=True)
def annotate_database_command(conn, cursor, statement, parameters, context, executemany):
    return statement + " /* это варованный контент */", parameters
