#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
REPORT_PATH="$TMP_DIR/verify-app-phase-a0.json"

mkdir -p "$TMP_DIR"

ROOT_DIR="$ROOT_DIR" REPORT_PATH="$REPORT_PATH" python3 <<'PY'
from __future__ import annotations

import json
import os
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse


class RefParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = dict(attrs)
        if tag == 'a' and attrs_map.get('href'):
            self.refs.append(attrs_map['href'])
        if tag in {'script', 'img'} and attrs_map.get('src'):
            self.refs.append(attrs_map['src'])
        if tag == 'link' and attrs_map.get('href'):
            self.refs.append(attrs_map['href'])


root = Path(os.environ['ROOT_DIR'])
report_path = Path(os.environ['REPORT_PATH'])
html_root = root / 'html'

expected_root_dirs = ['content', 'scripts', 'html']
actual_root_dirs = [name for name in expected_root_dirs if (root / name).exists()]
expected_html_dirs = ['_assets', '_data', 'math']
actual_html_dirs = [name for name in expected_html_dirs if (html_root / name).exists()]

html_files = sorted(html_root.glob('**/*.html'))
out_of_bundle_refs: list[str] = []
bundle_refs_checked = 0
for html_file in html_files:
    parser = RefParser()
    parser.feed(html_file.read_text(encoding='utf-8'))
    for ref in parser.refs:
        if not ref or ref.startswith('#') or ref.startswith('mailto:') or ref.startswith('tel:'):
            continue
        parsed = urlparse(ref)
        if parsed.scheme or parsed.netloc:
            continue
        target = parsed.path.split('#', 1)[0].split('?', 1)[0]
        if not target:
            continue
        resolved = (html_file.parent / target).resolve()
        bundle_refs_checked += 1
        if html_root.resolve() not in resolved.parents and resolved != html_root.resolve():
            out_of_bundle_refs.append(f'{html_file.relative_to(root)} -> {ref}')

report = {
    'expectedRootDirs': expected_root_dirs,
    'actualRootDirs': actual_root_dirs,
    'expectedHtmlDirs': expected_html_dirs,
    'actualHtmlDirs': actual_html_dirs,
    'htmlFileCount': len(html_files),
    'bundleRefsChecked': bundle_refs_checked,
    'outOfBundleRefs': out_of_bundle_refs,
    'reservedAppShellDir': 'app-shell',
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print('EXPECTED_ROOT_DIRS=' + ','.join(expected_root_dirs))
print('ACTUAL_ROOT_DIRS=' + ','.join(actual_root_dirs))
print('EXPECTED_HTML_DIRS=' + ','.join(expected_html_dirs))
print('ACTUAL_HTML_DIRS=' + ','.join(actual_html_dirs))
print('EXPECTED_OUT_OF_BUNDLE_REFS=0')
print(f'ACTUAL_OUT_OF_BUNDLE_REFS={len(out_of_bundle_refs)}')
print(f'ACTUAL_HTML_FILE_COUNT={len(html_files)}')
print(f'ACTUAL_BUNDLE_REFS_CHECKED={bundle_refs_checked}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if actual_root_dirs != expected_root_dirs:
    raise SystemExit(1)
if actual_html_dirs != expected_html_dirs:
    raise SystemExit(1)
if out_of_bundle_refs:
    raise SystemExit(1)
PY
