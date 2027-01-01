"""Converte o texto extraído (de qualquer arquivo) em questões padronizadas.

Saída de cada questão: número, disciplina, tópico, enunciado, alternativas A–E,
gabarito, comentário e base legal. Questões de Certo/Errado viram
A) Certo / B) Errado. Tudo que não é questão (capa, cabeçalho, rodapé, instruções)
é descartado.

Reconhece, entre outros:
  * "QUESTÃO 001 | Disciplina - Tópico", "Questão 5 (FCC - 2023)", "Q12.", "12)", "12 -"
  * numeração que não começa em 1, questões anuladas (pulos) e várias seções que recomeçam em 1
  * alternativas "A)", "(A)", "a)", "A -", inclusive várias na mesma linha
  * gabarito: "Gabarito: B", "Resposta: letra C", matriz "Q001: B", tabela "1-B 2-C",
    tabela em colunas (linha de números + linha de letras), seção de comentários
"""
import re
from collections import Counter

from .normalize import normalize_text
from .curadoria import is_label_lixo, disciplina_do_rotulo, eh_certo_errado

LETTERS = "ABCDE"
Q_KW = re.compile(r"^\s*QUEST[ÃA]O\s+(\d{1,4})(?!\d)\s*(?:[º°]|(?-i:o)(?![A-Za-zÀ-ú]))?\s*([\.\)\-–—:\|]?)\s*(.*)$", re.IGNORECASE)
# S-370: 1000+ tambem sem a palavra QUESTAO ("1000.", "1.000."):
# com teto de 3 digitos a questao sumia/vazava na anterior.
# S-483: ordinal solto ("1o)", "2o." -- o NFKC vira "º" em "o")
# idem; sem ele as questoes fundiam numa so.
# S-516: fecha-colchete solto ("1] ...") idem, como a alternativa
# "A]" (S-456); sem ele as questoes fundiam numa so.
# S-528: fecha-chave solto ("1} ...") idem, como a alternativa
# "A}" (S-468); sem ele as questoes fundiam numa so.
Q_PLAIN = re.compile(r"^\s*(\d{1,3}(?:\.\d{3})+|\d{1,4})(?:[º°]|(?-i:o))?\s*([\.\)\]\}\-–—:\|])\s*(.*)$")
# S-555: ordinal sem separador ("1o Assinale...", NFKC de "1o")
# idem ao numero pelado com espaco; sem ele as questoes fundiam.
Q_SPACE = re.compile(r"^\s*(\d{1,3}(?:\.\d{3})+|\d{1,4})(?:[º°ª]|(?-i:[oa]))?()\s+([A-ZÀ-Ú].{15,})$")
# S-380: fallback "[1]" / numeral romano ("I.", "II)") — so entra
# quando o leitor normal nao acha questao nenhuma (parse_questions),
# para item romano dentro do enunciado nao virar questao. Romano
# restrito a I/V/X/L (1-99): "C."/"D." seguem sendo alternativa.
_ROMANO = r"(?=[IVXL])(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})"
Q_BRACKET = re.compile(r"^\s*\[(\d{1,4}|" + _ROMANO + r")\]()\s*(.*)$")
# S-507: "(1)" idem ao "[1]" do S-380, so no mesmo fallback:
# item "(1)/(2)" no enunciado de questao numerada nao vira questao.
Q_PAREN = re.compile(r"^\s*\((\d{1,4}|" + _ROMANO + r")\)()\s*(.*)$")
Q_ROMAN = re.compile(r"^\s*(" + _ROMANO + r")\s*([\.\)\-–—])\s+(.*)$")
OPT_START = re.compile(r"^\s*\(?([A-Ea-e])\s*[\)\.\-–—]\s*(.*)$")
# S-371: VERDADEIRO/FALSO e o mesmo item binario de CERTO/ERRADO
ANS_TOKEN = r"(CERTO|ERRADO|CORRETO|INCORRETO|ERRADA|CERTA|VERDADEIRO|FALSO|[A-E])"
# Gabarito inline exige separador, "letra/alternativa" explícito ou letra
# MAIÚSCULA: "resposta a situações críticas" (continuação da alternativa B
# da TRT18 Q45) não pode virar gabarito A e engolir as alternativas C-E.
# S-327: apos o separador, sem "letra/alternativa" explicito, letra
# minuscula solta so vale sozinha ou com pontuacao — "Gabarito: a lei
# preve..." casava o artigo "a" como gabarito A inventado. Maiuscula
# e CERTO/ERRADO por extenso seguem valendo com texto depois.
# S-371: VERDADEIRO/FALSO por extenso valem como CERTO/ERRADO.
# S-373: minuscula entre aspas ("Gabarito: 'b'") — a aspa de
# fechamento tambem encerra a letra solta (S-338 so cobria a
# maiuscula); sem isso a linha vazava na ultima alternativa.
ANS_ESTRITO = (r"((?-i:CERTO|ERRADO|CORRETO|INCORRETO|ERRADA|CERTA|VERDADEIRO|FALSO|[A-E])"
               r"|(?i:certo|errado|correto|incorreto|errada|certa|verdadeiro|falso)"
               r"|(?-i:[a-e])(?=\s*(?:[.):\-–—\"'\]]|$)))")
ANSWER_INLINE = re.compile(
    # S-361: qualificador do gabarito ("definitivo", "comentado"...) e
    # "resposta/alternativa certa" sao cabeca, nao valor: sem isso a
    # linha vazava na ultima alternativa e "Resposta certa: B"
    # casava CERTA como gabarito CERTO inventado.
    # S-459: artigo na frente ("A resposta correta e a letra B",
    # "O gabarito e...") e a mesma cabeca; sem ele vazava na E.
    # S-481: abreviatura da cabeca ("Gab.: C", "Resp.: D") idem;
    # vazava grudada na alternativa E e a letra era perdida.
    # S-494: linha inteira entre parenteses/colchetes
    # ("(Gabarito: C)") idem; o fechamento ja era consumido.
    # S-600: "Gabarito da banca/oficial da banca/extraoficial: B"
    # idem; vazava grudado na E e a letra era perdida.
    # S-673: "da banca examinadora" idem; vazava grudado na E.
    # S-565: "Gabarito/Resposta da questao/da prova/das questoes: B"
    # idem (qualificador ja valia no titulo de tabela e no nome do
    # arquivo); vazava grudado na E e a letra era perdida.
    # S-612: "atualizado/completo" idem (qualificador ja valia no
    # nome do arquivo, S-603); vazava grudado na E.
    # S-637: "revisado/retificado/corrigido" idem (ja valia no
    # nome do arquivo, S-627); vazava grudado na E.
    # S-649: "apos/pos/depois dos recursos" idem (gabarito
    # republicado apos o julgamento dos recursos); vazava na E.
    # S-661: "apos o julgamento dos recursos"/"apos os recursos"
    # idem; vazava grudado na E e a letra era perdida.
    # S-686: "provisorio/provisoria" idem (sinonimo do preliminar
    # ja aceito); vazava grudado na E e a letra era perdida.
    # S-698: "da organizadora"/"da banca organizadora"/"da
    # comissao organizadora/examinadora" idem (a banca que
    # organiza o certame); vazava grudado na E.
    # S-710: "divulgado (pela banca)"/"resposta divulgada"
    # idem (gabarito publicado pela banca); vazava na E.
    # S-722: "publicado (pela banca)"/"resposta publicada"
    # idem (sinonimo do divulgado); vazava na E.
    # S-738: "homologado/homologada" idem; vazava na E.
    # S-739: "nao oficial"/"nao-oficial" idem (sinonimo do
    # extraoficial ja aceito); vazava na E.
    # S-740: "divulgado/publicado pela organizadora/comissao"
    # idem ao "pela banca"; vazava na E.
    # S-752: "apos (a) analise dos recursos"/"depois da analise
    # dos recursos" idem ao "apos o julgamento dos recursos"
    # ja aceito; vazava na E.
    # S-753: "republicado/republicada" idem ao retificado/
    # corrigido ja aceito; vazava na E.
    # S-762: "alterado/alterada" idem (gabarito mudado apos
    # recursos); vazava na E.
    # S-791: "quadro de respostas"/"chave de correcao" idem
    # (titulo de tabela ja aceito); vazavam grudados na E.
    # S-836: "chave de respostas"/"folha de respostas/gabarito"
    # S-848: "espelho de respostas/gabarito" idem; vazava na E.
    # S-860: "gabarito sugerido"/"resposta sugerida" (cursinho,
    # antes do oficial) idem; vazava grudado na E.
    # idem (titulos de tabela ja aceitos); vazavam grudados na E.
    # S-764: cabeca no plural ("respostas oficiais"/"gabaritos
    # oficiais") idem ao singular; vazava na E.
    r"(?:[\(\[]?\s*(?:(?<![A-Za-zÀ-ú])(?:a|o)\s+)?(?:gabaritos?(?:\s+(?:extraoficial|n[ãa]o[-\s]oficial|oficia(?:l|is)|homologado|sugerido|definitivo|preliminar|provis[óo]rio|final|comentado|comentada|atualizado|completo|revisado|retificado|corrigido|republicado|alterado|divulgado(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|publicado(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|da\s+quest[ãa]o|da\s+prova|das\s+quest[õo]es|da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+organizadora|da\s+comiss[ãa]o\s+(?:organizadora|examinadora)|(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?))*"
    # S-517: "Resposta final: B" idem ("final" e o qualificador
    # que "Gabarito final" ja tinha); vazava grudado na E.
    # S-529: "Resposta oficial/definitiva/preliminar: B" idem
    # (mesmos qualificadores do gabarito, no feminino).
    r"|respostas?(?:\s+(?:correta|certa|final|extraoficial|n[ãa]o[-\s]oficial|oficia(?:l|is)|homologada|sugerida|definitiva|preliminar|provis[óo]ria|comentada|atualizada|completa|revisada|retificada|corrigida|republicada|alterada|divulgada(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|publicada(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|da\s+quest[ãa]o|da\s+prova|das\s+quest[õo]es|da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+organizadora|da\s+comiss[ãa]o\s+(?:organizadora|examinadora)|(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?))*|alternativa\s+(?:correta|certa)|quadro\s+de\s+respostas|chave\s+de\s+(?:respostas|corre[cç][aã]o)|folha\s+de\s+(?:respostas|gabaritos?)|espelho\s+de\s+(?:respostas|gabaritos?)"
    # S-506: "Item correto: C"/"Correta: C"/"Opcao correta: C"
    # (material comentado) idem; vazavam grudados na alternativa E.
    r"|(?:item|op[cç][aã]o)\s+(?:correto|correta)|correta|correto"
    r"|gab\.?|resp\.?)"
    # S-458: "|" tambem e separador da cabeca ("Gabarito | B"),
    # como ja valia na tabela "1 | B"; vazava grudado na E.
    # S-470: "/" idem ("Gabarito / B", como a tabela "1/B" do
    # S-381); duplo "Gabarito / B/C" segue sem gabarito (S-417).
    # S-495: aspas antes da letra apos a palavra ("alternativa
    # \"C\"", "letra 'c'") idem; so o "(" era aceito ali.
    # S-613: valor prefixado por "item"/"o item" ("Gabarito: item
    # B") idem a letra/alternativa/opcao; vazava grudado na E.
    # S-824: valor numerico ("Gabarito: 2", "alternativa 2",
    # "item 2" = posicao, como CSV S-801/IA S-815) idem; sem ele
    # importava sem gabarito e vazava na E. So 1..5 encerrando o
    # valor (fim/pontuacao): duplo ("2 ou 3") e numero com prosa
    # ("2 questoes anuladas") nao casam, sem inventar gabarito.
    r"(?:\s*[:\-–—=→|/]\s*(?:[ée]\s+)?(?:a\s+)?(?:(?:(?:letra|alternativa|item|o\s+item|op[cç][aã]o)\s*[:\-–—]?\s*)?([1-5])(?=\s*(?:[.):\-–—\]]|$))|(?:letra\s*|alternativa\s*|item\s*|o\s+item\s*|op[cç][aã]o\s*)[\"'\(\[]?"
    + ANS_TOKEN + r"[\"'\)\]]?|[\"'\(\[]?" + ANS_ESTRITO + r"[\"'\)\]]?)"
    r"|\s+(?:[ée]\s+)?(?:a\s+)?(?:letra\s*|alternativa\s*|item\s+|o\s+item\s+|op[cç][aã]o\s+)[\"'\(]?"
    + ANS_TOKEN + r"[\"'\)]?"
    # S-361: CERTA solta apos a cabeca e qualificador, nao valor
    # ("Resposta certa" sozinha nao inventa CERTO); com "e" ou
    # separador ("Resposta: certa") segue valendo CERTO.
    r"|\s+(?:[ée]\s+)?(?:a\s+)?\(?((?-i:CERTO|ERRADO|CORRETO|INCORRETO|ERRADA|VERDADEIRO|FALSO|[A-E]))\)?"
    r"|\s+(?:[ée]\s+(CERTO|ERRADO|CORRETO|INCORRETO|ERRADA|CERTA|VERDADEIRO|FALSO)"
    r"|(CERTO|ERRADO|CORRETO|INCORRETO|ERRADA|VERDADEIRO|FALSO))(?=\s*(?:[.:)]|$)))"
    # S-492: cabeca curta "Letra: C"/"Alternativa: C" e "Letra C"
    # sozinha (material comentado) idem; sem separador, letra
    # seguida de prosa ("Letra C do artigo...") nao e gabarito.
    r"|(?:letra|alternativa)\s*[:\-–—]\s*[\"'\(\[]?" + ANS_ESTRITO
    + r"[\"'\)\]]?|letra\s+((?-i:[A-E]))(?=\s*(?:[.):\-–—]|$)))"
    r"(?![A-Za-zÀ-ú])",
    re.IGNORECASE,
)
# S-374: "questão anulada" / "sem resposta" tambem sao anulada, e
# "*" sozinho nunca casava (o \b final nao casa apos asterisco) —
# a linha vazava grudada na ultima alternativa.
# S-441: "Questao anulada." sozinha na linha e "Gabarito: —"
# (traco = anulada na tabela) tambem sao anulada; vazavam na E.
# S-540: "Resposta correta/certa: anulada" e "Alternativa
# correta: anulada" idem (a mesma cabeca com letra ja valia,
# S-361/S-506); vazavam grudadas na alternativa E.
ANSWER_NULL = re.compile(r"^\s*(?:quest[ãa]o\s+(?:anulada|nula|cancelada)\s*\.?\s*$|(?:gabaritos?(?:\s+(?:extraoficial|n[ãa]o[-\s]oficial|oficia(?:l|is)|homologado|sugerido|definitivo|preliminar|provis[óo]rio|final|comentado|comentada|atualizado|completo|revisado|retificado|corrigido|republicado|alterado|divulgado(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|publicado(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|da\s+quest[ãa]o|da\s+prova|das\s+quest[õo]es|da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+organizadora|da\s+comiss[ãa]o\s+(?:organizadora|examinadora)|(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?))*|respostas?(?:\s+(?:correta|certa|final|extraoficial|n[ãa]o[-\s]oficial|oficia(?:l|is)|homologada|sugerida|definitiva|preliminar|provis[óo]ria|comentada|atualizada|completa|revisada|retificada|corrigida|republicada|alterada|divulgada(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|publicada(?:\s+pela\s+(?:banca(?:\s+(?:examinadora|organizadora))?|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|da\s+quest[ãa]o|da\s+prova|das\s+quest[õo]es|da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+organizadora|da\s+comiss[ãa]o\s+(?:organizadora|examinadora)|(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?))*|alternativa\s+(?:correta|certa)|quadro\s+de\s+respostas|chave\s+de\s+(?:respostas|corre[cç][aã]o)|folha\s+de\s+(?:respostas|gabaritos?)|espelho\s+de\s+(?:respostas|gabaritos?)|gab\.?|resp\.?)\s*[:\-–—]?\s*(?:(?:quest[ãa]o\s+)?(?:anulada|nula|cancelada)\b|sem\s+(?:gabarito|resposta)\b|X\b|\*|[-–—]\s*\.?\s*$))", re.IGNORECASE)  # S-481: "Gab.: anulada"; S-529: "Resposta definitiva: anulada"; S-565: "Gabarito da questao: anulada"; S-612: "Gabarito atualizado: anulada"
HEADER_ANSWER = re.compile(r"GABARITOS?(?:\s+(?:EXTRAOFICIAL|N[ÃA]O[-\s]OFICIAL|OFICIA(?:L|IS)|HOMOLOGADO|DEFINITIVO|PRELIMINAR|PROVIS[ÓO]RIO|FINAL|COMENTADO|COMENTADA|ATUALIZADO|COMPLETO|REVISADO|RETIFICADO|CORRIGIDO|REPUBLICADO|ALTERADO|DIVULGADO(?:\s+PELA\s+(?:BANCA(?:\s+(?:EXAMINADORA|ORGANIZADORA))?|ORGANIZADORA|COMISS[ÃA]O\s+(?:EXAMINADORA|ORGANIZADORA)))?|PUBLICADO(?:\s+PELA\s+(?:BANCA(?:\s+(?:EXAMINADORA|ORGANIZADORA))?|ORGANIZADORA|COMISS[ÃA]O\s+(?:EXAMINADORA|ORGANIZADORA)))?|DA\s+BANCA(?:\s+(?:EXAMINADORA|ORGANIZADORA))?|DA\s+ORGANIZADORA|DA\s+COMISS[ÃA]O\s+(?:ORGANIZADORA|EXAMINADORA)|(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?))*\s*[:\-–—=→|/]\s*[\"'\(\[]?" + ANS_ESTRITO + r"[\"'\)\]]?(?![A-Za-zÀ-ú])", re.IGNORECASE)  # S-338: letra entre aspas; S-361: qualificador; S-419: colchete; S-458: pipe; S-470: barra; S-612: atualizado/completo
MATRIX = re.compile(r"\bQ\s*(\d{1,4})\s*[:\-–—=→]\s*[\(\[]?([A-E])[\)\]]?\b")  # S-419; S-447: "=" / seta
# S-625: gabarito entre parenteses/colchetes logo apos o numero
# ("Questao 1 (Gabarito: B) Assinale...") e cabeca da questao,
# nao enunciado; sem reconhecer, a letra era perdida e o trecho
# vazava grudado no enunciado. So no inicio do resto da cabeca:
# mencao no meio do enunciado e duplo ("(Gabarito: B ou C)", sem
# fechamento logo apos a letra) nao casam.
_HEADER_GAB_START = re.compile(
    # S-813: "(Resposta correta: B)"/"(Alternativa correta: A)"
    # idem ao "(Gabarito: B)"; vazavam no enunciado e a letra
    # era perdida. Duplo segue sem casar (fecha apos a letra).
    r"^\s*[\(\[]\s*(?:gabaritos?|respostas?|"
    r"alternativa\s+(?:correta|certa))"
    r"(?:\s+(?:correta|certa|extraoficial|n[ãa]o[-\s]oficial|oficia(?:l|is)|homologad[oa]|"
    r"definitiv[oa]|preliminar|provis[óo]ri[oa]|final|comentad[oa]|"
    r"atualizad[oa]|complet[oa]|revisad[oa]|retificad[oa]|corrigid[oa]|republicad[oa]|alterad[oa]|"
    r"(?:divulgad[oa]|publicad[oa])(?:\s+pela\s+(?:banca"
    r"(?:\s+(?:examinadora|organizadora))?|organizadora|"
    r"comiss[ãa]o\s+(?:examinadora|organizadora)))?|"
    r"da\s+quest[ãa]o|da\s+prova|das\s+quest[õo]es|"
    r"da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+organizadora|"
    r"da\s+comiss[ãa]o\s+(?:organizadora|examinadora)|"
    # S-752: qualificador de recursos tambem na cabeca
    # ("(Gabarito apos analise dos recursos: B)"); faltava a
    # familia inteira e a letra era perdida no enunciado.
    r"(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?"
    r"(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?))*"
    r"\s*[:\-–—]\s*"
    r"(CERTO|ERRADO|[A-E])\s*[\)\]]\s*[-–—:]?\s*", re.IGNORECASE)
# S-446: qualificador de autoria/formato ("Comentario da banca:",
# "Resolucao comentada:") tambem e cabeca de comentario; sem ele
# a linha vazava grudada na alternativa E.
# S-543: "Comentario/Justificativa/Explicacao da resposta:" idem.
# S-602: "Analise (da questao/das alternativas):" idem;
# vazava grudado na E e o comentario se perdia.
# S-588: qualificador "detalhada/explicativo/legal" ("Explicacao
# detalhada:", "Fundamentacao legal:") idem; vazava grudado na E.
# S-614: "Correcao (comentada/oficial/da questao):" idem as
# demais cabecas de comentario; vazava grudado na E.
# S-639: "da alternativa (correta)"/"do gabarito oficial" idem;
# vazava grudado na E e o comentario se perdia.
# S-776: "Solucao (comentada/da questao):" (sinonimo da
# "Resolucao" ja aceita) e autoria "da banca examinadora/
# organizadora"/"da organizadora"/"da comissao examinadora"/
# "oficial da banca" idem; vazavam grudados na E.
EXPL_START = re.compile(r"^\s*(?:coment[aá]rios?|justificativa|explica[cç][aã]o|fundamenta[cç][aã]o|resolu[cç][aã]o|solu[cç][aã]o|an[aá]lise|corre[cç][aã]o)\s*(?:do\s+gabarito(?:\s+oficial)?|da\s+quest[aã]o|das\s+alternativas|da\s+alternativa(?:\s+correta)?|da\s+resposta|oficial\s+da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+organizadora|da\s+comiss[ãa]o\s+(?:organizadora|examinadora)|do\s+professor|da\s+professora|oficial|comentad[oa]|detalhad[oa]|explicativ[oa]|legal)?\s*[:\-–—]\s*(.*)$", re.IGNORECASE)
# S-341: "GABARITO - TIPO 1" / "Gabarito da prova tipo 2" e titulo
# de gabarito (grupo 1 = numero do tipo). Sem reconhecer, a tabela
# vazava na ultima alternativa e o fallback solto aplicava o
# Tipo 1 em silencio mesmo com o Tipo 2 no mesmo arquivo.
GAB_HEADING = re.compile(
    r"^\s*(?:chave\s+de\s+corre[cç][aã]o|(?:folha\s+de\s+|quadro\s+de\s+|chave\s+de\s+)?(?:gabaritos?|respostas))"
    r"(?:\s+(?:oficia(?:l|is)|n[ãa]o[-\s]oficia(?:l|is)|homologad[oa]s?|republicad[oa]s?|alterad[oa]s?|definitivo|preliminar|provis[óo]ri[oa]s?|divulgad[oa]s?(?:\s+pela\s+(?:banca|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|publicad[oa]s?(?:\s+pela\s+(?:banca|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|da\s+prova|das\s+quest[õo]es|final|(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?))*"
    r"(?:\s*[-–—:]?\s*tipo\s*(\d{1,3})(?:\s*[-–—:]\s*.+)?)?\s*:?\s*$",
    re.IGNORECASE,
)
# Subtitulo solto dentro da regiao do gabarito: "TIPO 1" / "Prova tipo 2"
TIPO_HEADING = re.compile(
    r"^\s*(?:prova\s+)?tipo\s*[:\-–—]?\s*(\d{1,3})\s*:?\s*$", re.IGNORECASE)
PART = "\x00PART"
LAW_RE = re.compile(
    r"\bArt(?:igo)?s?\.?\s*\d+[A-Za-zºo°\-]*(?:\s*,?\s*(?:§\s*\d+[ºo°]?|caput|inciso\s+[IVXLC]+|par[áa]grafo\s+[úu]nico))*"
    r"(?:\s*(?:da|do|de)\s+(?:CF/88|CF|CDC|ADCT|CPC|CPP|CP|CLT|ECA|LINDB|LC\s*[\d/\.]+|Lei\s*(?:n[ºo°.]?\s*)?[\d\./]+|Constitui[cç][aã]o\s+Federal(?:\s+de\s+1988)?))?",
    re.IGNORECASE,
)
NOISE = re.compile(
    r"^(?:www\.|https?://|\S+@\S+\.\S+$|todos os direitos reservados|material (?:de uso )?exclusivo|"
    r"(?:p[áa]gina|p[áa]g\.?)\s*\d+(?:\s*(?:de|/)\s*\d+)?$|\d+\s*/\s*\d+$|-\s*\d+\s*-$)",
    re.IGNORECASE,
)


def _answer_value(tok: str | None) -> str | None:
    """Normaliza o gabarito: letra A–E, ou 'CERTO'/'ERRADO'."""
    if not tok:
        return None
    t = tok.strip().upper()
    if t in ("CERTO", "CERTA", "CORRETO", "VERDADEIRO"):  # S-371
        return "CERTO"
    if t in ("ERRADO", "ERRADA", "INCORRETO", "FALSO"):
        return "ERRADO"
    if len(t) == 1 and t in "12345":  # S-824: posicao da alternativa
        return LETTERS[int(t) - 1]
    return t if t in LETTERS else None


def _inline_value(m) -> str | None:
    """Valor do gabarito de um match de ANSWER_INLINE/HEADER_ANSWER."""
    if not m:
        return None
    return _answer_value(next((g for g in m.groups() if g), None))


# S-417: gabarito duplo ("B ou C", "B/C", "B e C" — duas respostas
# aceitas) nao e gabarito simples: pegar so a primeira letra
# inventa resposta. Ambiguo fica sem gabarito (Curadoria), como
# ja faz o CSV (S-363). "ou seja"/"e a justificativa" nao casam:
# exige segunda letra A-E isolada e diferente da primeira.
# S-564: "B e/ou C", "B, ou C", "B ou opcao C" e "B ou a letra C"
# sao o mesmo duplo; sem reconhecer, gravava B (ou C, na ultima)
# em silencio.
# S-576: separador de pontuacao ("B; C", "B | C", "B & C") idem;
# gravava so a primeira letra. Prosa apos o separador ("B;
# segunda opcao") nao casa: exige letra A-E isolada.
_DUAL_APOS = re.compile(
    r"\s*(?:,\s*(?:e\s*/\s*ou|ou|e)?|e\s*/\s*ou|ou|e|/|,|;|\||&)\s*"
    # S-613: "B ou item C" idem ao duplo com letra/alternativa
    r"(?:(?:a|o)\s+)?(?:letra\s*|alternativa\s*|item\s*|op[cç][aã]o\s*)?[\(\[]?"
    r"([A-E])[\)\]]?(?![A-Za-zÀ-ú])", re.IGNORECASE)


def _dual_apos(texto: str, fim: int, valor: str | None) -> int | None:
    """Fim do sufixo duplo logo apos o gabarito, ou None."""
    if not valor or len(valor) != 1:
        return None
    m = _DUAL_APOS.match(texto or "", fim)
    if m and m.group(1).upper() != valor:
        return m.end()
    return None


# ---------------------------------------------------------------- limpeza
def _sem_markdown(l: str) -> str:
    # S-405: prova colada de chat/material em markdown: citacao
    # "> ", titulo "## ", lista "- A)" e negrito "**A)**" grudavam
    # no marcador e nenhuma questao era achada. So o marcador de
    # formatacao sai; o texto fica.
    while l.startswith(">"):
        l = l[1:].lstrip()
    # S-505: cabeca "#1"/"#1."/"#1 -" (sem espaco apos o #) e
    # numero de questao, como "# 1" ja valia; hashtag sem numero
    # ("#concurso") fica texto comum.
    l = re.sub(r"^#{1,6}(?=\d{1,4}\s*[\.\)\-–—:\|])", "", l)
    l = re.sub(r"^#{1,6}(\d{1,4})(?=$|\s)", r"\1.", l)
    l = re.sub(r"^#{1,6}\s+", "", l)
    l = re.sub(r"^[-*+]\s+(?=(?:QUEST[ÃA]O\b|\(?[A-Ea-e]\s*[\)\.\-–—]|"
               r"gabarito\b|resposta\b))", "", l, flags=re.IGNORECASE)
    l = l.replace("**", "").replace("__", "")
    # S-624: "✅ B) texto" (emoji de check antes do marcador,
    # material copiado de chat/site) vira o destaque interno
    # "B) ✓ texto"; sem isso a alternativa sumia grudada na
    # anterior e o gabarito era perdido.
    l = re.sub(r"^✅\s*(\(?[A-Ea-e]\s*[\)\.\-–—]\s*)", r"\1✓ ", l)
    return l.strip()


def _clean(text: str) -> list[str]:
    lines = [_sem_markdown(l.strip())
             for l in normalize_text(text).split("\n")]
    # S-406: gabarito na mesma linha da ultima alternativa
    # ("E) quinta Gabarito: B") vazava grudado nela; separa em
    # duas linhas para o leitor inline aplicar. Mencao sem
    # separador/letra nao casa ANSWER_INLINE e nao separa.
    separadas = []
    for l in lines:
        if OPT_START.match(l):
            m = ANSWER_INLINE.search(l)
            if m and m.start() > 3 and _inline_value(m):
                separadas.append(l[:m.start()].rstrip())
                separadas.append(l[m.start():].strip())
                continue
        separadas.append(l)
    lines = separadas
    freq = Counter(l for l in lines if l)
    out = []
    for l in lines:
        if l and NOISE.match(l):
            continue
        pm = re.search(r"\bP[áa]gina\s+\d+(?:\s*(?:de|/)\s*\d+)?\s*$", l)  # rodapé "... Página 12"
        if pm:
            if not OPT_START.match(l):
                continue
            # alternativa com o rodapé grudado: fica só a alternativa
            from .curadoria import limpar_campo
            l = limpar_campo(l[:pm.start()])
            if not l:
                continue
        # cabeçalho/rodapé repetido em várias páginas
        if l and freq[l] >= 4 and len(l) < 140 and not OPT_START.match(l) and not Q_KW.match(l) \
                and not re.fullmatch(r"[A-E]\)?|CERTO|ERRADO|VERDADEIRO|FALSO", l, re.IGNORECASE) \
                and l.isupper() and len(l) >= 8:
            continue
        if re.match(r"^\(?QUEST[ÕO]ES\s+\d+\s+A\s+\d+\)?$", l, re.IGNORECASE):
            continue
        if re.match(r"^PARTE\s+[IVX]+\b", l):
            out.append(PART)
            continue
        out.append(l)
    return out


# S-350: cabecalho de texto-base compartilhado. So formas ancoradas
# no inicio da linha e curtas: mencao a "texto" no meio do enunciado
# ou do comentario nao e cabecalho. Com numeros ("questoes 1 e 2"),
# o intervalo manda; sem numeros ("Considere o texto a seguir."),
# acompanha a proxima questao e as seguintes que referenciam o texto.
_BASE_NUM = re.compile(
    r"quest[õo]es?\s+(?:de\s+)?(\d{1,4})\s*(?:a|e|-|–|—|at[ée])\s*(\d{1,4})",
    re.IGNORECASE)
_BASE_HDR = re.compile(
    r"^(?:(?:considere|leia|analise|observe)\b.*\btexto\b"
    r"|texto\b.*\bquest[õo]es?\b"
    r"|texto\s+(?:de\s+apoio|base)\b"
    r"|as\s+quest[õo]es?\b.*\btexto\b"
    r"|para\s+(?:responder\s+)?(?:[àa]s\s+)?quest[õo]es?\b.*\btexto\b"
    r"|com\s+base\s+no\s+texto\b"
    r"|o\s+texto\s+(?:a\s+seguir|abaixo|seguinte)\b)",
    re.IGNORECASE)
_REF_TEXTO = re.compile(
    r"\b(?:o|no|do|ao|pelo|nesse|neste)\s+texto\b"
    r"|\btexto\s+(?:acima|anterior|apresentado|base)\b", re.IGNORECASE)


def _base_header(line: str) -> tuple[int | None, int | None] | None:
    """(inicio, fim) do intervalo de questoes do texto-base, ou
    (None, None) sem numeros; None se a linha nao e cabecalho."""
    if not line or len(line) > 160 or not _BASE_HDR.match(line):
        return None
    m = _BASE_NUM.search(line)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return (lo, hi) if lo <= hi else None
    if re.search(r"\b(?:a\s+seguir|abaixo|seguinte|de\s+apoio|base)\b",
                 line, re.IGNORECASE):
        return (None, None)
    return None


def _is_heading(line: str) -> bool:
    if not (6 <= len(line) <= 70) or not line.isupper():
        return False
    if re.search(r"[\)\?:;]|^\d|QUEST[ÃA]O|GABARITO|COMENT|^[A-E]\s", line):
        return False
    return len(line.split()) >= 2 or len(line) >= 8


# ---------------------------------------------------------------- gabaritos separados

# S-257 GRAVE: par numero-letra solto em frase ("questoes de 1 a 20",
# "anuladas 2 e 5") virava gabarito inventado e sobrescrevia o inline
# real. Par so vale em linha DENSA (mesmo criterio de
# _gabarito_table_loose): removidos os pares e rotulos conhecidos,
# sobra no maximo 12 caracteres uteis. Sem separador nem
# letra/alternativa explicito, a letra tem de ser maiuscula ("1 a" e
# artigo, "2 e" e conjuncao; "1 B" e gabarito).
_PAIR_DENSE = re.compile(
    # S-381: "1/B" e "1_b" tambem sao par numero-letra
    # S-440: matriz "Q1: B" idem (o \b apos o Q nunca casava e o
    # arquivo separado devolvia {} p/ esse formato legitimo)
    r"(?:(?:quest[aã]o|(?<![A-Za-zÀ-ú])q)\s*|\b)(\d{1,4})\s*([\-–—\.\)\:=|/_→,;]*)\s*"  # S-447: seta; S-471: virgula; S-482: ponto-e-virgula ("1;C 2;D")
    r"(letra\s*|alternativa\s*)?[\(\[]?" + ANS_TOKEN + r"[\)\]]?(?![A-Za-zÀ-ú])",  # S-419
    re.IGNORECASE)


def _grava_sem_conflito(out: dict, conflitos: set, numero, valor):
    """S-440: duplicata conflitante na mesma tabela/matriz
    ("1-B 1-C") nao escolhe uma letra em silencio: o numero sai
    do gabarito (Curadoria), como o duplo do S-417. Duplicata
    que concorda vale. Tabela titulada posterior (preliminar ->
    definitivo) segue atualizando via _gabarito_tables."""
    if numero in conflitos:
        return
    if numero in out and out[numero] != valor:
        del out[numero]
        conflitos.add(numero)
    else:
        out[numero] = valor


def _pares_gabarito_densos(linhas) -> dict[int, str]:
    return _pares_densos_detalhe(linhas)[0]


def _pares_densos_detalhe(linhas):
    # (pares, numeros em conflito S-440) — conflito conta como
    # evidencia de tabela no limiar do _gabarito_tables (S-341:
    # sem isso a tabela do Tipo 1 sumia e o Tipo 2 vencia)
    out: dict[int, str] = {}
    conflitos: set[int] = set()
    for linha in linhas:
        pares, duplos = [], []
        for m in _PAIR_DENSE.finditer(linha):
            numero, sep, palavra, ans = m.groups()
            if not sep and not palavra and len(ans) == 1 and ans.islower():
                continue
            valor = _answer_value(ans)
            if valor and _dual_apos(linha, m.end(), valor):
                # S-417: par duplo sai do resultado (e do resto,
                # senao derruba a linha inteira)
                duplos.append((m.start(),
                               _dual_apos(linha, m.end(), valor)))
            elif valor:
                pares.append((m, int(numero), valor))
        # S-326: par anulado (n-X / n-*) e par valido descartado do
        # resultado; sem remove-lo do resto, tabela com muitas
        # anulacoes estourava o teto e TODOS os gabaritos sumiam.
        anulados = [m for m in re.finditer(
            r"\b\d{1,4}\s*[\-–—\.\)\:=|/_→,;]\s*[Xx\*](?![A-Za-zÀ-ú])",  # S-471; S-482
            linha)]
        if not pares and not anulados and not duplos:
            continue
        resto = linha
        # remocao unica do fim para o inicio: offsets originais
        spans = [(m.start(), m.end()) for m in anulados] \
            + [(m.start(), m.end()) for m, _n, _v in pares] + duplos
        for ini, fim in sorted(spans, reverse=True):
            resto = resto[:ini] + " " + resto[fim:]
        resto = re.sub(r"quest[aã]o|alternativa|letra|gabarito|resposta",
                       " ", resto, flags=re.IGNORECASE)
        if len(re.sub(r"[^0-9A-Za-zÀ-ú]", "", resto)) > 12:
            continue
        for _m, numero, valor in pares:
            _grava_sem_conflito(out, conflitos, numero, valor)
    return out, conflitos

def _gabarito_tables(lines: list[str], begin: int) -> dict[int, str]:
    """Tabelas de gabarito depois de um título 'GABARITO' (formato 1-B 2-C… ou em colunas).
    S-341: tabelas de Tipos diferentes (Tipo 1 x Tipo 2) nao se
    sobrescrevem — sem saber o tipo da prova do usuario, so vale
    a resposta em que TODOS os tipos concordam (e que aparece em
    todos); divergente fica sem gabarito, para a Curadoria."""
    tabelas: list[tuple[str | None, dict[int, str]]] = []
    for i in range(begin, len(lines)):
        m = GAB_HEADING.match(lines[i])
        if not m:
            continue
        region = []
        for l in lines[i + 1:i + 400]:
            # S-372: linha longa de pares/colunas (30 questoes) e
            # tabela, nao prosa: nao corta a regiao do gabarito
            # "QUESTAO 1 2 3 4 5 6" (linha Q da tabela, normalizada)
            # nao e inicio de questao: nao corta a regiao
            if l == PART or (Q_KW.match(l) and not re.fullmatch(
                    r"QUEST[ÃA]O\s+[\d\s|]+", l, re.IGNORECASE)) \
                    or (len(l) > 90
                    and not _pares_gabarito_densos([l])
                    and not re.fullmatch(
                        r"(?:quest\w*|ite(?:m|ns)|gabarito|gab\.?|respostas?|q)?"  # S-578
                        r"(?:[\s:|.\dA-EXa-ex*]|\bANULADA\b|\bNULA\b|\bCANCELADA\b)+",
                        l, re.IGNORECASE)):
                break
            region.append(l)
        # subtitulo "TIPO n" dentro da regiao abre outra tabela
        segmentos: list[tuple[str | None, list[str]]] = [(m.group(1), [])]
        for l in region:
            tm = TIPO_HEADING.match(l)
            if tm:
                segmentos.append((tm.group(1), []))
            else:
                segmentos[-1][1].append(l)
        for tipo, seg in segmentos:
            pairs, conf_p = _pares_densos_detalhe(seg)
            cols, conf_c = _column_pairs_detalhe(seg)
            if len(cols) + len(conf_c) > len(pairs) + len(conf_p):
                found, n_conf = cols, len(conf_c)
            else:
                found, n_conf = pairs, len(conf_p)
            if len(found) + n_conf >= 3:
                tabelas.append((tipo, {k: v for k, v in found.items() if v}))
    tipos = {t for t, _ in tabelas if t}
    if len(tipos) <= 1:
        result: dict[int, str] = {}
        for _tipo, found in tabelas:
            result.update(found)
        return result
    por_tipo: dict[str, dict[int, str]] = {}
    for tipo, found in tabelas:
        if tipo:  # tabela sem tipo ao lado de tipos: ambiguo, fora
            por_tipo.setdefault(tipo, {}).update(found)
    comum = set.intersection(*(set(d) for d in por_tipo.values()))
    return {n: next(iter(por_tipo.values()))[n] for n in comum
            if len({d[n] for d in por_tipo.values()}) == 1}


def _column_pairs(region: list[str]) -> dict[int, str]:
    return _column_pairs_detalhe(region)[0]


def _column_pairs_detalhe(region: list[str]):
    """Gabarito em colunas: uma linha só de números e, logo abaixo, uma linha só de letras."""
    out: dict[int, str] = {}
    conflitos: set[int] = set()
    for a, b in zip(region, region[1:]):
        # S-372: rotulo singular/abreviado ("Questao 1 2 3",
        # "Q | 1 | 2", "Gab | B | C") tambem e linha de colunas
        # S-578: "Item/Itens 1 2 3" idem (nome da questao em
        # prova de certo/errado); sem ele a tabela sumia/vazava
        a2 = re.sub(r"^(?:quest\w*|ite(?:m|ns)|n[ºo°]\.?|q)\s*[:|]?\s*", "", a, flags=re.IGNORECASE).strip(" |")
        b2 = re.sub(r"^(?:gabarito|gab\.?|respostas?|resp\.?)\s*[:|]?\s*", "", b, flags=re.IGNORECASE).strip(" |")
        # S-441: ANULADA/NULA por extenso na coluna vale X (conta
        # na sequencia, sem gabarito); antes derrubava a tabela.
        b2 = re.sub(r"\b(?:ANULADA|NULA|CANCELADA)\b", "X", b2, flags=re.IGNORECASE)
        nums = re.findall(r"\d{1,4}", a2)
        lets = re.findall(r"(?<![A-Za-z])(CERTO|ERRADO|VERDADEIRO|FALSO|[A-EX\*])(?![A-Za-z])", b2, re.IGNORECASE)
        # S-552: ";" e "," tambem separam as colunas (exportacao
        # de planilha); so eles faltavam e a tabela vazava na E
        if len(nums) >= 3 and len(nums) == len(lets) and re.fullmatch(r"[\d\s|;,]+", a2) and re.fullmatch(r"[\sA-EXa-ex\*|;,CERTODIFALSUVcertodifalsuv]+", b2):
            for n, l in zip(nums, lets):
                # S-552: anulada (X/*) ocupa a posicao como "X"
                # (quem aplica descarta: sem gabarito, Curadoria);
                # descartada aqui, tabela de 3 com 1 anulada caia
                # abaixo do limiar e vazava inteira na alternativa E
                v = _answer_value(l) or ("X" if l.upper() in ("X", "*") else None)
                if v:
                    _grava_sem_conflito(out, conflitos, int(n), v)
    return out, conflitos


def _gabarito_table_loose(lines: list[str], begin: int = 0) -> dict[int, str]:
    """Tabela de gabarito SEM título (ex.: fim do arquivo só com "1-A 2-B 3-C ...").
    Só aceita linhas densas de pares número-letra, para não confundir com texto da questão.
    S-325: begin = inicio da ultima questao — linha de associacao de
    colunas no enunciado ("1-A 2-B 3-C 4-D") nao e tabela de gabarito.
    S-326: par anulado n-X conta na sequencia e sai do resto."""
    # S-341: "TIPO 1 ... TIPO 2 ..." sem titulo: o primeiro tipo
    # vencia em silencio (setdefault). Ambiguo = sem tabela solta.
    if len({m.group(1) for l in lines[begin:]
            if (m := TIPO_HEADING.match(l))}) > 1:
        return {}
    result: dict[int, str] = {}
    conflitos: set[int] = set()
    numeros: set[int] = set()
    pair_re = re.compile(r"\b(\d{1,4})\s*[\-–—\.\)\:=/_→,;]\s*[\(\[]?(" + ANS_TOKEN[1:-1] + r"|[Xx\*])[\)\]]?(?![A-Za-zÀ-ú])", re.IGNORECASE)  # S-381; S-419; S-447; S-471: virgula; S-482: ponto-e-virgula
    for line in lines[begin:]:
        matches = list(pair_re.finditer(line))
        if len(matches) < 2:
            continue
        resto = line
        # S-417: par duplo conta na sequencia, sem valor, e sai
        # do resto com o sufixo ("1-B ou C 2-A ...")
        spans, pairs = [], []
        for m in matches:
            n, a = m.groups()
            v = _answer_value(a)
            fim_duplo = _dual_apos(line, m.end(), v)
            spans.append((m.start(), fim_duplo or m.end()))
            pairs.append((n, None if fim_duplo else v))
        for ini, fim in sorted(spans, reverse=True):
            resto = resto[:ini] + " " + resto[fim:]
        resto = re.sub(r"[\s\|,;·/\\\-–—]+", "", resto)
        # linha tem muito texto além dos pares: não é tabela (2 pares só com título "Gabarito:")
        if len(resto) > 12 or (len(pairs) == 2 and not re.search(r"gabarito|respostas?", resto, re.IGNORECASE)):
            continue
        for n, v in pairs:
            numeros.add(int(n))
            if v:
                _grava_sem_conflito(result, conflitos, int(n), v)
    # exige sequência razoável (começa perto do 1 e cobre a maioria
    # dos números, anulados incluidos na conta)
    if len(result) + len(conflitos) >= 2 and numeros \
            and min(numeros) <= 2 \
            and len(numeros) >= 0.7 * max(numeros):
        return result
    return {}


# S-379: tabela de gabarito SEM titulo no fim do arquivo vazava
# grudada na alternativa E da ultima questao (e nas formas em
# colunas/vertical nem era aplicada). So vale tabela TRAILING:
# depois das alternativas da ultima questao, consumindo ate o fim
# do arquivo (prosa depois = nao e tabela) e com a maioria dos
# numeros casando com questoes reais — associacao de colunas no
# enunciado (S-325, antes das alternativas) fica fora.
# S-741: linha de tabela Markdown ("| 1 | B |") idem ao par
# vertical solto; cabecalho/separador da tabela sao estrutura,
# nao prosa. Sem isso a tabela sem titulo vazava na E e nenhum
# gabarito era aplicado (no arquivo separado ja era lida).
_MD_GAB_HEADER = re.compile(
    r"^\s*\|?\s*(?:quest[aã]o|item|n[ºo°]\.?|q)\s*\|\s*"
    r"(?:gabarito|gab\.?|respostas?|resp\.?)\s*\|?\s*$", re.IGNORECASE)
_MD_SEP = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
# S-750: linha "2 ANULADA"/"| 2 | ANULADA |" e par sem valor
# (como o X ja era); sem ela a tabela vertical inteira vazava
# na E e nenhum gabarito era aplicado.
# S-763: "2 CANCELADA" idem ao ANULADA (sinonimo); idem vazava.
# S-751: valor "letra B"/"alternativa B" idem a letra solta
# (ja valia no par denso e no arquivo separado); idem vazava.
_PAIR_SINGLE = re.compile(
    r"^\s*\|?\s*(?:quest[aã]o\s*)?(\d{1,4})\s*[\-–—\.:\ )=|/_→,;]\s*"  # S-471: virgula; S-482: ponto-e-virgula
    r"(?:letra\s*|alternativa\s*|op[cç][aã]o\s*)?[\(\[]?("
    + ANS_TOKEN[1:-1] + r"|ANULADA|NULA|CANCELADA|[Xx\*])[\)\]]?"
    # S-417: sufixo duplo ("1 - B ou C") e par sem valor, como anulado
    # S-564: "1 - B e/ou C" idem; sem ele a tabela vertical inteira
    # vazava na alternativa E e nenhum gabarito era aplicado
    # S-576: "1 - B; C" idem (separador de pontuacao)
    r"(?:\s*(?:e\s*/\s*ou|ou|e|/|;|\||&)\s*(?:(?:a|o)\s+)?"
    r"(?:letra\s*|alternativa\s*|op[cç][aã]o\s*)?[\(\[]?([A-E])[\)\]]?)?\s*\|?\s*$",
    re.IGNORECASE)  # S-419


_PROSA_GABARITO = re.compile(
    r"^(?:confira|veja|segue|gabarito|respostas?|quadro|chave)\b"
    r"|\bgabarito\b|\brespostas?\s+oficiais\b", re.IGNORECASE)


def _trailing_loose_table(lines, begin, valid):
    """(indice do corte, {numero: letra}) ou (None, {}).
    S-393: prosa antes/depois/entre as linhas da tabela
    ("Confira as respostas...", "Fonte: ...") nao derruba a
    tabela nem vaza na E — mas com prosa em volta so vale tabela
    forte (cobre >=70% das questoes): associacao curta com texto
    explicativo nao vira gabarito inventado."""
    for i in range(begin, len(lines)):
        if not lines[i] or lines[i] == PART or OPT_START.match(lines[i]):
            continue
        if len(_pares_gabarito_densos([lines[i]])) < 2 \
                and not _PAIR_SINGLE.match(lines[i]) \
                and not _MD_GAB_HEADER.match(lines[i]) \
                and not (i + 1 < len(lines)
                         and _column_pairs(lines[i:i + 2])):
            continue
        table, numeros, vertical, prosa, j = {}, set(), 0, 0, i
        md = False  # S-741: cabecalho Markdown prova a tabela
        conflitos = set()  # S-440
        while j < len(lines):
            linha = lines[j]
            if not linha or linha == PART:
                j += 1
                continue
            if _MD_GAB_HEADER.match(linha) or _MD_SEP.match(linha):
                md = md or bool(_MD_GAB_HEADER.match(linha))
                j += 1
                continue
            cols = _column_pairs(lines[j:j + 2]) if j + 1 < len(lines) else {}
            if len(cols) >= 3:
                numeros.update(cols)
                for n, v in cols.items():
                    _grava_sem_conflito(table, conflitos, n, v)
                j += 2
                continue
            dense = _pares_gabarito_densos([linha])
            if len(dense) >= 2:
                numeros.update(dense)
                for n, v in dense.items():
                    _grava_sem_conflito(table, conflitos, n, v)
                j += 1
                continue
            m = _PAIR_SINGLE.match(linha)
            if m:
                vertical += 1
                numeros.add(int(m.group(1)))
                valor = _answer_value(m.group(2))
                if valor and m.group(3) \
                        and m.group(3).upper() != valor:
                    valor = None  # S-417: duplo, sem valor
                if valor:
                    _grava_sem_conflito(table, conflitos,
                                        int(m.group(1)), valor)
                j += 1
                continue
            if OPT_START.match(linha) or Q_KW.match(linha) \
                    or EXPL_START.match(linha):
                break  # questao/alternativa depois: nao e o fim
            prosa += 1  # S-393: nota/fonte/observacao em volta
            j += 1
        if any(l and l != PART for l in lines[j:]):
            continue
        if vertical and vertical == len(numeros) and vertical < 3 \
                and not md:
            continue  # par vertical solto nao prova tabela
        inter = numeros & valid
        if len(inter) < 2 or len(inter) * 2 < len(numeros):
            continue
        forte = len(inter) >= 3 and len(inter) * 10 >= 7 * len(valid)
        if prosa and not forte:
            continue
        corte = i
        if forte:
            # prosa introdutoria logo antes da tabela (separada da
            # alternativa E por linha em branco, ou anunciando o
            # gabarito) sai junto no corte, nao gruda na E
            k = i - 1
            while k >= begin and not lines[k]:
                k -= 1
            seg = []
            while k >= begin and lines[k] and lines[k] != PART \
                    and not OPT_START.match(lines[k]) \
                    and not Q_KW.match(lines[k]) \
                    and not ANSWER_INLINE.match(lines[k]):
                seg.append(k)
                k -= 1
            if seg and (k < begin or not lines[k] or lines[k] == PART
                        or _PROSA_GABARITO.search(lines[min(seg)])):
                corte = min(seg)
        return corte, {n: v for n, v in table.items() if n in valid}
    return None, {}


# ---------------------------------------------------------------- inícios de questão
def _roman_to_int(romano: str) -> int:
    valores = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    total, anterior = 0, 0
    for letra in reversed(romano.upper()):
        valor = valores.get(letra, 0)
        total += -valor if valor < anterior else valor
        anterior = max(anterior, valor)
    return total


def _candidates(lines: list[str], pattern: re.Pattern, stop: int) -> list[tuple[int, int, str, str]]:
    out = []
    for idx in range(min(stop, len(lines))):
        m = pattern.match(lines[idx])
        if m:
            resto = m.group(3) or ""
            # Continuação de frase/comentário que quebrou a linha bem no
            # "questão N, Tipo 001): alternativa X" NÃO é início de questão:
            # era ela que deslocava a cadeia, vazava o comentário anterior
            # no enunciado e cortava alternativas (TRT18 Q30/Q45).
            # S-242: resto vazio ("QUESTAO N" sozinha na linha) E inicio;
            # "" in ",.;:!?)]" e True em Python e descartava o candidato.
            if not (m.group(2) or "") and resto[:1] and resto[:1] in ",.;:!?)]":
                continue
            # S-370: "1.000" (ponto de milhar) e o numero 1000
            bruto = m.group(1)
            numero = int(bruto.replace(".", "")) if bruto[:1].isdigit() \
                else _roman_to_int(bruto)  # S-380
            out.append((idx, numero, m.group(2) or "", resto))
    return out


def _chains(cands, max_gap: int) -> list[list[tuple]]:
    """Agrupa os candidatos em sequências crescentes (n, n+1, …). Aceita pulos pequenos
    (questão anulada) e várias seções que recomeçam a numeração."""
    chains: list[list[tuple]] = []
    for c in cands:
        target = None
        for ch in reversed(chains):
            if 0 < c[1] - ch[-1][1] <= max_gap:
                target = ch
                break
        if target is not None:
            target.append(c)
        else:
            chains.append([c])
    return chains


def _has_options(block: list[str]) -> bool:
    # S-356: sequencia crescente de letras distintas; questao sem o
    # marcador B (A, C, D, E) continua sendo questao (vai sinalizada
    # para a Curadoria), nao pode derrubar a cadeia inteira.
    seen: list[str] = []
    for l in block:
        m = OPT_START.match(l)
        if m:
            letra = m.group(1).upper()
            if letra not in seen and (not seen or letra > seen[-1]):
                seen.append(letra)
    return len(seen) >= 2


def _pick_question_starts(lines, cands, max_gap, answers_hint):
    chains = _chains(cands, max_gap)
    scored = []
    for ch in chains:
        ok = 0
        for k, (idx, *_r) in enumerate(ch):
            end = ch[k + 1][0] if k + 1 < len(ch) else min(len(lines), idx + 60)
            block = lines[idx:end]
            if _has_options(block) or (answers_hint(ch[k][1], block)):
                ok += 1
        scored.append((ok, len(ch), ch))
    scored.sort(key=lambda s: (-s[0], -s[1], s[2][0][0]))
    accepted, covered = [], []
    rejected = []
    for ok, n, ch in scored:
        if ok == 0 or ok / n < 0.5:
            rejected.append(ch)
            continue
        kept = [c for c in ch if not any(a < c[0] < b for a, b in covered)]
        if not kept:
            continue
        for k, c in enumerate(kept):
            covered.append((c[0], kept[k + 1][0] if k + 1 < len(kept) else c[0] + 1))
        accepted.append(kept)
    # S-370: candidato com salto de numeracao ("2026. Foi o ano...")
    # dentro do enunciado da questao anterior, antes das opcoes/
    # gabarito dela, e ano no texto roubando as alternativas, nao
    # questao nova. Salto legitimo (nova parte) vem depois das
    # opcoes ou do gabarito da anterior e fica.
    flat = sorted((c for ch in accepted for c in ch), key=lambda c: c[0])
    drop = set()
    prev = None
    for c in flat:
        if prev is not None and c[1] > prev[1] + max_gap and not any(
                OPT_START.match(l) or ANSWER_INLINE.match(l)
                for l in lines[prev[0] + 1:c[0]] if l):
            drop.add(c[0])
            continue
        prev = c
    if drop:
        accepted = [[c for c in ch if c[0] not in drop]
                    for ch in accepted]
        accepted = [ch for ch in accepted if ch]
    return accepted, rejected


def _split_header(rest: str) -> tuple[str, str]:
    rest = rest.strip()
    if " - " in rest:
        subject, topic = rest.split(" - ", 1)
        return subject.strip(), topic.strip()
    return rest, rest


def _cabecalho_disciplina_assunto(sep: str, first: str) -> tuple[str, str] | None:
    """'Questão N - Disciplina - Assunto' (PDF do catálogo) e a variante
    só com a disciplina. Só aceita se o primeiro pedaço é disciplina de
    verdade do edital e o assunto é curto: enunciado depois do hífen
    continua sendo enunciado, nunca vira tópico."""
    rest = (first or "").strip()
    if sep == "|":
        return _split_header(rest) if rest else None
    if sep not in ("-", "–", "—"):
        return None
    if " - " in rest:
        subject, topic = _split_header(rest)
        if (disciplina_do_rotulo(subject) and 2 <= len(topic) <= 80
                and len(rest) <= 130 and not topic.endswith(("?", ";"))):
            return subject, topic
        return None
    if rest and len(rest) <= 45 and disciplina_do_rotulo(rest) \
            and not re.search(r"[.?:;]", rest):
        return rest, rest
    return None


# ---------------------------------------------------------------- principal
# S-382: alternativas numeradas ("1) ... 5)", "(1) ...", "1. ...")
# viram A-E numa copia das linhas, so como fallback (leitor com
# letras achou 0). Exige sequencia 1..4/5 com marcadores proximos;
# lista numerada no enunciado de questao com A-E nunca chega aqui.
_NUM_OPT = re.compile(
    r"^\s*(?:\(([1-5])\)|([1-5])\s*[\)\.\-–—])\s+(.+)$")


def _numeric_options_lines(lines):
    out = list(lines)
    converted, i = False, 0
    while i < len(out):
        m = _NUM_OPT.match(out[i])
        if not m or int(m.group(1) or m.group(2)) != 1:
            i += 1
            continue
        pos, expected, j, gap = [], 1, i, 0
        while j < len(out) and expected <= 5:
            mm = _NUM_OPT.match(out[j])
            if mm and int(mm.group(1) or mm.group(2)) == expected:
                pos.append(j)
                expected += 1
                gap = 0
            elif mm or Q_KW.match(out[j]) or GAB_HEADING.match(out[j]) \
                    or ANSWER_INLINE.match(out[j]):
                break
            else:
                gap += 1
                if gap > 8:  # continuacao longa demais: nao e sequencia
                    break
            j += 1
        if len(pos) >= 4:
            for k, p in enumerate(pos):
                out[p] = f"{LETTERS[k]}) {_NUM_OPT.match(out[p]).group(3)}"
            converted, i = True, pos[-1] + 1
        else:
            i += 1
    return out if converted else None


# S-407: alternativas romanas I..V viram A-E no mesmo fallback.
# Gabarito romano ("Gabarito: II") vira a letra correspondente.
_ROMAN_OPT = re.compile(
    r"^\s*\(?((?:I{1,3}|IV|V))\s*[\)\.\-–—]\s+(.+)$")
_ROMAN_GAB = re.compile(
    r"^(gabarito|resposta)(\s*[:\-–—]\s*)(I{1,3}|IV|V)\s*\.?$",
    re.IGNORECASE)
_ROMAN_NUM = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5}


def _roman_options_lines(lines):
    out = list(lines)
    converted, i = False, 0
    while i < len(out):
        m = _ROMAN_OPT.match(out[i])
        if not m or _ROMAN_NUM[m.group(1)] != 1:
            i += 1
            continue
        pos, expected, j, gap = [], 1, i, 0
        while j < len(out) and expected <= 5:
            mm = _ROMAN_OPT.match(out[j])
            if mm and _ROMAN_NUM[mm.group(1)] == expected:
                pos.append(j)
                expected += 1
                gap = 0
            elif mm or Q_KW.match(out[j]) or GAB_HEADING.match(out[j]) \
                    or ANSWER_INLINE.match(out[j]) or _ROMAN_GAB.match(out[j]):
                break
            else:
                gap += 1
                if gap > 8:
                    break
            j += 1
        if len(pos) >= 4:
            for k, p_ in enumerate(pos):
                out[p_] = f"{LETTERS[k]}) {_ROMAN_OPT.match(out[p_]).group(2)}"
            converted, i = True, pos[-1] + 1
        else:
            i += 1
    if not converted:
        return None
    for k, l in enumerate(out):
        gm = _ROMAN_GAB.match(l)
        if gm:
            out[k] = (f"{gm.group(1)}{gm.group(2)}"
                      f"{LETTERS[_ROMAN_NUM[gm.group(3).upper()] - 1]}")
    return out


def parse_questions(text: str) -> dict:
    lines = _clean(text or "")
    empty = {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}
    if not lines:
        return empty
    best = empty
    for pattern, max_gap in ((Q_KW, 3), (Q_PLAIN, 1), (Q_SPACE, 1)):
        if pattern is Q_SPACE and best["found"]:
            break
        res = _parse_with(lines, pattern, max_gap)
        if res["found"] > best["found"] or (res["found"] == best["found"] and res["with_answer"] > best["with_answer"]):
            best = res
        if pattern is Q_KW and res["found"] >= 3:
            break
    # S-380: fallback "[n]"/romano so sem nenhuma questao normal
    if best["found"] == 0:
        for pattern in (Q_BRACKET, Q_PAREN, Q_ROMAN):  # S-507: "(n)"
            res = _parse_with(lines, pattern, 3)
            if res["found"] > best["found"]:
                best = res
    # S-382/S-407: fallback alternativas numericas/romanas, idem
    if best["found"] == 0:
        numeric = _numeric_options_lines(lines) or _roman_options_lines(lines)
        if numeric:
            for pattern, max_gap in ((Q_KW, 3), (Q_PLAIN, 1),
                                     (Q_SPACE, 1), (Q_BRACKET, 3),
                                     (Q_PAREN, 3), (Q_ROMAN, 3)):
                res = _parse_with(numeric, pattern, max_gap)
                if res["found"] > best["found"]:
                    best = res
                if best["found"] >= 3:
                    break
    # Alternativas SEM letras (blocos indentados ou parágrafos em sequência):
    # só usa se o leitor com letras achou pouco, ou se este acha bem mais.
    unl = parse_unlettered(text or "")
    if unl["found"] and (best["found"] == 0 or (unl["found"] >= 3 and unl["found"] > best["found"] * 1.5)):
        return unl
    return best


# ---------------------------------------------------------------- sem letras A–E
_STMT_HINT = re.compile(r"assinale|considere|julgue|alternativa (?:correta|incorreta)|afirmativa|"
                        r"correto afirmar|incorreto afirmar|é correto|está correto|acerca|a respeito|"
                        r"no que (?:tange|se refere)|quanto a|de acordo com|segundo|nos termos", re.IGNORECASE)
_NUM_PREFIX = re.compile(r"^\s*(?:QUEST[ÃA]O\s+)?(\d{1,4})\s*[\.\)\-–—:]\s*", re.IGNORECASE)


def _mk_question(number, stmt, opts_list, correct, expl=""):
    options = {L: (opts_list[i] if i < len(opts_list) else "") for i, L in enumerate(LETTERS)}
    if correct and not options.get(correct):
        correct = None
    return {"number": number, "subject": "Não classificada", "topic": "Não classificado",
            "statement": stmt, "options": options, "correct": correct,
            "explanation": expl, "legal_basis": ""}


def _apply_tables(questions: list[dict], lines: list[str]) -> None:
    """Vincula tabela de gabarito (com ou sem título) por número; sem numeração, pela ordem."""
    table = _gabarito_tables(lines, 0) or _gabarito_table_loose(lines)
    if not table:
        return
    numbered = [q for q in questions if q.get("_numbered")]
    if len(numbered) >= max(3, len(questions) // 2):
        for q in questions:
            if not q["correct"] and table.get(q["number"]) and q["options"].get(table[q["number"]]):
                q["correct"] = table[q["number"]]
    elif len(table) >= len(questions) * 0.7:
        for i, q in enumerate(questions, start=1):
            if not q["correct"] and table.get(i) and q["options"].get(table[i]):
                q["correct"] = table[i]


def _finish_unlettered(questions: list[dict], lines: list[str]) -> dict:
    _apply_tables(questions, lines)
    for q in questions:
        q.pop("_numbered", None)
    return {"questions": questions, "found": len(questions),
            "with_answer": sum(1 for q in questions if q["correct"]),
            "with_explanation": sum(1 for q in questions if q["explanation"])}


def _parse_indented(text: str) -> list[dict]:
    """Enunciado na margem + alternativas indentadas (PDF impresso de site, TXT com recuo).
    A ordem dos blocos indentados vira A, B, C, D, E."""
    raw = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")  # texto cru: o recuo é a pista
    questions, stmt, opts, opt_indent, correct = [], [], [], None, None

    def flush():
        nonlocal stmt, opts, correct
        s = " ".join(stmt).strip()
        m = _NUM_PREFIX.match(s)
        number = int(m.group(1)) if m else len(questions) + 1
        if m:
            s = s[m.end():].strip()
        # resolução comentada não é questão: alternativas "(A) Incorreta. … (B) Correta. …"
        analise = sum(1 for o in opts if re.match(r"^\([A-E]\)\s*(?:Correta|Incorreta|Certa|Errada)\b", o, re.IGNORECASE))
        if len(s) >= 25 and 4 <= len(opts) <= 5 and analise < 2 and not s[:1].islower():
            q = _mk_question(number, s, opts, correct)
            q["_numbered"] = bool(m)
            questions.append(q)
        stmt, opts, correct = [], [], None

    for line in raw:
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        t = re.sub(r"\s+", " ", line).strip()
        t = re.sub("\u030c ?", "fl", re.sub("\u030a ?", "fi", t))  # ligaduras do PDF impresso
        if NOISE.match(t):
            continue
        am = ANSWER_INLINE.match(t)
        if am and opts and len(t) < 80:
            correct = correct or _inline_value(am)
            continue
        if indent >= 3 and stmt:
            if opt_indent is None:
                opt_indent = indent
            # continuação da alternativa: recuo maior, ou começa com minúscula
            if opts and (indent > opt_indent + 1 or t[:1].islower()):
                opts[-1] += " " + t
            elif len(opts) < 5:
                opts.append(t)
            else:  # 6º bloco indentado: alternativas órfãs da próxima questão (sem enunciado) — descarta
                flush()
                stmt = []
            continue
        # linha na margem
        if opts:
            flush()
            opt_indent = None
        stmt.append(t)
    flush()
    return questions


def _parse_paragraphs(text: str) -> list[dict]:
    """Parágrafos separados por linha em branco: enunciado + 4/5 parágrafos de alternativa.
    Exige pista de enunciado (termina em ':'/'?' ou comando típico) para não inventar questão."""
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", normalize_text(text))]
    paras = [p for p in paras if p and not NOISE.match(p)]
    questions = []
    i = 0
    while i < len(paras):
        p = paras[i]
        m = _NUM_PREFIX.match(p)
        stmt = p[m.end():].strip() if m else p
        is_stmt = len(stmt) >= 40 and (stmt.endswith((":", "?")) or _STMT_HINT.search(stmt))
        if not is_stmt:
            i += 1
            continue
        opts, correct, j = [], None, i + 1
        while j < len(paras) and len(opts) < 5:
            cand = paras[j]
            am = ANSWER_INLINE.match(cand)
            if am and len(cand) < 80 and opts:
                correct = correct or _inline_value(am)
                j += 1
                break
            if len(cand) > 450 or _NUM_PREFIX.match(cand) or GAB_HEADING.match(cand):
                break
            # parágrafo que já é o enunciado da próxima questão
            if len(opts) >= 4 and len(cand) >= 40 and (cand.endswith((":", "?")) or _STMT_HINT.search(cand)):
                break
            opts.append(cand)
            j += 1
        # "Gabarito: C" logo depois das alternativas
        if j < len(paras):
            am = ANSWER_INLINE.match(paras[j])
            if am and len(paras[j]) < 80 and not correct:
                correct = _inline_value(am)
                j += 1
        if 4 <= len(opts) <= 5:
            q = _mk_question(int(m.group(1)) if m else len(questions) + 1, stmt, opts, correct)
            q["_numbered"] = bool(m)
            questions.append(q)
            i = j
        else:
            i += 1
    return questions


def _parse_lines(text: str) -> list[dict]:
    """Uma alternativa por linha, sem letras: enunciado (numerado ou com comando
    típico terminando em ':'/'?') seguido de 4/5 linhas de alternativa."""
    lines = [re.sub(r"\s+", " ", l).strip() for l in normalize_text(text).split("\n")]
    questions = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _NUM_PREFIX.match(line)
        stmt = line[m.end():].strip() if m else line
        if len(stmt) < 25 or not (stmt.endswith((":", "?")) or _STMT_HINT.search(stmt)):
            i += 1
            continue
        # enunciado pode quebrar em várias linhas até fechar com ':' ou '?'
        j = i + 1
        while not stmt.endswith((":", "?")) and j < len(lines) and lines[j] and len(stmt) < 600:
            stmt += " " + lines[j]
            j += 1
        opts, correct = [], None
        while j < len(lines) and len(opts) < 5:
            cand = lines[j]
            if not cand:
                j += 1
                if len(opts) >= 4:
                    break
                continue
            am = ANSWER_INLINE.match(cand)
            if am and len(cand) < 80 and opts:
                correct = correct or _inline_value(am)
                j += 1
                break
            if _NUM_PREFIX.match(cand) or GAB_HEADING.match(cand) or len(cand) > 450:
                break
            if opts and cand[:1].islower():  # continuação da alternativa anterior
                opts[-1] += " " + cand
            else:
                opts.append(cand)
            j += 1
        if j < len(lines):
            am = ANSWER_INLINE.match(lines[j])
            if am and len(lines[j]) < 80 and not correct:
                correct = _inline_value(am)
                j += 1
        if 4 <= len(opts) <= 5:
            q = _mk_question(int(m.group(1)) if m else len(questions) + 1, stmt, opts, correct)
            q["_numbered"] = bool(m)
            questions.append(q)
            i = j
        else:
            i += 1
    return questions


def parse_unlettered(text: str) -> dict:
    """Questões sem letras nas alternativas e/ou sem numeração. Gabarito só se estiver
    no arquivo (tabela ou "Gabarito: X"); sem gabarito, a questão vai para a Curadoria."""
    if not (text or "").strip():
        return {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}
    lines = _clean(text)
    # remove a região da tabela de gabarito do fim para ela não virar "alternativa"
    gab_idx = next((i for i in range(len(lines)) if GAB_HEADING.match(lines[i])), None)
    body = text
    if gab_idx is not None:
        body = "\n".join(lines[:gab_idx])
    candidates = [_parse_indented(body), _parse_paragraphs(body), _parse_lines(body)]
    best = max(candidates, key=lambda qs: (len(qs), sum(1 for q in qs if q["correct"])))
    return _finish_unlettered(best, lines)


def _parse_with(lines: list[str], pattern: re.Pattern, max_gap: int) -> dict:
    empty = {"questions": [], "found": 0, "with_answer": 0, "with_explanation": 0}
    # tabelas de gabarito ficam no fim: questões "numeradas" dentro delas não contam
    gab_idx = next((i for i in range(len(lines)) if GAB_HEADING.match(lines[i])
                    and re.search(r"\d", " ".join(lines[i + 1:i + 4]))), len(lines))
    stop = gab_idx if pattern is not Q_KW else len(lines)
    cands = _candidates(lines, pattern, stop)
    if not cands:
        return empty

    pre_table = _gabarito_tables(lines, 0)
    ce_table = len(pre_table) >= 3 and set(pre_table.values()) <= {"C", "E", "CERTO", "ERRADO"}

    def ce_hint(num, block):  # item de Certo/Errado (gabarito ao lado ou em tabela só de C/E)
        joined = " ".join(block[:40])
        if len(joined) <= 30:
            return False
        if ce_table and num in pre_table:
            return True
        m = ANSWER_INLINE.search(joined)
        return bool(m and _inline_value(m) in ("CERTO", "ERRADO"))

    accepted, rejected = _pick_question_starts(lines, cands, max_gap, ce_hint)
    if not accepted:
        return empty
    starts = sorted((c for ch in accepted for c in ch), key=lambda c: c[0])
    # cadeias numeradas pela posição no arquivo (accepted vem ordenado
    # por placar): a seção de comentários pareia com a cadeia da ordem
    ordered = sorted(accepted, key=lambda ch: ch[0][0])
    chain_of = {c[0]: i for i, ch in enumerate(ordered) for c in ch}

    # seção de comentários: sequência "QUESTÃO n" sem alternativas.
    # S-176 (L19): antes ligava só à cadeia 0 — arquivo com duas seções
    # que recomeçam em 1 perdia a segunda seção de comentários e podia
    # colar o comentário de uma seção na outra. Pareamento: comentário
    # intercalado (antes da próxima seção) é da cadeia anterior; os do
    # fim pareiam na ordem com as cadeias ainda sem comentários. Se
    # sobra ambiguidade (uma seção de comentários para duas cadeias com
    # os mesmos números), não inventa gabarito: Curadoria decide.
    comments: dict[tuple[int, int], dict] = {}
    comment_starts: list[int] = []
    if pattern is Q_KW:
        chain_numbers = [{c[1] for c in ch} for ch in ordered]
        def _parece_comentario(ch):
            # maioria dos blocos com gabarito ou texto de comentário:
            # cadeia de menções "QUESTÃO n" no meio do texto não cola
            bons = 0
            for k, (idx, _n, _sep, rest) in enumerate(ch):
                end = ch[k + 1][0] if k + 1 < len(ch) else min(len(lines), idx + 12)
                joined = " ".join(l for l in lines[idx + 1:end] if l and l != PART)
                if HEADER_ANSWER.search(rest) or ANSWER_INLINE.search(joined[:80]) \
                        or len(joined) >= 40:
                    bons += 1
            return bons * 2 >= len(ch)

        cand = [ch for ch in sorted(rejected, key=lambda ch: ch[0][0])
                if len(ch) >= 3 and ch[0][0] > ordered[0][0][0]
                and _parece_comentario(ch)]
        assigned: dict[int, list] = {}
        tail = []
        for ch in cand:
            before = [i for i, ach in enumerate(ordered) if ach[0][0] < ch[0][0]]
            after = [i for i, ach in enumerate(ordered) if ach[0][0] > ch[0][0]]
            if before and after and before[-1] not in assigned:
                assigned[before[-1]] = ch  # intercalado: é da seção anterior
            else:
                tail.append(ch)
        free = [i for i in range(len(ordered)) if i not in assigned]
        if len(tail) == len(free):
            assigned.update(zip(free, tail))
        elif tail and len(free) == 1:
            assigned[free[0]] = tail[0]
        elif tail:
            # menos seções de comentários que cadeias livres: só liga
            # quando os números casam com uma única cadeia livre
            for ch in tail:
                nums = {c[1] for c in ch}
                fits = [i for i in free if i not in assigned
                        and len(nums & chain_numbers[i]) >= max(2, len(nums) * 2 // 3)
                        and not any(len(nums & chain_numbers[j]) >= max(2, len(nums) * 2 // 3)
                                    for j in free if j != i)]
                if len(fits) == 1:
                    assigned[fits[0]] = ch
        # toda seção de comentários candidata é fronteira, mesmo a
        # ambígua sem pareamento: senão ela vaza no bloco da última
        # questão (gabarito/comentário colados nela)
        comment_starts = [c[0] for ch in cand for c in ch]
        all_starts = sorted({s[0] for s in starts} | set(comment_starts))
        for chain_no, ch in assigned.items():
            nums = {c[1] for c in ch}
            if len(nums & chain_numbers[chain_no]) < max(2, len(nums) * 2 // 3):
                continue  # números não casam com a cadeia: não é dela
            for idx, number, _sep, rest in ch:
                end = next((b for b in all_starts if b > idx), len(lines))
                blk = [l for l in lines[idx + 1:end] if l and l != PART]
                joined = " ".join(blk)
                hm = HEADER_ANSWER.search(rest)
                fonte_hm = rest
                if not hm:
                    hm = ANSWER_INLINE.search(joined[:80])
                    fonte_hm = joined[:80]
                # S-417: duplo na secao de comentarios tambem nao
                # grava a primeira letra
                valor_hm = _inline_value(hm)
                if hm and _dual_apos(fonte_hm, hm.end(), valor_hm):
                    valor_hm = None
                expl = joined
                am = ANSWER_INLINE.match(expl)
                if am:
                    expl = expl[_dual_apos(expl, am.end(),
                                           _inline_value(am))
                                or am.end():]
                comments.setdefault((chain_no, number),
                                    {"correct": valor_hm,
                                     "explanation": expl.lstrip(" .:-–—").strip()})
                comment_starts.append(idx)
    boundaries = sorted({s[0] for s in starts} | set(comment_starts) | ({gab_idx} if gab_idx < len(lines) else set()))

    numbers = [s[1] for s in starts]
    unique_numbers = len(numbers) == len(set(numbers))
    _texto_matriz = "\n".join(lines)
    matrix: dict[int, str] = {}
    if unique_numbers:
        _conflitos_matriz: set[int] = set()
        for m in MATRIX.finditer(_texto_matriz):
            # S-417: "Q1: B ou C" nao grava so o B; S-440:
            # "Q1: B Q1: C" idem (conflito fora, nao a ultima)
            if not _dual_apos(_texto_matriz, m.end(),
                              m.group(2).upper()):
                _grava_sem_conflito(matrix, _conflitos_matriz,
                                    int(m.group(1)), m.group(2).upper())
    table = _gabarito_tables(lines, starts[0][0]) if unique_numbers and not matrix else {}
    if unique_numbers and not matrix and not table:
        table = _gabarito_table_loose(lines, starts[-1][0])  # tabela no fim sem o título "Gabarito"
    # S-379: corta a tabela sem titulo do bloco da ultima questao
    # (nao vaza na alternativa E) e aplica colunas/vertical, que o
    # _gabarito_table_loose nao lia. Inline/titulo/matriz mandam:
    # a regiao so preenche quando nao ha outra fonte.
    if unique_numbers:
        _opts_idx = [k for k in range(starts[-1][0], len(lines))
                     if OPT_START.match(lines[k])]
        if len(_opts_idx) >= 2:
            _cut, _region = _trailing_loose_table(
                lines, _opts_idx[1], set(numbers))
            if _cut is not None:
                boundaries = sorted(set(boundaries) | {_cut})
                if not table and not matrix:
                    table = _region

    # S-350: texto-base compartilhado antes das questoes que ele
    # referencia. Sem isto o texto sumia (preambulo descartado) ou
    # vazava na ultima alternativa da questao anterior (meio da
    # prova). So vale com a proxima questao logo depois do texto,
    # sem alternativa/gabarito/comentario entre cabecalho e ela, e
    # com o numero dela dentro do intervalo declarado.
    base_por_start: dict[int, str] = {}
    base_headers: set[int] = set()
    base_linhas: set[int] = set()
    _start_idx = [s[0] for s in starts]
    for i, line in enumerate(lines):
        if i in _start_idx or not line or line == PART:
            continue
        hdr = _base_header(line)
        if hdr is None:
            continue
        nxt_pos = next((k for k, s in enumerate(starts) if s[0] > i), None)
        if nxt_pos is None:
            continue
        nxt = starts[nxt_pos]
        meio = [l for l in lines[i + 1:nxt[0]] if l and l != PART]
        if any(OPT_START.match(l) or ANSWER_INLINE.match(l)
               or EXPL_START.match(l) or GAB_HEADING.match(l) for l in meio):
            continue  # cabecalho dentro de questao/comentario: nao e base
        lo, hi = hdr
        if lo is not None and not lo <= nxt[1] <= hi:
            continue
        # texto na mesma linha do cabecalho, apos os dois-pontos
        cauda = line.split(":", 1)[1].strip() if ":" in line else ""
        partes = ([cauda] if len(cauda) >= 20 else []) + meio
        base = " ".join(partes).strip()[:10000]
        if len(base) < 20:
            continue
        if lo is not None:
            alvos = []
            for s in starts[nxt_pos:]:
                if chain_of.get(s[0], 0) != chain_of.get(nxt[0], 0) \
                        or not lo <= s[1] <= hi:
                    break
                alvos.append(s)
        else:
            alvos = [nxt]
            for s in starts[nxt_pos + 1:nxt_pos + 6]:
                if chain_of.get(s[0], 0) != chain_of.get(nxt[0], 0):
                    break
                trecho = " ".join([s[3]] + lines[s[0] + 1:s[0] + 4])
                if not _REF_TEXTO.search(trecho):
                    break
                alvos.append(s)
        for s in alvos:
            base_por_start.setdefault(s[0], base)
        base_headers.add(i)
        base_linhas.update(range(i, nxt[0]))

    subject, topic = "Não classificada", "Não classificado"
    for j, line in enumerate(lines[:starts[0][0]]):
        if j in base_linhas:
            continue  # texto-base nao vira disciplina
        if _is_heading(line) and not is_label_lixo(line):  # título de simulado/duração não vira disciplina
            subject = topic = line.title()

    questions = []
    for idx, number, sep, first in starts:
        end = next((b for b in boundaries if b > idx), len(lines))
        # S-350: cabecalho de texto-base dentro do bloco e da proxima
        # questao; corta aqui para nao vazar na ultima alternativa.
        corte = next((h for h in sorted(base_headers) if idx < h < end), None)
        if corte is not None:
            end = corte
        header_correct = None  # S-625: "(Gabarito: B)" na cabeca
        _hm = _HEADER_GAB_START.match(first or "")
        if _hm:
            header_correct = _answer_value(_hm.group(1))
            first = first[_hm.end():]
        raw = ([first] if first else []) + lines[idx + 1:end]
        cabecalho = _cabecalho_disciplina_assunto(sep, first)
        if cabecalho:
            # "QUESTÃO 001 | Disciplina - Tópico" e o PDF do catálogo
            # "Questão 1 - Disciplina - Assunto": o cabeçalho NÃO entra
            # no enunciado; disciplina e assunto vão para os campos.
            subject, topic = cabecalho
            raw = raw[1:]
            # assunto quebrou a linha no conector ("... Jurídicos e" /
            # "Institucionais"): a continuação curta completa o tópico
            _prox = next((x for x in raw if x), "")
            _frag = bool(_prox) and len(_prox) <= 40 and not OPT_START.match(_prox) \
                and not re.search(r"[.?:;]$", _prox) \
                and bool(re.match(r"(?:[a-zà-ÿ]|\([A-Z]{2,}\))", _prox))
            if _frag or re.search(r"\s(e|de|da|do|das|dos|em|a)$", topic, re.IGNORECASE):
                j = 0
                while j < len(raw) and not raw[j]:
                    j += 1
                if j < len(raw) and 0 < len(raw[j]) <= 40 \
                        and not OPT_START.match(raw[j]) \
                        and not re.search(r"[.?:;]$", raw[j]):
                    topic = f"{topic} {raw[j]}"
                    raw = raw[:j] + raw[j + 1:]

        stmt, opts, expl = [], {}, []
        cur, want = "stmt", 0
        trailing_heading = None
        inline = None
        destaques: list[str] = []
        for pos, line in enumerate(raw):
            if line == PART:
                break
            if not line:
                continue
            if _is_heading(line) and is_label_lixo(line):
                continue  # cabeçalho/rodapé do PDF no meio da questão: descarta
            em = EXPL_START.match(line)
            if em and (opts or stmt):
                cur = "expl"
                if em.group(1):
                    expl.append(em.group(1))
                continue
            if ANSWER_NULL.match(line) and len(line) < 60:
                continue  # questão anulada / sem gabarito
            am = ANSWER_INLINE.match(line)
            if am and len(line) < 80 and cur != "expl" and (opts or len(" ".join(stmt)) > 30):
                # S-417: duplo nao grava a primeira letra nem vaza
                # o "ou C" para o comentario
                fim_duplo = _dual_apos(line, am.end(), _inline_value(am))
                if not fim_duplo:
                    inline = inline or _inline_value(am)
                rest_line = line[fim_duplo or am.end():].lstrip(" .:-–—)").strip()
                if rest_line:
                    cur = "expl"
                    expl.append(rest_line)
                continue
            om = OPT_START.match(line)
            letra = om.group(1).upper() if om else ""
            # S-356: marcador faltando no meio (A, C, D, E sem o B):
            # aceita a letra pulada e deixa a faltante vazia -- a
            # questao sobrevive sinalizada para a Curadoria
            # ("alternativas faltando: B"), sem inventar alternativa
            # nem gabarito. So com A ja capturada e a sequencia
            # continuando depois do pulo (proximo marcador e a letra
            # seguinte, ou nao ha outro): referencia interna no texto
            # da alternativa ("C) alinea..." seguida do B real) nao
            # desloca as alternativas de verdade.
            if cur != "expl" and om and want >= 1 and letra not in opts \
                    and LETTERS.index(letra) > want:
                prox = next((OPT_START.match(l).group(1).upper()
                             for l in raw[pos + 1:]
                             if l and OPT_START.match(l)), None)
                if prox is None or prox == chr(ord(letra) + 1):
                    want = LETTERS.index(letra)
            if cur != "expl" and om and want < 5 and letra == LETTERS[want]:
                cur = LETTERS[want]
                texto_opt = om.group(2).strip()
                # gabarito destacado no próprio arquivo: "C) ✓ texto", "C) texto (correta)", "C) texto**"
                # S-355: destaque em varias alternativas e formatacao
                # (negrito em todas), nao gabarito: so vale se unico,
                # e gabarito explicito do arquivo manda sobre ele.
                # S-624: emoji ✅ idem ao ✓/✔/☑ ("B) ✅ texto",
                # "B) texto ✅"); unico vira gabarito, em varias
                # segue formatacao (S-355).
                if re.match(r"^[✓✔☑✅]\s*", texto_opt) or re.search(r"[✓✔✅]\s*$|\(\s*correta\s*\)\s*$|\[\s*correta\s*\]\s*$", texto_opt, re.IGNORECASE):
                    destaques.append(cur)
                    texto_opt = re.sub(r"^[✓✔☑✅]\s*|[✓✔✅]\s*$|\(\s*correta\s*\)\s*$|\[\s*correta\s*\]\s*$", "", texto_opt, flags=re.IGNORECASE).strip()
                opts[cur] = [texto_opt.rstrip("*").strip()]
                want += 1
                continue
            if cur == "stmt":
                stmt.append(line)
            elif cur == "expl":
                expl.append(line)
            elif _is_heading(line) and want >= 2:
                if disciplina_do_rotulo(line):  # só vira disciplina se for uma matéria de verdade
                    trailing_heading = line.title()
            else:
                opts[cur].append(line)

        statement = " ".join(stmt).strip()
        # S-350: texto-base compartilhado acompanha o enunciado
        _base = base_por_start.get(idx)
        if _base and _base not in statement:
            statement = f"{_base}\n\n{statement}" if statement else _base
        explanation = " ".join(expl).strip()
        if explanation:
            am = ANSWER_INLINE.match(explanation)
            if am:
                fim_duplo = _dual_apos(explanation, am.end(),
                                       _inline_value(am))
                if not fim_duplo:
                    inline = inline or _inline_value(am)
                explanation = explanation[fim_duplo or am.end():].lstrip(" .:-–—").strip()
        # S-355: destaque unico vira gabarito so sem gabarito explicito
        if not inline and len(set(destaques)) == 1:
            inline = destaques[0]
        chain_no = chain_of.get(idx, 0)
        c = comments.get((chain_no, number), {})
        # S-325: gabarito inline explicito da propria questao manda
        # sobre tabela (associacao de colunas nao sobrescreve).
        correct = c.get("correct") or matrix.get(number) or inline or header_correct or table.get(number)  # S-625
        explanation = c.get("explanation") or explanation

        options = {L: " ".join(opts.get(L, [])).strip() for L in LETTERS}
        n_opts = sum(1 for v in options.values() if v)
        if n_opts < 2:
            # Certo/Errado: enunciado sem alternativas e gabarito C/E/Certo/Errado
            ce = {"C": "CERTO", "E": "ERRADO"}.get(correct or "", correct)
            if ce in ("CERTO", "ERRADO") and len(statement) >= 20:
                options = {"A": "Certo", "B": "Errado", "C": "", "D": "", "E": ""}
                correct = "A" if ce == "CERTO" else "B"
            else:
                if trailing_heading:
                    subject = topic = trailing_heading
                continue
        elif eh_certo_errado(options):
            # S-310: A) Certo / B) Errado explicitas — gabarito por
            # extenso ou C/E (Certo/Errado) mapeia p/ A/B; antes
            # CERTO/ERRADO era zerado e C/E apontava p/ alternativa
            # vazia e tambem zerava. Sem gabarito no arquivo, segue
            # None (nao inventa); A/B ja sao as letras certas.
            correct = {"CERTO": "A", "ERRADO": "B",
                       "C": "A", "E": "B"}.get(correct or "", correct)
        elif correct in ("CERTO", "ERRADO"):
            correct = None
        if not statement:
            continue
        if correct and not options.get(correct):
            correct = None  # gabarito aponta para alternativa que não existe

        law = LAW_RE.search(explanation)
        questions.append({
            "number": number,
            "subject": subject[:120],
            "topic": topic[:160],
            "statement": statement,
            "options": options,
            "correct": correct,
            "explanation": explanation,
            "legal_basis": law.group(0).strip() if law else "",
        })
        if trailing_heading:
            subject = topic = trailing_heading

    return {
        "questions": questions,
        "found": len(questions),
        "with_answer": sum(1 for q in questions if q["correct"]),
        "with_explanation": sum(1 for q in questions if q["explanation"]),
    }
