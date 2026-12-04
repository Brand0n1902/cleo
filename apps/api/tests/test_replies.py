import re

import pytest

from cleo.application import replies
from cleo.domain.tenant import Tenant
from tests.factories import demo_tenant

AMOUNT = re.compile(r"(S/|US\$)\s?\d")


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


def test_judicial_includes_the_judicial_contact(tenant: Tenant) -> None:
    assert tenant.support.judicial_contact in replies.judicial(tenant)


def test_business_hours_are_written_from_the_configuration(tenant: Tenant) -> None:
    hours = replies.business_hours_text(tenant.support.business_hours)

    assert hours == "de lunes a viernes, de 9:00 a 18:30"
    assert hours in replies.callback(tenant, "WhatsApp")


def test_every_reply_is_informal_and_without_amounts(tenant: Tenant) -> None:
    texts = [
        replies.empty_message(),
        replies.message_too_long(),
        replies.manipulation(),
        replies.out_of_domain(tenant),
        replies.login_required(tenant),
        replies.safe_response(tenant),
        replies.fallback(tenant),
        replies.live_handoff(),
        replies.callback(tenant, "llamada"),
        replies.sensitive(tenant),
        replies.judicial(tenant),
    ]

    for text in texts:
        assert not AMOUNT.search(text)
        assert "usted" not in text.lower()
