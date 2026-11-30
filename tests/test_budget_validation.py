"""Unit and modal boundary tests for unified TUI budget ceiling validation (#18)."""

from __future__ import annotations

import pytest
from textual.widgets import Input, Static

from argus.config import MAX_BUDGET_USD, MIN_BUDGET_USD, ArgusConfig
from argus.tui.app import ArgusTUIApp
from argus.tui.modals.config import ConfigModal
from argus.tui.modals.policy import PolicyModal
from argus.tui.modals.validation import BUDGET_MAX_USD, BUDGET_MIN_USD, BUDGET_RANGE_TEXT, validate_budget_ceiling


def test_shared_budget_constants_match_config():
    assert BUDGET_MIN_USD == MIN_BUDGET_USD == 0.01
    assert BUDGET_MAX_USD == MAX_BUDGET_USD == 10.0
    assert BUDGET_RANGE_TEXT == "$0.01 – $10.00"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("0.01", 0.01),
        ("$0.01", 0.01),
        ("7.50", 7.50),
        ("$10.00 USD", 10.0),
        ("10.00usd", 10.0),
    ],
)
def test_validate_budget_ceiling_accepts_valid_inputs(raw: str, expected: float):
    val, err = validate_budget_ceiling(raw)
    assert err is None
    assert val == pytest.approx(expected)


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "abc",
        "0",
        "0.00",
        "0.009",
        "-1.00",
        "10.01",
        "nan",
        "inf",
        "-inf",
    ],
)
def test_validate_budget_ceiling_rejects_invalid_and_out_of_range_inputs(raw: str):
    val, err = validate_budget_ceiling(raw)
    assert val is None
    assert err is not None


@pytest.mark.asyncio
@pytest.mark.parametrize("raw,accepted,expected", [("0.01", True, 0.01), ("7.50", True, 7.50), ("10.00", True, 10.0), ("0.009", False, None), ("10.01", False, None), ("nan", False, None)])
async def test_config_modal_budget_boundaries(raw: str, accepted: bool, expected):
    app = ArgusTUIApp(workspace=".")
    dismissed = []
    async with app.run_test() as pilot:
        modal = ConfigModal(config_type="budget", current_config=ArgusConfig(budget_limit_usd=0.05))
        app.push_screen(modal, callback=dismissed.append)
        await pilot.pause()

        inp = modal.query_one("#config-input", Input)
        inp.value = raw
        await pilot.press("enter")
        await pilot.pause()

        if accepted:
            assert dismissed == [{"type": "budget", "value": expected}]
        else:
            assert dismissed == []
            err_text = str(modal.query_one("#config-error", Static).content)
            assert err_text != ""


@pytest.mark.asyncio
@pytest.mark.parametrize("raw,accepted,expected", [("0.01", True, 0.01), ("7.50", True, 7.50), ("10.00", True, 10.0), ("0.009", False, None), ("10.01", False, None), ("nan", False, None)])
async def test_policy_modal_budget_boundaries(raw: str, accepted: bool, expected):
    app = ArgusTUIApp(workspace=".")
    dismissed = []
    async with app.run_test() as pilot:
        modal = PolicyModal(current_config=ArgusConfig(budget_limit_usd=0.05))
        app.push_screen(modal, callback=dismissed.append)
        await pilot.pause()

        inp = modal.query_one("#config-input", Input)
        inp.value = raw
        modal.action_save_policy()
        await pilot.pause()

        if accepted:
            assert len(dismissed) == 1
            assert dismissed[0]["budget"] == pytest.approx(expected)
        else:
            assert dismissed == []
            err_text = str(modal.query_one("#config-error", Static).content)
            assert err_text != ""
