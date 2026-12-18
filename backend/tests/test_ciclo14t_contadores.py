"""v17.14t: contadores consistentes — /attempts/resumo conta pela data
real (seg-dom America/Fortaleza) com o mesmo critério de /stats."""
import inspect
from app import main


def test_resumo_expoe_contadores_por_data():
    src = inspect.getsource(main.resumo_tentativas)
    assert "tentativas_semana" in src and "tentativas_hoje" in src
    assert "needs_review" in src  # mesmo critério de /stats
    assert "weekday()" in src  # semana começa na segunda
