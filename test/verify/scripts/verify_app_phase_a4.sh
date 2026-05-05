#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
REPORT_PATH="$TMP_DIR/verify-app-phase-a4.json"
PREPARE_LOG_PATH="$TMP_DIR/prepare-app-bundle-a4.log"

mkdir -p "$TMP_DIR"

python3 "$ROOT_DIR/scripts/prepare_app_bundle.py" >"$PREPARE_LOG_PATH" 2>&1

ROOT_DIR="$ROOT_DIR" REPORT_PATH="$REPORT_PATH" PREPARE_LOG_PATH="$PREPARE_LOG_PATH" python3 <<'PY'
from __future__ import annotations

import json
import os
from pathlib import Path


root = Path(os.environ['ROOT_DIR'])
report_path = Path(os.environ['REPORT_PATH'])
prepare_log_path = Path(os.environ['PREPARE_LOG_PATH'])
html_root = root / 'html-combined'

content_version_path = html_root / '_data' / 'content-version.json'
content_update_path = html_root / '_data' / 'content-update.json'
bundle_path = html_root / '_data' / 'app-bundle.json'
app_shell_config_path = root / 'app-shell' / 'content-update.config.json'

content_version = json.loads(content_version_path.read_text(encoding='utf-8')) if content_version_path.exists() else {}
content_update = json.loads(content_update_path.read_text(encoding='utf-8')) if content_update_path.exists() else {}
bundle = json.loads(bundle_path.read_text(encoding='utf-8')) if bundle_path.exists() else {}
app_shell_config = json.loads(app_shell_config_path.read_text(encoding='utf-8')) if app_shell_config_path.exists() else {}

version_errors: list[str] = []
if len(str(content_version.get('version', ''))) != 12:
    version_errors.append('invalid-version-length')
for key in ['contentDigest', 'bundleDigest', 'contentFileCount', 'bundleFileCount', 'entryHtml', 'appBundleMeta']:
    if key not in content_version:
        version_errors.append(f'missing-version-key:{key}')

update_errors: list[str] = []
if content_update.get('currentVersion') != content_version.get('version'):
    update_errors.append('version-mismatch')
remote = content_update.get('remote', {}) if isinstance(content_update.get('remote'), dict) else {}
package = content_update.get('package', {}) if isinstance(content_update.get('package'), dict) else {}
storage = content_update.get('storage', {}) if isinstance(content_update.get('storage'), dict) else {}
rollback = content_update.get('rollback', {}) if isinstance(content_update.get('rollback'), dict) else {}
if remote.get('enabled') is not False:
    update_errors.append('remote-enabled-should-default-false')
for key in ['manifestUrl', 'packageBaseUrl', 'timeoutMs']:
    if key not in remote:
        update_errors.append(f'missing-remote-key:{key}')
for key in ['entryHtml', 'integrityAlgorithm', 'bundleDigest', 'fileCount', 'precacheCount']:
    if key not in package:
        update_errors.append(f'missing-package-key:{key}')
for key in ['activePointer', 'stagingDir', 'versionsDir', 'retainVersions']:
    if key not in storage:
        update_errors.append(f'missing-storage-key:{key}')
if rollback.get('fallbackVersion') != content_version.get('version'):
    update_errors.append('rollback-version-mismatch')

bundle_errors: list[str] = []
for key in ['contentVersionFile', 'contentUpdateFile']:
    if key not in bundle:
        bundle_errors.append(f'missing-bundle-key:{key}')
if bundle.get('contentVersionFile') != '_data/content-version.json':
    bundle_errors.append(f'contentVersionFile:{bundle.get("contentVersionFile")!r}')
if bundle.get('contentUpdateFile') != '_data/content-update.json':
    bundle_errors.append(f'contentUpdateFile:{bundle.get("contentUpdateFile")!r}')
whitelist_files = set(bundle.get('resourceWhitelist', {}).get('files', [])) if isinstance(bundle.get('resourceWhitelist'), dict) else set()
for required in ['_data/content-version.json', '_data/content-update.json']:
    if required not in whitelist_files:
        bundle_errors.append(f'missing-whitelist-file:{required}')

app_shell_errors: list[str] = []
expected_app_shell = {
    'embeddedVersionFile': '../html-combined/_data/content-version.json',
    'embeddedUpdateFile': '../html-combined/_data/content-update.json',
    'activeBundlePointer': 'content-bundles/active.json',
    'versionsDir': 'content-bundles/versions',
    'stagingDir': 'content-bundles/staging',
    'remoteManifestUrl': '',
    'integrityAlgorithm': 'sha256',
    'retainVersions': 1,
    'fallbackToEmbedded': True,
}
for key, expected in expected_app_shell.items():
    if app_shell_config.get(key) != expected:
        app_shell_errors.append(f'{key}:{app_shell_config.get(key)!r}')

prepare_log = prepare_log_path.read_text(encoding='utf-8')
prepare_log_errors = []
for token in ['CONTENT_VERSION=', 'APP_MISSING_REQUIRED_COUNT=0']:
    if token not in prepare_log:
        prepare_log_errors.append(token)

report = {
    'versionErrors': version_errors,
    'updateErrors': update_errors,
    'bundleErrors': bundle_errors,
    'appShellErrors': app_shell_errors,
    'prepareLogErrors': prepare_log_errors,
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print('EXPECTED_VERSION_ERRORS=0')
print(f'ACTUAL_VERSION_ERRORS={len(version_errors)}')
print('EXPECTED_UPDATE_ERRORS=0')
print(f'ACTUAL_UPDATE_ERRORS={len(update_errors)}')
print('EXPECTED_BUNDLE_ERRORS=0')
print(f'ACTUAL_BUNDLE_ERRORS={len(bundle_errors)}')
print('EXPECTED_APP_SHELL_ERRORS=0')
print(f'ACTUAL_APP_SHELL_ERRORS={len(app_shell_errors)}')
print('EXPECTED_PREPARE_LOG_ERRORS=0')
print(f'ACTUAL_PREPARE_LOG_ERRORS={len(prepare_log_errors)}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if version_errors or update_errors or bundle_errors or app_shell_errors or prepare_log_errors:
    raise SystemExit(1)
PY
