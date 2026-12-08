import os

from routes.auth import router as auth_router
from routes.classify import classify_router
from routes.health import health_router
from routes.predict import predict_router
from security.cors import CONFIG_CORS
from security.headers import adicionar_headers_seguranca
from security.rate_limit import limiter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from fastapi.responses import HTMLResponse, Response

SWAGGER_UI_VERSION = "5.34.0"
SWAGGER_CSS_URL = (
    f"https://cdn.jsdelivr.net/npm/swagger-ui-dist@{SWAGGER_UI_VERSION}/swagger-ui.css"
)
SWAGGER_JS_URL = f"https://cdn.jsdelivr.net/npm/swagger-ui-dist@{SWAGGER_UI_VERSION}/swagger-ui-bundle.js"
SWAGGER_CSS_SRI = (
    "sha384-4c3vsE5f+trhFyHrFrLM1fFGUn531NIaC7dcqEWIJdoRQJ5CkJbSuSCwXLpaS1KF"
)
SWAGGER_JS_SRI = (
    "sha384-9Td7MKiIr2S83E1kZyyVi8KdJw/S8CpAvu0llLyMeg0xq/hDGiZJfVn0fV4llCmK"
)

# [CORREÇÃO ZAP]: script externo em /docs/swagger-init.js para eliminar script inline
# (CSP: script-src unsafe-inline) e remover 'Authorization: Basic Og==' enviado pelo
# Swagger UI no fluxo OAuth2 Password em POST /auth/token (Authentication Credentials Captured).
SWAGGER_INIT_JS = """\
window.addEventListener("load", function () {
    SwaggerUIBundle({
        url: "/openapi.json",
        dom_id: "#swagger-ui",
        layout: "BaseLayout",
        deepLinking: true,
        showExtensions: true,
        showCommonExtensions: true,
        presets: [
            SwaggerUIBundle.presets.apis,
            SwaggerUIBundle.SwaggerUIStandalonePreset
        ],
        requestInterceptor: function (req) {
            if (req.url && req.url.endsWith("/auth/token") && req.headers) {
                Object.keys(req.headers).forEach(function (chave) {
                    if (
                        chave.toLowerCase() === "authorization" &&
                        String(req.headers[chave]).startsWith("Basic ")
                    ) {
                        delete req.headers[chave];
                    }
                });
            }
            return req;
        }
    });
});
"""

# [CORREÇÃO ZAP]: HTML customizado de /docs com versão fixada, atributos integrity (SRI)
# e crossorigin="anonymous", sem scripts/estilos inline e sem favicon externo.
SWAGGER_DOCS_HTML = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" href="data:,">
    <link type="text/css" rel="stylesheet" href="{SWAGGER_CSS_URL}" integrity="{SWAGGER_CSS_SRI}" crossorigin="anonymous">
    <title>Customer Support API - Swagger UI</title>
</head>
<body>
    <div id="swagger-ui"></div>
    <script src="{SWAGGER_JS_URL}" integrity="{SWAGGER_JS_SRI}" crossorigin="anonymous"></script>
    <script src="/docs/swagger-init.js"></script>
</body>
</html>
"""

app = FastAPI(
    title="Customer Support API",
    description="API para classificação de intenções de chamados de suporte com autenticação JWT.",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
)

# [CORREÇÃO ZAP]: força redirecionamento HTTP -> HTTPS quando EXIGIR_HTTPS=true
# (mantido desativado por padrão para execução local e TestClient).
if os.getenv("EXIGIR_HTTPS", "false").lower() == "true":
    app.add_middleware(HTTPSRedirectMiddleware)

# Rate limiting (SlowAPI): o limiter precisa estar em app.state e o handler
# transforma RateLimitExceeded em resposta HTTP 429.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS com allowlist explícita de origens.
app.add_middleware(CORSMiddleware, **CONFIG_CORS)

# Headers de segurança HTTP em todas as respostas (HSTS, X-Frame-Options,
# X-Content-Type-Options e Content-Security-Policy).
# [CORREÇÃO TP2/Q5]: adicionado DEPOIS do CORS para ficar como middleware mais
# externo. O CORSMiddleware responde o preflight (OPTIONS) sozinho; estando por
# dentro, o preflight saía sem os headers de segurança.
app.middleware("http")(adicionar_headers_seguranca)


@app.get("/docs", include_in_schema=False)
def swagger_ui_docs():
    return HTMLResponse(content=SWAGGER_DOCS_HTML)


@app.get("/docs/swagger-init.js", include_in_schema=False)
def swagger_ui_init_js():
    return Response(content=SWAGGER_INIT_JS, media_type="application/javascript")


app.include_router(auth_router)
app.include_router(health_router)
app.include_router(predict_router)
app.include_router(classify_router)
