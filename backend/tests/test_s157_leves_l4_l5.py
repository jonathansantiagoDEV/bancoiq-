"""S-157 (reauditoria leves L4+L5).

L4: resposta do Supabase fora do schema (json quebrado, info nao-dict,
app_metadata/user_metadata nao-dict, email nao-texto) virava 500
generico no login Google. Agora json quebrado/nao-dict = 503 honesto
(mesmo da falha de rede) e campo fora do tipo e tratado como ausente
(401 do provider/e-mail), nunca 500.
L5: corrida de cadastro simultaneo com o mesmo e-mail estourava
IntegrityError sem tratamento (500). Registrar agora responde 409
igual ao duplicado comum; Google entra na conta que venceu a corrida,
preservando o vinculo P0.1 se a vencedora for conta de senha nao
verificada.
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
_tmp = tempfile.mkdtemp(prefix="bancoiq-s157-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/teste.db"
os.environ["SEED_ACERVO"] = "false"
os.environ["BANCOIQ_BOOT_SYNC"] = "1"
os.environ["SUPABASE_URL"] = "https://fake.supabase.co"
os.environ["SUPABASE_ANON_KEY"] = "chave-falsa-de-teste"

import httpx  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

from app import main  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.schemas import RegistrarIn  # noqa: E402


class _Resp:
    status_code = 200

    def __init__(self, payload=None, quebrado=False):
        self._payload = payload
        self._quebrado = quebrado

    def json(self):
        if self._quebrado:
            raise ValueError("json quebrado")
        return self._payload


def _google_resp(resp):
    httpx.get = lambda *a, **k: resp


def _info(**kw):
    base = {"email": "pessoa@gmail.com",
            "email_confirmed_at": "2026-12-17T12:00:00Z",
            "app_metadata": {"provider": "google"},
            "identities": [{"provider": "google"}],
            "user_metadata": {"full_name": "Pessoa Teste"}}
    base.update(kw)
    return base


def test_l4_supabase_fora_do_schema_nao_e_500():
    c = TestClient(app, raise_server_exceptions=False)
    casos_503 = [_Resp(quebrado=True), _Resp(["lista"]), _Resp("texto"),
                 _Resp(None), _Resp(42)]
    for resp in casos_503:
        _google_resp(resp)
        r = c.post("/auth/supabase-google", json={"access_token": "t"})
        assert r.status_code == 503, (resp._payload, r.status_code, r.text)
    # campo fora do tipo = ausente, recusa normal (401), nunca 500
    for info in (_info(email=123), _info(email=["a@b.com"]),
                 _info(app_metadata="google", identities="google"),
                 _info(app_metadata=None, identities=None)):
        _google_resp(_Resp(info))
        r = c.post("/auth/supabase-google", json={"access_token": "t"})
        assert r.status_code == 401, (info, r.status_code, r.text)
    # user_metadata fora do tipo nao derruba login legitimo
    _google_resp(_Resp(_info(user_metadata="Pessoa")))
    r = c.post("/auth/supabase-google", json={"access_token": "t"})
    assert r.status_code == 200, r.text


class _QueryFalsa:
    def __init__(self, resultados):
        self._resultados = resultados

    def filter_by(self, **kw):
        return self

    def first(self):
        return self._resultados.pop(0) if self._resultados else None


class _DbCorrida:
    """1a consulta nao acha (corrida), commit estoura unicidade,
    2a consulta acha a conta que venceu."""

    def __init__(self, vencedor):
        self._resultados = [None, vencedor]
        self.rollbacks = 0

    def query(self, *a):
        return _QueryFalsa(self._resultados)

    def add(self, obj):
        pass

    def commit(self):
        raise IntegrityError("INSERT", {}, Exception("unique"))

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, obj):
        pass


def _request():
    return SimpleNamespace(headers={},
                           client=SimpleNamespace(host="127.0.0.1"))


def test_l5_registrar_corrida_vira_409():
    vencedor = User(email="corrida@gmail.com", name="Vencedor",
                    password_hash="x")
    db = _DbCorrida(vencedor)
    try:
        main.registrar(RegistrarIn(email="corrida@gmail.com",
                                   senha="senha-valida-1", nome="Perdedor"),
                       _request(), db=db)
    except HTTPException as exc:
        assert exc.status_code == 409, exc.detail
    else:
        raise AssertionError("corrida de cadastro nao virou 409")
    assert db.rollbacks == 1


def test_l5_google_corrida_entra_na_conta_vencedora():
    from datetime import datetime
    vencedor = User(id=7, email="pessoa@gmail.com", name="Pessoa",
                    password_hash="x", email_verificado=True,
                    created_at=datetime.utcnow())
    db = _DbCorrida(vencedor)
    _google_resp(_Resp(_info()))
    original = main.auth_svc.criar_sessao
    main.auth_svc.criar_sessao = lambda db_, user: (
        "token-teste", datetime.utcnow())
    try:
        out = main.entrar_supabase_google(
            main._SupabaseGoogleIn(access_token="t"), _request(), db=db)
    finally:
        main.auth_svc.criar_sessao = original
    assert out.usuario.id == 7
    assert db.rollbacks == 1


def test_l5_google_corrida_conta_senha_nao_verificada_pede_vinculo():
    from datetime import datetime
    vencedor = User(id=8, email="pessoa@gmail.com", name="Estranho",
                    password_hash="hash-de-outra-senha",
                    email_verificado=False,
                    created_at=datetime.utcnow())
    db = _DbCorrida(vencedor)
    _google_resp(_Resp(_info()))
    try:
        main.entrar_supabase_google(
            main._SupabaseGoogleIn(access_token="t"), _request(), db=db)
    except HTTPException as exc:
        assert exc.status_code == 409, exc.detail
        assert str(exc.detail).startswith("VINCULAR:"), exc.detail
    else:
        raise AssertionError("Google caiu na conta de senha sem vinculo")
    assert db.rollbacks == 1
