"""Banco do Spider: questões inéditas pré-geradas (pelo Muse) e etiquetadas
por lei + artigo (+ inciso/parágrafo quando a citação permite certeza).

Regra de condizência, inegociável: só entrega questão cuja etiqueta bate
com o artigo/trecho selecionado na lei seca. Se houver menos que o pedido,
entrega as que há e avisa quantas faltam (a tela oferece completar por IA).
Nunca entrega questão de outro artigo fingindo ser do selecionado.
Instantâneo: sem chamada de IA, sem limite de camada grátis.
"""
from __future__ import annotations

import json
import random
import re
import unicodedata
from pathlib import Path

from .questoes_geradas import ROMAN, _parse_selection, _label, _balancear, _norm

_DATA = Path(__file__).resolve().parent.parent / "data" / "banco-spider.json"
_BANCO: list[dict] | None = None

# cf88 e cf88-b são a mesma Constituição em duas entradas do catálogo
_CANONICA = {"cf88-b": "cf88"}


_KINDS_PARTE = ("caput", "inciso", "paragrafo", "alinea")

# S-575: comentario que cita a letra da alternativa ("Correta a
# D:", "a alternativa B erra", "C apaga a excecao") so continua
# certo com as alternativas na ordem original: o _balancear
# embaralha as letras e o comentario passaria a apontar para
# outra. Deteccao conservadora -- falso positivo so mantem a
# ordem autoral daquela questao, sem perder item do banco.
_CITA_LETRA_RE = re.compile(
    r"\bcorreta\s+(?:é\s+)?(?:a\s+)?[A-E]\b"
    r"|\b(?:alternativa|letra|op[cç][aã]o|item)\s+[A-E]\b"
    r"|\bgabarito\s*[:=]?\s*(?:é\s+)?"
    r"(?:a\s+|letra\s+|alternativa\s+)?[A-E]\b"
    r"|\bresposta\s+(?:correta\s+)?(?:é\s+)?(?:a\s+)?[A-E]\b"
    # S-599: "Correta: D"/"Resposta: D"/"D esta correta"
    # tambem citam a letra (forma do S-584 nas geradas); letra
    # maiuscula p/ "Correta: a igualdade..." nao virar citacao.
    r"|\b(?:correta|resposta)\s*[:=]\s*(?:a\s+)?(?-i:[A-E])\b"
    r"|(?-i:\b[A-E])\s+(?:está|esta)\s+correta\b"
    # S-611: formas com certa/certo ("Alternativa certa: D",
    # "Resposta certa: D", "Gabarito certo: D") e "D e a
    # correta" tambem citam a letra; maiuscula exigida p/
    # "Resposta certa: a igualdade..." seguir prosa.
    r"|\b(?:alternativa|letra|op[cç][aã]o|item|resposta|gabarito)"
    r"\s+(?:certa|certo)\s*(?:[:=]|é)?\s*(?:a\s+)?(?-i:[A-E])\b"
    r"|(?-i:\b[A-E])\s+é\s+(?:a\s+)?(?:correta|certa)\b"
    # S-623: forma simetrica das erradas ("A esta errada",
    # "B e C estao erradas", "A, B e C estao incorretas",
    # "E e incorreta") tambem cita a letra; maiuscula exigida
    # p/ "A lei esta errada" seguir prosa balanceada.
    # S-684: idem falsa/verdadeira e o plural com "sao" ("A e
    # falsa", "A e C sao falsas", "D e a verdadeira").
    r"|(?-i:\b[A-E])(?:\s*,\s*(?-i:[A-E]))*"
    r"(?:\s+e\s+(?-i:[A-E]))?\s+"
    r"(?:está|esta|estão|estao|é|são|sao)\s+(?:a\s+)?"
    r"(?:errada|erradas|incorreta|incorretas|correta|corretas|"
    r"certa|certas|falsa|falsas|verdadeira|verdadeiras)\b"
    r"|\b[A-E](?:\s+e\s+(?:a\s+)?[A-E])?\s+"
    r"(?:err\w*|invent\w*|troc\w*|omit\w*|acrescent\w*|apag\w*|"
    r"contrari\w*|neg\w*|afirm\w*|exclu\w*|inclu\w*|condicion\w*)\b"
    # S-635: letra entre/fechando parenteses ("(D) esta
    # correta", "D) esta correta"), "A certa e a D" e a lista
    # "Erradas: A, B e C" tambem citam a letra; maiuscula
    # exigida p/ "A certa e a igualdade..." seguir prosa.
    r"|(?-i:\(?[A-E]\))\s+(?:está|esta|é)\s+(?:a\s+)?"
    r"(?:correta|certa|errada|incorreta)\b"
    r"|\b(?:a\s+)?(?:certa|correta)\s+é\s+(?:a\s+)?(?-i:[A-E])\b"
    r"|\b(?:erradas|incorretas|falsas)\s*[:=]\s*(?-i:[A-E])\b"
    # S-648: "D e a resposta"/"D e o gabarito" e "D, portanto,
    # e a correta" tambem citam a letra; maiuscula exigida p/
    # "A resposta e a igualdade..." seguir prosa balanceada.
    r"|(?-i:\b[A-E])\s+é\s+(?:a\s+resposta|o\s+gabarito)\b"
    r"|(?-i:\b[A-E])\s*,\s*(?:portanto|logo|assim)\s*,\s*é\s+"
    r"(?:a\s+)?(?:correta|certa)\b"
    # S-660: palavra interposta ("D e a alternativa correta",
    # "D e a unica alternativa correta") tambem cita a letra;
    # maiuscula exigida p/ "A igualdade e a alternativa
    # correta..." seguir prosa balanceada.
    r"|(?-i:\b[A-E])\s+é\s+(?:a\s+)?"
    r"(?:(?:alternativa|op[cç][aã]o|letra)\s+"
    r"|única\s+(?:(?:alternativa|op[cç][aã]o|letra)\s+)?)"
    r"(?:correta|certa)\b"
    # S-684: rotulo singular com dois-pontos ("Errada: A",
    # "Certa: D", "Alternativa: D", "Letra: D") tambem cita a
    # letra; maiuscula exigida p/ "Certa: a igualdade..."
    # seguir prosa balanceada.
    r"|\b(?:alternativa|letra|op[cç][aã]o|item|certa|certo|"
    r"errada|incorreta|falsa|falso)\s*[:=]\s*(?:a\s+)?(?-i:[A-E])\b"
    # S-697: letra entre/fechando parenteses com falsa/
    # verdadeira ("(A) e falsa", "D) e a verdadeira") e rotulo
    # sem dois-pontos ("Errada e A", "Erradas sao A e C")
    # tambem citam a letra; maiuscula exigida p/ "Falsa e a
    # alegacao..." seguir prosa balanceada.
    r"|(?-i:\(?[A-E]\))\s+(?:está|esta|é)\s+(?:a\s+)?"
    r"(?:falsa|verdadeira)\b"
    r"|\b(?:errada|incorreta|falsa)\s+é\s+(?:a\s+)?(?-i:[A-E])\b"
    r"|\b(?:erradas|incorretas|falsas)\s+(?:são|sao)\s+(?-i:[A-E])\b"
    # S-709: parenteses com resposta/gabarito ("(D) e a
    # resposta", "D) e o gabarito"), palavra interposta com
    # falsa/verdadeira ("A, portanto, e falsa") e rotulo
    # invertido ("Verdadeira e D", "Certo e D") tambem citam
    # a letra; maiuscula exigida p/ "Verdadeira e a
    # igualdade..." seguir prosa balanceada.
    r"|(?-i:\(?[A-E]\))\s+é\s+(?:a\s+resposta|o\s+gabarito)\b"
    r"|(?-i:\b[A-E])\s*,\s*(?:portanto|logo|assim)\s*,\s*é\s+"
    r"(?:a\s+)?(?:falsa|verdadeira|errada|incorreta)\b"
    r"|\b(?:verdadeira|certo)\s+é\s+(?:a\s+)?(?-i:[A-E])\b"
    # S-721: rotulo com qualificador ("Gabarito oficial: D",
    # "Resposta definitiva: D", "Resposta final e D") tambem
    # cita a letra; maiuscula exigida p/ "Gabarito oficial: a
    # igualdade..." seguir prosa balanceada.
    # S-733: idem os outros substantivos de rotulo
    # ("Alternativa oficial: D", "Letra final e a D").
    r"|\b(?:gabarito|resposta|alternativa|letra|op[cç][aã]o|item)\s+"
    r"(?:oficial|definitivo|definitiva|final)\s*"
    r"(?:[:=]|é)?\s*(?:a\s+|letra\s+|alternativa\s+)?(?-i:[A-E])\b"
    # S-749: posicao ordinal tambem cita a alternativa ("a
    # quarta alternativa reproduz o caput", "a ultima opcao",
    # "4a alternativa", "o quarto item"): o embaralhamento
    # muda quem esta naquela posicao igual muda a letra.
    # Ordinal de outra coisa ("quarta hipotese do artigo")
    # nao casa: exige o substantivo da alternativa.
    r"|\b(?:primeir[oa]s?|segund[oa]s?|terceir[oa]s?|quart[oa]s?|"
    r"quint[oa]s?|últim[oa]s?|ultim[oa]s?|penúltim[oa]s?|"
    r"penultim[oa]s?|[1-5][ªº])\s+"
    r"(?:alternativas?|opção|opções|opcao|opcoes|item|itens|"
    r"assertivas?|afirmativas?)\b"
    # S-785: posicao numerica ("alternativa 4", "alternativa
    # nº 4", "opcao de numero 4", "item nº 4") tambem cita a
    # posicao, forma do S-770 nas geradas; so a ordinal do
    # S-749 era detectada aqui. Numero de outra coisa (prazo)
    # nao casa: exige o substantivo da alternativa.
    r"|\b(?:alternativas?|opção|opções|opcao|opcoes)\s+"
    r"(?:de\s+)?(?:n[º°o]\.?|número|numero|#)?\s*"
    r"[1-5][ªº]?(?![0-9])"
    r"|\b(?:item|itens|assertivas?|afirmativas?)\s+"
    r"(?:de\s+)?(?:n[º°o]\.?|número|numero|#)\s*"
    r"[1-5][ªº]?(?![0-9])"
    # S-857: posicao com numero por extenso ("a opcao numero
    # quatro", "o item numero quatro", "alternativa de
    # numero quatro") tambem cita a posicao; so a ordinal
    # (S-749) e a numerica (S-785) eram detectadas. Numero
    # de outra coisa nao casa: exige o substantivo da
    # alternativa e o marcador de numero.
    r"|\b(?:alternativas?|opção|opções|opcao|opcoes|item|itens|"
    r"assertivas?|afirmativas?)\s+"
    r"(?:de\s+)?(?:n[º°o]\.?|número|numero|#)\s*"
    r"(?:um|uma|dois|duas|tres|três|quatro|cinco|"
    r"primeir[oa]|segund[oa]|terceir[oa]|quart[oa]|quint[oa])\b"
    # S-797: letra entre parenteses/colchetes/aspas apos o
    # rotulo ("a alternativa (D) reproduz", "gabarito: (D)",
    # "a alternativa 'D'") tambem cita a letra, forma das
    # geradas; maiuscula exigida p/ prosa seguir balanceada.
    r"|\b(?:alternativa|letra|op[cç][aã]o|item|resposta|"
    r"gabarito|correta|certa|errada|incorreta|falsa)"
    r"(?:\s+(?:correta|certa|certo|oficial|definitiva|final))?"
    r"\s*(?:[:=]|é|e(?=\s))?\s*"
    r"(?:a\s+|letra\s+|alternativa\s+)?"
    r"[\"'“‘(\[]\s*(?-i:[A-E])\s*[\"'”’)\]]"
    # S-809: letra sem verbo ("(D) correta", "D correta",
    # "D, a correta,", "D: correta") tambem cita a letra;
    # maiuscula exigida e "A correta..." (artigo) fora da
    # forma pelada p/ prosa seguir balanceada.
    r"|(?-i:\([A-E]\))\s+"
    r"(?:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|(?-i:\b[B-E])\s+"
    r"(?:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|(?-i:\b[A-E])\s*[:\-–—]\s*"
    r"(?:correta|certa|errada|incorreta|falsa|verdadeira)\b"
    r"|(?-i:\b[A-E])\s*,\s*a\s+(?:correta|certa)\s*,"
    # S-821: verbo de marcar com a letra ("Assinale a D",
    # "Marque a D", "a ser assinalada e a D") tambem cita a
    # letra; maiuscula exigida p/ "Assinale a alternativa
    # correta..."/"Escolha a igualdade..." seguirem prosa.
    r"|\b(?:assinal\w+|marc\w+|marq\w+|escolh\w+|opt\w+|"
    r"selecion\w+|indic\w+)\s+(?:é\s+|e\s+)?"
    r"(?:a\s+|o\s+|pela\s+|pelo\s+)?"
    r"(?-i:[A-E])\b"
    # S-833: letra como escolhida ("D e a escolhida", "A
    # escolha recai sobre a D", "Fico com a D", "Vou de D")
    # tambem cita a letra; maiuscula exigida p/ "Fico com a
    # igualdade..." seguir prosa balanceada.
    r"|(?-i:\b[A-E])\s+(?:é|e(?=\s))\s+(?:a\s+)?"
    r"(?:escolhida|escolhido)\b"
    r"|\b(?:escolha|gabarito|resposta)\s+recai\s+"
    r"(?:(?:sobre|na|no)\s+)?(?:a\s+)?(?-i:[A-E])\b"
    r"|\bfico\s+com\s+(?:a\s+)?(?-i:[A-E])\b"
    r"|\bvou\s+(?:de|com)\s+(?:a\s+)?(?-i:[A-E])\b"
    # S-845: passado da escolhida ("D foi a escolhida", "A
    # escolhida foi a D", "A escolha/gabarito/resposta foi
    # a D") tambem cita a letra; maiuscula exigida p/ "A
    # escolhida foi a igualdade..." seguir prosa balanceada.
    r"|(?-i:\b[A-E])\s+foi\s+(?:a\s+)?(?:escolhida|escolhido)\b"
    r"|\b(?:a\s+)?(?:escolhida|escolhido)\s+foi\s+(?:a\s+)?"
    r"(?-i:[A-E])\b"
    r"|\b(?:escolha|gabarito|resposta)\s+foi\s+(?:a\s+)?"
    r"(?-i:[A-E])\b"
    # S-869: letra como a que deve ser assinalada ("D deve
    # ser assinalada", "a alternativa assinalada deve ser a
    # D", "D e a alternativa que deve ser assinalada",
    # "Assinala-se a D") tambem cita a letra; maiuscula
    # exigida p/ "A igualdade deve ser assinalada..." e "a
    # alternativa assinalada pelo aluno..." seguirem prosa.
    r"|(?-i:\b[A-E])\s+deve\s+ser\s+"
    r"(?:assinalad[oa]|marcad[oa]|escolhid[oa])\b"
    r"|\b(?:alternativa|op[cç][aã]o|letra|assertiva|afirmativa)\s+"
    r"(?:assinalada|marcada|escolhida)\s+deve\s+ser\s+"
    r"(?:a\s+)?(?-i:[A-E])\b"
    r"|\bitem\s+(?:assinalado|marcado|escolhido)\s+deve\s+ser\s+"
    r"(?:o\s+)?(?-i:[A-E])\b"
    r"|(?-i:\b[A-E])\s+é\s+(?:a\s+)?"
    r"(?:alternativa|op[cç][aã]o|letra|assertiva)\s+que\s+"
    r"deve\s+ser\s+(?:assinalada|marcada|escolhida)\b"
    r"|\b(?:assinala|marca|escolhe|seleciona)-se\s+"
    r"(?:a\s+)?(?-i:[A-E])\b",
    re.I)


def _questao_valida(q) -> bool:
    """S-172 (L17): item malformado do banco-spider.json e ignorado, nao
    derruba a rota com KeyError. So entra questao com etiqueta e corpo
    completos (id/lei/artigo/enunciado/alts/gab/comentario)."""
    if not isinstance(q, dict):
        return False
    # S-227: valor da etiqueta tambem conta, nao so o tipo.
    # id/lei com espaco em volta nunca casam; artigo 0/negativo
    # saia rotulado "art. 0o"/"art. -3o".
    if not isinstance(q.get("id"), str) or q["id"] != q["id"].strip() \
            or not q["id"]:
        return False
    if not isinstance(q.get("lei"), str) or q["lei"] != q["lei"].strip() \
            or not q["lei"]:
        return False
    if not isinstance(q.get("artigo"), int) or isinstance(q["artigo"], bool) \
            or q["artigo"] < 1:
        return False
    if not isinstance(q.get("enunciado"), str) or not q["enunciado"].strip():
        return False
    alts = q.get("alts")
    # S-199: alts tem de ser exatamente A-E e gab em A-E. Item com
    # alts incompletas (so A/B) ou gab fora de A-E passava daqui e
    # estourava StopIteration no _balancear, derrubando a rota.
    if not isinstance(alts, dict) or set(alts) != set("ABCDE"):
        return False
    if any(not isinstance(v, str) or not v.strip() for v in alts.values()):
        return False
    # S-515: alternativas gemeas (mesmo texto salvo caixa/acento/
    # pontuacao final) tornam a questao impossivel apos o
    # embaralhamento das letras: o texto certo aparece em duas
    # letras e so uma e o gabarito. Distintas, como nas geradas.
    if len({_norm(v).strip(" .") for v in alts.values()}) < 5:
        return False
    if q.get("gab") not in tuple("ABCDE"):
        return False
    # S-227: comentario vazio entrega questao sem gabarito comentado.
    if not isinstance(q.get("comentario"), str) or not q["comentario"].strip():
        return False
    # S-224: tipo da etiqueta tambem conta. adct="false" (texto)
    # e truthy e casava com selecao ADCT rotulando "ADCT art."
    # sem ser; parte.id em lista virava repr no rotulo; sufixo/
    # topico nao-texto saiam para a tela. Fora do tipo = item
    # ignorado (padrao S-172/S-199).
    # S-227: sufixo so ''/None ou letra maiuscula (o que a selecao
    # produz); sufixo de espaco virava rotulo "art. 5- ". topico
    # ausente vale '', mas None presente saia null para a tela.
    sufixo = q.get("sufixo")
    if sufixo is not None and (not isinstance(sufixo, str)
                               or (sufixo and not (sufixo.isalpha()
                                                   and sufixo.isupper()
                                                   and len(sufixo) <= 2))):
        return False
    if "topico" in q and not isinstance(q["topico"], str):
        return False
    if q.get("adct") is not None and not isinstance(q["adct"], bool):
        return False
    parte = q.get("parte")
    if parte is not None:
        if not isinstance(parte, dict) or parte.get("kind") not in _KINDS_PARTE:
            return False
        if parte["kind"] != "caput" and parte.get("id") is None:
            return False
        pid = parte.get("id")
        if pid is not None and (isinstance(pid, bool)
                                or not isinstance(pid, (str, int))):
            return False
        # S-227: parte.id vazio/0 virava rotulo ", "/"par. 0o".
        if parte["kind"] != "caput" and (
                (isinstance(pid, str) and not pid.strip())
                or (isinstance(pid, int) and pid < 1)):
            return False
        # S-525: formato do id por kind, nao so tipo/presenca:
        # inciso "ABC"/5/IIII, alinea "12", paragrafo "abc"/"0-A"
        # e caput com id estranho saiam rotulados como trecho que
        # nao existe. Formatos reais do banco seguem: caput sem
        # id ou "caput", paragrafo int/"unico" (com acento)/"1-A",
        # inciso romano com sufixo, alinea de uma letra.
        texto_pid = pid.strip() if isinstance(pid, str) else pid
        if parte["kind"] == "caput":
            if texto_pid is not None and texto_pid != "caput":
                return False
        elif parte["kind"] == "inciso":
            m = re.fullmatch(r"([IVXLC]+)(?:-[A-Za-z])?",
                             texto_pid.upper()) \
                if isinstance(texto_pid, str) else None
            if not m or not ROMAN.match(m.group(1)):
                return False
        elif parte["kind"] == "alinea":
            if not isinstance(texto_pid, str) \
                    or not re.fullmatch(r"[A-Za-z]", texto_pid):
                return False
        elif parte["kind"] == "paragrafo" \
                and isinstance(texto_pid, str):
            sem_acento = "".join(
                c for c in unicodedata.normalize("NFKD", texto_pid)
                if not unicodedata.combining(c)).lower()
            m = re.fullmatch(r"(\d+)(?:-[A-Za-z])?", texto_pid)
            if sem_acento != "unico" and (not m or int(m.group(1)) < 1):
                return False
        # S-537: formato do pai, nao so do id: pai em lista/dict/
        # bool, "ABC"/"IIII"/"§ 1"/0 e caput/paragrafo com pai
        # passavam. Pai de alinea e inciso ou paragrafo; pai de
        # inciso e paragrafo (formatos que a selecao produz).
        pai = parte.get("pai")
        if pai is not None:
            def _pai_paragrafo(v) -> bool:
                if isinstance(v, bool):
                    return False
                if isinstance(v, int):
                    return v >= 1
                if not isinstance(v, str):
                    return False
                v = v.strip()
                sem_acento = "".join(
                    c for c in unicodedata.normalize("NFKD", v)
                    if not unicodedata.combining(c)).lower()
                m = re.fullmatch(r"(\d+)(?:-[A-Za-z])?", v)
                return sem_acento == "unico" or (
                    bool(m) and int(m.group(1)) >= 1)

            def _pai_inciso(v) -> bool:
                if not isinstance(v, str):
                    return False
                m = re.fullmatch(r"([IVXLC]+)(?:-[A-Za-z])?",
                                 v.strip().upper())
                return bool(m) and bool(ROMAN.match(m.group(1)))

            if parte["kind"] == "alinea":
                if not (_pai_inciso(pai) or _pai_paragrafo(pai)):
                    return False
            elif parte["kind"] == "inciso":
                if not _pai_paragrafo(pai):
                    return False
            else:  # caput/paragrafo nao tem pai
                return False
    return True


def _carregar() -> list[dict]:
    global _BANCO
    if _BANCO is None:
        try:
            dados = json.loads(_DATA.read_text(encoding="utf-8"))
        except Exception:
            dados = []
        _BANCO = [q for q in dados if _questao_valida(q)] \
            if isinstance(dados, list) else []
    if not isinstance(_BANCO, list):
        return []
    # S-478: id repetido no JSON entregava a mesma questao duas
    # vezes na mesma leva e inflava disponiveis; fica a primeira.
    vistos: set = set()
    saida = []
    for q in _BANCO:
        if _questao_valida(q) and q["id"] not in vistos:
            vistos.add(q["id"])
            saida.append(q)
    return saida


def _id_parte_canonico(kind, pid):
    """S-236: forma canonica do id da parte, a mesma que a selecao
    produz (_parse_selection): caput sem id, paragrafo unico sem
    acento, paragrafo numerico sem zero a esquerda, inciso romano
    maiusculo, alinea minuscula. O banco real grava caput com
    id="caput" (30 itens) e paragrafo unico com acento (3 itens);
    comparando o texto cru, essas questoes nunca casavam com a
    selecao do trecho e o rotulo saia com ordinal errado."""
    if kind == "caput" or pid is None:
        return None
    texto = str(pid).strip()
    if kind == "paragrafo":
        sem_acento = "".join(
            c for c in unicodedata.normalize("NFKD", texto)
            if not unicodedata.combining(c))
        if sem_acento.lower() == "unico":
            return "unico"
        if texto.isdigit():
            return str(int(texto))
        ms = re.match(r"^(\d+)-([A-Za-z])$", texto)
        if ms:
            return f"{int(ms.group(1))}-{ms.group(2).upper()}"
        return texto
    if kind == "inciso":
        return texto.upper()
    if kind == "alinea":
        return texto.lower()
    return texto


def _parte_bate(parte_q: dict | None, partes_sel: list[dict] | None) -> bool:
    """Seleção de artigo inteiro aceita qualquer parte. Seleção de trecho
    (caput/inciso/parágrafo/alínea) só aceita questão etiquetada naquele
    trecho — sem etiqueta de parte, não entra (não chutar condizência)."""
    if not partes_sel:
        return True
    if not parte_q:
        return False
    def _pai_paragrafo(v) -> bool:
        if isinstance(v, bool):
            return False
        if isinstance(v, int):
            return v >= 1
        if not isinstance(v, str):
            return False
        v = v.strip()
        sem_acento = "".join(
            c for c in unicodedata.normalize("NFKD", v)
            if not unicodedata.combining(c)).lower()
        return sem_acento == "unico" or bool(
            re.fullmatch(r"\d+(?:-[A-Za-z])?", v))

    def _pai_inciso(v) -> bool:
        if not isinstance(v, str):
            return False
        m = re.fullmatch(r"([IVXLC]+)(?:-[A-Za-z])?",
                         v.strip().upper())
        return bool(m) and bool(ROMAN.match(m.group(1)))

    for p in partes_sel:
        if p["kind"] in ("incisos", "paragrafos"):
            if parte_q["kind"] == p["kind"][:-1]:
                return True
            # S-761: filho do trecho plural tambem e do trecho
            # (alinea do inciso; inciso/alinea do paragrafo),
            # como o extract_selected inclui os filhos (S-255).
            # Sem pai/par na etiqueta segue fail-closed.
            if p["kind"] == "incisos" \
                    and parte_q["kind"] == "alinea" \
                    and _pai_inciso(parte_q.get("pai")):
                return True
            if p["kind"] == "paragrafos" \
                    and parte_q["kind"] in ("inciso", "alinea") \
                    and (_pai_paragrafo(parte_q.get("pai"))
                         or _pai_paragrafo(parte_q.get("par"))):
                return True
        elif parte_q["kind"] == p["kind"] and (
                _id_parte_canonico(parte_q["kind"], parte_q.get("id"))
                == _id_parte_canonico(p["kind"], p.get("id"))):
            # S-306: pai pedido (alinea a do paragrafo 2) nao casa
            # etiqueta sem pai igual — indistinguivel da alinea a
            # do paragrafo 1; fail-closed, faltam avisa.
            if p.get("pai"):
                def _norm_pai(v):
                    # S-549: mesma forma canonica do id (S-236):
                    # pai "01"/"1-a"/"i-a" (aceitos na validacao
                    # S-537) nunca casava com a selecao
                    # "1"/"1-A"/"I-A".
                    v = str(v or "").strip()
                    sem_acento = "".join(
                        c for c in unicodedata.normalize("NFKD", v)
                        if not unicodedata.combining(c))
                    if sem_acento.lower() == "unico":
                        return "unico"
                    m = re.fullmatch(r"(\d+)(?:-([A-Za-z]))?", v)
                    if m:
                        return str(int(m.group(1))) + (
                            f"-{m.group(2).upper()}" if m.group(2) else "")
                    return v.upper()
                if _norm_pai(parte_q.get("pai")) != _norm_pai(p["pai"]):
                    continue
                # S-585: paragrafo ancestral pedido ("5 § 2 I a")
                # tambem precisa bater na etiqueta; sem ele a
                # alinea do § 1 (ou sem paragrafo, indistinguivel)
                # era entregue como do § 2. Pai sendo o proprio
                # paragrafo ("5 § 2 alinea a") ja prova o trecho.
                if p.get("par") and str(p["pai"])[:1].isalpha() \
                        and _norm_pai(parte_q.get("par")) \
                        != _norm_pai(p["par"]):
                    continue
            return True
    return False


def _rotulo_questao(q: dict) -> str:
    base = f"{'ADCT ' if q.get('adct') else ''}art. {q['artigo']}"
    if q.get("sufixo"):
        base += f"-{q['sufixo']}"
    elif q["artigo"] <= 9:
        base += "º"
    p = q.get("parte")
    if p:
        if p["kind"] == "caput":
            base += ", caput"
        elif p["kind"] == "inciso":
            base += f", {_id_parte_canonico('inciso', p['id'])}"
        elif p["kind"] == "paragrafo":
            pid = _id_parte_canonico("paragrafo", p["id"])
            if pid == "unico":
                base += ", parágrafo único"
            elif "-" in str(pid):
                num, suf = str(pid).split("-", 1)
                base += f", § {num}º-{suf}"
            else:
                base += f", § {pid}º"
        elif p["kind"] == "alinea":
            base += f", alínea {_id_parte_canonico('alinea', p['id'])}"
    return base


def buscar(law_key: str, selection: str, quantidade: int,
           excluir: list[str] | None = None) -> dict:
    # S-490: quantidade nao-inteira (5.5/True/texto) passava na
    # faixa ou derrubava com TypeError; 5.5 entregava 6 questoes.
    if isinstance(quantidade, bool) \
            or not isinstance(quantidade, int) \
            or not (1 <= quantidade <= 20):
        raise ValueError("Quantidade inválida: escolha 5, 10 ou 20.")
    lei = _CANONICA.get(law_key, law_key)
    chaves = _parse_selection(selection)
    if not chaves:
        raise ValueError("Selecione ao menos um artigo para buscar no banco.")
    # S-409: excluir sujo (lista/dict) derrubava com TypeError
    excluir = {x for x in (excluir or []) if isinstance(x, str)}
    candidatas: list[dict] = []
    for q in _carregar():
        # S-561: canonizar tambem o lado do item — questao
        # etiquetada cf88-b nao casava nem com cf88 nem cf88-b.
        if _CANONICA.get(q["lei"], q["lei"]) != lei \
                or q["id"] in excluir:
            continue
        for k in chaves:
            if (q["artigo"] == k["num"] and (q.get("sufixo") or "") == k["suffix"]
                    and bool(q.get("adct")) == bool(k["adct"])
                    and _parte_bate(q.get("parte"), k.get("partes"))):
                candidatas.append(q)
                break
    rng = random.Random()
    rng.shuffle(candidatas)
    # distribui entre os artigos selecionados (não entrega tudo de um só
    # quando há vários), mantendo embaralhamento dentro de cada artigo
    escolhidas: list[dict] = []
    por_artigo: dict[tuple, list[dict]] = {}
    for q in candidatas:
        por_artigo.setdefault((q["artigo"], q.get("sufixo") or "", bool(q.get("adct"))), []).append(q)
    filas = list(por_artigo.values())
    while len(escolhidas) < quantidade and any(filas):
        for fila in filas:
            if fila and len(escolhidas) < quantidade:
                escolhidas.append(fila.pop(0))
    questions = []
    for i, q in enumerate(escolhidas):
        questao = {
            "id": q["id"], "statement": q["enunciado"], "options": dict(q["alts"]),
            "answer": q["gab"], "explanation": q["comentario"],
            "artigo": _rotulo_questao(q), "topico": q.get("topico", ""),
        }
        # S-575: comentario citando letra sai na ordem original
        # S-773: enunciado citando letra/posicao idem -- so o
        # comentario era conferido e o embaralhamento fazia o
        # enunciado apontar para outra alternativa.
        questions.append(questao if _CITA_LETRA_RE.search(q["comentario"])
                         or _CITA_LETRA_RE.search(q["enunciado"])
                         else _balancear(questao, i, rng))
    labels = [_label(k) for k in chaves]
    faltam = quantidade - len(questions)
    if not questions:
        aviso = (f"O banco de inéditas ainda não tem questão de {', '.join(labels)} "
                 "nesta lei. Gere por IA ou escolha outro artigo.")
    elif faltam > 0:
        aviso = (f"O banco de inéditas tem {len(candidatas)} questões de "
                 f"{', '.join(labels)}; entreguei {len(questions)} e faltam {faltam}. "
                 "Complete por IA se quiser fechar a quantidade.")
    else:
        aviso = ""
    return {"questions": questions, "labels": labels, "missing": [],
            "provider": "banco-spider", "pedidas": quantidade,
            "entregues": len(questions), "disponiveis": len(candidatas),
            "faltam": max(0, faltam), "aviso": aviso, "cache": False}
