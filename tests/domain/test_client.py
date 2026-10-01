import pytest

from base_of_wellness.domain import Client, ClientAnonymized, InvalidPhone, normalize_phone
from base_of_wellness.domain.client import ANONYMIZED_FULL_NAME, ANONYMIZED_PHONE


def make_client(phone: str = "+7 (900) 123-45-67") -> Client:
    return Client(full_name="Иванова Мария", phone=phone, health_notes="жалобы на спину")


@pytest.mark.parametrize(
    "raw",
    ["+7 (900) 123-45-67", "8 900 123 45 67", "79001234567"],
)
def test_phone_is_normalized_to_single_form(raw: str) -> None:
    assert normalize_phone(raw) == "+79001234567"


def test_short_phone_is_rejected() -> None:
    with pytest.raises(InvalidPhone):
        normalize_phone("123-45-67")


def test_client_requires_phone() -> None:
    with pytest.raises(InvalidPhone):
        Client(full_name="Без телефона", phone="")


def test_anonymize_clears_personal_data_and_keeps_id() -> None:
    client = make_client()
    client_id = client.id
    client.anonymize()
    assert client.is_anonymized
    assert client.id == client_id
    assert client.phone == ANONYMIZED_PHONE == "+70000000000"
    assert client.full_name == ANONYMIZED_FULL_NAME == "Иван Иванов"
    assert client.email is None
    assert client.socials == {}
    assert client.reason_for_visit is None
    assert client.health_notes is None
    assert client.internal_notes is None


def test_anonymized_phone_is_already_normalized() -> None:
    assert normalize_phone(ANONYMIZED_PHONE) == ANONYMIZED_PHONE


def test_anonymized_client_cannot_be_edited() -> None:
    client = make_client()
    client.anonymize()
    with pytest.raises(ClientAnonymized):
        client.change_phone("+79001234568")
