import os
import shutil
import sys
from pathlib import Path

import pytest
from sqlmodel import Session, create_engine

from fastapi.testclient import TestClient

# chave só para os testes: a API recusa subir sem CHAVE_SECRETA
os.environ.setdefault(
    "CHAVE_SECRETA", "chave-somente-para-testes-automatizados-0123456789"
)

# permite importar o código da pasta fastapi/
FASTAPI_DIR = Path(__file__).resolve().parents[1] / "fastapi"
sys.path.insert(0, str(FASTAPI_DIR))

from database import DB_PATH, get_session  # noqa: E402
from main import app  # noqa: E402
from security.rate_limit import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def resetar_rate_limit():
    # os contadores de rate limit ficam em memória (10/min em /auth/token,
    # 30/min em /predict e /classify, 60/min em /health); sem o reset,
    # requisições acumuladas entre testes causariam HTTP 429
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture
def client(tmp_path):
    # usa uma cópia do database.db para os testes não alterarem o banco versionado
    banco_teste = tmp_path / "banco_teste.db"
    shutil.copy(DB_PATH, banco_teste)

    engine = create_engine(
        f"sqlite:///{banco_teste}", connect_args={"check_same_thread": False}
    )

    def get_session_teste():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_session_teste

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def obter_headers(client):

    def _obter_headers(username: str, password: str) -> dict:
        resposta = client.post(
            "/auth/token",
            data={"username": username, "password": password},
        )
        assert resposta.status_code == 200
        return {"Authorization": f"Bearer {resposta.json()['access_token']}"}

    return _obter_headers
