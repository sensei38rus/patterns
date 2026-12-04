#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NOMENCLATURE_NAME="${1:-Сахар}"

echo "1. Список рецептов до удаления номенклатуры"
"${SCRIPT_DIR}/get_receipts.sh"

echo
echo "2. Удаление номенклатуры '${NOMENCLATURE_NAME}'"
"${SCRIPT_DIR}/delete_nomenclature.sh" "${NOMENCLATURE_NAME}"

echo
echo "3. Список рецептов после удаления номенклатуры"
"${SCRIPT_DIR}/get_receipts.sh"
