"""Parsing and request building for the Adventskalender pages.

Pure functions on HTML strings (no I/O), tested against real page fixtures.
"""

from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

from .const import CONFIRM_MARKER, ERROR_MARKER, SUCCESS_MARKER


class SolveError(Exception):
    """Raised when a page does not look like expected."""


@dataclass(slots=True)
class DoorPage:
    """The parsed door page with the quiz form."""

    question: str
    form_action: str
    captcha_path: str
    inputs: list[tuple[str, str]]


@dataclass(slots=True)
class ConfirmationPage:
    """The parsed confirmation page with the final submit form."""

    form_action: str
    inputs: list[tuple[str, str]]


def door_url(day: int) -> str:
    """Return the door page path for the given day."""
    if day == 1:
        return "/1"
    if day == 2:
        return "/2"
    if day == 17:
        return "/adventskalender/17-1"
    return f"/adventskalender/{day}"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def _form_inputs(form) -> list[tuple[str, str]]:
    inputs = []
    for tag in form.find_all("input"):
        if tag.get("type") == "submit":
            continue
        name = tag.get("name")
        if not name:
            continue
        value = tag.get("value", "")
        inputs.append((name, value))
    return inputs


def parse_door_page(page_html: str) -> DoorPage:
    """Parse a door page: question, form action, captcha image, all inputs."""
    soup = BeautifulSoup(page_html, "html.parser")

    form = soup.find("form", attrs={"name": "field"})
    if form is None:
        raise SolveError("Kein Bewerbungsformular auf der Türseite gefunden")

    question_el = soup.select_one(".frame-type-text .frame-inner p")
    if question_el is None:
        raise SolveError("Quizfrage nicht gefunden")

    captcha_img = soup.select_one("img.powermail_captchaimage")
    if captcha_img is None or not captcha_img.get("src"):
        raise SolveError("Captcha-Bild nicht gefunden")

    return DoorPage(
        question=_normalize(question_el.get_text(" ")),
        form_action=html_lib.unescape(form["action"]),
        captcha_path=html_lib.unescape(captcha_img["src"]),
        inputs=_form_inputs(form),
    )


def build_confirmation_data(
    inputs: list[tuple[str, str]],
    name: str,
    email: str,
    antwort: str,
    captcha: int | str,
) -> list[tuple[str, str]]:
    """Fill the account data into the form inputs.

    Everything else (hidden fields, referrer, trusted properties) is kept
    exactly as the page sent it. The honeypot stays empty.
    """
    replacements = {
        "[field][name]": name,
        "[field][e_mail]": email,
        "[field][antwort]": antwort,
        "[field][datenschutzerklaerunggelesen]": "Ja",
        "[field][captcha]": str(captcha),
        "[field][__hp]": "",
    }
    data = []
    for field, value in inputs:
        for suffix, new_value in replacements.items():
            if field.endswith(suffix):
                value = new_value
                break
        data.append((field, value))
    return data


def parse_confirmation_page(page_html: str) -> ConfirmationPage:
    """Parse the confirmation page and return the final submit form.

    Raises SolveError if the site rejected the input (e.g. wrong captcha).
    """
    soup = BeautifulSoup(page_html, "html.parser")

    if ERROR_MARKER in page_html:
        errors = [
            _normalize(li.get_text(" "))
            for li in soup.select("ul.powermail_message_error li")
        ]
        raise SolveError("; ".join(errors) or "Formular wurde abgelehnt")

    if CONFIRM_MARKER not in page_html:
        raise SolveError("Unerwartete Antwort statt Bestätigungsseite")

    submit_form = None
    for form in soup.find_all("form", attrs={"name": "field"}):
        if form.find("input", attrs={"data-powermail-form-ajax": "submit"}):
            submit_form = form
            break
    if submit_form is None:
        raise SolveError("Absende-Formular nicht gefunden")

    return ConfirmationPage(
        form_action=html_lib.unescape(submit_form["action"]),
        inputs=_form_inputs(submit_form),
    )


def is_success(page_html: str) -> bool:
    """Return True if the page is the final thank-you page."""
    return SUCCESS_MARKER in page_html
