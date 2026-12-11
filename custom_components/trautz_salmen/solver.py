"""HTTP orchestration: solve one Adventskalender day for one account."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import aiohttp

from .const import AI_ANTWORT, AI_CAPTCHA, BASE_URL
from .parser import (
    MarkupError,
    SolveError,
    build_confirmation_data,
    door_url,
    is_success,
    parse_confirmation_page,
    parse_door_page,
)

_LOGGER = logging.getLogger(__name__)

# Solves quiz + captcha for a question and captcha image.
type AiSolve = Callable[[str, bytes], Awaitable[dict[str, Any]]]

MAX_ATTEMPTS = 2
AI_TIMEOUT = 120
MAX_ANTWORT_LEN = 200
MAX_CAPTCHA_BYTES = 1_048_576
HTTP_TIMEOUT = aiohttp.ClientTimeout(total=30)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15"
    )
}


@dataclass(slots=True)
class Account:
    """A participant of the Adventskalender."""

    name: str
    email: str


async def adventskalender_solve_for_account(
    account: Account,
    day: int,
    ai_solve: AiSolve,
    submit: bool = True,
    base_url: str = BASE_URL,
) -> dict[str, Any]:
    """Solve day `day` for one account and return a result dict.

    The captcha is bound to the cookie session, so every attempt gets a
    fresh session and a fresh captcha. Never raises; errors land in the
    result dict.
    """
    url = f"{base_url}{door_url(day)}"
    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await _attempt(account, day, ai_solve, submit, base_url)
        except MarkupError as err:
            # Terminal: a retry could double-submit the entry.
            last_error = err
            break
        except Exception as err:
            # Everything else (network, AI, bad page data) may be fixed
            # by a fresh session and captcha, and one account's failure
            # must never kill the remaining accounts.
            last_error = err
            if attempt < MAX_ATTEMPTS:
                _LOGGER.warning(
                    "Tag %s: Versuch %d für %s fehlgeschlagen: %r",
                    day,
                    attempt,
                    account.email,
                    err,
                )
    _LOGGER.error("Tag %s für %s fehlgeschlagen: %r", day, account.email, last_error)
    return _result(
        account, day, url=url, submitted=False, ok=False, error=str(last_error or "")
    )


async def _attempt(
    account: Account,
    day: int,
    ai_solve: AiSolve,
    submit: bool,
    base_url: str,
) -> dict[str, Any]:
    url = f"{base_url}{door_url(day)}"
    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT, headers=HEADERS) as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise SolveError(f"Tür {day} nicht erreichbar (HTTP {resp.status})")
            door = parse_door_page(await resp.text())

        async with session.get(f"{base_url}{door.captcha_path}") as resp:
            if resp.status != 200:
                raise SolveError(f"Captcha-Bild nicht ladbar (HTTP {resp.status})")
            captcha_bytes = await resp.read()
        if len(captcha_bytes) > MAX_CAPTCHA_BYTES:
            raise SolveError("Captcha-Bild unplausibel groß")

        async with asyncio.timeout(AI_TIMEOUT):
            ai_result = await ai_solve(door.question, captcha_bytes)
        antwort = str(ai_result[AI_ANTWORT]).strip()
        # ai_task may return 4, "4" or 4.0 depending on the model
        captcha = str(int(float(str(ai_result[AI_CAPTCHA]).strip())))
        if not antwort:
            raise SolveError("KI-Antwort unvollständig")
        if len(antwort) > MAX_ANTWORT_LEN:
            raise SolveError("KI-Antwort unplausibel lang")

        # A confirmation POST never creates the entry, so failures here
        # are safe to retry.
        # shortcut: the form declares multipart but urlencoded is proven
        # to work (Dec 2026); retest if submissions start failing.
        async with session.post(
            f"{base_url}{door.form_action}",
            data=build_confirmation_data(
                door.inputs, account.name, account.email, antwort, captcha
            ),
            allow_redirects=False,
        ) as resp:
            if resp.status != 200:
                raise SolveError(f"Bestätigung fehlgeschlagen (HTTP {resp.status})")
            confirmation = parse_confirmation_page(await resp.text())

        if not submit:
            return _result(
                account,
                day,
                url=url,
                question=door.question,
                antwort=antwort,
                captcha=captcha,
                submitted=False,
                ok=True,
            )

        # The final POST can create the entry server-side even on a bad
        # response, so any failure here is terminal: never retry.
        try:
            async with session.post(
                f"{base_url}{confirmation.form_action}",
                data=confirmation.inputs,
                allow_redirects=False,
            ) as resp:
                if resp.status != 200:
                    raise MarkupError(f"Absenden fehlgeschlagen (HTTP {resp.status})")
                final_html = await resp.text()
            if not is_success(final_html):
                raise MarkupError("Einsendung wurde nicht bestätigt")
        except (aiohttp.ClientError, TimeoutError, UnicodeDecodeError) as err:
            # A decode failure after a 200 means the entry may already
            # exist server-side — terminal, like every final-POST failure.
            raise MarkupError(f"Absenden fehlgeschlagen: {err}") from err

        _LOGGER.info(
            "Tag %s für %s eingereicht: %r (Captcha %s)",
            day,
            account.email,
            antwort,
            captcha,
        )
        return _result(
            account,
            day,
            url=url,
            question=door.question,
            antwort=antwort,
            captcha=captcha,
            submitted=True,
            ok=True,
        )


def _result(
    account: Account,
    day: int,
    *,
    url: str = "",
    question: str = "",
    antwort: str = "",
    captcha: str = "",
    submitted: bool,
    ok: bool,
    error: str = "",
) -> dict[str, Any]:
    return {
        "name": account.name,
        "email": account.email,
        "day": day,
        "url": url,
        "question": question,
        "antwort": antwort,
        "captcha": captcha,
        "submitted": submitted,
        "ok": ok,
        "error": error,
    }
