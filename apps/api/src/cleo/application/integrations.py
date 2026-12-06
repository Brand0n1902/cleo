"""The company APIs Cléo's tools call: the JSON format a company uploads and its rules.

Format (docs/arquitectura/integraciones.md §8):
    {"apis": [{"tool", "visibility", "method"?, "url", "auth": {...}, "timeout_seconds"?}]}

Rule C3: an API that receives customer_ref reveals who is a debtor, so it must be PRIVATE
(used only at the CLIENTE level, with the customer_ref of the company's signed token).
"""

import ipaddress
import re
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlsplit

Visibility = Literal["PUBLIC", "PRIVATE"]


@dataclass(frozen=True)
class ToolSpec:
    label: str
    methods: tuple[str, ...]  # The first one is the default.
    placeholders: frozenset[str]
    standard_path: str  # Cléo's standard contract (integraciones.md §6).


TOOLS: dict[str, ToolSpec] = {
    "get_debts": ToolSpec(
        "Deudas del cliente",
        ("GET",),
        frozenset({"customer_ref"}),
        "/customers/{customer_ref}/debts",
    ),
    "get_campaigns": ToolSpec(
        "Campañas de una deuda",
        ("GET",),
        frozenset({"customer_ref", "debt_id"}),
        "/customers/{customer_ref}/debts/{debt_id}/campaigns",
    ),
    "quote_agreement": ToolSpec(
        "Cotizar un acuerdo",
        ("POST", "PUT"),
        frozenset({"customer_ref"}),
        "/customers/{customer_ref}/agreements/quote",
    ),
    "register_agreement": ToolSpec(
        "Registrar un acuerdo",
        ("POST", "PUT"),
        frozenset({"customer_ref"}),
        "/customers/{customer_ref}/agreements",
    ),
    "get_cna_status": ToolSpec(
        "Constancia de no adeudo",
        ("GET",),
        frozenset({"customer_ref"}),
        "/customers/{customer_ref}/cna",
    ),
}

DEFAULT_TIMEOUT = 5.0
MAX_TIMEOUT = 30.0
DEFAULT_KEY_HEADER = "X-Api-Key"
PRIVATE_RULE = (
    "Esta API recibe customer_ref: debe ser PRIVATE. Sin sesión, Cléo nunca revela deudas "
    "ni confirma que alguien es deudor."
)
_FIELDS = {"tool", "visibility", "method", "url", "auth", "timeout_seconds"}
_AUTH_FIELDS = {"type", "header", "secret"}
_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_HEADER = re.compile(r"^[A-Za-z0-9-]{1,64}$")


@dataclass(frozen=True)
class ApiDefinition:
    """A validated API. `secret` is None when the upload keeps the stored one."""

    tool: str
    visibility: Visibility
    method: str
    url: str
    auth_type: Literal["api_key", "bearer"]
    auth_header: str | None
    timeout_seconds: float
    secret: str | None

    def stored(self) -> dict[str, Any]:
        """What tenant_apis.definition keeps: everything but the secret."""
        return {
            "method": self.method,
            "url": self.url,
            "auth": {"type": self.auth_type, "header": self.auth_header},
            "timeout_seconds": self.timeout_seconds,
        }


@dataclass(frozen=True)
class ItemError:
    index: int
    tool: str | None
    messages: list[str]


class InvalidUpload(Exception):
    """The upload cannot be read at all (not an object with a list of APIs)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def placeholders(url: str) -> set[str]:
    return set(_PLACEHOLDER.findall(url))


def parse_upload(
    raw: Any, tools_with_secret: set[str], allow_http: bool = False
) -> tuple[list[ApiDefinition], list[ItemError]]:
    """Every API of the upload, or the errors of each item. Nothing is half valid."""
    if not isinstance(raw, dict) or not isinstance(raw.get("apis"), list):
        raise InvalidUpload('El JSON debe ser un objeto con la lista "apis".')
    if set(raw) - {"apis"}:
        raise InvalidUpload('El JSON solo admite la clave "apis".')
    if not raw["apis"]:
        raise InvalidUpload('La lista "apis" está vacía.')

    apis: list[ApiDefinition] = []
    errors: list[ItemError] = []
    seen: set[str] = set()
    for index, item in enumerate(raw["apis"]):
        tool = item.get("tool") if isinstance(item, dict) else None
        tool_name = tool if isinstance(tool, str) else None
        messages: list[str] = []
        if tool_name in seen:
            messages.append(f"La tool {tool_name} aparece más de una vez.")
        api = _parse_item(item, tools_with_secret, allow_http, messages)
        if tool_name:
            seen.add(tool_name)
        if messages:
            errors.append(ItemError(index=index, tool=tool_name, messages=messages))
        elif api is not None:
            apis.append(api)
    return apis, errors


def _parse_item(
    item: Any, tools_with_secret: set[str], allow_http: bool, messages: list[str]
) -> ApiDefinition | None:
    if not isinstance(item, dict):
        messages.append("Cada API debe ser un objeto.")
        return None
    unknown = sorted(set(item) - _FIELDS)
    if unknown:
        messages.append(f"Campos desconocidos: {', '.join(unknown)}.")

    tool = item.get("tool")
    spec = TOOLS.get(tool) if isinstance(tool, str) else None
    if spec is None or not isinstance(tool, str):
        messages.append(f"Tool desconocida. Usa una de: {', '.join(TOOLS)}.")
        return None

    method = item.get("method", spec.methods[0])
    if method not in spec.methods:
        messages.append(f"El método de {tool} debe ser {' o '.join(spec.methods)}.")

    url = item.get("url")
    if not isinstance(url, str) or not url.strip():
        messages.append("Falta la URL.")
        url = ""
    else:
        url = url.strip()
        messages.extend(_url_problems(url, allow_http))
        found = placeholders(url)
        for name in sorted(spec.placeholders - found):
            messages.append(f"La URL debe incluir {{{name}}}.")
        for name in sorted(found - spec.placeholders):
            messages.append(f"La URL no admite {{{name}}} en {tool}.")

    visibility = item.get("visibility")
    if visibility not in ("PUBLIC", "PRIVATE"):
        messages.append("La visibilidad debe ser PUBLIC o PRIVATE.")
    elif visibility == "PUBLIC" and "customer_ref" in spec.placeholders:
        messages.append(PRIVATE_RULE)

    timeout = item.get("timeout_seconds", DEFAULT_TIMEOUT)
    if isinstance(timeout, bool) or not isinstance(timeout, int | float):
        messages.append("timeout_seconds debe ser un número de segundos.")
        timeout = DEFAULT_TIMEOUT
    elif not 1 <= timeout <= MAX_TIMEOUT:
        messages.append(f"timeout_seconds debe estar entre 1 y {MAX_TIMEOUT:g}.")

    auth_type, header, secret = _parse_auth(item.get("auth"), tool in tools_with_secret, messages)
    if messages or visibility not in ("PUBLIC", "PRIVATE"):
        return None
    return ApiDefinition(
        tool=tool,
        visibility=visibility,
        method=method,
        url=url,
        auth_type=auth_type,
        auth_header=header,
        timeout_seconds=float(timeout),
        secret=secret,
    )


def _parse_auth(
    auth: Any, has_stored_secret: bool, messages: list[str]
) -> tuple[Literal["api_key", "bearer"], str | None, str | None]:
    if not isinstance(auth, dict):
        messages.append('Falta "auth": usa {"type": "api_key", "header", "secret"} o bearer.')
        return "api_key", None, None
    unknown = sorted(set(auth) - _AUTH_FIELDS)
    if unknown:
        messages.append(f"Campos desconocidos en auth: {', '.join(unknown)}.")

    header: str | None = None
    kind = auth.get("type")
    if kind == "api_key":
        header = auth.get("header", DEFAULT_KEY_HEADER)
        if not isinstance(header, str) or not _HEADER.match(header):
            messages.append("auth.header debe ser un nombre de encabezado, como X-Api-Key.")
    elif kind == "bearer":
        if "header" in auth:
            messages.append("auth.header solo se usa con api_key.")
    else:
        messages.append("auth.type debe ser api_key o bearer.")

    secret = auth.get("secret")
    if secret is not None and (not isinstance(secret, str) or not secret.strip()):
        messages.append("auth.secret no puede estar vacío.")
    elif secret is None and not has_stored_secret:
        messages.append("Falta auth.secret: esta API aún no tiene un secreto guardado.")
    return ("bearer" if kind == "bearer" else "api_key"), header, secret


def _url_problems(url: str, allow_http: bool) -> list[str]:
    parts = urlsplit(url)
    if parts.scheme not in (("https", "http") if allow_http else ("https",)):
        return ["La URL debe usar https."]
    if not parts.hostname:
        return ["La URL no tiene un dominio."]
    if parts.username or parts.password:
        return ["La URL no puede llevar usuario ni contraseña: usa auth."]
    if allow_http:
        return []
    host = parts.hostname
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return ["La URL debe apuntar a una dirección pública, no a una red interna."]
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return []
    if not address.is_global:
        return ["La URL debe apuntar a una dirección pública, no a una red interna."]
    return []


def template(base_url: str = "https://api.tuempresa.example") -> dict[str, Any]:
    """An upload with the five tools on Cléo's standard contract, ready to fill in."""
    return {
        "apis": [
            {
                "tool": name,
                "visibility": "PRIVATE",
                "method": spec.methods[0],
                "url": base_url + spec.standard_path,
                "auth": {
                    "type": "api_key",
                    "header": DEFAULT_KEY_HEADER,
                    "secret": "REEMPLAZA_CON_TU_API_KEY",
                },
                "timeout_seconds": DEFAULT_TIMEOUT,
            }
            for name, spec in TOOLS.items()
        ]
    }
