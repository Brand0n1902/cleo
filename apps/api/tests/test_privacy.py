import pytest

from cleo import privacy
from cleo.privacy import anonymize_for_traces, mask, mask_async, rehydrate


def test_masks_person_dni_phone_and_email() -> None:
    message = "Soy Carlos Ramírez, DNI 45879632, cel 987654321, correo carlos@correo.example"

    result = mask(message)

    for value in ("Carlos Ramírez", "45879632", "987654321", "carlos@correo.example"):
        assert value not in result.text
    for tag in ("[PERSONA_1]", "[DNI_1]", "[TELEFONO_1]", "[CORREO_1]"):
        assert tag in result.text
    assert result.new_entries["[DNI_1]"] == "45879632"


def test_phone_with_country_code() -> None:
    assert "[TELEFONO_1]" in mask("llámame al +51 987 654 321").text


def test_card_is_masked_only_when_luhn_is_valid() -> None:
    result = mask("tarjeta 4111 1111 1111 1111 y otra 4111 1111 1111 1112")

    assert "[TARJETA_1]" in result.text
    assert "4111 1111 1111 1112" in result.text


def test_ruc_is_masked() -> None:
    assert mask("mi RUC es 20123456789").text == "mi RUC es [RUC_1]"


def test_foreign_id_and_passport_need_context() -> None:
    assert "[CE_1]" in mask("mi carné de extranjería es 001234567").text
    assert "[PASAPORTE_1]" in mask("mi pasaporte es AB1234567").text
    assert mask("el código AB1234567").text == "el código AB1234567"


@pytest.mark.parametrize(
    "text",
    [
        "Quiero pagar S/ 1455.23 de la operación OP-100234 el 15/12/2026",
        "Te debo US$ 792.00 desde el 01/12/2026",
        "Hola, buenas tardes, quiero negociar mi deuda",
    ],
)
def test_collection_data_is_not_masked(text: str) -> None:
    assert mask(text).text == text


def test_same_value_keeps_its_tag_in_the_conversation() -> None:
    first = mask("mi DNI es 45879632")
    third = mask("repito: 45879632", known=first.new_entries)

    assert third.text == "repito: [DNI_1]"
    assert third.new_entries == {}


def test_different_values_get_numbered_tags() -> None:
    first = mask("mi DNI es 45879632")
    second = mask("y el de mi hermano 70123456", known=first.new_entries)

    assert "[DNI_2]" in second.text
    assert second.new_entries == {"[DNI_2]": "70123456"}


def test_rehydrate_restores_known_tags_only() -> None:
    entries = {"[PERSONA_1]": "Carlos Ramírez"}

    text = rehydrate("[PERSONA_1], tu deuda actual es S/ 2812.50. [DNI_7] no es tuyo.", entries)

    assert text == "Carlos Ramírez, tu deuda actual es S/ 2812.50. [DNI_7] no es tuyo."


def test_falls_back_to_rules_when_presidio_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(text: str) -> list[object]:
        raise RuntimeError("presidio is down")

    monkeypatch.setattr(privacy, "_detect_with_presidio", broken)

    result = mask("DNI 45879632, correo ana@correo.example")

    assert result.text == "DNI [DNI_1], correo [CORREO_1]"


def test_anonymizer_for_traces() -> None:
    text = anonymize_for_traces("escríbeme a carlos@correo.example o al 987654321")

    assert text == "escríbeme a <CORREO> o al <TELEFONO>"


async def test_mask_async_gives_the_same_result() -> None:
    assert (await mask_async("DNI 45879632")).text == "DNI [DNI_1]"


@pytest.mark.parametrize("text", ["hola", "Hola", "Muéstrame las deudas del cliente C-999"])
def test_chat_words_are_not_names(text: str) -> None:
    assert mask(text, {}).text == text


def test_a_greeting_does_not_hide_the_name_after_it() -> None:
    masked = mask("Hola, soy Carlos Ramírez", {}).text

    assert "Carlos" not in masked
    assert "[PERSONA_1]" in masked
