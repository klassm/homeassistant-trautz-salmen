"""Tests for the adventskalender_solve action handler with a fake hass."""

from datetime import datetime
from types import SimpleNamespace

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError

import custom_components.trautz_salmen.solver as solver
from custom_components.trautz_salmen import _async_adventskalender_solve
from custom_components.trautz_salmen.const import (
    CONF_AI_TASK_ENTITY,
    CONF_EMAIL,
    CONF_NAME,
    DATA_IMAGES,
    DATA_RUNNING,
    DOMAIN,
)


def _entry(name="Test Tester", email="test@example.com", state=ConfigEntryState.LOADED):
    return SimpleNamespace(
        data={
            CONF_NAME: name,
            CONF_EMAIL: email,
            CONF_AI_TASK_ENTITY: "ai_task.google_ai_task",
        },
        state=state,
    )


def _hass(entries):
    return SimpleNamespace(
        data={DOMAIN: {DATA_IMAGES: {}, DATA_RUNNING: False}},
        config_entries=SimpleNamespace(
            async_loaded_entries=lambda domain: list(entries)
        ),
    )


def _call(hass, submit=True):
    return SimpleNamespace(hass=hass, data={"submit": submit})


async def _fake_adventskalender_solve_for_account(
    account, day, ai_solve, submit, base_url=None
):
    return {
        "name": account.name,
        "email": account.email,
        "day": day,
        "url": "",
        "question": "",
        "antwort": "B) 6",
        "captcha": "4",
        "submitted": submit,
        "ok": True,
        "error": "",
    }


async def test_solve_rejects_non_december(monkeypatch):
    monkeypatch.setattr(
        "homeassistant.util.dt.now", lambda: datetime(2026, 11, 30, 7, 0, 0)
    )
    with pytest.raises(ServiceValidationError) as excinfo:
        await _async_adventskalender_solve(_call(_hass([_entry()])))
    assert excinfo.value.translation_key == "not_december"


async def test_solve_rejects_when_no_accounts(monkeypatch):
    monkeypatch.setattr(
        "homeassistant.util.dt.now", lambda: datetime(2026, 12, 11, 7, 0, 0)
    )
    with pytest.raises(ServiceValidationError) as excinfo:
        await _async_adventskalender_solve(_call(_hass([])))
    assert excinfo.value.translation_key == "no_accounts"


async def test_solve_rejects_when_already_running(monkeypatch):
    monkeypatch.setattr(
        "homeassistant.util.dt.now", lambda: datetime(2026, 12, 11, 7, 0, 0)
    )
    hass = _hass([_entry()])
    hass.data[DOMAIN][DATA_RUNNING] = True
    with pytest.raises(ServiceValidationError) as excinfo:
        await _async_adventskalender_solve(_call(hass))
    assert excinfo.value.translation_key == "adventskalender_solve_already_running"


async def test_solve_skips_unloaded_and_resets_flag(monkeypatch):
    monkeypatch.setattr(
        "homeassistant.util.dt.now", lambda: datetime(2026, 12, 11, 7, 0, 0)
    )
    monkeypatch.setattr(
        solver,
        "adventskalender_solve_for_account",
        _fake_adventskalender_solve_for_account,
    )
    hass = _hass(
        [_entry(), _entry(email="gone@example.com", state=ConfigEntryState.NOT_LOADED)]
    )

    response = await _async_adventskalender_solve(_call(hass, submit=False))

    # Only the LOADED entry produced a result; today's day is used.
    [result] = response["results"]
    assert result["email"] == "test@example.com"
    assert result["day"] == 11
    assert result["submitted"] is False
    assert hass.data[DOMAIN][DATA_RUNNING] is False
