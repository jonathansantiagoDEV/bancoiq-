"""S-377: tetos do edital verticalizado (40 materias / 200 topicos
por materia) vazavam.

validar_mapa: o `break` do teto de materias so saia do laco de
materias do bloco atual — cada bloco seguinte da IA adicionava mais
1 materia (6 blocos x 10 = 42, nao 40). O teto de topicos conferia
DEPOIS de anexar e so na ocorrencia atual: materia repetida (S-344,
funde topicos) com 200 ja cheios anexava o 201o.
_mesclar (junta os chunks do edital longo) nao tinha teto nenhum:
cada chunk podia trazer 40 materias/200 topicos e a soma passava
do teto que validar_mapa impoe por chunk.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.services import edital_verticalizado as ev  # noqa: E402


def test_teto_materias_vale_entre_blocos():
    fonte = " ".join(f"Materia{i} topico{i}0" for i in range(60))
    blocos = [{"nome": f"Bloco{b}", "materias": [
        {"nome": f"Materia{b * 10 + i}",
         "trecho": f"Materia{b * 10 + i} topico{b * 10 + i}0",
         "topicos": [{"nome": f"topico{b * 10 + i}0",
                      "trecho": f"topico{b * 10 + i}0"}]}
        for i in range(10)]} for b in range(6)]
    mapa, _ = ev.validar_mapa({"blocos": blocos}, fonte)
    assert len(mapa["materias"]) == 40, len(mapa["materias"])


def test_teto_topicos_vale_na_materia_repetida():
    fonte = "Direito Constitucional " + " ".join(
        f"assunto{j}" for j in range(250))

    def mat(inicio, n):
        return {"nome": "Direito Constitucional",
                "trecho": "Direito Constitucional assunto0",
                "topicos": [{"nome": f"assunto{j}", "trecho": f"assunto{j}"}
                            for j in range(inicio, inicio + n)]}

    mapa, _ = ev.validar_mapa(
        {"blocos": [{"nome": "Edital",
                     "materias": [mat(0, 200), mat(200, 10)]}]}, fonte)
    topicos = mapa["blocos"][0]["materias"][0]["topicos"]
    assert len(topicos) == 200, len(topicos)


def test_mesclar_respeita_tetos_entre_chunks():
    def chunk(inicio):
        return {"concurso": {}, "blocos": [{"nome": "Edital", "materias": [
            {"nome": f"Materia{inicio + i}",
             "topicos": [f"topico{inicio + i}_{j}" for j in range(150)]}
            for i in range(30)]}], "materias": []}

    # mesma materia nos dois chunks: topicos fundem sem passar de 200
    a = {"concurso": {}, "blocos": [{"nome": "Edital", "materias": [
        {"nome": "Materia0", "topicos": [f"t{j}" for j in range(150)]}]}],
        "materias": []}
    b = {"concurso": {}, "blocos": [{"nome": "Edital", "materias": [
        {"nome": "Materia0", "topicos": [f"t{j}" for j in range(150, 300)]}]}],
        "materias": []}
    mesclado = ev._mesclar([a, b])
    assert len(mesclado["blocos"][0]["materias"][0]["topicos"]) == 200

    mesclado = ev._mesclar([chunk(0), chunk(30)])
    assert len(mesclado["materias"]) == 40, len(mesclado["materias"])


if __name__ == "__main__":
    test_teto_materias_vale_entre_blocos()
    test_teto_topicos_vale_na_materia_repetida()
    test_mesclar_respeita_tetos_entre_chunks()
    print("S-377 OK")
