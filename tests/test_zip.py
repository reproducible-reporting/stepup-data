# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.data.zip_inventory."""

import contextlib
import zipfile

import pytest

from stepup.core.exceptions import PathError
from stepup.core.path import Path
from stepup.data.make_inventory import write_inventory
from stepup.data.zip_inventory import main, zip_inventory


def test_simple_chdir(path_tmp):
    with contextlib.chdir(path_tmp):
        with open("a.txt", "w", encoding="utf-8", newline="\n") as fh:
            fh.write("Aaa")
        with open("b.txt", "w", encoding="utf-8", newline="\n") as fh:
            fh.write("Bbb")
        write_inventory("inventory.jsonl", ["a.txt", "b.txt"])
        zip_inventory("inventory.jsonl", "test.zip")
        with zipfile.ZipFile("test.zip", "r") as fz:
            assert fz.namelist() == ["a.txt", "b.txt"]
            assert fz.read("a.txt") == b"Aaa"
            assert fz.read("b.txt") == b"Bbb"


def test_amend(path_tmp, monkeypatch):
    """The listed files are inputs, so that the ZIP file is rebuilt when they change."""
    calls = []
    monkeypatch.setattr("stepup.data.zip_inventory.amend", lambda inp=(): calls.append(inp))
    (path_tmp / "sub").mkdir()
    for name in ["a.txt", "sub/b.txt"]:
        with open(path_tmp / name, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("Aaa")
    write_inventory(
        path_tmp / "inventory.jsonl", [path_tmp / "a.txt", path_tmp / "sub/b.txt"], do_amend=False
    )
    zip_inventory(path_tmp / "inventory.jsonl", path_tmp / "inventory.zip")
    assert calls == [[path_tmp / "a.txt", path_tmp / "sub/b.txt"]]


@pytest.mark.requires_symlinks
def test_amend_link_directory(path_tmp, monkeypatch):
    """A link to a directory is zipped as a link, but not amended as an input."""
    calls = []
    monkeypatch.setattr("stepup.data.zip_inventory.amend", lambda inp=(): calls.append(inp))
    with contextlib.chdir(path_tmp):
        Path("sub").mkdir()
        Path("link").symlink_to("sub", target_is_directory=True)
        with open("a.txt", "w", encoding="utf-8", newline="\n") as fh:
            fh.write("Aaa")
        write_inventory("inventory.jsonl", ["a.txt", "link"], do_amend=False)
        zip_inventory("inventory.jsonl", "inventory.zip")
        assert calls == [["a.txt"]]
        with zipfile.ZipFile("inventory.zip", "r") as fz:
            assert fz.namelist() == ["a.txt", "link"]
            assert fz.read("link") == b"sub"


def test_simple(path_tmp):
    with open(path_tmp / "a.txt", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Aaa")
    with open(path_tmp / "b.txt", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Bbb")
    write_inventory(path_tmp / "inventory.jsonl", [path_tmp / "a.txt", path_tmp / "b.txt"])
    zip_inventory(path_tmp / "inventory.jsonl", path_tmp / "inventory.zip")
    with zipfile.ZipFile(path_tmp / "inventory.zip", "r") as fz:
        assert fz.namelist() == ["a.txt", "b.txt"]
        assert fz.read("a.txt") == b"Aaa"
        assert fz.read("b.txt") == b"Bbb"


def test_suffix_any_case(path_tmp):
    """The extensions of the inventory and the ZIP file are recognized in any case."""
    with open(path_tmp / "a.txt", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("Aaa")
    write_inventory(path_tmp / "Inventory.JSONL", [path_tmp / "a.txt"])
    zip_inventory(path_tmp / "Inventory.JSONL", path_tmp / "Upload.ZIP")
    with zipfile.ZipFile(path_tmp / "Upload.ZIP", "r") as fz:
        assert fz.namelist() == ["a.txt"]


@pytest.mark.parametrize(
    ("dest", "path_zip"),
    [
        (None, "sub/inventory.zip"),
        ("./", "inventory.zip"),
        ("archive/", "archive/inventory.zip"),
        ("archive/upload.zip", "archive/upload.zip"),
    ],
)
def test_main_dest(path_tmp, dest: str | None, path_zip: str):
    with contextlib.chdir(path_tmp):
        (path_tmp / "sub").mkdir()
        (path_tmp / "archive").mkdir()
        with open("sub/a.txt", "w", encoding="utf-8", newline="\n") as fh:
            fh.write("Aaa")
        write_inventory("sub/inventory.jsonl", ["sub/a.txt"])
        main(["sub/inventory.jsonl"] + ([] if dest is None else [dest]))
        with zipfile.ZipFile(path_zip, "r") as fz:
            assert fz.namelist() == ["a.txt"]


@pytest.mark.parametrize(
    ("dest", "message"),
    [
        (
            "archive",
            "`dest` must end with / for a directory, got archive. "
            "Use archive/ to write archive/inventory.zip.",
        ),
        (".", "`dest` must end with / for a directory, got .. Use ./ to write inventory.zip."),
        ("missing/", "The directory of the ZIP file does not exist: missing"),
        ("upload.tar", "`dest` must have the extension `.zip`, got upload.tar."),
    ],
)
def test_main_dest_error(path_tmp, capsys, dest: str, message: str):
    with contextlib.chdir(path_tmp):
        (path_tmp / "archive").mkdir()
        with open("a.txt", "w", encoding="utf-8", newline="\n") as fh:
            fh.write("Aaa")
        write_inventory("inventory.jsonl", ["a.txt"])
        with pytest.raises(SystemExit):
            main(["inventory.jsonl", dest])
        assert message in capsys.readouterr().err
        assert not (path_tmp / "inventory.zip").exists()


def test_main_inventory_suffix(path_tmp, capsys):
    with contextlib.chdir(path_tmp), pytest.raises(SystemExit):
        main(["inventory.json"])
    assert "`inventory` must have the extension `.jsonl`" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("path_inventory", "path_zip", "message"),
    [
        ("inventory.json", "inventory.zip", "`path_inventory` must have the extension `.jsonl`"),
        ("inventory.jsonl", "inventory.tar", "`path_zip` must have the extension `.zip`"),
    ],
)
def test_zip_inventory_suffix(path_tmp, path_inventory: str, path_zip: str, message: str):
    with pytest.raises(PathError, match=message):
        zip_inventory(path_tmp / path_inventory, path_tmp / path_zip)
