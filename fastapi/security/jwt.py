from datetime import datetime, timedelta, timezone
import jwt
from jwt.exceptions import InvalidTokenError
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
import os

# [CORREÇÃO TP2/Q4]: o segredo não tem valor padrão no código. Se CHAVE_SECRETA não
# estiver definida (ou for curta), a API se recusa a subir, em vez de assinar tokens
# com uma chave conhecida.
SECRET_KEY = os.getenv("CHAVE_SECRETA")
if not SECRET_KEY or len(SECRET_KEY) < 32:
    raise RuntimeError(
        "Defina a variável de ambiente CHAVE_SECRETA com pelo menos 32 caracteres aleatórios"
    )
ALGORITHM = "HS256"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def gerar_token(username: str):
    expiracao = datetime.now(timezone.utc) + timedelta(minutes=30)

    dados = {
        "sub": username,
        "exp": expiracao
    }

    token = jwt.encode(
        dados,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return token


def validar_token_jwt(token: str = Depends(oauth2_scheme)):

    erro = HTTPException(
        status_code=401,
        detail="Token inválido ou expirado",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        username = payload.get("sub")

        if not username:
            raise erro

        return username

    except InvalidTokenError:
        raise erro