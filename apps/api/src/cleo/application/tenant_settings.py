"""What a company edits about itself: profile, chat color, FAQ and payment methods.

Checks raise InvalidSettings with a Spanish message the platform shows as is.
"""

import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel

from cleo.domain.tenant import DayHours

DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
DAY_NAMES = dict(
    zip(
        DAYS,
        ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
        strict=True,
    )
)
# White text on the chat color must be readable (docs/diseno.md §1 and §7).
MIN_CONTRAST = 4.5
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InvalidSettings(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ProfileIn(BaseModel):
    name: str
    description: str = ""
    assistant_name: str
    chat_color: str
    timezone: str
    business_hours: list[DayHours]
    phone: str = ""
    whatsapp: str = ""
    email: str = ""
    judicial_contact: str = ""


class FaqIn(BaseModel):
    question: str
    answer: str


class PaymentMethodIn(BaseModel):
    name: str
    instructions: str


def contrast_with_white(hex_color: str) -> float:
    """WCAG 2.1 contrast ratio between white and `hex_color` (#RRGGBB)."""
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return 1.05 / (luminance + 0.05)


def check_profile(profile: ProfileIn) -> ProfileIn:
    """The profile with its texts trimmed, or InvalidSettings."""
    clean = profile.model_copy(
        update={
            field: value.strip()
            for field, value in profile.model_dump().items()
            if isinstance(value, str)
        }
    )
    _required(clean.name, "el nombre de la empresa", 120)
    _required(clean.assistant_name, "el nombre del asistente", 60)
    _max(clean.phone, "El teléfono", 40)
    _max(clean.whatsapp, "El WhatsApp", 40)
    _max(clean.email, "El correo", 254)
    if clean.email and not _EMAIL.match(clean.email):
        raise InvalidSettings("Revisa el correo: no tiene forma de correo.")
    check_chat_color(clean.chat_color)
    try:
        ZoneInfo(clean.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        raise InvalidSettings("Elige una zona horaria válida.") from None
    hours = [h.model_copy(update={"day": h.day.upper()}) for h in clean.business_hours]
    if not hours:
        raise InvalidSettings("Elige al menos un día de atención.")
    days = [h.day for h in hours]
    if any(day not in DAYS for day in days) or len(set(days)) != len(days):
        raise InvalidSettings("Los días de atención no son válidos.")
    for h in hours:
        if h.opens >= h.closes:
            raise InvalidSettings(
                f"El {DAY_NAMES[h.day]}, la hora de apertura debe ser anterior a la de cierre."
            )
    # Days keep the week's order, whatever order they came in.
    return clean.model_copy(
        update={"business_hours": sorted(hours, key=lambda h: DAYS.index(h.day))}
    )


def check_chat_color(color: str) -> None:
    if not _HEX.match(color):
        raise InvalidSettings("El color del chat debe tener el formato #RRGGBB.")
    if contrast_with_white(color) < MIN_CONTRAST:
        raise InvalidSettings(
            "Con ese color el texto blanco del chat no se leería bien. "
            "Elige un tono más oscuro (contraste mínimo 4.5:1)."
        )


def check_faq(item: FaqIn) -> FaqIn:
    question, answer = item.question.strip(), item.answer.strip()
    _required(question, "la pregunta")
    _required(answer, "la respuesta")
    return FaqIn(question=question, answer=answer)


def check_payment_method(item: PaymentMethodIn) -> PaymentMethodIn:
    name, instructions = item.name.strip(), item.instructions.strip()
    _required(name, "el nombre del medio de pago", 120)
    _required(instructions, "las instrucciones de pago")
    return PaymentMethodIn(name=name, instructions=instructions)


def _required(value: str, label: str, max_length: int | None = None) -> None:
    if not value:
        raise InvalidSettings(f"Completa {label}.")
    if max_length:
        _max(value, label[0].upper() + label[1:], max_length)


def _max(value: str, label: str, max_length: int) -> None:
    if len(value) > max_length:
        raise InvalidSettings(f"{label} admite hasta {max_length} caracteres.")
