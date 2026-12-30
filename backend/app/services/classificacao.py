"""Classificação das questões "A classificar" (autorização de Jon, 2026-12-19).

Só atribui disciplina/assunto a questão sem tópico de verdade
(``curadoria.topico_canonico == A_CLASSIFICAR``) ou sem disciplina
(``curadoria.disciplina_canonica == A_CLASSIFICAR``), o mesmo escopo
que Disciplinas/Objetivos contam como “a classificar”.
Nunca apaga questão/dado, nunca altera gabarito/enunciado/progresso/
grifos/login e nunca sobrescreve tópico real já gravado.

Evidência forte, nesta ordem:
1. Enunciado idêntico (normalizado) num arquivo-fonte do próprio acervo
   (seed auditado, comentários oficiais FCC, banco-spider): usa a
   disciplina/assunto gravados na fonte.
2. Regra de assunto por lei/artigo/palavra-chave inequívoca dentro da
   disciplina já gravada (ou da disciplina que ``curadoria.classificar``
   já reconhecia pelo rótulo/enunciado).
3. Sem evidência forte: continua "A classificar" e entra no relatório
   de incertas. Não inventa assunto. Direito Previdenciário (fora do
   edital DPE-PB) nunca é destino nem é tocado.

Backup: antes de gravar cada lote, a imagem anterior (id, dono,
disciplina, assunto) de cada questão alterada vai para a tabela
``classificacao_backup`` na MESMA transação — reversível linha a linha.
Contagens antes/depois e o relatório agregado ficam em
``classificacao_relatorio`` (sem enunciado nem dado pessoal), uma
linha NOVA por rodada aplicada — histórico nunca sobrescrito.

P0 v17.17j: não roda no boot, não roda sobre contas de alunos
(escopo padrão = base compartilhada ``local-dev``) e regra AMPLA
(palavra genérica da disciplina) vira só SUGESTÃO no relatório,
sem gravar — incerta continua "A classificar", sem inventar assunto.
"""
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from sqlalchemy import String, cast
from sqlalchemy.orm import Session

from ..models import ClassificacaoBackup, ClassificacaoRelatorio, Question
from . import curadoria as C

_DATA = Path(__file__).resolve().parent.parent / "data"

_LEI_DISCIPLINA = {
    "cf88": "Direito Constitucional",
    "lc80-1994": "Legislação da Defensoria",
    "cdc": "Direito do Consumidor",
    "eca": "Direito da Criança e do Adolescente",
    "sinase": "Direito da Criança e do Adolescente",
    "epd": "Direito da Pessoa com Deficiência",
    "idoso": "Direito do Idoso",
    "mdp": "Direito da Mulher",
    "d7053": "Direito da Pessoa em Situação de Rua",
    "d678": "Direitos Humanos",
    "lai": "Direito Administrativo",
    "lgpd": "Direito Administrativo",
    "l13460": "Direito Administrativo",
    "l8429": "Direito Administrativo",
    "l14133": "Direito Administrativo",
}


def _topico_cf(artigo) -> str:
    try:
        a = int(artigo)
    except (TypeError, ValueError):
        return "Constituição Federal"
    faixas = [
        (4, "Princípios fundamentais da CF"), (5, "Direitos e garantias individuais (art. 5º)"),
        (11, "Direitos sociais"), (13, "Nacionalidade"), (16, "Direitos políticos"),
        (17, "Partidos políticos"), (19, "Organização do Estado"),
        (24, "Entes federativos e bens públicos"), (28, "Estados e Distrito Federal"),
        (31, "Municípios"), (36, "Intervenção federal e estadual"),
        (38, "Administração pública na CF"), (41, "Servidores públicos na CF"),
        (43, "Militares na CF"), (69, "Poder Legislativo"), (75, "Fiscalização contábil e financeira"),
        (91, "Poder Executivo"), (126, "Poder Judiciário"),
        (135, "Funções essenciais à Justiça"), (144, "Defesa do Estado e segurança pública"),
        (162, "Sistema tributário nacional"), (169, "Finanças públicas"),
        (192, "Ordem econômica e financeira"), (232, "Ordem social"),
    ]
    for limite, nome in faixas:
        if a <= limite:
            return nome
    return "Disposições constitucionais gerais"


def _topico_fonte_spider(item: dict) -> str:
    bruto = item.get("topico")
    # S-206: topico nao-texto vale vazio; .strip() derrubava a fonte.
    topico = bruto.strip() if isinstance(bruto, str) else ""
    if item.get("lei") == "cf88" and re.match(r"cf art", C.norm(topico)):
        return _topico_cf(item.get("artigo"))
    if re.match(r"lc 80 art", C.norm(topico)):
        return "LC 80/1994 — organização da Defensoria"
    return topico


_INDICE_FONTES: dict | None = None


def _indice_fontes() -> dict:
    """norm(enunciado) -> (disciplina, assunto, fonte). Só arquivos do acervo."""
    global _INDICE_FONTES
    if _INDICE_FONTES is not None:
        return _INDICE_FONTES
    indice: dict[str, tuple[str, str, str]] = {}

    def registrar(enunciado, disciplina, assunto, fonte):
        # S-206: campo nao-texto vale vazio (item pulado abaixo);
        # norm()/canonica() com lista derrubavam a fonte inteira.
        enunciado = enunciado if isinstance(enunciado, str) else ""
        disciplina = disciplina if isinstance(disciplina, str) else ""
        assunto = assunto if isinstance(assunto, str) else ""
        chave = C.norm(enunciado)
        disc = C.disciplina_canonica(disciplina)
        top = C.topico_canonico(disc, assunto)
        if len(chave) < 25 or disc not in C.EDITAL or top == C.A_CLASSIFICAR:
            return
        anterior = indice.get(chave)
        if anterior and anterior[:2] != (disc, top):
            indice[chave] = ("", "", "conflito")  # fontes divergem: não usa
        elif not anterior:
            indice[chave] = (disc, top, fonte)

    # S-206: item nao-dict/topo fora do formato pula so ele; antes o
    # except unico descartava a fonte inteira por um item malformado.
    try:
        seed = json.loads((_DATA / "banco-questoes-deduplicado.json").read_text("utf-8"))
        for item in seed if isinstance(seed, list) else []:
            if isinstance(item, dict):
                registrar(item.get("enunciado"), item.get("disciplina_edital"),
                          item.get("topico"), "seed-auditado")
    except Exception:
        pass
    try:
        oficiais = json.loads((_DATA / "comentarios-oficiais.json").read_text("utf-8"))
        questoes = oficiais.get("questoes", []) if isinstance(oficiais, dict) else []
        for item in questoes if isinstance(questoes, list) else []:
            if isinstance(item, dict):
                registrar(item.get("enunciado"), item.get("disciplina"),
                          item.get("assunto"), "oficial-fcc")
    except Exception:
        pass
    try:
        spider = json.loads((_DATA / "banco-spider.json").read_text("utf-8"))
        for item in spider if isinstance(spider, list) else []:
            if isinstance(item, dict):
                lei = item.get("lei")
                registrar(item.get("enunciado"),
                          _LEI_DISCIPLINA.get(lei, "") if isinstance(lei, str) else "",
                          _topico_fonte_spider(item), "banco-spider")
    except Exception:
        pass
    _INDICE_FONTES = {k: v for k, v in indice.items() if v[2] != "conflito"}
    return _INDICE_FONTES


# S-269: token curto com fronteira de palavra (ata/meta/uniao/vaga/
# idade/lei/menor/rua/genero/voto/visao/missao) e art N sem digito
# depois — substring casava dentro de outra palavra/numero maior.
# Assunto por palavra-chave inequívoca, dentro da disciplina. Texto já
# normalizado (sem acento). Ordem: específico antes de genérico.
_REGRAS_ASSUNTO: dict[str, list[tuple[str, str]]] = {
    "Língua Portuguesa": [
        ("Interpretação de texto", r"interpretacao|compreensao (do|de) texto|depreende|infere|texto (acima|base)|ideia central|sentido d[ao] (palavra|expressao|termo)"),
        ("Crase", r"\bcrase\b|acento grave"),
        ("Concordância verbal e nominal", r"concordancia"),
        ("Regência verbal e nominal", r"regencia"),
        ("Pontuação", r"pontuacao|virgula|ponto e virgula|dois pontos|travessao"),
        ("Ortografia e acentuação", r"ortografia|acentuacao|grafia|hifen"),
        ("Pronomes", r"pronome|colocacao pronominal|proclise|enclise|mesoclise"),
        ("Verbos: tempos, modos e vozes", r"\bverbo|conjugacao|pretérito|pre terito|subjuntivo|imperativo|infinitivo|gerundio|participio|voz (ativa|passiva)"),
        ("Sintaxe: orações e períodos", r"sintaxe|oracao (subordinada|coordenada|adverbial|adjetiva|substantiva)|periodo composto|sujeito|predicado|objeto (direto|indireto)|adjunto|complemento nominal|aposto|vocativo"),
        ("Classes de palavras", r"substantivo|adjetivo|adverbio|preposicao|conjuncao|interjeicao|numeral|artigo definido"),
        ("Semântica: sinônimos, antônimos e polissemia", r"sinonimo|antonimo|polissemia|homonimo|paronimo|sentido figurado|conotacao|denotacao"),
        ("Coesão e coerência", r"coesao|coerencia|elemento coesivo|referencia textual"),
        ("Reescrita e equivalência de frases", r"reescrit|equivalencia|reescrev|mantem o sentido|correcao gramatical|frase correta|redacao"),
        ("Funções da linguagem e gêneros textuais", r"funcao (da linguagem|referencial|emotiva|conativa|fatica|metalinguistica|poetica)|genero textual|tipologia textual"),
        ("Formação de palavras", r"formacao de palavras|derivacao|composicao|prefixo|sufixo|radical"),
        ("Língua Portuguesa: uso e norma culta", r"texto|frase|palavra|lingua|portugues"),
    ],
    "Legislação da Defensoria": [
        ("LC 80/1994 — funções institucionais", r"funcoes institucionais|lc ?80|lei complementar (n )?80"),
        ("LC 58/2003 — Defensoria da Paraíba", r"lc ?58|58 2003|lei complementar (n )?58"),
        ("LC 205/2024 — Defensoria da Paraíba", r"lc ?205|205 2024"),
        ("Princípios institucionais da Defensoria", r"unidade|indivisibilidade|independencia funcional"),
        ("Defensor Público-Geral e órgãos da Defensoria", r"defensor publico geral|conselho superior|corregedoria|ouvidoria"),
        ("Carreira, direitos e deveres do defensor", r"carreira|vitaliciedade|inamovibilidade|promocao|remocao|estagio probatorio"),
        ("Assistência jurídica integral e gratuita", r"assistencia juridica|hipossuficien|necessitado"),
        ("Defensoria Pública: organização e funcionamento", r"defensoria|defensor|assistencia juridica"),
    ],
    "Conhecimentos Jurídicos e Institucionais": [
        ("Acesso à Justiça e assistência jurídica", r"acesso a justica|assistencia juridica|hipossuficien"),
        ("Instituições do sistema de Justiça", r"ministerio publico|poder judiciario|tribunal|magistrat|advocacia"),
        ("Ética no serviço público", r"\betica\b|moralidade|conduta do servidor"),
        ("Defensoria Pública: papel institucional", r"defensoria publica|defensor publico"),
        ("Organização do Estado e poderes", r"poder (legislativo|executivo|judiciario)|separacao de poderes|federalismo|\buniao\b|municipio"),
        ("Direitos e garantias fundamentais", r"direitos fundamentais|garantias fundamentais|art\.? 5(?!\d)|habeas|mandado"),
        ("Normas jurídicas: lei, vigência e interpretação", r"vigencia|revogacao|interpretacao da lei|hermeneutica|lei de introducao|\blin\b|norma juridica|fontes do direito"),
        ("Defensoria Pública: papel institucional", r"defensoria|defensor"),
        ("Noções de Direito e instituições", r"direito|justica|tribunal|processo|\bleis?\b|constituicao|estado|democracia|cidadania|politica publica|assistencia social|saude|educacao"),
    ],
    "Administração Pública Aplicada às Defensorias": [
        ("Planejamento estratégico", r"planejamento estrategico|\bmissao\b|\bvisao\b|swot|balanced scorecard|\bbsc\b|matriz"),
        ("Gestão por resultados e indicadores", r"gestao por resultados|indicador|\bmetas?\b|desempenho institucional"),
        ("Gestão de pessoas", r"gestao de pessoas|recursos humanos|treinamento|capacitacao|avaliacao de desempenho|clima organizacional"),
        ("Liderança e motivação", r"lideranca|motivacao|teoria (de|da) (maslow|herzberg|mcgregor)"),
        ("Estrutura e cultura organizacional", r"estrutura organizacional|cultura organizacional|organograma|departamentalizacao|descentralizacao administrativa"),
        ("Gestão de processos e qualidade", r"gestao de processos|\bpdca\b|qualidade total|melhoria continua|mapeamento de processo"),
        ("Orçamento público", r"orcament|\bppa\b|\bldo\b|\bloa\b|lei de responsabilidade fiscal|\blrf\b"),
        ("Atendimento ao usuário e ouvidoria", r"atendimento ao (usuario|publico|cidadao)|ouvidoria|carta de servicos"),
        ("Transparência e governo eletrônico", r"transparencia|governo eletronico|dados abertos|acesso a informacao"),
        ("Modelos de gestão pública", r"nova gestao publica|administracao (patrimonialista|burocratica|gerencial)|reforma administrativa|governanca"),
        ("Redação oficial e documentos administrativos", r"redacao oficial|oficio|memorando|\batas?\b|relatorio administrativo|correspondencia oficial|manual de redacao"),
        ("Gestão documental, arquivo e protocolo", r"arquivo|protocolo|gestao documental|documento administrativo|tabela de temporalidade"),
        ("Controle interno, externo e auditoria", r"controle (interno|externo)|auditoria|tribunal de contas|fiscalizacao"),
        ("Gestão de materiais, patrimônio e compras", r"gestao de materiais|patrimonio|almoxarifado|compras publicas|licitacao|contrato administrativo"),
        ("Comunicação organizacional", r"comunicacao organizacional|comunicacao interna|fluxo de informacao"),
        ("Gestão pública: conceitos e modelos", r"gestao publica|administracao publica|servico publico|gestao"),
        ("Administração e gestão: conceitos gerais", r"administracao|gestao|organizacao|servico|atendimento|publico"),
    ],
    "Direito do Consumidor": [
        ("CDC — conceitos de consumidor e fornecedor", r"consumidor|fornecedor|produto|servico"),
        ("Direitos básicos do consumidor", r"direitos basicos|informacao adequada|protecao contra publicidade"),
        ("Responsabilidade por vício e defeito", r"vicio|defeito|fato do produto|responsabilidade objetiva"),
        ("Práticas abusivas e publicidade enganosa", r"pratica abusiva|publicidade (enganosa|abusiva)|venda casada"),
        ("Cláusulas abusivas e contratos de consumo", r"clausula abusiva|contrato de adesao|nulidade"),
        ("Cobrança de dívidas e bancos de dados", r"cobranca|banco de dados|cadastro de inadimplentes|negativacao"),
        ("Prazos de reclamação e prescrição no CDC", r"prazo.*(reclamacao|decadencia|prescricao)|decadencia|prescricao"),
        ("Proteção contratual e direito de arrependimento", r"arrependimento|desistencia|fora do estabelecimento"),
    ],
    "Direito Constitucional": [
        ("Direitos e garantias individuais (art. 5º)", r"art\.? 5(?!\d)|direitos (e garantias )?individuais|habeas|mandado de (seguranca|injuncao)|acao popular"),
        ("Princípios fundamentais da CF", r"principios fundamentais|fundamentos da republica|objetivos fundamentais|soberania|cidadania|dignidade da pessoa humana"),
        ("Direitos sociais", r"direitos sociais|art\.? 6(?!\d)|art\.? 7(?!\d)|greve|sindicato"),
        ("Nacionalidade e direitos políticos", r"nacionalidade|naturaliz|direitos politicos|\bvotos?\b|elegibilidade|inelegibilidade"),
        ("Organização do Estado e entes federativos", r"organizacao do estado|\buniao\b|estados|municipios|distrito federal|competencia (privativa|concorrente|comum)|intervencao"),
        ("Administração pública na CF", r"art\.? 37(?!\d)|principios da administracao|concurso publico|servidor publico|acumulacao de cargos"),
        ("Poder Legislativo e processo legislativo", r"poder legislativo|congresso nacional|processo legislativo|emenda constitucional|medida provisoria|lei complementar|lei ordinaria"),
        ("Poder Executivo", r"poder executivo|presidente da republica|ministro de estado"),
        ("Poder Judiciário", r"poder judiciario|supremo tribunal|superior tribunal|magistrat|sumula vinculante"),
        ("Funções essenciais à Justiça", r"funcoes essenciais|ministerio publico|defensoria publica|advocacia publica|art\.? 13[3-5](?!\d)"),
        ("Controle de constitucionalidade", r"controle de constitucionalidade|acao direta|arguicao de descumprimento|inconstitucionalidade"),
        ("Ordem social: saúde, educação e seguridade", r"ordem social|seguridade social|saude|educacao|assistencia social"),
        ("Remédios constitucionais", r"remedios constitucionais|habeas corpus|habeas data|mandado"),
        ("Constituição Federal: disposições gerais", r"constituicao|constitucional|art\.? \d"),
    ],
    "Direito Administrativo": [
        ("Licitações e contratos (Lei 14.133/2021)", r"licitac|14 ?133|pregao|dispensa|inexigibilidade|contrato administrativo|edital"),
        ("Improbidade administrativa (Lei 8.429/1992)", r"improbidade|8 ?429|enriquecimento ilicito"),
        ("Servidores públicos (Lei 8.112/1990)", r"8 ?112|servidor|estagio probatorio|processo administrativo disciplinar|\bpad\b|sindicancia|demissao|exoneracao"),
        ("Atos administrativos", r"ato administrativo|anulacao|revogacao|convalidacao|discricionari|vinculado|motivo|objeto|competencia.*ato"),
        ("Poderes administrativos", r"poder (de policia|disciplinar|hierarquico|regulamentar|vinculado|discricionario)|abuso de poder|desvio de finalidade"),
        ("Princípios da Administração Pública", r"principios da administracao|legalidade|impessoalidade|moralidade|publicidade|eficiencia"),
        ("Responsabilidade civil do Estado", r"responsabilidade (civil )?do estado|dano moral|teoria do risco|regresso"),
        ("Processo administrativo (Lei 9.784/1999)", r"processo administrativo|9 ?784|recurso administrativo|contraditorio|ampla defesa"),
        ("Acesso à informação (LAI)", r"acesso a informacao|\blai\b|12 ?527|sigilo|transparencia"),
        ("LGPD e proteção de dados", r"\blgpd\b|13 ?709|dado pessoal|titular de dados|controlador"),
        ("Serviços públicos e concessões", r"servico publico|concessao|permissao|autorizacao|agencia reguladora"),
        ("Bens públicos", r"bens publicos|desafetacao|uso comum do povo|dominical"),
        ("Organização administrativa", r"administracao (direta|indireta)|autarquia|fundacao publica|empresa publica|sociedade de economia mista|desconcentracao|descentralizacao"),
        ("Intervenção na propriedade e desapropriação", r"desapropriacao|servidao administrativa|requisicao|tombamento|limitacao administrativa"),
        ("Controle da Administração e tribunais de contas", r"controle (interno|externo|judicial)|tribunal de contas|autotutela|sumula 473"),
        ("Lei de introdução e segurança jurídica", r"lei de introducao|\blin\b|seguranca juridica|13 ?655"),
        ("Agentes públicos e cargos", r"agente publico|cargo publico|emprego publico|funcao publica|investidura|nomeacao|posse"),
        ("Administração Pública: conceitos gerais", r"administracao|administrativ|servidor|orgao publico|ato|contrato"),
    ],
    "Direitos Humanos": [
        ("Convenção Americana e Sistema Interamericano", r"convencao americana|pacto de san jose|interamerican|corte interamericana|comissao interamericana"),
        ("Declaração Universal e tratados de direitos humanos", r"declaracao universal|\bdudh\b|tratado.*direitos humanos|pacto internacional"),
        ("Fundamentos e gerações de direitos humanos", r"geracoes de direitos|dimensoes de direitos|fundamentos dos direitos humanos|dignidade da pessoa humana"),
        ("Direitos humanos na Constituição", r"prevalencia dos direitos humanos|art\.? 4(?!\d)|tratados.*equivalentes a emendas|art\.? 5(?!\d).*paragrafo 3"),
        ("ONU e sistema internacional de direitos humanos", r"nacoes unidas|\bonu\b|conselho de direitos humanos|alto comissariado"),
        ("Tortura, refugiados e proteção internacional", r"tortura|refugiado|asilo|apatrida|deslocamento forcado"),
        ("Igualdade, discriminação e grupos vulneráveis", r"discriminacao|racismo|igualdade racial|povos indigenas|quilombola|vulneravel|minoria"),
        ("Direitos humanos: conceito, características e evolução", r"direitos humanos|direitos fundamentais|universalidade|indivisibilidade|interdependencia|historicidade"),
    ],
    "Direito da Criança e do Adolescente": [
        ("ECA — proteção integral e prioridade absoluta", r"protecao integral|prioridade absoluta|melhor interesse"),
        ("ECA — direitos fundamentais", r"direito a vida|direito a saude|educacao|convivencia familiar|adocao|guarda|tutela"),
        ("ECA — medidas socioeducativas e SINASE", r"medida socioeducativa|internacao|semiliberdade|liberdade assistida|sinase|12 ?594|ato infracional"),
        ("ECA — medidas de proteção e Conselho Tutelar", r"medida de protecao|conselho tutelar|acolhimento"),
        ("ECA — trabalho, idade e conceito", r"trabalho infantil|aprendiz|conceito de crianca|adolescente.*12|\bidade\b"),
        ("ECA — direitos da criança e do adolescente", r"crianca|adolescente|\beca\b|\bmenor(?:es)?\b"),
    ],
    "Direito do Idoso": [
        ("Estatuto do Idoso — prioridade e conceito", r"prioridade|pessoa idosa|60 anos|80 anos|10 ?741|estatuto d[ao] (pessoa )?idos"),
        ("Estatuto do Idoso — saúde e assistência", r"saude|medicamento|assistencia social|\bbpc\b|beneficio de prestacao continuada"),
        ("Estatuto do Idoso — transporte e gratuidade", r"transporte|gratuidade|assento|\bvagas?\b"),
        ("Estatuto do Idoso — violência e crimes", r"violencia|crime|maus tratos|abandono|apropriacao"),
        ("Direitos da pessoa idosa", r"idos|velhice|envelhecimento"),
    ],
    "Direito da Pessoa com Deficiência": [
        ("LBI — conceito e avaliação biopsicossocial", r"conceito de deficiencia|avaliacao biopsicossocial|impedimento|13 ?146|\blbi\b|estatuto da pessoa com deficiencia"),
        ("LBI — acessibilidade e inclusão", r"acessibilidade|inclusao|barreira|desenho universal|tecnologia assistiva"),
        ("LBI — educação, saúde e trabalho", r"educacao inclusiva|atendimento educacional|habilitacao|reabilitacao|trabalho|reserva de vagas|cotas"),
        ("LBI — capacidade, curatela e tomada de decisão apoiada", r"curatela|tomada de decisao apoiada|capacidade civil|interdicao"),
        ("Direitos da pessoa com deficiência", r"deficiencia|acessibilidade|inclusao"),
    ],
    "Direito da Mulher": [
        ("Lei Maria da Penha — medidas protetivas", r"medida protetiva|afastamento do lar|proibicao de contato"),
        ("Lei Maria da Penha — âmbito e formas de violência", r"maria da penha|11 ?340|violencia (domestica|fisica|psicologica|sexual|patrimonial|moral)|feminicidio"),
        ("Lei Maria da Penha — procedimento e competência", r"juizado|delegacia|inquerito|renuncia|representacao"),
        ("Direitos da mulher e igualdade de gênero", r"igualdade de genero|direitos da mulher|discriminacao contra a mulher"),
        ("Direitos da mulher", r"mulher|\bgenero\b|violencia"),
    ],
    "Direito da Pessoa em Situação de Rua": [
        ("Decreto 7.053/2009 — conceito e princípios", r"7 ?053|situacao de rua|populacao de rua|politica nacional.*rua"),
        ("Direitos e atendimento à população em situação de rua", r"acolhimento|abordagem social|centro pop|atendimento.*rua"),
        ("População em situação de rua: direitos", r"\bruas?\b|populacao"),
    ],
}
_REGRAS_C = {d: [(nome, re.compile(p)) for nome, p in regras]
             for d, regras in _REGRAS_ASSUNTO.items()}

# Assuntos cuja regra é palavra genérica da própria disciplina
# ("texto", "defensoria", "consumidor", "rua"...): casar com ela NÃO
# é evidência forte do assunto. Vira sugestão no relatório, sem
# gravar (foi essa regra ampla que inflou a queda 1.606 -> 13).
_ASSUNTOS_AMPLOS = {
    "Língua Portuguesa: uso e norma culta",
    "Defensoria Pública: organização e funcionamento",
    "Defensoria Pública: papel institucional",
    "Noções de Direito e instituições",
    "Gestão pública: conceitos e modelos",
    "Administração e gestão: conceitos gerais",
    "CDC — conceitos de consumidor e fornecedor",
    "Constituição Federal: disposições gerais",
    "Administração Pública: conceitos gerais",
    "Direitos humanos: conceito, características e evolução",
    "ECA — direitos da criança e do adolescente",
    "Direitos da pessoa idosa",
    "Direitos da pessoa com deficiência",
    "Direitos da mulher",
    "População em situação de rua: direitos",
}


def classificar_questao(subject, topic, statement, explanation=""):
    """(disciplina, assunto, evidencia) ou None se incerta. Não grava nada."""
    # S-329: disciplina EFETIVA (prefixo explicito do enunciado)
    # manda, como nas outras telas (S-008/S-309): Previdenciario
    # pelo prefixo gravado como Constitucional era tocado e
    # reescrito. Fora do edital pela efetiva: nao toca.
    efetiva, _topico_ef = C.corrigir_disciplina(subject, topic, statement)
    disc_atual = C.disciplina_canonica(efetiva)
    if C.fora_do_edital_dpe(efetiva):
        return None  # fora do edital: não toca, não usa como destino
    fonte = _indice_fontes().get(C.norm(statement))
    if fonte:
        disc, top, origem = fonte
        # Fonte só manda se não contradiz disciplina real já gravada.
        if disc_atual in C.EDITAL and disc != disc_atual:
            pass
        else:
            return disc, top, f"fonte:{origem}"
    disc = disc_atual if disc_atual in C.EDITAL else C.classificar(subject, topic, statement)
    if disc not in C.EDITAL:
        return None
    # Enunciado manda: comentário só desempata quando o enunciado não diz
    # o assunto (comentário cita lei/artigo vizinho e já gerou troca).
    # S-105: regra ampla (palavra generica da disciplina) nao pode
    # retornar antes das especificas — no CDC ela era a 1a e
    # publicidade/vicio/etc nunca eram alcancados. Ampla vira
    # sugestao de reserva, so devolvida se nada especifico casar
    # (nem no enunciado, nem com o comentario).
    sugestao = None
    for texto in (C.norm(statement), C.norm(f"{statement or ''} {explanation or ''}")):
        for nome, pad in _REGRAS_C.get(disc, []):
            if pad.search(texto):
                if nome in _ASSUNTOS_AMPLOS:
                    sugestao = sugestao or (disc, nome, "sugestao:regra-ampla")
                    continue
                return disc, nome, "regra:assunto"
    return sugestao


def _contagens(db: Session, owners: list[str]) -> dict:
    """Contagens num escopo EXPLÍCITO (donos informados), para a tela e
    o relatório falarem do mesmo universo: fora needs_review,
    arquivadas e Direito Previdenciário (fora do edital, intocado).
    As excluídas vão contadas à parte — foi misturar escopos (tela
    logada x todas as contas, arquivadas dentro/fora) que gerou a
    divergência 110 a classificar na tela x 13 incertas no relatório."""
    todas = db.query(Question).filter(Question.owner_id.in_(owners)).all()
    # S-727: needs_review/arquivada legadas em texto ("false")
    # liam True no ORM e a boa sumia do total contando como
    # arquivada; leitura pelo CAST p/ texto (padrao S-716), so
    # afirmativo explicito exclui.
    _flags = {qid: (curadoria, arquivada)
              for qid, curadoria, arquivada in (
                  db.query(Question.id,
                           cast(Question.needs_review, String),
                           cast(Question.arquivada, String))
                  .filter(Question.id.in_(
                      [q.id for q in todas] or [0])).all())}

    def _afirmativa(bruto) -> bool:
        return isinstance(bruto, str) \
            and bruto.strip().lower() in ("true", "1", "sim")

    def _em_curadoria(q) -> bool:
        return _afirmativa(_flags.get(q.id, (None, None))[0])

    def _arquivada(q) -> bool:
        return _afirmativa(_flags.get(q.id, (None, None))[1])
    # S-402: disciplina EFETIVA (prefixo do enunciado), igual a
    # classificar_questao (S-329) e as outras telas — pelo subject
    # cru, Previdenciario pelo prefixo contava no total e virava
    # incerta eterna (nunca classificada, nunca excluida).
    efetiva = {q.id: C.corrigir_disciplina(q.subject, q.topic,
                                            q.statement)
               for q in todas}
    qs = [q for q in todas
          if not _em_curadoria(q) and not _arquivada(q)
          and not C.fora_do_edital_dpe(efetiva[q.id][0])]
    a_class = [q for q in qs
               if C.topico_canonico(efetiva[q.id][0], efetiva[q.id][1])
               == C.A_CLASSIFICAR
               or C.disciplina_canonica(efetiva[q.id][0])
               == C.A_CLASSIFICAR]
    return {
        "escopo": ("base compartilhada" if owners == ["local-dev"]
                   else f"{len(owners)} dono(s)"),
        "total": len(qs),
        "total_no_escopo": len(todas),
        "excluidas_arquivadas": sum(1 for q in todas if _arquivada(q)),
        "excluidas_needs_review": sum(1 for q in todas
                                      if _em_curadoria(q) and not _arquivada(q)),
        "excluidas_fora_do_edital": sum(
            1 for q in todas if not _em_curadoria(q) and not _arquivada(q)
            and C.fora_do_edital_dpe(efetiva[q.id][0])),
        "a_classificar": len(a_class),
        "por_disciplina": dict(Counter(
            C.disciplina_canonica(efetiva[q.id][0]) for q in qs)),
        "a_classificar_por_disciplina": dict(Counter(
            C.disciplina_canonica(efetiva[q.id][0]) for q in a_class)),
        "_a_classificar_ids": [q.id for q in a_class],
    }


def executar(db: Session, aplicar: bool = True, lote: int = 200,
             owners: list[str] | None = None) -> dict:
    """Classifica em lotes com snapshot prévio. aplicar=False só simula.

    Escopo padrão: só a base compartilhada (``local-dev``) — nunca
    contas de alunos. Regra ampla = sugestão, sem gravar."""
    owners = owners or ["local-dev"]
    antes = _contagens(db, owners)
    alvos = (db.query(Question)
             .filter(Question.id.in_(antes.pop("_a_classificar_ids") or [0]))
             .order_by(Question.id).all())
    classificadas = Counter()
    sugestoes = Counter()
    por_evidencia = Counter()
    incertas: list[int] = []
    amostra: list[dict] = []
    pendentes = 0
    for q in alvos:
        resultado = classificar_questao(q.subject, q.topic, q.statement, q.explanation)
        if not resultado:
            incertas.append(q.id)
            continue
        disc, top, evidencia = resultado
        if evidencia.startswith("sugestao:"):
            # regra ampla: sugere, não grava; segue incerta/a classificar
            sugestoes[disc] += 1
            por_evidencia[evidencia] += 1
            incertas.append(q.id)
            continue
        classificadas[disc] += 1
        por_evidencia[evidencia] += 1
        if len(amostra) < 15:
            amostra.append({"id": q.id, "disciplina": disc, "assunto": top,
                            "evidencia": evidencia,
                            "enunciado": (q.statement or "")[:140]})
        if aplicar:
            db.add(ClassificacaoBackup(
                question_id=q.id, owner_id=q.owner_id,
                subject_antes=q.subject or "", topic_antes=q.topic or "",
                subject_depois=disc, topic_depois=top, evidencia=evidencia,
                criado_em=datetime.utcnow()))
            q.subject, q.topic = disc, top
            pendentes += 1
            if pendentes >= lote:
                db.commit()
                pendentes = 0
    if aplicar and pendentes:
        db.commit()
    depois = _contagens(db, owners)
    depois.pop("_a_classificar_ids", None)
    relatorio = {
        "aplicado": aplicar,
        "antes": antes,
        "depois": depois,
        "classificadas": sum(classificadas.values()),
        "classificadas_por_disciplina": dict(classificadas),
        "sugestoes_regra_ampla": sum(sugestoes.values()),
        "sugestoes_por_disciplina": dict(sugestoes),
        "por_evidencia": dict(por_evidencia),
        "incertas": len(incertas),
        "incertas_ids": incertas[:100],
        "amostra": amostra,
        "total_igual": antes["total"] == depois["total"],
        "executado_em": datetime.utcnow().isoformat() + "Z",
    }
    if aplicar:
        # Uma linha NOVA por rodada: histórico preservado, nunca
        # sobrescreve a rodada anterior. Amostra com enunciado e IDs
        # de incertas não vão para o relatório guardado.
        guardado = {k: v for k, v in relatorio.items()
                    if k not in ("amostra", "incertas_ids")}
        db.add(ClassificacaoRelatorio(
            dados=json.dumps(guardado, ensure_ascii=False),
            criado_em=datetime.utcnow()))
        db.commit()
    return relatorio


def relatorio_guardado(db: Session) -> dict | None:
    """Rodada aplicada mais recente (histórico fica nas linhas antigas)."""
    linha = (db.query(ClassificacaoRelatorio)
             .order_by(ClassificacaoRelatorio.id.desc()).first())
    if not linha or not linha.dados:
        return None
    try:
        return json.loads(linha.dados)
    except Exception:
        return None
