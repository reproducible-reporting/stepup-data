# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Unit tests for stepup.data.api."""

import subprocess
import sys
from typing import Any

import pytest

from stepup.core.exceptions import PathError, StepUpError
from stepup.core.path import Path
from stepup.core.pytest import RunCall, parse_command, record_run
from stepup.data.api import check_inventory, make_inventory, sync_zenodo, zip_inventory


@pytest.fixture
def run_calls(monkeypatch) -> list[RunCall]:
    return record_run(monkeypatch, "stepup.data.api")


@pytest.fixture
def amend_calls(monkeypatch) -> list[dict[str, Any]]:
    """Record the calls of `amend()`, through which `subs_env_vars()` declares variables."""
    calls = []
    monkeypatch.setattr("stepup.core.api.amend", lambda **kwargs: calls.append(kwargs))
    return calls


def test_make_inventory(run_calls: list[RunCall]):
    """The paths keep their order, and the defaults add no options."""
    make_inventory("inventory.jsonl", paths=["b.txt", "a.txt"])
    assert run_calls == [
        RunCall(
            "sd-make-inventory inventory.jsonl --paths b.txt a.txt",
            {
                "inp": ["b.txt", "a.txt"],
                "out": "inventory.jsonl",
                "optional": False,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    args = parse_command(run_calls[0])
    assert args.dest == "inventory.jsonl"
    assert args.paths == ["b.txt", "a.txt"]
    assert args.patterns == []
    assert args.info_inp == []
    assert args.info_out == []
    assert args.exclude == []
    assert args.hash_algo == "md5"
    assert not args.mode


def test_make_inventory_patterns_exclude(run_calls: list[RunCall]):
    """The paths are declared as inputs, unlike patterns and excludes."""
    make_inventory(
        "inventory.jsonl",
        paths=["a.txt", "out/b.txt"],
        patterns=["data/**", "doc/*.md"],
        exclude=["**/*.log", "data/c.txt"],
    )
    assert run_calls == [
        RunCall(
            "sd-make-inventory inventory.jsonl --paths a.txt out/b.txt "
            "--pattern='data/**' --pattern='doc/*.md' "
            "--exclude='**/*.log' --exclude=data/c.txt",
            {
                "inp": ["a.txt", "out/b.txt"],
                "out": "inventory.jsonl",
                "optional": False,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    args = parse_command(run_calls[0])
    assert args.paths == ["a.txt", "out/b.txt"]
    assert args.patterns == ["data/**", "doc/*.md"]
    assert args.exclude == ["**/*.log", "data/c.txt"]


def test_make_inventory_strings(run_calls: list[RunCall]):
    """A single string is accepted for all arguments that select files."""
    make_inventory("inventory.jsonl", patterns="data/*.txt", exclude="data/x.txt")
    make_inventory("inventory.jsonl", paths_info_out="info.json")
    make_inventory("inventory.jsonl", paths="a.txt")
    assert [call.command for call in run_calls] == [
        "sd-make-inventory inventory.jsonl --pattern='data/*.txt' --exclude=data/x.txt",
        "sd-make-inventory inventory.jsonl --info-out info.json",
        "sd-make-inventory inventory.jsonl --paths a.txt",
    ]
    assert run_calls[0].kwargs["inp"] == []
    assert run_calls[1].kwargs["inp"] == ["info.json"]
    assert run_calls[2].kwargs["inp"] == ["a.txt"]
    args = [parse_command(call) for call in run_calls]
    assert args[0].patterns == ["data/*.txt"]
    assert args[0].exclude == ["data/x.txt"]
    assert args[1].info_out == ["info.json"]
    assert args[2].paths == ["a.txt"]


def test_make_inventory_step_info(run_calls: list[RunCall]):
    """Step info files are declared as inputs, and their options come before the excludes."""
    make_inventory(
        "inventory.jsonl",
        paths="a.txt",
        patterns="data/*.txt",
        paths_info_inp=["one.json", "two.json"],
        paths_info_out=["three.json", "one.json"],
        exclude="**/*.py",
    )
    assert run_calls == [
        RunCall(
            "sd-make-inventory inventory.jsonl --paths a.txt --pattern='data/*.txt' "
            "--info-inp one.json two.json "
            "--info-out three.json one.json --exclude='**/*.py'",
            {
                "inp": ["a.txt", "one.json", "two.json", "three.json", "one.json"],
                "out": "inventory.jsonl",
                "optional": False,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    args = parse_command(run_calls[0])
    assert [*args.paths, *args.info_inp, *args.info_out] == run_calls[0].kwargs["inp"]
    assert args.patterns == ["data/*.txt"]
    assert args.exclude == ["**/*.py"]


def test_make_inventory_options(run_calls: list[RunCall]):
    make_inventory("inventory.jsonl", paths="a.txt", hash_algo="sha256", mode=True)
    assert [call.command for call in run_calls] == [
        "sd-make-inventory inventory.jsonl --paths a.txt --hash-algo=sha256 --mode",
    ]
    args = parse_command(run_calls[0])
    assert args.hash_algo == "sha256"
    assert args.mode


def test_make_inventory_no_hash(run_calls: list[RunCall]):
    make_inventory("inventory.jsonl", paths="a.txt", hash_algo="none")
    assert [call.command for call in run_calls] == [
        "sd-make-inventory inventory.jsonl --paths a.txt --hash-algo=none",
    ]
    assert parse_command(run_calls[0]).hash_algo == "none"


@pytest.mark.parametrize("hash_algo", ["MD5", "shake_128", "None", None])
def test_make_inventory_unknown_hash(run_calls: list[RunCall], hash_algo: str | None):
    with pytest.raises(
        StepUpError, match=r"`hash_algo` must be 'none' for no digests or one of .*'md5'.*'sha256'"
    ):
        make_inventory("inventory.jsonl", paths="a.txt", hash_algo=hash_algo)
    assert run_calls == []


def test_make_inventory_no_paths(run_calls: list[RunCall]):
    with pytest.raises(TypeError):
        make_inventory()
    with pytest.raises(StepUpError, match="At least one of `paths`, `patterns`"):
        make_inventory("inventory.jsonl", exclude="*.txt")
    assert run_calls == []


def test_make_inventory_literal_pattern(run_calls: list[RunCall]):
    with pytest.raises(StepUpError, match=r"'data/a\.txt' has no wildcards.*`paths`"):
        make_inventory("inventory.jsonl", patterns=["data/*.csv", "data/a.txt"])
    assert run_calls == []


def test_make_inventory_suffix(run_calls: list[RunCall]):
    with pytest.raises(PathError, match=r"\.jsonl"):
        make_inventory("inventory.json", paths="a.txt")
    assert run_calls == []


@pytest.mark.parametrize("path", ["inventory.jsonl", "./Inventory.JSONL"])
def test_make_inventory_paths_dest(run_calls: list[RunCall], path: str):
    with pytest.raises(PathError, match=r"^`dest` must give an output path other than the input"):
        make_inventory("inventory.jsonl", paths=["a.txt", path])
    assert run_calls == []


@pytest.mark.parametrize("name", ["paths_info_inp", "paths_info_out"])
def test_make_inventory_info_suffix(run_calls: list[RunCall], name: str):
    with pytest.raises(PathError, match=rf"`{name}` must have the extension `\.json`"):
        make_inventory("inventory.jsonl", **{name: ["a.json", "b.txt"]})
    assert run_calls == []


def test_make_inventory_reprep_calls(run_calls: list[RunCall]):
    """Calls written for StepUp RepRep 4.2 fail instead of being misread."""
    with pytest.raises(TypeError):
        make_inventory("a.txt", "inventory.jsonl")
    with pytest.raises(PathError, match=r"\.jsonl"):
        make_inventory("a.txt")
    assert run_calls == []


def test_make_inventory_env_vars(run_calls: list[RunCall], amend_calls, monkeypatch):
    """The variables are substituted before the extension and the wildcards are checked."""
    monkeypatch.setenv("INV", "data/inv.jsonl")
    monkeypatch.setenv("DIR", "data")
    monkeypatch.setenv("PAT", "data/*.csv")
    make_inventory(
        "${INV}",
        paths="${DIR}/a.txt",
        patterns="${PAT}",
        paths_info_out="${DIR}/info.json",
        exclude="${DIR}/b.csv",
    )
    assert run_calls == [
        RunCall(
            "sd-make-inventory data/inv.jsonl --paths data/a.txt --pattern='data/*.csv' "
            "--info-out data/info.json --exclude=data/b.csv",
            {
                "inp": ["data/a.txt", "data/info.json"],
                "out": "data/inv.jsonl",
                "optional": False,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    assert amend_calls == [{"env": {"INV", "DIR", "PAT"}}]
    args = parse_command(run_calls[0])
    assert args.dest == "data/inv.jsonl"
    assert args.paths == ["data/a.txt"]
    assert args.patterns == ["data/*.csv"]
    assert args.info_out == ["data/info.json"]
    assert args.exclude == ["data/b.csv"]


@pytest.mark.parametrize(
    ("dest", "path_zip"),
    [(None, "sub/inventory.zip"), ("dist/", "dist/inventory.zip"), ("upload.zip", "upload.zip")],
)
def test_zip_inventory_dest(
    run_calls: list[RunCall],
    monkeypatch: pytest.MonkeyPatch,
    path_tmp: Path,
    dest: str | None,
    path_zip: str,
):
    monkeypatch.chdir(path_tmp)
    zip_inventory("sub/inventory.jsonl", dest)
    assert run_calls == [
        RunCall(
            f"sd-zip-inventory sub/inventory.jsonl {path_zip}",
            {
                "inp": ["sub/inventory.jsonl"],
                "out": path_zip,
                "optional": False,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    # `sd-zip-inventory` checks that the directory of the ZIP file exists.
    Path("sub").mkdir()
    Path("dist").mkdir()
    args = parse_command(run_calls[0])
    assert args.inventory == "sub/inventory.jsonl"
    assert args.path_out == path_zip


def test_zip_inventory_inp(run_calls: list[RunCall], amend_calls, monkeypatch):
    """Declared inputs are substituted and appended, but do not appear in the command."""
    monkeypatch.setenv("DATA", "data")
    zip_inventory("data/inv.jsonl", inp=["${DATA}/a.txt", "data/b.txt"])
    assert run_calls == [
        RunCall(
            "sd-zip-inventory data/inv.jsonl data/inv.zip",
            {
                "inp": ["data/inv.jsonl", "data/a.txt", "data/b.txt"],
                "out": "data/inv.zip",
                "optional": False,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    assert amend_calls == [{"env": {"DATA"}}]


def test_zip_inventory_dest_in_inp(run_calls: list[RunCall]):
    with pytest.raises(PathError, match=r"upload\.zip"):
        zip_inventory("inventory.jsonl", "upload.zip", inp="upload.zip")
    assert run_calls == []


def test_zip_inventory_suffix(run_calls: list[RunCall]):
    with pytest.raises(PathError, match=r"\.jsonl"):
        zip_inventory("inventory.json")
    with pytest.raises(PathError):
        zip_inventory("inventory.jsonl", "upload.tar")
    assert run_calls == []


@pytest.mark.parametrize(
    ("path_inventory", "dest", "path_zip", "env"),
    [
        ("${INV}", None, "data/inv.zip", {"INV"}),
        ("data/inv.jsonl", "${OUT}", "dist/inv.zip", {"OUT"}),
        ("${INV}", "${OUT}", "dist/inv.zip", {"INV", "OUT"}),
    ],
)
def test_zip_inventory_env_vars(
    run_calls: list[RunCall],
    amend_calls,
    monkeypatch,
    path_tmp: Path,
    path_inventory: str,
    dest: str | None,
    path_zip: str,
    env: set[str],
):
    """The variables are substituted before the extension is checked and the ZIP file is derived."""
    monkeypatch.setenv("INV", "data/inv.jsonl")
    monkeypatch.setenv("OUT", "dist/")
    monkeypatch.chdir(path_tmp)
    zip_inventory(path_inventory, dest)
    assert run_calls == [
        RunCall(
            f"sd-zip-inventory data/inv.jsonl {path_zip}",
            {
                "inp": ["data/inv.jsonl"],
                "out": path_zip,
                "optional": False,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    assert amend_calls == [{"env": env}]
    Path("data").mkdir()
    Path("dist").mkdir()
    args = parse_command(run_calls[0])
    assert args.inventory == "data/inv.jsonl"
    assert args.path_out == path_zip


def test_check_inventory(run_calls: list[RunCall]):
    result = check_inventory("sub/inventory.jsonl", resources={"disk": 1}, duration=5.0)
    assert run_calls == [
        RunCall(
            "sd-check-inventory sub/inventory.jsonl",
            {"inp": ["sub/inventory.jsonl"], "resources": {"disk": 1}, "duration": 5.0},
        ),
    ]
    assert result is run_calls[0]
    assert parse_command(run_calls[0]).inventory == "sub/inventory.jsonl"


def test_check_inventory_inp(run_calls: list[RunCall], amend_calls, monkeypatch):
    """Declared inputs are substituted and appended, but do not appear in the command."""
    monkeypatch.setenv("DATA", "unpacked")
    check_inventory("unpacked/inv.jsonl", inp="${DATA}/a.txt")
    assert run_calls == [
        RunCall(
            "sd-check-inventory unpacked/inv.jsonl",
            {
                "inp": ["unpacked/inv.jsonl", "unpacked/a.txt"],
                "resources": None,
                "duration": None,
            },
        ),
    ]
    assert amend_calls == [{"env": {"DATA"}}]
    assert parse_command(run_calls[0]).inventory == "unpacked/inv.jsonl"


def test_check_inventory_suffix(run_calls: list[RunCall]):
    with pytest.raises(PathError, match=r"`path_inventory` must have the extension `\.jsonl`"):
        check_inventory("inventory.json")
    assert run_calls == []


def test_check_inventory_env_vars(run_calls: list[RunCall], amend_calls, monkeypatch):
    """The variables are substituted before the extension is checked."""
    monkeypatch.setenv("INV", "data/inv.jsonl")
    check_inventory("${INV}")
    assert run_calls == [
        RunCall(
            "sd-check-inventory data/inv.jsonl",
            {"inp": ["data/inv.jsonl"], "resources": None, "duration": None},
        ),
    ]
    assert amend_calls == [{"env": {"INV"}}]
    assert parse_command(run_calls[0]).inventory == "data/inv.jsonl"


def test_sync_zenodo(run_calls: list[RunCall]):
    """The sync step runs at every start and trusts the inventory built in the workflow."""
    result = sync_zenodo(
        "sync_zenodo.yaml",
        "zenodo_description.md",
        "zenodo_inventory.jsonl",
        resources={"zenodo": 1},
        duration=60.0,
    )
    assert run_calls == [
        RunCall(
            "sd-sync-zenodo sync_zenodo.yaml zenodo_description.md zenodo_inventory.jsonl "
            "--no-check-md5",
            {
                "inp": ["sync_zenodo.yaml", "zenodo_description.md", "zenodo_inventory.jsonl"],
                "recheck": True,
                "resources": {"zenodo": 1},
                "duration": 60.0,
            },
        ),
    ]
    assert result is run_calls[0]
    args = parse_command(run_calls[0])
    assert [args.config, args.description, args.inventory] == run_calls[0].kwargs["inp"]
    assert not args.check_md5
    assert not args.verbose
    assert not args.dry_run


def test_sync_zenodo_minimal(run_calls: list[RunCall]):
    sync_zenodo("sub/other.toml", "sub/other.html", "sub/files.jsonl")
    assert run_calls == [
        RunCall(
            "sd-sync-zenodo sub/other.toml sub/other.html sub/files.jsonl --no-check-md5",
            {
                "inp": ["sub/other.toml", "sub/other.html", "sub/files.jsonl"],
                "recheck": True,
                "resources": None,
                "duration": None,
            },
        ),
    ]


def test_sync_zenodo_inp(run_calls: list[RunCall], amend_calls, monkeypatch):
    """Declared inputs are substituted and appended, but do not appear in the command."""
    monkeypatch.setenv("DATA", "upload")
    sync_zenodo(
        "sync_zenodo.yaml",
        "zenodo_description.md",
        "upload/inv.jsonl",
        inp=["${DATA}/a.txt", "upload/b.txt"],
    )
    assert run_calls == [
        RunCall(
            "sd-sync-zenodo sync_zenodo.yaml zenodo_description.md upload/inv.jsonl --no-check-md5",
            {
                "inp": [
                    "sync_zenodo.yaml",
                    "zenodo_description.md",
                    "upload/inv.jsonl",
                    "upload/a.txt",
                    "upload/b.txt",
                ],
                "recheck": True,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    assert amend_calls == [{"env": {"DATA"}}]
    args = parse_command(run_calls[0])
    assert [args.config, args.description, args.inventory] == run_calls[0].kwargs["inp"][:3]


def test_sync_zenodo_check_md5(run_calls: list[RunCall]):
    sync_zenodo(
        "sync_zenodo.yaml",
        "zenodo_description.md",
        "zenodo_inventory.jsonl",
        check_md5=True,
        verbose=True,
    )
    assert [call.command for call in run_calls] == [
        "sd-sync-zenodo sync_zenodo.yaml zenodo_description.md zenodo_inventory.jsonl --verbose",
    ]
    args = parse_command(run_calls[0])
    assert args.check_md5
    assert args.verbose


def test_sync_zenodo_inventory_required(run_calls: list[RunCall]):
    with pytest.raises(TypeError):
        sync_zenodo("sync_zenodo.yaml", "zenodo_description.md")
    assert run_calls == []


@pytest.mark.parametrize(
    ("paths", "message"),
    [
        (
            ("sync_zenodo.ini", "d.md", "i.jsonl"),
            r"`path_config` must have the extension .*`\.toml`.*sync_zenodo\.ini",
        ),
        (("sub/.zenodo.json", "d.md", "i.jsonl"), "GitHub release"),
        (
            ("sync_zenodo.yaml", "notes.txt", "i.jsonl"),
            r"`path_description` must have the extension `\.html` or `\.md`",
        ),
        (
            ("sync_zenodo.yaml", "d.md", "i.json"),
            r"`path_inventory` must have the extension `\.jsonl`",
        ),
    ],
)
def test_sync_zenodo_suffix(run_calls: list[RunCall], paths: tuple[str, str, str], message: str):
    with pytest.raises(PathError, match=message):
        sync_zenodo(*paths)
    assert run_calls == []


def test_sync_zenodo_suffix_case(run_calls: list[RunCall]):
    """The extensions of the configuration and the description are not case-sensitive."""
    sync_zenodo("SYNC_ZENODO.YML", "README.MD", "zenodo_inventory.jsonl")
    assert [call.command for call in run_calls] == [
        "sd-sync-zenodo SYNC_ZENODO.YML README.MD zenodo_inventory.jsonl --no-check-md5",
    ]
    args = parse_command(run_calls[0])
    assert [args.config, args.description] == ["SYNC_ZENODO.YML", "README.MD"]


def test_sync_zenodo_env_vars(run_calls: list[RunCall], amend_calls, monkeypatch):
    """The variables are substituted before the extensions are checked."""
    monkeypatch.setenv("CONFIG", "sub/sync_zenodo.yaml")
    monkeypatch.setenv("DESCRIPTION", "sub/zenodo_description.md")
    monkeypatch.setenv("INV", "sub/zenodo_inventory.jsonl")
    sync_zenodo("${CONFIG}", "${DESCRIPTION}", "${INV}")
    assert run_calls == [
        RunCall(
            "sd-sync-zenodo sub/sync_zenodo.yaml sub/zenodo_description.md "
            "sub/zenodo_inventory.jsonl --no-check-md5",
            {
                "inp": [
                    "sub/sync_zenodo.yaml",
                    "sub/zenodo_description.md",
                    "sub/zenodo_inventory.jsonl",
                ],
                "recheck": True,
                "resources": None,
                "duration": None,
            },
        ),
    ]
    assert amend_calls == [{"env": {"CONFIG", "DESCRIPTION", "INV"}}]
    args = parse_command(run_calls[0])
    assert [args.config, args.description, args.inventory] == run_calls[0].kwargs["inp"]


def test_import_without_zenodo_dependencies():
    """A plan that imports the API does not load the libraries needed to contact Zenodo."""
    modules = ["stepup.data.sync_zenodo", "idutils", "markdown_it", "requests", "rich", "yaml"]
    code = f"import sys, stepup.data.api; sys.exit(any(m in sys.modules for m in {modules!r}))"
    subprocess.run([sys.executable, "-c", code], check=True)
