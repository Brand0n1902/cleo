"""Conversation rules that need no database: identity token, handoff kind, labels, privacy."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from cleo.application import chat
from cleo.infrastructure.vault import InMemoryVaultRepository
from tests.factories import demo_tenant

SECRET = "test-identity-secret-0123456789abcdef"
TENANT = demo_tenant()  # Mon-Fri 9:00-18:30, Sat 9:00-13:00, America/Lima (UTC-5)


def token(**claims: object) -> str:
    base: dict[str, object] = {
        "tenant": TENANT.slug,
        "customer_ref": "cust-001",
        "exp": datetime.now(UTC) + timedelta(minutes=15),
    }
    return jwt.encode({**base, **claims}, SECRET, algorithm="HS256")


def test_valid_token_gives_the_customer_ref() -> None:
    assert chat.read_identity_token(token(), TENANT.slug, SECRET) == "cust-001"


def test_invalid_tokens_mean_no_session() -> None:
    expired = token(exp=datetime.now(UTC) - timedelta(minutes=1))
    altered = token()[:-2] + "xx"
    foreign = token(tenant="otra-empresa")
    without_ref = token(customer_ref="")
    wrong_key = jwt.encode(
        {"tenant": TENANT.slug, "customer_ref": "x", "exp": datetime.now(UTC) + timedelta(hours=1)},
        "another-secret-of-enough-length-0123456789",
        algorithm="HS256",
    )
    no_exp = jwt.encode({"tenant": TENANT.slug, "customer_ref": "x"}, SECRET, algorithm="HS256")

    for value in (expired, altered, foreign, without_ref, wrong_key, no_exp, "basura", None):
        assert chat.read_identity_token(value, TENANT.slug, SECRET) is None


def test_without_a_configured_secret_nobody_has_a_session() -> None:
    assert chat.read_identity_token(token(), TENANT.slug, None) is None


def lima(day: int, hour: int, minute: int = 0) -> datetime:
    # 2026-12-07 is a Monday; Lima is UTC-5 all year.
    return datetime(2026, 12, day, hour + 5, minute, tzinfo=UTC)


def test_live_only_with_someone_available_inside_business_hours() -> None:
    tuesday_10 = lima(8, 10)
    assert chat.handoff_kind(TENANT, True, tuesday_10) == "LIVE"
    assert chat.handoff_kind(TENANT, False, tuesday_10) == "CALLBACK"


def test_callback_outside_business_hours() -> None:
    assert chat.handoff_kind(TENANT, True, lima(13, 10)) == "CALLBACK"  # Sunday
    assert chat.handoff_kind(TENANT, True, lima(8, 8, 59)) == "CALLBACK"
    assert chat.handoff_kind(TENANT, True, lima(8, 18, 30)) == "CALLBACK"
    assert chat.handoff_kind(TENANT, True, lima(8, 18, 29)) == "LIVE"


def test_saturday_has_its_own_hours() -> None:
    assert chat.handoff_kind(TENANT, True, lima(12, 11)) == "LIVE"  # Saturday 11:00
    assert chat.handoff_kind(TENANT, True, lima(12, 12, 59)) == "LIVE"
    assert chat.handoff_kind(TENANT, True, lima(12, 13)) == "CALLBACK"
    assert chat.handoff_kind(TENANT, True, lima(12, 15)) == "CALLBACK"


def test_callback_channel_prefers_whatsapp() -> None:
    assert chat.callback_channel(TENANT) == "WhatsApp"
    no_whatsapp = TENANT.model_copy(
        update={"support": TENANT.support.model_copy(update={"whatsapp": ""})}
    )
    assert chat.callback_channel(no_whatsapp) == "teléfono"


def test_start_of_day_is_midnight_in_the_company_time_zone() -> None:
    start = chat.start_of_day(TENANT, lima(8, 2))  # 07:00 UTC
    assert start.astimezone(UTC) == datetime(2026, 12, 8, 5, 0, tzinfo=UTC)


def test_customer_label_never_shows_more_than_a_short_reference() -> None:
    assert chat.customer_label(None) == "Visitante sin sesión"
    assert chat.customer_label("7f3c2a9e-1b2d-4c5e-9f00-ab12cd34ef56") == "Cliente ···34ef56"


async def test_text_is_stored_masked_and_read_back_rehydrated() -> None:
    vault = InMemoryVaultRepository()
    thread_id = uuid4()

    masked = await chat.mask_text(vault, thread_id, "mi DNI es 45879632")
    again = await chat.mask_text(vault, thread_id, "repito: DNI 45879632")
    message = chat.ChatMessage(1, "CUSTOMER", masked, datetime.now(UTC))
    [rehydrated] = await chat.rehydrate_messages(vault, thread_id, [message])

    assert masked == "mi DNI es [DNI_1]"
    assert again == "repito: DNI [DNI_1]"
    assert rehydrated.text == "mi DNI es 45879632"


@pytest.mark.parametrize(
    "text",
    [
        "sí",
        "Si",  # no accent, capital letter: how people type on the phone
        "SÍ!",
        "¡Sí!",
        "  sí.  ",
        "confirmo",
        "acepto",
        "De  acuerdo",  # extra inner space
        "dale",
        "OK",
        "siii",  # repeated letters
        "daleee",
        "sí quiero",  # every word is affirmative or a harmless filler
        "sí, acepto",
        "claro que sí",
        "por supuesto",
        "sí, está bien",
        "ya, dale",  # "ya" is a common yes in Peru
    ],
)
def test_a_clear_yes_confirms_the_agreement(text: str) -> None:
    assert chat.is_confirmation(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "no",
        "sí, pero en 6 cuotas",  # a yes with a condition is a new request
        "si me rebajan más, sí",  # "si" as "if", not as "yes"
        "si quiero 6 cuotas",  # asks for another plan
        "sí, no sé",
        "¿sí?",  # a question, not an answer
        "de",  # only fillers, no affirmative word
        "quiero",
        "confimo",  # misspelled words are not guessed: Cléo asks again
        "mejor otro día",
        "",
        "   ",
    ],
)
def test_anything_else_does_not_confirm(text: str) -> None:
    assert chat.is_confirmation(text) is False


def test_today_is_the_company_day_not_the_server_day() -> None:
    # 01:00 UTC on Dec 6 is still 20:00 on Dec 5 in Lima.
    now = datetime(2026, 12, 6, 1, 0, tzinfo=UTC)

    assert chat.local_today(demo_tenant(), now) == date(2026, 12, 5)
