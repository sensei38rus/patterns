#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
NOMENCLATURE_NAME="${1:-Сахар}"
NOMENCLATURE_CODE="${2:-}"

if [[ -z "${NOMENCLATURE_CODE}" ]]; then
    NOMENCLATURE_CODE="$(
        curl --silent --show-error --fail \
            "${BASE_URL}/api/entities/nomenclature_model" \
            | python3 -c '
import json
import sys

name = sys.argv[1]
items = json.load(sys.stdin)
match = next((item for item in items if item["name"] == name), None)
print("" if match is None else match["unique_code"])
' "${NOMENCLATURE_NAME}"
    )"
fi

if [[ -z "${NOMENCLATURE_CODE}" ]]; then
    echo "Номенклатура '${NOMENCLATURE_NAME}' не найдена" >&2
    exit 1
fi

RESPONSE_FILE="$(mktemp)"
trap 'rm -f "${RESPONSE_FILE}"' EXIT

HTTP_CODE="$(
    curl --silent --show-error \
        --output "${RESPONSE_FILE}" \
        --write-out "%{http_code}" \
        --request DELETE \
        "${BASE_URL}/api/entities/nomenclature_model/${NOMENCLATURE_CODE}"
)"

echo "DELETE /api/entities/nomenclature_model/${NOMENCLATURE_CODE}: HTTP ${HTTP_CODE}"
if [[ "${HTTP_CODE}" != "204" ]]; then
    cat "${RESPONSE_FILE}"
    exit 1
fi
