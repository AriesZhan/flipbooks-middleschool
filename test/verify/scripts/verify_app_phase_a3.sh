#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TMP_DIR="$ROOT_DIR/test/tmp"
REPORT_PATH="$TMP_DIR/verify-app-phase-a3.json"
ANDROID_SYNC_LOG="$TMP_DIR/app-shell-sync-android.log"
IOS_COPY_LOG="$TMP_DIR/app-shell-copy-ios.log"
ANDROID_DOCTOR_LOG="$TMP_DIR/app-shell-doctor-android.log"
IOS_DOCTOR_LOG="$TMP_DIR/app-shell-doctor-ios.log"

mkdir -p "$TMP_DIR"

cd "$ROOT_DIR/app-shell"
npm run sync:android >"$ANDROID_SYNC_LOG" 2>&1
npm run copy:ios >"$IOS_COPY_LOG" 2>&1
npm run doctor:android >"$ANDROID_DOCTOR_LOG" 2>&1
npm run doctor:ios >"$IOS_DOCTOR_LOG" 2>&1

ROOT_DIR="$ROOT_DIR" REPORT_PATH="$REPORT_PATH" ANDROID_SYNC_LOG="$ANDROID_SYNC_LOG" IOS_COPY_LOG="$IOS_COPY_LOG" ANDROID_DOCTOR_LOG="$ANDROID_DOCTOR_LOG" IOS_DOCTOR_LOG="$IOS_DOCTOR_LOG" python3 <<'PY'
from __future__ import annotations

import json
import os
from pathlib import Path


root = Path(os.environ['ROOT_DIR'])
report_path = Path(os.environ['REPORT_PATH'])
app_shell = root / 'app-shell'
android_sync_log = Path(os.environ['ANDROID_SYNC_LOG']).read_text(encoding='utf-8')
ios_copy_log = Path(os.environ['IOS_COPY_LOG']).read_text(encoding='utf-8')
android_doctor_log = Path(os.environ['ANDROID_DOCTOR_LOG']).read_text(encoding='utf-8')
ios_doctor_log = Path(os.environ['IOS_DOCTOR_LOG']).read_text(encoding='utf-8')

package_json = json.loads((app_shell / 'package.json').read_text(encoding='utf-8'))
config = json.loads((app_shell / 'capacitor.config.json').read_text(encoding='utf-8'))

required_paths = [
    app_shell / 'package.json',
    app_shell / 'package-lock.json',
    app_shell / 'capacitor.config.json',
    app_shell / 'resources' / 'icon.png',
    app_shell / 'resources' / 'icon-only.png',
    app_shell / 'resources' / 'splash.png',
    app_shell / 'android',
    app_shell / 'ios',
    app_shell / 'android' / 'app' / 'src' / 'main' / 'assets' / 'public' / 'index.html',
    app_shell / 'android' / 'app' / 'src' / 'main' / 'assets' / 'public' / 'manifest.webmanifest',
    app_shell / 'android' / 'app' / 'src' / 'main' / 'assets' / 'public' / 'math' / 'index.html',
    app_shell / 'android' / 'app' / 'src' / 'main' / 'assets' / 'public' / 'english' / 'index.html',
    app_shell / 'android' / 'app' / 'src' / 'main' / 'res' / 'mipmap-xxhdpi' / 'ic_launcher.png',
    app_shell / 'android' / 'app' / 'src' / 'main' / 'res' / 'drawable-port-xhdpi' / 'splash.png',
    app_shell / 'ios' / 'App' / 'App' / 'public' / 'index.html',
    app_shell / 'ios' / 'App' / 'App' / 'public' / 'manifest.webmanifest',
    app_shell / 'ios' / 'App' / 'App' / 'public' / 'math' / 'index.html',
    app_shell / 'ios' / 'App' / 'App' / 'public' / 'english' / 'index.html',
]
missing_required = [str(path.relative_to(root)) for path in required_paths if not path.exists()]

config_errors: list[str] = []
expected_config = {
    'appId': 'com.arieszhan.flipbooksmiddleschool',
    'appName': 'Middle School Flipbooks',
    'webDir': '../html-combined',
}
for key, expected in expected_config.items():
    if config.get(key) != expected:
        config_errors.append(f'{key}:{config.get(key)!r}')

plugins = config.get('plugins', {}) if isinstance(config.get('plugins'), dict) else {}
if 'SplashScreen' not in plugins:
    config_errors.append('missing-splash-plugin-config')
if 'StatusBar' not in plugins:
    config_errors.append('missing-statusbar-plugin-config')

scripts = package_json.get('scripts', {}) if isinstance(package_json.get('scripts'), dict) else {}
missing_scripts = sorted({
    'prepare:web', 'copy:android', 'copy:ios', 'sync', 'sync:android', 'sync:ios', 'build:android:debug', 'doctor:android', 'doctor:ios'
} - set(scripts))

dependency_names = set(package_json.get('dependencies', {})) | set(package_json.get('devDependencies', {}))
missing_dependencies = sorted({
    '@capacitor/core', '@capacitor/cli', '@capacitor/android', '@capacitor/ios', '@capacitor/splash-screen', '@capacitor/status-bar', '@capacitor/assets'
} - dependency_names)

log_errors = []
if '[info] Sync finished' not in android_sync_log:
    log_errors.append('android-sync-log')
if 'copy ios' not in ios_copy_log:
    log_errors.append('ios-copy-log')
if '[success] Android looking great!' not in android_doctor_log:
    log_errors.append('android-doctor-log')
if '[success] iOS looking great!' not in ios_doctor_log:
    log_errors.append('ios-doctor-log')

environment_blockers = []
if not Path('/Applications/Xcode.app').exists():
    environment_blockers.append('missing-xcode-app')
if 'ANDROID_HOME' not in os.environ and 'ANDROID_SDK_ROOT' not in os.environ:
    environment_blockers.append('missing-android-sdk-env')

report = {
    'missingRequiredFiles': missing_required,
    'configErrors': config_errors,
    'missingScripts': missing_scripts,
    'missingDependencies': missing_dependencies,
    'logErrors': log_errors,
    'environmentBlockers': environment_blockers,
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print('EXPECTED_MISSING_REQUIRED_FILES=0')
print(f'ACTUAL_MISSING_REQUIRED_FILES={len(missing_required)}')
print('EXPECTED_CONFIG_ERRORS=0')
print(f'ACTUAL_CONFIG_ERRORS={len(config_errors)}')
print('EXPECTED_MISSING_SCRIPTS=0')
print(f'ACTUAL_MISSING_SCRIPTS={len(missing_scripts)}')
print('EXPECTED_MISSING_DEPENDENCIES=0')
print(f'ACTUAL_MISSING_DEPENDENCIES={len(missing_dependencies)}')
print('EXPECTED_LOG_ERRORS=0')
print(f'ACTUAL_LOG_ERRORS={len(log_errors)}')
print(f'ACTUAL_ENVIRONMENT_BLOCKERS={len(environment_blockers)}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if missing_required or config_errors or missing_scripts or missing_dependencies or log_errors:
    raise SystemExit(1)
PY
