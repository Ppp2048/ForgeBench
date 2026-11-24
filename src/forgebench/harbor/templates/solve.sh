#!/bin/bash
# Reference solution for ForgeBench task @@TASK_ID@@ (generated).
# Writes the reference implementation's version of every file it changes (solution/files/ mirrors /app).
# The same change as a unified diff is in solution/reference.patch, for reading.
set -euo pipefail
cd /app
cp -R /solution/files/. /app/
@@DELETES@@
echo "reference solution applied: @@FILES@@"
