#!/bin/bash
# ForgeBench verifier for task petclinic__F-919c01ccc4__csv-export (generated; do not edit by hand).
#
# Reward 1 only if every required test passes: the task's feature tests and every test of the repository that
# passed on the reference solution (regression tests). Anything unexpected (no /app, a broken build, a crash of
# this script or of the grader) leaves the reward at 0 and is explained in /logs/verifier/forgebench/.
#
# Protection against manipulation: this runs in Harbor's separate verifier environment. The agent never sees
# /tests, and the repository's own test directories (src/test) are restored from the starting commit
# before grading, so edits the agent made to tests are discarded.
set -uo pipefail

V=/logs/verifier
O=$V/forgebench
mkdir -p "$O/junit"
echo 0 > "$V/reward.txt"                      # fail-safe default

fail() {
  echo "forgebench verifier: $1" | tee -a "$O/verifier-error.txt"
  echo 0 > "$V/reward.txt"
  exit 0
}
trap 'fail "unexpected error at line $LINENO"' ERR

[ -d /app ] || fail "the agent's /app was not collected as an artifact"
cd /app

# 1. Protected paths come from the starting commit, never from the agent.
for root in src/test; do
  rm -rf "/app/$root"
  if [ -e "/tests/forgebench/base/$root" ]; then
    mkdir -p "$(dirname "/app/$root")"
    cp -a "/tests/forgebench/base/$root" "/app/$root"
  fi
done
for stale in target; do rm -rf "/app/$stale"; done

# 2. The task's feature tests.
cp -a /tests/forgebench/feature/. /app/

# 3. The full suite (feature + regression), exactly as ForgeBench validated it.
trap - ERR
timeout 1500 bash -c 'mkdir -p /logs/verifier/forgebench/junit && cd /app && chmod +x mvnw && ./mvnw -B -ntp -o -Djacoco.skip=true -Dmaven.gitcommitid.skip=true -Dtest='"'"'!MySqlIntegrationTests,!PostgresIntegrationTests'"'"' -Dsurefire.failIfNoSpecifiedTests=false test; ec=$?; cp target/surefire-reports/TEST-*.xml /logs/verifier/forgebench/junit/ 2>/dev/null; exit $ec' > "$O/test-output.txt" 2>&1
echo $? > "$O/suite-exit-code.txt"
trap 'fail "unexpected error at line $LINENO"' ERR

# 4. Grade from the JUnit reports; the grader writes reward.txt and forgebench/result.json.
java /tests/forgebench/Evaluate.java /tests/forgebench/expected.tsv "$O/junit" "$V" || fail "the grader failed"
cat "$O/summary.txt" 2>/dev/null || true
