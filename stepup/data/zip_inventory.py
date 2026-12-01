# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Create ZIP with all files listed in an inventory file."""

import argparse
import datetime as dt
import stat
import sys
import tempfile
import zipfile
from collections.abc import Sequence

from stepup.core.api import amend
from stepup.core.exceptions import PathError
from stepup.core.extapi import check_input_file, console_script
from stepup.core.path import Path, StrPath, check_extension, make_path_out, to_slash

from .inventory import (
    InventoryError,
    LinkRecord,
    check_record,
    compute_record,
    open_inventory,
)

__all__ = ("main",)


TIMESTAMP = dt.datetime(1980, 1, 1).timestamp()

LINK_MODE = stat.S_IFLNK | 0o777
"""The mode stored in the ZIP file for every symbolic link, whatever its mode on disk.

Linux always gives a link these permission bits,
macOS derives them from the umask and Windows from the read-only attribute.
None of them uses the permission bits of a link for access checks,
so storing one fixed mode makes the ZIP file independent of the platform.
"""


@console_script("sd-zip-inventory")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sd-zip-inventory` console script."""
    args = parse_args(argv)
    check_input_file(args.inventory, "inventory")
    zip_inventory(args.inventory, args.path_out)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sd-zip-inventory`.

    Returns
    -------
    args
        The arguments, with the ZIP file derived from `dest` in `path_out`.
    """
    parser = argparse.ArgumentParser(
        prog="sd-zip-inventory",
        description="Create a reproducible ZIP file with all files listed in an inventory, "
        "after checking them.",
    )
    parser.add_argument(
        "inventory",
        type=Path,
        help="The inventory file with all files to be zipped, with the extension .jsonl. "
        "The files will be checked against the inventory before archiving. "
        "The inventory itself is not added to the ZIP file.",
    )
    parser.add_argument(
        "dest",
        nargs="?",
        type=to_slash,
        help="Output destination: omitted, a directory with a trailing slash, or a file. "
        "When omitted, the output is written next to the inventory, with the extension .zip. "
        "When it is a directory, the output has the name of the inventory, "
        "with the extension .zip. "
        "A file must have the extension .zip.",
    )
    args = parser.parse_args(argv)
    try:
        args.path_out = _resolve_dest(args.inventory, args.dest)
    except (PathError, ValueError) as exc:
        parser.error(str(exc))
    return args


def _resolve_dest(path_inventory: Path, dest: str | None) -> Path:
    """Derive the ZIP file from the destination given on the command line.

    Parameters
    ----------
    path_inventory
        The inventory file, with the extension `.jsonl`.
    dest
        `None`, a directory with a trailing slash, or a file with the extension `.zip`,
        as for `stepup.data.api.zip_inventory()`.

    Returns
    -------
    path_zip
        The ZIP file to write.

    Raises
    ------
    PathError
        When the inventory does not have the extension `.jsonl`,
        when `dest` is a file without the extension `.zip`,
        or when `dest` is an existing directory without a trailing slash.
    ValueError
        When the directory of the ZIP file does not exist.
    """
    check_extension(path_inventory, ".jsonl", "inventory")
    path_zip = make_path_out(path_inventory, dest, ".zip", reject_existing_dir=True)
    # Checked before zipping, which may take long, instead of when the ZIP file is moved.
    path_dir = path_zip.parent
    if not (path_dir == "" or path_dir.is_dir()):
        raise ValueError(f"The directory of the ZIP file does not exist: {path_dir}")
    return path_zip


def zip_inventory(path_inventory: StrPath, path_zip: StrPath):
    """Create a reproducible zip file.

    Parameters
    ----------
    path_inventory
        The inventory file, with the extension `.jsonl`.
        All files listed in the inventory are checked and then zipped.
        They are checked against the digests in the inventory when it has them,
        and otherwise only against the sizes, permission bits and link targets.
        The listed files are amended as inputs of the current step,
        so that the ZIP file is rebuilt when they change,
        except for symbolic links to directories.
        The paths in the ZIP file are those of the records,
        so they must not start with `../`.
        The inventory itself is not added to the ZIP file.
    path_zip
        The ZIP file to be created, with the extension `.zip`.
        The existing ZIP file with the same path is only overwritten
        when the ZIP file is first successfully created in a temporary directory.

    Raises
    ------
    PathError
        When `path_inventory` does not have the extension `.jsonl`,
        or when `path_zip` does not have the extension `.zip`.
    InventoryError
        When a file differs from its record,
        or when a record has a path outside the directory of the inventory.
    """
    path_inventory = Path(path_inventory)
    check_extension(path_inventory, ".jsonl", "path_inventory")
    path_zip = Path(path_zip)
    check_extension(path_zip, ".zip", "path_zip")

    root = path_inventory.parent
    with open_inventory(path_inventory) as reader:
        header = reader.header
        refs = list(reader)
    for ref in refs:
        if ref.path == ".." or ref.path.startswith("../"):
            raise InventoryError(
                f"Cannot zip {ref.path} from {path_inventory}, "
                "because it is outside the directory of the inventory."
            )
    # Without the listed files as inputs, StepUp would only rerun this step
    # when the inventory changes, which it does not when a file changes but keeps its size
    # and the inventory has no digests.
    # A link to a directory is left out, because StepUp does not accept directories as inputs,
    # but its target is still checked below.
    paths = [(root / ref.path).normpath() for ref in refs]
    amend(inp=[path for path in paths if not path.is_dir()])

    with tempfile.TemporaryDirectory("sd-zip-inventory") as path_tmp:
        path_tmp = Path(path_tmp)
        path_zip_tmp = path_tmp / "out.zip"
        with zipfile.ZipFile(path_zip_tmp, "w") as fz:
            for ref in refs:
                # Copy the file to a temp dir.
                # This saves bandwidth in case of remote datasets
                # and allows fixing the timestamp before compression.
                src = root / ref.path
                dst = path_tmp / "todo"
                dst.remove_p()
                src.copy(dst, follow_symlinks=False)
                new = compute_record(dst, path_tmp, header.hash_algo, header.mode)
                check_record(new, ref)
                if isinstance(ref, LinkRecord):
                    zipinfo = zipfile.ZipInfo(ref.path)
                    zipinfo.create_system = 3  # 3 means Unix
                    zipinfo.external_attr |= LINK_MODE << 16
                    fz.writestr(zipinfo, dst.readlink())
                else:
                    dst.utime((TIMESTAMP, TIMESTAMP))
                    fz.write(dst, ref.path, zipfile.ZIP_DEFLATED)
        path_zip_tmp.move(path_zip)


if __name__ == "__main__":
    sys.exit(main())
