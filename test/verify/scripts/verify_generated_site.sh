#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
REPORT_PATH="$TMP_DIR/verify-generated-site.json"

mkdir -p "$TMP_DIR"

ROOT_DIR="$ROOT_DIR" REPORT_PATH="$REPORT_PATH" python3 <<'PY'
from __future__ import annotations

import json
import os
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse


class AssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = dict(attrs)
        if tag == 'a' and attrs_map.get('href'):
            self.refs.append(('href', attrs_map['href']))
        if tag in {'img', 'script'} and attrs_map.get('src'):
            self.refs.append(('src', attrs_map['src']))
        if tag == 'link' and attrs_map.get('href'):
            self.refs.append(('href', attrs_map['href']))


root = Path(os.environ['ROOT_DIR'])
report_path = Path(os.environ['REPORT_PATH'])
html_root = root / 'html'
content_root = root / 'content' / 'math'

grade_dirs = sorted(path for path in content_root.glob('grade-*') if path.is_dir())
volume_dirs = sorted(path for path in content_root.glob('grade-*/volume-*') if path.is_dir())
chapter_dirs = sorted(
    path
    for path in content_root.glob('grade-*/volume-*/*')
    if path.is_dir() and re.match(r'\d+-', path.name)
)
topic_files = sorted(
    path
    for path in content_root.glob('grade-*/volume-*/*/*.md')
    if path.name != 'index.md'
)
expected_html_count = 3 + len(grade_dirs) + len(volume_dirs) + len(chapter_dirs) * 2 + len(topic_files)
actual_html_files = sorted(html_root.glob('**/*.html'))

required_paths = [
    html_root / 'index.html',
    html_root / 'math' / 'index.html',
    html_root / 'math' / 'search.html',
    html_root / '_data' / 'manifest.json',
    html_root / '_data' / 'search-core.json',
    html_root / 'sitemap.xml',
    html_root / '_assets' / 'css' / 'main.css',
    html_root / '_assets' / 'js' / 'site.js',
    html_root / '_assets' / 'js' / 'reader.js',
    html_root / '_assets' / 'js' / 'search.js',
]
missing_required = [str(path.relative_to(root)) for path in required_paths if not path.exists()]

broken_refs: list[dict[str, str]] = []
checked_refs = 0

for html_file in actual_html_files:
    parser = AssetParser()
    parser.feed(html_file.read_text(encoding='utf-8'))
    for attr, ref in parser.refs:
        if not ref or ref.startswith(('#', 'http://', 'https://', 'mailto:', 'javascript:', 'data:')):
            continue
        parsed = urlparse(ref)
        candidate = unquote(parsed.path)
        if not candidate:
            continue
        checked_refs += 1
        if candidate.startswith('/'):
            target = html_root / candidate.lstrip('/')
        else:
            target = (html_file.parent / candidate).resolve()
        if not target.exists():
            broken_refs.append(
                {
                    'file': str(html_file.relative_to(root)),
                    'attribute': attr,
                    'reference': ref,
                    'resolvedTarget': str(target.relative_to(root)) if target.is_relative_to(root) else str(target),
                }
            )

report = {
    'expectedHtmlCount': expected_html_count,
    'actualHtmlCount': len(actual_html_files),
    'checkedReferenceCount': checked_refs,
    'missingRequiredFiles': missing_required,
    'brokenReferences': broken_refs,
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print(f'EXPECTED_HTML_COUNT={expected_html_count}')
print(f'ACTUAL_HTML_COUNT={len(actual_html_files)}')
print(f'EXPECTED_REQUIRED_FILES=0 missing')
print(f'ACTUAL_MISSING_REQUIRED_FILES={len(missing_required)}')
print(f'EXPECTED_BROKEN_REFERENCES=0')
print(f'ACTUAL_BROKEN_REFERENCES={len(broken_refs)}')
print(f'ACTUAL_CHECKED_REFERENCES={checked_refs}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if len(actual_html_files) != expected_html_count or missing_required or broken_refs:
    raise SystemExit(1)
PY
