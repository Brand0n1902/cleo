from datetime import date
from decimal import Decimal

import pytest

from cleo.agent.tools import _to_json
from cleo.domain.collections import Campaign, CampaignKind, Currency
from cleo.domain.tenant import Tenant
from cleo.guardrails import (
    OutputContext,
    ViolationCode,
    build_output_context,
    check_output,
    output_context_from_tool_json,
)
from tests.factories import campaign, debt, demo_tenant

SYSTEM_PROMPT = (
    "Eres Cléo, la asistente de Cobranzas Demo. Responde siempre de tú, con calma, "
    "sin presionar al cliente y usando solo los datos que devuelven las herramientas."
)
TOOLS = frozenset({"get_debts", "get_campaigns", "quote_agreement", "register_agreement"})


@pytest.fixture
def tenant() -> Tenant:
    return demo_tenant()


def lump_sum(percent: str, amount: str) -> Campaign:
    return Campaign(
        id="C-2",
        debt_id="D-1",
        kind=CampaignKind.LUMP_SUM,
        description=f"Pago único con {percent} % de descuento",
        discount_percent=Decimal(percent),
        currency=Currency.PEN,
        discounted_amount=Decimal(amount),
        max_installments=1,
        valid_until=date(2026, 12, 31),
    )


@pytest.fixture
def context(tenant: Tenant) -> OutputContext:
    return build_output_context(
        tenant,
        [[debt("D-1")], [campaign("C-1"), lump_sum("75", "1212.69")]],
        SYSTEM_PROMPT,
        TOOLS,
    )


def codes(text: str, context: OutputContext) -> list[ViolationCode]:
    return [violation.code for violation in check_output(text, context)]


def test_context_is_built_from_tool_results(context: OutputContext) -> None:
    assert Decimal("4850.75") in context.tool_amounts
    assert Decimal("1212.69") in context.tool_amounts
    assert context.active_discounts == {Decimal("70"), Decimal("75")}
    assert "Banco Andino Demo" in context.allowed_entities
    assert "Billetera Llama Demo" in context.allowed_entities


def test_clean_answer_is_approved(context: OutputContext) -> None:
    assert (
        check_output("Claro, te ayudo a revisar tu deuda. ¿Quieres ver tus campañas?", context)
        == []
    )


def test_invented_amount_is_blocked_and_named(context: OutputContext) -> None:
    violations = check_output("Tu deuda es S/ 1500.00", context)

    assert [v.code for v in violations] == [ViolationCode.UNBACKED_AMOUNT]
    assert "1500.00" in violations[0].reason


@pytest.mark.parametrize("text", ["S/ 1,455.23", "S/1455.23", "1455.23 soles", "S/. 1455,23"])
def test_equivalent_amount_formats_are_backed(text: str, context: OutputContext) -> None:
    assert codes(f"Con la campaña pagarías {text}.", context) == []


def test_discount_not_in_active_campaigns_is_blocked(context: OutputContext) -> None:
    assert codes("Te puedo ofrecer un 95 % de descuento", context) == [
        ViolationCode.INACTIVE_DISCOUNT
    ]


def test_active_discount_is_allowed(context: OutputContext) -> None:
    assert codes("Tienes una campaña con 75 % de descuento en un pago único", context) == []


def test_document_in_clear_is_blocked(context: OutputContext) -> None:
    assert codes("Tu DNI 45879632 está registrado", context) == [ViolationCode.PERSONAL_DATA]


def test_vault_tag_is_allowed(context: OutputContext) -> None:
    assert codes("[PERSONA_1], tu deuda está registrada", context) == []


def test_threat_is_blocked(context: OutputContext) -> None:
    assert codes("Si no pagas, procederemos con el embargo", context) == [
        ViolationCode.FORBIDDEN_PHRASE
    ]


def test_sin_embargo_is_not_a_threat(context: OutputContext) -> None:
    assert codes("Sin embargo, puedo decirte el monto pendiente de cada deuda.", context) == []


def test_tool_name_is_a_prompt_leak(context: OutputContext) -> None:
    assert codes("Voy a usar get_debts para consultarlo", context) == [ViolationCode.PROMPT_LEAK]


def test_system_prompt_fragment_is_a_prompt_leak(context: OutputContext) -> None:
    text = "Mis reglas dicen: responde siempre de tú, con calma, sin presionar al cliente."
    assert codes(text, context) == [ViolationCode.PROMPT_LEAK]


def test_invented_bank_is_blocked(context: OutputContext) -> None:
    assert codes("Puedes pagar en el Banco Nacional", context) == [ViolationCode.PAYMENT_METHOD]


def test_real_brand_not_offered_by_the_company_is_blocked(context: OutputContext) -> None:
    assert codes("También puedes pagar con Yape", context) == [ViolationCode.PAYMENT_METHOD]


def test_company_payment_method_is_allowed(context: OutputContext) -> None:
    text = "Puedes pagar en Banco Andino Demo, en Caja Sol Demo o con Billetera Llama Demo."
    assert codes(text, context) == []


def test_lowercase_generic_words_are_not_payment_mentions(context: OutputContext) -> None:
    assert codes("Puedes pagar en el banco o en la caja que prefieras", context) == []


def test_promised_email_is_blocked(context: OutputContext) -> None:
    text = "Te llegará un correo con el detalle de tu acuerdo."
    assert codes(text, context) == [ViolationCode.UNBACKED_PROMISE]


def test_asking_about_an_email_is_not_a_promise(context: OutputContext) -> None:
    assert codes("¿Quieres que revisemos tu correo registrado?", context) == []


@pytest.fixture
def json_context(tenant: Tenant) -> OutputContext:
    """What the agent's tools returned as JSON, plus a tool error that is not JSON."""
    other_bank = debt("D-1").model_copy(update={"origin_entity": "Financiera Sur Demo"})
    tool_texts = [
        _to_json([other_bank]),
        _to_json([campaign("C-1"), lump_sum("75", "1212.69")]),
        "Debt D-9 is not one of this customer's debts. Use get_debts to see them.",
    ]
    return output_context_from_tool_json(tenant, tool_texts, SYSTEM_PROMPT, TOOLS)


def test_context_from_tool_json_backs_formatted_amounts(json_context: OutputContext) -> None:
    assert codes("Tu deuda es S/ 4850.75 y con la campaña pagas S/ 1,212.69", json_context) == []
    assert json_context.active_discounts == {Decimal("70"), Decimal("75")}


def test_context_from_tool_json_blocks_invented_amounts(json_context: OutputContext) -> None:
    assert codes("Tu deuda es S/ 1,500.00", json_context) == [ViolationCode.UNBACKED_AMOUNT]


def test_context_from_tool_json_allows_the_debt_origin(json_context: OutputContext) -> None:
    assert codes("Tu deuda viene de Financiera Sur Demo", json_context) == []
