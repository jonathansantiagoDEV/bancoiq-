"""Correções do zip do Claude (fiscalização 2026-12-21) mescladas no head.

1. Conferência cega das questões geradas: revisor sem gabarito só aprova
   a questão em que chega à mesma letra; X/desalinhado reprova.
2. answer vazio não passa na validação ('' in 'ABCDE' é True em Python).
3. transferir_historico do saneamento move também cartão de erro e
   destaque, com merge de etapa na colisão, sem apagar histórico.
Roda: python tests/test_claude_zip_18q.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="editalize-18q-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"

from app.services import questoes_geradas as qg  # noqa: E402


def _cand(answer="B", statement="Questão de teste sobre o trecho?"):
    return {"statement": statement, "answer": answer,
            "options": {L: f"alternativa {L} do teste" for L in "ABCDE"},
            "explanation": "explicação", "artigo": "art. 37"}


def _test_conferencia_cega():
    cands = [_cand("B", "Primeira questão do teste?"),
             _cand("A", "Segunda questão do teste?"),
             _cand("C", "Terceira questão do teste?")]
    original = qg.ai_extract.call_with_system
    try:
        # revisor concorda com a 1ª, discorda da 2ª, X na 3ª
        qg.ai_extract.call_with_system = lambda *a, **k: {"respostas": ["B", "E", "X"]}
        aprovadas = qg._conferir("trecho", cands)
        assert [q["statement"] for q in aprovadas] == ["Primeira questão do teste?"]
        # resposta desalinhada reprova tudo (não dá para mapear)
        qg.ai_extract.call_with_system = lambda *a, **k: {"respostas": ["B"]}
        assert qg._conferir("trecho", cands) == []
        # sem candidatas não chama a IA
        def _explode(*a, **k):
            raise AssertionError("não devia chamar")
        qg.ai_extract.call_with_system = _explode
        assert qg._conferir("trecho", []) == []
    finally:
        qg.ai_extract.call_with_system = original


def _test_answer_vazio_rejeitado():
    lei = "Art. 37. A administração pública obedecerá aos princípios de legalidade.\n"
    trecho, labels, _ = qg.extract_selected(lei, "37")
    raw = [{"statement": "Segundo o trecho, assinale a correta.",
            "answer": "", "artigo": "art. 37",
            "explanation": "O art. 37 impõe legalidade à administração.",
            "options": {L: f"texto distinto da alternativa {L} aqui"
                        for L in "ABCDE"}}]
    out = []
    qg._validar(raw, out, set(), 10, trecho=trecho, labels=labels)
    assert out == [], out


def _test_transferir_historico_item_e_destaque():
    from app import main as _main  # noqa: F401  (boot cria as tabelas)
    from app.database import SessionLocal
    from app.models import (Attempt, DestaqueTexto, ItemRevisao, Question,
                            RevisaoEspacada)
    from app.services import saneamento

    db = SessionLocal()
    opts = dict(option_a="alfa", option_b="beta", option_c="gama",
                option_d="delta", option_e="epsilon")
    fica = Question(owner_id="user:1", subject="Direito Constitucional",
                    topic="Teste", statement="Questão que fica no acervo?",
                    correct_option="A", explanation="boa", **opts)
    sai = Question(owner_id="user:1", subject="Direito Constitucional",
                   topic="Teste", statement="Questão que fica no acervo?",
                   correct_option="A", explanation="curta", **opts)
    db.add_all([fica, sai])
    db.flush()
    att = Attempt(owner_id="user:1", question_id=sai.id,
                  selected_option="B", is_correct=False, elapsed_seconds=30)
    item_sai = ItemRevisao(owner_id="user:1", tipo="erro", ref=str(sai.id),
                           etapa=3, concluido=False,
                           vencimento=datetime.utcnow() + timedelta(days=7))
    item_fica = ItemRevisao(owner_id="user:1", tipo="erro", ref=str(fica.id),
                            etapa=1, concluido=True,
                            vencimento=datetime.utcnow() + timedelta(days=1))
    dest = DestaqueTexto(owner_id="user:1", client_id="d1",
                         scope=f"q:{sai.id}:enunciado", inicio=0, fim=5,
                         cor="amarelo")
    db.add_all([att, item_sai, item_fica, dest])
    db.commit()

    saneamento.transferir_historico(db, [sai.id], fica.id)
    db.commit()
    db.expire_all()
    assert db.get(Attempt, att.id).question_id == fica.id
    itens = db.query(ItemRevisao).filter_by(owner_id="user:1", tipo="erro").all()
    assert len(itens) == 1 and itens[0].ref == str(fica.id)
    assert itens[0].etapa == 3 and itens[0].concluido is False  # merge, sem perder
    assert db.get(DestaqueTexto, dest.id).scope == f"q:{fica.id}:enunciado"
    # transferir para si mesmo é no-op
    saneamento.transferir_historico(db, [fica.id], fica.id)
    db.commit()
    assert db.query(RevisaoEspacada).count() == 0


if __name__ == "__main__":
    _test_conferencia_cega()
    _test_answer_vazio_rejeitado()
    _test_transferir_historico_item_e_destaque()
    print("OK test_claude_zip_18q")
