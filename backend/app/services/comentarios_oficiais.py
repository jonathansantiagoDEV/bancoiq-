"""Comentários reais das questões oficiais FCC do catálogo.

As provas preparadas em ``data/provas/`` trazem só o comentário seco
("Gabarito oficial FCC... confira o fundamento no tema"). Os comentários
de verdade — por que a correta é correta, com fundamento, e por que as
principais erradas falham — vivem em ``data/comentarios-oficiais.json``,
chaveados pelo id estável da questão oficial no catálogo
(ex.: FCC_2019_TJMA_ANALISTA_DIREITO_SUPERIOR-Q42).

``aplicar`` casa cada item do catálogo com a questão já importada no
acervo (órgão/ano/nível + enunciado e alternativas normalizados) e
atualiza SÓ o campo ``explanation``: progresso, respostas, revisão
espaçada e simulados não são tocados. Roda na subida do servidor e
depois de importar uma prova do catálogo, então questão oficial recém
importada também ganha o comentário real. Idempotente: rodar de novo
não muda nada. Sem casamento inequívoco, não inventa: deixa como está.
"""
import json
import re
import unicodedata
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "comentarios-oficiais.json"

_cache: list[dict] | None = None


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def carregar() -> list[dict]:
    global _cache
    if _cache is None:
        try:
            dados = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            _cache = dados.get("questoes", [])
        except Exception:
            _cache = []
    return _cache


def _casa(item: dict, q) -> bool:
    """Casamento conservador catálogo x questão importada."""
    if (q.fonte or "") != "oficial_fcc":
        return False
    if item.get("orgao") and _norm(item["orgao"]) != _norm(q.orgao or ""):
        return False
    if item.get("ano") and q.year and int(item["ano"]) != int(q.year):
        return False
    if item.get("nivel") and (q.nivel or "") != item["nivel"]:
        return False
    enun_item = _norm(item.get("enunciado", ""))
    enun_q = _norm(q.statement or "")
    # O enunciado importado pode trazer o cabeçalho disciplina/tema colado
    # no início; o texto do catálogo tem de estar contido nele (ou o
    # contrário), usando um trecho longo o bastante para ser único.
    trecho = enun_item[-240:] if len(enun_item) > 240 else enun_item
    if trecho and trecho not in enun_q and enun_q[-240:] not in enun_item:
        return False
    # Alternativa correta idêntica (normalizada) fecha o casamento.
    alts = item.get("alts") or {}
    correta_item = _norm(alts.get(item.get("gab", ""), ""))
    opcoes_q = {"A": q.option_a, "B": q.option_b, "C": q.option_c,
                "D": q.option_d, "E": q.option_e}
    correta_q = _norm(opcoes_q.get(item.get("gab") or q.correct_option or "", ""))
    if correta_item and correta_q and correta_item != correta_q:
        # Tolerância: um contém o outro (corte de linha/pontuação do PDF).
        if correta_item not in correta_q and correta_q not in correta_item:
            return False
    return True


def aplicar(db, owner_id: str = "local-dev") -> dict:
    """Atualiza explanation das oficiais já importadas. Não apaga nada."""
    from ..models import Question

    itens = carregar()
    if not itens:
        return {"catalogo": 0, "atualizadas": 0, "ja_comentadas": 0, "sem_casamento": 0}
    oficiais = (db.query(Question)
                .filter(Question.owner_id == owner_id,
                        Question.fonte == "oficial_fcc")
                .all())
    atualizadas = ja = sem = 0
    usadas: set[int] = set()
    for item in itens:
        comentario = (item.get("comentario") or "").strip()
        if not comentario:
            continue
        candidatas = [q for q in oficiais if q.id not in usadas and _casa(item, q)]
        if len(candidatas) != 1:
            sem += 1
            continue
        q = candidatas[0]
        usadas.add(q.id)
        mudou = False
        gab_catalogo = (item.get("gab") or "").strip().upper()
        gab_acervo = (q.correct_option or "").strip().upper()
        conflito = bool(gab_catalogo and gab_acervo and gab_catalogo != gab_acervo)
        if conflito:
            motivo = f"gabarito conflitante: acervo {gab_acervo} × catálogo oficial {gab_catalogo}"
            if not q.needs_review or motivo not in (q.review_reasons or ""):
                q.needs_review = True
                q.review_reasons = "; ".join([x for x in [(q.review_reasons or ""), motivo] if x])
                mudou = True
        elif (q.explanation or "").strip() != comentario:
            q.explanation = comentario
            mudou = True
        # Assunto/disciplina do catálogo são a classificação oficial:
        # gravam no tópico/disciplina (antes ficava "A classificar" mesmo
        # com o assunto conhecido) e o cabeçalho "Disciplina - Assunto"
        # que vazou para o enunciado na importação antiga sai dele.
        assunto = (item.get("assunto") or "").strip()
        disciplina = (item.get("disciplina") or "").strip()
        if assunto and (q.topic or "").strip() != assunto:
            q.topic = assunto[:160]
            mudou = True
        if disciplina:
            from . import curadoria as _cur
            canonica = _cur.disciplina_canonica(disciplina)
            if canonica != _cur.A_CLASSIFICAR and q.subject != canonica:
                q.subject = canonica
                mudou = True
            if assunto and (q.statement or "").startswith(
                    f"{disciplina} - {assunto} "):
                limpo = q.statement[len(disciplina) + len(assunto) + 3:].strip()
                if len(limpo) >= 15:
                    q.statement = limpo
                    mudou = True
        # fragmento de assunto quebrado vazado no inicio do enunciado
        assunto_norm = _norm(assunto)
        enun = q.statement or ""
        primeira = enun.split(" ", 1)[0] if enun else ""
        if assunto and _norm(primeira) and assunto_norm.endswith(_norm(primeira)) \
                and not _norm(enun).startswith(assunto_norm) and len(enun) > len(primeira) + 15:
            q.statement = enun[len(primeira):].strip()
            mudou = True
        if mudou:
            atualizadas += 1
        else:
            ja += 1
    if atualizadas:
        db.commit()
    return {"catalogo": len(itens), "atualizadas": atualizadas,
            "ja_comentadas": ja, "sem_casamento": sem}
