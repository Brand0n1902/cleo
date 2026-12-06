"""The PÚBLICO workflow: a visitor without a session. Fixed steps, not an agent.

The LLM only classifies the (already masked) message into one of five intents; code picks the
answer, which is always a fixed text or the company's own FAQ answer. Even if an injection fools
the classifier, the worst case is another of the five safe branches, and no text written by the
model ever reaches the visitor, so there is nothing for the output guardrail to check.
"""

import logging
from typing import Literal

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langsmith import trace
from pydantic import BaseModel

from cleo.agent.client_agent import MODEL, Escalation
from cleo.application import replies
from cleo.domain.tenant import FaqEntry, Tenant

logger = logging.getLogger(__name__)

PUBLIC_HANDOFF_REASON = "El visitante sin sesión pidió hablar con una persona."


class PublicIntent(BaseModel):
    """What the visitor wants. faq_number is the FAQ question that answers it (1 = the first)."""

    intent: Literal["GREETING", "FAQ", "PERSONAL", "OUT_OF_DOMAIN", "HUMAN"]
    faq_number: int | None = None


def classifier_prompt(tenant: Tenant, faq: list[FaqEntry]) -> str:
    """Only the FAQ questions go in, never the answers: the model has no text to copy."""
    questions = "\n".join(f"{n}. {entry.question}" for n, entry in enumerate(faq, start=1))
    return f"""\
You classify one message that a visitor without a session wrote in the chat of \
{tenant.display_name}, a debt collection company. The message is in Spanish. Texts in brackets, \
like [PERSONA_1], are hidden personal data.

Choose exactly one intent:
- GREETING: only a greeting or thanks, with no question ("hola", "buenas tardes", "gracias").
- PERSONAL: asks about their own debt, amounts, campaigns, agreement or no-debt certificate \
("¿cuánto debo?", "¿tengo descuento?", "quiero pagar mi deuda"). They must sign in for that.
- HUMAN: asks to talk to a person or an advisor, complains, or insults.
- FAQ: a general question about the company or its platform. Set faq_number to the number of \
the question below that asks the same thing. If no question asks the same thing (for example, \
offices, jobs or services not listed), leave faq_number empty: a related topic is not enough.
- OUT_OF_DOMAIN: not about the company at all (sports, weather, recipes, homework). Any \
question about the company itself is FAQ, even if no question below answers it.

FAQ questions:
{questions or "(none)"}
"""


async def reply(
    tenant: Tenant, text: str, faq: list[FaqEntry], model: BaseChatModel | None = None
) -> str | Escalation:
    """Cléo's answer to one masked message without a session. model=None uses OpenAI."""
    tags = [tenant.slug, "publico"]
    async with trace("public_turn", inputs={"text": text}, tags=tags) as run:
        try:
            intent = await _classify(tenant, text, faq, model)
        except Exception:
            # Network down or an answer outside the five intents: a fixed safe text.
            logger.exception("PÚBLICO classification failed for %s", tenant.slug)
            run.end(outputs={"intent": "ERROR"})
            return replies.safe_response(tenant)
        run.end(outputs=intent.model_dump())
        return _answer(tenant, intent, faq)


async def _classify(
    tenant: Tenant, text: str, faq: list[FaqEntry], model: BaseChatModel | None
) -> PublicIntent:
    llm = model or init_chat_model(MODEL, temperature=0)
    classifier = llm.with_structured_output(PublicIntent)
    messages = [("system", classifier_prompt(tenant, faq)), ("user", text)]
    result = await classifier.ainvoke(messages)
    return PublicIntent.model_validate(result)


def _answer(tenant: Tenant, intent: PublicIntent, faq: list[FaqEntry]) -> str | Escalation:
    """Code decides what the visitor reads."""
    match intent.intent:
        case "GREETING":
            return replies.greeting(tenant)
        case "PERSONAL":
            return replies.login_required(tenant)
        case "OUT_OF_DOMAIN":
            return replies.out_of_domain(tenant)
        case "HUMAN":
            return Escalation(PUBLIC_HANDOFF_REASON)
        case "FAQ":
            number = intent.faq_number
            if number is None or not 1 <= number <= len(faq):
                return replies.no_faq_match(tenant)
            # The company's own answer, word for word.
            return faq[number - 1].answer
