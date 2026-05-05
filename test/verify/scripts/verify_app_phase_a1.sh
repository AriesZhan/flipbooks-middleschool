#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
REPORT_PATH="$TMP_DIR/verify-app-phase-a1.json"

mkdir -p "$TMP_DIR"

ROOT_DIR="$ROOT_DIR" REPORT_PATH="$REPORT_PATH" python3 <<'PY'
from __future__ import annotations

import json
import os
from html.parser import HTMLParser
from pathlib import Path


class HeadParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.meta_theme_color = False
        self.meta_ios_capable = False
        self.meta_ios_title: str | None = None
        self.link_manifest = False
        self.link_apple_touch_icon = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = dict(attrs)
        if tag == 'meta' and attrs_map.get('name') == 'theme-color' and attrs_map.get('content') == '#0a84ff':
            self.meta_theme_color = True
        if tag == 'meta' and attrs_map.get('name') == 'apple-mobile-web-app-capable' and attrs_map.get('content') == 'yes':
            self.meta_ios_capable = True
        if tag == 'meta' and attrs_map.get('name') == 'apple-mobile-web-app-title' and attrs_map.get('content'):
            self.meta_ios_title = attrs_map.get('content')
        if tag == 'link' and attrs_map.get('rel') == 'manifest' and (attrs_map.get('href') or '').endswith('manifest.webmanifest'):
            self.link_manifest = True
        if tag == 'link' and attrs_map.get('rel') == 'apple-touch-icon' and (attrs_map.get('href') or '').endswith('apple-touch-icon.png'):
            self.link_apple_touch_icon = True


root = Path(os.environ['ROOT_DIR'])
report_path = Path(os.environ['REPORT_PATH'])
html_root = root / 'html-combined'
manifest_path = html_root / 'manifest.webmanifest'
sw_path = html_root / 'sw.js'
icon_paths = [
    html_root / '_assets' / 'icons' / 'favicon.svg',
    html_root / '_assets' / 'icons' / 'apple-touch-icon.png',
    html_root / '_assets' / 'icons' / 'icon-192.png',
    html_root / '_assets' / 'icons' / 'icon-512.png',
    html_root / '_assets' / 'icons' / 'icon-512-maskable.png',
]
required_paths = [manifest_path, sw_path, *icon_paths]
missing_required = [str(path.relative_to(root)) for path in required_paths if not path.exists()]

manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
expected_manifest = {
    'name': 'Middle School Flipbooks',
    'short_name': 'Flipbooks',
    'display': 'standalone',
    'orientation': 'portrait-primary',
    'theme_color': '#0a84ff',
    'background_color': '#ffffff',
    'start_url': './index.html',
    'scope': './',
}
manifest_errors: list[str] = []
for key, expected in expected_manifest.items():
    if manifest.get(key) != expected:
        manifest_errors.append(f'{key}:{manifest.get(key)!r}')

icons = manifest.get('icons', []) if isinstance(manifest.get('icons'), list) else []
icon_purposes = {item.get('purpose', 'any'): item.get('src') for item in icons if isinstance(item, dict)}
if icon_purposes.get('any') is None:
    manifest_errors.append('missing-any-icon')
if icon_purposes.get('maskable') is None:
    manifest_errors.append('missing-maskable-icon')

html_files = sorted(html_root.glob('**/*.html'))
page_errors: list[str] = []
for html_file in html_files:
    text = html_file.read_text(encoding='utf-8')
    parser = HeadParser()
    parser.feed(text)
    if 'data-sw-href=' not in text:
        page_errors.append(f'missing-sw-hook:{html_file.relative_to(root)}')
    if not parser.meta_theme_color:
        page_errors.append(f'missing-theme-color:{html_file.relative_to(root)}')
    if not parser.meta_ios_capable:
        page_errors.append(f'missing-ios-capable:{html_file.relative_to(root)}')
    if not parser.meta_ios_title:
        page_errors.append(f'missing-ios-title:{html_file.relative_to(root)}')
    elif html_file == html_root / 'index.html' and parser.meta_ios_title != 'Middle School Flipbooks':
        page_errors.append(f'invalid-root-ios-title:{parser.meta_ios_title!r}')
    if not parser.link_manifest:
        page_errors.append(f'missing-manifest-link:{html_file.relative_to(root)}')
    if not parser.link_apple_touch_icon:
        page_errors.append(f'missing-apple-touch-icon:{html_file.relative_to(root)}')

sw_text = sw_path.read_text(encoding='utf-8') if sw_path.exists() else ''
sw_tokens = [
    'const CACHE_NAME =',
    'const PRECACHE_URLS =',
    'self.addEventListener(\'install\'',
    'self.addEventListener(\'activate\'',
    'self.addEventListener(\'fetch\'',
    'OFFLINE_HTML',
]
sw_errors = [token for token in sw_tokens if token not in sw_text]

search_js_path = html_root / '_assets' / 'js' / 'search.js'
search_js = search_js_path.read_text(encoding='utf-8') if search_js_path.exists() else ''
search_hint_ok = '若当前处于离线状态，请先联网打开一次以完成缓存。' in search_js

report = {
    'htmlPageCount': len(html_files),
    'missingRequiredFiles': missing_required,
    'manifestErrors': manifest_errors,
    'pageErrors': page_errors,
    'serviceWorkerErrors': sw_errors,
    'searchOfflineHintOk': search_hint_ok,
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print('EXPECTED_MISSING_REQUIRED_FILES=0')
print(f'ACTUAL_MISSING_REQUIRED_FILES={len(missing_required)}')
print('EXPECTED_MANIFEST_ERRORS=0')
print(f'ACTUAL_MANIFEST_ERRORS={len(manifest_errors)}')
print('EXPECTED_PAGE_PWA_ERRORS=0')
print(f'ACTUAL_PAGE_PWA_ERRORS={len(page_errors)}')
print('EXPECTED_SERVICE_WORKER_ERRORS=0')
print(f'ACTUAL_SERVICE_WORKER_ERRORS={len(sw_errors)}')
print('EXPECTED_SEARCH_OFFLINE_HINT=True')
print(f'ACTUAL_SEARCH_OFFLINE_HINT={search_hint_ok}')
print(f'ACTUAL_HTML_PAGE_COUNT={len(html_files)}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if missing_required or manifest_errors or page_errors or sw_errors or not search_hint_ok:
    raise SystemExit(1)
PY
