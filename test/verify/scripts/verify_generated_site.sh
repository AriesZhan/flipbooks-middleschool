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
manifest_path = html_root / '_data' / 'manifest.json'
tree_path = html_root / '_data' / 'tree.json'


def load_json(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding='utf-8'))


def count_tree_topics(node: dict) -> int:
    total = 1 if node.get('type') == 'topic' else 0
    for child in node.get('children', []):
        total += count_tree_topics(child)
    return total


def collect_tree_ids(node: dict) -> set[str]:
    ids = {node.get('id', '')}
    for child in node.get('children', []):
        ids.update(collect_tree_ids(child))
    return ids


def valid_range(page_range: list[int] | None, total_pages: int) -> bool:
    if not isinstance(page_range, list) or len(page_range) != 2:
        return False
    start, end = page_range
    return isinstance(start, int) and isinstance(end, int) and 1 <= start <= end <= total_pages


def valid_device_range(value: dict | None) -> bool:
    if not isinstance(value, dict):
        return False
    return all(isinstance(value.get(key), list) and len(value[key]) == 2 for key in ['desktop', 'mobile'])

required_paths = [
    html_root / 'index.html',
    html_root / 'manifest.webmanifest',
    html_root / 'sw.js',
    html_root / 'math' / 'index.html',
    html_root / 'math' / 'search.html',
    manifest_path,
    tree_path,
    html_root / '_data' / 'app-bundle.json',
    html_root / '_data' / 'content-version.json',
    html_root / '_data' / 'content-update.json',
    html_root / '_data' / 'search-core.json',
    html_root / 'sitemap.xml',
    html_root / '_assets' / 'css' / 'main.css',
    html_root / '_assets' / 'icons' / 'favicon.svg',
    html_root / '_assets' / 'icons' / 'apple-touch-icon.png',
    html_root / '_assets' / 'icons' / 'icon-192.png',
    html_root / '_assets' / 'icons' / 'icon-512.png',
    html_root / '_assets' / 'icons' / 'icon-512-maskable.png',
    html_root / '_assets' / 'js' / 'site.js',
    html_root / '_assets' / 'js' / 'reader.js',
    html_root / '_assets' / 'js' / 'interactive.js',
    html_root / '_assets' / 'js' / 'search.js',
]
missing_required = [str(path.relative_to(root)) for path in required_paths if not path.exists()]
manifest = load_json(manifest_path)
tree = load_json(tree_path)
tree_topic_count = count_tree_topics(tree) if isinstance(tree, dict) else None
manifest_topic_count = len(manifest.get('topics', [])) if isinstance(manifest, dict) else None
manifest_volume_count = len(manifest.get('volumes', [])) if isinstance(manifest, dict) else None
manifest_ids = set()
if isinstance(manifest, dict):
    for key in ['grades', 'volumes', 'chapters', 'topics']:
        manifest_ids.update(item['id'] for item in manifest.get(key, []))
tree_ids = collect_tree_ids(tree) if isinstance(tree, dict) else set()
page_data_errors: list[str] = []
page_data_checked = 0
reader_layout_errors: list[str] = []
interactive_errors: list[str] = []
interactive_topic_ids = {'g7-v1-c01-t02', 'g7-v1-c03-t03'}
geometry_topic_ids: set[str] = set()
geometry_chapter_ids: set[str] = set()
geometry_errors: list[str] = []
tree_page_errors: list[str] = []
search_topics: dict[str, dict] = {}
for item in load_json(html_root / '_data' / 'search-core.json') or []:
    if isinstance(item, dict) and item.get('type') == 'topic':
        search_topics[item['id']] = item

for path in topic_files:
    if '```geometry' not in path.read_text(encoding='utf-8'):
        continue
    grade_code = f'g{path.parents[2].name.split("-")[-1]}'
    volume_code = f'v{path.parents[1].name.split("-")[-1]}'
    chapter_match = re.match(r'(\d+)', path.parent.name)
    topic_match = re.match(r'(\d+)', path.stem)
    if chapter_match and topic_match:
        geometry_topic_ids.add(
            f'{grade_code}-{volume_code}-c{int(chapter_match.group(1)):02d}-t{int(topic_match.group(1)):02d}'
        )

for path in chapter_dirs:
    index_path = path / 'index.md'
    if not index_path.exists() or '```geometry' not in index_path.read_text(encoding='utf-8'):
        continue
    grade_code = f'g{path.parents[1].name.split("-")[-1]}'
    volume_code = f'v{path.parents[0].name.split("-")[-1]}'
    chapter_match = re.match(r'(\d+)', path.name)
    if chapter_match:
        geometry_chapter_ids.add(f'{grade_code}-{volume_code}-c{int(chapter_match.group(1)):02d}')

if isinstance(manifest, dict):
    for chapter in manifest.get('chapters', []):
        if not valid_device_range(chapter.get('pageRange')):
            page_data_errors.append(f'missing-chapter-page-range:{chapter["id"]}')
        chapter_ids = [chapter['id'], *chapter.get('topicIds', [])]
        for node_id in chapter_ids:
            if node_id not in tree_ids:
                page_data_errors.append(f'missing-tree-node:{node_id}')
        for variant in ['desktop', 'mobile']:
            page_path = html_root / '_data' / 'page-data' / f'{chapter["id"]}.{variant}.json'
            pages = load_json(page_path)
            if not isinstance(pages, list) or not pages:
                page_data_errors.append(f'missing-page-data:{page_path.relative_to(root)}')
                continue
            total_pages = len(pages)
            expected_chapter_range = chapter['pageRange'][variant]
            if expected_chapter_range != [1, total_pages]:
                page_data_errors.append(f'invalid-chapter-range:{chapter["id"]}:{variant}:{expected_chapter_range}')
            owners = {page.get('ownerId') for page in pages}
            for page in pages:
                page_data_checked += 1
                required_fields = ['id', 'pageNo', 'label', 'html', 'ownerId', 'ownerType', 'sectionType', 'pageRange']
                missing_fields = [field for field in required_fields if field not in page]
                if missing_fields:
                    page_data_errors.append(f'missing-page-fields:{page_path.name}:{page.get("pageNo", "na")}:{"|".join(missing_fields)}')
                    continue
                if page['ownerId'] not in manifest_ids:
                    page_data_errors.append(f'unknown-owner:{page_path.name}:{page["ownerId"]}')
                if page['ownerId'] not in tree_ids:
                    page_data_errors.append(f'owner-not-in-tree:{page_path.name}:{page["ownerId"]}')
                if not valid_range(page.get('pageRange'), total_pages):
                    page_data_errors.append(f'invalid-page-range:{page_path.name}:{page["pageNo"]}:{page.get("pageRange")}')
                if page['ownerId'] in geometry_topic_ids and page.get('sectionType') == 'topic-diagram':
                    page_html = str(page.get('html', ''))
                    if 'diagram-block--geometry' not in page_html:
                        geometry_errors.append(f'missing-page-geometry-block:{page_path.name}:{page["ownerId"]}:{page["pageNo"]}')
                    if '<svg' not in page_html:
                        geometry_errors.append(f'missing-page-inline-svg:{page_path.name}:{page["ownerId"]}:{page["pageNo"]}')
                    if '示意图生成失败，已回退为源码展示。' in page_html:
                        geometry_errors.append(f'unexpected-geometry-fallback:{page_path.name}:{page["ownerId"]}:{page["pageNo"]}')
            for topic in (item for item in manifest.get('topics', []) if item['chapterId'] == chapter['id']):
                topic_range = topic.get('pageRange', {}).get(variant) if isinstance(topic.get('pageRange'), dict) else None
                if not valid_range(topic_range, total_pages):
                    page_data_errors.append(f'missing-topic-page-range:{topic["id"]}:{variant}')
                    continue
                if topic['id'] not in owners:
                    page_data_errors.append(f'topic-owner-missing:{topic["id"]}:{variant}')
                if topic['id'] in interactive_topic_ids:
                    interactive_pages = [page for page in pages if page.get('ownerId') == topic['id'] and page.get('sectionType') == 'topic-example']
                    if not interactive_pages:
                        interactive_errors.append(f'missing-example-page:{topic["id"]}:{variant}')
                    elif not interactive_pages[0].get('interactives'):
                        interactive_errors.append(f'missing-interactive-payload:{topic["id"]}:{variant}')
        flipbook_path = html_root / Path(chapter['flipbookHref'])
        if not flipbook_path.exists():
            reader_layout_errors.append(f'missing-flipbook:{chapter["id"]}')
        else:
            flipbook_html = flipbook_path.read_text(encoding='utf-8')
            required_tokens = [
                'data-reader-tree',
                'data-global-tree-toggle',
                'data-global-tree-node',
                'data-global-tree-panel',
                'data-mobile-track',
                'reader-sidebar',
            ]
            missing_tokens = [token for token in required_tokens if token not in flipbook_html]
            if missing_tokens:
                reader_layout_errors.append(f'missing-reader-hooks:{chapter["id"]}:{"|".join(missing_tokens)}')
            chapter_interactive_topics = [topic_id for topic_id in interactive_topic_ids if topic_id.startswith(f'{chapter["id"]}-')]
            if chapter_interactive_topics and 'data-interactive-id' not in flipbook_html:
                interactive_errors.append(f'missing-flipbook-interactive-hooks:{chapter["id"]}')

    for topic in manifest.get('topics', []):
        if topic['id'] not in interactive_topic_ids:
            continue
        search_entry = search_topics.get(topic['id'])
        if not search_entry:
            interactive_errors.append(f'missing-search-entry:{topic["id"]}')
            continue
        if not search_entry.get('exampleText'):
            interactive_errors.append(f'missing-example-text:{topic["id"]}')
        if not search_entry.get('keywords'):
            interactive_errors.append(f'missing-keywords:{topic["id"]}')
        topic_path = html_root / Path(topic['href'])
        if not topic_path.exists():
            interactive_errors.append(f'missing-topic-page:{topic["id"]}')
            continue
        topic_html = topic_path.read_text(encoding='utf-8')
        for token in ['data-interactive-id', 'data-interactive-payload', '_assets/js/interactive.js']:
            if token not in topic_html:
                interactive_errors.append(f'missing-topic-hook:{topic["id"]}:{token}')

    for topic in manifest.get('topics', []):
        if topic['id'] not in geometry_topic_ids:
            continue
        topic_path = html_root / Path(topic['href'])
        if not topic_path.exists():
            geometry_errors.append(f'missing-geometry-topic-page:{topic["id"]}')
            continue
        topic_html = topic_path.read_text(encoding='utf-8')
        for token in ['diagram-block--geometry', '<svg', 'aria-label=']:
            if token not in topic_html:
                geometry_errors.append(f'missing-geometry-topic-hook:{topic["id"]}:{token}')
        if '示意图生成失败，已回退为源码展示。' in topic_html:
            geometry_errors.append(f'geometry-topic-used-fallback:{topic["id"]}')

    for chapter in manifest.get('chapters', []):
        if chapter['id'] not in geometry_chapter_ids:
            continue
        chapter_path = html_root / Path(chapter['href'])
        if not chapter_path.exists():
            geometry_errors.append(f'missing-geometry-chapter-page:{chapter["id"]}')
            continue
        chapter_html = chapter_path.read_text(encoding='utf-8')
        for token in ['diagram-block--geometry', '<svg', 'aria-label=']:
            if token not in chapter_html:
                geometry_errors.append(f'missing-geometry-chapter-hook:{chapter["id"]}:{token}')
        if '示意图生成失败，已回退为源码展示。' in chapter_html:
            geometry_errors.append(f'geometry-chapter-used-fallback:{chapter["id"]}')

    for html_file in actual_html_files:
        html_text = html_file.read_text(encoding='utf-8')
        for token in ['data-global-tree-layout', 'data-global-tree-panel', 'data-global-tree-toggle', 'data-reader-tree']:
            if token not in html_text:
                tree_page_errors.append(f'missing-global-tree-hook:{html_file.relative_to(root)}:{token}')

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
    'expectedTopicCount': len(topic_files),
    'actualTreeTopicCount': tree_topic_count,
    'actualManifestTopicCount': manifest_topic_count,
    'actualManifestVolumeCount': manifest_volume_count,
    'checkedPageDataEntries': page_data_checked,
    'pageDataErrors': page_data_errors,
    'readerLayoutErrors': reader_layout_errors,
    'interactiveErrors': interactive_errors,
    'geometryErrors': geometry_errors,
    'treePageErrors': tree_page_errors,
    'checkedReferenceCount': checked_refs,
    'missingRequiredFiles': missing_required,
    'brokenReferences': broken_refs,
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

print(f'EXPECTED_HTML_COUNT={expected_html_count}')
print(f'ACTUAL_HTML_COUNT={len(actual_html_files)}')
print(f'EXPECTED_REQUIRED_FILES=0 missing')
print(f'ACTUAL_MISSING_REQUIRED_FILES={len(missing_required)}')
print(f'EXPECTED_TREE_TOPIC_COUNT={len(topic_files)}')
print(f'ACTUAL_TREE_TOPIC_COUNT={tree_topic_count if tree_topic_count is not None else "missing-tree"}')
print(f'EXPECTED_MANIFEST_TOPIC_COUNT={len(topic_files)}')
print(f'ACTUAL_MANIFEST_TOPIC_COUNT={manifest_topic_count if manifest_topic_count is not None else "missing-manifest"}')
print('EXPECTED_PAGE_DATA_ERRORS=0')
print(f'ACTUAL_PAGE_DATA_ERRORS={len(page_data_errors)}')
print(f'ACTUAL_CHECKED_PAGE_DATA_ENTRIES={page_data_checked}')
print('EXPECTED_READER_LAYOUT_ERRORS=0')
print(f'ACTUAL_READER_LAYOUT_ERRORS={len(reader_layout_errors)}')
print('EXPECTED_INTERACTIVE_ERRORS=0')
print(f'ACTUAL_INTERACTIVE_ERRORS={len(interactive_errors)}')
print('EXPECTED_GEOMETRY_ERRORS=0')
print(f'ACTUAL_GEOMETRY_ERRORS={len(geometry_errors)}')
print('EXPECTED_TREE_PAGE_ERRORS=0')
print(f'ACTUAL_TREE_PAGE_ERRORS={len(tree_page_errors)}')
print(f'EXPECTED_BROKEN_REFERENCES=0')
print(f'ACTUAL_BROKEN_REFERENCES={len(broken_refs)}')
print(f'ACTUAL_CHECKED_REFERENCES={checked_refs}')
print(f'REPORT_PATH={report_path.relative_to(root)}')

if (
    len(actual_html_files) != expected_html_count
    or missing_required
    or broken_refs
    or tree_topic_count != len(topic_files)
    or manifest_topic_count != len(topic_files)
    or page_data_errors
    or reader_layout_errors
    or interactive_errors
    or geometry_errors
    or tree_page_errors
):
    raise SystemExit(1)
PY
