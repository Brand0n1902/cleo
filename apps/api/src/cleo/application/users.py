"""Rules for managing platform users. Messages are shown to the user as they are (Spanish).

Company users have ADMIN, SUPERVISOR or ADVISOR; members of Cléo's team (no company) have only
OWNER. Only an owner reaches Cléo's team, so only an owner can grant OWNER.
"""

import re
from dataclasses import dataclass
from uuid import UUID

from cleo.application.accounts import CurrentUser

COMPANY_ROLES = frozenset({"ADMIN", "SUPERVISOR", "ADVISOR"})
TEAM_ROLES = frozenset({"OWNER"})
MIN_PASSWORD_LENGTH = 10
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_DOCUMENT = re.compile(r"^[A-Za-z0-9-]{4,20}$")
_DNI = re.compile(r"^\d{8}$")


class Rejected(Exception):
    """A request that breaks a rule; `message` is ready to show."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class Invalid(Rejected):
    """The data is wrong (422)."""


class Forbidden(Rejected):
    """The user may not do this (403)."""


class Conflict(Rejected):
    """It clashes with an existing record (409)."""


class NotFound(Rejected):
    """It does not exist, or the user may not know it exists (404)."""


@dataclass(frozen=True)
class UserData:
    first_name: str
    paternal_surname: str
    maternal_surname: str | None
    document_type: str
    document_number: str
    email: str


def _text(value: str, label: str, max_length: int) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise Invalid(f"Escribe {label}.")
    if len(cleaned) > max_length:
        raise Invalid(f"{label.capitalize()} admite hasta {max_length} caracteres.")
    return cleaned


def clean_user_data(
    first_name: str,
    paternal_surname: str,
    maternal_surname: str | None,
    document_type: str,
    document_number: str,
    email: str,
) -> UserData:
    maternal = (maternal_surname or "").strip()
    if len(maternal) > 80:
        raise Invalid("El apellido materno admite hasta 80 caracteres.")
    number = document_number.strip().upper()
    if document_type == "DNI" and not _DNI.match(number):
        raise Invalid("El DNI debe tener 8 dígitos.")
    if not _DOCUMENT.match(number):
        raise Invalid("El número de documento debe tener entre 4 y 20 letras o números.")
    address = email.strip().lower()
    if len(address) > 254 or not _EMAIL.match(address):
        raise Invalid("Escribe un correo válido.")
    return UserData(
        first_name=_text(first_name, "el nombre", 80),
        paternal_surname=_text(paternal_surname, "el apellido paterno", 80),
        maternal_surname=maternal or None,
        document_type=document_type.strip().upper(),
        document_number=number,
        email=address,
    )


def check_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise Invalid(f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres.")
    return password


def check_roles(roles: list[str], is_team: bool) -> frozenset[str]:
    """The roles a user of Cléo's team (`is_team`) or of a company may have."""
    if is_team:
        # Cléo's team only has owners: the role is implied, whatever the form sent.
        return TEAM_ROLES
    chosen = frozenset(roles)
    if not chosen:
        raise Invalid("Elige al menos un rol.")
    if "OWNER" in chosen:
        raise Invalid("El rol de owner es solo para el equipo de Cléo.")
    if not chosen <= COMPANY_ROLES:
        raise Invalid("Elige roles válidos.")
    return chosen


def check_access(actor: CurrentUser, target_tenant_id: UUID | None) -> None:
    """Owners reach every user; an admin only the users of their company."""
    if actor.is_owner:
        return
    if target_tenant_id is None or target_tenant_id != actor.tenant_id:
        raise NotFound("El usuario no existe.")


def check_role_change(
    actor: CurrentUser, target_id: UUID, current: frozenset[str], new: frozenset[str]
) -> None:
    if target_id == actor.id and current != new:
        raise Forbidden("No puedes cambiar tus propios roles.")


def check_deactivation(actor: CurrentUser, target_id: UUID) -> None:
    if target_id == actor.id:
        raise Forbidden("No puedes desactivar tu propio usuario.")
