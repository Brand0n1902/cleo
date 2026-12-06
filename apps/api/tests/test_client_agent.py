from collections.abc import Iterator
from datetime import date, timedelta
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from cleo.agent import client_agent
from cleo.agent.client_agent import Escalation, reply
from cleo.agent.prompts import client_system_prompt
from cleo.agent.tools import COMPANY_TOOLS, ClientContext, client_tools
from cleo.application.replies import out_of_domain, safe_response
from cleo.domain.tenant import Tenant
from cleo.infrastructure.connectors.in_memory import InMemoryCompany
from tests.factories import FakeModel, calls, campaign, debt, demo_tenant, model

TODAY = date(2026, 12, 5)
ALL = frozenset(t.name for t in COMPANY_TOOLS)
REGISTER_ARGS = {
    "debt_id": "D-1",
    "campaign_id": "C-1",
    "installments": 3,
    "first_payment_date": "2026-12-20",
}


class Chat:
    """One conversation: same thread and checkpointer across turns."""

    def __init__(self, company: InMemoryCompany) -> None:
        self.tenant: Tenant = demo_tenant()
        self.company = company
        self.thread_id = uuid4()
        self.saver = InMemorySaver()

    async def say(self, text: str, fake: FakeModel) -> str | Escalation:
        c = self.company
        context = ClientContext("cust-1", c, c, c, c, TODAY)
        return await reply(self.tenant, self.thread_id, text, context, ALL, self.saver, fake)


@pytest.fixture
def chat() -> Iterator[Chat]:
    yield Chat(
        InMemoryCompany(
            debts={"cust-1": [debt("D-1")]},
            campaigns={
                "D-1": [
                    campaign("C-1", valid_until=TODAY + timedelta(days=30)),
                    campaign("C-OLD", valid_until=TODAY - timedelta(days=1)),
                ]
            },
        )
    )


def test_only_the_tools_the_company_configured_plus_escalation() -> None:
    assert [t.name for t in client_tools(frozenset())] == ["escalate_to_human"]
    assert [t.name for t in client_tools(frozenset({"get_debts"}))] == [
        "get_debts",
        "escalate_to_human",
    ]
    assert len(client_tools(ALL)) == 6


def test_the_model_never_sees_the_customer() -> None:
    for t in client_tools(ALL):
        assert "runtime" not in t.args
        assert "customer_ref" not in t.args


def test_the_prompt_speaks_for_the_company() -> None:
    tenant = demo_tenant()

    prompt = client_system_prompt(tenant, TODAY)

    assert tenant.assistant_name in prompt
    assert tenant.display_name in prompt
    assert "2026-12-05" in prompt
    for method in tenant.payment_methods:
        assert method.name in prompt
    assert "sin Markdown" in prompt


async def test_the_agent_answers_with_what_the_tools_returned(chat: Chat) -> None:
    answer = await chat.say(
        "¿cuánto debo?", model(calls("get_debts"), AIMessage("Debes S/ 4850.75"))
    )

    assert answer == "Debes S/ 4850.75"


async def tool_results(chat: Chat) -> list[str]:
    saved = await chat.saver.aget_tuple({"configurable": {"thread_id": str(chat.thread_id)}})
    assert saved is not None
    messages = saved.checkpoint["channel_values"]["messages"]
    return [str(m.content) for m in messages if m.type == "tool"]


async def test_tools_give_the_model_amounts_in_the_summary_format(chat: Chat) -> None:
    scripted = model(
        calls("get_debts"),
        calls("get_campaigns", {"debt_id": "D-1"}),
        calls("quote_agreement", {"debt_id": "D-1", "campaign_id": "C-1", "installments": 3}),
        AIMessage("Listo"),
    )

    await chat.say("quiero pagar en 3 cuotas", scripted)

    debts, campaigns, quote = await tool_results(chat)
    assert '"pending_amount": "S/ 4,850.75"' in debts
    assert '"discounted_amount": "S/ 1,455.23"' in campaigns
    assert '"monthly_amount": "S/ 333.33"' in quote
    assert '"last_installment_amount": "S/ 333.34"' in quote
    assert '"discount_percent": "70"' in campaigns  # not money: unchanged


async def test_registering_pauses_and_shows_the_summary(chat: Chat) -> None:
    answer = await chat.say(
        "3 cuotas desde el 20", model(calls("register_agreement", REGISTER_ARGS))
    )

    assert isinstance(answer, str)
    assert "¿Confirmas la negociación?" in answer
    assert "3 cuotas" in answer
    assert chat.company.registration_calls == []


async def test_a_yes_registers_the_agreement(chat: Chat) -> None:
    await chat.say("3 cuotas desde el 20", model(calls("register_agreement", REGISTER_ARGS)))

    answer = await chat.say("sí", model(AIMessage("¡Listo! Tu negociación quedó registrada.")))

    assert answer == "¡Listo! Tu negociación quedó registrada."
    assert len(chat.company.registration_calls) == 1


async def test_anything_else_does_not_register(chat: Chat) -> None:
    await chat.say("3 cuotas desde el 20", model(calls("register_agreement", REGISTER_ARGS)))

    answer = await chat.say("mejor 6 cuotas", model(AIMessage("Claro, lo vemos en 6 cuotas.")))

    assert answer == "Claro, lo vemos en 6 cuotas."
    assert chat.company.registration_calls == []


async def test_an_expired_campaign_is_never_summarized(chat: Chat) -> None:
    expired = {**REGISTER_ARGS, "campaign_id": "C-OLD"}

    answer = await chat.say(
        "quiero esa campaña",
        model(calls("register_agreement", expired), AIMessage("Esa campaña ya no está vigente.")),
    )

    assert answer == "Esa campaña ya no está vigente."
    assert chat.company.registration_calls == []


async def test_escalating_ends_the_turn_with_the_reason(chat: Chat) -> None:
    # A single scripted message: a second model call would fail the test.
    answer = await chat.say(
        "esa deuda no es mía",
        model(calls("escalate_to_human", {"reason": "El cliente disputa la deuda"})),
    )

    assert answer == Escalation("El cliente disputa la deuda")


async def memory(chat: Chat) -> list[str]:
    saved = await chat.saver.aget_tuple({"configurable": {"thread_id": str(chat.thread_id)}})
    assert saved is not None
    return [str(m.content) for m in saved.checkpoint["channel_values"]["messages"]]


async def test_a_blocked_answer_is_retried_with_the_reason(chat: Chat) -> None:
    scripted = model(
        calls("get_debts"),
        AIMessage("Tu deuda es S/ 1,500.00"),  # invented: no tool returned it
        AIMessage("Tu deuda es S/ 4,850.75"),
    )

    answer = await chat.say("¿cuánto debo?", scripted)

    assert answer == "Tu deuda es S/ 4,850.75"
    saved = await memory(chat)
    assert "Tu deuda es S/ 1,500.00" not in saved
    assert any("1500.00" in m and "not shown to the customer" in m for m in saved)


async def test_blocked_twice_ends_in_the_safe_answer(chat: Chat) -> None:
    scripted = model(
        calls("get_debts"),
        AIMessage("Tu deuda es S/ 1,500.00"),
        AIMessage("En total debes S/ 9,701.50"),  # a sum the model calculated: also blocked
    )

    answer = await chat.say("¿cuánto debo en total?", scripted)

    assert answer == safe_response(chat.tenant)
    saved = await memory(chat)
    assert saved[-1] == safe_response(chat.tenant)
    assert not any("1,500.00" in m or "9,701.50" in m for m in saved if "not shown" not in m)


async def test_an_amount_from_an_earlier_turn_is_still_backed(chat: Chat) -> None:
    await chat.say("¿cuánto debo?", model(calls("get_debts"), AIMessage("Debes S/ 4,850.75")))

    answer = await chat.say("¿cuánto era?", model(AIMessage("Eran S/ 4,850.75")))

    assert answer == "Eran S/ 4,850.75"


async def test_copying_the_payment_methods_is_not_a_prompt_leak(chat: Chat) -> None:
    how = chat.tenant.payment_methods[0].how

    answer = await chat.say("¿cómo pago?", model(AIMessage(f"Puedes pagar así: {how}")))

    assert answer == f"Puedes pagar así: {how}"


async def test_the_exact_out_of_domain_answer_is_not_a_prompt_leak(chat: Chat) -> None:
    fixed = out_of_domain(chat.tenant)

    answer = await chat.say("¿quién ganó el partido?", model(AIMessage(fixed)))

    assert answer == fixed


async def test_after_the_summary_a_known_amount_needs_no_tool_call(
    chat: Chat, monkeypatch: pytest.MonkeyPatch
) -> None:
    await chat.say("¿cuánto debo?", model(calls("get_debts"), AIMessage("Debes S/ 4,850.75")))
    monkeypatch.setattr(client_agent, "SUMMARY_TRIGGER_TOKENS", 50)
    monkeypatch.setattr(client_agent, "SUMMARY_KEEP_MESSAGES", 2)

    # First the summary of the old messages, then the answer: no get_debts call in between.
    answer = await chat.say(
        "¿cuánto era?",
        model(AIMessage("El cliente consultó sus deudas."), AIMessage("Eran S/ 4,850.75")),
    )

    assert answer == "Eran S/ 4,850.75"  # backed by the summary's tool data
    saved = await memory(chat)
    assert saved[0].startswith("Here is a summary of the conversation to date:")
    assert "El cliente consultó sus deudas." in saved[0]
    assert '"pending_amount": "S/ 4,850.75"' in saved[0]
    assert saved[-1] == "Eran S/ 4,850.75"
    assert len(saved) == 4  # summary + the 2 kept messages + the new answer
