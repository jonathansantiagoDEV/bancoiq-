from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {
    "connect_timeout": 5,
    # S-775: query presa nao pode segurar conexao (e o pedido) sem teto.
    "options": "-c statement_timeout=15000",
}
# Pool 5+5: com 2+2 a manutenção de boot + as 5 cargas paralelas da tela
# esgotavam o pool e cada pedido esperava o pool_timeout (30s) -> 500
# TimeoutError (print do John 2026-12-19 14:12). Supabase via pooler
# aguenta 10 conexões deste serviço.
# S-775 (incidente 2026-12-31, backend sem responder por minutos):
# pool_timeout 90s pendurava cada pedido atras do pool esgotado e a tela
# so via "servidor nao respondeu". Falhar rapido (10s) devolve erro
# honesto e libera a thread; statement_timeout corta query presa.
pool_args = {} if settings.database_url.startswith("sqlite") else {
    "pool_size": 5, "max_overflow": 5, "pool_recycle": 600, "pool_timeout": 10,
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
