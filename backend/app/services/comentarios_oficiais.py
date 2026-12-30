"""Comentários reais das questões oficiais FCC do catálogo.

As provas preparadas em ``data/provas/`` trazem só o comentário seco
("Gabarito oficial FCC... confira o fundamento no tema"). Os comentários
de verdade — por que a correta é correta, com fundamento, e por que as
principais erradas falham — vivem em ``data/comentarios-oficiais.json``,
chaveados pelo id estável da questão oficial no catálogo
(ex.: FCC_2019_TJMA_ANALISTA_DIREITO_SUPERIOR-Q42).

``aplicar`` casa cada item do catálogo com a questão já importada no
acervo (órgão/ano/nível + enunciado e alternativas normalizados).
Progresso, respostas, revisão espaçada e simulados não são tocados.
Roda na subida do servidor e depois de importar uma prova do
catálogo, então questão oficial recém importada também ganha o
comentário real. Sem casamento inequívoco, não inventa: deixa como
está.

S-090 (auditoria G3): antes cada boot sobrescrevia explanation/
topic/subject com o catálogo (correção manual desfeita no redeploy)
e uma heurística de fragmento podia cortar o início do enunciado.
Agora só PREENCHE campo vazio/placeholder (explanation vazia ou o
comentário seco "Gabarito oficial... confira o fundamento";
topic/subject em "A classificar"/"Não classificado"); valor gravado
nunca é sobrescrito. O corte do cabeçalho "Disciplina - Assunto "
colado no enunciado continua só no prefixo exato. Conflito de
gabarito acervo x catálogo segue marcando curadoria (proteção, sem
sobrescrever a letra gravada).
"""
import json
import re
import unicodedata
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "comentarios-oficiais.json"

_cache: list[dict] | None = None


def _placeholder(valor) -> bool:
    # S-655: BLOB/nao-texto legado vale vazio (placeholder), nao
    # bytes que nunca casam o texto e travam o preenchimento.
    return _texto(valor).strip().lower() in (
        "", "a classificar", "não classificado", "não classificada")


def _explanation_preenchivel(valor) -> bool:
    """Vazia ou o comentário seco da importação antiga; comentário
    real gravado (manual ou da prova) nunca é sobrescrito."""
    texto = _texto(valor).strip()  # S-655: nao-texto vale vazio
    if not texto:
        return True
    norm = _norm(texto)
    return norm.startswith("gabarito oficial") and "confira o fundamento" in norm


def _texto(valor) -> str:
    """Só texto de verdade; item malformado do catálogo vira vazio."""
    return valor if isinstance(valor, str) else ""


def _gabarito_valido(valor, opcoes: dict) -> str:
    """S-193: gabarito so vale A-E com alternativa com texto.

    Legado invalido ("F"/" "/alternativa do gabarito vazia) vale como
    ausente: nao vira "gabarito conflitante" nem pula a conferencia da
    alternativa correta. Minuscula normaliza.
    """
    letra = _texto(valor).strip().upper()
    if letra not in tuple("ABCDE"):
        return ""
    return letra if _texto(opcoes.get(letra)).strip() else ""


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", _texto(texto))
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def carregar() -> list[dict]:
    global _cache
    if _cache is None:
        try:
            dados = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            questoes = dados.get("questoes", []) if isinstance(dados, dict) else []
            # S-181: item malformado nao derruba aplicar inteiro.
            _cache = ([i for i in questoes if isinstance(i, dict)]
                      if isinstance(questoes, list) else [])
        except Exception:
            _cache = []
    return _cache


def _casa(item: dict, q) -> bool:
    """Casamento conservador catálogo x questão importada."""
    if (q.fonte or "") != "oficial_fcc":
        return False
    if item.get("orgao") and _norm(item["orgao"]) != _norm(q.orgao or ""):
        return False
    if item.get("ano") and q.year:
        try:
            if int(item["ano"]) != int(q.year):
                return False
        except (TypeError, ValueError):
            return False  # ano malformado: sem casamento inequívoco
    if item.get("nivel") and (q.nivel or "") != item["nivel"]:
        return False
    enun_item = _norm(item.get("enunciado", ""))
    enun_q = _norm(q.statement or "")
    # S-181: sem enunciado dos dois lados nao ha casamento — antes item
    # sem enunciado (ou questao com enunciado vazio) casava com qualquer
    # oficial do mesmo orgao/ano e gravava comentario de outra questao.
    if not enun_item or not enun_q:
        return False
    # O enunciado importado pode trazer o cabeçalho disciplina/tema colado
    # no início; o texto do catálogo tem de estar contido nele (ou o
    # contrário), usando um trecho longo o bastante para ser único.
    # S-357: contencao frouxa — enunciado generico/curto ("assinale a
    # alternativa correta") esta contido em qualquer questao do mesmo
    # orgao/ano/nivel e colava o comentario de outra questao (idem o
    # inverso). Fora do exato, o trecho contido tem de ser longo o
    # bastante para ser especifico, ou quase exato (proporcao alta,
    # padrao S-274); sem casamento inequivoco, nao casa.
    if enun_item != enun_q:
        trecho = enun_item[-240:] if len(enun_item) > 240 else enun_item
        if trecho in enun_q:
            contido = trecho
        elif enun_q[-240:] in enun_item:
            contido = enun_q[-240:]
        else:
            return False
        menor, maior = sorted((len(enun_item), len(enun_q)))
        if not (len(contido) >= 80
                or (len(contido) >= 50 and menor >= 0.6 * maior)):
            return False
    # Alternativa correta idêntica (normalizada) fecha o casamento.
    alts = item.get("alts") if isinstance(item.get("alts"), dict) else {}
    # S-193: letra crua ("b"/"F") nao e chave: normaliza e so vale
    # gabarito A-E com alternativa com texto dos dois lados.
    gab_item = _gabarito_valido(item.get("gab"), alts)
    correta_item = _norm(alts.get(gab_item, "")) if gab_item else ""
    opcoes_q = {"A": q.option_a, "B": q.option_b, "C": q.option_c,
                "D": q.option_d, "E": q.option_e}
    letra_q = gab_item or _gabarito_valido(q.correct_option, opcoes_q)
    correta_q = _norm(opcoes_q.get(letra_q, "")) if letra_q else ""
    if correta_item and correta_q and correta_item != correta_q:
        # Tolerância: um contém o outro (corte de linha/pontuação do PDF).
        # S-274: contencao so vale com texto longo e parecido — alternativa
        # curta ("i" de "I.", "nao") esta contida em qualquer outra
        # ("ii", "nao e permitido...") e casava comentario de outra questao.
        menor, maior = sorted((correta_item, correta_q), key=len)
        if not (len(menor) >= 10 and len(menor) >= 0.6 * len(maior)
                and menor in maior):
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
        comentario = _texto(item.get("comentario")).strip()
        if not comentario:
            # S-284: item sem comentario sumia da contabilidade
            # (catalogo != atualizadas+ja+sem)
            sem += 1
            continue
        candidatas = [q for q in oficiais if q.id not in usadas and _casa(item, q)]
        if len(candidatas) != 1:
            sem += 1
            continue
        q = candidatas[0]
        usadas.add(q.id)
        mudou = False
        # S-193: conflito so valido x valido; gabarito invalido de
        # qualquer lado vale como ausente (comentario aplica, sem
        # mandar a oficial para a Curadoria nem inventar letra).
        # Letra oficial do catalogo vale A-E mesmo sem alts no item;
        # invalida ("F"/" ") nao conflita.
        _letra = _texto(item.get("gab")).strip().upper()
        gab_catalogo = _letra if _letra in tuple("ABCDE") else ""
        gab_acervo = _gabarito_valido(q.correct_option, {
            "A": q.option_a, "B": q.option_b, "C": q.option_c,
            "D": q.option_d, "E": q.option_e})
        conflito = bool(gab_catalogo and gab_acervo and gab_catalogo != gab_acervo)
        if conflito:
            motivo = f"gabarito conflitante: acervo {gab_acervo} × catálogo oficial {gab_catalogo}"
            # S-655: review_reasons BLOB estourava o `in`/join com
            # TypeError e derrubava aplicar (boot); nao-texto=vazio.
            if not q.needs_review or motivo not in _texto(q.review_reasons):
                q.needs_review = True
                q.review_reasons = "; ".join(
                    [x for x in [_texto(q.review_reasons), motivo] if x])
                mudou = True
        elif _explanation_preenchivel(q.explanation):
            q.explanation = comentario
            mudou = True
        # Assunto/disciplina do catálogo só preenchem placeholder
        # ("A classificar"/"Não classificado"): classificação gravada
        # (manual ou não) nunca é sobrescrita no boot. O cabeçalho
        # "Disciplina - Assunto" que vazou para o enunciado na
        # importação antiga sai dele só no prefixo exato.
        assunto = _texto(item.get("assunto")).strip()
        disciplina = _texto(item.get("disciplina")).strip()
        if assunto and _placeholder(q.topic):
            q.topic = assunto[:160]
            mudou = True
        if disciplina:
            from . import curadoria as _cur
            canonica = _cur.disciplina_canonica(disciplina)
            if canonica != _cur.A_CLASSIFICAR and _placeholder(q.subject):
                q.subject = canonica
                mudou = True
            if assunto and _texto(q.statement).startswith(
                    f"{disciplina} - {assunto} "):
                limpo = _texto(q.statement)[
                    len(disciplina) + len(assunto) + 3:].strip()
                if len(limpo) >= 15:
                    q.statement = limpo
                    mudou = True
        if mudou:
            atualizadas += 1
        else:
            ja += 1
    if atualizadas:
        db.commit()
    return {"catalogo": len(itens), "atualizadas": atualizadas,
            "ja_comentadas": ja, "sem_casamento": sem}
