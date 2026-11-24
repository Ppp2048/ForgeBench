#!/bin/bash
# Reference solution for ForgeBench task fastapi-template__F-3baa275665__list-filter (generated).
# Writes the reference implementation's version of every file it changes (solution/files/ mirrors /app).
# The same change as a unified diff is in solution/reference.patch, for reading.
set -euo pipefail
cd /app
cp -R /solution/files/. /app/

echo "reference solution applied: backend/app/api/routes/items.py"
