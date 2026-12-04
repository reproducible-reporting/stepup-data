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

## [4.3.0][] - 2026-12-04 {: #v4.3.0 }

This first stable release takes over the inventory tools and the Zenodo synchronization
of [StepUp RepRep 4.2](https://reproducible-reporting.github.io/stepup-reprep/),
from which StepUp Data has split off.
The changes below are relative to StepUp RepRep 4.2.
Inventories, Zenodo configuration files and record-id files written by StepUp RepRep 4.2
are used without changes.
See [From StepUp RepRep 4.2 to StepUp Data 4.3](reference/migration_from_reprep.md)
for a step-by-step migration guide.

This release is compatible with StepUp Core 4.3.0.

### Added

- [`make_inventory()`][stepup.data.api.make_inventory] and `sd-make-inventory`
  select files in new ways, see [Selecting Files](tutorials/inventory_files.md#selecting-files):
    - `patterns` and `exclude` (`--pattern` and `--exclude`) select files with wildcards.
    - `paths_info_inp` and `paths_info_out` (`--info-inp` and `--info-out`)
      add the inputs or outputs listed in step info files,
      see [Files Listed in Step Info Files](tutorials/inventory_files.md#files-listed-in-step-info-files).
- `hash_algo="none"` (`--hash-algo none`) writes an inventory without digests,
  see [Hash Algorithm](tutorials/inventory_files.md#hash-algorithm).
  The inventory is then checked with sizes, permission bits and link targets only.
- [`check_inventory()`][stepup.data.api.check_inventory] defines a step
  that checks the files listed in an inventory with `sd-check-inventory`.
- [`zip_inventory()`][stepup.data.api.zip_inventory],
  [`check_inventory()`][stepup.data.api.check_inventory]
  and [`sync_zenodo()`][stepup.data.api.sync_zenodo] have an argument `inp`
  to declare files listed in the inventory that other steps build,
  so that the step waits for them instead of starting too early.
- `sd-sync-zenodo --check-md5` spells out the default, as the counterpart of `--no-check-md5`.
- The environment variable `STEPUP_DATA_ZENODO_TOKEN` is registered with StepUp Core,
  so `stepup config` lists it without showing its value.

### Changed

- Modules, functions and commands are renamed:
    - `stepup.reprep.inventory` and `stepup.reprep.pytest`
      are now `stepup.data.inventory` and `stepup.data.pytest`.
    - [`make_inventory()`][stepup.data.api.make_inventory],
      [`zip_inventory()`][stepup.data.api.zip_inventory]
      and [`sync_zenodo()`][stepup.data.api.sync_zenodo] are now in `stepup.data.api`.
    - The commands `srr-make-inventory`, `srr-check-inventory`, `srr-zip-inventory`
      and `srr-sync-zenodo` are now `sd-make-inventory`, `sd-check-inventory`,
      `sd-zip-inventory` and `sd-sync-zenodo`.
    - The Zenodo token is taken from `STEPUP_DATA_ZENODO_TOKEN`
      instead of `REPREP_ZENODO_TOKEN`.
    - `hash_algorithm` and `--hash` become `hash_algo` and `--hash-algo`.
      Likewise, `HASH_ALGORITHMS` in `stepup.data.inventory` becomes `HASH_ALGOS`,
      and `InventoryHeader.hash_algorithm`
      and the parameters of `compute_record()` and `write_inventory()` become `hash_algo`.
- `make_inventory(dest, *, paths=())` replaces `make_inventory(*paths)`,
  whose last positional argument was the inventory to write,
  e.g. `make_inventory("inventory.jsonl", paths=["a.txt", "b.txt"])`.
  A call written for StepUp RepRep 4.2 raises an error instead of being misread.
  Similarly, the inventory is the only positional argument of `sd-make-inventory`,
  instead of the option `-o/--output`, and the files to list are passed with `--paths`.
  All options that select files can be repeated.
- `zip_inventory(path_inventory, dest=None)` replaces `zip_inventory(path_inventory, path_zip)`.
  By default, the ZIP file is written next to the inventory, with the extension `.zip`.
  `dest`, also the optional second argument of `sd-zip-inventory`,
  may be a directory with a trailing slash.
- `sd-zip-inventory` and `sd-check-inventory` amend the listed files as inputs of their step,
  so the step runs again when one of them changes, even when the inventory does not.
- [`make_inventory()`][stepup.data.api.make_inventory],
  [`zip_inventory()`][stepup.data.api.zip_inventory]
  and [`sync_zenodo()`][stepup.data.api.sync_zenodo]
  check their arguments while the plan is made, e.g. the extensions of the files,
  and raise a `PathError` or a `StepUpError`, both subclasses of `ValueError`.
  The commands report the same cases as a usage error, with exit status 2.
- All commands report a failure that the user can fix without changing the script
  as `<prog>: error: <message>` on standard error, with exit status 1 and without a traceback,
  e.g. a missing input file, a file that differs from its record
  or a request that Zenodo refuses.
  With `STEPUP_DEBUG=1`, the traceback is shown instead.
  Error messages name the argument or option they refer to.
- The functions of `stepup.data.inventory` raise an `InventoryError`,
  a subclass of `ValueError` and of `ReportedError`,
  when an inventory cannot be used or when a file differs from its record.
- The modules `stepup.data.zip_inventory` and `stepup.data.check_inventory` only export `main()`.
  Use [`zip_inventory()`][stepup.data.api.zip_inventory]
  and [`check_inventory()`][stepup.data.api.check_inventory] of `stepup.data.api` instead.
- The argument `overwrite_expected` of `run_example()` in `stepup.data.pytest`
  defaults to `None`, which follows the environment variable `STEPUP_OVERWRITE_EXPECTED`,
  as in `run_example()` of StepUp Core.

### Removed

- Inventory definition files (`inventory.def`),
  the option `-i` of `sd-make-inventory` and the argument `path_def` of `make_inventory()`.
  Their rules looked for files in places that StepUp does not track,
  such as the directory listing, the git index or the database of a workflow,
  so an inventory could miss files or depend on the number of parallel jobs.
  The rules of a definition file are replaced as follows:
    - `include PATTERN` becomes `patterns="PATTERN"`,
      with the pattern now relative to the directory of `plan.py`.
      Literal paths without wildcards are given with `paths`.
    - `exclude PATTERN` becomes `exclude="PATTERN"`.
    - `include-git`: list the files in `plan.py`,
      or archive the sources with `git archive`.
    - `include-workflow`: list the outputs by name,
      e.g. from the `StepInfo` returned by the step that builds them.

[Unreleased]: https://github.com/reproducible-reporting/stepup-data
[4.3.0]: https://github.com/reproducible-reporting/stepup-data/releases/tag/v4.3.0
