# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Application programming interface for StepUp Data."""

from collections.abc import Collection

from stepup.core.api import run, shq, subs_env_vars
from stepup.core.exceptions import StepUpError
from stepup.core.nglob import has_any_wildcards
from stepup.core.path import StrPath, check_suffix, coerce_paths, make_path_out
from stepup.core.stepinfo import StepInfo

from .inventory import DEFAULT_HASH_ALGO, HASH_ALGOS
from .make_inventory import NO_HASH
from .zenodo_paths import check_sync_zenodo_paths

__all__ = ("make_inventory", "sync_zenodo", "zip_inventory")


def make_inventory(
    dest: StrPath,
    *,
    paths: StrPath | Collection[StrPath] = (),
    patterns: str | Collection[str] = (),
    paths_info_inp: StrPath | Collection[StrPath] = (),
    paths_info_out: StrPath | Collection[StrPath] = (),
    exclude: str | Collection[str] = (),
    hash_algo: str | None = DEFAULT_HASH_ALGO,
    mode: bool = False,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Create an inventory file, in JSON Lines format with suffix `.jsonl`.

    The format and the selection of the files are explained in the documentation of StepUp Data,
    under "Inventory Files".
    All paths and patterns are relative to the working directory of the step.

    Parameters
    ----------
    dest
        The inventory file to write, with suffix `.jsonl`.
    paths
        Files to include in the inventory, in the given order.
        They are never interpreted as patterns, and may be outputs of other steps.
    patterns
        Patterns of files to include, which must contain wildcards and match static files.
        The matches come after `paths`, sorted.
        A pattern that matches no files is an error.
    paths_info_inp, paths_info_out
        Step info files, whose `inp` or `out` paths, respectively, are included,
        e.g. written by `dump_step_info()` in StepUp Core.
        The step info files are inputs of the step, and may be built by other steps.
        The included files come after `paths`, sorted together with the matches of `patterns`.
    exclude
        Patterns or literal paths of files to leave out,
        matched against the names of the files selected by the other arguments.
    hash_algo
        The name of the `hashlib` algorithm for the digests of the files.
        The default, `md5`, is the one that Zenodo reports.
        Use `sha256` when deliberate tampering with the files must be detected.
        With `None`, no digests are recorded and the contents of the files are not read,
        which saves time for large datasets,
        but then changes that keep the size of a file are not detected,
        and the inventory cannot be used by `sync_zenodo()`.
    mode
        When `True`, the permission bits of the files are recorded and checked.
        Files have no permission bits on Windows,
        where the recorded modes depend on the read-only attribute and the file names.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `dest` does not have the suffix `.jsonl`.
    StepUpError
        When `hash_algo` is neither `None` nor the name of a supported hash algorithm,
        when a pattern has no wildcards,
        or when `paths`, `patterns`, `paths_info_inp` and `paths_info_out` are all empty.

    Notes
    -----
    Environment variables in the paths and patterns of all arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    patterns = [patterns] if isinstance(patterns, str) else list(patterns)
    exclude = [exclude] if isinstance(exclude, str) else list(exclude)
    with subs_env_vars() as subs_env:
        dest = subs_env(dest)
        paths_inp = [subs_env(path) for path in coerce_paths(paths)]
        patterns = [subs_env(pattern) for pattern in patterns]
        paths_info_inp = [subs_env(path) for path in coerce_paths(paths_info_inp)]
        paths_info_out = [subs_env(path) for path in coerce_paths(paths_info_out)]
        exclude = [subs_env(entry) for entry in exclude]
    check_suffix(dest, ".jsonl", "dest")
    if not (hash_algo is None or hash_algo in HASH_ALGOS):
        raise StepUpError(
            f"Unknown hash algorithm {hash_algo!r}. Use None or one of: {', '.join(HASH_ALGOS)}."
        )
    if not (paths_inp or patterns or paths_info_inp or paths_info_out):
        raise StepUpError("At least one path, pattern or step info file must be given.")
    for pattern in patterns:
        if not has_any_wildcards(pattern):
            raise StepUpError(
                f"The pattern {pattern} has no wildcards. List a literal path in `paths`."
            )
    parts = ["sd-make-inventory", shq(dest)]
    if len(paths_inp) > 0:
        parts.append(f"--paths {shq(paths_inp)}")
    parts.extend(f"--pattern={shq(pattern)}" for pattern in patterns)
    if len(paths_info_inp) > 0:
        parts.append(f"--info-inp {shq(paths_info_inp)}")
    if len(paths_info_out) > 0:
        parts.append(f"--info-out {shq(paths_info_out)}")
    parts.extend(f"--exclude={shq(entry)}" for entry in exclude)
    if hash_algo is None:
        parts.append(f"--hash-algo={NO_HASH}")
    elif hash_algo != DEFAULT_HASH_ALGO:
        parts.append(f"--hash-algo={shq(hash_algo)}")
    if mode:
        parts.append("--mode")
    return run(
        " ".join(parts),
        # The step info files are declared,
        # so that the step waits for them when another step builds them.
        inp=paths_inp + paths_info_inp + paths_info_out,
        out=[dest],
        optional=optional,
        resources=resources,
        duration=duration,
    )


def zip_inventory(
    path_inventory: StrPath,
    dest: StrPath | None = None,
    *,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Create a ZIP file with all files listed in an inventory, after checking them.

    Parameters
    ----------
    path_inventory
        An inventory file with suffix `.jsonl`,
        created with `make_inventory()` or with the command-line script `sd-make-inventory`.
        The files are stored in the ZIP file under the paths of their records,
        which must therefore be inside the directory of the inventory.
        They are also amended as inputs of the step,
        so the ZIP file is rebuilt when they change, even when the inventory does not.
        The inventory itself is not added to the ZIP file.
        Keep the inventory next to the ZIP file
        to check the unpacked files with `sd-check-inventory`.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the ZIP file is written next to the inventory, with suffix `.zip`.
        In a directory, the ZIP file has the name of the inventory, with suffix `.zip`.
        A file must have suffix `.zip`.
    optional
        When `True`, the step is only executed when needed by other steps.
    resources
        Named resources required to run this step, e.g. `{"gpu": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_inventory` does not have the suffix `.jsonl`,
        or when `dest` is a file without the suffix `.zip`.

    Notes
    -----
    Environment variables in `path_inventory` and `dest` are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        path_inventory = subs_env(path_inventory)
        dest = subs_env(dest)
    check_suffix(path_inventory, ".jsonl", "path_inventory")
    path_zip = make_path_out(path_inventory, dest, ".zip")
    return run(
        f"sd-zip-inventory {shq(path_inventory)} {shq(path_zip)}",
        inp=path_inventory,
        out=path_zip,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def sync_zenodo(
    path_config: StrPath,
    path_description: StrPath,
    path_inventory: StrPath,
    *,
    check_md5: bool = False,
    verbose: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Synchronize data with a draft dataset on Zenodo.

    The step runs at every start of StepUp, after every change of its inputs,
    and in watch mode after the `R` key or `stepup rebuild --recheck`,
    as a step with `recheck=True` in StepUp Core.
    It contacts Zenodo only when the `STEPUP_DATA_ZENODO_TOKEN` environment variable is set
    and StepUp does not run offline.

    Parameters
    ----------
    path_config
        The configuration file for the Zenodo upload, in YAML, JSON or TOML format,
        which is selected by the suffix `.yaml`, `.yml`, `.json` or `.toml`.
    path_description
        A Markdown (`.md`) or HTML (`.html`) file with the description of the dataset.
        Markdown is converted to HTML before it is sent to Zenodo.
    path_inventory
        The inventory of the files to upload, with suffix `.jsonl`,
        usually written by `make_inventory()` with the default hash algorithm, MD5.
        The paths in the inventory are relative to its parent directory.
        Zenodo does not support directory layouts or symbolic links,
        so all files must be regular files with different names.
        At most 100 files can be uploaded to a single record.
        The first file is selected for preview on Zenodo.
    check_md5
        When `True`, the MD5 checksums of the local files are computed again
        and compared to those in the inventory before anything is uploaded.
        This suits an inventory that is not built in the same workflow.
        An inventory built by `make_inventory()` is always up to date,
        so the check is then redundant.
    verbose
        When `True`, Zenodo API requests and responses are printed to the standard output.
    resources
        Named resources required to run this step, e.g. `{"zenodo": 1}`.
        See `stepup.core.api.step()` for details.
    duration
        An initial estimate of the step's wall time in seconds.
        See `stepup.core.api.step()` for details.

    Returns
    -------
    step_info
        Holds relevant information of the step, useful for defining follow-up steps.

    Raises
    ------
    PathError
        When `path_config` is named `.zenodo.json` or has an unsupported suffix,
        when `path_description` has a suffix other than `.md` or `.html`,
        or when `path_inventory` does not have the suffix `.jsonl`.
        The suffixes of `path_config` and `path_description` are not case-sensitive.

    Notes
    -----
    Environment variables in the three paths are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        path_config = subs_env(path_config)
        path_description = subs_env(path_description)
        path_inventory = subs_env(path_inventory)
    check_sync_zenodo_paths(path_config, path_description, path_inventory)
    parts = [
        "sd-sync-zenodo",
        shq(path_config),
        shq(path_description),
        shq(path_inventory),
    ]
    if not check_md5:
        parts.append("--no-check-md5")
    if verbose:
        parts.append("--verbose")
    return run(
        " ".join(parts),
        inp=[path_config, path_description, path_inventory],
        recheck=True,
        resources=resources,
        duration=duration,
    )
