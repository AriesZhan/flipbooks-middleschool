#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parent
HTML_ROOT = REPO / 'html-combined'
ROOT_DATA_DIR = HTML_ROOT / '_data'
APP_BUNDLE_META = ROOT_DATA_DIR / 'app-bundle.json'
CONTENT_VERSION_META = ROOT_DATA_DIR / 'content-version.json'
CONTENT_UPDATE_META = ROOT_DATA_DIR / 'content-update.json'
ROOT_MANIFEST = HTML_ROOT / 'manifest.webmanifest'
ROOT_SERVICE_WORKER = HTML_ROOT / 'sw.js'
GENERATOR = SCRIPT_DIR / 'generate_flipbooks.py'
SUBJECTS = [
    ('math', REPO / 'content' / 'math'),
    ('english', REPO / 'content' / 'english'),
]
APP_DISPLAY_NAME = 'Middle School Flipbooks'
APP_SHORT_NAME = 'Flipbooks'
SITE_DESCRIPTION = '初中数学与英语统一入口，支持知识树、搜索、Flipbook 阅读与离线访问。'
PWA_THEME_COLOR = '#0a84ff'
PWA_BACKGROUND_COLOR = '#ffffff'


def rel_from_html_root(path: Path) -> str:
    return path.relative_to(HTML_ROOT).as_posix()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def materialized_files(*, include_root_meta: bool = True) -> list[Path]:
    files = sorted(path for path in HTML_ROOT.glob('**/*') if path.is_file())
    if include_root_meta:
        return files
    return [
        path for path in files
        if path not in {APP_BUNDLE_META, CONTENT_VERSION_META, CONTENT_UPDATE_META, ROOT_SERVICE_WORKER}
    ]


def digest_file_set(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(rel_from_html_root(path).encode('utf-8'))
        digest.update(b'\0')
        digest.update(path.read_bytes())
        digest.update(b'\0')
    return digest.hexdigest()


def run_generator(subject_slug: str, content_root: Path) -> None:
    env = os.environ.copy()
    env['FLIPBOOK_CONTENT_ROOT'] = str(content_root)
    env['FLIPBOOK_HTML_ROOT'] = str(HTML_ROOT)
    env['FLIPBOOK_SUBJECT_SLUG'] = subject_slug
    subprocess.run([sys.executable, str(GENERATOR)], check=True, env=env)


def patch_portal_index() -> None:
    index_path = HTML_ROOT / 'index.html'
    html = index_path.read_text(encoding='utf-8')
    head_tags = '\n'.join([
        '  <meta name="mobile-web-app-capable" content="yes" />',
        '  <meta name="apple-mobile-web-app-capable" content="yes" />',
        f'  <meta name="apple-mobile-web-app-title" content="{APP_DISPLAY_NAME}" />',
        '  <meta name="apple-mobile-web-app-status-bar-style" content="default" />',
        '  <link rel="manifest" href="manifest.webmanifest" />',
    ])
    if 'rel="manifest" href="manifest.webmanifest"' not in html:
        html = html.replace('</head>', f'{head_tags}\n</head>')
    if 'data-sw-href=' not in html:
        html = re.sub(
            r'<body([^>]*)data-content-root-label="content"([^>]*)>',
            '<body\\1data-content-root-label="content" data-sw-href="sw.js" data-content-version-href="_data/content-version.json" data-content-update-href="_data/content-update.json" data-content-storage-prefix="portal"\\2>',
            html,
            count=1,
        )
    index_path.write_text(html, encoding='utf-8')


def build_root_manifest() -> dict:
    return {
        'id': './index.html',
        'name': APP_DISPLAY_NAME,
        'short_name': APP_SHORT_NAME,
        'description': SITE_DESCRIPTION,
        'lang': 'zh-CN',
        'dir': 'ltr',
        'start_url': './index.html',
        'scope': './',
        'display': 'standalone',
        'orientation': 'portrait-primary',
        'theme_color': PWA_THEME_COLOR,
        'background_color': PWA_BACKGROUND_COLOR,
        'categories': ['education', 'books', 'reference'],
        'prefer_related_applications': False,
        'icons': [
            {
                'src': './_assets/icons/icon-192.png',
                'sizes': '192x192',
                'type': 'image/png',
                'purpose': 'any',
            },
            {
                'src': './_assets/icons/icon-512.png',
                'sizes': '512x512',
                'type': 'image/png',
                'purpose': 'any',
            },
            {
                'src': './_assets/icons/icon-512-maskable.png',
                'sizes': '512x512',
                'type': 'image/png',
                'purpose': 'maskable',
            },
        ],
    }


def build_root_service_worker(precache_paths: list[str]) -> str:
    cache_name = 'portal-flipbooks-' + hashlib.sha1('\n'.join(sorted(precache_paths)).encode('utf-8')).hexdigest()[:12]
    precache_json = json.dumps(['./' + path for path in precache_paths], ensure_ascii=False, indent=2)
    offline_html = json.dumps(
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" />'
        f'<meta name="theme-color" content="{PWA_THEME_COLOR}" /><title>{APP_DISPLAY_NAME} · 离线提示</title>'
        '<style>body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",sans-serif;background:#f5f5f7;color:#1d1d1f;display:grid;place-items:center;min-height:100vh;padding:24px}.card{max-width:520px;background:#fff;border:1px solid rgba(0,0,0,.08);border-radius:24px;padding:28px;box-shadow:0 12px 40px rgba(0,0,0,.08)}h1{margin:0 0 12px;font-size:1.8rem}p{margin:0 0 12px;line-height:1.7;color:rgba(0,0,0,.75)}code{background:rgba(0,0,0,.05);padding:.1em .35em;border-radius:6px}</style></head><body><main class="card"><h1>当前处于离线状态</h1><p>统一入口与已缓存的学科页面仍可继续浏览。</p><p>若当前页面尚未缓存，请先联网打开一次。</p></main></body></html>',
        ensure_ascii=False,
    )
    return f'''const CACHE_NAME = {json.dumps(cache_name)};
const PRECACHE_URLS = {precache_json};
const OFFLINE_HTML = {offline_html};

self.addEventListener('install', (event) => {{
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting()));
}});

self.addEventListener('activate', (event) => {{
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
}});

self.addEventListener('fetch', (event) => {{
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  event.respondWith((async () => {{
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(request, {{ ignoreSearch: true }});
    if (cached) return cached;
    try {{
      const response = await fetch(request);
      if (response && response.ok) await cache.put(request, response.clone());
      return response;
    }} catch (error) {{
      if (request.mode === 'navigate' || request.destination === 'document') {{
        return new Response(OFFLINE_HTML, {{
          headers: {{ 'Content-Type': 'text/html; charset=utf-8' }},
          status: 503,
          statusText: 'Offline',
        }});
      }}
      throw error;
    }}
  }})());
}});
'''


def build_root_bundle(precache_paths: list[str]) -> dict:
    html_files = sorted(path for path in HTML_ROOT.glob('**/*.html') if path.is_file())
    all_files = sorted(rel_from_html_root(path) for path in materialized_files(include_root_meta=True))
    return {
        'schemaVersion': 1,
        'appShellDir': 'app-shell',
        'entryHtml': 'index.html',
        'entryRoute': '/index.html',
        'contentHome': 'index.html',
        'searchPage': 'index.html',
        'webManifest': rel_from_html_root(ROOT_MANIFEST),
        'serviceWorker': rel_from_html_root(ROOT_SERVICE_WORKER),
        'contentVersionFile': rel_from_html_root(CONTENT_VERSION_META),
        'contentUpdateFile': rel_from_html_root(CONTENT_UPDATE_META),
        'assetRoots': ['_assets', '_data', 'english', 'math'],
        'resourceWhitelist': {
            'files': all_files,
            'prefixes': ['_assets/', '_data/', 'english/', 'math/'],
        },
        'routes': [rel_from_html_root(path) for path in html_files],
        'precachePaths': precache_paths,
        'subjects': [
            {
                'slug': subject_slug,
                'entryHtml': f'{subject_slug}/index.html',
                'searchPage': f'{subject_slug}/search.html',
            }
            for subject_slug, _ in SUBJECTS
        ],
    }


def build_root_content_meta(precache_paths: list[str]) -> tuple[dict, dict]:
    subject_versions = {
        subject_slug: load_json(HTML_ROOT / subject_slug / '_data' / 'content-version.json')
        for subject_slug, _ in SUBJECTS
    }
    version_seed = '\n'.join(
        f'{subject_slug}:{subject_versions[subject_slug].get("version", "")}'
        for subject_slug, _ in SUBJECTS
    )
    aggregate_version = hashlib.sha256(version_seed.encode('utf-8')).hexdigest()[:12]
    content_digest = hashlib.sha256(
        '\n'.join(
            f'{subject_slug}:{subject_versions[subject_slug].get("contentDigest", "")}'
            for subject_slug, _ in SUBJECTS
        ).encode('utf-8')
    ).hexdigest()
    bundle_files = materialized_files(include_root_meta=False)
    bundle_digest = digest_file_set(bundle_files)
    version_meta = {
        'version': aggregate_version,
        'contentDigest': content_digest,
        'bundleDigest': bundle_digest,
        'contentFileCount': sum(int(subject_versions[slug].get('contentFileCount', 0)) for slug, _ in SUBJECTS),
        'bundleFileCount': len(bundle_files),
        'entryHtml': 'index.html',
        'appBundleMeta': rel_from_html_root(APP_BUNDLE_META),
        'subjects': {
            slug: {
                'version': subject_versions[slug].get('version', ''),
                'entryHtml': f'{slug}/index.html',
                'contentDigest': subject_versions[slug].get('contentDigest', ''),
            }
            for slug, _ in SUBJECTS
        },
    }
    update_meta = {
        'currentVersion': aggregate_version,
        'embeddedVersionFile': rel_from_html_root(CONTENT_VERSION_META),
        'appBundleMeta': rel_from_html_root(APP_BUNDLE_META),
        'remote': {
            'enabled': False,
            'manifestUrl': '',
            'packageBaseUrl': '',
            'timeoutMs': 5000,
        },
        'package': {
            'entryHtml': 'index.html',
            'integrityAlgorithm': 'sha256',
            'bundleDigest': bundle_digest,
            'fileCount': len(bundle_files),
            'precacheCount': len(precache_paths),
        },
        'storage': {
            'activePointer': 'content-bundles/active.json',
            'stagingDir': 'content-bundles/staging',
            'versionsDir': 'content-bundles/versions',
            'retainVersions': 1,
        },
        'rollback': {
            'enabled': True,
            'fallbackVersion': aggregate_version,
        },
        'subjects': {
            slug: {
                'contentVersionFile': f'{slug}/_data/content-version.json',
                'contentUpdateFile': f'{slug}/_data/content-update.json',
            }
            for slug, _ in SUBJECTS
        },
    }
    return version_meta, update_meta


def main() -> int:
    if HTML_ROOT.exists():
        shutil.rmtree(HTML_ROOT)

    for subject_slug, content_root in SUBJECTS:
        run_generator(subject_slug, content_root)

    ROOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    patch_portal_index()
    ROOT_MANIFEST.write_text(json.dumps(build_root_manifest(), ensure_ascii=False, indent=2), encoding='utf-8')

    initial_precache = sorted(
        rel_from_html_root(path)
        for path in materialized_files(include_root_meta=False)
        if path != ROOT_SERVICE_WORKER
    )
    ROOT_SERVICE_WORKER.write_text(build_root_service_worker(initial_precache), encoding='utf-8')

    bundle = build_root_bundle(sorted(rel_from_html_root(path) for path in materialized_files(include_root_meta=True) if path != ROOT_SERVICE_WORKER))
    APP_BUNDLE_META.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')

    final_precache = sorted(rel_from_html_root(path) for path in materialized_files(include_root_meta=False) if path != ROOT_SERVICE_WORKER)
    content_version, content_update = build_root_content_meta(final_precache)
    CONTENT_VERSION_META.write_text(json.dumps(content_version, ensure_ascii=False, indent=2), encoding='utf-8')
    CONTENT_UPDATE_META.write_text(json.dumps(content_update, ensure_ascii=False, indent=2), encoding='utf-8')

    final_precache = sorted(rel_from_html_root(path) for path in materialized_files(include_root_meta=True) if path != ROOT_SERVICE_WORKER)
    ROOT_SERVICE_WORKER.write_text(build_root_service_worker(final_precache), encoding='utf-8')
    bundle = build_root_bundle(final_precache)
    APP_BUNDLE_META.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')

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
