#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"

curl --silent --show-error --fail \
    "${BASE_URL}/api/entities/receipt_model" \
    | python3 -m json.tool --no-ensure-ascii
