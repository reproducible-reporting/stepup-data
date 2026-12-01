# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Create an inventory file.

An inventory describes every individual file, with its size and optionally its digest,
in the format defined in `stepup.data.inventory`.
"""

import argparse
import sys
from collections.abc import Sequence

from stepup.core.api import amend, glob
from stepup.core.exceptions import PathError, StepUpError
from stepup.core.nglob import NamedGlob, has_any_wildcards
from stepup.core.path import Path, StrPath, check_suffix
from stepup.core.platform.oscompat import file_modes_available
from stepup.core.stepinfo import StepInfo, load_step_info

from .inventory import (
    DEFAULT_HASH_ALGO,
    HASH_ALGOS,
    InventoryHeader,
    compute_record,
    format_header,
    format_record,
)

__all__ = ("main", "write_inventory")


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point for the `sd-make-inventory` console script.

    Returns
    -------
    returncode
        Zero when the inventory was written,
        one when the files cannot be selected or when one of them cannot be listed.
        The console script wrapper turns this into the exit status of the process.
    """
    args = parse_args(argv)
    hash_algo = None if args.hash_algo == "none" else args.hash_algo
    try:
        paths = select_paths(
            args.paths,
            args.patterns,
            args.exclude,
            args.dest,
            info_inp=args.info_inp,
            info_out=args.info_out,
        )
        write_inventory(args.dest, paths, hash_algo=hash_algo, mode=args.mode)
    except StepUpError as exc:
        print(f"sd-make-inventory: error: {exc}", file=sys.stderr)
        return 1
    return 0


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse the command line arguments of the `sd-make-inventory` console script."""
    parser = argparse.ArgumentParser(
        prog="sd-make-inventory",
        description="Make an inventory file in JSON Lines format. "
        "All paths and patterns are relative to the current directory. "
        "Quote the patterns, so that the shell does not expand them.",
    )
    parser.add_argument("dest", help="The inventory file to write, with suffix .jsonl.")
    parser.add_argument(
        "--paths",
        nargs="+",
        action="extend",
        metavar="PATH",
        default=[],
        help="Files to include in the inventory. "
        "The files keep their order and are never interpreted as patterns. "
        "This option takes one or more files and can be repeated.",
    )
    parser.add_argument(
        "--pattern",
        action="append",
        dest="patterns",
        default=[],
        metavar="PATTERN",
        help="A pattern of files to include, which must contain wildcards. "
        "The matches come after the files of --paths, sorted. "
        "A pattern that matches no files is an error. "
        "This option takes one value and can be repeated.",
    )
    parser.add_argument(
        "--info-inp",
        nargs="+",
        action="extend",
        default=[],
        metavar="INFO",
        help="Step info files, whose input paths are included. "
        "The included files come after those of --paths, sorted. "
        "This option takes one or more files and can be repeated.",
    )
    parser.add_argument(
        "--info-out",
        nargs="+",
        action="extend",
        default=[],
        metavar="INFO",
        help="Step info files, whose output paths are included. "
        "The included files come after those of --paths, sorted. "
        "This option takes one or more files and can be repeated.",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATTERN",
        help="A pattern or a path of files to leave out, "
        "regardless of the option that selected them. "
        "It is matched against the names of the selected files, not against the disk. "
        "This option takes one value and can be repeated.",
    )
    parser.add_argument(
        "--hash-algo",
        dest="hash_algo",
        choices=[*HASH_ALGOS, "none"],
        default=DEFAULT_HASH_ALGO,
        help="The hash algorithm for the digests of the files. "
        "With none, no digests are recorded and the contents of the files are not read. "
        "[default=%(default)s]",
    )
    parser.add_argument(
        "--mode",
        default=False,
        action="store_true",
        help="Also record the permission bits of the files.",
    )
    args = parser.parse_args(argv)
    if not (args.paths or args.patterns or args.info_inp or args.info_out):
        parser.error("At least one of --paths, --pattern, --info-inp or --info-out is needed.")
    for pattern in args.patterns:
        if not has_any_wildcards(pattern):
            parser.error(
                f"The pattern {pattern} has no wildcards. List a literal path with --paths."
            )
    try:
        check_suffix(args.dest, ".jsonl", "dest")
    except PathError as exc:
        parser.error(str(exc))
    return args


def select_paths(
    paths: Sequence[StrPath],
    patterns: Sequence[str],
    exclude: Sequence[str],
    path_out: StrPath,
    *,
    info_inp: Sequence[StrPath] = (),
    info_out: Sequence[StrPath] = (),
) -> list[Path]:
    """Select the files of an inventory.

    The `patterns` are matched with `stepup.core.api.glob()`,
    so that the current step becomes pending when their matches change.
    Like any `glob()` match, a matched file must be static.
    The step info files are amended as inputs of the current step before they are read,
    so that the step reruns when the lists of files in them change.

    Parameters
    ----------
    paths
        Literal paths, which come first, in the given order.
    patterns
        Patterns with wildcards, whose matches come after `paths`, sorted.
    exclude
        Patterns or literal paths, matched against the normalized names of the selected files.
        Excluded files are removed, whichever argument selected them.
    path_out
        The inventory to be written, which must not be selected.
    info_inp, info_out
        Step info files, as written by `stepup.core.stepinfo.dump_step_info()`,
        whose `inp` or `out` paths, respectively, are included.
        These paths are sorted together with the matches of `patterns`.

    Returns
    -------
    selected
        The normalized paths of the selected files.
        These may still contain duplicates relative to the directory of the inventory.

    Raises
    ------
    StepUpError
        When a pattern matches no files, or when the inventory itself is selected.
    """
    selected = [Path(path).normpath() for path in paths]
    included = set()
    for pattern in patterns:
        matches = [path for path in glob(pattern).files() if not path.endswith("/")]
        if len(matches) == 0:
            raise StepUpError(f"The pattern {pattern} matches no files.")
        included.update(path.normpath() for path in matches)
    paths_info = sorted({Path(path).normpath() for path in [*info_inp, *info_out]})
    if len(paths_info) > 0:
        amend(inp=paths_info)
    for path_info in info_inp:
        included.update(read_step_info_paths(path_info, "inp"))
    for path_info in info_out:
        included.update(read_step_info_paths(path_info, "out"))
    selected.extend(sorted(included))

    excluded = set()
    for pattern in exclude:
        ng = NamedGlob(pattern)
        ng.extend(selected)
        excluded.update(ng.files())
    selected = [path for path in selected if path not in excluded]

    if Path(path_out).normpath() in selected:
        raise StepUpError(f"The inventory {path_out} cannot list itself.")
    return selected


def read_step_info_paths(path_info: StrPath, field: str) -> list[Path]:
    """Read the paths of one field of the step infos in a file.

    Parameters
    ----------
    path_info
        A file with one step info or a list of them.
    field
        The field whose paths are read: `inp` or `out`.

    Returns
    -------
    paths
        The normalized paths, relative to the current directory unless absolute.
    """
    if field not in ("inp", "out"):
        raise ValueError(f"Only the fields inp and out can be read, got {field}")
    infos = load_step_info(path_info)
    if isinstance(infos, StepInfo):
        infos = [infos]
    return [path for info in infos for path in getattr(info.rebase("."), field)]


def write_inventory(
    path_out: StrPath,
    paths: Sequence[StrPath],
    *,
    hash_algo: str | None = DEFAULT_HASH_ALGO,
    mode: bool = False,
    do_amend: bool = True,
):
    """Write an inventory file.

    Parameters
    ----------
    path_out
        The location of the inventory file to be written, with suffix `.jsonl`.
    paths
        The paths to be included in the inventory, in the order of the records.
        These must be paths relative to the current working directory.
        They will be written to the inventory file
        as paths relative to the parent of the inventory file.
        When two of them are the same after this conversion, only the first one is kept.
    hash_algo
        The name of the `hashlib` algorithm that digests the regular files, `md5` by default,
        or `None` to record no digests.
    mode
        When `True`, the permission bits of the regular files are recorded.
        A warning is printed on a platform where files have no permission bits.
    do_amend
        When `True`, `paths` are amended as inputs of the current step,
        so that the inventory is rebuilt when they change.
        Set this to `False` when the step already declares these files itself,
        because the extra amendment may then introduce a cyclic dependency.

    Raises
    ------
    PathError
        When `path_out` does not have the suffix `.jsonl`,
        or when `do_amend` is `True` and one of `paths` is a directory.
    """
    path_out = Path(path_out)
    check_suffix(path_out, ".jsonl", "path_out")
    header = InventoryHeader(hash_algo, mode)
    if mode and not file_modes_available():
        print(
            "WARNING: Files have no permission bits on this platform. "
            "The recorded modes are derived from the read-only attribute and the file name.",
            file=sys.stderr,
        )

    root = path_out.parent.normpath()
    unique_paths = []
    seen = set()
    for path in paths:
        path = Path(path)
        relpath = path.relpath(root).normpath()
        if relpath not in seen:
            seen.add(relpath)
            unique_paths.append(path)

    if do_amend:
        for path in unique_paths:
            if path.endswith("/") or path.is_dir():
                raise PathError(f"Directories are not allowed in the inventory: {path}")
        amend(inp=unique_paths)

    with open(path_out, "w", encoding="utf-8", newline="\n") as fh:
        print(format_header(header), file=fh)
        for path in unique_paths:
            record = compute_record(path, root, hash_algo, mode)
            print(format_record(record, header), file=fh)


if __name__ == "__main__":
    sys.exit(main())
