from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {"connect_timeout": 10}
# Pool 5+5: com 2+2 a manutenção de boot + as 5 cargas paralelas da tela
# esgotavam o pool e cada pedido esperava o pool_timeout (30s) -> 500
# TimeoutError (print do John 2026-12-19 14:12). Supabase via pooler
# aguenta 10 conexões deste serviço; pool_timeout maior evita 500 em pico.
pool_args = {} if settings.database_url.startswith("sqlite") else {
    "pool_size": 5, "max_overflow": 5, "pool_recycle": 600, "pool_timeout": 90,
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
