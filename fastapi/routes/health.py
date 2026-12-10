from security.rate_limit import LIMITE_HEALTH, limiter

from fastapi import APIRouter, Request

health_router = APIRouter(tags=["Monitoramento"])


@health_router.get(
    "/health",
    summary="Verifica a disponibilidade da API",
    responses={
        200: {"description": "API em execução normal"},
        429: {"description": "Limite de requisições excedido"},
    },
)
@limiter.limit(LIMITE_HEALTH)
async def health(request: Request):
    """
    Endpoint público de healthcheck para confirmar que o serviço está ativo.
    """
    return {"status": "ok"}
