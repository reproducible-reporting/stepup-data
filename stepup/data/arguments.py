# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Checks of arguments, shared by the API function and the console script.

The paths are checked without reading the files.
This module imports nothing beyond StepUp Core,
so that the arguments of `sync_zenodo()` can be checked while planning,
without loading the libraries needed to contact Zenodo.
"""

from stepup.core.exceptions import PathError
from stepup.core.path import StrPath, check_extension, coerce_path

__all__ = ("CONFIG_FORMATS", "check_sync_zenodo_paths")


CONFIG_FORMATS = {".json": "JSON", ".toml": "TOML", ".yaml": "YAML", ".yml": "YAML"}
"""The format of a configuration file for each supported extension, in lowercase."""

DESCRIPTION_SUFFIXES = (".html", ".md")
"""The supported extensions of a description file, in lowercase."""

LEGACY_ZENODO_JSON = ".zenodo.json"
"""The metadata file that Zenodo reads when it archives a GitHub release."""


def check_sync_zenodo_paths(
    path_config: StrPath,
    path_description: StrPath,
    path_inventory: StrPath,
    *,
    names: tuple[str, str, str] = ("path_config", "path_description", "path_inventory"),
):
    """Check the names of the files to synchronize with Zenodo, without reading them.

    The extensions are compared case-insensitively.

    Parameters
    ----------
    path_config
        The configuration file, with an extension in `CONFIG_FORMATS`.
    path_description
        The description file, with an extension in `DESCRIPTION_SUFFIXES`.
    path_inventory
        The inventory, with the extension `.jsonl`.
    names
        The names of the arguments or the options that hold the three paths,
        used in the error messages.

    Raises
    ------
    PathError
        When `path_config` is named `.zenodo.json`
        or does not have one of the extensions in `CONFIG_FORMATS`,
        when `path_description` does not have one of the extensions in `DESCRIPTION_SUFFIXES`,
        or when `path_inventory` does not have the extension `.jsonl`.
    """
    path_config = coerce_path(path_config)
    if path_config.name == LEGACY_ZENODO_JSON:
        raise PathError(
            f"{path_config} is not a sd-sync-zenodo configuration file. "
            f"A file named {LEGACY_ZENODO_JSON} holds the metadata that Zenodo reads "
            "when it archives a GitHub release, which follows a different schema. "
            "It is documented in the GitHub integration section of "
            "https://developers.zenodo.org/#github"
        )
    name_config, name_description, name_inventory = names
    check_extension(path_config, CONFIG_FORMATS, name_config)
    check_extension(path_description, DESCRIPTION_SUFFIXES, name_description)
    check_extension(path_inventory, ".jsonl", name_inventory)
