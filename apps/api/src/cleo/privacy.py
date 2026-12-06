"""Privacy layer: personal data is replaced by tags before any text leaves the server.

Presidio + spaCy (Spanish) run locally. Structured data (documents, phones, cards, emails) is
found with rules; the model is only needed for people's names. If Presidio fails, the same
rules still mask everything except names: when in doubt, mask.
"""

import logging
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

import anyio
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import CreditCardRecognizer, SpacyRecognizer

logger = logging.getLogger(__name__)

LANGUAGE = "es"
SCORE_THRESHOLD = 0.4

# Presidio entity -> tag shown to the LLM.
TAGS = {
    "PERSON": "PERSONA",
    "DNI": "DNI",
    "RUC": "RUC",
    "PHONE_PE": "TELEFONO",
    "FOREIGN_ID": "CE",
    "PASSPORT": "PASAPORTE",
    "CREDIT_CARD": "TARJETA",
    "EMAIL": "CORREO",
}
_TAG_PATTERN = re.compile(r"\[(" + "|".join(TAGS.values()) + r")_(\d+)\]")


@dataclass(frozen=True)
class _Rule:
    entity: str
    regex: str
    score: float
    context: tuple[str, ...] = ()


# Context-free rules also run in the fallback; context rules only make sense inside Presidio.
_RULES = (
    _Rule("RUC", r"(?<!\d)(?:10|15|17|20)\d{9}(?!\d)", 0.6),
    _Rule("DNI", r"(?<!\d)\d{8}(?!\d)", 0.5, ("dni", "documento")),
    _Rule("PHONE_PE", r"(?<![\d+])(?:\+?51[\s-]?)?9\d{2}[\s-]?\d{3}[\s-]?\d{3}(?!\d)", 0.6),
    _Rule("EMAIL", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", 0.8),
    _Rule(
        "FOREIGN_ID",
        r"\b(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{9,12}\b",
        0.1,
        ("carne", "carné", "extranjeria", "extranjería", "ce"),
    ),
    _Rule("PASSPORT", r"\b[A-Za-z]{1,2}\d{6,9}\b", 0.1, ("pasaporte",)),
)
_FALLBACK_RULES = tuple(rule for rule in _RULES if not rule.context or rule.entity == "DNI")
_CARD_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


@dataclass(frozen=True)
class _Span:
    start: int
    end: int
    entity: str
    score: float


@dataclass(frozen=True)
class MaskResult:
    text: str
    new_entries: dict[str, str]
    """Tags first seen in this text, to store in the vault ({'[DNI_1]': '45879632'})."""


@lru_cache
def get_analyzer() -> AnalyzerEngine:
    nlp_engine = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": LANGUAGE, "model_name": "es_core_news_md"}],
            "ner_model_configuration": {
                "model_to_presidio_entity_mapping": {"PER": "PERSON"},
                "labels_to_ignore": ["LOC", "ORG", "MISC"],
            },
        }
    ).create_engine()
    registry = RecognizerRegistry(supported_languages=[LANGUAGE])
    registry.add_recognizer(
        SpacyRecognizer(supported_language=LANGUAGE, supported_entities=["PERSON"])
    )
    registry.add_recognizer(CreditCardRecognizer(supported_language=LANGUAGE))
    # Own email rule: Presidio's EmailRecognizer validates domains with tldextract, which
    # downloads the suffix list from the internet and rejects domains such as ".example".
    for rule in _RULES:
        registry.add_recognizer(
            PatternRecognizer(
                supported_entity=rule.entity,
                supported_language=LANGUAGE,
                patterns=[Pattern(rule.entity.lower(), rule.regex, rule.score)],
                context=list(rule.context),
            )
        )
    return AnalyzerEngine(nlp_engine=nlp_engine, registry=registry, supported_languages=[LANGUAGE])


def warm_up() -> None:
    """Load spaCy and Presidio once at startup (about 1-2 s) instead of on the first message."""
    get_analyzer().analyze(text="Hola", language=LANGUAGE)


def mask(text: str, known: Mapping[str, str] | None = None) -> MaskResult:
    """Replace personal data with tags, reusing the conversation's tags for known values."""
    known = known or {}
    try:
        spans = _detect_with_presidio(text)
    except Exception:
        logger.exception("Presidio failed; masking with rules only")
        spans = _detect_with_rules(text)
    return _replace(text, _without_overlaps(spans), known)


async def mask_async(text: str, known: Mapping[str, str] | None = None) -> MaskResult:
    """`mask` in a worker thread: spaCy uses the CPU and would block the other chats."""
    return await anyio.to_thread.run_sync(mask, text, known)


def rehydrate(text: str, entries: Mapping[str, str]) -> str:
    """Put the real values back; tags that are not from this conversation stay as they are."""
    return _TAG_PATTERN.sub(lambda match: entries.get(match.group(0), match.group(0)), text)


def anonymize_for_traces(text: str) -> str:
    """Fast, rules-only second net for traces: '<DNI>', '<CORREO>'…"""
    spans = _without_overlaps(_detect_with_rules(text))
    for span in sorted(spans, key=lambda s: s.start, reverse=True):
        text = f"{text[: span.start]}<{TAGS[span.entity]}>{text[span.end :]}"
    return text


def find_structured_personal_data(text: str) -> list[str]:
    """Tags of documents, phones, cards and emails written in clear (used by the output check)."""
    without_tags = _TAG_PATTERN.sub(" ", text)
    return [TAGS[span.entity] for span in _without_overlaps(_detect_with_rules(without_tags))]


def _detect_with_presidio(text: str) -> list[_Span]:
    results = get_analyzer().analyze(text=text, language=LANGUAGE, score_threshold=SCORE_THRESHOLD)
    return [
        _Span(r.start, r.end, r.entity_type, r.score)
        for r in results
        if r.entity_type in TAGS
        and (r.entity_type != "PERSON" or _plausible_name(text[r.start : r.end]))
    ]


_NAME_WORD = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2,}")
# Chat words spaCy has tagged as a person at the start of a message ("Hola", "Muéstrame").
_NOT_NAMES = frozenset(
    {
        "hola",
        "holi",
        "buenas",
        "buenos",
        "buen",
        "dia",
        "dias",
        "tardes",
        "noches",
        "gracias",
        "muestrame",
        "muestra",
        "dime",
        "dame",
        "quiero",
        "ayuda",
        "ayudame",
        "oye",
        "ok",
        "si",
        "no",
        "por",
        "favor",
        "disculpa",
        "perdon",
        "saludos",
        "hello",
        "hi",
    }
)


def _plausible_name(value: str) -> bool:
    """A name needs a real word ("S/" was tagged as a person) that is not a chat word."""
    words = (_plain(w) for w in _NAME_WORD.findall(value))
    return any(w not in _NOT_NAMES for w in words)


def _plain(word: str) -> str:
    decomposed = unicodedata.normalize("NFKD", word.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _detect_with_rules(text: str) -> list[_Span]:
    spans = [
        _Span(match.start(), match.end(), rule.entity, rule.score)
        for rule in _FALLBACK_RULES
        for match in re.finditer(rule.regex, text, flags=re.IGNORECASE)
    ]
    spans += [
        _Span(match.start(), match.end(), "CREDIT_CARD", 0.9)
        for match in _CARD_CANDIDATE.finditer(text)
        if _luhn_valid(match.group(0))
    ]
    return spans


def _luhn_valid(candidate: str) -> bool:
    digits = [int(char) for char in candidate if char.isdigit()]
    checksum = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 1:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        checksum += digit
    return 13 <= len(digits) <= 19 and checksum % 10 == 0


def _without_overlaps(spans: list[_Span]) -> list[_Span]:
    """When two detections overlap, keep the highest score, then the longest."""
    chosen: list[_Span] = []
    for span in sorted(spans, key=lambda s: (-s.score, -(s.end - s.start), s.start)):
        if all(span.end <= other.start or span.start >= other.end for other in chosen):
            chosen.append(span)
    return sorted(chosen, key=lambda s: s.start)


def _replace(text: str, spans: list[_Span], known: Mapping[str, str]) -> MaskResult:
    tag_by_value = {value: tag for tag, value in known.items()}
    counters: dict[str, int] = {}
    for tag in known:
        if match := _TAG_PATTERN.fullmatch(tag):
            label, number = match.group(1), int(match.group(2))
            counters[label] = max(counters.get(label, 0), number)

    new_entries: dict[str, str] = {}
    pieces: list[str] = []
    cursor = 0
    for span in spans:
        value = text[span.start : span.end]
        if value not in tag_by_value:
            label = TAGS[span.entity]
            counters[label] = counters.get(label, 0) + 1
            tag_by_value[value] = f"[{label}_{counters[label]}]"
            new_entries[tag_by_value[value]] = value
        tag = tag_by_value[value]
        pieces += [text[cursor : span.start], tag]
        cursor = span.end
    pieces.append(text[cursor:])
    return MaskResult("".join(pieces), new_entries)
