# Análise do Scan Passivo com OWASP ZAP (TP3)

Foi realizada uma auditoria passiva inicial com OWASP ZAP contra a API em `http://127.0.0.1:8000` (identificando **1 finding High** e **4 findings Medium** na aplicação) e, após a implementação integral das correções em `fastapi/security/headers.py` e `fastapi/main.py`, uma **reauditoria final com OWASP ZAP 2.17.0** em **07/12/2026 (23:50:55)** sobre HTTPS via Cloudflare Tunnel (`https://generator-flyer-northern-psychological.trycloudflare.com`), cobrindo 9 endpoints da API (`/docs`, `/docs/swagger-init.js`, `/openapi.json`, `/auth/token`, `/health`, `/predict`, `/predict/{id}` e `/classify`).

No relatório final (`zap/zap-report.html`), filtrado exclusivamente para o domínio da API (excluindo domínios de terceiros como o CDN jsDelivr), todos os findings de severidade **High**, **Medium** e **Low** foram eliminados (**0 High, 0 Medium, 0 Low e 8 Informational**).

---

## 1. Authentication Credentials Captured

**Finding:** Authentication Credentials Captured

**Severidade:** High

**Confiança:** Medium

**URL afetada (auditoria inicial):** `http://127.0.0.1:8000/auth/token`

**O que foi detectado:**  
Na auditoria inicial, o ZAP identificou o envio das credenciais (`username` e `password`) em texto claro via HTTP, agravado pelo cabeçalho `Authorization: Basic Og==` enviado automaticamente pelo cliente Swagger UI na requisição `POST /auth/token`.

**Por que é um problema:**  
A transmissão de credenciais sem criptografia TLS expõe usuário e senha a ataques de interceptação (Man-in-the-Middle / eavesdropping) na rede, violando os controles OWASP A02/A04 (Cryptographic Failures) e A07 (Authentication Failures) — CWE-287.

**Correção realizada:**  
- Em `fastapi/security/headers.py` (marcado com `[CORREÇÃO ZAP]`): configurado o cabeçalho `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload` (HSTS) em todas as respostas.
- Em `fastapi/main.py` (marcado com `[CORREÇÃO ZAP]`): adicionado `HTTPSRedirectMiddleware` ativável por variável de ambiente (`EXIGIR_HTTPS=true`) e incluído `requestInterceptor` na inicialização do Swagger UI (`/docs/swagger-init.js`) para remover o cabeçalho indevido `Authorization: Basic` nas chamadas a `/auth/token`, mantendo apenas o fluxo OAuth2 Password no corpo da requisição.
- Ambiente de auditoria executado sobre **HTTPS/TLS** via Cloudflare Tunnel (`https://generator-flyer-northern-psychological.trycloudflare.com`).

**Evidência de eliminação (Validação):**  
No relatório final `zap/zap-report.html`, o alerta **Authentication Credentials Captured** foi completamente eliminado (**0 ocorrências**). A captura da requisição `POST https://generator-flyer-northern-psychological.trycloudflare.com/auth/token` confirma transporte HTTPS, ausência do cabeçalho `Authorization: Basic` e presença de `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload` na resposta. O comportamento do interceptor também é validado pelo teste automatizado `test_docs_swagger_init_js_disponivel_e_remove_basic_auth` em `tests/test_correcoes_feedback.py`.

---

## 2. CSP: Failure to Define Directive with No Fallback

**Finding:** CSP: Failure to Define Directive with No Fallback

**Severidade:** Medium

**Confiança:** High

**URL afetada (auditoria inicial):** `http://127.0.0.1:8000/docs`

**O que foi detectado:**  
O ZAP identificou que o cabeçalho `Content-Security-Policy` não definia explicitamente diretivas que não herdam fallback de `default-src` (`form-action`, `frame-ancestors` e `base-uri`).

**Por que é um problema:**  
Sem definir essas diretivas, formulários podem submeter dados para origens arbitrárias, tags `<base>` injetadas podem redirecionar URLs relativas e a página fica mais exposta a Clickjacking (CWE-693 / OWASP Security Misconfiguration).

**Correção realizada:**  
Em `fastapi/security/headers.py` (marcado com `[CORREÇÃO ZAP]`), foram incluídas explicitamente as diretivas `base-uri 'none'`, `frame-ancestors 'none'` e `form-action 'self'` tanto em `CSP_API` quanto em `CSP_DOCUMENTACAO`, em conjunto com o cabeçalho `X-Frame-Options: DENY`.

**Evidência de eliminação (Validação):**  
Na reauditoria final (`zap/zap-report.html`), o finding foi integralmente eliminado (**0 ocorrências**). As respostas de `/auth/token` e `/docs` registradas no relatório exibem explicitamente `base-uri 'none'`, `frame-ancestors 'none'` e `form-action 'self'`, também verificadas pelo teste automatizado `test_docs_csp_nao_permite_unsafe_inline` em `tests/test_correcoes_feedback.py`.

---

## 3. CSP: script-src unsafe-inline

**Finding:** CSP: script-src unsafe-inline

**Severidade:** Medium

**Confiança:** High

**URL afetada (auditoria inicial):** `http://127.0.0.1:8000/docs`

**O que foi detectado:**  
A diretiva `script-src` da política `CSP_DOCUMENTACAO` continha `'unsafe-inline'` para permitir a execução do bloco `<script>` inline gerado pelo template padrão do Swagger UI do FastAPI.

**Por que é um problema:**  
A diretiva `'unsafe-inline'` em `script-src` enfraquece a principal defesa da CSP contra Cross-Site Scripting (XSS), pois permite a execução de scripts arbitrários injetados diretamente no HTML (CWE-693).

**Correção realizada:**  
- Em `fastapi/main.py` (marcado com `[CORREÇÃO ZAP]`): o template padrão do Swagger foi desativado (`docs_url=None, redoc_url=None`) e substituído por uma rota customizada `GET /docs` sem `<script>` inline, movendo a inicialização do `SwaggerUIBundle` para o endpoint externo `GET /docs/swagger-init.js` (`application/javascript`).
- Em `fastapi/security/headers.py` (marcado com `[CORREÇÃO ZAP]`): removido `'unsafe-inline'` de `script-src` na constante `CSP_DOCUMENTACAO` (`script-src 'self' https://cdn.jsdelivr.net`).

**Evidência de eliminação (Validação):**  
No relatório final `zap/zap-report.html`, o finding **CSP: script-src unsafe-inline** apresenta **0 ocorrências**. A resposta de `GET /docs` comprova a ausência de `'unsafe-inline'` no cabeçalho CSP e o carregamento da inicialização via `<script src="/docs/swagger-init.js"></script>`, mantendo a documentação interativa funcional. Validado também pelos testes `test_docs_csp_nao_permite_unsafe_inline` e `test_docs_usa_sri_e_script_externo` em `tests/test_correcoes_feedback.py`.

---

## 4. CSP: style-src unsafe-inline

**Finding:** CSP: style-src unsafe-inline

**Severidade:** Medium

**Confiança:** High

**URL afetada (auditoria inicial):** `http://127.0.0.1:8000/docs`

**O que foi detectado:**  
A diretiva `style-src` da política `CSP_DOCUMENTACAO` incluía `'unsafe-inline'` na rota `/docs`.

**Por que é um problema:**  
Permitir estilos inline reduz a efetividade da CSP contra ataques de injeção de CSS e exfiltração de conteúdo via folhas de estilo (CWE-693).

**Correção realizada:**  
Em `fastapi/security/headers.py` (marcado com `[CORREÇÃO ZAP]`), `'unsafe-inline'` foi removido de `style-src` em `CSP_DOCUMENTACAO`, restringindo estilos exclusivamente a `'self'` e `https://cdn.jsdelivr.net`, mantendo a renderização completa do Swagger UI pelo CSS externo.

**Evidência de eliminação (Validação):**  
No relatório final `zap/zap-report.html`, o finding **CSP: style-src unsafe-inline** foi eliminado (**0 ocorrências**), conforme comprovado no cabeçalho `content-security-policy` de `GET /docs` e no teste `test_docs_csp_nao_permite_unsafe_inline` em `tests/test_correcoes_feedback.py`.

---

## 5. Sub Resource Integrity Attribute Missing

**Finding:** Sub Resource Integrity Attribute Missing

**Severidade:** Medium

**Confiança:** High

**URL afetada (auditoria inicial):** `http://127.0.0.1:8000/docs`

**O que foi detectado:**  
A página `/docs` padrão do FastAPI carregava `swagger-ui.css` e `swagger-ui-bundle.js` de `https://cdn.jsdelivr.net` (com versão flutuante `@5`) e favicon de `https://fastapi.tiangolo.com` sem o atributo `integrity`.

**Por que é um problema:**  
Sem Subresource Integrity (SRI), o navegador executa o recurso externo mesmo que o CDN seja comprometido ou alterado em trânsito, possibilitando injeção de código malicioso na página (CWE-345 / OWASP Security Misconfiguration).

**Correção realizada:**  
- Em `fastapi/main.py` (marcado com `[CORREÇÃO ZAP]`): a versão do Swagger UI foi fixada em `5.34.0` (`swagger-ui-dist@5.34.0`), com inclusão dos atributos `integrity="sha384-..."` e `crossorigin="anonymous"` nas tags `<link>` (CSS) e `<script>` (JS), além da substituição do favicon externo por `data:,`.
- Em `fastapi/security/headers.py`: removida a origem externa `https://fastapi.tiangolo.com` da diretiva `img-src` de `CSP_DOCUMENTACAO`.

**Evidência de eliminação (Validação):**  
No relatório final `zap/zap-report.html`, o finding **Sub Resource Integrity Attribute Missing** apresenta **0 ocorrências**. O HTML de `GET /docs` registrado no relatório comprova a presença dos hashes SHA-384 e `crossorigin="anonymous"` em ambos os assets externos, e o teste `test_docs_usa_sri_e_script_externo` em `tests/test_correcoes_feedback.py` garante que o comportamento não regrida.

---

## Resumo da Reauditoria Final

| Severidade | Auditoria inicial (TP3 — HTTP local) | Reauditoria final (07/12/2026 — HTTPS) |
| :--- | :---: | :---: |
| **High** | 1 | **0** |
| **Medium** | 4 *(3 remanescentes na 1ª reauditoria)* | **0** |
| **Low** | 1 | **0** |
| **Informational** | 3 | 8 |

> **Nota de escopo:** Na exportação de `zap/zap-report.html`, o escopo de *Sites* e *Alerts* foi filtrado exclusivamente para o domínio da API (`https://generator-flyer-northern-psychological.trycloudflare.com`), excluindo o domínio de terceiros `https://cdn.jsdelivr.net` (CDN pública utilizada pelo Swagger UI, cujos cabeçalhos HTTP estão fora do controle da aplicação e cuja integridade é garantida no lado da API via SRI SHA-384). A presença de `cdn.jsdelivr.net` na tabela *Insights* decorre do comportamento padrão do ZAP de consolidar estatísticas globais da sessão.

Todos os findings de severidade **Medium** e **High** da API foram integralmente corrigidos no código-fonte (sem pendências de risco aceito), com a documentação interativa em `/docs` funcional e toda a suíte automatizada (`pytest -v`) passando com **55/55 testes**.
