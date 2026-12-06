"""Exercício 2 — comportamento do agente com e sem `tool_use_behavior` e `tool_choice`.

Roda as mesmas perguntas em 4 configurações do agente e salva o resultado em
`comparativo_ex2.md`, para o texto comparativo do README poder citar a execução real.

Antes de rodar, a API precisa estar no ar (uvicorn main:app --port 8000) e as
variáveis GROQ_API_KEY, AGENTE_USUARIO e AGENTE_SENHA precisam estar definidas.
Rodar a partir da pasta fastapi/:  python -m agente.comparativo_ex2
"""

import asyncio
from pathlib import Path

from agente.agente import configurar_agente
from agents import Runner

CENARIOS = {
    "A - sem travas (padrão)": {},
    "B - stop_on_first_tool": {"tool_use_behavior": "stop_on_first_tool"},
    "C - tool_choice=classificar_intencao": {"tool_choice": "classificar_intencao"},
    "D - stop_on_first_tool + tool_choice": {
        "tool_use_behavior": "stop_on_first_tool",
        "tool_choice": "classificar_intencao",
    },
}

PERGUNTAS = {
    "classificar": "I want my money back, please.",
    "consultar": "Por favor, consulte os dados da minha predição de ID 3.",
    "conversar": "Olá, tudo bem? O que você consegue fazer por mim?",
}

ARQUIVO_SAIDA = Path(__file__).resolve().parent / "comparativo_ex2.md"


def ferramentas_chamadas(resultado) -> list[str]:
    """Nomes das ferramentas que o LLM pediu para executar, na ordem."""
    return [
        item.raw_item.name
        for item in resultado.new_items
        if item.type == "tool_call_item"
    ]


async def executar_caso(config: dict, pergunta: str, fabrica=configurar_agente) -> dict:
    """Roda uma pergunta em um agente (sem sessão, para os casos serem independentes)."""
    try:
        resultado = await Runner.run(fabrica(**config), pergunta)
    except Exception as erro:  # a API do LLM pode recusar, ex.: tool_choice inválido
        return {
            "ferramentas": [],
            "chamadas_llm": 0,
            "saida": f"ERRO ({type(erro).__name__}): {erro}",
        }
    return {
        "ferramentas": ferramentas_chamadas(resultado),
        "chamadas_llm": len(resultado.raw_responses),
        "saida": str(resultado.final_output),
    }


def _celula(texto: str) -> str:
    """Deixa o texto seguro para uma célula de tabela markdown."""
    return " ".join(texto.split()).replace("|", "\\|")


async def main(fabrica=configurar_agente) -> str:
    linhas = [
        "# Exercício 2 — agente com e sem travas",
        "",
        "Cada linha é uma execução independente (`Runner.run`, sem sessão).",
        "`Chamadas ao LLM` conta quantas vezes o modelo foi chamado no ciclo.",
        "",
        "| Cenário | Pergunta | Ferramentas chamadas | Chamadas ao LLM | Saída final |",
        "|---|---|---|---|---|",
    ]

    for nome, config in CENARIOS.items():
        for rotulo, pergunta in PERGUNTAS.items():
            caso = await executar_caso(config, pergunta, fabrica)
            print(f"[{nome}] ({rotulo}) -> {caso['ferramentas']} | {caso['chamadas_llm']} chamada(s)")
            linhas.append(
                f"| {nome} | {rotulo}: {_celula(pergunta)} "
                f"| {', '.join(caso['ferramentas']) or '—'} "
                f"| {caso['chamadas_llm']} "
                f"| {_celula(caso['saida'])} |"
            )

    texto = "\n".join(linhas) + "\n"
    ARQUIVO_SAIDA.write_text(texto, encoding="utf-8")
    print(f"\nResultado salvo em {ARQUIVO_SAIDA}")
    return texto


if __name__ == "__main__":
    asyncio.run(main())
