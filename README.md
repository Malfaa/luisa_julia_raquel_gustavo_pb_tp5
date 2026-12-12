# TP5 — Análise e Segurança de Agentes de IA

Projeto de Bloco: Análise e Segurança de Agentes de IA.

Este repositório contém a quinta entrega do projeto (TP5), desenvolvida de forma incremental a partir do TP4 (que consolidou o TP3 com o **Customer Support Ticket Dataset**, o classificador de intenções otimizado com `GridSearchCV`, a rota `POST /classify`, o agente inicial e o pentest). No TP5, evoluímos o agente de IA com ferramentas tipadas, persistência de memória em SQLite e demais exercícios da etapa.

## Objetivo

Consolidar a análise estatística dos TPs anteriores com a implementação e otimização do classificador de intenções via `GridSearchCV`, disponibilizar os modelos serializados para integração com a API FastAPI/agente autônomo e preparar o registro do pentest adversarial, mantendo os controles de segurança e testes automatizados desenvolvidos ao longo do projeto.

## Estrutura de pastas

```text
.
├── README.md
├── requirements.txt
├── data/
│   └── customer_support_tickets.csv
├── eda/
│   └── eda_tp3.ipynb
├── fastapi/
│   ├── database.db
│   ├── sqlite_database.py
│   ├── main.py
│   ├── agente/
│   │   ├── agente.py
│   │   ├── cliente_classify.py
│   │   ├── comparativo_ex2.md
│   │   ├── comparativo_ex2.py
│   │   ├── demo_conversa.md
│   │   ├── demo_conversa.py
│   │   └── demo_persistencia.md
│   ├── routes/
│   ├── models/
│   │   ├── intent_classifier.joblib
│   │   ├── melhor_classificador.joblib
│   │   └── vectorizer.joblib
│   └── security/
├── pentest/
├── tests/
├── zap/
│   └── scan_passivo_zap_TP3.md
├── others/
│   └── planejamento.md
│   └── ...        Documentos complementares do projeto
└── .github/
    └── workflows/
        └── testes.yml
```

## Instalação

Requer Python 3.10 ou superior. Recomenda-se utilizar um ambiente virtual.

```bash
python -m venv .venv
```

### Windows

```bash
.venv\Scripts\activate
```

### Linux/macOS

```bash
source .venv/bin/activate
```

Instale as dependências:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Banco de dados

O projeto utiliza SQLite.

Para criar o banco e realizar a população inicial:

```bash
python fastapi/sqlite_database.py
```

O arquivo `database.db` fica localizado dentro de `fastapi/` e contém usuários e predições de exemplo pertencentes a usuários diferentes.

## EDA

O notebook com as etapas dos TP1, TP2, TP3 e TP4 está em:

```text
eda/eda_tp3.ipynb
```

Para executá-lo localmente:

```bash
jupyter notebook eda/eda_tp3.ipynb
```

No TP3 foram acrescentados o experimento de regressão linear, as métricas R² e RMSE, Residual Plot, Q-Q Plot e a formalização do problema de classificação de intenções.

### Classificação de Intenções (TP4)

No mesmo notebook (`eda/eda_tp3.ipynb`), a seção **2. TP4 — Classificador de Intenções e Otimização (Tarefas 1 e 3)** implementa o classificador multiclasse para `Ticket Type` (5 intenções):

- Preparação do texto combinando `Ticket Subject` e `Ticket Description` (com substituição de `{product_purchased}` por `Product Purchased`) e split estratificado 80/20.
- Comparação entre baseline (`DummyClassifier`), pipeline base (`CountVectorizer` + `LogisticRegression`) e modelo otimizado via `GridSearchCV` com validação cruzada estratificada (`StratifiedKFold`, 5 folds, `scoring="f1_macro"`).
- Avaliação com acurácia, F1-score (macro e weighted), ROC-AUC OvR macro, gráfico da curva ROC-AUC multiclasse (One-vs-Rest por classe), `classification_report` e matriz de confusão.
- Serialização via `joblib` em `fastapi/models/vectorizer.joblib`, `fastapi/models/melhor_classificador.joblib` e `fastapi/models/intent_classifier.joblib`.

## API

A API assina os tokens JWT com a variável de ambiente `CHAVE_SECRETA` e **não sobe sem ela**. Gere um valor aleatório e defina-o antes de iniciar (nunca coloque a chave no código nem no repositório):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

```powershell
# Windows (PowerShell)
$env:CHAVE_SECRETA="valor-gerado-acima"
```

```bash
# Linux/macOS
export CHAVE_SECRETA="valor-gerado-acima"
```

A partir da pasta `fastapi/`:

```bash
uvicorn main:app --reload
```

A API ficará disponível em:

```text
http://127.0.0.1:8000
```

Swagger:

```text
http://127.0.0.1:8000/docs
```

Principais rotas:

- `GET /health`
- `POST /auth/token`
- `POST /predict`
- `GET /predict/{id}`
- `POST /classify`

A API utiliza autenticação JWT, validação de ownership para prevenção de BOLA, modelos Pydantic com `extra='forbid'`, CORS com allowlist, headers HTTP de segurança e rate limiting no endpoint de autenticação.

Os artefatos `.joblib` do classificador de intenções já estão versionados em `fastapi/models/` para consumo pela rota `POST /classify`.

### POST /classify

Recebe uma mensagem em JSON, exige token JWT (`Authorization: Bearer ...`), transforma o texto com o `CountVectorizer` (`vectorizer.joblib`) e passa pelo classificador (`melhor_classificador.joblib`). Os dois arquivos são carregados uma vez, quando a API sobe.

```bash
# 1. obter o token
curl -X POST http://127.0.0.1:8000/auth/token -d "username=jose&password=1234"

# 2. classificar (troque TOKEN pelo access_token recebido)
curl -X POST http://127.0.0.1:8000/classify \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message": "I want a refund for my LG Smart TV because it stopped working."}'
```

Resposta (o valor varia conforme o modelo):

```json
{"intent": "Cancellation request", "probability": 0.4098}
```

O corpo aceita só o campo `message` (1 a 1000 caracteres, sem contar espaços das pontas). Campo extra, campo faltando ou mensagem vazia retornam `422`, e sem token válido a resposta é `401`.

### Agente de atendimento (Tarefa 4)

O código está em `fastapi/agente/`:

- `agente.py`: `Agent` com system prompt de atendimento ao cliente, a `@function_tool` `classificar_intencao` e a função `responder`, que roda cada turno com `Runner.run`. No TP4 o agente usava `tool_use_behavior="stop_on_first_tool"` e `ModelSettings(tool_choice="classificar_intencao")`, então toda mensagem passava pelo classificador e a resposta era a saída da ferramenta, sem o LLM reescrever. No TP5 essas duas travas viraram parâmetros opcionais de `configurar_agente()` (veja o Exercício 2 abaixo).
- `cliente_classify.py`: faz o login em `/auth/token` e chama `POST /classify` com o JWT (a ferramenta só consome o endpoint, não acessa o modelo direto).
- `demo_conversa.py`: conversa de 3 turnos, salva em `fastapi/agente/demo_conversa.md`.

O modelo de linguagem é o `openai/gpt-oss-20b` pela API gratuita do Groq (compatível com o Agents SDK). As chaves e credenciais ficam só em variáveis de ambiente:

```powershell
$env:GROQ_API_KEY="chave-do-groq"
$env:AGENTE_USUARIO="jose"
$env:AGENTE_SENHA="1234"
```

Com a API rodando (`uvicorn main:app --port 8000` dentro de `fastapi/`), em outro terminal, também dentro de `fastapi/`:

```bash
python -m agente.demo_conversa
```

Se a API estiver em outro endereço (por exemplo, o do Cloudflare Tunnel), defina `URL_API`.

Exemplo de execução (saída completa em `fastapi/agente/demo_conversa.md`):

| Turno | Mensagem do cliente | Resposta do agente |
| :---: | :--- | :--- |
| 1 | Hello, I bought a LG Smart TV and it stopped working after two days. | Intenção: Technical issue (probabilidade: 0.49) |
| 2 | I want my money back, please. | Intenção: Technical issue (probabilidade: 0.48) |
| 3 | Actually, I think I was charged twice for it. | Intenção: Product inquiry (probabilidade: 0.61) |

**Limitação:** a demonstração valida a integração (agente → ferramenta → `POST /classify` com JWT → modelo). As intenções previstas nem sempre fazem sentido porque o desempenho do classificador, medido no notebook, é próximo do acaso (acurácia de cerca de 21% e ROC-AUC OvR de cerca de 0,50 no conjunto de teste, para 5 classes).

### Evolução do Agente no TP5 (Exercício 1 e `SQLiteSession`)

No módulo `fastapi/agente/agente.py` (com suporte HTTP em `fastapi/agente/cliente_classify.py`), foram adicionados os recursos da primeira parte do TP5:

- **Nova `@function_tool` `buscar_predicao`:** recebe entrada validada pelo modelo Pydantic `ConsultaPredicaoInput(BaseModel)` (`prediction_id: int` com `gt=0` e `ConfigDict(extra="forbid")`), reutiliza a autenticação JWT de `POST /auth/token` e consulta `GET /predict/{prediction_id}` via `requests.get(..., timeout=10)`. Trata explicitamente os retornos `200`, `404` (não encontrada/outro usuário), `403` (acesso negado/BOLA), `401` (falha de autenticação, com tentativa de renovação do token) e `requests.RequestException`.
- **Memória persistente com `SQLiteSession`:** utiliza `SQLiteSession` (`agents`) apontando para um banco SQLite dedicado em `fastapi/agente/agent_sessions.db` (isolado de `fastapi/database.db` e ignorado no `.gitignore`). A função `executar_demo_persistencia()` demonstra a continuidade de contexto entre duas instâncias distintas (`session_1` com 2 turnos e `session_2` retomando a conversa) usando o mesmo `session_id="demo_tp5_persistencia"` e o mesmo `db_path` via `Runner.run_sync`.

Para executar a demonstração de persistência do TP5 (com a API rodando em `http://localhost:8000` e as variáveis `GROQ_API_KEY`, `AGENTE_USUARIO` e `AGENTE_SENHA` definidas), a partir da pasta `fastapi/`:

```bash
python -m agente.agente
```

Saída completa da demonstração (logs da API e retomada entre sessões): `fastapi/agente/demo_persistencia.md`.

### Controle de comportamento do agente (TP5 — Exercício 2)

`configurar_agente()` recebe dois parâmetros opcionais, que são as "travas" do agente:

```python
configurar_agente(tool_use_behavior="run_llm_again", tool_choice=None)  # padrão: sem travas
configurar_agente(tool_use_behavior="stop_on_first_tool")
configurar_agente(tool_choice="classificar_intencao")
configurar_agente_classificador()  # as duas travas juntas: toda mensagem é só classificada
```

O padrão é **sem travas**, porque a demonstração de memória persistente (`executar_demo_persistencia`) precisa que o LLM possa chamar `buscar_predicao` e depois responder usando o histórico da sessão. As travas só valem quando pedidas explicitamente, sem alterar esse padrão. `configurar_agente_classificador()` é o agente do Exercício 2 já configurado com as duas travas, para o fluxo em que só interessa a classificação da mensagem.

- **`tool_use_behavior`** define o que acontece depois que uma ferramenta roda. Com `"run_llm_again"` (padrão do SDK) o resultado volta para o LLM, que escreve a resposta. Com `"stop_on_first_tool"` o resultado da primeira ferramenta já é a resposta final e o ciclo termina.
- **`tool_choice`** define se o LLM pode escolher. Com `None` (`auto`) ele decide se chama alguma ferramenta e qual. Com o nome de uma ferramenta, a primeira chamada ao modelo é obrigada a usá-la. Depois que a ferramenta roda o SDK volta o `tool_choice` para `auto` (`reset_tool_choice=True`, padrão), para o agente não entrar em loop chamando a mesma ferramenta.

**Comparação do comportamento:**

| Configuração | Quem escreve a resposta | Chamadas ao LLM numa pergunta que usa ferramenta | `buscar_predicao` pode ser usada? |
| :--- | :--- | :---: | :--- |
| A — sem travas (padrão) | O LLM, a partir do resultado da ferramenta | 2 | Sim, o LLM escolhe |
| B — `stop_on_first_tool` | A própria ferramenta (saída crua) | 1 | Sim, se o LLM a escolher |
| C — `tool_choice="classificar_intencao"` | O LLM, depois da ferramenta forçada | 2 | Não: o Groq recusa a chamada (erro 400) |
| D — B + C | A ferramenta `classificar_intencao` | 1 | Não: força `classificar_intencao` (não permite `buscar_predicao`) |

O que aconteceu na execução real com o Groq (`openai/gpt-oss-20b`), registrada em `fastapi/agente/comparativo_ex2.md`:

- **Sem travas (A):** o LLM escolheu as ferramentas necessárias nos pedidos de classificação e de consulta e escreveu a resposta em linguagem natural a partir do resultado. Pediu o número do pedido para o reembolso e montou uma tabela formatada com os dados da predição de ID 3 (já sem `owner_id`, encadeando `classificar_intencao` e `buscar_predicao` em 3 chamadas ao LLM). Como é o LLM quem decide, o comportamento não é fixo: ele classificou até a saudação "Olá, tudo bem?". É o modo mais flexível e o necessário para a memória entre sessões. O custo é uma chamada extra ao modelo por ferramenta usada e uma resposta que muda de uma execução para outra.
- **Só `stop_on_first_tool` (B):** a resposta é exatamente o que a ferramenta devolveu: `Intenção: Technical issue (probabilidade: 0.48)` para a classificação e o dicionário cru da API (sem `owner_id`) para `buscar_predicao`. Foi 1 chamada ao LLM em vez de 2, e o texto não varia. Em compensação, o cliente não recebe uma resposta conversacional — inclusive na saudação, em que o LLM optou por chamar `classificar_intencao` e devolveu apenas `Intenção: Technical issue (probabilidade: 0.37)`.
- **Só `tool_choice` (C):** com o pedido de classificação, funcionou e o LLM ainda escreveu a resposta. Com o pedido de consulta da predição de ID 3, o LLM tentou chamar `buscar_predicao` e o Groq devolveu `400 BadRequestError` ("attempted to call tool 'buscar_predicao' which does not match request.tool_choice"). Na linha com erro da tabela, "0 chamadas" indica que a chamada ao modelo foi recusada e não gerou resposta. Na saudação, o LLM chamou `classificar_intencao` e depois respondeu em linguagem natural.
- **As duas (D):** é o modo determinístico do TP4. Todas as três perguntas (classificação, consulta do ID 3 e saudação) foram forçadas a executar `classificar_intencao` em 1 chamada ao LLM, devolvendo apenas a saída crua da ferramenta (`Technical issue` com `0.48`, `Refund request` com `0.63` e `Technical issue` com `0.37`). Isso mostra por que as travas saíram do padrão quando entraram a nova ferramenta e a `SQLiteSession`: com elas o agente não consegue usar `buscar_predicao` nem conversar.

Para ver os quatro cenários rodando com as mesmas três perguntas (classificar, consultar a predição 3 e conversar), com a API no ar e as variáveis de ambiente definidas, a partir de `fastapi/`:

```bash
python -m agente.comparativo_ex2
```

O script imprime o resultado de cada caso e salva a tabela completa em `fastapi/agente/comparativo_ex2.md`, com as ferramentas chamadas, o número de chamadas ao LLM e a saída final de cada execução. Os testes `tests/test_agente_travas.py` confirmam o funcionamento das duas configurações sem acessar a internet, usando um LLM simulado.

## Testes automatizados

Os testes estão localizados em `tests/` e utilizam `pytest` e o `TestClient` do FastAPI.

A suíte cobre cenários de autenticação, autorização/BOLA, validação de entrada, rate limiting e acesso a rotas protegidas, além da rota `POST /classify` (JWT, formato da resposta e validação do corpo), do cliente que o agente usa para chamá-la e do comportamento de `tool_use_behavior` e `tool_choice` do agente (`tests/test_agente_travas.py`). Os testes de `tests/test_correcoes_feedback.py` cobrem as correções do feedback do TP2 (limite de tamanho do `message`, segredo JWT obrigatório e headers de segurança no preflight CORS). Nenhum teste usa a API do Groq. O `conftest.py` define uma `CHAVE_SECRETA` própria para os testes.

Para executar:

```bash
pytest tests/ -v
```

## GitHub Actions

O workflow de integração contínua está em:

```text
.github/workflows/testes.yml
```

A cada push, o GitHub Actions instala as dependências do projeto e executa:

```bash
pytest tests/ -v
```

As execuções podem ser acompanhadas na aba **Actions** do repositório.

## OWASP ZAP

A auditoria final da API é realizada com OWASP ZAP.

O relatório exportado fica na pasta `zap/` e a análise dos findings Medium e High está documentada em:

```text
zap/scan_passivo_zap_TP3.md
```

## Pentest

O diretório `pentest/` está estruturado para armazenar o relatório em PDF dos 12 testes adversariais (pentest) e suas respectivas evidências.

## Cloudflare Tunnel

Para disponibilizar temporariamente a API por HTTPS durante a preparação dos testes adversariais, foi utilizado o Cloudflare Tunnel:

```bash
cloudflared tunnel --url http://localhost:8000
```

A URL gerada no TP3 está registrada em `others/planejamento.md`.

## Repositório

https://github.com/Malfaa/luisa_julia_raquel_gustavo_pb_tp5

## Declaração de Uso de IA

Em conformidade com as diretrizes do projeto, declaramos explicitamente o uso de ferramentas de IA como apoio técnico nas atividades do projeto:


### Etapa de ML e EDA (TP4 — Tarefas 1 e 3)
Uso da ferramenta de IA **Gemini (Google)** como apoio técnico nas seguintes atividades:
- Estruturação do pipeline de classificação multiclasse em `scikit-learn` (`CountVectorizer` + `LogisticRegression`);
- Configuração da busca de hiperparâmetros com `GridSearchCV` e validação cruzada estratificada (`StratifiedKFold`);
- Geração do código de cálculo das métricas, tabela comparativa, matrizes de confusão e gráfico da curva ROC-AUC multiclasse (OvR);
- Serialização dos artefatos `.joblib` e organização do repositório (`pentest/.gitkeep`, atualização de `requirements.txt` e `README.md`).

Todo o código, os experimentos e os artefatos serializados (`.joblib`) foram validados por meio de execução real do notebook ponta a ponta e verificação automatizada da suíte de testes.

### Etapa de API e agente (Tarefas 2 e 4)
Uso da ferramenta de IA **Claude (Anthropic)** como apoio técnico no desenvolvimento da rota `POST /classify`, e dos testes automatizados dessas partes.

### TP5 — Agente de IA (Exercício 1 e `SQLiteSession`)
Uso da ferramenta de IA **Gemini (Google)** como apoio técnico nas seguintes atividades:
- Implementação do modelo Pydantic `ConsultaPredicaoInput` e da ferramenta `@function_tool` `buscar_predicao` com consumo autenticado via `requests.get()` em `GET /predict/{id}` e tratamento dos códigos HTTP (`200`, `404`, `403`, `401` e `RequestException`);
- Integração de memória persistente com `SQLiteSession` em banco dedicado (`fastapi/agente/agent_sessions.db`) e demonstração entre sessões distintas via `Runner.run_sync`;
- Validação automatizada (Pydantic, integração real com a API FastAPI, `SQLiteSession` e `pytest`) e atualização incremental da documentação.


### TP5 — Agente de IA (Exercício 2)
Uso da ferramenta de IA **Claude (Anthropic)** como apoio técnico na parametrização de `tool_use_behavior` e `tool_choice` do agente, no script comparativo `comparativo_ex2.py`, no texto comparativo e nos testes automatizados dessas partes.

## Integrantes

- Luisa Hering Bell de Otero
- Júlia Reinke
- Raquel Braga dos Santos
- Gustavo Malfa Corrêa
