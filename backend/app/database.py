from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
# Pool enxuto: o Render gratuito tem 512 MB de RAM e o Supabase gratuito
# limita conexões; o padrão do SQLAlchemy (5 + 10 de overflow) é exagero
# para um aluno e cada conexão aberta segura buffers dos dois lados.
pool_args = {} if settings.database_url.startswith("sqlite") else {
    "pool_size": 2, "max_overflow": 2, "pool_recycle": 1800,
}
engine = create_engine(settings.database_url, pool_pre_ping=True,
                       connect_args=connect_args, **pool_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
