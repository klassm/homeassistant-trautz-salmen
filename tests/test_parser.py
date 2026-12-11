import pytest

from custom_components.trautz_salmen.parser import (
    MarkupError,
    SolveError,
    build_confirmation_data,
    door_url,
    is_success,
    parse_confirmation_page,
    parse_door_page,
)


def test_door_url_mapping():
    assert door_url(1) == "/1"
    assert door_url(2) == "/2"
    assert door_url(17) == "/adventskalender/17-1"
    assert door_url(10) == "/adventskalender/10"
    assert door_url(24) == "/adventskalender/24"


def test_parse_door_page(fixtures):
    door = parse_door_page(fixtures("page3.html"))
    assert door.question == (
        "Wie viele Arme hat ein typischer Schneekristall? A) 7 B) 6 C) 8"
    )
    assert door.form_action.startswith("/adventskalender/10")
    assert "action%5D=confirmation" in door.form_action
    assert "Captcha" in door.captcha_path
    assert "hash=" in door.captcha_path
    names = [name for name, _ in door.inputs]
    assert "tx_powermail_pi1[field][__hp]" in names
    assert "tx_powermail_pi1[field][name]" in names
    assert "tx_powermail_pi1[field][captcha]" in names
    assert "tx_powermail_pi1[mail][form]" in names


def test_build_confirmation_data(fixtures):
    door = parse_door_page(fixtures("page3.html"))
    data = dict(
        build_confirmation_data(
            door.inputs, "Test Tester", "test@example.com", "B) 6", "4"
        )
    )
    assert data["tx_powermail_pi1[field][name]"] == "Test Tester"
    assert data["tx_powermail_pi1[field][e_mail]"] == "test@example.com"
    assert data["tx_powermail_pi1[field][antwort]"] == "B) 6"
    assert data["tx_powermail_pi1[field][captcha]"] == "4"
    assert data["tx_powermail_pi1[field][datenschutzerklaerunggelesen]"] == "Ja"
    assert data["tx_powermail_pi1[field][__hp]"] == ""
    assert data["tx_powermail_pi1[mail][form]"] == "195"


def test_parse_confirmation_page(fixtures):
    confirmation = parse_confirmation_page(fixtures("confirm3.html"))
    assert "action%5D=create" in confirmation.form_action
    assert len(confirmation.inputs) == 12
    data = dict(confirmation.inputs)
    assert data["tx_powermail_pi1[field][captcha]"] == "4"
    assert data["tx_powermail_pi1[field][antwort]"] == "B) 6"
    assert not any("__hp" in name for name, _ in confirmation.inputs)


def test_parse_confirmation_page_error(fixtures):
    with pytest.raises(SolveError, match="Captcha"):
        parse_confirmation_page(fixtures("confirm.html"))


def test_parse_door_page_without_form_is_markup_error(fixtures):
    with pytest.raises(MarkupError):
        parse_door_page(fixtures("final3.html"))


def test_parse_door_page_rejects_offsite_action(fixtures):
    html = fixtures("page3.html").replace(
        'action="/adventskalender/10', 'action="https://evil.example/adventskalender/10'
    )
    with pytest.raises(MarkupError, match="absolute URL"):
        parse_door_page(html)


def test_parse_door_page_question_without_options_is_markup_error(fixtures):
    """A decoy paragraph without answer options must not be solved."""
    html = fixtures("page3.html").replace("A) 7", "7")
    with pytest.raises(MarkupError, match="Antwortoptionen"):
        parse_door_page(html)


def test_parse_confirmation_page_unexpected_response_is_markup_error(fixtures):
    with pytest.raises(MarkupError, match="Bestätigungsseite"):
        parse_confirmation_page(fixtures("final3.html"))


def test_is_success(fixtures):
    assert is_success(fixtures("final3.html"))
    assert not is_success(fixtures("page3.html"))
