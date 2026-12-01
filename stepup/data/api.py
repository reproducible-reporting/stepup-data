# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Application programming interface for StepUp Data.

## Detected Inputs

The steps of `zip_inventory()`, `check_inventory()` and `sync_zenodo()` read an inventory
and amend the files listed in it as inputs when they run.
Declaring such a file with `inp` is optional.
When another step builds the file, declaring it lets the step wait for that file,
instead of starting too early and being started again once the file is built.
"""

from collections.abc import Iterable

from stepup.core.api import run, shq, subs_env_vars
from stepup.core.exceptions import StepUpError
from stepup.core.nglob import has_any_wildcards
from stepup.core.path import (
    StrPath,
    check_dest_not_input,
    check_extension,
    coerce_paths,
    make_path_out,
)
from stepup.core.stepinfo import StepInfo
from stepup.core.utils import as_list

from .inventory import DEFAULT_HASH_ALGO, HASH_ALGOS
from .zenodo_paths import check_sync_zenodo_paths

__all__ = ("check_inventory", "make_inventory", "sync_zenodo", "zip_inventory")


def make_inventory(
    dest: StrPath,
    *,
    paths: StrPath | Iterable[StrPath] = (),
    patterns: str | Iterable[str] = (),
    paths_info_inp: StrPath | Iterable[StrPath] = (),
    paths_info_out: StrPath | Iterable[StrPath] = (),
    exclude: str | Iterable[str] = (),
    hash_algo: str = DEFAULT_HASH_ALGO,
    mode: bool = False,
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Create an inventory file in JSON Lines format.

    The format and the selection of the files are explained in the documentation of StepUp Data,
    under "Inventory Files".
    All paths and patterns are relative to the working directory of the step.

    Parameters
    ----------
    dest
        The inventory file to write, with the extension `.jsonl`.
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
        With `"none"`, no digests are recorded and the contents of the files are not read,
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
        When `dest` does not have the extension `.jsonl`,
        when `dest` is one of `paths`,
        or when a file in `paths_info_inp` or `paths_info_out` does not have the extension `.json`.
    StepUpError
        When `hash_algo` is neither `"none"` nor the name of a supported hash algorithm,
        when a pattern has no wildcards,
        or when `paths`, `patterns`, `paths_info_inp` and `paths_info_out` are all empty.

    Notes
    -----
    Environment variables in the paths and patterns of all arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_dest = subs_env(dest)
        su_paths = [subs_env(path) for path in coerce_paths(paths)]
        su_patterns = [subs_env(pattern) for pattern in as_list(patterns)]
        su_paths_info_inp = [subs_env(path) for path in coerce_paths(paths_info_inp)]
        su_paths_info_out = [subs_env(path) for path in coerce_paths(paths_info_out)]
        su_exclude = [subs_env(entry) for entry in as_list(exclude)]
    check_extension(su_dest, ".jsonl", "dest")
    check_dest_not_input(su_paths, su_dest)
    for path_info in su_paths_info_inp:
        check_extension(path_info, ".json", "paths_info_inp")
    for path_info in su_paths_info_out:
        check_extension(path_info, ".json", "paths_info_out")
    if not (hash_algo == "none" or hash_algo in HASH_ALGOS):
        raise StepUpError(
            "`hash_algo` must be 'none' for no digests "
            f"or one of {', '.join(map(repr, HASH_ALGOS))}, got {hash_algo!r}."
        )
    if not (su_paths or su_patterns or su_paths_info_inp or su_paths_info_out):
        raise StepUpError(
            "At least one of `paths`, `patterns`, `paths_info_inp` or `paths_info_out` is needed."
        )
    for pattern in su_patterns:
        if not has_any_wildcards(pattern):
            raise StepUpError(
                f"The pattern {str(pattern)!r} has no wildcards. List a literal path in `paths`."
            )
    parts = ["sd-make-inventory", shq(su_dest)]
    if len(su_paths) > 0:
        parts.append(f"--paths {shq(su_paths)}")
    parts.extend(f"--pattern={shq(pattern)}" for pattern in su_patterns)
    if len(su_paths_info_inp) > 0:
        parts.append(f"--info-inp {shq(su_paths_info_inp)}")
    if len(su_paths_info_out) > 0:
        parts.append(f"--info-out {shq(su_paths_info_out)}")
    parts.extend(f"--exclude={shq(entry)}" for entry in su_exclude)
    if hash_algo != DEFAULT_HASH_ALGO:
        parts.append(f"--hash-algo={hash_algo}")
    if mode:
        parts.append("--mode")
    # The step info files are declared,
    # so that the step waits for them when another step builds them.
    paths_inp = [*su_paths, *su_paths_info_inp, *su_paths_info_out]
    return run(
        " ".join(parts),
        inp=paths_inp,
        out=su_dest,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def zip_inventory(
    path_inventory: StrPath,
    dest: StrPath | None = None,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    optional: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Create a reproducible ZIP file with all files listed in an inventory, after checking them.

    Parameters
    ----------
    path_inventory
        An inventory file with the extension `.jsonl`,
        created with `make_inventory()` or with the command-line script `sd-make-inventory`.
        The files are stored in the ZIP file under the paths of their records,
        which must therefore be inside the directory of the inventory.
        They are also amended as inputs of the step,
        so the ZIP file is rebuilt when they change, even when the inventory does not.
        The inventory itself is not added to the ZIP file.
        Keep the inventory next to the ZIP file
        to check the unpacked files with `check_inventory()` or `sd-check-inventory`.
    dest
        Output destination: `None`, a directory with a trailing slash, or a file.
        When `None`, the output is written next to `path_inventory`, with the extension `.zip`.
        When `dest` is a directory, the output has the name of `path_inventory`,
        with the extension `.zip`.
        A file must have the extension `.zip`.
    inp
        Additional inputs of the step, e.g. files in the inventory that other steps build.
        The files listed in the inventory are detected automatically when the step runs,
        see [Detected Inputs][stepup.data.api--detected-inputs].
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
        When `path_inventory` does not have the extension `.jsonl`,
        when `dest` is a file without the extension `.zip`,
        or when the output is one of `inp`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_inventory = subs_env(path_inventory)
        su_dest = subs_env(dest)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
    check_extension(su_path_inventory, ".jsonl", "path_inventory")
    path_out = make_path_out(su_path_inventory, su_dest, ".zip")
    check_dest_not_input(su_inp, path_out)
    parts = ["sd-zip-inventory", shq(su_path_inventory), shq(path_out)]
    return run(
        " ".join(parts),
        inp=[su_path_inventory, *su_inp],
        out=path_out,
        optional=optional,
        resources=resources,
        duration=duration,
    )


def check_inventory(
    path_inventory: StrPath,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Check that the files listed in an inventory match their records.

    The size of every regular file is compared,
    and so are its digest and its permission bits when the inventory has them,
    and the target of every symbolic link.
    The step fails when a file differs from its record.

    Parameters
    ----------
    path_inventory
        An inventory file with the extension `.jsonl`,
        created with `make_inventory()` or with the command-line script `sd-make-inventory`.
        The paths of its records are relative to its parent directory.
        The listed files are amended as inputs of the step,
        so the check runs again when one of them changes, even when the inventory does not.
    inp
        Additional inputs of the step, e.g. files in the inventory that other steps build.
        A typical example is a step that unpacks a ZIP file made by `zip_inventory()`.
        The files listed in the inventory are detected automatically when the step runs,
        see [Detected Inputs][stepup.data.api--detected-inputs].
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
        When `path_inventory` does not have the extension `.jsonl`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_inventory = subs_env(path_inventory)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
    check_extension(su_path_inventory, ".jsonl", "path_inventory")
    parts = ["sd-check-inventory", shq(su_path_inventory)]
    return run(
        " ".join(parts),
        inp=[su_path_inventory, *su_inp],
        resources=resources,
        duration=duration,
    )


def sync_zenodo(
    path_config: StrPath,
    path_description: StrPath,
    path_inventory: StrPath,
    *,
    inp: StrPath | Iterable[StrPath] = (),
    check_md5: bool = False,
    verbose: bool = False,
    resources: dict[str, int] | str | None = None,
    duration: float | None = None,
) -> StepInfo:
    """Synchronize a draft dataset on Zenodo with local files and metadata.

    The step runs at every start of StepUp, after every change of its inputs,
    and in watch mode after the `R` key or `stepup rebuild --recheck`,
    as a step with `recheck=True` in StepUp Core.
    It contacts Zenodo only when the `STEPUP_DATA_ZENODO_TOKEN` environment variable is set
    and StepUp does not run offline.

    Parameters
    ----------
    path_config
        The configuration file for the Zenodo upload, in YAML, JSON or TOML format,
        which is selected by the extension `.yaml`, `.yml`, `.json` or `.toml`.
    path_description
        A Markdown (`.md`) or HTML (`.html`) file with the description of the dataset.
        Markdown is converted to HTML before it is sent to Zenodo.
    path_inventory
        The inventory of the files to upload, with the extension `.jsonl`,
        usually written by `make_inventory()` with the default hash algorithm, MD5.
        The paths in the inventory are relative to its parent directory.
        Zenodo does not support directory layouts or symbolic links,
        so all files must be regular files with different names.
        At most 100 files can be uploaded to a single record.
        The first file is selected for preview on Zenodo.
    inp
        Additional inputs of the step, e.g. files in the inventory that other steps build.
        The files listed in the inventory are detected automatically when the step runs,
        see [Detected Inputs][stepup.data.api--detected-inputs].
    check_md5
        When `True`, the MD5 checksums of the local files are computed again
        and compared to those in the inventory before anything is uploaded.
        This suits an inventory that is not built in the same workflow.
        An inventory built by `make_inventory()` is always up to date,
        so the check is then redundant.
    verbose
        When `True`, the Zenodo API requests and responses are printed on standard output.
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
        When `path_config` is named `.zenodo.json` or has an unsupported extension,
        when `path_description` has an extension other than `.md` or `.html`,
        or when `path_inventory` does not have the extension `.jsonl`.

    Notes
    -----
    Environment variables in all path arguments are substituted immediately,
    and the variables referenced are added to the calling step's `env_deps` list with `amend()`.
    These substitutions are based on the state of `os.environ` in the calling script,
    at the time this function is called, not when the step is executed.
    """
    with subs_env_vars() as subs_env:
        su_path_config = subs_env(path_config)
        su_path_description = subs_env(path_description)
        su_path_inventory = subs_env(path_inventory)
        su_inp = [subs_env(path) for path in coerce_paths(inp)]
    check_sync_zenodo_paths(su_path_config, su_path_description, su_path_inventory)
    paths_main = [su_path_config, su_path_description, su_path_inventory]
    parts = ["sd-sync-zenodo", shq(paths_main)]
    if not check_md5:
        parts.append("--no-check-md5")
    if verbose:
        parts.append("--verbose")
    return run(
        " ".join(parts),
        inp=[*paths_main, *su_inp],
        recheck=True,
        resources=resources,
        duration=duration,
    )
