#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
REPORT_PATH="$TMP_DIR/verify-app-phase-a2.json"
PREPARE_LOG_PATH="$TMP_DIR/prepare-app-bundle.log"
PREPARE_SCRIPT="$ROOT_DIR/scripts/prepare_app_bundle.py"

mkdir -p "$TMP_DIR"

python3 "$PREPARE_SCRIPT" >"$PREPARE_LOG_PATH" 2>&1

ROOT_DIR="$ROOT_DIR" REPORT_PATH="$REPORT_PATH" PREPARE_LOG_PATH="$PREPARE_LOG_PATH" python3 <<'PY'
from __future__ import annotations

import json
import os
from pathlib import Path


root = Path(os.environ['ROOT_DIR'])
report_path = Path(os.environ['REPORT_PATH'])
prepare_log_path = Path(os.environ['PREPARE_LOG_PATH'])
html_root = root / 'html-combined'
bundle_path = html_root / '_data' / 'app-bundle.json'
prepare_script = root / 'scripts' / 'prepare_app_bundle.py'

bundle = json.loads(bundle_path.read_text(encoding='utf-8')) if bundle_path.exists() else {}
expected_scalars = {
    'schemaVersion': 1,
    'appShellDir': 'app-shell',
    'entryHtml': 'index.html',
    'entryRoute': '/index.html',
    'contentHome': 'index.html',
    'searchPage': 'index.html',
    'webManifest': 'manifest.webmanifest',
    'serviceWorker': 'sw.js',
}
bundle_errors: list[str] = []
for key, expected in expected_scalars.items():
    if bundle.get(key) != expected:
        bundle_errors.append(f'{key}:{bundle.get(key)!r}')

asset_roots = bundle.get('assetRoots', []) if isinstance(bundle.get('assetRoots'), list) else []
if asset_roots != ['_assets', '_data', 'english', 'math']:
    bundle_errors.append(f'assetRoots:{asset_roots!r}')

whitelist = bundle.get('resourceWhitelist', {}) if isinstance(bundle.get('resourceWhitelist'), dict) else {}
files = whitelist.get('files', []) if isinstance(whitelist.get('files'), list) else []
prefixes = whitelist.get('prefixes', []) if isinstance(whitelist.get('prefixes'), list) else []
required_files = {
    'index.html',
    'math/index.html',
    'math/search.html',
    'english/index.html',
    'english/search.html',
    'manifest.webmanifest',
    'sw.js',
    'sitemap.xml',
    '_data/app-bundle.json',
    '_data/content-version.json',
    '_data/content-update.json',
}
missing_whitelist_files = sorted(required_files - set(files))
missing_whitelist_prefixes = sorted({'_assets/', '_data/', 'english/', 'math/'} - set(prefixes))

routes = bundle.get('routes', []) if isinstance(bundle.get('routes'), list) else []
precache_paths = bundle.get('precachePaths', []) if isinstance(bundle.get('precachePaths'), list) else []
missing_materialized_files = [path for path in files if not (html_root / path).exists()]
prepare_log = prepare_log_path.read_text(encoding='utf-8')
prepare_tokens = [
    'APP_ENTRY_HTML=index.html',
    'APP_WEB_MANIFEST=manifest.webmanifest',
    'APP_SERVICE_WORKER=sw.js',
    'APP_MISSING_REQUIRED_COUNT=0',
]
prepare_log_errors = [token for token in prepare_tokens if token not in prepare_log]

report = {
    'prepareScriptExists': prepare_script.exists(),
    'bundleExists': bundle_path.exists(),
    'bundleErrors': bundle_errors,
    'missingWhitelistFiles': missing_whitelist_files,
    'missingWhitelistPrefixes': missing_whitelist_prefixes,
    'missingMaterializedFiles': missing_materialized_files,
    'routeCount': len(routes),
    'precacheCount': len(precache_paths),
    'prepareLogErrors': prepare_log_errors,
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print('EXPECTED_PREPARE_SCRIPT_EXISTS=True')
print(f'ACTUAL_PREPARE_SCRIPT_EXISTS={prepare_script.exists()}')
print('EXPECTED_BUNDLE_EXISTS=True')
print(f'ACTUAL_BUNDLE_EXISTS={bundle_path.exists()}')
print('EXPECTED_BUNDLE_ERRORS=0')
print(f'ACTUAL_BUNDLE_ERRORS={len(bundle_errors)}')
print('EXPECTED_MISSING_WHITELIST_FILES=0')
print(f'ACTUAL_MISSING_WHITELIST_FILES={len(missing_whitelist_files)}')
print('EXPECTED_MISSING_WHITELIST_PREFIXES=0')
print(f'ACTUAL_MISSING_WHITELIST_PREFIXES={len(missing_whitelist_prefixes)}')
print('EXPECTED_MISSING_MATERIALIZED_FILES=0')
print(f'ACTUAL_MISSING_MATERIALIZED_FILES={len(missing_materialized_files)}')
print('EXPECTED_PREPARE_LOG_ERRORS=0')
print(f'ACTUAL_PREPARE_LOG_ERRORS={len(prepare_log_errors)}')
print(f'ACTUAL_ROUTE_COUNT={len(routes)}')
print(f'ACTUAL_PRECACHE_COUNT={len(precache_paths)}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if (
    not prepare_script.exists()
    or not bundle_path.exists()
    or bundle_errors
    or missing_whitelist_files
    or missing_whitelist_prefixes
    or missing_materialized_files
    or prepare_log_errors
):
    raise SystemExit(1)
PY
