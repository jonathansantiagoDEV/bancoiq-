"""S-050: escritas sem teto.

Responder/entregar/abandonar simulado, concluir item de revisao,
encerrar sessao de estudo, apagar import/sem-gabarito/mapa/
progresso, preferencias/termos, sair/redefinir senha e os PUTs de
sincronia (cronograma/cronometro/estado) nao tinham teto nenhum:
loop repetia escrita + commit (entregar remonta o detalhe de 60
questoes, estado grava ate 80 x 400 mil caracteres e devolve tudo,
apagar progresso varre tentativas/revisao/simulados) sem limite, e
visitante trocando ?aluno= escapava de cota por dono.

Tetos generosos p/ uso real (front conferido): simulado_resposta
3600/h (salva a cada clique, 60 questoes com trocas), entregar/
abandonar 300/h, item_revisao_concluir 1200/h,
sessao_estudo_encerrar 600/h, import_apagar/import_sem_gabarito/
mapa_apagar 300/h, progresso_apagar 60/h, preferencias 600/h,
termos_aceitar 60/h, sair 600/h e redefinir_senha 120/h pelo IP
real, cronograma_escrita 600/h, cronometro_escrita 1200/h
(debounce 150 ms + retry) e estado_escrita 1200/h (sync a cada
20 s so sobe quando muda) pela conta. Logado pela conta,
visitante pelo IP real; 404 nao queima cota.
"""

import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s050-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (ItemRevisao, MapaMental, Question, SessaoEstudo,  # noqa: E402
                        Simulado, SimuladoQuestao, SourceFile)

client = TestClient(app)
ALUNO = "aparelho-s050"


def _cab(ip):
    return {"x-forwarded-for": f"1.2.3.4, {ip}"}


def _confere(recurso, teto, chamada, ip, status_ok=200):
    """chamada(ip) -> response. 2 ok, 3a do mesmo IP 429, outro IP ok."""
    assert main._LIMITES_USO[recurso] == teto
    main._LIMITES_USO[recurso] = 2
    try:
        for _ in range(2):
            r = chamada(ip)
            assert r.status_code == status_ok, (recurso, r.status_code, r.text)
        r = chamada(ip)
        assert r.status_code == 429, (recurso, r.status_code, r.text)
        outro = ip.rsplit(".", 1)[0] + "." + str(int(ip.rsplit(".", 1)[1]) + 1)
        r = chamada(outro)
        assert r.status_code == status_ok, (recurso, r.status_code, r.text)
    finally:
        main._LIMITES_USO[recurso] = teto


def _simulado(status="em_andamento"):
    db = SessionLocal()
    sim = Simulado(owner_id=f"aluno:{ALUNO}", status=status,
                   prazo_em=datetime.utcnow() + timedelta(hours=3))
    db.add(sim)
    db.commit()
    sim_id = sim.id
    db.close()
    return sim_id


def test_tetos_simulado_e_revisao_visitante_por_ip():
    sim_id = _simulado()
    db = SessionLocal()
    q = Question(owner_id=f"aluno:{ALUNO}", statement="Q?",
                 option_a="x", correct_option="A")
    db.add(q)
    db.commit()
    db.add(SimuladoQuestao(simulado_id=sim_id, question_id=q.id, ordem=1,
                           bloco="gerais", peso=1))
    item = ItemRevisao(owner_id=f"aluno:{ALUNO}", tipo="grifo",
                       ref="s050", titulo="t",
                       vencimento=datetime.utcnow())
    sessao = SessaoEstudo(owner_id=f"aluno:{ALUNO}", client_id="s050",
                          status="em_andamento")
    db.add_all([item, sessao])
    db.commit()
    item_id, sessao_id = item.id, sessao.id
    db.close()
    _confere("simulado_resposta", 3600,
             lambda ip: client.put(
                 f"/simulados/{sim_id}/questoes/1?aluno={ALUNO}",
                 json={"resposta": "A"}, headers=_cab(ip)), "9.9.10.100")
    _confere("item_revisao_concluir", 1200,
             lambda ip: client.post(
                 f"/revisao/itens/{item_id}/concluir?aluno={ALUNO}",
                 headers=_cab(ip)), "9.9.10.102")
    _confere("sessao_estudo_encerrar", 600,
             lambda ip: client.post(
                 f"/sessoes-estudo/{sessao_id}/encerrar?aluno={ALUNO}",
                 json={}, headers=_cab(ip)), "9.9.10.104")
    _confere("simulado_entregar", 300,
             lambda ip: client.post(
                 f"/simulados/{sim_id}/entregar?aluno={ALUNO}",
                 headers=_cab(ip)), "9.9.10.106")
    sim2 = _simulado()
    _confere("simulado_abandonar", 300,
             lambda ip: client.post(
                 f"/simulados/{sim2}/abandonar?aluno={ALUNO}",
                 headers=_cab(ip)), "9.9.10.108")


def test_tetos_apagar_visitante_por_ip():
    def novo_import():
        db = SessionLocal()
        arq = SourceFile(owner_id=f"aluno:{ALUNO}", original_name="p.txt",
                         stored_path="p.txt", mime_type="text/plain",
                         sha256="a" * 64, extracted_text="texto")
        db.add(arq)
        db.commit()
        arq_id = arq.id
        db.close()
        return arq_id

    contador = [0]

    def novo_mapa():
        contador[0] += 1
        db = SessionLocal()
        mapa = MapaMental(owner_id=f"aluno:{ALUNO}", nome_original="m.png",
                          content_type="image/png", tamanho=4,
                          sha256=f"{contador[0]:064d}", dados=b"PNG!")
        db.add(mapa)
        db.commit()
        mapa_id = mapa.id
        db.close()
        return mapa_id

    _confere("import_apagar", 300,
             lambda ip: client.delete(
                 f"/imports/{novo_import()}?aluno={ALUNO}",
                 headers=_cab(ip)), "9.9.10.110")
    arq_id = novo_import()
    _confere("import_sem_gabarito", 300,
             lambda ip: client.delete(
                 f"/imports/{arq_id}/sem-gabarito?aluno={ALUNO}",
                 headers=_cab(ip)), "9.9.10.112")
    _confere("mapa_apagar", 300,
             lambda ip: client.delete(
                 f"/mapas/{novo_mapa()}?aluno={ALUNO}",
                 headers=_cab(ip)), "9.9.10.114")
    _confere("progresso_apagar", 60,
             lambda ip: client.delete(f"/attempts?aluno={ALUNO}",
                                      headers=_cab(ip)), "9.9.10.116")


def test_tetos_sair_redefinir_por_ip():
    _confere("sair", 600,
             lambda ip: client.post("/auth/sair", headers=_cab(ip)),
             "9.9.10.118")
    # token invalido = 400 generico; o teto vem antes da consulta
    _confere("redefinir_senha", 120,
             lambda ip: client.post(
                 "/auth/redefinir-senha",
                 json={"token": "invalido", "nova_senha": "senha-nova-1"},
                 headers=_cab(ip)), "9.9.10.120", status_ok=400)


def test_404_nao_queima_cota():
    casos = (
        ("simulado_resposta", 3600, "put",
         "/simulados/999999/questoes/1", {"resposta": "A"}),
        ("simulado_entregar", 300, "post", "/simulados/999999/entregar", None),
        ("simulado_abandonar", 300, "post", "/simulados/999999/abandonar", None),
        ("item_revisao_concluir", 1200, "post",
         "/revisao/itens/999999/concluir", None),
        ("sessao_estudo_encerrar", 600, "post",
         "/sessoes-estudo/999999/encerrar", {}),
        ("import_apagar", 300, "delete", "/imports/999999", None),
        ("import_sem_gabarito", 300, "delete",
         "/imports/999999/sem-gabarito", None),
        ("mapa_apagar", 300, "delete", "/mapas/999999", None),
    )
    for recurso, teto, metodo, url, corpo in casos:
        main._LIMITES_USO[recurso] = 2
        try:
            for _ in range(3):
                extra = {} if metodo == "delete" else {"json": corpo}
                r = getattr(client, metodo)(
                    f"{url}?aluno={ALUNO}", headers=_cab("9.9.10.122"),
                    **extra)
                assert r.status_code == 404, (recurso, r.status_code, r.text)
        finally:
            main._LIMITES_USO[recurso] = teto


def test_tetos_conta_e_sincronia_pela_conta():
    r = client.post(
        "/auth/registrar",
        json={"email": "s050@exemplo.com", "senha": "senha-de-teste-1",
              "nome": "Teste", "aceitou_termos": True},
        headers=_cab("9.9.10.124"))
    assert r.status_code in (200, 201), (r.status_code, r.text)
    token = (r.json() or {}).get("token") or (r.json() or {}).get("access_token")
    assert token, r.text
    cab = {"Authorization": f"Bearer {token}"}
    casos = (
        ("preferencias", 600, "put", "/auth/preferencias", {"tema": "claro"}),
        ("termos_aceitar", 60, "post", "/auth/termos/aceitar", {}),
        ("cronograma_escrita", 600, "put", "/cronograma", {"datas": []}),
        ("cronometro_escrita", 1200, "put", "/cronometro",
         {"estado": None, "atualizadoEm": 1}),
        ("estado_escrita", 1200, "put", "/estado", {"itens": {}}),
    )
    for recurso, teto, metodo, url, corpo in casos:
        assert main._LIMITES_USO[recurso] == teto
        main._LIMITES_USO[recurso] = 2
        try:
            for _ in range(2):
                r = getattr(client, metodo)(url, json=corpo, headers=cab)
                assert r.status_code == 200, (recurso, r.status_code, r.text)
            # cota e da conta: trocar o IP nao libera
            r = getattr(client, metodo)(
                url, json=corpo,
                headers={**cab, **_cab("9.9.10.126")})
            assert r.status_code == 429, (recurso, r.status_code, r.text)
        finally:
            main._LIMITES_USO[recurso] = teto
