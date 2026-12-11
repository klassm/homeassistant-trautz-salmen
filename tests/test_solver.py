"""E2E solver test against an in-process aiohttp server.

Replays the real request/response chain of the Dec 10 probing session:
door page → captcha → confirmation POST → final submit POST.
"""

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from custom_components.trautz_salmen.solver import Account, solve_for_account


@pytest.fixture
async def aiohttp_server():
    """Local replacement for the pytest-aiohttp fixture."""
    servers: list[TestServer] = []

    async def start(app: web.Application) -> TestServer:
        # "localhost", not the default 127.0.0.1: aiohttp's cookie jar
        # drops cookies from IP-address hosts.
        server = TestServer(app, host="localhost")
        await server.start_server()
        servers.append(server)
        return server

    yield start
    for server in servers:
        await server.close()


def _make_app(fixtures, create_response: str):
    """Serve the real page snapshots; wrong captcha gets the error page."""
    posts = []
    door_gets = {"n": 0}

    async def door(request):
        # Every door GET opens a fresh server session, like the real site.
        door_gets["n"] += 1
        resp = web.Response(text=fixtures("page3.html"), content_type="text/html")
        resp.set_cookie("fe_typo_user", f"cook{door_gets['n']}")
        return resp

    async def captcha(request):
        return web.Response(body=b"fake-captcha-bytes")

    async def form_post(request):
        body = await request.post()
        posts.append((dict(request.query), dict(body), dict(request.cookies)))
        action = request.query.get("tx_powermail_pi1[action]", "")
        if action == "create":
            return web.Response(
                text=fixtures(create_response), content_type="text/html"
            )
        if body["tx_powermail_pi1[field][captcha]"] == "4":
            return web.Response(
                text=fixtures("confirm3.html"), content_type="text/html"
            )
        return web.Response(text=fixtures("confirm.html"), content_type="text/html")

    app = web.Application()
    app.add_routes(
        [
            web.get("/adventskalender/10", door),
            web.post("/adventskalender/10", form_post),
            web.get("/typo3temp/assets/tx_powermail/Captcha2691.png", captcha),
        ]
    )
    return app, posts


@pytest.fixture
async def adventskalender_server(aiohttp_server, fixtures):
    app, posts = _make_app(fixtures, "final3.html")
    server = await aiohttp_server(app)
    return server, posts


async def good_ai_solve(question, captcha_bytes):
    assert question.startswith("Wie viele Arme hat ein typischer")
    assert captcha_bytes == b"fake-captcha-bytes"
    return {"antwort": "B) 6", "captcha": 4}


async def test_solve_for_account_submits(adventskalender_server):
    server, posts = adventskalender_server
    result = await solve_for_account(
        Account("Test Tester", "test@example.com"),
        10,
        good_ai_solve,
        submit=True,
        base_url=str(server.make_url("")),
    )
    assert result["ok"] is True
    assert result["submitted"] is True
    assert result["antwort"] == "B) 6"
    assert result["captcha"] == "4"
    assert len(posts) == 2
    confirmation, final = posts
    assert confirmation[0]["tx_powermail_pi1[action]"] == "confirmation"
    assert confirmation[1]["tx_powermail_pi1[field][__hp]"] == ""
    assert confirmation[1]["tx_powermail_pi1[field][name]"] == "Test Tester"
    assert final[0]["tx_powermail_pi1[action]"] == "create"
    assert final[1]["tx_powermail_pi1[field][captcha]"] == "4"
    # Both POSTs must carry the cookie of the same session (U2).
    assert confirmation[2]["fe_typo_user"] == "cook1"
    assert final[2]["fe_typo_user"] == "cook1"


async def test_solve_for_account_dry_run(adventskalender_server):
    server, posts = adventskalender_server
    result = await solve_for_account(
        Account("Test Tester", "test@example.com"),
        10,
        good_ai_solve,
        submit=False,
        base_url=str(server.make_url("")),
    )
    assert result["ok"] is True
    assert result["submitted"] is False
    assert len(posts) == 1


async def test_solve_for_account_retries_wrong_captcha(adventskalender_server):
    server, posts = adventskalender_server
    attempts = {"n": 0}

    async def flaky_ai_solve(question, captcha_bytes):
        attempts["n"] += 1
        if attempts["n"] == 1:
            return {"antwort": "B) 6", "captcha": 999}
        return {"antwort": "B) 6", "captcha": 4}

    result = await solve_for_account(
        Account("Test Tester", "test@example.com"),
        10,
        flaky_ai_solve,
        submit=True,
        base_url=str(server.make_url("")),
    )
    assert result["ok"] is True
    assert result["submitted"] is True
    assert attempts["n"] == 2
    assert len(posts) == 3  # failed + retried confirmation + final submit
    # The retry used a fresh cookie session (U2).
    assert posts[0][2]["fe_typo_user"] == "cook1"
    assert posts[1][2]["fe_typo_user"] == "cook2"
    assert posts[2][2]["fe_typo_user"] == "cook2"


async def test_solve_for_account_normalizes_captcha(adventskalender_server):
    server, posts = adventskalender_server

    async def stringy_ai_solve(question, captcha_bytes):
        return {"antwort": "B) 6", "captcha": " 4.0 "}

    result = await solve_for_account(
        Account("Test Tester", "test@example.com"),
        10,
        stringy_ai_solve,
        submit=True,
        base_url=str(server.make_url("")),
    )
    assert result["captcha"] == "4"
    assert posts[0][1]["tx_powermail_pi1[field][captcha]"] == "4"


async def test_solve_for_account_gives_up(adventskalender_server):
    server, posts = adventskalender_server

    async def bad_ai_solve(question, captcha_bytes):
        return {"antwort": "B) 6", "captcha": 999}

    result = await solve_for_account(
        Account("Test Tester", "test@example.com"),
        10,
        bad_ai_solve,
        submit=True,
        base_url=str(server.make_url("")),
    )
    assert result["ok"] is False
    assert result["submitted"] is False
    assert "Captcha" in result["error"]
    assert len(posts) == 2


async def test_solve_for_account_failed_final_submit_is_terminal(
    aiohttp_server, fixtures
):
    """A rejected final submit must not be retried (no double entry)."""
    app, posts = _make_app(fixtures, "confirm.html")
    server = await aiohttp_server(app)

    result = await solve_for_account(
        Account("Test Tester", "test@example.com"),
        10,
        good_ai_solve,
        submit=True,
        base_url=str(server.make_url("")),
    )
    assert result["ok"] is False
    assert result["error"] == "Einsendung wurde nicht bestätigt"
    assert len(posts) == 2  # confirmation + one final POST, no retry
