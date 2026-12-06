"""The CLIENTE agent's memory summary, in two parts (SummarizationMiddleware decides when).

1. The conversation, written by the model: short and without amounts.
2. The last result of each tool call, copied by code word for word, so the agent keeps amounts
   and campaigns without calling the tools again, and the output guardrail still trusts them.
"""

import json
from collections.abc import Callable, Coroutine, Sequence
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage

from cleo.agent.prompts import SUMMARY_PROMPT

TOOL_DATA_HEADER = "Datos de las herramientas (copiados tal cual, el último de cada consulta):"
_ARROW = " -> "


def make_summarizer(llm: BaseChatModel) -> Callable[[list[AnyMessage]], Coroutine[Any, Any, str]]:
    async def summarize(messages: list[AnyMessage]) -> str:
        talk = await llm.ainvoke([("system", SUMMARY_PROMPT), ("user", _transcript(messages))])
        data = latest_tool_results(messages)
        lines = [f"- {call}{_ARROW}{result}" for call, result in data.items()]
        return "\n".join([str(talk.text).strip(), "", TOOL_DATA_HEADER, *lines])

    return summarize


def latest_tool_results(messages: Sequence[AnyMessage]) -> dict[str, str]:
    """{'get_debts {}': '[…json…]', …}: one entry per tool and arguments, the newest wins.
    It starts from the data of an earlier summary, so a second summary does not lose it."""
    results = _previous_tool_data(messages)
    calls = {
        call["id"]: f"{call['name']} {json.dumps(call['args'], ensure_ascii=False, sort_keys=True)}"
        for m in messages
        if isinstance(m, AIMessage)
        for call in m.tool_calls
    }
    for m in messages:
        if isinstance(m, ToolMessage) and m.tool_call_id in calls and _is_json(str(m.text)):
            key = calls[m.tool_call_id]
            results.pop(key, None)  # re-insert so the newest result is also the last line
            results[key] = str(m.text)
    return results


def tool_data_in(messages: Sequence[AnyMessage]) -> list[str]:
    """The JSON results kept in the summary, for the output guardrail."""
    return list(_previous_tool_data(messages).values())


def _previous_tool_data(messages: Sequence[AnyMessage]) -> dict[str, str]:
    data: dict[str, str] = {}
    for m in messages:
        if isinstance(m, HumanMessage) and m.additional_kwargs.get("lc_source") == "summarization":
            _, _, part2 = str(m.text).partition(TOOL_DATA_HEADER)
            for line in part2.splitlines():
                call, arrow, result = line.removeprefix("- ").partition(_ARROW)
                if arrow and _is_json(result):
                    data[call] = result
    return data


def _transcript(messages: Sequence[AnyMessage]) -> str:
    """The chat as plain lines: tool results stay out (part 2 keeps them)."""
    lines = []
    for m in messages:
        if isinstance(m, HumanMessage):
            label = "Resumen anterior" if m.additional_kwargs.get("lc_source") else "Cliente"
            text = str(m.text).partition(TOOL_DATA_HEADER)[0].strip()
            lines.append(f"{label}: {text}")
        elif isinstance(m, AIMessage):
            if m.text:
                lines.append(f"Asistente: {m.text}")
            lines += [f"Asistente consultó: {c['name']} {c['args']}" for c in m.tool_calls]
    return "\n".join(lines)


def _is_json(text: str) -> bool:
    try:
        json.loads(text)
    except json.JSONDecodeError:
        return False
    return True
