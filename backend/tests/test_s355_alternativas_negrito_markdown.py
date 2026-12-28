"""S-355: alternativas com marcador em negrito markdown
("**A)** ..." / "**A.** ...") eram lidas como gabarito destacado
(✓) em TODAS as alternativas e o parser inventava o gabarito A,
ignorando o "Gabarito: C" do arquivo. Marcador em negrito e so
formatacao; destaque de verdade ("**C) texto**" numa so) segue
valendo, e negrito comum no enunciado nao vira alternativa."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.parsing import parse_questions


def _prova(primeira):
    return primeira + """
2. Outra questão normal para formar a cadeia da prova aqui:
A) opcao normal um
B) opcao normal dois
C) opcao normal tres
D) opcao normal quatro
E) opcao normal cinco
Gabarito: A
3. Terceira questão normal para formar a cadeia da prova:
A) opcao tres um
B) opcao tres dois
C) opcao tres tres
D) opcao tres quatro
E) opcao tres cinco
Gabarito: E
"""


def test_marcador_negrito_parentese_nao_inventa_a():
    res = parse_questions(_prova("""1. Qual é a alternativa certa desta questão aqui?
**A)** primeira alternativa em negrito
**B)** segunda alternativa em negrito
**C)** terceira alternativa em negrito
**D)** quarta alternativa em negrito
**E)** quinta alternativa em negrito
Gabarito: C
"""))
    assert res["found"] == 3, res
    q1 = res["questions"][0]
    assert q1["correct"] == "C", q1
    assert q1["options"]["A"] == "primeira alternativa em negrito", q1
    assert q1["options"]["E"] == "quinta alternativa em negrito", q1
    assert all("**" not in v and "✓" not in v for v in q1["options"].values()), q1


def test_marcador_negrito_ponto_nao_inventa_a():
    res = parse_questions(_prova("""1. Qual é a alternativa certa desta questão aqui?
**A.** primeira alternativa em negrito
**B.** segunda alternativa em negrito
**C.** terceira alternativa em negrito
**D.** quarta alternativa em negrito
**E.** quinta alternativa em negrito
Gabarito: D
"""))
    q1 = res["questions"][0]
    assert q1["correct"] == "D", q1
    assert q1["options"]["B"] == "segunda alternativa em negrito", q1


def test_todas_em_negrito_integral_sem_gabarito_nao_inventa():
    res = parse_questions(_prova("""1. Qual é a alternativa certa desta questão aqui?
**A) primeira alternativa em negrito**
**B) segunda alternativa em negrito**
**C) terceira alternativa em negrito**
**D) quarta alternativa em negrito**
**E) quinta alternativa em negrito**
"""))
    q1 = res["questions"][0]
    assert q1["correct"] is None, q1
    assert q1["options"]["A"] == "primeira alternativa em negrito", q1


def test_destaque_unico_segue_sendo_gabarito():
    res = parse_questions(_prova("""1. Qual é a alternativa certa desta questão aqui?
A) primeira alternativa comum
B) segunda alternativa comum
**C) terceira alternativa destacada**
D) quarta alternativa comum
E) quinta alternativa comum
"""))
    q1 = res["questions"][0]
    assert q1["correct"] == "C", q1
    assert q1["options"]["C"] == "terceira alternativa destacada", q1


def test_negrito_comum_no_enunciado_nao_vira_alternativa():
    res = parse_questions(_prova("""1. **Considere** a situação descrita e assinale a correta:
**Atenção:** o prazo mencionado no enunciado é de trinta dias.
A) primeira alternativa comum
B) segunda alternativa comum
C) terceira alternativa comum
D) quarta alternativa comum
E) quinta alternativa comum
Gabarito: B
"""))
    q1 = res["questions"][0]
    assert q1["correct"] == "B", q1
    assert q1["options"]["A"] == "primeira alternativa comum", q1
    assert "trinta dias" in q1["statement"], q1
