"""Gabarito em arquivo separado: simulado_dpe.pdf + simulado_dpe_gabarito.pdf.

Funciona em qualquer ordem de envio: se o gabarito chega antes, ele fica guardado
no acervo e é aplicado quando o arquivo de questões chegar (e vice-versa).
Nomes aceitos: "X_gabarito", "X - gabarito", "X gabarito oficial", "gabarito_X",
"X_respostas" (sem diferença de acento, maiúsculas, espaço, hífen ou _).
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .curadoria import eh_certo_errado
from .parsing import ANS_TOKEN, GAB_HEADING, TIPO_HEADING, _answer_value, _clean, _column_pairs, _gabarito_tables, _grava_sem_conflito, _pares_gabarito_densos

# S-354: "_comentado" tambem e qualificador do gabarito
# ("simulado_gabarito_comentado" pareia com "simulado"), inclusive
# encadeado ("_oficial_comentado"). Sem gabarito/respostas no nome
# ("simulado_comentado") continua nao sendo arquivo de gabarito.
# S-375: "_tipo1"/"_tipo_1" idem ("prova_gabarito_tipo_1" pareia
# com "prova"); sem gabarito/respostas ("prova_tipo1") nao pareia.
# S-383: "gabarito2"/"gabarito_v2"/"gabarito_2" idem (versao do
# gabarito); "_v2" sem gabarito/respostas ("prova_v2") nao pareia
# e a versao da prova ("prova_v2_gabarito") fica na base.
# S-444: plural do qualificador ("respostas_oficiais",
# "respostas_definitivas") e digito grudado nele
# ("gabarito_definitivo2", "gabarito_oficial2") idem; sem
# gabarito/respostas ("prova_oficial") continua nao pareando.
# S-518: "chave_de_respostas" idem (o titulo "chave de respostas"
# ja era cabeca no texto); sem isso pareava com base errada
# ("prova_chave_de") ou nao pareava. "chave" sozinha nao pareia.
# S-530: abreviatura "gab" idem ("prova_gab", "gab_prova", pelado
# "gab"), como "Gab.: C" no texto (S-481) e a coluna "gab" do
# CSV; sem ela o gabarito era lido como questoes e nunca aplicado.
# S-603: "_extraoficial"/"_completo"/"_atualizado"/"_da_banca"
# idem; sem eles nao pareava (o pelado pareava com base errada).
# S-541: qualificador "da_prova"/"das_questoes" idem
# ("prova_gabarito_da_prova", pelado "gabarito_da_prova"), como o
# titulo "GABARITO DA PROVA" no texto; sem gabarito/respostas
# ("prova_da_prova") continua nao pareando.
# S-627: "_revisado"/"_retificado"/"_corrigido" idem (gabarito
# republicado apos revisao/retificacao); sem eles nao pareava e
# o pelado pareava com base errada ("revisado"). Sem
# gabarito/respostas ("prova_revisado") continua nao pareando.
# S-650: "_apos_recursos"/"_pos_recursos" idem (gabarito apos o
# julgamento dos recursos); sem eles nao pareava e o pelado
# pareava com base errada ("apos_recursos").
# S-662: "_apos_julgamento_dos_recursos"/"_apos_os_recursos"
# idem; sem eles nao pareava e o pelado pareava com base
# errada ("apos_julgamento_dos_recursos").
# S-674: "_da_banca_examinadora" idem; sem ele nao pareava e o
# pelado pareava com base errada ("examinadora").
# S-687: "_provisorio"/"_provisorias" idem (sinonimo do
# "_preliminar" ja aceito); sem ele nao pareava e o pelado
# pareava com base errada ("provisorio").
# S-699: "_da_organizadora"/"_da_banca_organizadora"/
# "_da_comissao_organizadora" idem; sem eles nao pareava e o
# pelado pareava com base errada ("da_organizadora").
# S-711: "_divulgado"/"_divulgadas" idem (gabarito
# publicado pela banca); sem ele nao pareava e o pelado
# pareava com base errada ("divulgado").
# S-723: "_publicado"/"_publicadas" idem (sinonimo do
# "_divulgado"); sem ele nao pareava e o pelado pareava
# com base errada ("publicado").
# S-738: "_homologado"/"_homologadas" idem; sem ele nao
# pareava e o pelado pareava com base errada ("homologado").
# S-739: "_nao_oficial" idem (sinonimo do "_extraoficial");
# sem ele nao pareava e o pelado pareava com base errada.
# S-740: "_divulgado_pela_organizadora"/"_publicado_pela_"
# "comissao_examinadora" (e "_pela_banca") idem; sem eles
# nao pareava e o pelado pareava com base errada.
# S-752: "_apos_analise_dos_recursos" (e "_apos_a_analise_",
# "_depois_da_analise_") idem ao "_apos_julgamento_dos_"
# "recursos"; sem ele nao pareava/pareava com base errada.
# S-753: "_republicado"/"_republicadas" idem ao retificado;
# sem ele nao pareava e o pelado pareava com base errada.
# S-762: "_alterado"/"_alteradas" idem; sem ele nao pareava
# e o pelado pareava com base errada ("alterado").
# S-791: "quadro_de_respostas"/"chave_de_correcao" idem; sem
# eles pareava com base errada ("prova_quadro_de") ou nao pareava.
# S-827: "_corretas"/"_correta"/"_correto" idem ("prova_"
# "respostas_corretas"); sem ele nao pareava e o arquivo era
# lido como questoes. Sem gabarito/respostas nao pareia.
# S-839: "folha_de_respostas"/"folha_de_gabarito" idem (titulo
# de tabela ja aceito); sem ele pareava com base errada
# ("prova_folha_de"). Sem respostas/gabarito nao pareia.
KEY_WORDS = (r"(?:quadro_de_respostas|chave_de_correcao|"
             r"folha_de_(?:gabaritos?|respostas?)|"
             r"(?:chave_(?:de_)?)?(?:gabaritos?|respostas?|gab)\d*)"
             r"(?:_(?:corret[oa]s?|extraoficia(?:l|is)|nao_oficia(?:l|is)|homologad[oa]s?|complet[oa]s?|atualizad[oa]s?|revisad[oa]s?|retificad[oa]s?|corrigid[oa]s?|republicad[oa]s?|alterad[oa]s?|(?:divulgad[oa]s?|publicad[oa]s?)(?:_pela_(?:banca(?:_(?:examinadora|organizadora))?|organizadora|comissao_(?:examinadora|organizadora)))?|(?:(?:apos|pos)_(?:os_|a_)?|depois_da_)(?:(?:julgamento|analise)_(?:dos|das|de)_)?recursos?|da_banca(?:_(?:examinadora|organizadora))?|da_organizadora|da_comissao_(?:organizadora|examinadora)|oficia(?:l|is)|definitiv[oa]s?|"
             r"preliminar(?:es)?|provisori[oa]s?|fina(?:l|is)|"
             r"comentados?|comentadas?|da_prova|das_questoes|"
             # S-554: tipo em letra ("_tipo_a"/"_tipo_b") idem ao
             # "_tipo_1" (S-375); sem gabarito ("prova_tipo_a")
             # continua nao pareando
             r"tipo_?(?:\d+|[a-z])|v\d+|\d+)\d*)*")


def _norm(name: str) -> str:
    stem = Path(name).stem
    stem = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode().lower()
    stem = re.sub(r"[\s\-\.]+", "_", stem)
    stem = re.sub(r"\(\d+\)$", "", stem)  # "arquivo (1)" do download duplicado
    return re.sub(r"_+", "_", stem).strip("_")


def key_base(name: str) -> str | None:
    """Se o nome é de um arquivo de gabarito, devolve o nome-base das
    questões. S-268: nome pelado ("gabarito.pdf", "respostas.pdf",
    "gabarito_oficial.pdf") é gabarito sem base nomeada e devolve ""
    — antes voltava None (lido como arquivo de questões) ou pareava
    com base "oficial". Quem chama distingue com `is not None`."""
    n = _norm(name)
    if re.fullmatch(KEY_WORDS, n):
        return ""
    m = re.fullmatch(rf"(.+?)_(?:{KEY_WORDS})", n) or re.fullmatch(rf"(?:{KEY_WORDS})_(.+)", n)
    return m.group(1) if m else None


def base_name(name: str) -> str:
    return _norm(name)


def extract_key(text: str) -> dict[int, str]:
    """Lê "1-B 2-C", "01. A", "Questão 3: E", tabela em colunas, "1 C 2 E" (Certo/Errado)…"""
    lines = _clean(text or "")
    key: dict[int, str] = {}
    # 1) com título GABARITO (o parser já sabe ler)
    key.update(_gabarito_tables(lines, 0))
    # S-341: Tipo 1 + Tipo 2 no mesmo arquivo — vale so a
    # concordancia de _gabarito_tables; o preenchimento solto
    # abaixo recolocaria o primeiro tipo em silencio.
    tipos = {m.group(1) for l in lines
             if (m := GAB_HEADING.match(l) or TIPO_HEADING.match(l))
             and m.group(1)}
    if len(tipos) > 1:
        return {n: v for n, v in key.items() if v != "X"}
    # 2) o arquivo inteiro é o gabarito: não precisa de título
    # S-257: mesmo criterio denso do parser — frase com numero e
    # artigo/conjuncao nao inventa gabarito no arquivo separado.
    loose = _pares_gabarito_densos(
        [l for l in lines if not GAB_HEADING.match(l)])
    # tabela em colunas sem título ("Questão 1 2 3" / "Gabarito A C E"): tira o rótulo das linhas
    bare = [re.sub(r"^(?:quest\w*|ite(?:m|ns)|n[º°o]\.?|q|gabarito|gab\.?|resposta\w*|resp\.?)\s*[:|]?\s*", "", l, flags=re.IGNORECASE) for l in lines]  # S-372; S-578: "Item 1 2 3"
    cols = _column_pairs(bare)
    conflitos: set[int] = set()  # S-440
    for cand in (cols, loose):
        if len(cand) > len(key) * 0.5:
            for n, v in cand.items():
                # representacao que discorda da tabela titulada
                # nao vence em silencio: numero sai (Curadoria)
                _grava_sem_conflito(key, conflitos, n, v)
    if not key:
        # S-504: arquivo so de letras soltas em ordem ("B C D A E",
        # uma por linha ou por virgula) — o arquivo ja e gabarito
        # pelo nome, a ordem e a numeracao 1..n e X (anulada)
        # ocupa a posicao. So o arquivo inteiro (fora o titulo)
        # feito de maiusculas A-E/X: prosa nao inventa gabarito.
        # S-763: CANCELADA idem (sinonimo de anulada).
        # S-566: ANULADA/NULA por extenso na sequencia idem ao X
        # (como ja valia na tabela em colunas, S-441); sem ela o
        # arquivo inteiro devolvia {}.
        corpo = [l for l in lines if l and not GAB_HEADING.match(l)]
        # S-615: titulo na mesma linha das letras ("Gabarito:
        # B C D A E") idem ao titulo na linha anterior; sem
        # tirar o titulo, a sequencia inteira devolvia {}.
        # Prosa/minuscula apos o titulo seguem barradas pelo
        # arquivo-inteiro abaixo.
        # S-626: "Chave de respostas:"/"Gab.:"/"Gabarito da
        # questao:" na mesma linha idem (titulos ja reconhecidos
        # no nome do arquivo S-518, na cabeca S-481 e no
        # qualificador inline S-565); sem tirar, devolvia {}.
        corpo = [re.sub(
            r"^(?:quadro\s+de\s+respostas|chave\s+de\s+(?:respostas?|corre[cç][aã]o)|gabaritos?|respostas?|gab\.?)"
            r"(?:\s+(?:oficia(?:l|is)|n[ãa]o[-\s]oficia(?:l|is)|homologad[oa]s?|"
            r"definitiv[oa]s?|republicad[oa]s?|alterad[oa]s?|preliminar(?:es)?|provis[óo]ri[oa]s?|fina(?:l|is)|"
            r"comentad[oa]s?|atualizad[oa]s?|complet[oa]s?|divulgad[oa]s?(?:\s+pela\s+(?:banca|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|publicad[oa]s?(?:\s+pela\s+(?:banca|organizadora|comiss[ãa]o\s+(?:examinadora|organizadora)))?|"
            # S-674: "Gabarito da banca examinadora: B C D" idem
            # S-699: "Gabarito da organizadora: B C D" idem
            r"extraoficia(?:l|is)|da\s+banca(?:\s+(?:examinadora|organizadora))?|da\s+organizadora|da\s+comiss[ãa]o\s+(?:organizadora|examinadora)|da\s+prova|"
            # S-650: "Gabarito apos recursos: B C D" idem
            # S-662: "Gabarito apos o julgamento dos recursos:
            # B C D" idem
            r"(?:ap[óo]s|p[óo]s|depois\s+d[oa]s?)[-\s]+(?:[oa]s?\s+)?(?:(?:julgamento|an[áa]lise)\s+(?:d[oa]s?|de)\s+)?recursos?|"
            r"da\s+quest[ãa]o|das\s+quest[õo]es))*\s*[:\-–—]\s*",
            "", l, flags=re.IGNORECASE) for l in corpo]
        # S-640: travessao (en/em dash) idem ao hifen do S-601.
        # S-601: hifen/ponto tambem separam a sequencia
        # ("B-C-D-A-E", "B.C.D.A.E"), como virgula/barra ja
        # separavam; maiuscula e arquivo inteiro seguem exigidos.
        tokens = [t for t in re.split(r"[\s,;|/\-.–—]+", " ".join(corpo)) if t]
        if len(tokens) >= 3 and all(
                re.fullmatch(r"[\(\[]?[A-EX][\)\]\.]?|ANULADA|NULA|CANCELADA", t)
                for t in tokens):
            for i, t in enumerate(tokens, start=1):
                if t in ("ANULADA", "NULA", "CANCELADA"):
                    continue
                letra = re.search(r"[A-EX]", t).group(0)
                if letra != "X":
                    key[i] = letra
        elif len(tokens) >= 3:
            # S-591: certo/errado so com as palavras soltas em
            # ordem ("CERTO ERRADO CERTO", "VERDADEIRO FALSO
            # ...") idem as letras soltas; sem isso devolvia {}.
            # So o arquivo inteiro feito dessas palavras (misto
            # letra+palavra e prosa nao inventam gabarito).
            _ce = {"CERTO": "CERTO", "CERTA": "CERTO",
                   "CORRETO": "CERTO", "VERDADEIRO": "CERTO",
                   "ERRADO": "ERRADO", "ERRADA": "ERRADO",
                   "INCORRETO": "ERRADO", "FALSO": "ERRADO"}
            palavras = [t.strip("()[]").rstrip(".").upper()
                        for t in tokens]
            if all(p in _ce or p in ("ANULADA", "NULA", "CANCELADA")
                   for p in palavras):
                for i, p in enumerate(palavras, start=1):
                    if p in _ce:
                        key[i] = _ce[p]
    for n in [n for n, v in key.items() if v == "X"]:
        key.pop(n)  # anulada
    return key


def apply_key(questions, key: dict[int, str]) -> int:
    """Grava o gabarito nas questões pelo número. Retorna quantas foram atualizadas."""
    done = 0
    # S-729: campo legado fora de texto (BLOB/int) vale vazio/
    # ausente naquele campo (padrao S-535/S-655); cru derrubava
    # a aplicacao inteira com TypeError. Numero inteiro vale.
    def _texto(valor) -> str:
        return valor if isinstance(valor, str) else ""

    for q in questions:
        numero = q.source_question_number
        if isinstance(numero, bool):
            continue
        if isinstance(numero, int):
            numero = str(numero)
        try:
            n = int(re.sub(r"\D", "", _texto(numero)))
        except ValueError:
            continue
        ans = key.get(n)
        if not ans:
            continue
        opts = {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d, "E": q.option_e}
        is_ce = eh_certo_errado(opts)  # S-310: "Certo."/"Errado." tambem
        if ans in ("CERTO", "ERRADO") or (is_ce and ans in ("C", "E")):
            cand = "A" if ans in ("CERTO", "C") else "B"
            # S-195: CERTO/ERRADO tambem so grava em alternativa com texto
            letter = cand if _texto(opts.get(cand)).strip() else None
        else:
            letter = ans if _texto(opts.get(ans)).strip() else None
        if letter:
            # S-195: gabarito legado invalido (fora de A-E ou em alternativa
            # vazia) vale ausente; conflito so valido x valido
            bruto = _texto(getattr(q, "correct_option", "")).strip().upper()
            atual = bruto if bruto in opts and _texto(opts.get(bruto)).strip() else ""
            if atual and atual != letter:
                if hasattr(q, "needs_review"):
                    q.needs_review = True
                    motivo = f"gabarito conflitante: arquivo {letter} × acervo {atual}"
                    if motivo not in _texto(q.review_reasons):
                        q.review_reasons = "; ".join([x for x in [_texto(q.review_reasons), motivo] if x])
                continue
            q.correct_option = letter
            q.answer_verified = True
            done += 1
    return done
