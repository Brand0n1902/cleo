from typing import Any

import pytest

from cleo.application.integrations import (
    PRIVATE_RULE,
    InvalidUpload,
    parse_upload,
    template,
)


def api(**changes: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "tool": "get_debts",
        "visibility": "PRIVATE",
        "url": "https://api.empresa.example/customers/{customer_ref}/debts",
        "auth": {"type": "api_key", "secret": "s3cr3t"},
    }
    return item | changes


def errors_of(*items: dict[str, Any], **kwargs: Any) -> list[str]:
    _, errors = parse_upload({"apis": list(items)}, kwargs.pop("stored", set()), **kwargs)
    return [message for error in errors for message in error.messages]


def test_valid_item_gets_the_defaults() -> None:
    apis, errors = parse_upload({"apis": [api()]}, set())

    assert errors == []
    assert apis[0].method == "GET"
    assert apis[0].timeout_seconds == 5
    assert apis[0].auth_header == "X-Api-Key"
    assert apis[0].secret == "s3cr3t"
    assert "secret" not in str(apis[0].stored())


@pytest.mark.parametrize(
    ("item", "message"),
    [
        (api(tool="get_payments"), "Tool desconocida. Usa una de: get_debts"),
        (api(extra=1), "Campos desconocidos: extra."),
        (
            api(tool="get_campaigns", url="https://a.example/c/{customer_ref}/campaigns"),
            "debe incluir {debt_id}",
        ),
        (api(url="https://a.example/debts"), "debe incluir {customer_ref}"),
        (api(url="https://a.example/{customer_ref}/{debt_id}"), "no admite {debt_id}"),
        (api(method="POST"), "debe ser GET"),
        (api(url="http://a.example/{customer_ref}"), "https"),
        (api(url="https://10.0.0.5/{customer_ref}"), "dirección pública"),
        (api(url="https://localhost/{customer_ref}"), "dirección pública"),
        (api(url="https://u:p@a.example/{customer_ref}"), "usuario ni contraseña"),
        (api(visibility="PUBLIC"), PRIVATE_RULE),
        (api(visibility="SECRET"), "PUBLIC o PRIVATE"),
        (api(timeout_seconds=90), "entre 1 y 30"),
        (api(auth={"type": "basic", "secret": "x"}), "api_key o bearer"),
        (api(auth={"type": "api_key", "header": "X Api", "secret": "x"}), "auth.header"),
        (api(auth={"type": "api_key"}), "Falta auth.secret"),
        (api(auth=None), 'Falta "auth"'),
    ],
)
def test_invalid_item_is_reported(item: dict[str, Any], message: str) -> None:
    assert any(message in m for m in errors_of(item))


def test_writes_accept_post_or_put() -> None:
    url = "https://a.example/customers/{customer_ref}/agreements"
    assert errors_of(api(tool="register_agreement", url=url, method="PUT")) == []
    assert errors_of(api(tool="register_agreement", url=url, method="GET")) != []


def test_local_urls_only_when_http_is_allowed() -> None:
    local = api(url="http://demo-api:8100/customers/{customer_ref}/debts")

    assert errors_of(local) != []
    assert errors_of(local, allow_http=True) == []


def test_repeated_tool_and_errors_point_to_their_item() -> None:
    _, errors = parse_upload({"apis": [api(), api(), api(tool="nope")]}, set())

    assert [(e.index, e.tool) for e in errors] == [(1, "get_debts"), (2, "nope")]
    assert "más de una vez" in errors[0].messages[0]


def test_replacing_without_secret_keeps_the_stored_one() -> None:
    apis, errors = parse_upload({"apis": [api(auth={"type": "bearer"})]}, {"get_debts"})

    assert errors == []
    assert apis[0].secret is None
    assert apis[0].auth_type == "bearer"
    assert apis[0].auth_header is None


@pytest.mark.parametrize(
    "raw", [[], {"apis": []}, {"apis": "x"}, {"apis": [api()], "other": 1}, "texto"]
)
def test_unreadable_upload(raw: Any) -> None:
    with pytest.raises(InvalidUpload):
        parse_upload(raw, set())


def test_template_is_a_valid_upload_with_the_five_tools() -> None:
    apis, errors = parse_upload(template(), set())

    assert errors == []
    assert {a.tool for a in apis} == {
        "get_debts",
        "get_campaigns",
        "quote_agreement",
        "register_agreement",
        "get_cna_status",
    }
    assert all(a.visibility == "PRIVATE" for a in apis)
