#!/bin/bash
set -euo pipefail
cat >> /app/calc.py <<'PY'


def multiply(a, b):
    return a * b
PY
