"""Rodador único dos testes do backend (auditoria item 3).

Um comando roda tudo, de qualquer diretório:

    python backend/tests/run_all.py            # todos
    python backend/tests/run_all.py p03 admin  # só os que casam o filtro
    cd backend && python tests/run_all.py

Cada arquivo roda em subprocesso isolado (os testes criam SQLite
temporário e mexem em variáveis de ambiente na importação; no mesmo
processo um contaminaria o outro), com PYTHONPATH apontando para
backend/ e ambiente limpo: DATABASE_URL temporário por arquivo,
SEED_ACERVO=false, boot síncrono, sem keep-alive e sem chaves de IA /
ADMIN_EMAILS herdadas da máquina de quem roda (teste não pode depender
do ambiente de produção nem gastar cota). Convenção dos arquivos:
script com main() no guard __main__, OU funções test_* (chamadas aqui,
com shim de monkeypatch — pytest não é dependência do projeto).
Sai com código 1 se qualquer arquivo falhar; nunca finge verde.
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent

_BOOTSTRAP = r"""
import inspect
import runpy
import sys

class _MonkeyPatch:
    def __init__(self):
        self._undo = []
    def setattr(self, obj, name, value):
        self._undo.append((obj, name, getattr(obj, name)))
        setattr(obj, name, value)
    def setenv(self, name, value):
        import os
        self._undo.append((os.environ, name, os.environ.get(name)))
        os.environ[name] = value
    def undo(self):
        for obj, name, antigo in reversed(self._undo):
            if isinstance(obj, dict) or hasattr(obj, "pop"):
                if antigo is None:
                    obj.pop(name, None)
                else:
                    obj[name] = antigo
            else:
                setattr(obj, name, antigo)

arquivo = sys.argv[1]
sys.argv = [arquivo]
ns = runpy.run_path(arquivo, run_name="__main__")
for nome, fn in list(ns.items()):
    if not (nome.startswith("test_") and callable(fn)
            and getattr(fn, "__module__", None) == "__main__"):
        continue
    params = list(inspect.signature(fn).parameters)
    if params == []:
        fn()
    elif params == ["monkeypatch"]:
        mp = _MonkeyPatch()
        try:
            fn(mp)
        finally:
            mp.undo()
    else:
        raise SystemExit(f"{nome}: fixture não suportada pelo rodador: {params}")
    print(f"  {nome} OK")
"""


def _ambiente(tmp: Path) -> dict:
    env = dict(os.environ)
    # nada de produção/máquina do dev vazando para o teste
    for chave in list(env):
        if chave in ("ADMIN_EMAILS", "DATABASE_URL", "SUPABASE_URL",
                     "SUPABASE_ANON_KEY", "SMTP_HOST", "SMTP_USER",
                     "SMTP_PASSWORD", "SMTP_FROM") or chave.endswith("_API_KEY"):
            env.pop(chave, None)
    env.update({
        "PYTHONPATH": str(BACKEND_DIR) + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""),
        "DATABASE_URL": f"sqlite:///{tmp}/teste.db",
        "SEED_ACERVO": "false",
        "BANCOIQ_BOOT_SYNC": "1",
        "BANCOIQ_KEEPALIVE": "0",
        "UPLOAD_DIR": str(tmp / "uploads"),
        "PYTHONDONTWRITEBYTECODE": "1",
    })
    return env


def main(argv: list[str]) -> int:
    filtros = [a for a in argv if not a.startswith("--")]
    timeout = 600
    for a in argv:
        if a.startswith("--timeout="):
            timeout = int(a.split("=", 1)[1])
    arquivos = sorted(TESTS_DIR.glob("test_*.py"))
    if filtros:
        arquivos = [f for f in arquivos
                    if any(filtro in f.name for filtro in filtros)]
    if not arquivos:
        print("Nenhum teste casou o filtro.")
        return 2
    falhas = []
    for arquivo in arquivos:
        inicio = time.time()
        with tempfile.TemporaryDirectory(prefix="editalize-testes-") as td:
            try:
                proc = subprocess.run(
                    [sys.executable, "-c", _BOOTSTRAP, str(arquivo)],
                    cwd=BACKEND_DIR, env=_ambiente(Path(td)),
                    capture_output=True, text=True, timeout=timeout)
                saida, codigo = proc.stdout + proc.stderr, proc.returncode
                ultima_ok = [l for l in proc.stdout.strip().splitlines() if l.strip()]
            except subprocess.TimeoutExpired as exc:
                saida = (exc.stdout or b"").decode(errors="replace") if isinstance(
                    exc.stdout, bytes) else (exc.stdout or "")
                saida += f"\nTIMEOUT após {timeout}s"
                codigo = 124
                ultima_ok = []
        duracao = time.time() - inicio
        if codigo == 0:
            print(f"PASS {arquivo.name} ({duracao:.1f}s)"
                  + (f" — {ultima_ok[-1].strip()}" if ultima_ok else ""))
        else:
            falhas.append(arquivo.name)
            print(f"FAIL {arquivo.name} ({duracao:.1f}s, exit {codigo})")
            for linha in saida.strip().splitlines()[-40:]:
                print(f"    {linha}")
    print(f"\n{len(arquivos) - len(falhas)}/{len(arquivos)} arquivos OK"
          + (f"; falharam: {', '.join(falhas)}" if falhas else ""))
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
