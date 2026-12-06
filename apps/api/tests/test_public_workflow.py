from typing import Any

import pytest
from langchain_core.messages import AIMessage

from cleo.agent.client_agent import Escalation
from cleo.agent.public_workflow import PUBLIC_HANDOFF_REASON, classifier_prompt, reply
from cleo.application import replies
from cleo.domain.tenant import FaqEntry, Tenant
from tests.factories import FakeModel, demo_tenant, model

FAQ = [
    FaqEntry(question="¿Cómo me registro?", answer="Entra a la web y elige «Regístrate»."),
    FaqEntry(question="¿Dónde pago?", answer="En Banco Andino Demo o Caja Sol Demo."),
]


def classified(intent: str, faq_number: int | None = None) -> FakeModel:
    """A model that answers the classification, as with_structured_output reads it."""
    args: dict[str, Any] = {"intent": intent, "faq_number": faq_number}
    return model(AIMessage("", tool_calls=[{"name": "PublicIntent", "args": args, "id": "c1"}]))


@pytest.fixture
def tenant() -> Tenant:
    return demo_tenant()


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        ("GREETING", replies.greeting),
        ("PERSONAL", replies.login_required),
        ("OUT_OF_DOMAIN", replies.out_of_domain),
    ],
)
async def test_fixed_branches(tenant: Tenant, intent: str, expected: Any) -> None:
    assert await reply(tenant, "texto", FAQ, classified(intent)) == expected(tenant)


async def test_faq_answer_is_the_companys_word_for_word(tenant: Tenant) -> None:
    answer = await reply(tenant, "¿cómo puedo pagar?", FAQ, classified("FAQ", 2))

    assert answer == "En Banco Andino Demo o Caja Sol Demo."


@pytest.mark.parametrize("number", [None, 0, 3])
async def test_no_matching_faq_offers_a_person(tenant: Tenant, number: int | None) -> None:
    answer = await reply(tenant, "¿tienen oficinas en Cusco?", FAQ, classified("FAQ", number))

    assert answer == replies.no_faq_match(tenant)


async def test_asking_for_a_person_hands_over(tenant: Tenant) -> None:
    answer = await reply(tenant, "quiero hablar con alguien", FAQ, classified("HUMAN"))

    assert answer == Escalation(PUBLIC_HANDOFF_REASON)


async def test_a_failing_model_gives_the_safe_answer(tenant: Tenant) -> None:
    broken = model(AIMessage("not a classification"))  # no tool call: invalid output

    assert await reply(tenant, "hola", FAQ, broken) == replies.safe_response(tenant)


def test_the_prompt_has_the_questions_but_not_the_answers(tenant: Tenant) -> None:
    prompt = classifier_prompt(tenant, FAQ)

    assert "1. ¿Cómo me registro?" in prompt
    assert "2. ¿Dónde pago?" in prompt
    assert all(entry.answer not in prompt for entry in FAQ)
