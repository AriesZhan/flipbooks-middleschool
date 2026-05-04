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
content_root = root / 'content' / 'math'
geometry_pages = []
for source_path in sorted(content_root.glob('grade-*/volume-*/*/*.md')):
    if source_path.name == 'index.md' or '```geometry' not in source_path.read_text(encoding='utf-8'):
        continue
    grade_code = f'g{source_path.parents[2].name.split("-")[-1]}'
    volume_code = f'v{source_path.parents[1].name.split("-")[-1]}'
    chapter_code = f'c{int(source_path.parent.name.split("-")[0]):02d}'
    topic_code = f't{int(source_path.stem.split("-")[0]):02d}'
    geometry_pages.append(root / 'html' / 'math' / grade_code / volume_code / chapter_code / topic_code / 'index.html')
fallback_hits = 0
for html_file in (root / 'html').glob('**/*.html'):
    fallback_hits += html_file.read_text(encoding='utf-8').count('示意图生成失败，已回退为源码展示。')
geometry_svg_hits = 0
geometry_page_errors = []
for page_path in geometry_pages:
    if not page_path.exists():
        geometry_page_errors.append(f'missing-page:{page_path.relative_to(root)}')
        continue
    page_html = page_path.read_text(encoding='utf-8')
    if 'diagram-block--geometry' not in page_html:
        geometry_page_errors.append(f'missing-geometry-block:{page_path.relative_to(root)}')
    if '<svg' not in page_html:
        geometry_page_errors.append(f'missing-inline-svg:{page_path.relative_to(root)}')
    geometry_svg_hits += page_html.count('diagram-block--geometry')

print('EXPECTED_SYNTAXWARNING_COUNT=0')
print(f'ACTUAL_SYNTAXWARNING_COUNT={log_text.count("SyntaxWarning")}')
print('EXPECTED_MERMAID_ERROR_COUNT=0')
print(f'ACTUAL_MERMAID_ERROR_COUNT={len(mermaid_errors) if mermaid_errors is not None else "missing-file"}')
print('EXPECTED_MERMAID_FALLBACK_SNIPPETS=0')
print(f'ACTUAL_MERMAID_FALLBACK_SNIPPETS={fallback_hits}')
print(f'EXPECTED_GEOMETRY_PAGE_COUNT={len(geometry_pages)}')
print(f'ACTUAL_GEOMETRY_SVG_HITS={geometry_svg_hits}')
print('EXPECTED_GEOMETRY_PAGE_ERRORS=0')
print(f'ACTUAL_GEOMETRY_PAGE_ERRORS={len(geometry_page_errors)}')
print(f'BUILD_LOG_PATH={log_path.relative_to(root)}')

if 'SyntaxWarning' in log_text:
    raise SystemExit(1)
if mermaid_errors is None or mermaid_errors:
    raise SystemExit(1)
if fallback_hits:
    raise SystemExit(1)
if geometry_svg_hits < len(geometry_pages) or geometry_page_errors:
    raise SystemExit(1)
PY
