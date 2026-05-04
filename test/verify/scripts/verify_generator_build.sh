#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
LOG_PATH="$TMP_DIR/generator-build.log"
GENERATOR_PATH="$ROOT_DIR/scripts/generate_flipbooks.py"

mkdir -p "$TMP_DIR"

if [[ ! -f "$GENERATOR_PATH" ]]; then
  echo "EXPECTED_GENERATOR_PATH=$GENERATOR_PATH"
  echo "ACTUAL_GENERATOR_PATH=missing"
  exit 1
fi

echo "EXPECTED_GENERATOR_PATH=$GENERATOR_PATH"
echo "ACTUAL_GENERATOR_PATH=$GENERATOR_PATH"

python3 -W error::SyntaxWarning "$GENERATOR_PATH" >"$LOG_PATH" 2>&1

ROOT_DIR="$ROOT_DIR" LOG_PATH="$LOG_PATH" python3 <<'PY'
from __future__ import annotations

import json
import os
from pathlib import Path

root = Path(os.environ['ROOT_DIR'])
log_path = Path(os.environ['LOG_PATH'])
log_text = log_path.read_text(encoding='utf-8')
mermaid_error_path = root / 'html' / '_data' / 'mermaid-errors.json'
mermaid_errors = json.loads(mermaid_error_path.read_text(encoding='utf-8')) if mermaid_error_path.exists() else None
fallback_hits = 0
for html_file in (root / 'html').glob('**/*.html'):
    fallback_hits += html_file.read_text(encoding='utf-8').count('示意图生成失败，已回退为源码展示。')

print('EXPECTED_SYNTAXWARNING_COUNT=0')
print(f'ACTUAL_SYNTAXWARNING_COUNT={log_text.count("SyntaxWarning")}')
print('EXPECTED_MERMAID_ERROR_COUNT=0')
print(f'ACTUAL_MERMAID_ERROR_COUNT={len(mermaid_errors) if mermaid_errors is not None else "missing-file"}')
print('EXPECTED_MERMAID_FALLBACK_SNIPPETS=0')
print(f'ACTUAL_MERMAID_FALLBACK_SNIPPETS={fallback_hits}')
print(f'BUILD_LOG_PATH={log_path.relative_to(root)}')

if 'SyntaxWarning' in log_text:
    raise SystemExit(1)
if mermaid_errors is None or mermaid_errors:
    raise SystemExit(1)
if fallback_hits:
    raise SystemExit(1)
PY
