<!--
SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
SPDX-License-Identifier: LGPL-3.0-or-later
-->

# Test Structure

The test suite uses the test infrastructure of StepUp Core.
[Testing an Extension](https://reproducible-reporting.github.io/stepup-core/extending/testing/)
describes it completely,
including how to write an integration example and how to regenerate its expected outputs.
With a checkout of StepUp Core next to this repository,
the same page is `../stepup-core/docs/extending/testing.md`,
relative to the root of this repository.
This file only adds what is specific to StepUp Data.

## Integration Examples

`tests/test_examples.py` calls `run_example()` of `stepup.data.pytest`,
not the one of StepUp Core.
It adds a rule for inventories, which masks their permission bits where files have none,
and it checks that all files listed in an inventory `reproducibility_*inventory.jsonl`
of an example have the same size and digest.
