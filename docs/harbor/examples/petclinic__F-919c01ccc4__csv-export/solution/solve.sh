#!/bin/bash
# Reference solution for ForgeBench task petclinic__F-919c01ccc4__csv-export (generated).
# Writes the reference implementation's version of every file it changes (solution/files/ mirrors /app).
# The same change as a unified diff is in solution/reference.patch, for reading.
set -euo pipefail
cd /app
cp -R /solution/files/. /app/

echo "reference solution applied: src/main/java/org/springframework/samples/petclinic/vet/VetController.java"
