"""Testes das correções pedidas pelo professor no feedback do TP2 (Q3, Q4 e Q5)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

FASTAPI_DIR = Path(__file__).resolve().parents[1] / "fastapi"


# --- Q3: limites de tamanho do message em POST /predict ---------------------


def test_predict_rejeita_mensagem_vazia(client, obter_headers):
    resposta = client.post(
        "/predict", json={"message": ""}, headers=obter_headers("jose", "1234")
    )

    assert resposta.status_code == 422


def test_predict_rejeita_mensagem_maior_que_o_limite(client, obter_headers):
    resposta = client.post(
        "/predict",
        json={"message": "a" * 2001},
        headers=obter_headers("jose", "1234"),
    )

    assert resposta.status_code == 422


def test_predict_aceita_mensagem_no_limite(client, obter_headers):
    resposta = client.post(
        "/predict",
        json={"message": "a" * 2000},
        headers=obter_headers("jose", "1234"),
    )

    assert resposta.status_code == 200


# --- Q4: segredo JWT obrigatório, sem valor padrão --------------------------


def _importar_jwt(chave):
    """Importa security.jwt num processo à parte, com ou sem CHAVE_SECRETA."""
    ambiente = {k: v for k, v in os.environ.items() if k != "CHAVE_SECRETA"}
    if chave is not None:
        ambiente["CHAVE_SECRETA"] = chave
    return subprocess.run(
        [sys.executable, "-c", "import security.jwt"],
        cwd=FASTAPI_DIR,
        env=ambiente,
        capture_output=True,
        text=True,
    )


def test_api_nao_sobe_sem_chave_secreta():
    resultado = _importar_jwt(None)

    assert resultado.returncode != 0
    assert "CHAVE_SECRETA" in resultado.stderr


def test_api_nao_sobe_com_chave_curta():
    resultado = _importar_jwt("curta")

    assert resultado.returncode != 0
    assert "CHAVE_SECRETA" in resultado.stderr


def test_api_sobe_com_chave_valida():
    resultado = _importar_jwt("x" * 40)

    assert resultado.returncode == 0


def test_token_assinado_com_a_chave_antiga_do_codigo_e_rejeitado(client):
    import jwt

    token = jwt.encode(
        {"sub": "admin"},
        "chave_secreta_dev_com_mais_de_32_caracteres",  # valor que estava no código
        algorithm="HS256",
    )

    resposta = client.get("/predict/1", headers={"Authorization": f"Bearer {token}"})

    assert resposta.status_code == 401


# --- Q5: headers de segurança também no preflight CORS ----------------------

HEADERS_ESPERADOS = [
    "Strict-Transport-Security",
    "X-Frame-Options",
    "X-Content-Type-Options",
    "Content-Security-Policy",
]


def test_preflight_cors_tem_headers_de_seguranca(client):
    resposta = client.options(
        "/predict",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert resposta.status_code == 200
    assert resposta.headers["access-control-allow-origin"] == "http://localhost:3000"
    for nome in HEADERS_ESPERADOS:
        assert nome in resposta.headers, nome


def test_preflight_de_origem_nao_permitida_continua_recusado(client):
    resposta = client.options(
        "/predict",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert resposta.status_code == 400
    assert "access-control-allow-origin" not in resposta.headers


# --- TP3/Q5 (OWASP ZAP): CSP sem unsafe-inline e SRI em /docs ---------------


def test_docs_csp_nao_permite_unsafe_inline(client):
    resposta = client.get("/docs")

    assert resposta.status_code == 200
    csp = resposta.headers["content-security-policy"]
    assert "'unsafe-inline'" not in csp
    assert "base-uri 'none'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "form-action 'self'" in csp


def test_docs_usa_sri_e_script_externo(client):
    resposta = client.get("/docs")

    assert resposta.status_code == 200
    html = resposta.text
    assert 'integrity="sha384-' in html
    assert 'crossorigin="anonymous"' in html
    assert 'src="/docs/swagger-init.js"' in html
    assert "<script>" not in html


def test_docs_swagger_init_js_disponivel_e_remove_basic_auth(client):
    resposta = client.get("/docs/swagger-init.js")

    assert resposta.status_code == 200
    assert "javascript" in resposta.headers["content-type"]
    assert "SwaggerUIBundle" in resposta.text
    assert "requestInterceptor" in resposta.text
