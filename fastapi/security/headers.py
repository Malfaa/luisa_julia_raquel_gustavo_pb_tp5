from fastapi import Request

"""
Configuração de headers de segurança HTTP e Content-Security-Policy (CSP)

Correções OWASP ZAP:
- Finding Medium (CSP: Failure to Define Directive with No Fallback):
    Adicionada a diretiva (form-action 'self') para restringir o envio de dados de formulários.

- Finding Medium (Clickjacking / frame-ancestors):
    Garantida a diretiva (frame-ancestors 'none') em conjunto com (X-Frame-Options: DENY).

- Findings Medium (CSP: script-src unsafe-inline e style-src unsafe-inline):
    Removido 'unsafe-inline' de CSP_DOCUMENTACAO; inicialização do Swagger movida para /docs/swagger-init.js.

- Finding Medium (Sub Resource Integrity Attribute Missing):
    Assets do Swagger em /docs fixados na versão 5.34.0 com atributos integrity (SHA-384) e crossorigin="anonymous".

- Finding High (Authentication Credentials Captured):
    Mitigado com HSTS, remoção do cabeçalho 'Authorization: Basic Og==' no Swagger UI,
    HTTPSRedirectMiddleware configurável (EXIGIR_HTTPS=true) e execução sob HTTPS/TLS.
"""


# Rotas da documentação interativa (Swagger e ReDoc) carregam scripts e estilos
# do CDN jsdelivr, então precisam de uma CSP menos restritiva que a da API.
ROTAS_DOCUMENTACAO = ("/docs", "/redoc")

# CSP para as respostas da API (JSON): nada pode ser carregado nem embutido.
# [CORREÇÃO ZAP]: Nos endpoints JSON da API, bloqueia totalmente scripts/estilos inline
# e recursos externos sem SRI (mitigando CSP unsafe-inline e Sub Resource Integrity Missing).
CSP_API = (
    "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)

# [CORREÇÃO ZAP]: removidos 'unsafe-inline' de script-src e style-src;
# incluídas diretivas sem fallback (base-uri, frame-ancestors e form-action).
CSP_DOCUMENTACAO = (
    "default-src 'self'; "
    "base-uri 'none'; "
    "script-src 'self' https://cdn.jsdelivr.net; "
    "style-src 'self' https://cdn.jsdelivr.net; "
    "img-src 'self' data:; "
    "worker-src 'self' blob:; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)

HEADERS_SEGURANCA = {
    # [CORREÇÃO ZAP]: Transporte seguro / HSTS
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
    # [CORREÇÃO ZAP]: Anti-Clickjacking
    "X-Frame-Options": "DENY",
    # Impede o navegador de "adivinhar" o tipo do conteúdo (MIME sniffing).
    "X-Content-Type-Options": "nosniff",
    # Proteção de referrer em requisições externas
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


async def adicionar_headers_seguranca(request: Request, call_next):
    response = await call_next(request)

    for nome, valor in HEADERS_SEGURANCA.items():
        response.headers[nome] = valor

    if request.url.path.startswith(ROTAS_DOCUMENTACAO):
        response.headers["Content-Security-Policy"] = CSP_DOCUMENTACAO
    else:
        response.headers["Content-Security-Policy"] = CSP_API

    return response
