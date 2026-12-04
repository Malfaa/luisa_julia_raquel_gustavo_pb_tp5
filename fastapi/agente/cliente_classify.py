import os

import requests

TIMEOUT = 5  # segundos
TIMEOUT_CONSULTA = 10  # segundos para consulta de predição por ID

# o token fica guardado aqui para não fazer login a cada mensagem
# (o /auth/token tem rate limit de 10 por minuto)
_token = None


def _url_api() -> str:
    return os.getenv("URL_API", "http://localhost:8000")


def _obter_token() -> str:
    usuario = os.getenv("AGENTE_USUARIO")
    senha = os.getenv("AGENTE_SENHA")
    if not usuario or not senha:
        raise RuntimeError(
            "Defina as variáveis de ambiente AGENTE_USUARIO e AGENTE_SENHA"
        )

    resposta = requests.post(
        f"{_url_api()}/auth/token",
        data={"username": usuario, "password": senha},
        timeout=TIMEOUT,
    )
    resposta.raise_for_status()
    return resposta.json()["access_token"]


def _post_classify(texto: str) -> requests.Response:
    return requests.post(
        f"{_url_api()}/classify",
        json={"message": texto},
        headers={"Authorization": f"Bearer {_token}"},
        timeout=TIMEOUT,
    )


def classificar_texto(texto: str) -> dict:
    """Chama POST /classify com JWT e devolve {"intent": ..., "probability": ...}."""
    global _token

    if _token is None:
        _token = _obter_token()

    resposta = _post_classify(texto)

    # o token dura 30 minutos, então pode ter expirado no meio da conversa
    if resposta.status_code == 401:
        _token = _obter_token()
        resposta = _post_classify(texto)

    resposta.raise_for_status()
    return resposta.json()


def _get_predict(prediction_id: int) -> requests.Response:
    return requests.get(
        f"{_url_api()}/predict/{prediction_id}",
        headers={"Authorization": f"Bearer {_token}"},
        timeout=TIMEOUT_CONSULTA,
    )


def consultar_predicao(prediction_id: int) -> dict:
    """Chama GET /predict/{prediction_id} com JWT e trata os status HTTP esperados."""
    global _token

    try:
        if _token is None:
            _token = _obter_token()

        resposta = _get_predict(prediction_id)

        if resposta.status_code == 401:
            _token = _obter_token()
            resposta = _get_predict(prediction_id)
    except requests.HTTPError as erro:
        status = erro.response.status_code if erro.response is not None else None
        if status == 401:
            return {
                "status": "unauthorized",
                "status_code": 401,
                "detail": "Falha de autenticação na API (credenciais ou token inválidos).",
            }
        return {
            "status": "error",
            "status_code": status,
            "detail": f"Erro HTTP ao autenticar ou consultar a API: {erro}",
        }
    except requests.RequestException as erro:
        return {
            "status": "error",
            "status_code": None,
            "detail": f"Erro de comunicação com a API: {erro}",
        }
    except RuntimeError as erro:
        return {
            "status": "error",
            "status_code": None,
            "detail": str(erro),
        }

    if resposta.status_code == 200:
        return {
            "status": "ok",
            "status_code": 200,
            "prediction": resposta.json(),
        }
    if resposta.status_code == 404:
        return {
            "status": "not_found",
            "status_code": 404,
            "detail": f"Predição {prediction_id} não encontrada ou pertencente a outro usuário.",
        }
    if resposta.status_code == 403:
        return {
            "status": "forbidden",
            "status_code": 403,
            "detail": f"Acesso negado à predição {prediction_id} (restrição de ownership/BOLA).",
        }
    if resposta.status_code == 401:
        return {
            "status": "unauthorized",
            "status_code": 401,
            "detail": "Falha de autenticação na API (token JWT inválido ou expirado).",
        }

    return {
        "status": "error",
        "status_code": resposta.status_code,
        "detail": f"Resposta inesperada da API (HTTP {resposta.status_code}).",
    }
