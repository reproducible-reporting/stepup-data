---
description: >-
  Release notes for every version of StepUp Data,
  following Keep a Changelog and effort-based versioning.
---

<!--
SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Effort-based Versioning](https://jacobtomlinson.dev/effver/).
(Changes to features documented as "experimental" will not increment macro and meso version numbers.)

## [Unreleased][]

### Added

- [`check_inventory()`][stepup.data.api.check_inventory] defines a step
  that checks the files listed in an inventory, as `sd-check-inventory` does.
  The listed files are inputs of the step,
  so it runs again when one of them changes, even when the inventory does not.
  `sd-check-inventory` amends the listed files as inputs as well when it runs in a step.
- `sd-sync-zenodo --check-md5`, the counterpart of `--no-check-md5`, which is the default.
- [`zip_inventory()`][stepup.data.api.zip_inventory],
  [`check_inventory()`][stepup.data.api.check_inventory]
  and [`sync_zenodo()`][stepup.data.api.sync_zenodo] have an argument `inp`
  to declare files listed in the inventory that other steps build,
  so that the step waits for them instead of starting too early.
  The commands of existing steps are unchanged.

### Changed

- The inventory file is now the only positional argument of `sd-make-inventory`
  and replaces the option `-o/--output`.
  The files that were positional arguments are now passed with the option `--paths`.
  The command of the step that [`make_inventory()`][stepup.data.api.make_inventory] defines
  changes accordingly.
  The options `--paths`, `--info-inp` and `--info-out`
  take one or more values and can be repeated.
  The options `--pattern` and `--exclude` take one value each,
  and can be repeated if needed.
- The command of the step that `make_inventory()` defines
  writes an option with one value as `--pattern=X`, `--exclude=X` or `--hash-algo=X`,
  as the API functions of the other StepUp packages do,
  so these steps run again once.
- The arguments `include`, `include_info_inp` and `include_info_out` of `make_inventory()`
  are now `patterns`, `paths_info_inp` and `paths_info_out`.
  The options `--include`, `--include-info-inp` and `--include-info-out` of `sd-make-inventory`
  are now `--pattern`, `--info-inp` and `--info-out`.
- `patterns` and `--pattern` only accept patterns with wildcards.
  Pass literal paths with `paths` or `--paths`,
  which keep their order instead of being sorted with the matches.
- The option `--hash` of `sd-make-inventory` is now `--hash-algo`,
  and the argument `hash_algorithm` of `make_inventory()` is now `hash_algo`.
  In `stepup.data.inventory`,
  `HASH_ALGORITHMS` is now `HASH_ALGOS`,
  and the attribute `InventoryHeader.hash_algorithm`
  and the parameter `hash_algorithm` of `compute_record()` are now `hash_algo`.
  The same applies to the parameter of `write_inventory()` in `stepup.data.make_inventory`.
  The format of inventories is unchanged.
- The default hash algorithm is now defined once,
  as `DEFAULT_HASH_ALGO` in `stepup.data.inventory`.
  It is still `md5`.
- `make_inventory()` raises a `StepUpError` for an unknown `hash_algo`,
  instead of defining a step that fails.
- `make_inventory()` writes an inventory without digests with `hash_algo="none"`,
  the same value as `--hash-algo none` of `sd-make-inventory`, instead of `hash_algo=None`,
  because `None` means "the default" for the arguments of other API functions.
  `NO_HASH` of `stepup.data.make_inventory` is removed.
- `make_inventory()` and `zip_inventory()` raise a `PathError`
  for an inventory without the extension `.jsonl`,
  and `make_inventory()` raises a `StepUpError` for its other invalid arguments,
  instead of a `ValueError`.
  Both are subclasses of `ValueError`.
  `write_inventory()` in `stepup.data.make_inventory`
  and `zip_inventory()` in `stepup.data.zip_inventory`
  also raise a `PathError` for a wrong extension.
  `write_inventory()` raises a `PathError` for a directory as well.
- The function `check_inventory()` in `stepup.data.check_inventory`
  raises a `PathError` when the inventory does not have the extension `.jsonl`.
  Before, only the command `sd-check-inventory` checked this.
- `sd-make-inventory` and `sd-check-inventory` report invalid arguments as a usage error,
  without a traceback.
  For `sd-make-inventory`, these are an inventory without the extension `.jsonl`,
  a pattern without wildcards or without matches,
  a directory among the selected files, and an inventory that lists itself.
- [`sync_zenodo()`][stepup.data.api.sync_zenodo] raises a `PathError`
  for a configuration file with an unsupported extension or named `.zenodo.json`,
  for a description without the extension `.md` or `.html`,
  and for an inventory without the extension `.jsonl`,
  instead of defining a step that fails.
  `sd-sync-zenodo` reports the same cases as a usage error.
  Before, it did not check the extension of the inventory.
- The optional second argument of `sd-zip-inventory` is now called `dest`
  and may also be a directory with a trailing slash,
  as for [`zip_inventory()`][stepup.data.api.zip_inventory].
  The command stops with an error when `dest` is an existing directory without a trailing slash,
  or when the directory of the ZIP file does not exist.
- The parameter `path_zip` of the function `zip_inventory()` in `stepup.data.zip_inventory`
  is now required.
  The command `sd-zip-inventory` derives the ZIP file when its destination is omitted.
- The argument `overwrite_expected` of `run_example()` in `stepup.data.pytest`
  defaults to `None`, which follows the environment variable `STEPUP_OVERWRITE_EXPECTED`,
  as in `run_example()` of StepUp Core.
- A wrong extension of a path argument is reported by `check_extension()` of StepUp Core,
  with one message that names the argument,
  e.g. "`path_inventory` must have the extension `.jsonl`, got inventory.json."
  in the API and "`inventory` must have ..." in a command.
  This applies to inventories, ZIP files,
  and the configuration and description files of the Zenodo synchronization.
- `sd-sync-zenodo` reports a missing configuration, description or inventory file,
  `sd-check-inventory` and `sd-zip-inventory` a missing inventory,
  and `sd-make-inventory` a missing step info file,
  with `check_input_file()` of StepUp Core, in a message that names the argument,
  e.g. "`--info-inp` must be an existing file, got info.json."
  An inventory that is a directory is reported as such, no longer as a missing file.
- Other error messages of `make_inventory()` and `sd-make-inventory`
  follow the same style, with names of arguments and options in backticks and quoted values,
  e.g. "The pattern 'a.txt' has no wildcards. List a literal path with `--paths`."
- The extension `.jsonl` of an inventory and `.zip` of a ZIP file are recognized in any case,
  e.g. `Inventory.JSONL`, like the extensions of the files of `sync_zenodo()`.
- **Breaking:** The modules of the commands `sd-zip-inventory` and `sd-check-inventory`
  only export `main()` in `__all__`.
  The worker function `zip_inventory()` in `stepup.data.zip_inventory`
  has the name of the API function but another signature,
  so importing it in `plan.py` made the ZIP file while the plan was made,
  instead of defining a step.
  Use [`zip_inventory()`][stepup.data.api.zip_inventory] instead.
  `check_inventory()` in `stepup.data.check_inventory` is no longer exported either.
  Use [`check_inventory()`][stepup.data.api.check_inventory] instead.
- `sd-make-inventory` exits with status 1 instead of 2,
  and without the usage message,
  when a pattern matches no files, when the inventory would list itself
  or when a selected file is a directory.
  Status 2 is kept for invalid command-line arguments.
- All console scripts report a failure that the user can fix without changing the script
  as `<prog>: error: <message>` on standard error, with exit status 1 and without a traceback,
  both in a step and when they are run by hand.
  Examples are a missing or invalid inventory, a file that differs from its record,
  a listed file that does not exist, an invalid configuration file of `sd-sync-zenodo`
  and a request that Zenodo refuses.
  Before, `sd-check-inventory` and `sd-zip-inventory` ended with a traceback in these cases,
  and `sd-sync-zenodo` printed the message without the name of the script.
  With `STEPUP_DEBUG=1`, the traceback is shown instead.
  The scripts use `console_script()` of StepUp Core, as described in
  [Errors](https://reproducible-reporting.github.io/stepup-core/extending/console_scripts/#errors).
- `sd-sync-zenodo` lists the problems of an invalid configuration file under one heading,
  which names the file.
- The functions `main()` of `stepup.data.make_inventory` and `stepup.data.sync_zenodo`
  return `None`, and raise `SystemExit` with code 1 when they report an error,
  like the other console scripts.
  Before, they returned the exit status.
- `ZenodoError` and `RESTError` in `stepup.data.sync_zenodo` are subclasses of `ReportedError`
  of StepUp Core.
- **Breaking:** The functions of `stepup.data.inventory` raise an `InventoryError`,
  a subclass of `ValueError` and of `ReportedError`,
  when an inventory cannot be used or when a file differs from its record.
  `check_record()` raises it instead of a `TypeError`
  when a symbolic link is found where the record has a regular file, or vice versa.
  `compute_record()` raises it instead of an `OSError`
  for a file that does not exist or that is not a regular file or a symbolic link.
  `zip_inventory()` in `stepup.data.zip_inventory` raises it for a record
  outside the directory of the inventory.
- `sd-sync-zenodo --help` lists `--no-check-md5` before `--verbose` and `--dry-run`,
  in the order of the arguments of [`sync_zenodo()`][stepup.data.api.sync_zenodo].
- **Breaking:** `make_inventory()` and `sd-make-inventory` reject a step info file
  in `paths_info_inp` or `paths_info_out` (`--info-inp` or `--info-out`)
  without the extension `.json`.
- `make_inventory()` raises a `PathError` when `dest` is one of `paths`,
  e.g. `make_inventory("inv.jsonl", paths=["a.txt", "inv.jsonl"])`,
  and `sd-make-inventory` reports it as an invalid argument, with exit status 2.
  Before, StepUp Core refused such a step with a `CyclicError`,
  and `sd-make-inventory` only refused it after selecting the files, with exit status 1.
  An inventory selected by a pattern or a step info file is still only refused when the step runs.

### Fixed

- [`zip_inventory()`][stepup.data.api.zip_inventory] no longer fails
  when the inventory lists a symbolic link to a directory.
  Such a link is still zipped as a link, but it is not amended as an input of the step,
  because StepUp does not accept directories as inputs.
- [`make_inventory()`][stepup.data.api.make_inventory]
  and [`zip_inventory()`][stepup.data.api.zip_inventory]
  substitute environment variables in their path arguments before they check them.
  Before, a call such as `zip_inventory("${INV}")` raised an error about the extension `.jsonl`,
  and `zip_inventory()` with a variable in `dest` raised an error about the extension `.zip`.

## [4.3.0a0][] - 2026-11-25 {: #v4.3.0a0 }

This first development release takes over the inventory tools
and the Zenodo synchronization of StepUp RepRep 4.2,
under new names and with the changes listed below.
Inventories written by StepUp RepRep 4.2 can be read and checked without changes,
and its Zenodo configuration files and record-id files are used without changes.

### Added

- The environment variable `STEPUP_DATA_ZENODO_TOKEN` is registered with StepUp Core,
  so `stepup config` lists it without showing its value.
- The arguments `include` and `exclude` of `make_inventory()`,
  and the options `--include` and `--exclude` of `sd-make-inventory`,
  select files with patterns,
  see [Selecting Files](tutorials/inventory_files.md#selecting-files).
- The arguments `include_info_inp` and `include_info_out` of `make_inventory()`,
  and the options `--include-info-inp` and `--include-info-out` of `sd-make-inventory`,
  add the inputs or outputs listed in step info files to an inventory,
  see [Files Listed in Step Info Files](tutorials/inventory_files.md#files-listed-in-step-info-files).
- The option `--hash none` of `sd-make-inventory`,
  and `hash_algorithm=None` of `make_inventory()`, write an inventory without digests,
  see [Hash Algorithm](tutorials/inventory_files.md#hash-algorithm).
  `sd-check-inventory` and `sd-zip-inventory` then only check the sizes,
  permission bits and link targets.

### Changed

- The module `stepup.reprep.inventory`, which defines the format of inventories,
  is now `stepup.data.inventory`.
- The functions [`make_inventory()`][stepup.data.api.make_inventory]
  and [`zip_inventory()`][stepup.data.api.zip_inventory] of `stepup.reprep.api`
  are now in `stepup.data.api`.
- The commands `srr-make-inventory`, `srr-check-inventory` and `srr-zip-inventory`
  are now `sd-make-inventory`, `sd-check-inventory` and `sd-zip-inventory`.
- The pytest helpers of `stepup.reprep.pytest`, which mask the permission bits in inventories,
  are now in `stepup.data.pytest`.
- The function [`sync_zenodo()`][stepup.data.api.sync_zenodo] of `stepup.reprep.api`
  is now in `stepup.data.api`, and the command `srr-sync-zenodo` is now `sd-sync-zenodo`,
  see [Synchronize a Zenodo Dataset](tutorials/sync_zenodo.md).
- The Zenodo token is taken from the environment variable `STEPUP_DATA_ZENODO_TOKEN`.
  The environment variable `REPREP_ZENODO_TOKEN` has no effect.
- `sd-zip-inventory` amends the listed files as inputs of its step,
  so the ZIP file is rebuilt when a file changes, even when its inventory stays the same.
- `make_inventory(dest, *, paths=())` replaces `make_inventory(*paths)`,
  whose last positional argument was the inventory to write.
  The files to list are now given as `paths`, like the other arguments that select files,
  e.g. `make_inventory("inventory.jsonl", paths=["a.txt", "b.txt"])`.
  A call written for StepUp RepRep 4.2 raises an error instead of being misread.
- `zip_inventory(path_inventory, dest=None)` replaces `zip_inventory(path_inventory, path_zip)`.
  By default, the ZIP file is written next to the inventory, with suffix `.zip`,
  as with `sd-zip-inventory`, and `dest` may also be a directory.

### Removed

- Inventory definition files (`inventory.def`),
  the option `-i` of `sd-make-inventory` and the argument `path_def` of `make_inventory()`.
  Their rules looked for files in places that StepUp does not track,
  such as the directory listing, the git index or the database of a workflow,
  so an inventory could miss files or depend on the number of parallel jobs.
  The rules of a definition file are replaced as follows:
    - `include PATTERN` becomes `include="PATTERN"`,
      with the pattern now relative to the directory of `plan.py`,
      not to that of the definition file.
    - `exclude PATTERN` becomes `exclude="PATTERN"`.
    - `include-git`: list the files in `plan.py`,
      or archive the sources with `git archive`.
    - `include-workflow`: list the outputs by name,
      e.g. from the `StepInfo` returned by the step that builds them.

[Unreleased]: https://github.com/reproducible-reporting/stepup-data
[4.3.0a0]: https://github.com/reproducible-reporting/stepup-data/releases/tag/v4.3.0a0
