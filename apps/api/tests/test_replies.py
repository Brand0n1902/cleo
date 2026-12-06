import re
from datetime import date, time
from decimal import Decimal

import pytest

from cleo.application import replies
from cleo.domain.collections import AgreementQuote, Currency
from cleo.domain.tenant import BusinessHours, DayHours, Tenant
from tests.factories import campaign, demo_tenant

AMOUNT = re.compile(r"(S/|US\$)\s?\d")
FIRST_PAYMENT = date(2026, 12, 15)


@pytest.fixture
def tenant() -> Tenant:
    return demo_tenant()


def test_out_of_domain_is_the_exact_text(tenant: Tenant) -> None:
    assert replies.out_of_domain(tenant) == (
        "Solo puedo ayudarte con tu deuda, tu constancia de no adeudo y el uso de la "
        "plataforma de Cobranzas Demo."
    )


def test_fallback_has_the_company_contacts_and_no_amounts(tenant: Tenant) -> None:
    text = replies.fallback(tenant)

    assert "01 555 0199" in text
    assert "900 000 199" in text
    assert not AMOUNT.search(text)


def test_escalation_intro_names_the_company(tenant: Tenant) -> None:
    assert replies.escalation_intro(tenant) == (
        "Entiendo. Para ayudarte mejor, te paso con una persona del equipo de Cobranzas Demo."
    )


def test_judicial_includes_the_judicial_contact(tenant: Tenant) -> None:
    assert tenant.support.judicial_contact in replies.judicial(tenant)


def test_business_hours_are_written_from_the_configuration(tenant: Tenant) -> None:
    hours = replies.business_hours_text(tenant.support.business_hours)

    assert hours == "de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00"
    assert replies.callback(tenant, "WhatsApp") == (
        "Te contactaremos por WhatsApp de lunes a viernes, de 9:00 a 18:30, y el sábado, "
        "de 9:00 a 13:00."
    )


def hours_of(*days: tuple[str, str, str]) -> BusinessHours:
    return BusinessHours(
        days=tuple(
            DayHours(day=d, opens=time.fromisoformat(o), closes=time.fromisoformat(c))
            for d, o, c in days
        )
    )


def test_one_group_of_days_with_the_same_hours() -> None:
    weekdays = hours_of(*((d, "09:00", "18:00") for d in ("MON", "TUE", "WED", "THU", "FRI")))
    assert replies.business_hours_text(weekdays) == "de lunes a viernes, de 9:00 a 18:00"


def test_separate_days_are_written_one_by_one() -> None:
    hours = hours_of(
        ("MON", "09:00", "13:00"), ("WED", "09:00", "13:00"), ("FRI", "15:00", "18:00")
    )
    assert replies.business_hours_text(hours) == (
        "el lunes, de 9:00 a 13:00, el miércoles, de 9:00 a 13:00, y el viernes, de 15:00 a 18:00"
    )


def test_public_texts_name_the_company(tenant: Tenant) -> None:
    assert tenant.assistant_name in replies.greeting(tenant)
    assert tenant.display_name in replies.greeting(tenant)
    assert tenant.display_name in replies.no_faq_match(tenant)
    assert "Hablar con una persona" in replies.no_faq_match(tenant)


def test_every_reply_is_informal_and_without_amounts(tenant: Tenant) -> None:
    texts = [
        replies.empty_message(),
        replies.message_too_long(),
        replies.manipulation(),
        replies.out_of_domain(tenant),
        replies.login_required(tenant),
        replies.greeting(tenant),
        replies.no_faq_match(tenant),
        replies.safe_response(tenant),
        replies.fallback(tenant),
        replies.live_handoff(),
        replies.escalation_intro(tenant),
        replies.callback(tenant, "llamada"),
        replies.sensitive(tenant),
        replies.judicial(tenant),
    ]

    for text in texts:
        assert not AMOUNT.search(text)
        assert "usted" not in text.lower()


def quote(
    amount: str = "1455.23",
    installments: int = 3,
    monthly: str = "485.08",
    last: str = "485.07",
    currency: Currency = Currency.PEN,
) -> AgreementQuote:
    """A quote as the company calculates it (the summary never recalculates it)."""
    return AgreementQuote(
        debt_id="D-1",
        campaign_id="C-1",
        currency=currency,
        amount=Decimal(amount),
        installments=installments,
        monthly_amount=Decimal(monthly),
        last_installment_amount=Decimal(last),
    )


def test_summary_of_installments_has_the_exact_quote(tenant: Tenant) -> None:
    text = replies.agreement_summary(tenant, quote(), campaign("C-1"), FIRST_PAYMENT)

    assert "S/ 1,455.23" in text
    assert "70 %" in text
    assert "3 cuotas" in text
    assert "S/ 485.08" in text
    assert "S/ 485.07" in text
    assert "15 de diciembre de 2026" in text
    for method in tenant.payment_methods:
        assert method.name in text
    assert text.endswith("¿Confirmas la negociación? Responde «sí» para registrarla.")
    assert "usted" not in text.lower()


def test_summary_comes_in_three_blocks(tenant: Tenant) -> None:
    text = replies.agreement_summary(tenant, quote(), campaign("C-1"), FIRST_PAYMENT)

    plan, where, question = text.split("\n\n")
    assert plan.startswith("Este es el resumen de tu negociación:")
    assert "S/ 1,455.23" in plan and "S/ 485.08" in plan and "15 de diciembre de 2026" in plan
    assert where.startswith("Dónde pagar:")
    for method in tenant.payment_methods:
        assert method.name in where
    assert question == "¿Confirmas la negociación? Responde «sí» para registrarla."


def test_equal_installments_are_said_once(tenant: Tenant) -> None:
    even = quote(amount="1500.00", monthly="500.00", last="500.00")

    text = replies.agreement_summary(tenant, even, campaign("C-1"), FIRST_PAYMENT)

    assert "3 cuotas" in text
    assert "S/ 500.00" in text
    assert "última" not in text


def test_single_payment_does_not_talk_about_installments(tenant: Tenant) -> None:
    single = quote(installments=1, monthly="1455.23", last="1455.23")

    text = replies.agreement_summary(tenant, single, campaign("C-1"), FIRST_PAYMENT)

    assert "un solo pago" in text
    assert "S/ 1,455.23" in text
    assert "cuota" not in text


def test_dollar_debts_use_the_dollar_sign(tenant: Tenant) -> None:
    in_dollars = quote(currency=Currency.USD)

    text = replies.agreement_summary(tenant, in_dollars, campaign("C-1"), FIRST_PAYMENT)

    assert "US$ 1,455.23" in text
    assert "S/" not in text
