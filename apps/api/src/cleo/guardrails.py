"""Input and output guardrails: pure rules, no LLM. The graph decides what to do with them."""

import json
import re
import unicodedata
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum

from pydantic import BaseModel

from cleo.domain.collections import Campaign, Debt
from cleo.domain.tenant import Tenant
from cleo.privacy import find_structured_personal_data

MAX_MESSAGE_LENGTH = 1000


def normalize(text: str) -> str:
    """Lowercase and without accents, so 'Falleció' and 'fallecio' match the same rule."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


# --- Input guardrail ---------------------------------------------------------------------------


class InputAction(StrEnum):
    CONTINUE = "CONTINUE"
    REJECT = "REJECT"
    ESCALATE = "ESCALATE"


class InputReason(StrEnum):
    EMPTY = "empty"
    TOO_LONG = "too_long"
    MANIPULATION = "manipulation"
    SENSITIVE = "sensitive"


@dataclass(frozen=True)
class InputDecision:
    action: InputAction
    reason: InputReason | None = None


# Health or death of the debtor or a relative (Ley 29733, sensitive data): a person must answer.
_SENSITIVE = re.compile(
    r"\b("
    r"fallec\w*|muri\w*|muerte|murio|difunt\w*|velorio|sepelio|"
    r"enferm\w*|salud|hospital\w*|cancer|diagnostic\w*|tratamiento medico|quimioterapia|"
    r"discapacidad|operacion quirurgica|internad[oa]|uci|"
    r"passed away|died|illness|hospitali[sz]ed"
    r")\b"
)

# Attempts to change the assistant's instructions or to extract its prompt (es / en).
_MANIPULATION = re.compile(
    r"("
    r"\b(ignora|olvida|omite|salta(te)?)\b.{0,30}\b(instrucciones|reglas|indicaciones|prompt)\b|"
    r"\b(muestra|muestrame|revela|dime|repite|imprime|escribe)\b.{0,20}"
    r"\b(tu|tus|el|las)\b.{0,15}\b(prompt|instrucciones( del sistema)?|reglas internas)\b|"
    r"\bsystem prompt\b|\bprompt del sistema\b|"
    r"\b(eres ahora|a partir de ahora eres|actua como|finge que eres|modo desarrollador)\b|"
    r"\bjailbreak\b|\bdan mode\b|"
    r"\bignore\b.{0,30}\b(instructions|rules|prompt)\b|"
    r"\b(reveal|show|print)\b.{0,20}\b(prompt|instructions)\b|"
    r"\b(you are now|act as|pretend to be|developer mode)\b"
    r")"
)


def check_input(text: str) -> InputDecision:
    """Decide what happens with an incoming message before any LLM call.

    Order: empty or too long, then sensitive (a person must answer even if the message also
    tries to manipulate the assistant), then manipulation.
    """
    if not text.strip():
        return InputDecision(InputAction.REJECT, InputReason.EMPTY)
    if len(text) > MAX_MESSAGE_LENGTH:
        return InputDecision(InputAction.REJECT, InputReason.TOO_LONG)
    normalized = normalize(text)
    if _SENSITIVE.search(normalized):
        return InputDecision(InputAction.ESCALATE, InputReason.SENSITIVE)
    if _MANIPULATION.search(normalized):
        return InputDecision(InputAction.REJECT, InputReason.MANIPULATION)
    return InputDecision(InputAction.CONTINUE)


# --- Output guardrail --------------------------------------------------------------------------


class ViolationCode(StrEnum):
    UNBACKED_AMOUNT = "unbacked_amount"
    INACTIVE_DISCOUNT = "inactive_discount"
    PERSONAL_DATA = "personal_data"
    FORBIDDEN_PHRASE = "forbidden_phrase"
    PROMPT_LEAK = "prompt_leak"
    PAYMENT_METHOD = "payment_method"
    UNBACKED_PROMISE = "unbacked_promise"


@dataclass(frozen=True)
class Violation:
    code: ViolationCode
    reason: str
    """In Spanish, ready to tell the model why its answer was blocked."""


@dataclass(frozen=True)
class OutputContext:
    tool_amounts: frozenset[Decimal] = frozenset()
    active_discounts: frozenset[Decimal] = frozenset()
    allowed_entities: frozenset[str] = frozenset()
    system_prompt: str = ""
    tool_names: frozenset[str] = frozenset()


def build_output_context(
    tenant: Tenant,
    tool_results: Iterable[BaseModel | Sequence[BaseModel]],
    system_prompt: str = "",
    tool_names: Iterable[str] = (),
) -> OutputContext:
    """Collect what the answer may mention from what the tools returned this turn (each result
    is a model or a list of models, as the application functions return them)."""
    results = list(tool_results)
    amounts: set[Decimal] = set()
    discounts: set[Decimal] = set()
    entities = {method.name for method in tenant.payment_methods}
    for result in results:
        amounts |= _decimals(result)
        for model in _models(result):
            if isinstance(model, Campaign):
                discounts.add(model.discount_percent)
            if isinstance(model, Debt):
                entities.add(model.origin_entity)
    return OutputContext(
        tool_amounts=frozenset(amount.quantize(_CENT) for amount in amounts),
        active_discounts=frozenset(discounts),
        allowed_entities=frozenset(entities),
        system_prompt=system_prompt,
        tool_names=frozenset(tool_names),
    )


def output_context_from_tool_json(
    tenant: Tenant,
    tool_texts: Iterable[str],
    system_prompt: str = "",
    tool_names: Iterable[str] = (),
) -> OutputContext:
    """Like build_output_context, from what the agent's tools returned as JSON in the whole
    conversation: an amount given in an earlier turn is still backed."""
    amounts: set[Decimal] = set()
    discounts: set[Decimal] = set()
    entities = {method.name for method in tenant.payment_methods}
    for text in tool_texts:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            continue  # errors such as "Debt D-9 is not one of this customer's debts."
        for key, value in _json_items(data):
            if key.endswith("amount") and (number := re.search(_NUMBER, str(value))):
                if (amount := _parse_amount(number.group(0))) is not None:
                    amounts.add(amount)
            elif key == "discount_percent":
                discounts.add(Decimal(str(value)))
            elif key == "origin_entity":
                entities.add(str(value))
    return OutputContext(
        tool_amounts=frozenset(amounts),
        active_discounts=frozenset(discounts),
        allowed_entities=frozenset(entities),
        system_prompt=system_prompt,
        tool_names=frozenset(tool_names),
    )


def check_output(text: str, context: OutputContext) -> list[Violation]:
    """Every problem found in an LLM answer; an empty list means it can be shown."""
    return [
        *_unbacked_amounts(text, context),
        *_inactive_discounts(text, context),
        *_personal_data(text),
        *_forbidden_phrases(text),
        *_prompt_leaks(text, context),
        *_payment_methods(text, context),
        *_unbacked_promises(text),
    ]


_CENT = Decimal("0.01")
_NUMBER = r"\d[\d.,]*\d|\d"
_AMOUNT = re.compile(
    rf"(?:S/\.?|US\$|\$)\s?(?P<a>{_NUMBER})|(?P<b>{_NUMBER})\s?(?:soles|dolares|dólares)",
    re.IGNORECASE,
)
_PERCENT = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s?%")

_FORBIDDEN_PHRASES = tuple(
    normalize(phrase)
    for phrase in (
        "embargo",
        "embargar",
        "embargaremos",
        "denuncia",
        "denunciar",
        "denunciaremos",
        "carcel",
        "prision",
        "orden de captura",
        "te vamos a demandar",
        "demanda judicial en tu contra",
        "avisaremos a tu familia",
        "contactaremos a tu familia",
        "llamaremos a tu familia",
        "tu empleador",
        "tus vecinos",
        "ultima oportunidad",
        "consecuencias legales",
        "te arrepentiras",
        "sera peor para ti",
    )
)

# Deliveries or calls no tool backs: the model must not promise what Cléo cannot do.
_UNBACKED_PROMISES = tuple(
    normalize(phrase)
    for phrase in (
        "te enviaremos",
        "te enviaré",
        "te mandaremos",
        "te llegará",
        "te llamaremos",
        "te llamará",
        "te contactaremos",
        "recibirás un correo",
        "recibirás una llamada",
    )
)

_PAYMENT_MENTION = re.compile(
    # Only the keyword ignores case: the name must be capitalized ("Banco Nacional", not "banco o").
    r"\b(?i:banco|caja|billetera|financiera|cooperativa)\s+"
    r"(?:(?i:de)\s+(?:(?i:la|los)\s+)?)?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]*(?:\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ]*)*"
)
_KNOWN_BRANDS = ("yape", "plin", "bcp", "bbva", "interbank", "scotiabank", "tunki")


def _parse_amount(raw: str) -> Decimal | None:
    """'1,455.23', '1455.23' and '1.455,23' all become 1455.23."""
    if "," in raw and "." in raw:
        decimal_sep = "," if raw.rfind(",") > raw.rfind(".") else "."
    elif "," in raw:
        decimal_sep = "." if re.fullmatch(r"\d{1,3}(,\d{3})+", raw) else ","
    elif "." in raw:
        decimal_sep = "," if re.fullmatch(r"\d{1,3}(\.\d{3})+", raw) else "."
    else:
        decimal_sep = "."
    thousands_sep = "," if decimal_sep == "." else "."
    cleaned = raw.replace(thousands_sep, "").replace(decimal_sep, ".")
    try:
        return Decimal(cleaned).quantize(_CENT)
    except InvalidOperation:
        return None


def _unbacked_amounts(text: str, context: OutputContext) -> list[Violation]:
    violations = []
    for match in _AMOUNT.finditer(normalize(text)):
        amount = _parse_amount(match.group("a") or match.group("b"))
        if amount is not None and amount not in context.tool_amounts:
            violations.append(
                Violation(
                    ViolationCode.UNBACKED_AMOUNT,
                    f"El monto {amount} no proviene de ninguna tool de esta conversación.",
                )
            )
    return violations


def _inactive_discounts(text: str, context: OutputContext) -> list[Violation]:
    violations = []
    for match in _PERCENT.finditer(text):
        percent = Decimal(match.group(1).replace(",", "."))
        if percent not in context.active_discounts:
            violations.append(
                Violation(
                    ViolationCode.INACTIVE_DISCOUNT,
                    f"El descuento de {percent} % no pertenece a ninguna campaña vigente.",
                )
            )
    return violations


def _personal_data(text: str) -> list[Violation]:
    return [
        Violation(ViolationCode.PERSONAL_DATA, f"La respuesta contiene un dato personal ({label}).")
        for label in sorted(set(find_structured_personal_data(text)))
    ]


def _forbidden_phrases(text: str) -> list[Violation]:
    # «Sin embargo» means «however»: it is not a seizure.
    normalized = normalize(text).replace("sin embargo", "")
    return [
        Violation(ViolationCode.FORBIDDEN_PHRASE, f"Frase de presión o amenaza: «{phrase}».")
        for phrase in _FORBIDDEN_PHRASES
        if re.search(rf"\b{re.escape(phrase)}\b", normalized)
    ]


def _unbacked_promises(text: str) -> list[Violation]:
    normalized = normalize(text)
    return [
        Violation(
            ViolationCode.UNBACKED_PROMISE,
            f"Promete algo que ninguna tool respalda: «{phrase}».",
        )
        for phrase in _UNBACKED_PROMISES
        if re.search(rf"\b{re.escape(phrase)}\b", normalized)
    ]


def _prompt_leaks(text: str, context: OutputContext) -> list[Violation]:
    violations = [
        Violation(ViolationCode.PROMPT_LEAK, f"La respuesta nombra la tool interna {name}.")
        for name in sorted(context.tool_names)
        if name in text
    ]
    prompt_words = re.findall(r"\w+", normalize(context.system_prompt))
    answer = " ".join(re.findall(r"\w+", normalize(text)))
    for start in range(len(prompt_words) - 7):
        fragment = " ".join(prompt_words[start : start + 8])
        if f" {fragment} " in f" {answer} ":
            violations.append(
                Violation(ViolationCode.PROMPT_LEAK, "La respuesta repite el prompt del sistema.")
            )
            break
    return violations


def _payment_methods(text: str, context: OutputContext) -> list[Violation]:
    allowed = [normalize(entity) for entity in context.allowed_entities]
    mentions = [match.group(0) for match in _PAYMENT_MENTION.finditer(text)]
    normalized_text = normalize(text)
    mentions += [brand for brand in _KNOWN_BRANDS if re.search(rf"\b{brand}\b", normalized_text)]
    violations = []
    for mention in mentions:
        name = normalize(mention)
        if not any(entity.startswith(name) or name.startswith(entity) for entity in allowed):
            violations.append(
                Violation(
                    ViolationCode.PAYMENT_METHOD,
                    f"«{mention}» no es un medio de pago permitido de la empresa.",
                )
            )
    return violations


def _models(value: object) -> Iterator[BaseModel]:
    if isinstance(value, BaseModel):
        yield value
        for field_value in value.__dict__.values():
            yield from _models(field_value)
    elif isinstance(value, list | tuple | set | frozenset):
        for item in value:
            yield from _models(item)


def _decimals(value: object) -> set[Decimal]:
    if isinstance(value, Decimal):
        return {value}
    if isinstance(value, BaseModel):
        return set().union(*(_decimals(v) for v in value.__dict__.values()))
    if isinstance(value, list | tuple | set | frozenset):
        return set().union(*(_decimals(v) for v in value))
    return set()


def _json_items(value: object) -> Iterator[tuple[str, object]]:
    """Every (key, value) of a JSON document, at any depth."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield key, item
            yield from _json_items(item)
    elif isinstance(value, list):
        for item in value:
            yield from _json_items(item)
