"""S-503: filtro de ano da query aceitava o que montar_metadados
recusa desde o S-286: "2_023" (underscore do int), "+2023", "23",
"-5" e inteiro gigante (20 digitos, fora do bigint da coluna no
Postgres) viravam filtro em vez de erro amigavel. Ano de filtro e
o mesmo ano de 4 digitos (1900-2100) da importacao.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/bancoiq-s503.db")

from app.services import metadados  # noqa: E402


def test_ano_fora_do_formato_recusado():
    for ano in ("2_023", "+2023", "23", "20235", "-5",
                "99999999999999999999", "1899", "2101"):
        try:
            metadados.normalizar_filtros({"ano": ano})
        except ValueError:
            continue
        raise AssertionError(f"ano {ano!r} aceito no filtro")


def test_ano_valido_segue():
    assert metadados.normalizar_filtros({"ano": "2023"}) == {"ano": 2023}
    assert metadados.normalizar_filtros({"ano": " 2024 "}) == {"ano": 2024}
    assert metadados.normalizar_filtros({"ano": 2023}) == {"ano": 2023}
    assert metadados.normalizar_filtros({}) == {}


if __name__ == "__main__":
    test_ano_fora_do_formato_recusado()
    test_ano_valido_segue()
    print("S-503 OK")
