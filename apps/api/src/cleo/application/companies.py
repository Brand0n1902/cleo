"""Rules for creating and editing companies (owner only). Messages are shown as they are."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cleo.application.users import Invalid
from cleo.domain.tenant import BusinessHours, DayHours

DEFAULT_ASSISTANT_NAME = "Cléo"
DEFAULT_TIMEZONE = "America/Lima"
DEFAULT_BUSINESS_HOURS = BusinessHours(
    days=tuple(
        DayHours(day=day, opens=time(9, 0), closes=time(18, 0))
        for day in ("MON", "TUE", "WED", "THU", "FRI")
    )
)
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class CompanyData:
    name: str
    slug: str
    description: str


def slugify(name: str) -> str:
    """'Recuperos Andinos S.A.C.' -> 'recuperos-andinos-s-a-c'."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:64].strip("-")


def clean_company_data(name: str, slug: str | None, description: str | None) -> CompanyData:
    cleaned_name = name.strip()
    if not cleaned_name:
        raise Invalid("Escribe el nombre de la empresa.")
    if len(cleaned_name) > 120:
        raise Invalid("El nombre admite hasta 120 caracteres.")
    cleaned_slug = (slug or "").strip() or slugify(cleaned_name)
    if len(cleaned_slug) > 64 or not _SLUG.match(cleaned_slug):
        raise Invalid(
            "La dirección solo admite minúsculas, números y guiones (hasta 64 caracteres)."
        )
    return CompanyData(cleaned_name, cleaned_slug, (description or "").strip())


def clean_assistant_name(name: str | None) -> str:
    cleaned = (name or "").strip() or DEFAULT_ASSISTANT_NAME
    if len(cleaned) > 60:
        raise Invalid("El nombre del asistente admite hasta 60 caracteres.")
    return cleaned


def clean_timezone(timezone: str | None) -> str:
    cleaned = (timezone or "").strip() or DEFAULT_TIMEZONE
    try:
        ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, ValueError):
        raise Invalid("Elige una zona horaria válida, por ejemplo America/Lima.") from None
    return cleaned
