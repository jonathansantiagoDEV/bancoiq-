"""Mapeamento do edital enviado pela própria conta.

A IA só organiza o que está no texto: cada matéria/tópico precisa
trazer um trecho literal de evidência, conferido contra o edital
antes de voltar para revisão. Nada é salvo aqui; salvar é decisão
explícita da pessoa depois de revisar/editar.
"""
from __future__ import annotations

import re
import unicodedata

from . import ai_extract

MAX_CHARS = 180_000
CHUNK_CHARS = 24_000

SYSTEM = """Você verticaliza o conteúdo programático de um edital de concurso.

Regras obrigatórias:
1. Use SOMENTE o texto do edital fornecido. Nunca invente matéria, bloco,
   tópico, cargo, banca ou data que não estejam escritos nele.
2. Separe em blocos (ex.: conhecimentos gerais/específicos, somente se o
   edital indicar), matérias dentro de cada bloco e tópicos de cada matéria.
   Se o edital não separar blocos, use um único bloco chamado "Edital".
3. Para CADA matéria e CADA tópico, copie em "trecho" um pedaço literal e
   curto do edital que prove que ele está lá. Sem trecho literal, não inclua.
4. Não resuma tópicos com palavras suas: mantenha os nomes do edital.
   Pode apenas limpar numeração, quebras de linha e caixa alta.
5. Ignore regras administrativas, cronograma do certame, remuneração,
   requisitos, recursos e anexos que não sejam conteúdo programático.
6. concurso.nome/cargo/banca/dataProva só se estiverem explícitos no texto;
   senão deixe "". dataProva no formato AAAA-MM-DD somente se a data da
   prova estiver escrita por extenso/número no edital.

Responda APENAS JSON válido:
{"concurso":{"nome":"","cargo":"","banca":"","dataProva":""},
 "blocos":[{"nome":"Edital","materias":[
   {"nome":"Nome da matéria","trecho":"trecho literal do edital",
    "topicos":[{"nome":"Nome do tópico","trecho":"trecho literal"}]}]}]}"""


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _contem_palavra(fonte_norm: str, termo_norm: str) -> bool:
    # S-280: substring dentro de outra palavra nao prova nada
    # ("Arte" em "parte", "Ana" em "semana" passavam como materia/
    # concurso). _norm so deixa [a-z0-9 ], entao fronteira e espaco.
    return bool(termo_norm) and f" {termo_norm} " in f" {fonte_norm} "


def _evidencia_ok(nome: str, trecho: str, fonte_norm: str) -> bool:
    """Nome precisa estar no edital e o trecho precisa ser literal."""
    # S-209: trecho nao-texto nao prova nada (repr de lista contem
    # o nome e passava); vale vazio, nome literal sozinho nao basta.
    n = _norm(nome) if isinstance(nome, str) else ""
    t = _norm(trecho) if isinstance(trecho, str) else ""
    if len(n) < 3 or not _contem_palavra(fonte_norm, n):
        return False
    # Nome literal no edital já prova; trecho literal ou contendo o
    # nome confirma o contexto. Nome fora do edital nunca passa.
    return (len(t) >= 8 and t in fonte_norm) or _contem_palavra(t, n)


_MESES = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho",
          "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def _data_evidenciada(data: str, fonte_norm: str) -> bool:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", data or "")
    if not m:
        return False
    ano, mes, dia = (int(g) for g in m.groups())
    try:
        from datetime import date
        date(ano, mes, dia)
    except ValueError:
        return False
    # S-416: zero so de um lado ("5/03/2027", "05 de marco") e a
    # mesma data escrita; todas as combinacoes de padding valem,
    # a ordem dos tokens continua exigindo a data exata.
    dias, meses = (dia, f"{dia:02d}"), (mes, f"{mes:02d}")
    formas = tuple(f"{ano} {m} {d}" for m in meses for d in dias) \
        + tuple(f"{d} {m} {ano}" for d in dias for m in meses) \
        + tuple(f"{d} de {_MESES[mes - 1]} de {ano}" for d in dias)
    return any(_contem_palavra(fonte_norm, f) for f in formas)


def _limpar_nome(s) -> str:
    # S-209: nome nao-texto da IA (lista/dict/numero) vale vazio;
    # str() virava "['Direito Administrativo']", passava na
    # evidencia pelo repr e poluía materia/topico/bloco/concurso.
    if not isinstance(s, str):
        return ""
    s = re.sub(r"\s+", " ", s).strip(" \t\r\n-–—•·:;")
    return s[:120]


def validar_mapa(bruto: dict, texto: str) -> tuple[dict, list[str]]:
    # S-069: IA fora do schema (lista/conteiner errado) nao vira 500;
    # mapa vazio cai no RuntimeError amigavel de mapear().
    bruto = bruto if isinstance(bruto, dict) else {}
    def _lista(v):
        return v if isinstance(v, list) else []
    fonte = _norm(texto)
    avisos: list[str] = []
    blocos_out: list[dict] = []
    bloco_por_nome: dict[str, dict] = {}  # S-467: bloco repetido funde
    # S-344: materia repetida nao some — a mesma materia em outro
    # bloco (Gerais x Especificos) e outra entrada, e repetida no
    # mesmo bloco funde os topicos novos na primeira. Antes o
    # vistos global descartava a 2a ocorrencia inteira.
    por_bloco_materia: dict[tuple[str, str], dict] = {}
    total_materias = 0
    for bloco in _lista(bruto.get("blocos")):
        if not isinstance(bloco, dict):
            continue
        nome_bloco = _limpar_nome(bloco.get("nome")) or "Edital"
        materias_out = []
        for mat in _lista(bloco.get("materias")):
            if not isinstance(mat, dict):
                continue
            nome = _limpar_nome(mat.get("nome"))
            if not nome:
                continue
            if not _evidencia_ok(nome, mat.get("trecho") or "", fonte):
                avisos.append(f"Matéria descartada por não conferir no edital: {nome}")
                continue
            chave = (_norm(nome_bloco), _norm(nome))
            existente = por_bloco_materia.get(chave)
            # S-377: teto de 40 materias vale entre blocos (o break
            # antigo so saia do bloco atual e cada bloco seguinte
            # somava mais 1). Materia existente segue fundindo
            # topicos (S-344); nova acima do teto nao entra.
            if existente is None and total_materias >= 40:
                continue
            topicos = existente["topicos"] if existente else []
            vistos_topico = {_norm(t) for t in topicos}
            for top in _lista(mat.get("topicos")):
                if isinstance(top, dict):
                    tnome, ttrecho = _limpar_nome(top.get("nome")), top.get("trecho") or ""
                else:
                    tnome, ttrecho = _limpar_nome(top), ""
                if not tnome or _norm(tnome) in vistos_topico:
                    continue
                if not _evidencia_ok(tnome, ttrecho, fonte):
                    avisos.append(f"Tópico descartado por não conferir no edital: {tnome}")
                    continue
                # S-377: conferir o teto ANTES de anexar — materia
                # repetida com 200 topicos ja cheios anexava o 201o.
                if len(topicos) >= 200:
                    break
                vistos_topico.add(_norm(tnome))
                topicos.append(tnome)
            if existente is None:
                entrada = {"nome": nome, "topicos": topicos}
                por_bloco_materia[chave] = entrada
                materias_out.append(entrada)
                total_materias += 1
        if materias_out:
            # S-467: mesmo bloco de novo no chunk (nome igual a
            # menos de caixa/acento) funde na primeira ocorrencia,
            # igual ao _mesclar entre chunks — sem bloco homonimo
            # duplicado na revisao. Materias ja fundidas por
            # por_bloco_materia nao repetem aqui.
            destino = bloco_por_nome.get(_norm(nome_bloco))
            if destino is None:
                destino = {"nome": nome_bloco, "materias": []}
                bloco_por_nome[_norm(nome_bloco)] = destino
                blocos_out.append(destino)
            destino["materias"].extend(materias_out)
    conc = bruto.get("concurso") if isinstance(bruto.get("concurso"), dict) else {}
    # Nome/cargo/banca também só valem se estiverem escritos no edital.
    def _campo(v, limite):
        v = _limpar_nome(v)[:limite]
        return v if v and _contem_palavra(fonte, _norm(v)) else ""
    _data = conc.get("dataProva")
    data = _data.strip() if isinstance(_data, str) else ""
    # S-280: dataProva era o unico campo sem conferencia — data
    # inexistente (2027-02-30) e data inventada fora do edital
    # passavam so pelo formato. Agora precisa ser data real E estar
    # escrita no edital (ISO, DD/MM/AAAA ou por extenso).
    if not _data_evidenciada(data, fonte):
        data = ""
    mapa = {
        "concurso": {"nome": _campo(conc.get("nome"), 80),
                     "cargo": _campo(conc.get("cargo"), 80),
                     "banca": _campo(conc.get("banca"), 40),
                     "dataProva": data},
        "blocos": blocos_out,
        "materias": [m["nome"] for b in blocos_out for m in b["materias"]],
    }
    return mapa, avisos


def _chunks(texto: str) -> list[str]:
    texto = texto[:MAX_CHARS]
    if len(texto) <= CHUNK_CHARS:
        return [texto]
    partes, inicio = [], 0
    while inicio < len(texto):
        fim = min(len(texto), inicio + CHUNK_CHARS)
        if fim < len(texto):
            corte = texto.rfind("\n", inicio + CHUNK_CHARS // 2, fim)
            if corte > inicio:
                fim = corte
        partes.append(texto[inicio:fim])
        inicio = fim
    return partes


def _mesclar(mapas: list[dict]) -> dict:
    concurso = {"nome": "", "cargo": "", "banca": "", "dataProva": ""}
    blocos: dict[str, dict] = {}
    total_materias = 0  # S-377: teto de validar_mapa vale na soma dos chunks
    for mapa in mapas:
        for k in concurso:
            concurso[k] = concurso[k] or (mapa.get("concurso") or {}).get(k, "")
        for bloco in mapa.get("blocos") or []:
            destino = blocos.setdefault(_norm(bloco["nome"]),
                                        {"nome": bloco["nome"], "materias": {}})
            for mat in bloco["materias"]:
                chave_mat = _norm(mat["nome"])
                if chave_mat not in destino["materias"] \
                        and total_materias >= 40:
                    continue
                if chave_mat not in destino["materias"]:
                    total_materias += 1
                atual = destino["materias"].setdefault(
                    chave_mat, {"nome": mat["nome"], "topicos": []})
                for topico in mat["topicos"]:
                    if len(atual["topicos"]) >= 200:
                        break
                    if _norm(topico) not in {_norm(t) for t in atual["topicos"]}:
                        atual["topicos"].append(topico)
    blocos_out = [{"nome": b["nome"], "materias": list(b["materias"].values())}
                  for b in blocos.values()]
    return {"concurso": concurso, "blocos": blocos_out,
            "materias": [m["nome"] for b in blocos_out for m in b["materias"]]}


def mapear(texto: str) -> dict:
    texto = (texto or "").strip()
    if len(texto) < 80:
        raise ValueError("Cole ou anexe o edital com o conteúdo programático "
                         "(texto muito curto para mapear).")
    if not ai_extract.available():
        raise RuntimeError("A IA do site está indisponível agora. "
                           "Cadastre as matérias manualmente ou tente de novo em instantes.")
    mapas, avisos = [], []
    # S-122 (M19): corte em MAX_CHARS era silencioso — materia do
    # fim do edital sumia sem a pessoa saber. Avisa total x lido.
    if len(texto) > MAX_CHARS:
        avisos.append(
            f"Edital muito longo: li os primeiros {MAX_CHARS} "
            f"caracteres de {len(texto)}. Confira se falta materia "
            "do fim e cadastre manualmente se faltar.")
    texto = texto[:MAX_CHARS]  # validar so contra o trecho lido
    for parte in _chunks(texto):
        bruto = ai_extract.call_with_system(
            SYSTEM,
            [{"type": "text", "text": "Edital (trecho):\n\n" + parte}],
            max_tokens=12000, timeout=180)
        mapa, av = validar_mapa(bruto, texto)
        mapas.append(mapa)
        avisos.extend(av)
    resultado = _mesclar(mapas)
    if not resultado["materias"]:
        raise RuntimeError("Não consegui conferir matérias neste edital. "
                           "Confira se o conteúdo programático está no arquivo/texto "
                           "ou cadastre as matérias manualmente.")
    resultado["avisos"] = list(dict.fromkeys(avisos))[:20]
    resultado["metodo"] = "ia"
    resultado["salvo"] = False
    return resultado
