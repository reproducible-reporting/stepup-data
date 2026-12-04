---
description: >-
  How to move a project from the inventory tools and the Zenodo synchronization
  of StepUp RepRep 4.2 to StepUp Data 4.3,
  with the renamed, rewritten, dropped and added features.
---

<!--
SPDX-FileCopyrightText: 2026 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# From StepUp RepRep 4.2 to StepUp Data 4.3

StepUp Data takes over the inventory tools and the Zenodo synchronization
of [StepUp RepRep 4.2](https://reproducible-reporting.github.io/stepup-reprep/).
The other features of StepUp RepRep, such as the compilation of documents and the PDF tools,
are not part of StepUp Data.

The files that StepUp RepRep 4.2 wrote are accepted unchanged:
inventories, Zenodo configuration files and record-id files.
A project only needs changes in `plan.py`, in scripts that call the commands,
in the environment that holds the Zenodo token,
and in Python code that imports the modules, see [Python Modules](#python-modules).

## Renamed

Install `stepup-data` and replace the following names:

| StepUp RepRep 4.2 | StepUp Data |
|---|---|
| `stepup.reprep.api.make_inventory()` | `stepup.data.api.make_inventory()` |
| `stepup.reprep.api.zip_inventory()` | `stepup.data.api.zip_inventory()` |
| `stepup.reprep.api.sync_zenodo()` | `stepup.data.api.sync_zenodo()` |
| `stepup.reprep.inventory` | `stepup.data.inventory` |
| `stepup.reprep.pytest` | `stepup.data.pytest` |
| `stepup.reprep.make_inventory` | `stepup.data.make_inventory` |
| `srr-make-inventory` | `sd-make-inventory` |
| `srr-check-inventory` | `sd-check-inventory` |
| `srr-zip-inventory` | `sd-zip-inventory` |
| `srr-sync-zenodo` | `sd-sync-zenodo` |
| `REPREP_ZENODO_TOKEN` | `STEPUP_DATA_ZENODO_TOKEN` |

The functions are documented in the [API reference](../reference/stepup.data.api.md).

`REPREP_ZENODO_TOKEN` has no effect in StepUp Data.
Without `STEPUP_DATA_ZENODO_TOKEN`, `sync_zenodo()` only prints a warning and uploads nothing,
so rename the variable wherever it is set, e.g. in `.envrc` or in CI secrets.

## Rewritten

### `make_inventory()`

The inventory output file is now the first argument,
and the files to include in the inventory are passed with the keyword argument `paths`:

```python
# StepUp RepRep 4.2
make_inventory("a.txt", "b.txt", "inventory.jsonl")

# StepUp Data
make_inventory("inventory.jsonl", paths=["a.txt", "b.txt"])
```

A call written for StepUp RepRep 4.2 always raises an error.
The inventory must have the extension `.jsonl`.
The argument `hash_algorithm` of StepUp RepRep 4.2 is renamed to `hash_algo`.

The command changes in the same way:
the inventory output file is its only positional argument, which replaces the option `-o/--output`,
and the files to include are passed with the option `--paths`.

```bash
# StepUp RepRep 4.2
srr-make-inventory a.txt b.txt -o inventory.jsonl

# StepUp Data
sd-make-inventory inventory.jsonl --paths a.txt b.txt
```

The option `--hash` is renamed to `--hash-algo`.
The option `-i` is removed, as described [below](#dropped).

### `zip_inventory()`

The second argument is renamed from `path_zip` to `dest` and is now optional:

```python
zip_inventory("inventory.jsonl")  # writes inventory.zip
zip_inventory("inventory.jsonl", "archive/")  # writes archive/inventory.zip
zip_inventory("inventory.jsonl", "dataset.zip")  # same as in StepUp RepRep 4.2
```

The optional second argument of `sd-zip-inventory` accepts the same forms,
so it may also be a directory with a trailing slash.
The inventory must have the extension `.jsonl` and the ZIP file must have the extension `.zip`.
The files listed in the inventory are now inputs of the step,
so the ZIP file is rebuilt when one of them changes, even when the inventory stays the same.

### `sync_zenodo()`

Apart from the names of the module and of the token variable, see [Renamed](#renamed),
the existing arguments are unchanged.
The names of the files are now checked while the plan is made,
so a wrong name raises a `PathError` in `plan.py` instead of failing the step:
the configuration file must have the extension `.yaml`, `.yml`, `.json` or `.toml`,
the description `.md` or `.html`, and the inventory `.jsonl`.
A configuration file named `.zenodo.json` is rejected,
because that name belongs to the metadata that Zenodo reads when it archives a GitHub release.

### Python Modules

Code that imports the modules of StepUp Data, e.g. in tests or in other extensions,
needs the following changes besides the new module names:

- `HASH_ALGORITHMS` in `stepup.data.inventory` is renamed to `HASH_ALGOS`.
- The argument `hash_algorithm` of `compute_record()` in `stepup.data.inventory`
  and of `write_inventory()` in `stepup.data.make_inventory` is renamed to `hash_algo`.
  So is the attribute `InventoryHeader.hash_algorithm`.
- `InventoryHeader.hash_algo` and `FileRecord.digest` are `None` for an inventory without digests.
- The functions of `stepup.data.inventory` raise an `InventoryError`
  when an inventory cannot be used or when a file differs from its record.
  It is a subclass of `ValueError`, but not of `TypeError`,
  which StepUp RepRep 4.2 raised when a regular file and a symbolic link were confused.
- The modules `stepup.data.zip_inventory` and `stepup.data.check_inventory` only export `main()`.
  Use `zip_inventory()` and `check_inventory()` of `stepup.data.api` instead,
  which define steps that run the commands.
- The argument `overwrite_expected` of `run_example()` in `stepup.data.pytest` defaults to `None`,
  which follows the environment variable `STEPUP_OVERWRITE_EXPECTED`, as in StepUp Core.

## Dropped

Inventory definition files (`inventory.def`) are no longer supported.
This removes the argument `path_def` of `make_inventory()`
and the option `-i` of `sd-make-inventory`.
Their rules looked for files in places that StepUp does not track,
such as the directory listing, the git index or the database of a workflow,
so an inventory could miss files or depend on the number of parallel jobs.
Replace each rule as follows:

| Rule in `inventory.def` | Replacement in StepUp Data |
|---|---|
| `include PATTERN` | `patterns="PATTERN"`, relative to the directory of `plan.py` |
| `exclude PATTERN` | `exclude="PATTERN"` |
| `include-git` | List the files in `plan.py`, or archive the sources with `git archive` |
| `include-workflow` | List the outputs by name, or use `paths_info_out`, see [Added](#added) |

A rule without wildcards names a single file, which goes in `paths` instead of `patterns`.

[Archive a Git Repository](../tutorials/archive_git.md) explains how to use `git archive`.

For example, a definition file in the same directory as `plan.py`:

```text
include data/**
exclude data/**/*.tmp
```

becomes:

```python
make_inventory("inventory.jsonl", patterns="data/**", exclude="data/**/*.tmp")
```

Patterns now follow the rules of `glob()` in StepUp Core:
they only match static files, and a pattern that matches nothing is an error.
Files built by other steps must be listed by name, or through step info files.
See [Selecting Files](../tutorials/inventory_files.md#selecting-files) for the details.

## Added

- The argument `patterns` of `make_inventory()`
  and the option `--pattern` of `sd-make-inventory` select files with patterns.
- The argument `exclude` of `make_inventory()`
  and the option `--exclude` of `sd-make-inventory` leave out files with patterns or literal paths.
- The arguments `paths_info_inp` and `paths_info_out` of `make_inventory()`,
  and the options `--info-inp` and `--info-out` of `sd-make-inventory`,
  add the inputs or outputs listed in step info files,
  see [Files Listed in Step Info Files](../tutorials/inventory_files.md#files-listed-in-step-info-files).
- `hash_algo="none"` of `make_inventory()` and `--hash-algo none` of `sd-make-inventory`
  write an inventory without digests, which is faster for large datasets.
  Such an inventory cannot be used by `sync_zenodo()`,
  and StepUp RepRep 4.2 cannot read it.
- `check_inventory()` defines a step that checks the files listed in an inventory
  with `sd-check-inventory`.
- The argument `inp` of `zip_inventory()`, `check_inventory()` and `sync_zenodo()`
  declares files listed in the inventory that other steps build,
  so that the step waits for them instead of starting too early.
- `sd-sync-zenodo --check-md5` spells out the default, as the counterpart of `--no-check-md5`.
- `STEPUP_DATA_ZENODO_TOKEN` is registered with StepUp Core,
  so `stepup config` lists it without showing its value.

The [changelog](../changelog.md) lists all changes per release.
