# Demonstração de Persistência (`SQLiteSession`) e Tool `buscar_predicao` 

Evidência de execução ponta a ponta do Exercício 1 (`fastapi/agente/agente.py`) com a API FastAPI local, autenticação JWT (`AGENTE_USUARIO="jose"`), chamada à `@function_tool` `buscar_predicao` (`GET /predict/3`) e retomada de contexto via `SQLiteSession` (`session_id="demo_tp5_persistencia"`, banco isolado em `fastapi/agente/agent_sessions.db`).

## Terminal 1 — API FastAPI (Uvicorn)

Diretório de execução: `fastapi/`

```bash
uvicorn main:app --reload
```

Saída:

```text
INFO:     Uvicorn running on [http://127.0.0.1:8000](http://127.0.0.1:8000) (Press CTRL+C to quit)
INFO:     Started reloader process [153547] using WatchFiles
INFO:     Started server process [153549]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     127.0.0.1:36346 - "POST /auth/token HTTP/1.1" 200 OK
INFO:     127.0.0.1:36356 - "POST /classify HTTP/1.1" 200 OK
INFO:     127.0.0.1:36370 - "GET /predict/3 HTTP/1.1" 200 OK
```

---

## Terminal 2 — Agente (`executar_demo_persistencia`)

Diretório de execução: `fastapi/` (com `GROQ_API_KEY`, `AGENTE_USUARIO` e `AGENTE_SENHA` exportadas)

```bash
python -m agente.agente
```

Fluxo executado:

1. **Sessão 1 — Turno 1:** usuário se apresenta como `Carlos`, relata defeito em uma LG Smart TV e solicita classificação (`classificar_intencao` -> `POST /classify`).
2. **Sessão 1 — Turno 2:** usuário solicita consulta da predição de ID `3` (`buscar_predicao` -> `GET /predict/3`). A conexão `session_1` é encerrada.
3. **Sessão 2 — Retomada:** nova instância `SQLiteSession` é aberta com o mesmo `session_id` e `db_path`, perguntando o nome do usuário e o resultado da predição `ID 3`.

Saída:

```text
=== Sessão 1 — Turno 1 ===
**Intenção identificada:** Técnico – problema com a LG Smart TV.

=== Sessão 1 — Turno 2 ===
**Resultado da consulta:**

- **ID da predição:** 3  
- **Texto da predição:** “Minha tela ficou completamente preta.”  
- **Intenção identificada:** Técnico (problema com a TV)  
- **Código de status:** 200 – OK  

Se precisar de mais alguma informação ou de ajuda para resolver o problema, estou à disposição.

=== Sessão 2 (nova instância SQLiteSession) — Retomada ===
Seu nome é **Carlos**.  
O resultado da predição de ID 3 que consultamos foi:

> **“Minha tela ficou completamente preta.”**
```
