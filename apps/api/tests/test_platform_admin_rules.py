from uuid import UUID, uuid4

import pytest

from cleo.application.accounts import CurrentUser
from cleo.application.companies import clean_company_data, clean_timezone, slugify
from cleo.application.users import (
    Forbidden,
    Invalid,
    NotFound,
    check_access,
    check_deactivation,
    check_password,
    check_role_change,
    check_roles,
    clean_user_data,
)

TENANT = uuid4()


def user(*roles: str, tenant_id: UUID | None = TENANT) -> CurrentUser:
    return CurrentUser(
        id=uuid4(),
        full_name="Ana Ríos",
        email="ana@empresa.example",
        tenant_id=tenant_id,
        tenant_name=None,
        tenant_slug=None,
        roles=frozenset(roles),
    )


def test_user_data_is_trimmed_and_the_email_lowercased() -> None:
    data = clean_user_data(" Ana ", " Ríos ", "  ", "DNI", " 12345678 ", " Ana@Empresa.Example ")

    assert (data.first_name, data.paternal_surname, data.maternal_surname) == ("Ana", "Ríos", None)
    assert (data.document_number, data.email) == ("12345678", "ana@empresa.example")


@pytest.mark.parametrize(
    ("document_type", "number", "email", "message"),
    [
        ("DNI", "1234567", "a@b.example", "El DNI debe tener 8 dígitos."),
        ("PASSPORT", "x y", "a@b.example", "entre 4 y 20"),
        ("DNI", "12345678", "sin-arroba", "Escribe un correo válido."),
    ],
)
def test_invalid_user_data(document_type: str, number: str, email: str, message: str) -> None:
    with pytest.raises(Invalid, match=message):
        clean_user_data("Ana", "Ríos", None, document_type, number, email)


def test_empty_name_is_rejected() -> None:
    with pytest.raises(Invalid, match="Escribe el nombre"):
        clean_user_data("  ", "Ríos", None, "DNI", "12345678", "a@b.example")


def test_password_needs_ten_characters() -> None:
    assert check_password("0123456789") == "0123456789"
    with pytest.raises(Invalid, match="al menos 10 caracteres"):
        check_password("012345678")


def test_company_users_cannot_be_owners() -> None:
    assert check_roles(["ADVISOR", "SUPERVISOR"], is_team=False) == {"ADVISOR", "SUPERVISOR"}
    with pytest.raises(Invalid, match="solo para el equipo de Cléo"):
        check_roles(["ADMIN", "OWNER"], is_team=False)
    with pytest.raises(Invalid, match="al menos un rol"):
        check_roles([], is_team=False)
    with pytest.raises(Invalid):
        check_roles(["ROOT"], is_team=False)


def test_team_members_are_always_owners() -> None:
    assert check_roles(["ADMIN"], is_team=True) == {"OWNER"}


def test_admin_reaches_only_their_company() -> None:
    admin = user("ADMIN")
    check_access(admin, TENANT)
    with pytest.raises(NotFound):
        check_access(admin, uuid4())
    with pytest.raises(NotFound):
        check_access(admin, None)
    check_access(user("OWNER", tenant_id=None), uuid4())


def test_nobody_changes_their_own_roles_nor_deactivates_themselves() -> None:
    admin = user("ADMIN")
    check_role_change(admin, admin.id, frozenset({"ADMIN"}), frozenset({"ADMIN"}))
    check_role_change(admin, uuid4(), frozenset({"ADMIN"}), frozenset({"ADVISOR"}))
    with pytest.raises(Forbidden, match="tus propios roles"):
        check_role_change(admin, admin.id, frozenset({"ADMIN"}), frozenset({"ADVISOR"}))
    with pytest.raises(Forbidden, match="tu propio usuario"):
        check_deactivation(admin, admin.id)


def test_slug_comes_from_the_name() -> None:
    assert slugify("Recuperos Andinos S.A.C.") == "recuperos-andinos-s-a-c"
    assert slugify("  Cobranzas Ñandú & Cía ") == "cobranzas-nandu-cia"
    assert clean_company_data("Mi Empresa", None, None).slug == "mi-empresa"
    assert clean_company_data("Mi Empresa", "otra-direccion", " x ").description == "x"


def test_invalid_slug_and_timezone() -> None:
    with pytest.raises(Invalid, match="minúsculas, números y guiones"):
        clean_company_data("Mi Empresa", "mi empresa", None)
    with pytest.raises(Invalid, match="zona horaria"):
        clean_timezone("Lima/Peru")
    assert clean_timezone(None) == "America/Lima"
