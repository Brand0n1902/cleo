from datetime import time

import pytest

from cleo.application.tenant_settings import (
    FaqIn,
    InvalidSettings,
    PaymentMethodIn,
    ProfileIn,
    check_faq,
    check_payment_method,
    check_profile,
    contrast_with_white,
)


def profile(**changes: object) -> ProfileIn:
    values: dict[str, object] = {
        "name": "Cobranzas Demo",
        "assistant_name": "Cléo",
        "chat_color": "#1D4ED8",
        "timezone": "America/Lima",
        "business_days": ["MON", "TUE"],
        "opens_at": time(9),
        "closes_at": time(18, 30),
        "email": "atencion@cobranzasdemo.example",
    }
    return ProfileIn.model_validate(values | changes)


def test_contrast_matches_the_design_system() -> None:
    assert contrast_with_white("#1D4ED8") == pytest.approx(6.7, abs=0.05)
    assert contrast_with_white("#38BDF8") < 4.5
    assert contrast_with_white("#000000") == pytest.approx(21)


def test_valid_profile_is_trimmed_and_days_follow_the_week() -> None:
    clean = check_profile(profile(name="  Cobranzas Demo ", business_days=["fri", "MON"]))

    assert clean.name == "Cobranzas Demo"
    assert clean.business_days == ["MON", "FRI"]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"name": "  "}, "Completa el nombre de la empresa."),
        ({"assistant_name": ""}, "Completa el nombre del asistente."),
        ({"opens_at": time(18), "closes_at": time(9)}, "apertura debe ser anterior"),
        ({"opens_at": time(9), "closes_at": time(9)}, "apertura debe ser anterior"),
        ({"timezone": "Marte/Base"}, "zona horaria"),
        ({"business_days": []}, "al menos un día"),
        ({"business_days": ["MON", "MON"]}, "días de atención no son válidos"),
        ({"business_days": ["LUN"]}, "días de atención no son válidos"),
        ({"email": "sin-arroba"}, "correo"),
        ({"chat_color": "#38BDF8"}, "no se leería bien"),
        ({"chat_color": "azul"}, "#RRGGBB"),
        ({"name": "x" * 121}, "hasta 120 caracteres"),
    ],
)
def test_invalid_profile_is_rejected_with_a_message(
    changes: dict[str, object], message: str
) -> None:
    with pytest.raises(InvalidSettings) as error:
        check_profile(profile(**changes))

    assert message in error.value.message


def test_email_is_optional() -> None:
    assert check_profile(profile(email="")).email == ""


def test_list_items_need_both_texts() -> None:
    assert check_faq(FaqIn(question=" ¿Pago? ", answer=" Sí ")) == FaqIn(
        question="¿Pago?", answer="Sí"
    )
    with pytest.raises(InvalidSettings, match="respuesta"):
        check_faq(FaqIn(question="¿Pago?", answer=" "))
    with pytest.raises(InvalidSettings, match="instrucciones"):
        check_payment_method(PaymentMethodIn(name="Banco", instructions=""))
