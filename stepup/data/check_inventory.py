# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Check that the files listed in an inventory match their records."""

import argparse
import sys
from collections.abc import Sequence

from stepup.core.api import amend
from stepup.core.exceptions import PathError
from stepup.core.extapi import check_input_file, console_script
from stepup.core.path import Path, StrPath, check_extension

from .inventory import check_record, compute_record, open_inventory

__all__ = ("main",)


@console_script("sd-check-inventory")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sd-check-inventory` console script."""
    args = parse_args(argv)
    check_input_file(args.inventory, "inventory")
    check_inventory(args.inventory)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sd-check-inventory`."""
    parser = argparse.ArgumentParser(
        prog="sd-check-inventory",
        description="Check that the files listed in an inventory match their records.",
    )
    parser.add_argument(
        "inventory",
        type=Path,
        help="An inventory file with the extension .jsonl, written by sd-make-inventory.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.inventory, ".jsonl", "inventory")
    except PathError as exc:
        parser.error(str(exc))
    return args


def check_inventory(path_inventory: StrPath):
    """Check that the files on disk match the records of an inventory.

    Parameters
    ----------
    path_inventory
        The inventory file, with the extension `.jsonl`.
        The paths of its records are relative to its parent directory.
        The listed files are amended as inputs of the current step,
        so that the check runs again when they change,
        except for symbolic links to directories.

    Raises
    ------
    PathError
        When `path_inventory` does not have the extension `.jsonl`.
    InventoryError
        When the inventory cannot be read or when a file differs from its record.
    """
    path_inventory = Path(path_inventory)
    check_extension(path_inventory, ".jsonl", "path_inventory")
    root = path_inventory.parent
    with open_inventory(path_inventory) as reader:
        header = reader.header
        refs = list(reader)
    # Without the listed files as inputs, StepUp would only rerun this step
    # when the inventory changes, which it does not when a file is damaged afterwards.
    # A link to a directory is left out, because StepUp does not accept directories as inputs,
    # but its target is still checked below.
    paths = [(root / ref.path).normpath() for ref in refs]
    amend(inp=[path for path in paths if not path.is_dir()])
    for ref in refs:
        new = compute_record(root / ref.path, root, header.hash_algo, header.mode)
        check_record(new, ref)


if __name__ == "__main__":
    sys.exit(main())
