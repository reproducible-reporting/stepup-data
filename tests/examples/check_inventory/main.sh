#!/usr/bin/env -S bash -x
source ../example.rc

# Create a dataset and its inventory outside the workflow.
echo "aaa" > data.txt
sd-make-inventory inventory.jsonl --paths data.txt

# Run the example
sb -w -j 1 & # > current_stdout.txt &
PID=$!

# Get the graph after completion of the pending steps.
stepup wait
stepup graph current_graph
[[ ! -f .stepup/fail.log ]] || exit 1

# Damage the file without changing its size.
# Only the check runs again, because the inventory is unchanged, and it fails.
echo "bbb" > data.txt
stepup wait -u data.txt
stepup rebuild
stepup wait
grep -q "File digest mismatch: data.txt" .stepup/fail.log

# Restore the file, after which the check passes again.
echo "aaa" > data.txt
stepup wait -u data.txt
stepup rebuild
stepup wait
grep -q "SUCCESS.*sd-check-inventory" .stepup/success.log
stepup join

# Wait for background processes, if any.
set +e; wait $PID; RETURNCODE=$?; set -e
[[ "${RETURNCODE}" -eq 0 ]] || exit 1

# Check files that are expected to be present and/or missing.
[[ -f plan.py ]] || exit 1
[[ -f data.txt ]] || exit 1
[[ -f inventory.jsonl ]] || exit 1
