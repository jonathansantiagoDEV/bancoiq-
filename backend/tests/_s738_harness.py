import sys, types
# ingestion importa fitz/PIL no topo; os testes de CSV nao usam PDF/imagem
sys.modules.setdefault("fitz", types.ModuleType("fitz"))
try:
    import PIL  # noqa
except ImportError:
    pil = types.ModuleType("PIL")
    for sub in ("Image", "ImageOps", "ImageSequence"):
        m = types.ModuleType("PIL." + sub)
        setattr(pil, sub, m)
        sys.modules["PIL." + sub] = m
    pil.Image.Image = object
    sys.modules["PIL"] = pil

BODY = """Assinale a alternativa correta sobre o tema apresentado no enunciado da questão.
A) primeira alternativa
B) segunda alternativa
C) terceira alternativa
D) quarta alternativa
E) quinta alternativa
"""

def duas_questoes(gab1):
    return (f"QUESTÃO 1. {BODY}{gab1}\n"
            f"QUESTÃO 2. {BODY}Gabarito: A\n")

def tres_questoes(cauda):
    return "".join(f"QUESTÃO {i}. {BODY}" for i in (1, 2, 3)) + cauda

def csv_com_coluna(coluna):
    from backend.app.services.ingestion import _csv_texto
    csv = (f"enunciado;A;B;C;D;E;{coluna}\n"
           "Assinale a correta sobre o tema aqui apresentado?;"
           "um;dois;tres;quatro;cinco;B\n")
    return _csv_texto(csv, ".csv")
