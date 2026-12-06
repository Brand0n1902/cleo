"""The CLIENTE agent: built per company and run for one customer turn.

Registering an agreement pauses the graph before the tool runs (rule C8). Code, not the model,
builds the summary from the company's quote and decides whether the customer's answer is a «sí».
Handing over to a person ends the turn with an Escalation; the router does the handoff.
Every text the model writes passes the output guardrail: one retry, then a fixed safe answer.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, SummarizationMiddleware
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, RemoveMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from langsmith import trace

from cleo import guardrails
from cleo.agent.memory import make_summarizer, tool_data_in
from cleo.agent.prompts import client_system_prompt
from cleo.agent.tools import ClientContext, client_tools, escalate_to_human
from cleo.agent.tracing import trace_block
from cleo.application import agreements, customer_data
from cleo.application.chat import is_confirmation
from cleo.application.errors import AgreementRejected, DebtNotFound
from cleo.application.replies import agreement_summary, fallback, out_of_domain, safe_response
from cleo.domain.tenant import Tenant

MODEL = "openai:gpt-4o-mini"
# Times the model may ask to register in one turn after code rejected its previous request.
MAX_REGISTER_ATTEMPTS = 3
# Times the model may rewrite an answer the output guardrail blocked, before the safe answer.
MAX_OUTPUT_RETRIES = 1
# Memory: past this size the older messages become a two-part summary (agent/memory.py); the
# newest ones stay whole. A debts JSON weighs far more than a «sí», hence tokens, not messages.
SUMMARY_TRIGGER_TOKENS = 4000
SUMMARY_KEEP_MESSAGES = 12


@dataclass(frozen=True)
class Escalation:
    """The model decided a person must continue; reason is what the advisor reads."""

    reason: str


class _NotRegistrable(Exception):
    """Why the agreement the model asked for cannot be shown to the customer."""


def build_client_agent(
    tenant: Tenant,
    available: frozenset[str],
    checkpointer: BaseCheckpointSaver[Any],
    today: date,
    model: BaseChatModel | None = None,
) -> CompiledStateGraph[Any, Any, Any, Any]:
    """model=None uses OpenAI; tests pass a fake model so they never reach the network."""
    llm = model or init_chat_model(MODEL, temperature=0)
    return create_agent(
        llm,
        tools=client_tools(available),
        system_prompt=client_system_prompt(tenant, today),
        context_schema=ClientContext,
        middleware=[
            SummarizationMiddleware(
                llm,
                trigger=("tokens", SUMMARY_TRIGGER_TOKENS),
                keep=("messages", SUMMARY_KEEP_MESSAGES),
                summarizer=make_summarizer(llm),
                trim_tokens_to_summarize=None,  # the summarizer needs the tools' results too
            ),
            # Stops the graph right before register_agreement runs and waits for a decision.
            HumanInTheLoopMiddleware(
                interrupt_on={"register_agreement": {"allowed_decisions": ["approve", "reject"]}}
            ),
        ],
        checkpointer=checkpointer,
    )


async def reply(
    tenant: Tenant,
    thread_id: UUID,
    text: str,
    context: ClientContext,
    available: frozenset[str],
    checkpointer: BaseCheckpointSaver[Any],
    model: BaseChatModel | None = None,
) -> str | Escalation:
    """Cléo's answer to one (already masked) customer message. CompanyUnavailable propagates.

    One LangSmith trace per turn: the agent's runs, any guardrail block and its retry inside."""
    tags = [tenant.slug, "cliente"]
    metadata = {"tenant": tenant.slug}
    async with trace("client_turn", inputs={"text": text}, tags=tags, metadata=metadata) as run:
        answer = await _turn(tenant, thread_id, text, context, available, checkpointer, model)
        shown = answer if isinstance(answer, str) else f"Escalation: {answer.reason}"
        run.end(outputs={"answer": shown})
        return answer


async def _turn(
    tenant: Tenant,
    thread_id: UUID,
    text: str,
    context: ClientContext,
    available: frozenset[str],
    checkpointer: BaseCheckpointSaver[Any],
    model: BaseChatModel | None,
) -> str | Escalation:
    agent = build_client_agent(tenant, available, checkpointer, context.today, model)
    # Only the company and the level go to LangSmith, never the customer_ref.
    config: RunnableConfig = {
        "configurable": {"thread_id": str(thread_id)},
        "tags": [tenant.slug, "cliente"],
        "metadata": {"tenant": tenant.slug},
    }

    state = await agent.aget_state(config)
    if state.interrupts:
        # The previous answer was the summary: only a «sí» recognized by code registers it.
        if is_confirmation(text):
            decision: dict[str, str] = {"type": "approve"}
        else:
            decision = {"type": "reject", "message": f"The customer did not confirm: {text}"}
        result = await agent.ainvoke(
            Command(resume={"decisions": [decision]}), config, context=context
        )
    else:
        message = {"role": "user", "content": text}
        result = await agent.ainvoke({"messages": [message]}, config, context=context)

    register_attempts = output_retries = 0
    while True:
        interrupts = result.get("__interrupt__")
        if interrupts:
            if register_attempts == MAX_REGISTER_ATTEMPTS:
                return fallback(tenant)
            register_attempts += 1
            args = interrupts[0].value["action_requests"][0]["args"]
            try:
                # The summary is written by code, so it does not go through the output guardrail.
                return await _summary(tenant, args, context)
            except _NotRegistrable as reason:
                # The model hears why and explains it, or fixes the request and asks again.
                rejection = {"type": "reject", "message": str(reason)}
                result = await agent.ainvoke(
                    Command(resume={"decisions": [rejection]}), config, context=context
                )
            continue

        last = result["messages"][-1]
        if isinstance(last, ToolMessage) and last.name == escalate_to_human.name:
            return Escalation(str(last.text))
        violations = guardrails.check_output(
            last.text, _output_context(tenant, available, context.today, result["messages"])
        )
        if not violations:
            return str(last.text)
        trace_block(tenant, "output_guardrail", str(last.text), [v.code for v in violations])
        if output_retries == MAX_OUTPUT_RETRIES:
            # Memory keeps what the customer saw, never the blocked text.
            safe = safe_response(tenant)
            await agent.aupdate_state(
                config, {"messages": [RemoveMessage(id=str(last.id)), AIMessage(safe)]}
            )
            return safe
        output_retries += 1
        retry = [RemoveMessage(id=str(last.id)), _retry_note(violations)]
        result = await agent.ainvoke({"messages": retry}, config, context=context)


def _output_context(
    tenant: Tenant, available: frozenset[str], today: date, messages: list[AnyMessage]
) -> guardrails.OutputContext:
    """What the answer may mention: whatever the tools returned in the whole conversation,
    including the results a memory summary kept word for word."""
    tool_texts = [str(m.text) for m in messages if isinstance(m, ToolMessage)]
    return guardrails.output_context_from_tool_json(
        tenant,
        [*tool_texts, *tool_data_in(messages)],
        _secret_instructions(client_system_prompt(tenant, today), tenant),
        (t.name for t in client_tools(available)),
    )


def _secret_instructions(prompt: str, tenant: Tenant) -> str:
    """The prompt without the texts the model may repeat word for word (the out-of-domain answer
    and how to pay), so copying them is not a prompt leak."""
    for allowed in (out_of_domain(tenant), *(m.how for m in tenant.payment_methods)):
        prompt = prompt.replace(allowed, "")
    return prompt


def _retry_note(violations: list[guardrails.Violation]) -> dict[str, str]:
    reasons = " ".join(v.reason for v in violations)
    return {
        "role": "system",
        "content": (
            f"Your previous answer was not shown to the customer: {reasons} "
            "Answer the customer's last message again without that problem. Never calculate "
            "amounts or promise anything a tool did not return. Do not mention this note."
        ),
    }


async def _summary(tenant: Tenant, args: dict[str, Any], ctx: ClientContext) -> str:
    """The plan to confirm, quoted again by the company with the model's arguments."""
    try:
        debt_id = str(args["debt_id"])
        campaign_id = str(args["campaign_id"])
        installments = int(args["installments"])
        first_payment_date = date.fromisoformat(str(args["first_payment_date"]))
    except (KeyError, ValueError) as error:
        raise _NotRegistrable(f"Invalid arguments ({error}). Dates are YYYY-MM-DD.") from error
    try:
        # get_campaigns keeps only the active ones (rule C7).
        campaigns = await customer_data.get_campaigns(
            ctx.customer_ref, debt_id, ctx.debts, ctx.campaigns, ctx.today
        )
        campaign = next((c for c in campaigns if c.id == campaign_id), None)
        if campaign is None:
            raise _NotRegistrable(f"Campaign {campaign_id} is not active for debt {debt_id}.")
        quote = await agreements.quote_agreement(
            ctx.customer_ref, debt_id, campaign_id, installments, ctx.debts, ctx.agreements
        )
    except DebtNotFound as error:
        raise _NotRegistrable(f"Debt {error.debt_id} is not one of this customer's.") from error
    except AgreementRejected as error:
        raise _NotRegistrable(f"The company rejected it ({error.code}): {error.message}") from error
    return agreement_summary(tenant, quote, campaign, first_payment_date)
