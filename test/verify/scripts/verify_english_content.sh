#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
ENGLISH_DIR="$ROOT_DIR/content/english"
FILE_LIST="$TMP_DIR/english-content-files.txt"

mkdir -p "$TMP_DIR"

ROOT_DIR="$ROOT_DIR" ENGLISH_DIR="$ENGLISH_DIR" FILE_LIST="$FILE_LIST" python3 <<'PY'
from __future__ import annotations

import os
from pathlib import Path

root = Path(os.environ['ROOT_DIR'])
english_dir = Path(os.environ['ENGLISH_DIR'])
file_list = Path(os.environ['FILE_LIST'])

expected_paths = [
    english_dir / 'index.md',
    english_dir / 'pep-junior-english-flipbooks.md',
    english_dir / 'grade-7' / 'index.md',
    english_dir / 'grade-7' / 'volume-1' / '02-自我介绍与身份信息' / 'index.md',
    english_dir / 'grade-7' / 'volume-2' / '12-周末活动与过去经历' / '04-阅读写作与文化意识.md',
    english_dir / 'grade-8' / 'volume-1' / '10-条件状语从句入门' / '03-核心语法与语言规则.md',
    english_dir / 'grade-8' / 'volume-2' / '08-现在完成时与阅读体验' / 'index.md',
    english_dir / 'grade-9' / 'volume-1' / '05-中国制造与被动语态' / '02-重点句型与交际功能.md',
    english_dir / 'grade-9' / 'volume-2' / '07-毕业回忆与未来展望' / 'index.md',
]

all_md = sorted(english_dir.glob('**/*.md'))
grade_indexes = sorted(english_dir.glob('grade-*/index.md'))
volume_indexes = sorted(english_dir.glob('grade-*/volume-*/index.md'))
chapter_indexes = sorted(
    path for path in english_dir.glob('grade-*/volume-*/*/index.md')
    if path.parent.name != 'volume-1' and path.parent.name != 'volume-2'
)
topic_files = [
    path for path in all_md
    if path.name != 'index.md' and path.name != 'pep-junior-english-flipbooks.md'
    and path.parent.name not in {'english', 'grade-7', 'grade-8', 'grade-9', 'volume-1', 'volume-2'}
]

file_list.write_text('\n'.join(str(path.relative_to(root)) for path in all_md) + '\n', encoding='utf-8')

missing = [path for path in expected_paths if not path.exists()]
empty = [path for path in all_md if not path.read_text(encoding='utf-8').strip()]

print(f'EXPECTED_ENGLISH_ROOT={english_dir.relative_to(root)}')
print(f'ACTUAL_ENGLISH_ROOT={(english_dir.relative_to(root) if english_dir.exists() else "missing")}')
print('EXPECTED_GRADE_INDEX_COUNT=3')
print(f'ACTUAL_GRADE_INDEX_COUNT={len(grade_indexes)}')
print('EXPECTED_VOLUME_INDEX_COUNT=6')
print(f'ACTUAL_VOLUME_INDEX_COUNT={len(volume_indexes)}')
print('EXPECTED_CHAPTER_INDEX_COUNT=56')
print(f'ACTUAL_CHAPTER_INDEX_COUNT={len(chapter_indexes)}')
print('EXPECTED_TOPIC_FILE_COUNT=224')
print(f'ACTUAL_TOPIC_FILE_COUNT={len(topic_files)}')
print('EXPECTED_TOTAL_MARKDOWN_COUNT=291')
print(f'ACTUAL_TOTAL_MARKDOWN_COUNT={len(all_md)}')
print('EXPECTED_MISSING_PATH_COUNT=0')
print(f'ACTUAL_MISSING_PATH_COUNT={len(missing)}')
print('EXPECTED_EMPTY_FILE_COUNT=0')
print(f'ACTUAL_EMPTY_FILE_COUNT={len(empty)}')
print(f'FILE_LIST_PATH={file_list.relative_to(root)}')

if missing:
    for path in missing:
        print(f'MISSING_PATH={path.relative_to(root)}')
    raise SystemExit(1)

if empty:
    for path in empty:
        print(f'EMPTY_FILE={path.relative_to(root)}')
    raise SystemExit(1)

if len(grade_indexes) != 3 or len(volume_indexes) != 6 or len(chapter_indexes) != 56:
    raise SystemExit(1)
if len(topic_files) != 224 or len(all_md) != 291:
    raise SystemExit(1)
PY
