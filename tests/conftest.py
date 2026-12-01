# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Pytest configuration."""

import pytest

pytest.register_assert_rewrite("stepup.data.pytest")

# As a plugin, `stepup.core.pytest` also gets its assertions rewritten.
pytest_plugins = ("stepup.core.pytest",)


@pytest.fixture(autouse=True)
def _unset_stepup_debug(monkeypatch: pytest.MonkeyPatch):
    """Pin `STEPUP_DEBUG` off, because unit tests inherit the developer's environment.

    With `STEPUP_DEBUG` set, a console script raises a `ReportedError` again
    instead of reporting it as a message, which changes what the tests observe.
    Tests that exercise the debug path set the variable themselves.
    The examples are unaffected, because `run_example()` sets `STEPUP_DEBUG=1` in their environment.
    """
    monkeypatch.delenv("STEPUP_DEBUG", raising=False)
