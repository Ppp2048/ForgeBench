#!/bin/bash
# ForgeBench India Track 1 verifier for @@TASK_ID@@.
# Leave the reward file absent on infrastructure failure.
set -euo pipefail

V=/logs/verifier
O=$V/forgebench
mkdir -p "$O/junit"
trap 'echo "verifier failed at line $LINENO" | tee -a "$O/verifier-error.txt" >&2' ERR

cd /app
for root in @@TEST_ROOTS@@; do
  rm -rf "/app/$root"
  mkdir -p "$(dirname "/app/$root")"
  cp -a "/tests/forgebench/base/$root" "/app/$root"
done
cp -a /tests/forgebench/feature/. /app/

suite_exit=0
timeout @@SUITE_TIMEOUT@@ bash -c @@SUITE_COMMAND@@ > "$O/test-output.txt" 2>&1 || suite_exit=$?
echo "$suite_exit" > "$O/suite-exit-code.txt"
@@GRADER@@ /tests "$O/junit" "$V"
cat "$O/summary.txt"
