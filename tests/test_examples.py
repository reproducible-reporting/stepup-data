# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Run examples."""

import pytest

from stepup.core.path import Path
from stepup.core.pytest import EXAMPLE_TIMEOUT_MARK
from stepup.data.pytest import run_example

pytestmark = EXAMPLE_TIMEOUT_MARK


@pytest.mark.parametrize(
    "name",
    [
        "check_inventory",
        "inventory_built",
        "inventory_glob_built",
        "inventory_step_info",
        "make_inventory_list",
        "sync_zenodo",
        "zip_inventory",
        "zip_patterns",
        "zip_tree",
    ],
)
@pytest.mark.asyncio
async def test_example(path_tmp, name: str):
    await run_example(Path("tests/examples") / name, path_tmp)
