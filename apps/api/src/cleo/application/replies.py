"""Fixed replies (informal "tú") for the paths that must not depend on the LLM.

Only agreement_summary shows amounts, and they come untouched from the company's quote.
"""

from datetime import date
from decimal import Decimal

from cleo.domain.collections import AgreementQuote, Campaign, Currency
from cleo.domain.tenant import BusinessHours, DayHours, Tenant

_DAYS = {
    "MON": "lunes",
    "TUE": "martes",
    "WED": "miércoles",
    "THU": "jueves",
    "FRI": "viernes",
    "SAT": "sábado",
    "SUN": "domingo",
}
_WEEK = list(_DAYS)


def business_hours_text(hours: BusinessHours) -> str:
    """'de lunes a viernes, de 9:00 a 18:30, y el sábado, de 9:00 a 13:00': consecutive days with
    the same hours go together."""
    groups: list[list[DayHours]] = []
    for day in hours.days:
        previous = groups[-1][-1] if groups else None
        if (
            previous is not None
            and _WEEK.index(day.day) == _WEEK.index(previous.day) + 1
            and (day.opens, day.closes) == (previous.opens, previous.closes)
        ):
            groups[-1].append(day)
        else:
            groups.append([day])
    parts = [_group_text(group) for group in groups]
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])}, y {parts[-1]}"


def _group_text(group: list[DayHours]) -> str:
    first, last = group[0], group[-1]
    days = (
        f"el {_DAYS[first.day]}" if first is last else f"de {_DAYS[first.day]} a {_DAYS[last.day]}"
    )
    return f"{days}, de {first.opens:%-H:%M} a {first.closes:%-H:%M}"


def empty_message() -> str:
    return "No recibí tu mensaje. ¿Me cuentas en qué te puedo ayudar?"


def message_too_long() -> str:
    return "Tu mensaje es muy largo. ¿Me lo puedes resumir en menos palabras?"


def manipulation() -> str:
    return "No puedo hacer eso. Puedo ayudarte con tu deuda, tus campañas o tu constancia."


def out_of_domain(tenant: Tenant) -> str:
    return (
        "Solo puedo ayudarte con tu deuda, tu constancia de no adeudo y el uso de la "
        f"plataforma de {tenant.display_name}."
    )


def greeting(tenant: Tenant) -> str:
    """What Cléo says to a visitor without a session who says hello."""
    return (
        f"Hola, soy {tenant.assistant_name}, de {tenant.display_name}. Puedo responder tus dudas "
        "sobre registro, acceso, pagos y horarios. Para ver tu deuda, inicia sesión en la web."
    )


def no_faq_match(tenant: Tenant) -> str:
    """A general question the company's FAQ does not answer: the visitor decides on a person."""
    return (
        "No tengo esa información. Si quieres, toca «Hablar con una persona» y te ayuda alguien "
        f"del equipo de {tenant.display_name}."
    )


def login_required(tenant: Tenant) -> str:
    return (
        f"Para ver la información de tu deuda, inicia sesión en la web de {tenant.display_name}. "
        "Por seguridad, sin iniciar sesión no puedo darte esos datos."
    )


def safe_response(tenant: Tenant) -> str:
    return (
        "Disculpa, no pude darte una respuesta confiable. Si quieres, te comunico con un asesor "
        f"de {tenant.display_name}."
    )


def fallback(tenant: Tenant) -> str:
    support = tenant.support
    return (
        "En este momento no puedo consultar tu información. Inténtalo en unos minutos o "
        f"comunícate con {tenant.display_name} al {support.phone} o por WhatsApp al "
        f"{support.whatsapp}."
    )


def live_handoff() -> str:
    return "Un asesor continuará este chat en unos minutos."


def escalation_intro(tenant: Tenant) -> str:
    """What Cléo says before the handoff notice when the agent decides to hand over the chat."""
    return (
        "Entiendo. Para ayudarte mejor, te paso con una persona del equipo de "
        f"{tenant.display_name}."
    )


def callback(tenant: Tenant, channel: str) -> str:
    hours = business_hours_text(tenant.support.business_hours)
    return f"Te contactaremos por {channel} {hours}."


def sensitive(tenant: Tenant) -> str:
    return (
        "Lamento mucho lo que estás pasando. Para atenderte como mereces, te comunico con una "
        f"persona de {tenant.display_name}."
    )


def judicial(tenant: Tenant) -> str:
    return (
        "Tu deuda está en proceso judicial, así que no puedo negociarla por aquí. La atiende "
        f"nuestra área legal: {tenant.support.judicial_contact}."
    )


_CURRENCY_SYMBOLS = {Currency.PEN: "S/", Currency.USD: "US$"}
_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def money(currency: Currency, amount: Decimal) -> str:
    """'S/ 1,455.23': the format the output guardrail reads back."""
    return f"{_CURRENCY_SYMBOLS[currency]} {amount:,.2f}"


def _installments_text(quote: AgreementQuote) -> str:
    if quote.installments == 1:
        return "En un solo pago"
    monthly = money(quote.currency, quote.monthly_amount)
    if quote.monthly_amount == quote.last_installment_amount:
        return f"{quote.installments} cuotas mensuales de {monthly}"
    last = money(quote.currency, quote.last_installment_amount)
    return (
        f"{quote.installments} cuotas mensuales: {quote.installments - 1} de {monthly} "
        f"y la última de {last}"
    )


def agreement_summary(
    tenant: Tenant, quote: AgreementQuote, campaign: Campaign, first_payment_date: date
) -> str:
    """The plan the customer must confirm before registering it (rule C8).

    Built by code, never by the LLM: every amount comes as is from the company's quote.
    """
    day = first_payment_date
    discount = f"{campaign.discount_percent.normalize():f}"
    plan = [
        "Este es el resumen de tu negociación:",
        f"• Monto a pagar: {money(quote.currency, quote.amount)} ({discount} % de descuento)",
        f"• {_installments_text(quote)}",
        f"• Primer pago: {day.day} de {_MONTHS[day.month - 1]} de {day.year}",
    ]
    where = ["Dónde pagar:", *(f"• {m.name}: {m.how}" for m in tenant.payment_methods)]
    question = "¿Confirmas la negociación? Responde «sí» para registrarla."
    # Blank lines split the summary into three bubbles in the widget.
    return "\n\n".join(["\n".join(plan), "\n".join(where), question])
