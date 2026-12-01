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

(no changes yet)

## [4.3.0a1][] - 2026-12-01 {: #v4.3.0a1 }

This release is compatible with StepUp Core 4.3.0a2.

### Added

- [`check_inventory()`][stepup.data.api.check_inventory] defines a step
  that checks the files listed in an inventory with `sd-check-inventory`.
  Like `sd-zip-inventory`, the command amends the listed files as inputs of its step,
  so the check runs again when one of them changes, even when the inventory does not.
- [`zip_inventory()`][stepup.data.api.zip_inventory],
  [`check_inventory()`][stepup.data.api.check_inventory]
  and [`sync_zenodo()`][stepup.data.api.sync_zenodo] have an argument `inp`
  to declare files listed in the inventory that other steps build,
  so that the step waits for them instead of starting too early.
- `sd-sync-zenodo --check-md5` spells out the default of the command,
  as the counterpart of `--no-check-md5`.

### Changed

- The inventory is the only positional argument of `sd-make-inventory`,
  instead of the option `-o/--output`,
  and the files that were positional arguments are passed with `--paths`.
  The options `--paths`, `--info-inp` and `--info-out` take one or more values,
  `--pattern` and `--exclude` take one value each, and all of them can be repeated.
- Arguments of [`make_inventory()`][stepup.data.api.make_inventory]
  and options of `sd-make-inventory` are renamed,
  so the steps that `make_inventory()` defines have new commands and run again once:
    - `include` and `--include` become `patterns` and `--pattern`.
    - `include_info_inp` and `--include-info-inp` become `paths_info_inp` and `--info-inp`,
      and likewise for `include_info_out`.
    - `hash_algorithm` and `--hash` become `hash_algo` and `--hash-algo`.
      In the same way, `HASH_ALGORITHMS` in `stepup.data.inventory` becomes `HASH_ALGOS`,
      and the attribute `InventoryHeader.hash_algorithm`
      and the parameters of `compute_record()` and `write_inventory()` become `hash_algo`.
- `patterns` and `--pattern` only accept patterns with wildcards.
  Literal paths are passed with `paths` or `--paths`,
  which keep their order instead of being sorted with the matches.
- `make_inventory()` writes an inventory without digests with `hash_algo="none"`,
  as `--hash-algo none` does, instead of `hash_algo=None`,
  because `None` means "the default" for the arguments of other API functions.
  `NO_HASH` of `stepup.data.make_inventory` is removed.
- `make_inventory()`, `zip_inventory()` and `sync_zenodo()` check their arguments
  while the plan is made and raise a `PathError` or a `StepUpError`,
  both subclasses of `ValueError`,
  instead of a plain `ValueError` or a step that fails.
  The commands report the same cases as a usage error, with exit status 2.
  Extensions are recognized in any case, e.g. `Inventory.JSONL`.
  The checked cases are:
    - an inventory without the extension `.jsonl` or a ZIP file without `.zip`,
    - a Zenodo configuration file with an unsupported extension or named `.zenodo.json`,
      and a description without the extension `.md` or `.html`,
    - a step info file in `paths_info_inp` or `paths_info_out` without the extension `.json`,
      which was accepted before,
    - an unknown `hash_algo` and a pattern without wildcards,
    - an inventory that is one of `paths`, which StepUp Core refused with a `CyclicError` before.
- All console scripts report a failure that the user can fix without changing the script
  as `<prog>: error: <message>` on standard error, with exit status 1 and without a traceback,
  both in a step and when they are run by hand.
  Examples are a missing input file, an invalid inventory, a file that differs from its record,
  a pattern that matches no files, a selected directory, an inventory that lists itself,
  an invalid configuration file of `sd-sync-zenodo` and a request that Zenodo refuses.
  Before, `sd-check-inventory` and `sd-zip-inventory` ended with a traceback,
  `sd-sync-zenodo` printed the message without the name of the script,
  and `sd-make-inventory` exited with status 2 and the usage message.
  With `STEPUP_DEBUG=1`, the traceback is shown instead.
  The scripts use `console_script()` of StepUp Core, as described in
  [Errors](https://reproducible-reporting.github.io/stepup-core/extending/console_scripts/#errors).
- Error messages name the argument or option they refer to, in backticks,
  e.g. "`path_inventory` must have the extension `.jsonl`, got inventory.json."
- The functions of `stepup.data.inventory` raise an `InventoryError`,
  a subclass of `ValueError` and of `ReportedError`,
  when an inventory cannot be used or when a file differs from its record.
  `check_record()` raises it instead of a `TypeError`
  when a symbolic link is found where the record has a regular file, or vice versa,
  and `compute_record()` raises it instead of an `OSError`
  for a file that does not exist or that is not a regular file or a symbolic link.
- The optional second argument of `sd-zip-inventory` is now called `dest`
  and may also be a directory with a trailing slash,
  as for [`zip_inventory()`][stepup.data.api.zip_inventory].
  The command stops with an error when `dest` is an existing directory without a trailing slash,
  or when the directory of the ZIP file does not exist.
- The modules `stepup.data.zip_inventory` and `stepup.data.check_inventory`
  only export `main()`.
  Their worker functions have the names of the API functions but other signatures,
  so importing them in `plan.py` did the work while the plan was made,
  instead of defining a step.
  Use [`zip_inventory()`][stepup.data.api.zip_inventory]
  and [`check_inventory()`][stepup.data.api.check_inventory] of `stepup.data.api` instead.
- The argument `overwrite_expected` of `run_example()` in `stepup.data.pytest`
  defaults to `None`, which follows the environment variable `STEPUP_OVERWRITE_EXPECTED`,
  as in `run_example()` of StepUp Core.

### Fixed

- [`zip_inventory()`][stepup.data.api.zip_inventory] no longer fails
  when the inventory lists a symbolic link to a directory.
  Such a link is still zipped as a link, but it is not amended as an input of the step,
  because StepUp does not accept directories as inputs.
- [`make_inventory()`][stepup.data.api.make_inventory]
  and [`zip_inventory()`][stepup.data.api.zip_inventory]
  substitute environment variables in their path arguments before they check them.
  Before, a call such as `zip_inventory("${INV}")` raised an error about the extension `.jsonl`.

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
[4.3.0a1]: https://github.com/reproducible-reporting/stepup-data/releases/tag/v4.3.0a1
[4.3.0a0]: https://github.com/reproducible-reporting/stepup-data/releases/tag/v4.3.0a0
