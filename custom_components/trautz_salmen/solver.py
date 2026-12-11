"""HTTP orchestration: solve one Adventskalender day for one account."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

import aiohttp

from .const import BASE_URL
from .parser import (
    SolveError,
    build_confirmation_data,
    door_url,
    is_success,
    parse_confirmation_page,
    parse_door_page,
)

# Solves quiz + captcha for a question and captcha image.
AiSolve = Callable[[str, bytes], Awaitable[dict[str, Any]]]

MAX_ATTEMPTS = 2


@dataclass(slots=True)
class Account:
    """A participant of the Adventskalender."""

    name: str
    email: str


async def solve_for_account(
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
    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await _attempt(account, day, ai_solve, submit, base_url, attempt)
        except (
            SolveError,
            aiohttp.ClientError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
        ) as err:
            last_error = err

    return _result(account, day, submitted=False, ok=False, error=str(last_error or ""))


async def _attempt(
    account: Account,
    day: int,
    ai_solve: AiSolve,
    submit: bool,
    base_url: str,
    attempt: int,
) -> dict[str, Any]:
    url = f"{base_url}{door_url(day)}"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise SolveError(f"Tür {day} nicht erreichbar (HTTP {resp.status})")
            door = parse_door_page(await resp.text())

        async with session.get(f"{base_url}{door.captcha_path}") as resp:
            if resp.status != 200:
                raise SolveError(f"Captcha nicht ladbar (HTTP {resp.status})")
            captcha_bytes = await resp.read()

        ai_result = await ai_solve(door.question, captcha_bytes)
        antwort = str(ai_result["antwort"]).strip()
        # ai_task may return 4, "4" or 4.0 depending on the model
        captcha = str(int(float(str(ai_result["captcha"]).strip())))
        if not antwort:
            raise SolveError("KI-Antwort unvollständig")

        async with session.post(
            f"{base_url}{door.form_action}",
            data=build_confirmation_data(
                door.inputs, account.name, account.email, antwort, captcha
            ),
        ) as resp:
            confirmation_html = await resp.text()
        try:
            confirmation = parse_confirmation_page(confirmation_html)
        except SolveError as err:
            raise SolveError(f"Versuch {attempt}: {err}") from err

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

        async with session.post(
            f"{base_url}{confirmation.form_action}", data=confirmation.inputs
        ) as resp:
            final_html = await resp.text()
        if not is_success(final_html):
            raise SolveError("Einsendung wurde nicht bestätigt")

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
