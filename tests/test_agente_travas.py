"""Testes do Exercício 2: tool_use_behavior e tool_choice.

O LLM é substituído por um transporte HTTP falso (httpx.MockTransport), então os
testes rodam sem internet e sem GROQ_API_KEY real. O falso responde com uma
chamada de ferramenta quando ainda não existe resultado de ferramenta na conversa
e com texto quando já existe, imitando o comportamento de um LLM de verdade.
"""

import json

import httpx
import pytest
from agente import agente
from agents import Runner
from openai import AsyncOpenAI

TEXTO_FINAL_DO_LLM = "Resposta final escrita pelo LLM"
SAIDA_DA_FERRAMENTA = "Intenção: Refund request (probabilidade: 0.41)"


def _completion(mensagem: dict, finish_reason: str) -> dict:
    return {
        "id": "chatcmpl-falso",
        "object": "chat.completion",
        "created": 0,
        "model": "modelo-falso",
        "choices": [{"index": 0, "finish_reason": finish_reason, "message": mensagem}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


class LLMFalso:
    """Guarda os corpos das requisições para os testes inspecionarem."""

    def __init__(self):
        self.requisicoes = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        corpo = json.loads(request.content)
        self.requisicoes.append(corpo)

        if any(m["role"] == "tool" for m in corpo["messages"]):
            mensagem = {"role": "assistant", "content": TEXTO_FINAL_DO_LLM}
            return httpx.Response(200, json=_completion(mensagem, "stop"))

        mensagem = {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "classificar_intencao",
                        "arguments": json.dumps({"texto": "I want a refund"}),
                    },
                }
            ],
        }
        return httpx.Response(200, json=_completion(mensagem, "tool_calls"))


@pytest.fixture
def llm(monkeypatch):
    falso = LLMFalso()

    def cliente_falso(api_key, base_url):
        return AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(falso)),
        )

    monkeypatch.setenv("GROQ_API_KEY", "chave-falsa")
    monkeypatch.setattr(agente, "AsyncOpenAI", cliente_falso)
    monkeypatch.setattr(
        agente,
        "classificar_texto",
        lambda texto: {"intent": "Refund request", "probability": 0.4098},
    )
    return falso


def test_padrao_nao_tem_travas(llm):
    ag = agente.configurar_agente()

    assert ag.tool_use_behavior == "run_llm_again"
    assert ag.model_settings.tool_choice is None


def test_parametros_chegam_ao_agente(llm):
    ag = agente.configurar_agente(
        tool_use_behavior="stop_on_first_tool", tool_choice="classificar_intencao"
    )

    assert ag.tool_use_behavior == "stop_on_first_tool"
    assert ag.model_settings.tool_choice == "classificar_intencao"


def test_agente_classificador_ja_vem_com_as_duas_travas(llm):
    ag = agente.configurar_agente_classificador()

    resultado = Runner.run_sync(ag, "I want a refund")

    assert ag.tool_use_behavior == "stop_on_first_tool"
    assert ag.model_settings.tool_choice == "classificar_intencao"
    assert len(llm.requisicoes) == 1
    assert resultado.final_output == SAIDA_DA_FERRAMENTA


def test_sem_travas_o_llm_responde_depois_da_ferramenta(llm):
    ag = agente.configurar_agente()

    resultado = Runner.run_sync(ag, "I want a refund")

    assert len(llm.requisicoes) == 2  # pedido da ferramenta + resposta final
    assert resultado.final_output == TEXTO_FINAL_DO_LLM


def test_stop_on_first_tool_devolve_a_saida_da_ferramenta(llm):
    ag = agente.configurar_agente(tool_use_behavior="stop_on_first_tool")

    resultado = Runner.run_sync(ag, "I want a refund")

    assert len(llm.requisicoes) == 1  # o LLM não é chamado de novo
    assert resultado.final_output == SAIDA_DA_FERRAMENTA


def test_tool_choice_vai_na_requisicao_so_na_primeira_chamada(llm):
    ag = agente.configurar_agente(tool_choice="classificar_intencao")

    resultado = Runner.run_sync(ag, "I want a refund")

    primeira, segunda = llm.requisicoes
    assert primeira["tool_choice"] == {
        "type": "function",
        "function": {"name": "classificar_intencao"},
    }
    # reset_tool_choice (padrão do SDK) volta para auto depois que a ferramenta rodou,
    # senão o LLM seria forçado a chamar a ferramenta em loop
    assert segunda.get("tool_choice", "auto") == "auto"
    assert resultado.final_output == TEXTO_FINAL_DO_LLM


def test_sem_tool_choice_a_requisicao_nao_forca_ferramenta(llm):
    ag = agente.configurar_agente()

    Runner.run_sync(ag, "I want a refund")

    assert llm.requisicoes[0].get("tool_choice", "auto") == "auto"


def test_script_comparativo_roda_os_quatro_cenarios(llm, tmp_path, monkeypatch):
    import asyncio

    from agente import comparativo_ex2

    monkeypatch.setattr(comparativo_ex2, "ARQUIVO_SAIDA", tmp_path / "saida.md")

    texto = asyncio.run(comparativo_ex2.main())

    linhas_de_dados = [l for l in texto.splitlines() if l.startswith("| ") and "Cenário" not in l]
    assert len(linhas_de_dados) == len(comparativo_ex2.CENARIOS) * len(comparativo_ex2.PERGUNTAS)
    assert (tmp_path / "saida.md").read_text(encoding="utf-8") == texto
    # no cenário B o ciclo para na ferramenta: 1 chamada ao LLM e a saída é a da ferramenta
    linha_b = next(l for l in linhas_de_dados if l.startswith("| B - stop_on_first_tool | classificar"))
    assert "| 1 |" in linha_b and SAIDA_DA_FERRAMENTA in linha_b
