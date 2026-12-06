from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage

from cleo.agent.memory import (
    TOOL_DATA_HEADER,
    latest_tool_results,
    make_summarizer,
    tool_data_in,
)
from tests.factories import model


def call(call_id: str, name: str, args: dict[str, str] | None = None) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args or {}, "id": call_id}])


def result(call_id: str, name: str, text: str) -> ToolMessage:
    return ToolMessage(text, tool_call_id=call_id, name=name)


CHAT: list[AnyMessage] = [
    HumanMessage("¿cuánto debo?"),
    call("1", "get_debts"),
    result("1", "get_debts", '[{"id": "D-1", "pending_amount": "S/ 4,850.75"}]'),
    call("2", "get_campaigns", {"debt_id": "D-1"}),
    result("2", "get_campaigns", '[{"id": "C-1", "discount_percent": "70"}]'),
    call("3", "get_campaigns", {"debt_id": "D-2"}),
    result("3", "get_campaigns", '[{"id": "C-9", "discount_percent": "50"}]'),
    call("4", "get_campaigns", {"debt_id": "D-9"}),
    result("4", "get_campaigns", "Debt D-9 is not one of this customer's debts."),
    call("5", "get_debts"),
    result("5", "get_debts", '[{"id": "D-1", "pending_amount": "S/ 4,000.00"}]'),
    AIMessage("Debes S/ 4,000.00"),
]


def test_only_the_last_result_of_each_call_and_no_errors() -> None:
    data = latest_tool_results(CHAT)

    assert list(data) == [
        'get_campaigns {"debt_id": "D-1"}',
        'get_campaigns {"debt_id": "D-2"}',
        "get_debts {}",
    ]
    assert "4,000.00" in data["get_debts {}"]


async def test_the_summary_has_the_models_talk_and_the_tools_data() -> None:
    summarize = make_summarizer(model(AIMessage("El cliente quiere negociar D-1.")))

    summary = await summarize(CHAT)

    talk, _, data = summary.partition(TOOL_DATA_HEADER)
    assert talk.strip() == "El cliente quiere negociar D-1."
    assert '- get_debts {} -> [{"id": "D-1", "pending_amount": "S/ 4,000.00"}]' in data


async def test_a_second_summary_keeps_the_data_of_the_first() -> None:
    first = await make_summarizer(model(AIMessage("Resumen uno.")))(CHAT)
    summary_message = HumanMessage(first, additional_kwargs={"lc_source": "summarization"})
    later: list[AnyMessage] = [summary_message, HumanMessage("ok"), AIMessage("Listo")]

    second = await make_summarizer(model(AIMessage("Resumen dos.")))(later)

    assert "S/ 4,000.00" in second
    assert tool_data_in([HumanMessage(second, additional_kwargs={"lc_source": "summarization"})])
