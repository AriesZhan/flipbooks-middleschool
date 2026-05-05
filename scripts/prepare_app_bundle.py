#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parent
HTML_ROOT = REPO / 'html'
APP_BUNDLE_META = HTML_ROOT / '_data' / 'app-bundle.json'
CONTENT_VERSION_META = HTML_ROOT / '_data' / 'content-version.json'
CONTENT_UPDATE_META = HTML_ROOT / '_data' / 'content-update.json'
GENERATOR = SCRIPT_DIR / 'generate_flipbooks.py'


def main() -> int:
    subprocess.run([sys.executable, str(GENERATOR)], check=True)
    if not APP_BUNDLE_META.exists():
        raise SystemExit(f'missing app bundle metadata: {APP_BUNDLE_META}')
    if not CONTENT_VERSION_META.exists():
        raise SystemExit(f'missing content version metadata: {CONTENT_VERSION_META}')
    if not CONTENT_UPDATE_META.exists():
        raise SystemExit(f'missing content update metadata: {CONTENT_UPDATE_META}')
    bundle = json.loads(APP_BUNDLE_META.read_text(encoding='utf-8'))
    content_version = json.loads(CONTENT_VERSION_META.read_text(encoding='utf-8'))
    missing = []
    for rel_path in bundle.get('resourceWhitelist', {}).get('files', []):
        if not (HTML_ROOT / rel_path).exists():
            missing.append(rel_path)
    print(f'APP_ENTRY_HTML={bundle.get("entryHtml", "") or "missing"}')
    print(f'APP_WEB_MANIFEST={bundle.get("webManifest", "") or "missing"}')
    print(f'APP_SERVICE_WORKER={bundle.get("serviceWorker", "") or "missing"}')
    print(f'APP_REQUIRED_FILE_COUNT={len(bundle.get("resourceWhitelist", {}).get("files", []))}')
    print(f'APP_ROUTE_COUNT={len(bundle.get("routes", []))}')
    print(f'APP_PRECACHE_COUNT={len(bundle.get("precachePaths", []))}')
    print(f'CONTENT_VERSION={content_version.get("version", "missing")}')
    print(f'APP_MISSING_REQUIRED_COUNT={len(missing)}')
    if missing:
        raise SystemExit('missing app bundle files: ' + ', '.join(missing))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
