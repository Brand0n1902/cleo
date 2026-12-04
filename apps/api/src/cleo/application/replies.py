"""Fixed replies (informal "tú", no amounts) for the paths that must not depend on the LLM."""

from cleo.domain.tenant import BusinessHours, Tenant

_DAYS = {
    "MON": "lunes",
    "TUE": "martes",
    "WED": "miércoles",
    "THU": "jueves",
    "FRI": "viernes",
    "SAT": "sábado",
    "SUN": "domingo",
}


def business_hours_text(hours: BusinessHours) -> str:
    """'de lunes a viernes, de 9:00 a 18:30' (days are assumed consecutive)."""
    first, last = _DAYS[hours.days[0]], _DAYS[hours.days[-1]]
    days = first if first == last else f"de {first} a {last}"
    return f"{days}, de {hours.opens:%-H:%M} a {hours.closes:%-H:%M}"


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
