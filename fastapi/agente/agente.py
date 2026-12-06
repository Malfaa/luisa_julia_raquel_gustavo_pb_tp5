import os
from pathlib import Path

import requests
from agents import (
    Agent,
    ModelSettings,
    OpenAIChatCompletionsModel,
    Runner,
    SQLiteSession,
    function_tool,
    set_tracing_disabled,
)
from agente.cliente_classify import classificar_texto, consultar_predicao
from openai import AsyncOpenAI
from pydantic import BaseModel, ConfigDict, Field

# sem chave da OpenAI o SDK tentaria enviar traces e ficaria dando aviso
set_tracing_disabled(True)

BASE_URL_GROQ = "https://api.groq.com/openai/v1"
MODELO_GROQ = "openai/gpt-oss-20b"
SESSION_DB_PATH = Path(__file__).resolve().parent / "agent_sessions.db"
DEMO_SESSION_ID = "demo_tp5_persistencia"

instructions = """
Você é um agente especializado em atendimento ao cliente.
Quando o cliente relatar um problema ou solicitação, classifique a intenção da mensagem usando a ferramenta classificar_intencao.
Quando o cliente pedir para consultar uma predição existente pelo ID numérico, utilize a ferramenta buscar_predicao informando o prediction_id.
Utilize o histórico da conversa para manter continuidade e responder perguntas sobre informações já informadas pelo cliente.
Seja educado.
Seja objetivo.
Não invente informações.
"""


class ConsultaPredicaoInput(BaseModel):
    """Entrada tipada para consulta de predição por ID na API FastAPI."""

    model_config = ConfigDict(extra="forbid")

    prediction_id: int = Field(
        ...,
        gt=0,
        description="ID numérico inteiro e positivo da predição a consultar",
    )


def classificar_mensagem(texto: str) -> str:
    try:
        resultado = classificar_texto(texto)
    except (requests.RequestException, RuntimeError) as erro:
        return f"Não foi possível classificar a mensagem: {erro}"

    return f"Intenção: {resultado['intent']} (probabilidade: {resultado['probability']:.2f})"


@function_tool
def classificar_intencao(texto: str) -> str:
    """Classifica a intenção de uma mensagem de cliente chamando o endpoint POST /classify da API.

    Args:
        texto: mensagem enviada pelo cliente.
    """
    return classificar_mensagem(texto)


def buscar_predicao_por_id(dados: ConsultaPredicaoInput) -> dict:
    """Consulta uma predição existente na API FastAPI a partir de uma entrada Pydantic validada."""
    return consultar_predicao(dados.prediction_id)


@function_tool
def buscar_predicao(dados: ConsultaPredicaoInput) -> dict:
    """Consulta uma predição registrada na API FastAPI pelo seu ID numérico (GET /predict/{id}).

    Args:
        dados: objeto validado contendo `prediction_id` (inteiro positivo).
    """
    return buscar_predicao_por_id(dados)


def configurar_agente(
    base_url: str = BASE_URL_GROQ,
    tool_use_behavior: str = "run_llm_again",
    tool_choice: str | None = None,
) -> Agent:
    """Monta o agente. Os dois últimos parâmetros são as "travas" do Exercício 2.

    Os valores padrão deixam o agente sem travas, que é o que a demonstração de
    persistência (`executar_demo_persistencia`) precisa para poder chamar
    `buscar_predicao` e depois responder usando a memória da sessão.

    Args:
        base_url: endereço da API compatível com OpenAI (Groq por padrão).
        tool_use_behavior: `"run_llm_again"` (padrão: o resultado da ferramenta volta
            para o LLM, que escreve a resposta) ou `"stop_on_first_tool"` (o resultado
            da primeira ferramenta já é a resposta final e o ciclo termina).
        tool_choice: nome de uma ferramenta para obrigar o LLM a chamá-la na primeira
            chamada ao modelo. `None` deixa o LLM decidir (`auto`).
    """
    client = AsyncOpenAI(
        api_key=os.environ["GROQ_API_KEY"],  # a chave fica só na variável de ambiente
        base_url=base_url,
    )

    model = OpenAIChatCompletionsModel(model=MODELO_GROQ, openai_client=client)

    return Agent(
        name="Atendente",
        model=model,
        instructions=instructions,
        tools=[classificar_intencao, buscar_predicao],
        tool_use_behavior=tool_use_behavior,
        model_settings=ModelSettings(tool_choice=tool_choice),
    )


def configurar_agente_classificador(base_url: str = BASE_URL_GROQ) -> Agent:
    """Agente do Exercício 2: toda mensagem vai para o classificador e o ciclo termina nele.

    Usa as duas travas juntas: `tool_choice` obriga a chamar `classificar_intencao` e
    `stop_on_first_tool` devolve a saída dela direto, sem o LLM reescrever, então a
    resposta é determinística. Como força a classificação, esse agente não serve para
    consultar predições nem para conversar (veja o comparativo no README); para isso
    use `configurar_agente()`.
    """
    return configurar_agente(
        base_url,
        tool_use_behavior="stop_on_first_tool",
        tool_choice="classificar_intencao",
    )


def criar_sessao(
    session_id: str = DEMO_SESSION_ID,
    db_path: str | Path = SESSION_DB_PATH,
) -> SQLiteSession:
    """Cria uma sessão SQLite dedicada ao agente (isolada de fastapi/database.db)."""
    return SQLiteSession(session_id=session_id, db_path=str(db_path))


def executar_demo_persistencia(
    session_id: str = DEMO_SESSION_ID,
    db_path: str | Path = SESSION_DB_PATH,
    agent: Agent | None = None,
) -> dict:
    """Demonstra memória persistente entre duas instâncias distintas de SQLiteSession."""
    if agent is None:
        agent = configurar_agente()

    db_path = Path(db_path)

    # Sessão 1: cliente informa contexto e consulta uma predição usando a nova ferramenta
    session_1 = criar_sessao(session_id=session_id, db_path=db_path)
    try:
        turno_1 = Runner.run_sync(
            agent,
            "Olá, meu nome é Carlos e comprei uma LG Smart TV que parou de funcionar. Pode classificar minha intenção?",
            session=session_1,
        )
        turno_2 = Runner.run_sync(
            agent,
            "Por favor, consulte também os dados da minha predição de ID 3.",
            session=session_1,
        )
    finally:
        session_1.close()

    # Sessão 2: nova instância com o mesmo session_id e db_path (retomada posterior)
    session_2 = criar_sessao(session_id=session_id, db_path=db_path)
    try:
        turno_3 = Runner.run_sync(
            agent,
            "Retomando nosso atendimento: qual é o meu nome e qual foi o resultado da predição de ID 3 que consultamos na sessão anterior?",
            session=session_2,
        )
    finally:
        session_2.close()

    return {
        "session_id": session_id,
        "db_path": str(db_path),
        "sessao_1_turno_1": turno_1.final_output,
        "sessao_1_turno_2": turno_2.final_output,
        "sessao_2_turno_1": turno_3.final_output,
    }


async def responder(agent: Agent, historico: list, mensagem: str):
    """Roda um turno da conversa. Devolve a resposta e o histórico atualizado."""
    entrada = historico + [{"role": "user", "content": mensagem}]
    resultado = await Runner.run(agent, entrada)
    return resultado.final_output, resultado.to_input_list()


if __name__ == "__main__":
    resultado = executar_demo_persistencia()
    print("=== Sessão 1 — Turno 1 ===")
    print(resultado["sessao_1_turno_1"])
    print("\n=== Sessão 1 — Turno 2 ===")
    print(resultado["sessao_1_turno_2"])
    print("\n=== Sessão 2 (nova instância SQLiteSession) — Retomada ===")
    print(resultado["sessao_2_turno_1"])
