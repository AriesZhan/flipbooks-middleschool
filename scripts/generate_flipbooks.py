#!/usr/bin/env python3
from __future__ import annotations
from pathlib import Path
from collections import OrderedDict
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
from typing import Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parent
CONTENT_ROOT = REPO / 'content' / 'math'
HTML_ROOT = REPO / 'html'
ASSETS_DIR = HTML_ROOT / '_assets'
CSS_DIR = ASSETS_DIR / 'css'
JS_DIR = ASSETS_DIR / 'js'
SVG_DIR = ASSETS_DIR / 'svg'
DATA_DIR = HTML_ROOT / '_data'
PAGE_DATA_DIR = DATA_DIR / 'page-data'
MERMAID_ERROR_FILE = DATA_DIR / 'mermaid-errors.json'

if HTML_ROOT.exists():
    for child in HTML_ROOT.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()

for path in [CSS_DIR, JS_DIR, SVG_DIR, DATA_DIR, PAGE_DATA_DIR, HTML_ROOT / 'math']:
    path.mkdir(parents=True, exist_ok=True)


def sha(text: str) -> str:
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]


def extract_number(name: str) -> int:
    m = re.match(r'(\d+)', name)
    return int(m.group(1)) if m else 0


def grade_code(name: str) -> str:
    return f"g{name.split('-')[-1]}"


def volume_code(name: str) -> str:
    return f"v{name.split('-')[-1]}"


def chapter_code(name: str) -> str:
    return f"c{extract_number(name):02d}"


def topic_code(name: str) -> str:
    return f"t{extract_number(name):02d}"


def read_text(path: Path) -> str:
    return path.read_text(encoding='utf-8')


def parse_markdown_doc(path: Path) -> dict:
    lines = read_text(path).splitlines()
    title = ''
    preface: List[str] = []
    sections: 'OrderedDict[str, List[str]]' = OrderedDict()
    current = None
    for line in lines:
        if not title and line.startswith('# '):
            title = line[2:].strip()
            continue
        if line.startswith('## '):
            current = line[3:].strip()
            sections[current] = []
            continue
        if current is None:
            preface.append(line)
        else:
            sections[current].append(line)
    return {'title': title, 'preface': preface, 'sections': sections}


INTERACTIVE_BLOCK_RE = re.compile(r'<!--FLIPBOOK_INTERACTIVE\s*(\{.*?\})\s*FLIPBOOK_INTERACTIVE-->', re.S)


def split_code_spans(text: str) -> Tuple[str, Dict[str, str]]:
    mapping: Dict[str, str] = {}

    def repl(match: re.Match[str]) -> str:
        key = f"__CODE_{len(mapping)}__"
        mapping[key] = f"<code>{html.escape(match.group(1))}</code>"
        return key

    text = re.sub(r'`([^`]+)`', repl, text)
    return text, mapping


def rel_href(from_file: Path, to_file: Path) -> str:
    return os.path.relpath(to_file, start=from_file.parent).replace(os.sep, '/')


class MermaidRenderer:
    def __init__(self, svg_dir: Path):
        self.svg_dir = svg_dir
        self.cache: Dict[str, Path] = {}
        self.errors: List[dict] = []

    def render(self, source: str, source_path: Path) -> Tuple[Path | None, str | None]:
        key = sha(source)
        if key in self.cache:
            return self.cache[key], None
        target = self.svg_dir / f'{key}.svg'
        if target.exists():
            self.cache[key] = target
            return target, None
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmpdir_path = Path(tmpdir)
                src = tmpdir_path / 'diagram.mmd'
                src.write_text(source, encoding='utf-8')
                cmd = [
                    'npx', '-y', '@mermaid-js/mermaid-cli', '-i', str(src), '-o', str(target),
                    '-b', 'transparent', '-t', 'neutral'
                ]
                subprocess.run(cmd, check=True, capture_output=True, text=True)
            self.cache[key] = target
            return target, None
        except subprocess.CalledProcessError as exc:
            error_msg = (exc.stderr or exc.stdout or str(exc)).strip()
            self.errors.append({'sourcePath': str(source_path), 'hash': key, 'error': error_msg, 'source': source})
            return None, error_msg


renderer = MermaidRenderer(SVG_DIR)
site = {'title': '初中数学 Flipbooks', 'grades': []}
all_docs: List[dict] = []
source_to_output: Dict[Path, Path] = {}

root_index = CONTENT_ROOT / 'index.md'
source_to_output[root_index.resolve()] = HTML_ROOT / 'math' / 'index.html'
all_docs.append({'kind': 'root-index', 'source': root_index})

for grade_dir in sorted(CONTENT_ROOT.glob('grade-*')):
    if not grade_dir.is_dir():
        continue
    gcode = grade_code(grade_dir.name)
    grade_doc = parse_markdown_doc(grade_dir / 'index.md')
    grade = {
        'id': gcode,
        'title': grade_doc['title'] or grade_dir.name,
        'source': grade_dir / 'index.md',
        'output': HTML_ROOT / 'math' / gcode / 'index.html',
        'volumes': []
    }
    source_to_output[grade['source'].resolve()] = grade['output']
    all_docs.append({'kind': 'grade-index', 'source': grade['source']})
    for volume_dir in sorted(grade_dir.glob('volume-*')):
        if not volume_dir.is_dir():
            continue
        vcode = volume_code(volume_dir.name)
        volume_doc = parse_markdown_doc(volume_dir / 'index.md')
        volume = {
            'id': f'{gcode}-{vcode}',
            'grade_id': gcode,
            'code': vcode,
            'title': volume_doc['title'] or volume_dir.name,
            'source': volume_dir / 'index.md',
            'output': HTML_ROOT / 'math' / gcode / vcode / 'index.html',
            'chapters': []
        }
        source_to_output[volume['source'].resolve()] = volume['output']
        for chapter_dir in sorted([p for p in volume_dir.iterdir() if p.is_dir() and re.match(r'\d+-', p.name)], key=lambda p: extract_number(p.name)):
            ccode = chapter_code(chapter_dir.name)
            chapter_doc = parse_markdown_doc(chapter_dir / 'index.md')
            chapter = {
                'id': f'{gcode}-{vcode}-{ccode}',
                'grade_id': gcode,
                'volume_id': volume['id'],
                'code': ccode,
                'order': extract_number(chapter_dir.name),
                'title': chapter_doc['title'] or chapter_dir.name,
                'source': chapter_dir / 'index.md',
                'output': HTML_ROOT / 'math' / gcode / vcode / ccode / 'index.html',
                'flipbook_output': HTML_ROOT / 'math' / gcode / vcode / ccode / 'flipbook' / 'index.html',
                'doc': chapter_doc,
                'topics': []
            }
            source_to_output[chapter['source'].resolve()] = chapter['output']
            for topic_path in sorted(chapter_dir.glob('*.md'), key=lambda p: extract_number(p.name)):
                if topic_path.name == 'index.md':
                    continue
                tcode = topic_code(topic_path.name)
                topic_doc = parse_markdown_doc(topic_path)
                topic = {
                    'id': f'{gcode}-{vcode}-{ccode}-{tcode}',
                    'grade_id': gcode,
                    'volume_id': volume['id'],
                    'chapter_id': chapter['id'],
                    'code': tcode,
                    'order': extract_number(topic_path.name),
                    'title': topic_doc['title'] or topic_path.stem,
                    'source': topic_path,
                    'output': HTML_ROOT / 'math' / gcode / vcode / ccode / tcode / 'index.html',
                    'doc': topic_doc,
                }
                source_to_output[topic['source'].resolve()] = topic['output']
                chapter['topics'].append(topic)
            volume['chapters'].append(chapter)
        grade['volumes'].append(volume)
    site['grades'].append(grade)


def route_for_source(current_output: Path, link_url: str, source_path: Path) -> str:
    if link_url.startswith('http://') or link_url.startswith('https://') or link_url.startswith('#'):
        return link_url
    target = (source_path.parent / link_url).resolve()
    target_output = source_to_output.get(target)
    if not target_output:
        return link_url
    return rel_href(current_output, target_output)


def inline_markup(text: str, current_output: Path, source_path: Path) -> str:
    text, code_map = split_code_spans(text)
    text = html.escape(text)
    text = re.sub(r'\*\*(.+?)\*\*', lambda m: f'<strong>{m.group(1)}</strong>', text)

    def link_repl(match: re.Match[str]) -> str:
        label = html.escape(match.group(1))
        url = match.group(2)
        href = html.escape(route_for_source(current_output, url, source_path))
        return f'<a href="{href}">{label}</a>'

    text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link_repl, text)
    for key, rendered in code_map.items():
        text = text.replace(html.escape(key), rendered).replace(key, rendered)
    return text


def markdown_fragment_to_html(lines: List[str], current_output: Path, source_path: Path) -> str:
    blocks: List[str] = []
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        if stripped == '---':
            blocks.append('<hr />')
            i += 1
            continue
        if stripped.startswith('```mermaid'):
            code_lines: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1
            mermaid_source = '\n'.join(code_lines)
            svg_path, error_msg = renderer.render(mermaid_source, source_path)
            if svg_path is not None:
                img_src = html.escape(rel_href(current_output, svg_path))
                blocks.append(f'<figure class="diagram-block"><img src="{img_src}" alt="几何示意图" loading="lazy" /></figure>')
            else:
                fallback = html.escape(mermaid_source)
                error_html = html.escape(error_msg or 'Mermaid render failed')
                blocks.append(f'<figure class="diagram-block"><figcaption>示意图生成失败，已回退为源码展示。</figcaption><pre><code>{fallback}</code></pre><p class="search-empty">{error_html}</p></figure>')
            continue
        if stripped.startswith('```'):
            code_lines: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1
            blocks.append(f'<pre><code>{html.escape("\n".join(code_lines))}</code></pre>')
            continue
        if stripped.startswith('### '):
            blocks.append(f'<h3>{inline_markup(stripped[4:].strip(), current_output, source_path)}</h3>')
            i += 1
            continue
        if stripped.startswith('## '):
            blocks.append(f'<h2>{inline_markup(stripped[3:].strip(), current_output, source_path)}</h2>')
            i += 1
            continue
        if re.match(r'\d+\.\s+', stripped):
            items = []
            while i < len(lines) and re.match(r'\d+\.\s+', lines[i].strip()):
                item = re.sub(r'^\d+\.\s+', '', lines[i].strip())
                items.append(f'<li>{inline_markup(item, current_output, source_path)}</li>')
                i += 1
            blocks.append('<ol>' + ''.join(items) + '</ol>')
            continue
        if stripped.startswith('- '):
            items = []
            while i < len(lines) and lines[i].strip().startswith('- '):
                item = lines[i].strip()[2:]
                items.append(f'<li>{inline_markup(item, current_output, source_path)}</li>')
                i += 1
            blocks.append('<ul>' + ''.join(items) + '</ul>')
            continue
        para = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt.startswith('## ') or nxt.startswith('### ') or nxt.startswith('- ') or re.match(r'\d+\.\s+', nxt) or nxt.startswith('```') or nxt == '---':
                break
            para.append(nxt)
            i += 1
        blocks.append(f'<p>{inline_markup(" ".join(para), current_output, source_path)}</p>')
    return '\n'.join(blocks)


def extract_interactive_payloads(lines: List[str], source_path: Path) -> Tuple[List[str], List[dict]]:
    text = '\n'.join(lines)
    payloads: List[dict] = []
    for match in INTERACTIVE_BLOCK_RE.finditer(text):
        try:
            payload = json.loads(match.group(1))
        except json.JSONDecodeError as exc:
            raise ValueError(f'Invalid interactive payload in {source_path}: {exc.msg}') from exc
        payloads.append(payload)
    cleaned = INTERACTIVE_BLOCK_RE.sub('', text)
    return cleaned.splitlines(), payloads


def normalize_plain_text(text: str) -> str:
    text = re.sub(r'```[\s\S]*?```', ' ', text)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = text.replace('**', ' ').replace('`', ' ')
    text = re.sub(r'(^|\s)[#>-]+\s*', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def collect_keywords(payloads: List[dict]) -> List[str]:
    seen = set()
    keywords: List[str] = []
    for payload in payloads:
        for keyword in payload.get('keywords', []):
            token = str(keyword).strip()
            if token and token not in seen:
                seen.add(token)
                keywords.append(token)
    return keywords


def render_interactive_section(lines: List[str], current_output: Path, source_path: Path) -> Tuple[str, List[dict], str, List[str]]:
    cleaned_lines, payloads = extract_interactive_payloads(lines, source_path)
    fallback_html = markdown_fragment_to_html(cleaned_lines, current_output, source_path)
    interactives: List[dict] = []
    mounts: List[str] = []
    for payload in payloads:
        interactive = dict(payload)
        interactive['mountId'] = f'interactive-{interactive["id"]}'
        interactive['fallbackHtml'] = fallback_html
        interactives.append(interactive)
        payload_json = json.dumps(interactive, ensure_ascii=False).replace('</', '<\\/')
        mounts.append(
            f'<div class="interactive-widget" data-interactive-id="{html.escape(interactive["id"])}"></div>'
            f'<script type="application/json" data-interactive-payload="{html.escape(interactive["id"])}">{payload_json}</script>'
        )
    example_text = normalize_plain_text('\n'.join(cleaned_lines))
    return fallback_html + ''.join(mounts), interactives, example_text, collect_keywords(payloads)


def make_title(title: str) -> str:
    return f'{title} · 初中数学 Flipbooks'


def rel_to_math_root(page_output: Path) -> str:
    return rel_href(page_output, HTML_ROOT / 'math' / 'index.html')


def rel_to_search(page_output: Path) -> str:
    return rel_href(page_output, HTML_ROOT / 'math' / 'search.html')


def page_shell(page_output: Path, title: str, body: str, *, page_class: str = '', extra_scripts: List[Path] | None = None, head_extra: str = '') -> str:
    css_href = rel_href(page_output, CSS_DIR / 'main.css')
    site_js = rel_href(page_output, JS_DIR / 'site.js')
    script_tags = f'<script defer src="{site_js}"></script>'
    if extra_scripts:
        for script_path in extra_scripts:
            script_tags += f'\n<script defer src="{rel_href(page_output, script_path)}"></script>'
    home_href = rel_to_math_root(page_output)
    search_href = rel_to_search(page_output)
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(make_title(title))}</title>
  <meta name="description" content="基于 content/math 自动生成的初中数学 flipbooks 页面" />
  <link rel="stylesheet" href="{css_href}" />
  {head_extra}
</head>
<body class="{page_class}">
  <header class="site-header">
    <div class="site-header__inner">
      <a class="site-header__brand" href="{home_href}">Math Flipbooks</a>
      <nav class="site-header__nav" aria-label="主导航">
        <a href="{home_href}">首页</a>
        <a href="{search_href}">搜索</a>
      </nav>
    </div>
  </header>
  {body}
  {script_tags}
</body>
</html>'''


def breadcrumb_html(items: List[Tuple[str, str]]) -> str:
    parts = []
    for label, href in items:
        parts.append(f'<a href="{href}">{html.escape(label)}</a>')
    return '<nav class="breadcrumbs" aria-label="面包屑">' + '<span class="breadcrumbs__sep"> / </span>'.join(parts) + '</nav>'


def write_page(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding='utf-8')


def topic_summary(topic: dict) -> str:
    return '\n'.join(topic['doc']['sections'].get('知识点概括', [])).strip()


def chapter_summary(chapter: dict) -> str:
    return '\n'.join(chapter['doc']['sections'].get('概括总结', [])).strip()


def build_lookup(items_by_group: dict) -> Dict[str, dict]:
    lookup: Dict[str, dict] = {}
    for items in items_by_group.values():
        for item in items:
            lookup[item['id']] = item
    return lookup


def build_tree_lookup(node: dict) -> Dict[str, dict]:
    lookup: Dict[str, dict] = {}

    def visit(current: dict) -> None:
        lookup[current['id']] = current
        for child in current.get('children', []):
            visit(child)

    visit(node)
    return lookup


def device_page_range(start: int, end: int) -> dict:
    return {'desktop': [start, end], 'mobile': [start, end]}


def make_page(chapter_id: str, page_no: int, label: str, body_html: str, owner_id: str, owner_type: str, section_type: str, page_range: List[int]) -> dict:
    return {
        'id': f'{chapter_id}-p{page_no:02d}',
        'pageNo': page_no,
        'label': label,
        'html': body_html,
        'ownerId': owner_id,
        'ownerType': owner_type,
        'sectionType': section_type,
        'pageRange': page_range,
    }


def build_page_group(chapter_id: str, start_page_no: int, owner_id: str, owner_type: str, specs: List[dict]) -> Tuple[List[dict], int, List[int]]:
    group_pages: List[dict] = []
    page_no = start_page_no
    end_page_no = start_page_no + len(specs) - 1
    page_range = [start_page_no, end_page_no]
    for spec in specs:
        page = make_page(
            chapter_id,
            page_no,
            spec['label'],
            spec['html'],
            owner_id,
            owner_type,
            spec['sectionType'],
            page_range,
        )
        if spec.get('interactives'):
            page['interactives'] = spec['interactives']
        group_pages.append(page)
        page_no += 1
    return group_pages, page_no, page_range


def render_reader_tree(grade: dict, volume: dict, chapter: dict, page_output: Path, chapter_range: List[int], topic_page_ranges: Dict[str, List[int]]) -> str:
    chapter_links = []
    for chapter_item in volume['chapters']:
        if chapter_item['id'] == chapter['id']:
            topic_links = []
            for topic in chapter['topics']:
                topic_range = topic_page_ranges[topic['id']]
                topic_links.append(
                    f'<li><button class="reader-tree__node reader-tree__node--topic" type="button" '
                    f'data-tree-node data-owner-id="{topic["id"]}" data-target-page="{topic_range[0]}">'
                    f'<span>{html.escape(topic["title"])}' + '</span>'
                    + f'<span class="reader-tree__meta">第 {topic_range[0]}-{topic_range[1]} 页</span></button></li>'
                )
            chapter_links.append(f'''
<details class="reader-tree__group reader-tree__group--chapter" open>
  <summary class="reader-tree__summary"><span>{html.escape(chapter_item['title'])}</span><span class="reader-tree__meta">当前章节</span></summary>
  <div class="reader-tree__children">
    <button class="reader-tree__node reader-tree__node--chapter" type="button" data-tree-node data-owner-id="{chapter_item['id']}" data-target-page="{chapter_range[0]}">
      <span>章节导读与收束</span><span class="reader-tree__meta">第 {chapter_range[0]}-{chapter_range[1]} 页</span>
    </button>
    <ul class="reader-tree__topic-list">{''.join(topic_links)}</ul>
  </div>
</details>''')
            continue
        flip_href = rel_href(page_output, chapter_item['flipbook_output'])
        chapter_href = rel_href(page_output, chapter_item['output'])
        chapter_links.append(f'''
<details class="reader-tree__group reader-tree__group--chapter">
  <summary class="reader-tree__summary"><span>{html.escape(chapter_item['title'])}</span><span class="reader-tree__meta">其他章节</span></summary>
  <div class="reader-tree__children">
    <a class="reader-tree__link" href="{flip_href}">进入本章 Flipbook</a>
    <a class="reader-tree__link" href="{chapter_href}">查看章节总览</a>
  </div>
</details>''')
    grade_href = rel_href(page_output, grade['output'])
    volume_href = rel_href(page_output, volume['output'])
    return f'''
<div class="reader-sidebar__panel" data-reader-tree>
  <div class="reader-sidebar__header">
    <div>
      <div class="page-tag">树状目录</div>
      <h2>知识点结构</h2>
      <p>左侧目录按册次组织，点击当前章节节点可在右侧跳页，其他章节可直接切换阅读。</p>
    </div>
    <button class="btn btn--secondary reader-sidebar__close" type="button" data-tree-close>收起</button>
  </div>
  <div class="reader-sidebar__context">
    <a href="{grade_href}">{html.escape(grade['title'])}</a>
    <span> / </span>
    <a href="{volume_href}">{html.escape(volume['title'])}</a>
  </div>
  <div class="reader-tree">{''.join(chapter_links)}</div>
</div>'''


def build_manifest_and_tree(site_data: dict) -> Tuple[dict, dict]:
    manifest = {
        'grades': [],
        'volumes': [],
        'chapters': [],
        'topics': [],
        'counts': {
            'gradeCount': len(site_data['grades']),
            'volumeCount': 0,
            'chapterCount': 0,
            'topicCount': 0,
        }
    }
    tree = {
        'id': 'math',
        'type': 'root',
        'title': site_data['title'],
        'href': 'math/index.html',
        'children': [],
    }
    for grade in site_data['grades']:
        grade_href = f'math/{grade["id"]}/index.html'
        grade_entry = {
            'id': grade['id'],
            'title': grade['title'],
            'href': grade_href,
            'volumeIds': [],
            'chapterCount': 0,
            'topicCount': 0,
        }
        grade_node = {
            'id': grade['id'],
            'type': 'grade',
            'title': grade['title'],
            'href': grade_href,
            'children': [],
        }
        for volume in grade['volumes']:
            manifest['counts']['volumeCount'] += 1
            volume_href = f'math/{grade["id"]}/{volume["code"]}/index.html'
            volume_entry = {
                'id': volume['id'],
                'title': volume['title'],
                'gradeId': grade['id'],
                'href': volume_href,
                'chapterIds': [],
                'chapterCount': len(volume['chapters']),
                'topicCount': sum(len(chapter['topics']) for chapter in volume['chapters']),
            }
            volume_node = {
                'id': volume['id'],
                'type': 'volume',
                'title': volume['title'],
                'gradeId': grade['id'],
                'href': volume_href,
                'children': [],
            }
            grade_entry['volumeIds'].append(volume['id'])
            grade_entry['chapterCount'] += len(volume['chapters'])
            grade_entry['topicCount'] += volume_entry['topicCount']
            for chapter in volume['chapters']:
                manifest['counts']['chapterCount'] += 1
                chapter_href = f'math/{grade["id"]}/{volume["code"]}/{chapter["code"]}/index.html'
                flipbook_href = f'math/{grade["id"]}/{volume["code"]}/{chapter["code"]}/flipbook/index.html'
                chapter_entry = {
                    'id': chapter['id'],
                    'title': chapter['title'],
                    'gradeId': grade['id'],
                    'volumeId': volume['id'],
                    'href': chapter_href,
                    'flipbookHref': flipbook_href,
                    'summary': chapter_summary(chapter),
                    'order': chapter['order'],
                    'topicIds': [],
                }
                chapter_node = {
                    'id': chapter['id'],
                    'type': 'chapter',
                    'title': chapter['title'],
                    'gradeId': grade['id'],
                    'volumeId': volume['id'],
                    'href': chapter_href,
                    'flipbookHref': flipbook_href,
                    'summary': chapter_entry['summary'],
                    'children': [],
                }
                volume_entry['chapterIds'].append(chapter['id'])
                for topic in chapter['topics']:
                    manifest['counts']['topicCount'] += 1
                    topic_href = f'math/{grade["id"]}/{volume["code"]}/{chapter["code"]}/{topic["code"]}/index.html'
                    topic_entry = {
                        'id': topic['id'],
                        'title': topic['title'],
                        'gradeId': grade['id'],
                        'volumeId': volume['id'],
                        'chapterId': chapter['id'],
                        'href': topic_href,
                        'summary': topic_summary(topic),
                        'order': topic['order'],
                    }
                    topic_node = {
                        'id': topic['id'],
                        'type': 'topic',
                        'title': topic['title'],
                        'gradeId': grade['id'],
                        'volumeId': volume['id'],
                        'chapterId': chapter['id'],
                        'href': topic_href,
                        'summary': topic_entry['summary'],
                        'children': [],
                    }
                    chapter_entry['topicIds'].append(topic['id'])
                    chapter_node['children'].append(topic_node)
                    manifest['topics'].append(topic_entry)
                volume_node['children'].append(chapter_node)
                manifest['chapters'].append(chapter_entry)
            grade_node['children'].append(volume_node)
            manifest['volumes'].append(volume_entry)
        manifest['grades'].append(grade_entry)
        tree['children'].append(grade_node)
    tree['counts'] = manifest['counts']
    return manifest, tree


manifest, tree = build_manifest_and_tree(site)
manifest_lookup = build_lookup({key: manifest[key] for key in ['grades', 'volumes', 'chapters', 'topics']})
tree_lookup = build_tree_lookup(tree)
search_entries = []

for grade in site['grades']:
    for volume in grade['volumes']:
        for chapter in volume['chapters']:
            search_entries.append({
                'id': chapter['id'], 'type': 'chapter', 'title': chapter['title'], 'summary': chapter_summary(chapter),
                'grade': grade['title'], 'volume': volume['title'], 'href': f'../{grade["id"]}/{volume["code"]}/{chapter["code"]}/index.html'
            })
            for topic in chapter['topics']:
                example_lines, example_payloads = extract_interactive_payloads(topic['doc']['sections'].get('关联例题与解答分析', []), topic['source'])
                search_entries.append({
                    'id': topic['id'], 'type': 'topic', 'title': topic['title'], 'summary': topic_summary(topic),
                    'grade': grade['title'], 'volume': volume['title'], 'chapter': chapter['title'],
                    'href': f'../{grade["id"]}/{volume["code"]}/{chapter["code"]}/{topic["code"]}/index.html',
                    'exampleText': normalize_plain_text('\n'.join(example_lines)),
                    'keywords': collect_keywords(example_payloads),
                })

(CSS_DIR / 'main.css').write_text('''
:root {
  --color-bg: #ffffff;
  --color-bg-subtle: #f5f5f7;
  --color-bg-dark: #000000;
  --color-surface: #ffffff;
  --color-surface-alt: #fbfbfd;
  --color-surface-dark: #1d1d1f;
  --color-text: #1d1d1f;
  --color-text-secondary: rgba(0,0,0,0.8);
  --color-text-tertiary: rgba(0,0,0,0.56);
  --color-text-on-dark: #ffffff;
  --color-link: #0066cc;
  --color-accent: #0071e3;
  --color-accent-bright: #2997ff;
  --color-border-subtle: rgba(0,0,0,0.08);
  --color-focus: #0071e3;
  --radius-card: 12px;
  --radius-button: 999px;
  --radius-panel: 20px;
  --shadow-soft: 0 8px 30px rgba(0, 0, 0, 0.08);
  --shadow-medium: 0 12px 40px rgba(0, 0, 0, 0.12);
  --font-display: "SF Pro Display", "SF Pro Text", "PingFang SC", "Helvetica Neue", Helvetica, Arial, sans-serif;
  --font-body: "SF Pro Text", "PingFang SC", "Helvetica Neue", Helvetica, Arial, sans-serif;
  --page-max: 1180px;
  --reading-max: 860px;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; font-family: var(--font-body); color: var(--color-text); background: linear-gradient(180deg, #fff 0%, #f6f6f8 100%); }
a { color: var(--color-link); text-decoration: none; }
a:hover { text-decoration: underline; }
img { max-width: 100%; display: block; }
code { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; background: rgba(0,0,0,0.04); border-radius: 6px; padding: 0.1em 0.35em; }
.site-header { position: sticky; top: 0; z-index: 30; background: rgba(255,255,255,0.8); backdrop-filter: saturate(180%) blur(20px); border-bottom: 1px solid var(--color-border-subtle); }
.site-header__inner { max-width: var(--page-max); margin: 0 auto; padding: 0 24px; min-height: 52px; display: flex; align-items: center; justify-content: space-between; }
.site-header__brand { font-family: var(--font-display); font-size: 17px; font-weight: 600; color: var(--color-text); }
.site-header__nav { display: flex; gap: 18px; font-size: 14px; }
.page-shell { max-width: var(--page-max); margin: 0 auto; padding: 40px 24px 80px; }
.hero { padding: 72px 24px; border-radius: 28px; background: var(--color-bg-dark); color: var(--color-text-on-dark); margin-bottom: 28px; box-shadow: var(--shadow-medium); }
.hero--light { background: var(--color-bg-subtle); color: var(--color-text); }
.hero h1 { margin: 0 0 12px; font-size: clamp(2.2rem, 4vw, 3.4rem); line-height: 1.08; font-family: var(--font-display); }
.hero p { max-width: 780px; margin: 0; color: inherit; opacity: 0.9; line-height: 1.65; }
.hero__actions { margin-top: 28px; display: flex; gap: 12px; flex-wrap: wrap; }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; min-height: 40px; padding: 0 18px; border-radius: var(--radius-button); border: 1px solid transparent; font-size: 14px; font-weight: 500; text-decoration: none; cursor: pointer; }
.btn--primary { background: var(--color-accent); color: #fff; }
.btn--secondary { background: #fff; color: var(--color-text); border-color: var(--color-border-subtle); }
.btn--ghost { background: transparent; color: inherit; border-color: rgba(255,255,255,0.32); }
.cards-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 20px; }
.card { background: rgba(255,255,255,0.96); border: 1px solid var(--color-border-subtle); border-radius: var(--radius-panel); padding: 24px; box-shadow: var(--shadow-soft); }
.card h2, .card h3 { margin-top: 0; }
.card p { color: var(--color-text-secondary); line-height: 1.7; }
.section-card { background: rgba(255,255,255,0.95); border: 1px solid var(--color-border-subtle); border-radius: 24px; padding: 28px; margin-bottom: 20px; box-shadow: var(--shadow-soft); }
.section-card h2 { margin-top: 0; font-family: var(--font-display); font-size: 1.6rem; }
.prose { max-width: var(--reading-max); }
.prose p, .prose li { line-height: 1.72; color: var(--color-text-secondary); }
.prose ul, .prose ol { padding-left: 1.3rem; }
.prose h2, .prose h3 { font-family: var(--font-display); color: var(--color-text); }
.diagram-block { background: var(--color-surface-alt); border-radius: 20px; padding: 20px; border: 1px solid var(--color-border-subtle); margin: 16px 0; }
.example-block { background: rgba(0, 113, 227, 0.06); border: 1px solid rgba(0,113,227,0.16); }
.meta-list { display: flex; flex-wrap: wrap; gap: 10px 14px; margin: 0 0 18px; padding: 0; list-style: none; color: var(--color-text-tertiary); font-size: 14px; }
.meta-list li { padding: 6px 10px; background: rgba(0,0,0,0.03); border-radius: 999px; }
.breadcrumbs { margin: 0 0 18px; color: var(--color-text-tertiary); font-size: 14px; }
.breadcrumbs a { color: var(--color-text-tertiary); }
.toc-list, .topic-nav { display: grid; gap: 12px; padding: 0; list-style: none; }
.toc-list a, .topic-nav a { display: block; padding: 16px 18px; border-radius: 16px; background: rgba(255,255,255,0.96); border: 1px solid var(--color-border-subtle); box-shadow: var(--shadow-soft); }
.search-panel { margin-bottom: 24px; }
.search-input { width: 100%; min-height: 48px; border-radius: 14px; border: 1px solid var(--color-border-subtle); padding: 0 16px; font-size: 16px; background: #fff; }
.search-results { display: grid; gap: 14px; }
.search-empty { color: var(--color-text-tertiary); }
.flipbook-page { background: rgba(255,255,255,0.98); border: 1px solid var(--color-border-subtle); border-radius: 26px; padding: 28px; min-height: 520px; box-shadow: var(--shadow-soft); }
.flipbook-shell { max-width: var(--page-max); margin: 0 auto; }
.flipbook-layout { display: grid; grid-template-columns: minmax(260px, 320px) minmax(0, 1fr); gap: 24px; align-items: start; }
.reader-main { min-width: 0; }
.reader-sidebar { position: sticky; top: 84px; }
.reader-sidebar__panel { background: rgba(255,255,255,0.92); border: 1px solid var(--color-border-subtle); border-radius: 24px; padding: 20px; box-shadow: var(--shadow-soft); backdrop-filter: saturate(180%) blur(20px); }
.reader-sidebar__header { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 16px; }
.reader-sidebar__header h2 { margin: 8px 0 6px; font-family: var(--font-display); font-size: 1.25rem; }
.reader-sidebar__header p { margin: 0; color: var(--color-text-tertiary); line-height: 1.6; font-size: 14px; }
.reader-sidebar__context { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 16px; color: var(--color-text-tertiary); font-size: 14px; }
.reader-sidebar__close { display: none; }
.reader-tree { display: grid; gap: 12px; }
.reader-tree__group { margin: 0; border: 1px solid var(--color-border-subtle); border-radius: 18px; background: rgba(255,255,255,0.82); overflow: hidden; }
.reader-tree__summary { list-style: none; cursor: pointer; padding: 14px 16px; display: flex; align-items: center; justify-content: space-between; gap: 12px; font-weight: 600; }
.reader-tree__summary::-webkit-details-marker { display: none; }
.reader-tree__children { display: grid; gap: 10px; padding: 0 12px 12px; }
.reader-tree__link, .reader-tree__node { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 12px; text-align: left; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--color-border-subtle); background: rgba(245,245,247,0.9); color: var(--color-text); font: inherit; text-decoration: none; cursor: pointer; }
.reader-tree__node:hover, .reader-tree__link:hover { text-decoration: none; border-color: rgba(0,113,227,0.28); }
.reader-tree__node.is-active { border-color: rgba(0,113,227,0.48); background: rgba(0,113,227,0.10); box-shadow: inset 0 0 0 1px rgba(0,113,227,0.18); }
.reader-tree__meta { color: var(--color-text-tertiary); font-size: 12px; white-space: nowrap; }
.reader-tree__topic-list { display: grid; gap: 10px; padding: 0; margin: 0; list-style: none; }
.reader-tree__drawer-toggle { display: none; }
.reader-sidebar__backdrop { display: none; }
.interactive-widget { margin-top: 16px; padding: 18px; border-radius: 18px; border: 1px solid rgba(0,113,227,0.18); background: rgba(255,255,255,0.82); min-height: 120px; }
.interactive-widget h3 { margin: 0 0 10px; font-size: 1rem; }
.interactive-widget p { margin: 0 0 12px; line-height: 1.65; color: var(--color-text-secondary); }
.interactive-widget__steps { margin: 0 0 12px; padding-left: 1.2rem; }
.interactive-widget__steps li { margin-bottom: 8px; }
.interactive-widget__actions { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 10px; }
.interactive-widget__hint { padding: 10px 12px; border-radius: 12px; background: rgba(0,0,0,0.04); color: var(--color-text-secondary); }
.interactive-widget__form { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.interactive-widget__input { min-width: 180px; min-height: 40px; padding: 0 12px; border-radius: 12px; border: 1px solid var(--color-border-subtle); font: inherit; }
.interactive-widget__feedback { min-height: 24px; color: var(--color-text-secondary); }
.interactive-widget__feedback.is-correct { color: #157347; }
.interactive-widget__feedback.is-wrong { color: #b42318; }
.flipbook-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 18px; flex-wrap: wrap; }
.flipbook-counter { color: var(--color-text-tertiary); font-size: 14px; }
.flipbook-desktop { display: block; }
.flipbook-mobile { display: none; }
.flipbook-mobile__track { display: grid; grid-auto-flow: column; grid-auto-columns: 100%; overflow-x: auto; gap: 16px; scroll-snap-type: x mandatory; padding-bottom: 8px; }
.flipbook-mobile__track .flipbook-page { scroll-snap-align: start; min-height: 420px; }
.page-tag { display: inline-flex; padding: 6px 12px; border-radius: 999px; background: rgba(0,0,0,0.05); color: var(--color-text-tertiary); font-size: 13px; margin-bottom: 14px; }
.site-footer { max-width: var(--page-max); margin: 0 auto; padding: 12px 24px 60px; color: var(--color-text-tertiary); font-size: 13px; }
.kpi-row { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 20px; }
.kpi { padding: 10px 14px; border-radius: 18px; background: rgba(255,255,255,0.1); color: inherit; border: 1px solid rgba(255,255,255,0.16); }
@media (max-width: 1023px) {
  .flipbook-layout { display: block; }
  .reader-tree__drawer-toggle { display: inline-flex; }
  .reader-sidebar { display: none; position: fixed; inset: 0 auto 0 0; width: min(86vw, 340px); max-width: 340px; padding: 16px 12px; z-index: 60; overflow-y: auto; }
  .reader-sidebar.is-open { display: block; }
  .reader-sidebar__panel { min-height: calc(100vh - 32px); }
  .reader-sidebar__close { display: inline-flex; }
  .reader-sidebar__backdrop { position: fixed; inset: 0; z-index: 50; border: 0; background: rgba(0,0,0,0.28); }
  .reader-sidebar__backdrop.is-open { display: block; }
  .flipbook-desktop { display: none; }
  .flipbook-mobile { display: block; }
  .hero { padding: 56px 20px; }
  .page-shell { padding: 28px 16px 56px; }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  * { transition: none !important; animation: none !important; }
}
''', encoding='utf-8')

(JS_DIR / 'site.js').write_text('''
window.addEventListener('DOMContentLoaded', () => {
  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  footer.innerHTML = '<div>Generated from <code>content/math</code> · Apple-inspired educational reading UI</div>';
  document.body.appendChild(footer);
});
''', encoding='utf-8')

(JS_DIR / 'reader.js').write_text('''
window.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-reader]').forEach((reader) => {
    const desktopPages = Array.from(reader.querySelectorAll('[data-page-desktop]'));
    const mobilePages = Array.from(reader.querySelectorAll('[data-page-mobile]'));
    const pages = desktopPages.length ? desktopPages : mobilePages;
    if (!pages.length) return;
    const prev = reader.querySelector('[data-action="prev"]');
    const next = reader.querySelector('[data-action="next"]');
    const counter = reader.querySelector('[data-counter]');
    const mobileTrack = reader.querySelector('[data-mobile-track]');
    const treeNodes = Array.from(reader.querySelectorAll('[data-tree-node]'));
    const treeToggle = reader.querySelector('[data-tree-toggle]');
    const treePanel = reader.querySelector('[data-tree-panel]');
    const treeClosers = Array.from(reader.querySelectorAll('[data-tree-close]'));
    const treeBackdrop = reader.querySelector('[data-tree-backdrop]');
    const storageKey = reader.getAttribute('data-storage-key') || '';
    let current = 0;
    let syncingMobile = false;
    const saved = storageKey ? Number(localStorage.getItem(storageKey)) : NaN;
    if (!Number.isNaN(saved) && saved >= 0 && saved < pages.length) current = saved;
    const closeTree = () => {
      treePanel?.classList.remove('is-open');
      treeBackdrop?.classList.remove('is-open');
      if (treeToggle) treeToggle.setAttribute('aria-expanded', 'false');
    };
    const openTree = () => {
      treePanel?.classList.add('is-open');
      treeBackdrop?.classList.add('is-open');
      if (treeToggle) treeToggle.setAttribute('aria-expanded', 'true');
    };
    const syncDesktop = () => {
      desktopPages.forEach((page, index) => { page.hidden = index !== current; });
    };
    const syncMobile = (behavior = 'auto') => {
      if (!mobilePages.length) return;
      syncingMobile = true;
      mobilePages[current]?.scrollIntoView({ behavior, block: 'nearest', inline: 'start' });
      window.setTimeout(() => { syncingMobile = false; }, behavior === 'smooth' ? 240 : 80);
    };
    const syncTree = () => {
      const ownerId = pages[current]?.dataset.ownerId || '';
      treeNodes.forEach((node) => {
        node.classList.toggle('is-active', node.dataset.ownerId === ownerId);
      });
    };
    const render = (options = {}) => {
      const shouldScrollMobile = Boolean(options.scrollMobile);
      const behavior = options.behavior || 'auto';
      syncDesktop();
      if (counter) counter.textContent = `${current + 1} / ${pages.length}`;
      if (prev) prev.disabled = current === 0;
      if (next) next.disabled = current === pages.length - 1;
      if (storageKey) localStorage.setItem(storageKey, String(current));
      syncTree();
      if (shouldScrollMobile) syncMobile(behavior);
    };
    prev?.addEventListener('click', () => {
      if (current > 0) {
        current -= 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
    });
    next?.addEventListener('click', () => {
      if (current < pages.length - 1) {
        current += 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
    });
    treeToggle?.addEventListener('click', () => {
      if (treePanel?.classList.contains('is-open')) closeTree();
      else openTree();
    });
    treeClosers.forEach((closer) => closer.addEventListener('click', closeTree));
    treeNodes.forEach((node) => {
      node.addEventListener('click', () => {
        const target = Number(node.dataset.targetPage || '1');
        if (!Number.isNaN(target) && target >= 1 && target <= pages.length) {
          current = target - 1;
          render({ scrollMobile: true, behavior: 'smooth' });
          closeTree();
        }
      });
    });
    document.addEventListener('keydown', (event) => {
      if (event.target instanceof HTMLElement && ['INPUT', 'TEXTAREA'].includes(event.target.tagName)) return;
      if (event.key === 'Escape') closeTree();
      if (event.key === 'ArrowLeft' && current > 0) {
        current -= 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
      if (event.key === 'ArrowRight' && current < pages.length - 1) {
        current += 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
    });
    mobileTrack?.addEventListener('scroll', () => {
      if (syncingMobile) return;
      let nextIndex = current;
      let minOffset = Number.POSITIVE_INFINITY;
      mobilePages.forEach((page, index) => {
        const offset = Math.abs(page.offsetLeft - mobileTrack.scrollLeft);
        if (offset < minOffset) {
          minOffset = offset;
          nextIndex = index;
        }
      });
      if (nextIndex !== current) {
        current = nextIndex;
        render({ scrollMobile: false });
      }
    }, { passive: true });
    render({ scrollMobile: false });
    if (mobilePages.length && window.matchMedia('(max-width: 1023px)').matches) {
      syncMobile('auto');
    }
  });
});
''', encoding='utf-8')

(JS_DIR / 'interactive.js').write_text('''
window.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('script[data-interactive-payload]').forEach((script) => {
    const interactiveId = script.getAttribute('data-interactive-payload') || '';
    const mount = document.querySelector(`[data-interactive-id="${interactiveId}"]`);
    if (!mount) return;
    let payload = null;
    try {
      payload = JSON.parse(script.textContent || '{}');
    } catch (error) {
      return;
    }
    const normalizedAnswers = (payload.acceptedAnswers || []).map((item) => String(item).trim().toLowerCase());
    let stepIndex = 0;
    let hintVisible = false;
    const render = (feedback = '') => {
      const revealedSteps = (payload.steps || []).slice(0, stepIndex).map((step) => `<li>${step}</li>`).join('');
      mount.innerHTML = `
        <h3>互动练习</h3>
        <p>${payload.prompt || ''}</p>
        <div class="interactive-widget__actions">
          <button class="btn btn--secondary" type="button" data-interactive-reveal>${stepIndex >= (payload.steps || []).length ? '已全部展开' : '下一步提示'}</button>
          <button class="btn btn--secondary" type="button" data-interactive-hint>${hintVisible ? '隐藏提示' : '查看提示'}</button>
        </div>
        <ol class="interactive-widget__steps">${revealedSteps}</ol>
        ${hintVisible ? `<div class="interactive-widget__hint">${payload.hint || ''}</div>` : ''}
        <div class="interactive-widget__form">
          <input class="interactive-widget__input" type="text" placeholder="${payload.answerPrompt || '输入答案'}" data-interactive-input />
          <button class="btn btn--primary" type="button" data-interactive-check>校验答案</button>
        </div>
        <div class="interactive-widget__feedback">${feedback}</div>
      `;
      mount.querySelector('[data-interactive-reveal]')?.addEventListener('click', () => {
        stepIndex = Math.min(stepIndex + 1, (payload.steps || []).length);
        render();
      });
      mount.querySelector('[data-interactive-hint]')?.addEventListener('click', () => {
        hintVisible = !hintVisible;
        render();
      });
      mount.querySelector('[data-interactive-check]')?.addEventListener('click', () => {
        const input = mount.querySelector('[data-interactive-input]');
        const answer = String(input?.value || '').trim().toLowerCase();
        const hit = normalizedAnswers.includes(answer);
        const message = hit ? '答案正确，可以继续查看完整步骤。' : '答案未命中，可结合提示与分步解答继续尝试。';
        render(`<span class="${hit ? 'interactive-widget__feedback is-correct' : 'interactive-widget__feedback is-wrong'}">${message}</span>`);
      });
    };
    render();
  });
});
''', encoding='utf-8')

(JS_DIR / 'search.js').write_text('''
window.addEventListener('DOMContentLoaded', async () => {
  const form = document.querySelector('[data-search-form]');
  const input = document.querySelector('[data-search-input]');
  const results = document.querySelector('[data-search-results]');
  if (!form || !input || !results) return;
  let entries = [];
  try {
    const response = await fetch('../_data/search-core.json');
    entries = await response.json();
  } catch (error) {
    results.innerHTML = '<p class="search-empty">搜索索引加载失败，请通过本地静态服务访问 html 目录。</p>';
    return;
  }
  const render = (items) => {
    if (!items.length) {
      results.innerHTML = '<p class="search-empty">未找到匹配内容。</p>';
      return;
    }
    results.innerHTML = items.map((item) => {
      const keywords = Array.isArray(item.keywords) && item.keywords.length ? `<p class="search-empty">关键词：${item.keywords.slice(0, 4).join(' / ')}</p>` : '';
      const exampleText = item.exampleText ? `<p>${item.exampleText}</p>` : '';
      return `\n<article class="card">\n  <div class="page-tag">${item.type === 'chapter' ? '章节' : '知识点'} · ${item.grade} · ${item.volume || ''}</div>\n  <h2><a href="${item.href}">${item.title}</a></h2>\n  <p>${item.summary || ''}</p>\n  ${exampleText}\n  ${keywords}\n</article>`;
    }).join('');
  };
  const run = () => {
    const keyword = input.value.trim().toLowerCase();
    if (!keyword) {
      render(entries.slice(0, 16));
      return;
    }
    const matches = entries.filter((item) => [item.title, item.summary || '', item.chapter || '', item.grade || '', item.volume || '', item.exampleText || '', ...(item.keywords || [])].join(' ').toLowerCase().includes(keyword));
    render(matches.slice(0, 60));
  };
  form.addEventListener('submit', (event) => { event.preventDefault(); run(); });
  input.addEventListener('input', run);
  render(entries.slice(0, 16));
});
''', encoding='utf-8')

(DATA_DIR / 'search-core.json').write_text(json.dumps(search_entries, ensure_ascii=False, indent=2), encoding='utf-8')

root_body = '''
<main class="page-shell">
  <section class="hero">
    <h1>初中数学 Flipbooks</h1>
    <p>基于 <code>content/math</code> 自动生成的静态学习站点，支持章节总览、知识点页、章节级 flipbook 与移动端 slipbook。</p>
    <div class="hero__actions">
      <a class="btn btn--primary" href="math/index.html">进入内容首页</a>
      <a class="btn btn--ghost" href="math/search.html">搜索知识点</a>
    </div>
  </section>
</main>
'''
write_page(HTML_ROOT / 'index.html', page_shell(HTML_ROOT / 'index.html', '初中数学 Flipbooks', root_body))

math_cards = []
for grade in site['grades']:
    total_chapters = sum(len(v['chapters']) for v in grade['volumes'])
    total_topics = sum(len(c['topics']) for v in grade['volumes'] for c in v['chapters'])
    href = rel_href(HTML_ROOT / 'math' / 'index.html', grade['output'])
    math_cards.append(f'''<article class="card"><div class="page-tag">{grade['id'].upper()}</div><h2>{html.escape(grade['title'])}</h2><p>覆盖 {total_chapters} 个章节、{total_topics} 个知识点，支持目录浏览与章节翻页阅读。</p><a class="btn btn--primary" href="{href}">进入{html.escape(grade['title'])}</a></article>''')
math_body = f'''
<main class="page-shell">
  <section class="hero">
    <h1>Apple-inspired 数学阅读体验</h1>
    <p>以 Apple 风格的留白、层级和弱强调色为参考，为初中数学知识点生成可索引、可翻页、可连续学习的 HTML flipbooks。</p>
    <div class="hero__actions">
      <a class="btn btn--primary" href="search.html">搜索知识点</a>
      <a class="btn btn--ghost" href="../_data/manifest.json">查看 Manifest</a>
    </div>
    <div class="kpi-row"><div class="kpi">3 个年级</div><div class="kpi">6 个册次</div><div class="kpi">29 个章节</div><div class="kpi">134 个知识点</div></div>
  </section>
  <section class="cards-grid">{''.join(math_cards)}</section>
</main>
'''
write_page(HTML_ROOT / 'math' / 'index.html', page_shell(HTML_ROOT / 'math' / 'index.html', '内容首页', math_body))

search_body = '''
<main class="page-shell">
  <section class="hero hero--light">
    <h1>搜索知识点</h1>
    <p>按标题、摘要、章节和册次快速定位知识点与章节入口。</p>
  </section>
  <section class="section-card search-panel"><form data-search-form><input class="search-input" data-search-input placeholder="例如：勾股定理、相似三角形、二次函数" /></form></section>
  <section class="search-results" data-search-results></section>
</main>
'''
write_page(HTML_ROOT / 'math' / 'search.html', page_shell(HTML_ROOT / 'math' / 'search.html', '搜索', search_body, extra_scripts=[JS_DIR / 'search.js']))

for grade in site['grades']:
    grade_cards = []
    for volume in grade['volumes']:
        href = rel_href(grade['output'], volume['output'])
        grade_cards.append(f'''<article class="card"><div class="page-tag">{volume['code'].upper()}</div><h2>{html.escape(volume['title'])}</h2><p>共 {len(volume['chapters'])} 个章节，可进入章节总览或 flipbook 阅读模式。</p><a class="btn btn--primary" href="{href}">查看册次</a></article>''')
    grade_body = f'''
<main class="page-shell">
  {breadcrumb_html([('首页', rel_to_math_root(grade['output'])), (grade['title'], '#')])}
  <section class="hero hero--light"><h1>{html.escape(grade['title'])}</h1><p>按册次浏览，进入章节总览或章节级 flipbook / slipbook 阅读模式。</p></section>
  <section class="cards-grid">{''.join(grade_cards)}</section>
</main>
'''
    write_page(grade['output'], page_shell(grade['output'], grade['title'], grade_body))

    for volume in grade['volumes']:
        chapter_cards = []
        for chapter in volume['chapters']:
            href = rel_href(volume['output'], chapter['output'])
            flip_href = rel_href(volume['output'], chapter['flipbook_output'])
            chapter_cards.append(f'''<article class="card"><div class="page-tag">{chapter['code'].upper()}</div><h2>{html.escape(chapter['title'])}</h2><p>{html.escape(chapter_summary(chapter))}</p><div class="hero__actions"><a class="btn btn--primary" href="{href}">章节总览</a><a class="btn btn--secondary" href="{flip_href}">Flipbook</a></div></article>''')
        volume_body = f'''
<main class="page-shell">
  {breadcrumb_html([('首页', rel_to_math_root(volume['output'])), (grade['title'], rel_href(volume['output'], grade['output'])), (volume['title'], '#')])}
  <section class="hero hero--light"><h1>{html.escape(volume['title'])}</h1><p>共 {len(volume['chapters'])} 个章节，可逐章进入总览页和翻页阅读模式。</p></section>
  <section class="cards-grid">{''.join(chapter_cards)}</section>
</main>
'''
        write_page(volume['output'], page_shell(volume['output'], volume['title'], volume_body))

        for chapter in volume['chapters']:
            sections = chapter['doc']['sections']
            chapter_breadcrumbs = breadcrumb_html([
                ('首页', rel_to_math_root(chapter['output'])),
                (grade['title'], rel_href(chapter['output'], grade['output'])),
                (volume['title'], rel_href(chapter['output'], volume['output'])),
                (chapter['title'], '#')
            ])
            topic_links = []
            for topic in chapter['topics']:
                href = rel_href(chapter['output'], topic['output'])
                topic_links.append(f'<li><a href="{href}"><strong>{html.escape(topic["title"])}' + '</strong><br /><span>' + f'{html.escape(topic_summary(topic))}</span></a></li>')
            diagram_html = markdown_fragment_to_html(sections.get('几何示意图', []), chapter['output'], chapter['source']) if '几何示意图' in sections else ''
            chapter_body = f'''
<main class="page-shell">
  {chapter_breadcrumbs}
  <section class="hero"><h1>{html.escape(chapter['title'])}</h1><p>{html.escape(chapter_summary(chapter))}</p><div class="hero__actions"><a class="btn btn--primary" href="{rel_href(chapter['output'], chapter['flipbook_output'])}">进入 Flipbook</a><a class="btn btn--ghost" href="#topic-list">查看知识点目录</a></div></section>
  <section class="section-card prose"><h2>概括总结</h2>{markdown_fragment_to_html(sections.get('概括总结', []), chapter['output'], chapter['source'])}</section>
  {f'<section class="section-card prose"><h2>几何示意图</h2>{diagram_html}</section>' if diagram_html else ''}
  <section class="section-card prose"><h2>详细讲解</h2>{markdown_fragment_to_html(sections.get('详细讲解', []), chapter['output'], chapter['source'])}</section>
  <section class="section-card prose example-block"><h2>示例与解答分析</h2>{markdown_fragment_to_html(sections.get('示例与解答分析', []), chapter['output'], chapter['source'])}</section>
  <section class="section-card"><h2 id="topic-list">单知识点目录</h2><ul class="toc-list">{''.join(topic_links)}</ul></section>
</main>
'''
            write_page(chapter['output'], page_shell(chapter['output'], chapter['title'], chapter_body))

            pages = []
            page_no = 1
            chapter_specs = [{
                'label': '章节封面',
                'sectionType': 'cover',
                'html': f'<div class="page-tag">章节封面</div><h2>{html.escape(chapter["title"])}' + f'</h2><p>{html.escape(chapter_summary(chapter))}</p>'
            }]
            if '概括总结' in sections:
                chapter_specs.append({
                    'label': '章节概括',
                    'sectionType': 'chapter-summary',
                    'html': f'<div class="page-tag">章节概括</div>{markdown_fragment_to_html(sections.get("概括总结", []), chapter["flipbook_output"], chapter["source"])}'
                })
            if '详细讲解' in sections:
                chapter_specs.append({
                    'label': '章节详解',
                    'sectionType': 'chapter-detail',
                    'html': f'<div class="page-tag">章节详解</div>{markdown_fragment_to_html(sections.get("详细讲解", []), chapter["flipbook_output"], chapter["source"])}'
                })
            chapter_pages, page_no, chapter_intro_range = build_page_group(chapter['id'], page_no, chapter['id'], 'chapter', chapter_specs)
            pages.extend(chapter_pages)
            topic_page_ranges: Dict[str, List[int]] = {}
            for topic in chapter['topics']:
                tsections = topic['doc']['sections']
                combo = []
                combo.extend(tsections.get('知识点概括', []))
                combo.extend([''])
                combo.extend(tsections.get('关联章节总结', []))
                summary_html = markdown_fragment_to_html(combo, chapter['flipbook_output'], topic['source'])
                if '几何示意图' in tsections:
                    summary_html += markdown_fragment_to_html(tsections.get('几何示意图', []), chapter['flipbook_output'], topic['source'])
                example_html = ''
                example_interactives: List[dict] = []
                if '关联例题与解答分析' in tsections:
                    example_html, example_interactives, _, _ = render_interactive_section(tsections.get('关联例题与解答分析', []), chapter['flipbook_output'], topic['source'])
                topic_specs = [{
                    'label': topic['title'],
                    'sectionType': 'topic-summary',
                    'html': f'<div class="page-tag">知识点</div><h2>{html.escape(topic["title"])}' + f'</h2>{summary_html}'
                }]
                if '详细讲解' in tsections:
                    topic_specs.append({
                        'label': topic['title'] + ' · 讲解',
                        'sectionType': 'topic-detail',
                        'html': f'<div class="page-tag">详细讲解</div><h2>{html.escape(topic["title"])}' + f'</h2>{markdown_fragment_to_html(tsections.get("详细讲解", []), chapter["flipbook_output"], topic["source"])}'
                    })
                if '关联例题与解答分析' in tsections:
                    topic_specs.append({
                        'label': topic['title'] + ' · 示例',
                        'sectionType': 'topic-example',
                        'html': f'<div class="page-tag">例题解析</div><h2>{html.escape(topic["title"])}' + f'</h2>{example_html}',
                        'interactives': example_interactives,
                    })
                topic_pages, page_no, topic_range = build_page_group(chapter['id'], page_no, topic['id'], 'topic', topic_specs)
                topic_page_ranges[topic['id']] = topic_range
                pages.extend(topic_pages)
            closing_pages, page_no, chapter_outro_range = build_page_group(chapter['id'], page_no, chapter['id'], 'chapter', [{
                'label': '章节收束',
                'sectionType': 'chapter-outro',
                'html': '<div class="page-tag">继续学习</div><h2>继续学习</h2><p>可以返回章节目录复习知识点，或继续进入下一章节。</p>'
            }])
            pages.extend(closing_pages)
            chapter_range = [1, pages[-1]['pageNo']]
            manifest_lookup[chapter['id']]['pageRange'] = device_page_range(chapter_range[0], chapter_range[1])
            tree_lookup[chapter['id']]['pageRange'] = device_page_range(chapter_range[0], chapter_range[1])
            manifest_lookup[chapter['id']]['sectionRanges'] = {
                'intro': device_page_range(chapter_intro_range[0], chapter_intro_range[1]),
                'outro': device_page_range(chapter_outro_range[0], chapter_outro_range[1]),
            }
            tree_lookup[chapter['id']]['sectionRanges'] = manifest_lookup[chapter['id']]['sectionRanges']
            for topic in chapter['topics']:
                topic_range = topic_page_ranges[topic['id']]
                manifest_lookup[topic['id']]['pageRange'] = device_page_range(topic_range[0], topic_range[1])
                tree_lookup[topic['id']]['pageRange'] = device_page_range(topic_range[0], topic_range[1])
            reader_tree_html = render_reader_tree(grade, volume, chapter, chapter['flipbook_output'], chapter_range, topic_page_ranges)
            desktop_json = PAGE_DATA_DIR / f'{chapter["id"]}.desktop.json'
            mobile_json = PAGE_DATA_DIR / f'{chapter["id"]}.mobile.json'
            desktop_json.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding='utf-8')
            mobile_json.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding='utf-8')
            desktop_pages = ''.join([
                f'<article class="flipbook-page prose" data-page-desktop data-page-no="{p["pageNo"]}" '
                f'data-owner-id="{p["ownerId"]}" data-owner-type="{p["ownerType"]}" '
                f'data-section-type="{p["sectionType"]}" hidden><div class="page-tag">第 {p["pageNo"]} 页 · {html.escape(p["label"])}'
                + f'</div>{p["html"]}</article>'
                for p in pages
            ])
            mobile_pages = ''.join([
                f'<article class="flipbook-page prose" data-page-mobile data-page-no="{p["pageNo"]}" '
                f'data-owner-id="{p["ownerId"]}" data-owner-type="{p["ownerType"]}" '
                f'data-section-type="{p["sectionType"]}"><div class="page-tag">第 {p["pageNo"]} 页 · {html.escape(p["label"])}'
                + f'</div>{p["html"]}</article>'
                for p in pages
            ])
            flipbook_body = f'''
<main class="page-shell">
  {breadcrumb_html([('首页', rel_to_math_root(chapter['flipbook_output'])), (grade['title'], rel_href(chapter['flipbook_output'], grade['output'])), (volume['title'], rel_href(chapter['flipbook_output'], volume['output'])), (chapter['title'], rel_href(chapter['flipbook_output'], chapter['output'])), ('Flipbook', '#')])}
  <section class="hero hero--light"><h1>{html.escape(chapter['title'])} · Flipbook</h1><p>桌面端提供章节级翻页阅读，移动端自动退化为 scroll-snap slipbook。</p><div class="hero__actions"><a class="btn btn--secondary" href="{rel_href(chapter['flipbook_output'], chapter['output'])}">返回章节总览</a></div></section>
  <section class="flipbook-shell" data-reader data-storage-key="reading::{chapter['id']}">
    <div class="flipbook-toolbar"><div class="hero__actions"><button class="btn btn--secondary" type="button" data-tree-toggle aria-expanded="false">目录</button><button class="btn btn--secondary" type="button" data-action="prev">上一页</button><button class="btn btn--primary" type="button" data-action="next">下一页</button></div><div class="flipbook-counter" data-counter></div></div>
    <div class="flipbook-layout">
      <aside class="reader-sidebar" data-tree-panel>{reader_tree_html}</aside>
      <button class="reader-sidebar__backdrop" type="button" data-tree-close data-tree-backdrop aria-label="关闭目录"></button>
      <div class="reader-main"><div class="flipbook-desktop">{desktop_pages}</div><div class="flipbook-mobile"><div class="flipbook-mobile__track" data-mobile-track>{mobile_pages}</div></div></div>
    </div>
  </section>
</main>
'''
            flipbook_scripts = [JS_DIR / 'reader.js']
            if any(page.get('interactives') for page in pages):
                flipbook_scripts.append(JS_DIR / 'interactive.js')
            write_page(chapter['flipbook_output'], page_shell(chapter['flipbook_output'], chapter['title'] + ' Flipbook', flipbook_body, page_class='reader-page', extra_scripts=flipbook_scripts))

            for idx, topic in enumerate(chapter['topics']):
                prev_topic = chapter['topics'][idx - 1] if idx > 0 else None
                next_topic = chapter['topics'][idx + 1] if idx + 1 < len(chapter['topics']) else None
                tsections = topic['doc']['sections']
                diagram_html = markdown_fragment_to_html(tsections.get('几何示意图', []), topic['output'], topic['source']) if '几何示意图' in tsections else ''
                topic_example_html, topic_interactives, _, _ = render_interactive_section(tsections.get('关联例题与解答分析', []), topic['output'], topic['source']) if '关联例题与解答分析' in tsections else ('', [], '', [])
                nav_links = []
                if prev_topic:
                    nav_links.append(f'<a href="{rel_href(topic["output"], prev_topic["output"])}">← 上一个：{html.escape(prev_topic["title"])}' + '</a>')
                nav_links.append(f'<a href="{rel_href(topic["output"], chapter["flipbook_output"])}">进入章节 Flipbook' + '</a>')
                if next_topic:
                    nav_links.append(f'<a href="{rel_href(topic["output"], next_topic["output"])}">下一个：{html.escape(next_topic["title"])} →' + '</a>')
                topic_body = f'''
<main class="page-shell">
  {breadcrumb_html([('首页', rel_to_math_root(topic['output'])), (grade['title'], rel_href(topic['output'], grade['output'])), (volume['title'], rel_href(topic['output'], volume['output'])), (chapter['title'], rel_href(topic['output'], chapter['output'])), (topic['title'], '#')])}
  <section class="hero hero--light"><h1>{html.escape(topic['title'])}</h1><p>{html.escape(topic_summary(topic))}</p></section>
  <ul class="meta-list"><li><a href="{rel_href(topic['output'], chapter['output'])}">所属章节</a></li><li><a href="{rel_href(topic['output'], volume['output'])}">所属册次</a></li><li><a href="{rel_href(topic['output'], grade['output'])}">所属年级</a></li></ul>
  <section class="section-card prose"><h2>知识点概括</h2>{markdown_fragment_to_html(tsections.get('知识点概括', []), topic['output'], topic['source'])}</section>
  <section class="section-card prose"><h2>关联章节总结</h2>{markdown_fragment_to_html(tsections.get('关联章节总结', []), topic['output'], topic['source'])}</section>
  {f'<section class="section-card prose"><h2>几何示意图</h2>{diagram_html}</section>' if diagram_html else ''}
  <section class="section-card prose"><h2>详细讲解</h2>{markdown_fragment_to_html(tsections.get('详细讲解', []), topic['output'], topic['source'])}</section>
  <section class="section-card prose example-block"><h2>关联例题与解答分析</h2>{topic_example_html}</section>
  <section class="section-card"><h2>继续学习</h2><div class="topic-nav">{''.join(nav_links)}</div></section>
</main>
'''
                topic_scripts = [JS_DIR / 'interactive.js'] if topic_interactives else None
                write_page(topic['output'], page_shell(topic['output'], topic['title'], topic_body, extra_scripts=topic_scripts))

(DATA_DIR / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
(DATA_DIR / 'tree.json').write_text(json.dumps(tree, ensure_ascii=False, indent=2), encoding='utf-8')

routes = [HTML_ROOT / 'index.html', HTML_ROOT / 'math' / 'index.html', HTML_ROOT / 'math' / 'search.html']
for grade in site['grades']:
    routes.append(grade['output'])
    for volume in grade['volumes']:
        routes.append(volume['output'])
        for chapter in volume['chapters']:
            routes.append(chapter['output'])
            routes.append(chapter['flipbook_output'])
            for topic in chapter['topics']:
                routes.append(topic['output'])

sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for route in routes:
    loc = route.relative_to(HTML_ROOT).as_posix()
    sitemap.append(f'  <url><loc>/{loc}</loc></url>')
sitemap.append('</urlset>')
(HTML_ROOT / 'sitemap.xml').write_text('\n'.join(sitemap), encoding='utf-8')
MERMAID_ERROR_FILE.write_text(json.dumps(renderer.errors, ensure_ascii=False, indent=2), encoding='utf-8')

print('Generated HTML pages:', len(routes))
print('Manifest topics:', len(manifest['topics']))
print('Manifest chapters:', len(manifest['chapters']))
print('Mermaid SVG files:', len(list(SVG_DIR.glob('*.svg'))))
print('Mermaid fallback count:', len(renderer.errors))
