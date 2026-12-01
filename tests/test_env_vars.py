# SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Tests for stepup.data.env_vars."""

from stepup.core.path import Path
from stepup.core.pytest import EnvVarTests, run_stepup_config


class TestEnvVars(EnvVarTests):
    package = "stepup.data"
    title = "StepUp Data"
    secret_names = frozenset({"STEPUP_DATA_ZENODO_TOKEN"})


def test_stepup_config_masks_token(path_tmp: Path):
    token = "fake-token-1234567890"
    cp = run_stepup_config(path_tmp, {"STEPUP_DATA_ZENODO_TOKEN": token})
    assert cp.returncode == 0, cp.stdout + cp.stderr
    assert "# StepUp Data environment variables:\n#   STEPUP_DATA_ZENODO_TOKEN = " in cp.stdout
    assert token not in cp.stdout + cp.stderr
    assert "without effect" not in cp.stdout
    assert "ERROR" not in cp.stdout
