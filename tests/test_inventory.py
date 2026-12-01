# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for inventory files."""

import contextlib
import hashlib
import json
import os
import stat
import zipfile

import pytest

from stepup.core.exceptions import PathError
from stepup.core.path import Path
from stepup.core.platform.oscompat import file_modes_available
from stepup.data.check_inventory import check_inventory
from stepup.data.check_inventory import main as check_main
from stepup.data.inventory import (
    HASH_ALGOS,
    MAX_LINE_LENGTH,
    FileRecord,
    InventoryError,
    InventoryHeader,
    LinkRecord,
    check_record,
    compute_record,
    format_header,
    format_record,
    open_inventory,
)
from stepup.data.make_inventory import main as make_main
from stepup.data.make_inventory import write_inventory
from stepup.data.pytest import mask_inventory_modes
from stepup.data.zip_inventory import LINK_MODE
from stepup.data.zip_inventory import main as zip_main


def write_text(path: str, text: str):
    """Write a text file with `\\n` line endings on every platform."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def assert_inventory(path: str, expected: str):
    """Compare an inventory file with the expected one, without file modes where files have none."""
    with open(path, encoding="utf-8", newline="") as fh:
        current = fh.read()
    if not file_modes_available():
        current = mask_inventory_modes(current)
        expected = mask_inventory_modes(expected)
    assert current == expected


def assert_reported(capsys: pytest.CaptureFixture, main, argv: list[str], message: str):
    """Check that a console script reports an error as a message without a traceback."""
    with pytest.raises(SystemExit) as exc_info:
        main(argv)
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert err.startswith(f"{main.prog}: error: ")
    assert message in err
    assert "Traceback" not in err


def read_records(path: str) -> list[FileRecord | LinkRecord]:
    """Read all records of an inventory."""
    with open_inventory(path) as reader:
        return list(reader)


MD5_AAA = hashlib.md5(b"aaa\n").hexdigest()
MD5_BBB = hashlib.md5(b"bbb\n").hexdigest()
MD5_HEADER = '{"fields":["md5","path","size"],"format":"stepup-inventory","version":1}\n'


def test_compute_record(path_tmp):
    (path_tmp / "sub").mkdir()
    write_text(path_tmp / "sub/a.txt", "aaa\n")
    record = compute_record(path_tmp / "sub/a.txt", path_tmp / "other")
    assert record == FileRecord("../sub/a.txt", MD5_AAA, 4)


def test_compute_record_mode(path_tmp):
    write_text(path_tmp / "a.txt", "aaa\n")
    os.chmod(path_tmp / "a.txt", 0o640)
    record = compute_record(path_tmp / "a.txt", path_tmp, "sha256", mode=True)
    assert record.digest == hashlib.sha256(b"aaa\n").hexdigest()
    if file_modes_available():
        assert record.mode == "rw-r-----"
    else:
        assert len(record.mode) == 9


def test_compute_record_directory(path_tmp):
    with pytest.raises(InventoryError, match="Not a regular file"):
        compute_record(path_tmp, path_tmp.parent)


def test_compute_record_missing(path_tmp):
    with pytest.raises(InventoryError, match=r"The file .*missing\.txt does not exist\."):
        compute_record(path_tmp / "missing.txt", path_tmp)


@pytest.mark.parametrize("modes", [True, False])
def test_check_record_modes(monkeypatch, modes: bool):
    monkeypatch.setattr("stepup.data.inventory.file_modes_available", lambda: modes)
    ref = FileRecord("a.txt", "0" * 32, 4, "rw-r--r--")
    other_mode = FileRecord("a.txt", "0" * 32, 4, "rw-rw-rw-")
    if modes:
        with pytest.raises(InventoryError, match="File mode"):
            check_record(other_mode, ref)
    else:
        check_record(other_mode, ref)
    with pytest.raises(InventoryError, match="File size"):
        check_record(FileRecord("a.txt", "0" * 32, 5, "rw-r--r--"), ref)
    with pytest.raises(InventoryError, match="File digest"):
        check_record(FileRecord("a.txt", "1" * 32, 4, "rw-r--r--"), ref)


def test_check_record_without_mode():
    """A reference without permission bits ignores those of the new record."""
    check_record(FileRecord("a.txt", "0" * 32, 4, "rwxrwxrwx"), FileRecord("a.txt", "0" * 32, 4))


def test_check_record_links():
    file = FileRecord("a.txt", "0" * 32, 4)
    link = LinkRecord("a.txt", "b.txt")
    check_record(link, LinkRecord("other.txt", "b.txt"))
    with pytest.raises(InventoryError, match=r"Link target should be c\.txt but got b\.txt"):
        check_record(link, LinkRecord("a.txt", "c.txt"))
    with pytest.raises(InventoryError, match="Expected a symbolic link but got a regular file"):
        check_record(file, link)
    with pytest.raises(InventoryError, match="Expected a regular file but got a symbolic link"):
        check_record(link, file)


BASIC_INVENTORY = f"""\
{MD5_HEADER}\
{{"md5":"{MD5_AAA}","path":"a.txt","size":4}}
{{"md5":"{MD5_BBB}","path":"b.txt","size":4}}
"""


def test_basic(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        write_text("b.txt", "bbb\n")
        make_main(["inventory.jsonl", "--pattern", "*.txt"])
        assert_inventory("inventory.jsonl", BASIC_INVENTORY)
        make_main(["inventory2.jsonl", "--paths", "a.txt", "b.txt"])
        assert_inventory("inventory2.jsonl", BASIC_INVENTORY)
        check_main(["inventory.jsonl"])
        write_text("b.txt", "BBB\n")
        assert_reported(capsys, check_main, ["inventory.jsonl"], "File digest mismatch: b.txt")


def test_output_suffix(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        with pytest.raises(SystemExit):
            make_main(["inventory.txt", "--paths", "a.txt"])
        assert "`dest` must have the extension `.jsonl`" in capsys.readouterr().err
        assert not Path("inventory.txt").exists()
        with pytest.raises(PathError, match=r"`path_out` must have the extension `\.jsonl`"):
            write_inventory("inventory.txt", ["a.txt"])
        with pytest.raises(SystemExit):
            make_main(["--paths", "a.txt"])
        assert "the following arguments are required: dest" in capsys.readouterr().err


def test_check_extension(path_tmp, capsys):
    path = path_tmp / "inventory.json"
    write_text(path, MD5_HEADER)
    with pytest.raises(PathError, match=r"`path_inventory` must have the extension `\.jsonl`"):
        check_inventory(path)
    with pytest.raises(SystemExit):
        check_main([path])
    assert "`inventory` must have the extension `.jsonl`" in capsys.readouterr().err


def test_no_input(path_tmp, capsys):
    with pytest.raises(SystemExit):
        make_main([path_tmp / "inventory.jsonl", "--exclude", "*.txt"])
    assert "At least one of `--paths`, `--pattern`" in capsys.readouterr().err


@pytest.mark.parametrize("path", ["inventory.jsonl", "./Inventory.JSONL"])
def test_paths_dest(capsys, path: str):
    with pytest.raises(SystemExit) as exc_info:
        make_main(["inventory.jsonl", "--paths", "a.txt", path])
    assert exc_info.value.code == 2
    message = f"`dest` must give an output path other than the input path {path}"
    assert message in capsys.readouterr().err


@pytest.mark.parametrize("option", ["--info-inp", "--info-out"])
def test_info_extension(path_tmp, capsys, option: str):
    with pytest.raises(SystemExit):
        make_main([path_tmp / "inventory.jsonl", option, "info.txt"])
    assert f"`{option}` must have the extension `.json`, got info.txt." in capsys.readouterr().err


def test_order(path_tmp):
    """The paths of --paths come first, in the given order, then the sorted included files.

    Later duplicates are dropped after normalization.
    """
    with contextlib.chdir(path_tmp):
        for name in ["a.txt", "b.txt", "c.txt", "d.txt", "e.csv"]:
            write_text(name, name)
        args = ["--paths", "c.txt", "./a.txt", "c.txt", "--pattern", "*.csv", "--pattern", "*.txt"]
        make_main(["inventory.jsonl", *args])
        paths = [record.path for record in read_records("inventory.jsonl")]
        assert paths == ["c.txt", "a.txt", "b.txt", "d.txt", "e.csv"]


def test_order_subdirectory(path_tmp):
    """Included files and those of --paths are deduplicated relative to the output."""
    with contextlib.chdir(path_tmp):
        Path("sub").mkdir()
        for name in ["sub/a.txt", "sub/b.txt", "top.txt"]:
            write_text(name, name)
        args = ["--paths", "top.txt", "sub/b.txt", "--pattern", "sub/*.txt"]
        make_main(["sub/inventory.jsonl", *args])
        paths = [record.path for record in read_records("sub/inventory.jsonl")]
        assert paths == ["../top.txt", "b.txt", "a.txt"]
        check_main(["sub/inventory.jsonl"])


def test_paths_repeated(path_tmp):
    """The option --paths takes several files, can be repeated and keeps the order."""
    with contextlib.chdir(path_tmp):
        for name in ["a.txt", "b.txt", "c.txt"]:
            write_text(name, name)
        make_main(["inventory.jsonl", "--paths", "b.txt", "a.txt", "--paths", "c.txt"])
        paths = [record.path for record in read_records("inventory.jsonl")]
        assert paths == ["b.txt", "a.txt", "c.txt"]


def test_unquoted_pattern(path_tmp, capsys):
    """The words of a pattern that the shell expanded are not silently accepted."""
    with contextlib.chdir(path_tmp):
        Path("data").mkdir()
        write_text("data/a.txt", "aaa\n")
        write_text("data/b.txt", "bbb\n")
        with pytest.raises(SystemExit):
            make_main(["inventory.jsonl", "--pattern", "data/a.txt", "data/b.txt"])
        assert "unrecognized arguments: data/b.txt" in capsys.readouterr().err
        assert not Path("inventory.jsonl").exists()


def test_literal_pattern(path_tmp, capsys):
    """A pattern without wildcards is rejected, e.g. the single match of an unquoted pattern."""
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        with pytest.raises(SystemExit):
            make_main(["inventory.jsonl", "--pattern", "a.txt"])
        assert "The pattern 'a.txt' has no wildcards. List a literal path with `--paths`." in (
            capsys.readouterr().err
        )
        assert not Path("inventory.jsonl").exists()


def test_literal_path_with_wildcard_characters(path_tmp):
    """A path of --paths is never interpreted as a pattern."""
    with contextlib.chdir(path_tmp):
        write_text("table[1].csv", "aaa\n")
        write_text("table1.csv", "bbb\n")
        make_main(["inventory.jsonl", "--paths", "table[1].csv"])
        assert [record.path for record in read_records("inventory.jsonl")] == ["table[1].csv"]


def test_exclude(path_tmp):
    """Excludes remove the paths of --paths and the matches of patterns."""
    with contextlib.chdir(path_tmp):
        Path("sub").mkdir()
        for name in ["a.txt", "b.log", "c.txt", "sub/d.log", "sub/e.txt"]:
            write_text(name, name)
        args = ["--paths", "b.log", "a.txt", "--pattern", "sub/*.log", "--pattern", "**/*.txt"]
        make_main(["inventory.jsonl", *args, "--exclude", "**/*.log", "--exclude", "c.txt"])
        paths = [record.path for record in read_records("inventory.jsonl")]
        assert paths == ["a.txt", "sub/e.txt"]


def test_exclude_not_on_disk(path_tmp):
    """An exclude is matched against the selected names, so it may match nothing."""
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        args = ["--paths", "a.txt", "--exclude", "missing.txt", "--exclude", "*.log"]
        make_main(["inv.jsonl", *args])
        assert [record.path for record in read_records("inv.jsonl")] == ["a.txt"]


def test_exclude_normalized(path_tmp):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        write_text("b.txt", "bbb\n")
        make_main(["inventory.jsonl", "--paths", "./a.txt", "./b.txt", "--exclude", "a.txt"])
        assert [record.path for record in read_records("inventory.jsonl")] == ["b.txt"]


def test_pattern_no_match(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        argv = ["inventory.jsonl", "--paths", "a.txt", "--pattern", "*.csv"]
        assert_reported(capsys, make_main, argv, "The pattern '*.csv' matches no files.")
        assert not Path("inventory.jsonl").exists()


def test_pattern_only_directories(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        Path("sub").mkdir()
        write_text("a.txt", "aaa\n")
        argv = ["inventory.jsonl", "--paths", "a.txt", "--pattern", "s*"]
        assert_reported(capsys, make_main, argv, "matches no files")


def test_output_selected(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        write_text("inventory.jsonl", "")
        argv = ["inventory.jsonl", "--pattern", "*.jsonl"]
        assert_reported(capsys, make_main, argv, "cannot list itself")
        # An excluded output is not selected.
        args = ["--paths", "a.txt", "--pattern", "inv*.jsonl", "--exclude", "*.jsonl"]
        make_main(["inventory.jsonl", *args])
        assert [record.path for record in read_records("inventory.jsonl")] == ["a.txt"]


def write_json(path: str, data):
    """Write a JSON file, e.g. a step info file."""
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh)


def test_step_info_workdir(path_tmp):
    """Paths in a step info file are rebased to the current directory."""
    (path_tmp / "data").mkdir()
    (path_tmp / "sub").mkdir()
    write_json(path_tmp / "data/info.json", {"workdir": "../sub", "out": ["b.txt"]})
    write_text(path_tmp / "sub/b.txt", "bbb\n")
    with contextlib.chdir(path_tmp):
        make_main(["inventory.jsonl", "--info-out", "data/info.json"])
        assert [record.path for record in read_records("inventory.jsonl")] == ["sub/b.txt"]


STEP_INFO_LIST = [
    {
        "command": "./generate.py run a",
        "inp": ["generate.py", "src.txt"],
        "out": ["a.txt"],
        "vol": ["a.log"],
    },
    {"command": "./generate.py run b", "inp": ["a.txt", "generate.py"], "out": ["b.txt"]},
]


@pytest.mark.parametrize(
    ("option", "expected"),
    [
        ("--info-inp", ["a.txt", "generate.py", "src.txt"]),
        ("--info-out", ["a.txt", "b.txt"]),
    ],
)
def test_step_info_list(path_tmp, option: str, expected: list[str]):
    """Only the paths of the chosen field are included, never the volatile ones."""
    with contextlib.chdir(path_tmp):
        write_json("info.json", STEP_INFO_LIST)
        for name in ["a.txt", "a.log", "b.txt", "generate.py", "src.txt"]:
            write_text(name, name)
        make_main(["inventory.jsonl", option, "info.json"])
        assert [record.path for record in read_records("inventory.jsonl")] == expected


@pytest.mark.parametrize("option", ["--info-inp", "--info-out"])
def test_step_info_several_files(path_tmp, option: str):
    """One option takes several step info files, and it can be repeated."""
    field = option.rsplit("-", 1)[1]
    with contextlib.chdir(path_tmp):
        for name in ["a", "b", "c"]:
            write_text(f"{name}.txt", name)
            write_json(f"{name}.json", {field: [f"{name}.txt"]})
        make_main(["inventory.jsonl", option, "a.json", "b.json", option, "c.json"])
        paths = [record.path for record in read_records("inventory.jsonl")]
        assert paths == ["a.txt", "b.txt", "c.txt"]


@pytest.mark.parametrize("option", ["--info-inp", "--info-out"])
def test_step_info_missing(path_tmp, capsys, option: str):
    """A missing step info file is reported with the name of its option."""
    with contextlib.chdir(path_tmp):
        argv = ["inventory.jsonl", option, "missing.json"]
        message = f"`{option}` must be an existing file, got missing.json."
        assert_reported(capsys, make_main, argv, message)


def test_paths_missing(path_tmp, capsys):
    """A missing file of --paths is reported with the name of the option."""
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "a")
        argv = ["inventory.jsonl", "--paths", "a.txt", "missing.txt"]
        message = "`--paths` must be an existing file, got missing.txt."
        assert_reported(capsys, make_main, argv, message)
        assert not Path("inventory.jsonl").exists()


@pytest.mark.parametrize("main", [check_main, zip_main])
@pytest.mark.parametrize(
    ("inventory", "message"),
    [
        ("missing.jsonl", "`inventory` must be an existing file, got missing.jsonl."),
        ("sub.jsonl", "`inventory` must be a file, got the directory sub.jsonl."),
    ],
)
def test_inventory_missing(path_tmp, capsys, main, inventory: str, message: str):
    """A missing inventory is reported with the name of its argument."""
    with contextlib.chdir(path_tmp):
        Path("sub.jsonl").mkdir()
        assert_reported(capsys, main, [inventory], message)


@pytest.mark.requires_symlinks
def test_paths_dangling_link(path_tmp, capsys):
    """A dangling symbolic link in --paths is reported as a missing file."""
    with contextlib.chdir(path_tmp):
        Path("link.txt").symlink_to("missing.txt")
        argv = ["inventory.jsonl", "--paths", "link.txt"]
        message = "`--paths` must be an existing file, got link.txt."
        assert_reported(capsys, make_main, argv, message)


def test_step_info_order_exclude(path_tmp):
    """Paths from step infos are sorted with the matches of patterns, and excludes remove them."""
    with contextlib.chdir(path_tmp):
        write_json("info.json", STEP_INFO_LIST)
        for name in ["a.txt", "b.txt", "c.txt", "generate.py", "src.txt", "z.txt"]:
            write_text(name, name)
        args = ["--paths", "z.txt", "--pattern", "c.*", "--info-inp", "info.json"]
        args += ["--info-out", "info.json", "--exclude", "*.py"]
        make_main(["inventory.jsonl", *args])
        paths = [record.path for record in read_records("inventory.jsonl")]
        assert paths == ["z.txt", "a.txt", "b.txt", "c.txt", "src.txt"]


@pytest.mark.parametrize("algorithm", HASH_ALGOS)
def test_hash_algos(path_tmp, algorithm):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        make_main(["inventory.jsonl", "--paths", "a.txt", "--hash-algo", algorithm])
        with open_inventory("inventory.jsonl") as reader:
            assert reader.header == InventoryHeader(algorithm)
            assert list(reader) == [
                FileRecord("a.txt", hashlib.new(algorithm, b"aaa\n").hexdigest(), 4)
            ]
        with open("inventory.jsonl", encoding="utf-8") as fh:
            header = json.loads(fh.readline())
        assert header["fields"] == sorted([algorithm, "path", "size"])
        check_main(["inventory.jsonl"])


NO_HASH_INVENTORY = """\
{"fields":["path","size"],"format":"stepup-inventory","version":1}
{"path":"a.txt","size":4}
"""


def test_hash_none(path_tmp, capsys):
    """Without digests, only changes of the size are detected."""
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        make_main(["inventory.jsonl", "--paths", "a.txt", "--hash-algo", "none"])
        assert_inventory("inventory.jsonl", NO_HASH_INVENTORY)
        with open_inventory("inventory.jsonl") as reader:
            assert reader.header == InventoryHeader(None)
            assert list(reader) == [FileRecord("a.txt", None, 4)]
        check_main(["inventory.jsonl"])
        write_text("a.txt", "bbb\n")
        check_main(["inventory.jsonl"])
        write_text("a.txt", "bbbb\n")
        message = "File size should be 4 but got 5"
        assert_reported(capsys, check_main, ["inventory.jsonl"], message)


def test_hash_none_mode(path_tmp):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        make_main(["inventory.jsonl", "--paths", "a.txt", "--hash-algo", "none", "--mode"])
        with open_inventory("inventory.jsonl") as reader:
            assert reader.header == InventoryHeader(None, mode=True)
            (record,) = reader
        assert record.digest is None
        assert record.mode is not None
        check_main(["inventory.jsonl"])


def test_hash_none_zip(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        make_main(["inventory.jsonl", "--paths", "a.txt", "--hash-algo", "none"])
        zip_main(["inventory.jsonl"])
        with zipfile.ZipFile("inventory.zip") as fz:
            assert fz.namelist() == ["a.txt"]
            assert fz.read("a.txt") == b"aaa\n"
        write_text("a.txt", "aaaa\n")
        argv = ["inventory.jsonl", "other.zip"]
        assert_reported(capsys, zip_main, argv, "File size should be 4 but got 5")
        assert not Path("other.zip").exists()


def test_check_record_without_digest():
    """A reference without a digest ignores that of the new record."""
    check_record(FileRecord("a.txt", "0" * 32, 4), FileRecord("a.txt", None, 4))
    with pytest.raises(InventoryError, match="File size"):
        check_record(FileRecord("a.txt", None, 5), FileRecord("a.txt", None, 4))


def test_hash_unknown(path_tmp):
    args = ["--paths", path_tmp / "a.txt", "--hash-algo", "shake_128"]
    with pytest.raises(SystemExit):
        make_main([path_tmp / "inventory.jsonl", *args])


MODE_INVENTORY = f"""\
{{"fields":["md5","mode","path","size"],"format":"stepup-inventory","version":1}}
{{"md5":"{MD5_AAA}","mode":"rw-r--r--","path":"a.txt","size":4}}
"""


def test_mode(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        os.chmod("a.txt", 0o644)
        make_main(["inventory.jsonl", "--paths", "a.txt", "--mode"])
        assert_inventory("inventory.jsonl", MODE_INVENTORY)
        check_main(["inventory.jsonl"])
        make_main(["inventory2.jsonl", "--paths", "a.txt"])
        os.chmod("a.txt", 0o600)
        # Without --mode, the permission bits are not checked.
        check_main(["inventory2.jsonl"])
        if file_modes_available():
            message = "File mode should be rw-r--r-- but got rw-------"
            assert_reported(capsys, check_main, ["inventory.jsonl"], message)


def test_mode_skipped_without_file_modes(path_tmp, monkeypatch, capsys):
    """Without permission bits, a warning is printed and the modes are not checked."""
    monkeypatch.setattr("stepup.data.inventory.file_modes_available", lambda: False)
    monkeypatch.setattr("stepup.data.make_inventory.file_modes_available", lambda: False)
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        make_main(["inventory.jsonl", "--paths", "a.txt", "--mode"])
        assert "WARNING" in capsys.readouterr().err
        os.chmod("a.txt", 0o400)
        check_main(["inventory.jsonl"])


def test_deterministic(path_tmp):
    with contextlib.chdir(path_tmp):
        write_text("a.txt", "aaa\n")
        write_text("b.txt", "bbb\n")
        make_main(["inventory1.jsonl", "--paths", "a.txt", "b.txt"])
        os.utime("a.txt", (0, 0))
        make_main(["inventory2.jsonl", "--paths", "a.txt", "b.txt"])
        assert Path("inventory1.jsonl").read_bytes() == Path("inventory2.jsonl").read_bytes()


def test_non_ascii_path(path_tmp):
    with contextlib.chdir(path_tmp):
        write_text("Ångström λ.txt", "aaa\n")
        make_main(["inventory.jsonl", "--paths", "Ångström λ.txt"])
        assert '"path":"Ångström λ.txt"' in Path("inventory.jsonl").read_text(encoding="utf-8")
        assert read_records("inventory.jsonl") == [FileRecord("Ångström λ.txt", MD5_AAA, 4)]
        check_main(["inventory.jsonl"])
        zip_main(["inventory.jsonl", "archive.zip"])
        with zipfile.ZipFile("archive.zip") as fz:
            assert fz.read("Ångström λ.txt") == b"aaa\n"


def test_format_record_mode_mismatch():
    with pytest.raises(ValueError, match="permission bits"):
        format_record(FileRecord("a.txt", "0" * 32, 4), InventoryHeader("md5", mode=True))
    with pytest.raises(ValueError, match="permission bits"):
        format_record(FileRecord("a.txt", "0" * 32, 4, "rw-r--r--"), InventoryHeader("md5"))


def test_format_record_digest_mismatch():
    with pytest.raises(ValueError, match="digest"):
        format_record(FileRecord("a.txt", None, 4), InventoryHeader("md5"))
    with pytest.raises(ValueError, match="digest"):
        format_record(FileRecord("a.txt", "0" * 32, 4), InventoryHeader(None))


def test_format_header():
    assert format_header(InventoryHeader("sha256", mode=True)) == (
        '{"fields":["mode","path","sha256","size"],"format":"stepup-inventory","version":1}'
    )
    assert format_header(InventoryHeader(None, mode=True)) == (
        '{"fields":["mode","path","size"],"format":"stepup-inventory","version":1}'
    )


SYMLINK_INVENTORY = f"""\
{MD5_HEADER}\
{{"md5":"{hashlib.md5(b"Hello").hexdigest()}","path":"dest.txt","size":5}}
{{"link":"dest.txt","path":"link.txt"}}
"""


@pytest.mark.requires_symlinks
def test_symbolic_link(path_tmp, capsys):
    with contextlib.chdir(path_tmp):
        write_text("dest.txt", "Hello")
        Path("link.txt").symlink_to("dest.txt")
        make_main(["inventory.jsonl", "--paths", "dest.txt", "link.txt"])
        assert_inventory("inventory.jsonl", SYMLINK_INVENTORY)
        check_main(["inventory.jsonl"])
        Path("link.txt").remove()
        Path("link.txt").symlink_to("other.txt")
        message = "Link target should be dest.txt but got other.txt"
        assert_reported(capsys, check_main, ["inventory.jsonl"], message)
        Path("link.txt").remove()
        write_text("link.txt", "dest.txt")
        assert_reported(capsys, check_main, ["inventory.jsonl"], "Expected a symbolic link")


def test_directory(path_tmp, capsys):
    argv = [path_tmp / "inventory.jsonl", "--paths", path_tmp]
    message = f"`--paths` must be a file, got the directory {path_tmp}."
    assert_reported(capsys, make_main, argv, message)
    assert not (path_tmp / "inventory.jsonl").exists()
    with pytest.raises(PathError, match="Directories are not allowed in the inventory"):
        write_inventory(path_tmp / "inventory.jsonl", [path_tmp])


@pytest.mark.requires_symlinks
def test_symbolic_link_directory(path_tmp, capsys, monkeypatch):
    path_sub = path_tmp / "sub"
    path_sub.mkdir()
    with contextlib.chdir(path_tmp):
        Path("link").symlink_to("sub", target_is_directory=True)
        argv = ["inventory.jsonl", "--paths", "link"]
        assert_reported(
            capsys, make_main, argv, "`--paths` must be a file, got the directory link."
        )
        with pytest.raises(PathError, match="Directories are not allowed in the inventory: link"):
            write_inventory("inventory.jsonl", ["link"])
        # Without amending, a link to a directory is recorded as a link.
        write_inventory("inventory.jsonl", ["link"], do_amend=False)
        assert read_records("inventory.jsonl") == [LinkRecord("link", "sub")]
        check_main(["inventory.jsonl"])
        # The link is not amended as an input, because StepUp rejects directories as inputs.
        calls = []
        monkeypatch.setattr("stepup.data.check_inventory.amend", lambda inp=(): calls.append(inp))
        write_text("a.txt", "aaa\n")
        write_inventory("inventory.jsonl", ["a.txt", "link"], do_amend=False)
        check_inventory("inventory.jsonl")
        assert calls == [["a.txt"]]
        # The target of the link is still checked.
        Path("link").unlink()
        Path("link").symlink_to("other", target_is_directory=True)
        with pytest.raises(InventoryError, match="Link target should be sub but got other: link"):
            check_inventory("inventory.jsonl")


def extract_zip(path_zip: str):
    """Extract a ZIP file in the current directory, with its file modes and symbolic links.

    `ZipFile.extract` writes a symbolic link as a file that contains the target,
    see [cpython#82102](https://github.com/python/cpython/issues/82102).
    The target of a link is stored with `/` separators,
    and Windows does not resolve a link whose target is written in that way,
    as observed on Windows 11.
    """
    with zipfile.ZipFile(path_zip) as fz:
        for info in fz.infolist():
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                os.symlink(os.path.normpath(fz.read(info).decode("utf-8")), info.filename)
            else:
                fz.extract(info)
                os.chmod(info.filename, stat.S_IMODE(mode))


@pytest.mark.requires_symlinks
def test_zip_inventory(path_tmp):
    with contextlib.chdir(path_tmp):
        Path("sub").mkdir()
        write_text("sub/dest.txt", "Hello")
        Path("link.txt").symlink_to(os.path.normpath("sub/dest.txt"))
        make_main(["inventory.jsonl", "--paths", "sub/dest.txt", "link.txt", "--mode"])
        # The target of a link is recorded and archived with `/`, also on Windows.
        assert compute_record("link.txt", ".") == LinkRecord("link.txt", "sub/dest.txt")
        check_main(["inventory.jsonl"])
        zip_main(["inventory.jsonl", "archive.zip"])
        with zipfile.ZipFile("archive.zip") as fz:
            assert fz.namelist() == ["sub/dest.txt", "link.txt"]
            assert fz.read("link.txt") == b"sub/dest.txt"
            assert fz.getinfo("link.txt").external_attr >> 16 == LINK_MODE
        Path("sub/dest.txt").remove()
        Path("sub/").rmdir()
        Path("link.txt").remove()
        extract_zip("archive.zip")
        check_main(["inventory.jsonl"])


def test_zip_outside(path_tmp, capsys):
    """A file outside the directory of the inventory cannot be zipped under its record path."""
    with contextlib.chdir(path_tmp):
        Path("sub").mkdir()
        write_text("a.txt", "aaa\n")
        make_main(["sub/inventory.jsonl", "--paths", "a.txt"])
        assert read_records("sub/inventory.jsonl") == [FileRecord("../a.txt", MD5_AAA, 4)]
        check_main(["sub/inventory.jsonl"])
        message = "outside the directory of the inventory"
        assert_reported(capsys, zip_main, ["sub/inventory.jsonl"], message)
        assert not Path("sub/inventory.zip").exists()


#
# Validation of the format
#


def write_inventory_text(path_tmp: Path, text: str) -> Path:
    """Write the given text as an inventory and return its path."""
    path = path_tmp / "inventory.jsonl"
    write_text(path, text)
    return path


def test_read_missing(path_tmp):
    path = path_tmp / "inventory.jsonl"
    with pytest.raises(InventoryError) as exc_info:
        read_records(path)
    assert f"The inventory {path} does not exist" in str(exc_info.value)
    assert "sd-make-inventory" in str(exc_info.value)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "\n",
        "not json\n",
        "[]\n",
        '"stepup-inventory"\n',
        '{"format":"other","version":1,"fields":["md5","path","size"]}\n',
        '{"files":[],"format":"stepup-reprep-manifest","version":"1"}\n',
        MD5_HEADER.strip(),
    ],
)
def test_read_not_an_inventory(path_tmp, text):
    path = write_inventory_text(path_tmp, text)
    with pytest.raises(InventoryError) as exc_info:
        read_records(path)
    assert f"The file {path} is not an inventory written by" in str(exc_info.value)


def test_read_binary(path_tmp):
    """A binary file, here with the signature of a PNG file, is not an inventory."""
    path = path_tmp / "inventory.jsonl"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4)
    with pytest.raises(InventoryError, match="line 1 is not valid UTF-8"):
        read_records(path)


def test_read_invalid_utf8_later_line(path_tmp):
    """Invalid UTF-8 is reported on its own line, also when the file is small."""
    path = path_tmp / "inventory.jsonl"
    lines = [
        MD5_HEADER.encode(),
        f'{{"md5":"{MD5_AAA}","path":"a.txt","size":4}}\n'.encode(),
        f'{{"md5":"{MD5_AAA}","path":"b.txt","size":4}}\n'.encode(),
        f'{{"md5":"{MD5_AAA}","path":"c\xff.txt","size":4}}\n'.encode("latin-1"),
    ]
    path.write_bytes(b"".join(lines))
    with pytest.raises(InventoryError, match="line 4 is not valid UTF-8"):
        read_records(path)


def test_read_long_line(path_tmp):
    """A large file without line breaks is refused without loading it."""
    path = write_inventory_text(path_tmp, "x" * (10 * MAX_LINE_LENGTH))
    with pytest.raises(InventoryError, match=f"line 1 is longer than {MAX_LINE_LENGTH} bytes"):
        read_records(path)
    long_path = "a" * MAX_LINE_LENGTH
    path = write_inventory_text(
        path_tmp, MD5_HEADER + f'{{"md5":"{MD5_AAA}","path":"{long_path}","size":4}}\n'
    )
    with pytest.raises(InventoryError, match="line 2 is longer than"):
        read_records(path)


@pytest.mark.parametrize("version", [2, 0, "1", 1.0, True, None])
def test_read_other_version(path_tmp, version):
    header = {"fields": ["md5", "path", "size"], "format": "stepup-inventory"}
    if version is not None:
        header["version"] = version
    path = write_inventory_text(path_tmp, json.dumps(header) + "\n")
    with pytest.raises(InventoryError) as exc_info:
        read_records(path)
    assert f"has version {version!r}" in str(exc_info.value)
    assert "reads version 1" in str(exc_info.value)


def test_read_header_extra_key(path_tmp):
    path = write_inventory_text(path_tmp, MD5_HEADER.replace('"version"', '"x":0,"version"'))
    with pytest.raises(InventoryError, match="the keys on line 1 are not fields, format, version"):
        read_records(path)


@pytest.mark.parametrize(
    ("fields", "match"),
    [
        ("{}", "not a list of strings"),
        ('["md5","path",3]', "not a list of strings"),
        ('["md5","path","sha256","size"]', "at most one hash algorithm"),
        ('["path","shake_128","size"]', "at most one hash algorithm"),
        ('["md5","path","size","x"]', "at most one hash algorithm"),
        ('["md5","size"]', "sorted list md5, path, size"),
        ('["path","md5","size"]', "sorted list md5, path, size"),
        ('["md5","md5","path","size"]', "at most one hash algorithm"),
        ('["md5","path","path","size"]', "sorted list md5, path, size"),
        ('["size"]', "sorted list path, size"),
        ('["size","path"]', "sorted list path, size"),
    ],
)
def test_read_header_fields(path_tmp, fields, match):
    header = MD5_HEADER.replace('["md5","path","size"]', fields)
    path = write_inventory_text(path_tmp, header)
    with pytest.raises(InventoryError, match=match):
        read_records(path)


@pytest.mark.parametrize(
    "record",
    [
        "[]",
        "7",
        f'{{"path":"a.txt","size":4,"sha256":"{MD5_AAA}"}}',
        f'{{"md5":"{MD5_AAA}","path":"a.txt"}}',
        f'{{"md5":"{MD5_AAA}","mode":"rw-r--r--","path":"a.txt","size":4}}',
    ],
)
def test_read_record_keys(path_tmp, record):
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n")
    with pytest.raises(
        InventoryError, match="line 2 is not a JSON object with the keys md5, path, size"
    ):
        read_records(path)


@pytest.mark.parametrize(
    "record",
    ['{"link":"a.txt","path":"b.txt","size":4}', '{"link":"a.txt"}'],
)
def test_read_link_keys(path_tmp, record):
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n")
    with pytest.raises(
        InventoryError, match="line 2 is a link without exactly the keys link, path"
    ):
        read_records(path)


@pytest.mark.parametrize("target", ["", 7, None])
def test_read_link_target(path_tmp, target):
    record = json.dumps({"link": target, "path": "a.txt"})
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n")
    with pytest.raises(InventoryError, match="link target on line 2 is not a non-empty string"):
        read_records(path)


@pytest.mark.parametrize(
    ("value", "match"),
    [
        ("", "is not a non-empty string"),
        (7, "is not a non-empty string"),
        (None, "is not a non-empty string"),
        (["a.txt"], "is not a non-empty string"),
        ("/a.txt", "is absolute"),
        ("C:/a.txt", "is absolute"),
        ("//server/share/a.txt", "is absolute"),
        ("sub\\a.txt", "contains a backslash"),
        ("./a.txt", "is not the normalized path of a file"),
        ("sub/../a.txt", "is not the normalized path of a file"),
        ("sub//a.txt", "is not the normalized path of a file"),
        ("sub/", "is not the normalized path of a file"),
        (".", "is not the normalized path of a file"),
        ("..", "is not the normalized path of a file"),
        ("../..", "is not the normalized path of a file"),
    ],
)
def test_read_record_path(path_tmp, value, match):
    record = json.dumps({"md5": MD5_AAA, "path": value, "size": 4})
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n")
    with pytest.raises(InventoryError, match=f"the path on line 2 {match}"):
        read_records(path)


def test_read_record_path_outside(path_tmp):
    """A path starting with `../` is valid in an inventory."""
    record = json.dumps({"md5": MD5_AAA, "path": "../../a.txt", "size": 4})
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n")
    assert read_records(path) == [FileRecord("../../a.txt", MD5_AAA, 4)]


@pytest.mark.parametrize("value", [MD5_AAA.upper(), MD5_AAA[:-1], MD5_AAA + "0", 7, None])
def test_read_record_digest(path_tmp, value):
    """A digest in uppercase would never match the one of Zenodo, so it is refused."""
    record = json.dumps({"md5": value, "path": "a.txt", "size": 4})
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n")
    with pytest.raises(InventoryError, match="does not have 32 lowercase hexadecimal digits"):
        read_records(path)


@pytest.mark.parametrize("value", [-1, 4.0, "4", True, None])
def test_read_record_size(path_tmp, value):
    record = json.dumps({"md5": MD5_AAA, "path": "a.txt", "size": value})
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n")
    with pytest.raises(InventoryError, match="the size on line 2 is not a non-negative int"):
        read_records(path)


@pytest.mark.parametrize("value", ["-rw-r--r--", "rw-r--r-", "abcdefghi", 420, None])
def test_read_record_mode(path_tmp, value):
    header = MD5_HEADER.replace('"md5",', '"md5","mode",')
    record = json.dumps({"md5": MD5_AAA, "mode": value, "path": "a.txt", "size": 4})
    path = write_inventory_text(path_tmp, header + record + "\n")
    with pytest.raises(InventoryError, match="the mode on line 2 does not have the form rw-r--r--"):
        read_records(path)


def test_read_record_line_number(path_tmp):
    good = json.dumps({"md5": MD5_AAA, "path": "a.txt", "size": 4})
    bad = json.dumps({"md5": "x", "path": "b.txt", "size": 4})
    path = write_inventory_text(path_tmp, MD5_HEADER + good + "\n" + bad + "\n")
    with open_inventory(path) as reader:
        records = iter(reader)
        assert next(records) == FileRecord("a.txt", MD5_AAA, 4)
        with pytest.raises(InventoryError, match="digest on line 3 does not have"):
            next(records)


def test_read_duplicate_path(path_tmp):
    record = json.dumps({"md5": MD5_AAA, "path": "a.txt", "size": 4})
    path = write_inventory_text(path_tmp, MD5_HEADER + record + "\n" + record + "\n")
    with pytest.raises(InventoryError, match=r"line 3 repeats the path 'a\.txt'"):
        read_records(path)


def test_read_missing_newline(path_tmp):
    record = json.dumps({"md5": MD5_AAA, "path": "a.txt", "size": 4})
    path = write_inventory_text(path_tmp, MD5_HEADER + record)
    with pytest.raises(InventoryError, match="line 2 does not end with a newline"):
        read_records(path)


def test_read_blank_line(path_tmp):
    path = write_inventory_text(path_tmp, MD5_HEADER + "\n")
    with pytest.raises(InventoryError, match="line 2 is not valid JSON"):
        read_records(path)


def test_mask_inventory_modes():
    assert mask_inventory_modes(MODE_INVENTORY) == MODE_INVENTORY.replace(
        '"rw-r--r--"', '"*********"'
    )
