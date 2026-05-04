#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
REPORT_PATH="$TMP_DIR/verify-interactive-markdown.json"

mkdir -p "$TMP_DIR"

ROOT_DIR="$ROOT_DIR" REPORT_PATH="$REPORT_PATH" python3 <<'PY'
from __future__ import annotations

import json
import os
import re
from pathlib import Path

root = Path(os.environ['ROOT_DIR'])
report_path = Path(os.environ['REPORT_PATH'])
targets = [
    root / 'content/math/grade-7/volume-1/01-有理数/02-数轴.md',
    root / 'content/math/grade-7/volume-1/03-一元一次方程/03-一元一次方程的基本解法.md',
]
pattern = re.compile(r'<!--FLIPBOOK_INTERACTIVE\s*(\{.*?\})\s*FLIPBOOK_INTERACTIVE-->', re.S)
errors: list[str] = []
payloads: list[dict] = []

for path in targets:
    text = path.read_text(encoding='utf-8')
    match = pattern.search(text)
    if not match:
        errors.append(f'missing-block:{path.relative_to(root)}')
        continue
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        errors.append(f'invalid-json:{path.relative_to(root)}:{exc.msg}')
        continue
    required = ['id', 'type', 'prompt', 'steps', 'hint', 'answerPrompt', 'acceptedAnswers', 'keywords']
    missing = [field for field in required if field not in payload]
    if missing:
        errors.append(f'missing-fields:{path.relative_to(root)}:{"|".join(missing)}')
        continue
    payloads.append({
        'path': str(path.relative_to(root)),
        'id': payload['id'],
        'stepCount': len(payload['steps']),
        'acceptedAnswerCount': len(payload['acceptedAnswers']),
        'keywordCount': len(payload['keywords']),
    })

report = {
    'expectedTargetCount': len(targets),
    'actualPayloadCount': len(payloads),
    'payloads': payloads,
    'errors': errors,
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print(f'EXPECTED_INTERACTIVE_MARKDOWN_COUNT={len(targets)}')
print(f'ACTUAL_INTERACTIVE_MARKDOWN_COUNT={len(payloads)}')
print('EXPECTED_INTERACTIVE_MARKDOWN_ERRORS=0')
print(f'ACTUAL_INTERACTIVE_MARKDOWN_ERRORS={len(errors)}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if len(payloads) != len(targets) or errors:
    raise SystemExit(1)
PY
