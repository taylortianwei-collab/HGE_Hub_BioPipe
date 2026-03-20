#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
OUTPUT_DIR="${PROJECT_ROOT}/docs"
OUTPUT_FILE="${OUTPUT_DIR}/BioPipe_User_Manual.pdf"

echo "Building BioPipe User Manual..."
python3 "${SCRIPT_DIR}/generate_manual.py" --output "${OUTPUT_FILE}"
echo "Done: ${OUTPUT_FILE}"
