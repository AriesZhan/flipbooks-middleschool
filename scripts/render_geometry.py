#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import sys
from copy import deepcopy
from html import escape
from pathlib import Path
from typing import Any


Point = tuple[float, float]
FONT_FAMILY = 'SF Pro Text, PingFang SC, Arial, sans-serif'
BASE_STROKE = '#1d1d1f'
ACCENT_STROKE = '#0071e3'
GUIDE_STROKE = '#b4bcc8'


def merge_dicts(base: dict, override: dict) -> dict:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_dicts(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def base_attrs(style: str | None = None, *, dashed: bool = False, fill: str = 'none') -> dict[str, Any]:
    palette = {
        'base': {'stroke': BASE_STROKE, 'stroke-width': 3},
        'accent': {'stroke': ACCENT_STROKE, 'stroke-width': 2.6},
        'guide': {'stroke': GUIDE_STROKE, 'stroke-width': 1.8, 'stroke-dasharray': '6 6'},
    }
    attrs = dict(palette.get(style or 'base', palette['base']))
    attrs['stroke-linecap'] = 'round'
    attrs['stroke-linejoin'] = 'round'
    attrs['fill'] = fill
    if dashed and 'stroke-dasharray' not in attrs:
        attrs['stroke-dasharray'] = '8 6'
    return attrs


def svg_attrs(attrs: dict[str, Any]) -> str:
    tokens = []
    for key, value in attrs.items():
        if value is None:
            continue
        tokens.append(f'{key}="{escape(str(value), quote=True)}"')
    return ' '.join(tokens)


def point_text(point: Point) -> str:
    return f'{point[0]:.2f},{point[1]:.2f}'


def render_text(text: str, point: Point, *, color: str = ACCENT_STROKE, size: int = 15, anchor: str = 'middle') -> str:
    return (
        f'<text {svg_attrs({"x": point[0], "y": point[1], "text-anchor": anchor, "font-family": FONT_FAMILY, "font-size": size, "fill": color})}>'
        f'{escape(text)}</text>'
    )


def interpolate(start: Point, end: Point, ratio: float) -> Point:
    return start[0] + (end[0] - start[0]) * ratio, start[1] + (end[1] - start[1]) * ratio


def normalized(start: Point, end: Point) -> Point:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0:
        raise ValueError('zero-length geometry vector')
    return dx / length, dy / length


def perpendicular(vector: Point) -> Point:
    return -vector[1], vector[0]


def resolve_point(points: dict[str, Point], value: Any) -> Point:
    if isinstance(value, str):
        if value not in points:
            raise ValueError(f'unknown point {value}')
        return points[value]
    if isinstance(value, list) and len(value) == 2:
        return float(value[0]), float(value[1])
    raise ValueError(f'invalid point reference {value}')


def extend_segment(start: Point, end: Point, before: float, after: float) -> tuple[Point, Point]:
    dx, dy = normalized(start, end)
    return (
        (start[0] - dx * before, start[1] - dy * before),
        (end[0] + dx * after, end[1] + dy * after),
    )


def line_item(item: Any) -> dict:
    if isinstance(item, list) and len(item) == 2:
        return {'from': item[0], 'to': item[1]}
    if isinstance(item, dict):
        return item
    raise ValueError(f'invalid linear geometry item {item}')


def point_map(spec: dict) -> dict[str, Point]:
    result: dict[str, Point] = {}
    for name, coords in spec['points'].items():
        if not isinstance(coords, list) or len(coords) != 2:
            raise ValueError(f'invalid point coordinates for {name}')
        result[name] = (float(coords[0]), float(coords[1]))
    return result


def render_line(start: Point, end: Point, attrs: dict[str, Any]) -> str:
    return f'<line {svg_attrs({**attrs, "x1": start[0], "y1": start[1], "x2": end[0], "y2": end[1]})} />'


def render_label(texts: list[str], label: str, start: Point, end: Point, item: dict) -> None:
    if not label:
        return
    anchor = interpolate(start, end, float(item.get('labelAt', 0.5)))
    offset = item.get('labelOffset', [0, -12])
    point = (anchor[0] + float(offset[0]), anchor[1] + float(offset[1]))
    texts.append(render_text(label, point))


def render_grid(spec: dict) -> list[str]:
    grid = spec.get('grid')
    if not isinstance(grid, dict):
        return []
    origin = float(grid['origin'][0]), float(grid['origin'][1])
    x_min = int(grid.get('xMin', -1))
    x_max = int(grid.get('xMax', 5))
    y_min = int(grid.get('yMin', -1))
    y_max = int(grid.get('yMax', 4))
    x_step = float(grid.get('xStep', 40))
    y_step = float(grid.get('yStep', 36))
    top = origin[1] - y_max * y_step
    bottom = origin[1] - y_min * y_step
    left = origin[0] + x_min * x_step
    right = origin[0] + x_max * x_step
    items: list[str] = []
    for index in range(x_min, x_max + 1):
        x = origin[0] + index * x_step
        items.append(render_line((x, top), (x, bottom), base_attrs('guide')))
        if index != 0:
            items.append(render_text(str(index), (x, origin[1] + 18), color='#6e6e73', size=12))
    for index in range(y_min, y_max + 1):
        y = origin[1] - index * y_step
        items.append(render_line((left, y), (right, y), base_attrs('guide')))
        if index != 0:
            items.append(render_text(str(index), (origin[0] - 18, y + 4), color='#6e6e73', size=12))
    items.append(render_line((left, origin[1]), (right + 12, origin[1]), {**base_attrs('base'), 'marker-end': 'url(#geo-arrow)'}))
    items.append(render_line((origin[0], bottom), (origin[0], top - 12), {**base_attrs('base'), 'marker-end': 'url(#geo-arrow)'}))
    items.append(render_text('x', (right + 24, origin[1] + 4), color=BASE_STROKE, size=13))
    items.append(render_text('y', (origin[0] - 6, top - 22), color=BASE_STROKE, size=13))
    return items


def render_segments(points: dict[str, Point], spec: dict) -> tuple[list[str], list[str]]:
    shapes: list[str] = []
    texts: list[str] = []
    for raw in spec.get('segments', []):
        item = line_item(raw)
        start = resolve_point(points, item['from'])
        end = resolve_point(points, item['to'])
        attrs = base_attrs(item.get('style'), dashed=bool(item.get('dashed')))
        arrow = item.get('arrow')
        if arrow == 'end':
            attrs['marker-end'] = 'url(#geo-arrow)'
        if arrow == 'both':
            attrs['marker-start'] = 'url(#geo-arrow)'
            attrs['marker-end'] = 'url(#geo-arrow)'
        shapes.append(render_line(start, end, attrs))
        render_label(texts, str(item.get('label', '')), start, end, item)
    return shapes, texts


def render_lines(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    for raw in spec.get('lines', []):
        item = line_item(raw)
        start = resolve_point(points, item['from'])
        end = resolve_point(points, item['to'])
        line_start, line_end = extend_segment(start, end, float(item.get('extendStart', 16)), float(item.get('extendEnd', 16)))
        attrs = base_attrs(item.get('style'), dashed=bool(item.get('dashed')))
        arrow = item.get('arrow')
        if arrow in {'start', 'both'}:
            attrs['marker-start'] = 'url(#geo-arrow)'
        if arrow in {'end', 'both'}:
            attrs['marker-end'] = 'url(#geo-arrow)'
        shapes.append(render_line(line_start, line_end, attrs))
    return shapes


def render_rays(points: dict[str, Point], spec: dict) -> tuple[list[str], list[str]]:
    shapes: list[str] = []
    texts: list[str] = []
    for raw in spec.get('rays', []):
        item = line_item(raw)
        start = resolve_point(points, item['from'])
        end = resolve_point(points, item['to'])
        _, ray_end = extend_segment(start, end, 0, float(item.get('extend', 18)))
        shapes.append(render_line(start, ray_end, {**base_attrs(item.get('style')), 'marker-end': 'url(#geo-arrow)'}))
        render_label(texts, str(item.get('label', '')), start, ray_end, item)
    return shapes, texts


def render_polygons(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    for raw in spec.get('polygons', []):
        item = raw if isinstance(raw, dict) else {'points': raw}
        point_list = [resolve_point(points, name) for name in item['points']]
        attrs = base_attrs(item.get('style'), fill=item.get('fill', 'rgba(0,113,227,0.06)'))
        shapes.append(f'<polygon {svg_attrs({**attrs, "points": " ".join(point_text(point) for point in point_list)})} />')
    return shapes


def render_polylines(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    for item in spec.get('polylines', []):
        point_list = [resolve_point(points, point) for point in item['points']]
        attrs = base_attrs(item.get('style'), dashed=bool(item.get('dashed')))
        attrs['stroke'] = str(item.get('stroke', attrs['stroke']))
        attrs['stroke-width'] = float(item.get('strokeWidth', attrs['stroke-width']))
        attrs['fill'] = 'none'
        if item.get('arrow') in {'end', 'both'}:
            attrs['marker-end'] = 'url(#geo-arrow)'
        if item.get('arrow') == 'both':
            attrs['marker-start'] = 'url(#geo-arrow)'
        shapes.append(f'<polyline {svg_attrs({**attrs, "points": " ".join(point_text(point) for point in point_list)})} />')
    return shapes


def render_guides(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    for raw in spec.get('guides', []):
        item = line_item(raw)
        start = resolve_point(points, item['from'])
        end = resolve_point(points, item['to'])
        shapes.append(render_line(start, end, base_attrs(item.get('style', 'guide'))))
    return shapes


def render_boxes(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    for item in spec.get('boxes', []):
        center = resolve_point(points, item.get('at', item['id']))
        width = float(item.get('width', 112))
        height = float(item.get('height', 44))
        x = center[0] - width / 2
        y = center[1] - height / 2
        fill = item.get('fill', 'rgba(0,113,227,0.08)')
        stroke = item.get('stroke', ACCENT_STROKE)
        shapes.append(
            f'<rect {svg_attrs({"x": x, "y": y, "width": width, "height": height, "rx": item.get("rx", 18), "fill": fill, "stroke": stroke, "stroke-width": item.get("strokeWidth", 2), "filter": item.get("filter")})} />'
        )
        shapes.append(
            render_text(
                str(item['label']),
                (center[0], center[1] + float(item.get('labelDy', 5))),
                color=str(item.get('textColor', BASE_STROKE)),
                size=int(item.get('fontSize', 15)),
            )
        )
    return shapes


def box_anchor(center: Point, width: float, height: float, target: Point) -> Point:
    dx = target[0] - center[0]
    dy = target[1] - center[1]
    if dx == 0 and dy == 0:
        return center
    half_w = width / 2
    half_h = height / 2
    tx = float('inf') if dx == 0 else half_w / abs(dx)
    ty = float('inf') if dy == 0 else half_h / abs(dy)
    scale = min(tx, ty)
    return center[0] + dx * scale, center[1] + dy * scale


def render_box_connections(points: dict[str, Point], spec: dict) -> tuple[list[str], list[str]]:
    shapes: list[str] = []
    texts: list[str] = []
    boxes = {item['id']: item for item in spec.get('boxes', []) if 'id' in item}
    for item in spec.get('boxConnections', []):
        start_box = boxes[item['from']]
        end_box = boxes[item['to']]
        start_center = resolve_point(points, start_box.get('at', start_box['id']))
        end_center = resolve_point(points, end_box.get('at', end_box['id']))
        start = box_anchor(start_center, float(start_box.get('width', 112)), float(start_box.get('height', 44)), end_center)
        end = box_anchor(end_center, float(end_box.get('width', 112)), float(end_box.get('height', 44)), start_center)
        attrs = base_attrs(item.get('style', 'accent'), dashed=bool(item.get('dashed')))
        if item.get('arrow', 'end') in {'end', 'both'}:
            attrs['marker-end'] = 'url(#geo-arrow)'
        if item.get('arrow') == 'both':
            attrs['marker-start'] = 'url(#geo-arrow)'
        shapes.append(render_line(start, end, attrs))
        render_label(texts, str(item.get('label', '')), start, end, item)
    return shapes, texts


def render_legend(spec: dict) -> list[str]:
    items = spec.get('legendItems', [])
    if not items:
        return []
    origin = spec.get('legendOrigin', [272, 38])
    start_x = float(origin[0])
    start_y = float(origin[1])
    gap = float(spec.get('legendGap', 24))
    shapes: list[str] = []
    for index, item in enumerate(items):
        y = start_y + index * gap
        attrs = base_attrs(item.get('style'), dashed=bool(item.get('dashed')))
        attrs['stroke'] = str(item.get('stroke', attrs['stroke']))
        attrs['stroke-width'] = float(item.get('strokeWidth', attrs['stroke-width']))
        attrs['fill'] = 'none'
        shapes.append(render_line((start_x, y), (start_x + 22, y), attrs))
        if item.get('marker') == 'point':
            shapes.append(f'<circle {svg_attrs({"cx": start_x + 11, "cy": y, "r": 4.5, "fill": attrs["stroke"]})} />')
        shapes.append(render_text(str(item['label']), (start_x + 58, y + 5), color=str(item.get('textColor', BASE_STROKE)), size=int(item.get('fontSize', 13))))
    return shapes


def render_circles(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    for item in spec.get('circles', []):
        center = resolve_point(points, item['center'])
        radius = float(item['r']) if 'r' in item else math.dist(center, resolve_point(points, item['through']))
        attrs = base_attrs(item.get('style'), dashed=bool(item.get('dashed')), fill=item.get('fill', 'none'))
        shapes.append(f'<circle {svg_attrs({**attrs, "cx": center[0], "cy": center[1], "r": radius})} />')
    return shapes


def arc_path(center: Point, start: Point, end: Point, radius: float, sweep: int, large: int) -> str:
    return f'M {start[0]:.2f} {start[1]:.2f} A {radius:.2f} {radius:.2f} 0 {large} {sweep} {end[0]:.2f} {end[1]:.2f}'


def render_arcs(points: dict[str, Point], spec: dict) -> tuple[list[str], list[str]]:
    shapes: list[str] = []
    texts: list[str] = []
    for item in spec.get('arcs', []):
        center = resolve_point(points, item['center'])
        start = resolve_point(points, item['from'])
        end = resolve_point(points, item['to'])
        radius = float(item.get('radius', math.dist(center, start)))
        angle_a = math.atan2(start[1] - center[1], start[0] - center[0])
        angle_b = math.atan2(end[1] - center[1], end[0] - center[0])
        delta = (angle_b - angle_a) % math.tau
        clockwise = bool(item.get('clockwise'))
        sweep = 0 if clockwise else 1
        if clockwise:
            delta = (angle_a - angle_b) % math.tau
        large = 1 if delta > math.pi else 0
        shapes.append(f'<path {svg_attrs({**base_attrs(item.get("style", "accent")), "d": arc_path(center, start, end, radius, sweep, large)})} />')
        label = item.get('label')
        if label:
            mid = angle_a + (-delta / 2 if clockwise else delta / 2)
            offset = item.get('labelOffset', [0, -10])
            anchor = (center[0] + math.cos(mid) * radius + float(offset[0]), center[1] + math.sin(mid) * radius + float(offset[1]))
            texts.append(render_text(str(label), anchor))
    return shapes, texts


def render_angles(points: dict[str, Point], spec: dict) -> tuple[list[str], list[str]]:
    shapes: list[str] = []
    texts: list[str] = []
    for item in spec.get('angles', []):
        vertex = resolve_point(points, item['at'])
        start_point = resolve_point(points, item['from'])
        end_point = resolve_point(points, item['to'])
        radius = float(item.get('radius', 24))
        angle_a = math.atan2(start_point[1] - vertex[1], start_point[0] - vertex[0])
        angle_b = math.atan2(end_point[1] - vertex[1], end_point[0] - vertex[0])
        delta = (angle_b - angle_a) % math.tau
        if delta > math.pi:
            angle_a, angle_b = angle_b, angle_a
            delta = (angle_b - angle_a) % math.tau
        start = (vertex[0] + math.cos(angle_a) * radius, vertex[1] + math.sin(angle_a) * radius)
        end = (vertex[0] + math.cos(angle_b) * radius, vertex[1] + math.sin(angle_b) * radius)
        shapes.append(f'<path {svg_attrs({**base_attrs(item.get("style", "accent")), "d": arc_path(vertex, start, end, radius, 1, 0)})} />')
        label = item.get('label')
        if label:
            mid = angle_a + delta / 2
            label_radius = radius + float(item.get('labelRadius', 14))
            texts.append(render_text(str(label), (vertex[0] + math.cos(mid) * label_radius, vertex[1] + math.sin(mid) * label_radius)))
    return shapes, texts


def render_right_angles(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    for item in spec.get('markers', []):
        if item.get('type') != 'right-angle':
            continue
        vertex = resolve_point(points, item['at'])
        point_a = resolve_point(points, item['to'][0])
        point_b = resolve_point(points, item['to'][1])
        size = float(item.get('size', 16))
        dx_a, dy_a = normalized(vertex, point_a)
        dx_b, dy_b = normalized(vertex, point_b)
        first = (vertex[0] + dx_a * size, vertex[1] + dy_a * size)
        corner = (first[0] + dx_b * size, first[1] + dy_b * size)
        second = (vertex[0] + dx_b * size, vertex[1] + dy_b * size)
        shapes.append(
            f'<polyline {svg_attrs({"points": f"{point_text(first)} {point_text(corner)} {point_text(second)}", "fill": "none", "stroke": ACCENT_STROKE, "stroke-width": 2.5, "stroke-linecap": "round", "stroke-linejoin": "round"})} />'
        )
    return shapes


def render_mid_marks(points: dict[str, Point], items: list[dict], *, spacing: float, length: float) -> list[str]:
    shapes: list[str] = []
    for item in items:
        start = resolve_point(points, item['from'])
        end = resolve_point(points, item['to'])
        dx, dy = normalized(start, end)
        nx, ny = perpendicular((dx, dy))
        total = math.dist(start, end)
        count = int(item.get('count', 1))
        for index in range(count):
            shift = (index - (count - 1) / 2) * spacing
            ratio = 0.5 + shift / max(total, 1)
            center = interpolate(start, end, ratio)
            first = (center[0] - nx * length / 2, center[1] - ny * length / 2)
            second = (center[0] + nx * length / 2, center[1] + ny * length / 2)
            shapes.append(render_line(first, second, base_attrs('accent')))
    return shapes


def render_points_and_labels(points: dict[str, Point], spec: dict) -> list[str]:
    shapes: list[str] = []
    hidden_points = set(spec.get('hiddenPoints', []))
    hidden_labels = set(spec.get('hiddenLabels', []))
    offsets = spec.get('labelOffsets', {})
    radius = float(spec.get('pointRadius', 4.5))
    for name, point in points.items():
        if name not in hidden_points:
            shapes.append(f'<circle {svg_attrs({"cx": point[0], "cy": point[1], "r": radius, "fill": BASE_STROKE})} />')
        if name in hidden_labels:
            continue
        dx, dy = offsets.get(name, [0, -14])
        shapes.append(render_text(name, (point[0] + float(dx), point[1] + float(dy)), color=BASE_STROKE))
    for item in spec.get('texts', []):
        shapes.append(render_text(str(item['text']), resolve_point(points, item['at']), color=str(item.get('color', ACCENT_STROKE)), size=int(item.get('size', 15))))
    return shapes


def graph_point(origin: Point, x_step: float, y_step: float, x: float, y: float) -> Point:
    return origin[0] + x * x_step, origin[1] - y * y_step


def sample_curve(origin: Point, x_step: float, y_step: float, xs: list[float], func, *, y_min: float, y_max: float) -> list[list[float]]:
    points: list[list[float]] = []
    for x in xs:
        y = func(x)
        if y_min <= y <= y_max:
            px, py = graph_point(origin, x_step, y_step, x, y)
            points.append([round(px, 2), round(py, 2)])
    return points


def sample_line_curve(origin: Point, x_step: float, y_step: float, *, slope: float, intercept: float, x_min: float, x_max: float, step: float, y_min: float, y_max: float) -> list[list[float]]:
    xs = []
    x = x_min
    while x <= x_max + 1e-9:
        xs.append(round(x, 6))
        x += step
    return sample_curve(origin, x_step, y_step, xs, lambda value: slope * value + intercept, y_min=y_min, y_max=y_max)


def sample_parabola_curve(origin: Point, x_step: float, y_step: float, *, a: float, h: float, k: float, x_min: float, x_max: float, step: float, y_min: float, y_max: float) -> list[list[float]]:
    xs = []
    x = x_min
    while x <= x_max + 1e-9:
        xs.append(round(x, 6))
        x += step
    return sample_curve(origin, x_step, y_step, xs, lambda value: a * (value - h) ** 2 + k, y_min=y_min, y_max=y_max)


def sample_inverse_curve(origin: Point, x_step: float, y_step: float, *, k: float, x_min: float, x_max: float, step: float, y_min: float, y_max: float) -> list[list[list[float]]]:
    branches: list[list[list[float]]] = []
    for start, end in [(x_min, -step), (step, x_max)]:
        xs = []
        x = start
        while x <= end + 1e-9:
            if abs(x) >= step / 2:
                xs.append(round(x, 6))
            x += step
        points = sample_curve(origin, x_step, y_step, xs, lambda value: k / value, y_min=y_min, y_max=y_max)
        if points:
            branches.append(points)
    return branches


def preset_line_ray_segment() -> dict:
    return {
        'width': 340,
        'height': 220,
        'points': {'A': [54, 124], 'B': [164, 124], 'C': [286, 124], 'D': [164, 52]},
        'lines': [{'from': 'A', 'to': 'C', 'extendStart': 10, 'extendEnd': 18, 'arrow': 'both'}],
        'segments': [{'from': 'A', 'to': 'B', 'label': '线段 AB', 'labelAt': 0.5, 'labelOffset': [0, -16]}],
        'rays': [{'from': 'B', 'to': 'D', 'extend': 26, 'style': 'accent', 'label': '射线 BD', 'labelAt': 0.56, 'labelOffset': [32, -6]}],
        'texts': [{'text': '直线 AC', 'at': [238, 152]}],
        'labelOffsets': {'A': [0, 20], 'B': [0, 20], 'C': [0, 20], 'D': [0, -14]},
    }


def preset_angle_measure() -> dict:
    return {
        'width': 320,
        'height': 220,
        'points': {'O': [96, 164], 'A': [46, 84], 'B': [248, 164], 'C': [220, 84]},
        'rays': [
            {'from': 'O', 'to': 'A', 'extend': 16},
            {'from': 'O', 'to': 'B', 'extend': 16},
            {'from': 'O', 'to': 'C', 'extend': 16, 'style': 'accent'},
        ],
        'angles': [{'at': 'O', 'from': 'A', 'to': 'B', 'radius': 28, 'label': '∠AOB'}],
        'texts': [{'text': '角的度量可用 ° 表示', 'at': [220, 58]}],
        'labelOffsets': {'O': [-14, 18], 'A': [-8, -10], 'B': [10, 18], 'C': [10, -10]},
    }


def preset_angle_bisector() -> dict:
    return {
        'width': 320,
        'height': 220,
        'points': {'O': [94, 168], 'A': [46, 84], 'B': [248, 168], 'C': [218, 86]},
        'rays': [
            {'from': 'O', 'to': 'A', 'extend': 16},
            {'from': 'O', 'to': 'B', 'extend': 16},
            {'from': 'O', 'to': 'C', 'extend': 18, 'style': 'accent', 'label': 'OC 平分 ∠AOB', 'labelAt': 0.56, 'labelOffset': [38, -6]},
        ],
        'angles': [
            {'at': 'O', 'from': 'A', 'to': 'C', 'radius': 28, 'label': '1'},
            {'at': 'O', 'from': 'C', 'to': 'B', 'radius': 42, 'label': '1'},
        ],
        'labelOffsets': {'O': [-14, 18], 'A': [-8, -12], 'B': [12, 18], 'C': [8, -10]},
    }


def preset_complementary_supplementary() -> dict:
    return {
        'width': 340,
        'height': 220,
        'points': {'A': [48, 160], 'O': [160, 160], 'B': [290, 160], 'C': [230, 74]},
        'lines': [{'from': 'A', 'to': 'B', 'extendStart': 10, 'extendEnd': 10, 'arrow': 'both'}],
        'rays': [{'from': 'O', 'to': 'C', 'extend': 20, 'style': 'accent'}],
        'angles': [
            {'at': 'O', 'from': 'A', 'to': 'C', 'radius': 28, 'label': 'α'},
            {'at': 'O', 'from': 'C', 'to': 'B', 'radius': 44, 'label': 'β'},
        ],
        'texts': [
            {'text': 'α + β = 90° → 互余', 'at': [98, 52]},
            {'text': 'α + β = 180° → 互补', 'at': [248, 52]},
        ],
        'labelOffsets': {'A': [0, 20], 'O': [-14, 20], 'B': [0, 20], 'C': [10, -10]},
    }


def preset_intersecting_angles() -> dict:
    return {
        'width': 320,
        'height': 220,
        'points': {'A': [42, 52], 'B': [282, 192], 'C': [42, 192], 'D': [282, 52], 'O': [162, 122]},
        'lines': [
            {'from': 'A', 'to': 'B', 'extendStart': 10, 'extendEnd': 10, 'arrow': 'both'},
            {'from': 'C', 'to': 'D', 'extendStart': 10, 'extendEnd': 10, 'arrow': 'both'},
        ],
        'angles': [
            {'at': 'O', 'from': 'A', 'to': 'D', 'radius': 24, 'label': '1'},
            {'at': 'O', 'from': 'C', 'to': 'B', 'radius': 24, 'label': '1'},
            {'at': 'O', 'from': 'D', 'to': 'B', 'radius': 40, 'label': '2'},
            {'at': 'O', 'from': 'A', 'to': 'C', 'radius': 40, 'label': '2'},
        ],
        'texts': [{'text': '对顶角相等，邻补角和为 180°', 'at': [162, 28]}],
        'labelOffsets': {'A': [-8, -10], 'B': [10, 18], 'C': [-8, 18], 'D': [10, -10], 'O': [-14, 18]},
    }


def preset_perpendicular() -> dict:
    return {
        'width': 320,
        'height': 220,
        'points': {'A': [44, 120], 'B': [284, 120], 'C': [164, 42], 'D': [164, 192], 'O': [164, 120]},
        'lines': [
            {'from': 'A', 'to': 'B', 'extendStart': 10, 'extendEnd': 10, 'arrow': 'both'},
            {'from': 'C', 'to': 'D', 'extendStart': 10, 'extendEnd': 10, 'arrow': 'both', 'style': 'accent'},
        ],
        'markers': [{'type': 'right-angle', 'at': 'O', 'to': ['A', 'C'], 'size': 18}],
        'texts': [{'text': 'OA ⟂ OC', 'at': [230, 70]}],
        'labelOffsets': {'A': [0, 18], 'B': [0, 18], 'C': [0, -12], 'D': [0, 20], 'O': [-14, 18]},
    }


def preset_parallel_transversal() -> dict:
    return {
        'width': 340,
        'height': 230,
        'points': {'A': [52, 70], 'B': [288, 70], 'C': [52, 170], 'D': [288, 170], 'E': [120, 28], 'F': [220, 212]},
        'lines': [
            {'from': 'A', 'to': 'B', 'extendStart': 8, 'extendEnd': 8, 'arrow': 'both'},
            {'from': 'C', 'to': 'D', 'extendStart': 8, 'extendEnd': 8, 'arrow': 'both'},
            {'from': 'E', 'to': 'F', 'extendStart': 8, 'extendEnd': 8, 'arrow': 'both', 'style': 'accent'},
        ],
        'parallelMarks': [{'from': 'A', 'to': 'B', 'count': 2}, {'from': 'C', 'to': 'D', 'count': 2}],
        'angles': [
            {'at': [144, 70], 'from': 'A', 'to': 'F', 'radius': 22, 'label': '∠1'},
            {'at': [198, 170], 'from': 'C', 'to': 'E', 'radius': 22, 'label': '∠2'},
        ],
        'texts': [{'text': '同位角 / 内错角 / 同旁内角', 'at': [170, 24]}],
        'hiddenPoints': ['E', 'F'],
        'labelOffsets': {'A': [-6, -10], 'B': [10, -10], 'C': [-6, 20], 'D': [10, 20]},
    }


def preset_coordinate_point() -> dict:
    return {
        'width': 360,
        'height': 250,
        'grid': {'origin': [72, 188], 'xMin': -1, 'xMax': 5, 'yMin': -1, 'yMax': 4, 'xStep': 42, 'yStep': 36},
        'points': {'O': [72, 188], 'P': [198, 80]},
        'guides': [{'from': 'P', 'to': [198, 188]}, {'from': 'P', 'to': [72, 80]}],
        'segments': [{'from': 'O', 'to': 'P', 'style': 'accent'}],
        'texts': [{'text': 'P(3,3)', 'at': [236, 82]}],
        'labelOffsets': {'O': [-14, 18], 'P': [0, -14]},
    }


def preset_coordinate_polygon() -> dict:
    return {
        'width': 360,
        'height': 250,
        'grid': {'origin': [72, 204], 'xMin': -1, 'xMax': 5, 'yMin': -1, 'yMax': 4, 'xStep': 40, 'yStep': 34},
        'points': {'O': [72, 204], 'A': [112, 170], 'B': [192, 136], 'C': [232, 68], 'D': [152, 102]},
        'polygons': [{'points': ['A', 'B', 'C', 'D'], 'fill': 'rgba(0,113,227,0.12)'}],
        'texts': [{'text': '用坐标描述多边形', 'at': [236, 28]}],
        'labelOffsets': {'O': [-14, 18], 'A': [-10, 16], 'B': [0, 18], 'C': [10, -10], 'D': [-10, -10]},
    }


def preset_triangle_basic() -> dict:
    return {
        'width': 340,
        'height': 230,
        'points': {'A': [72, 172], 'B': [270, 172], 'C': [170, 54]},
        'polygons': [{'points': ['A', 'B', 'C']}],
        'texts': [{'text': '△ABC', 'at': [170, 204]}],
        'labelOffsets': {'A': [-10, 18], 'B': [10, 18], 'C': [0, -14]},
    }


def preset_triangle_sides() -> dict:
    return merge_dicts(preset_triangle_basic(), {'texts': [{'text': 'a', 'at': [170, 188]}, {'text': 'b', 'at': [238, 108]}, {'text': 'c', 'at': [102, 108]}]})


def preset_triangle_exterior() -> dict:
    return merge_dicts(
        preset_triangle_basic(),
        {
            'rays': [{'from': 'B', 'to': [320, 172], 'style': 'accent'}],
            'angles': [{'at': 'B', 'from': 'C', 'to': [320, 172], 'radius': 26, 'label': '外角'}],
        },
    )


def preset_polygon_sum() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'A': [70, 164], 'B': [132, 62], 'C': [246, 62], 'D': [308, 164], 'E': [188, 204]},
        'polygons': [{'points': ['A', 'B', 'C', 'D', 'E'], 'fill': 'rgba(0,113,227,0.1)'}],
        'segments': [{'from': 'A', 'to': 'C', 'style': 'accent'}, {'from': 'A', 'to': 'D', 'style': 'accent'}],
        'texts': [{'text': '分割成 3 个三角形', 'at': [198, 26]}],
        'labelOffsets': {'A': [-10, 18], 'B': [0, -14], 'C': [0, -14], 'D': [10, 18], 'E': [0, 20]},
    }


def preset_congruent() -> dict:
    return {
        'width': 360,
        'height': 230,
        'points': {'A': [62, 172], 'B': [144, 62], 'C': [194, 172], 'D': [212, 172], 'E': [294, 62], 'F': [344, 172]},
        'polygons': [{'points': ['A', 'B', 'C']}, {'points': ['D', 'E', 'F']}],
        'ticks': [{'from': 'A', 'to': 'B', 'count': 1}, {'from': 'D', 'to': 'E', 'count': 1}, {'from': 'B', 'to': 'C', 'count': 2}, {'from': 'E', 'to': 'F', 'count': 2}],
        'angles': [{'at': 'B', 'from': 'A', 'to': 'C', 'radius': 18, 'label': 'α'}, {'at': 'E', 'from': 'D', 'to': 'F', 'radius': 18, 'label': 'α'}],
        'texts': [{'text': '△ABC ≌ △DEF', 'at': [202, 206]}],
        'labelOffsets': {'A': [-10, 18], 'B': [0, -14], 'C': [8, 18], 'D': [-8, 18], 'E': [0, -14], 'F': [8, 18]},
    }


def preset_right_congruent() -> dict:
    return merge_dicts(
        preset_congruent(),
        {'markers': [{'type': 'right-angle', 'at': 'A', 'to': ['B', 'C'], 'size': 12}, {'type': 'right-angle', 'at': 'D', 'to': ['E', 'F'], 'size': 12}], 'texts': [{'text': '直角三角形 HL / SAS / ASA 等', 'at': [194, 206]}]},
    )


def preset_symmetry() -> dict:
    return {
        'width': 340,
        'height': 230,
        'points': {'A': [96, 174], 'B': [136, 74], 'C': [170, 174], 'A1': [244, 174], 'B1': [204, 74], 'C1': [170, 174]},
        'polygons': [{'points': ['A', 'B', 'C']}, {'points': ['A1', 'B1', 'C1']}],
        'guides': [{'from': [170, 34], 'to': [170, 206]}],
        'texts': [{'text': '对称轴', 'at': [196, 34]}],
        'hiddenPoints': ['C1'],
        'labelOffsets': {'A': [-10, 18], 'B': [0, -14], 'A1': [10, 18], 'B1': [0, -14]},
    }


def preset_reflection() -> dict:
    return merge_dicts(preset_symmetry(), {'guides': [{'from': [170, 34], 'to': [170, 206]}, {'from': 'A', 'to': 'A1'}, {'from': 'B', 'to': 'B1'}], 'texts': [{'text': '对应点到对称轴距离相等', 'at': [218, 34]}]})


def preset_perpendicular_bisector() -> dict:
    return {
        'width': 340,
        'height': 230,
        'points': {'A': [76, 160], 'B': [264, 160], 'M': [170, 160], 'P': [170, 70]},
        'segments': [['A', 'B']],
        'lines': [{'from': 'M', 'to': 'P', 'extendStart': 34, 'extendEnd': 42, 'style': 'accent', 'arrow': 'both'}],
        'markers': [{'type': 'right-angle', 'at': 'M', 'to': ['A', 'P'], 'size': 16}],
        'ticks': [{'from': 'A', 'to': 'M', 'count': 1}, {'from': 'M', 'to': 'B', 'count': 1}],
        'texts': [{'text': '线段垂直平分线', 'at': [244, 78]}],
        'labelOffsets': {'A': [0, 18], 'B': [0, 18], 'M': [-14, 18], 'P': [0, -14]},
    }


def preset_isosceles() -> dict:
    return merge_dicts(preset_triangle_basic(), {'guides': [{'from': 'C', 'to': [170, 172]}], 'ticks': [{'from': 'A', 'to': 'C', 'count': 1}, {'from': 'B', 'to': 'C', 'count': 1}], 'texts': [{'text': '等腰三角形的对称轴', 'at': [238, 86]}]})


def preset_right_triangle() -> dict:
    return {
        'width': 340,
        'height': 230,
        'points': {'A': [78, 172], 'B': [250, 172], 'C': [250, 70]},
        'polygons': [{'points': ['A', 'B', 'C']}],
        'markers': [{'type': 'right-angle', 'at': 'B', 'to': ['A', 'C'], 'size': 16}],
        'texts': [{'text': '直角三角形', 'at': [170, 204]}],
        'labelOffsets': {'A': [-10, 18], 'B': [10, 18], 'C': [0, -14]},
    }


def preset_parallelogram() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'A': [88, 176], 'B': [236, 176], 'C': [302, 92], 'D': [154, 92], 'O': [195, 134]},
        'polygons': [{'points': ['A', 'B', 'C', 'D']}],
        'segments': [{'from': 'A', 'to': 'C', 'style': 'accent'}, {'from': 'B', 'to': 'D', 'style': 'accent'}],
        'parallelMarks': [{'from': 'A', 'to': 'B', 'count': 1}, {'from': 'D', 'to': 'C', 'count': 1}, {'from': 'A', 'to': 'D', 'count': 2}, {'from': 'B', 'to': 'C', 'count': 2}],
        'texts': [{'text': '对角线互相平分', 'at': [270, 34]}],
        'labelOffsets': {'A': [-10, 18], 'B': [8, 18], 'C': [10, -12], 'D': [-10, -12], 'O': [12, -8]},
    }


def preset_rotation() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'O': [176, 128], 'A': [114, 176], 'B': [132, 88], 'A1': [238, 176], 'B1': [256, 88]},
        'polygons': [{'points': ['O', 'A', 'B']}, {'points': ['O', 'A1', 'B1'], 'fill': 'rgba(0,113,227,0.1)'}],
        'angles': [{'at': 'O', 'from': 'A', 'to': 'A1', 'radius': 34, 'label': '旋转角'}],
        'texts': [{'text': '绕点 O 旋转', 'at': [270, 204]}],
        'labelOffsets': {'O': [-14, 18], 'A': [-12, 18], 'B': [-8, -12], 'A1': [10, 18], 'B1': [10, -12]},
    }


def preset_circle_basic() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'O': [158, 126], 'A': [232, 126], 'B': [104, 80], 'T': [286, 126]},
        'circles': [{'center': 'O', 'through': 'A'}],
        'segments': [{'from': 'O', 'to': 'A', 'style': 'accent', 'label': '半径', 'labelAt': 0.5, 'labelOffset': [0, -12]}, {'from': 'B', 'to': 'A', 'label': '弦', 'labelAt': 0.55, 'labelOffset': [0, -10]}, {'from': 'A', 'to': 'T', 'style': 'accent', 'label': '切线', 'labelAt': 0.55, 'labelOffset': [0, -10]}],
        'markers': [{'type': 'right-angle', 'at': 'A', 'to': ['O', 'T'], 'size': 14}],
        'texts': [{'text': '⊙O', 'at': [92, 38]}],
        'labelOffsets': {'O': [-14, 18], 'A': [10, 18], 'B': [-12, -10], 'T': [12, -10]},
    }


def preset_chord_arc() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'O': [176, 128], 'A': [106, 78], 'B': [252, 78]},
        'circles': [{'center': 'O', 'r': 82}],
        'segments': [['O', 'A'], ['O', 'B'], {'from': 'A', 'to': 'B', 'style': 'accent'}],
        'angles': [{'at': 'O', 'from': 'A', 'to': 'B', 'radius': 26, 'label': '圆心角'}],
        'arcs': [{'center': 'O', 'from': 'A', 'to': 'B', 'radius': 82, 'label': '弧 AB', 'labelOffset': [0, -14]}],
        'labelOffsets': {'O': [-14, 18], 'A': [-10, -12], 'B': [10, -12]},
    }


def preset_inscribed() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'O': [176, 126], 'A': [96, 98], 'B': [254, 98], 'C': [176, 44], 'D': [176, 206]},
        'circles': [{'center': 'O', 'r': 82}],
        'segments': [['C', 'A'], ['C', 'B'], {'from': 'A', 'to': 'B', 'style': 'accent'}, {'from': 'C', 'to': 'D', 'style': 'guide'}],
        'angles': [{'at': 'C', 'from': 'A', 'to': 'B', 'radius': 18, 'label': '圆周角'}],
        'texts': [{'text': '垂径 / 圆周角', 'at': [274, 34]}],
        'labelOffsets': {'O': [-14, 18], 'A': [-10, 18], 'B': [10, 18], 'C': [0, -12], 'D': [0, 20]},
    }


def preset_line_circle() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'O': [168, 126], 'A': [96, 126], 'B': [240, 126], 'T': [292, 82], 'P': [292, 170]},
        'circles': [{'center': 'O', 'through': 'A'}],
        'lines': [{'from': 'T', 'to': 'P', 'extendStart': 12, 'extendEnd': 12, 'style': 'accent', 'arrow': 'both'}],
        'segments': [{'from': 'O', 'to': 'B', 'style': 'accent'}],
        'texts': [{'text': '相离 / 相切 / 相交', 'at': [270, 34]}],
        'hiddenPoints': ['T', 'P'],
        'labelOffsets': {'O': [-14, 18], 'A': [-12, 18], 'B': [10, 18]},
    }


def preset_tangent_polygon() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'O': [176, 126], 'A': [176, 44], 'B': [246, 84], 'C': [246, 168], 'D': [176, 208], 'E': [106, 168], 'F': [106, 84], 'T': [286, 84]},
        'circles': [{'center': 'O', 'r': 82}],
        'polygons': [{'points': ['A', 'B', 'C', 'D', 'E', 'F']}],
        'segments': [{'from': 'B', 'to': 'T', 'style': 'accent'}, {'from': 'O', 'to': 'B', 'style': 'accent'}],
        'markers': [{'type': 'right-angle', 'at': 'B', 'to': ['O', 'T'], 'size': 14}],
        'texts': [{'text': '圆与正多边形', 'at': [270, 34]}],
        'hiddenPoints': ['T'],
        'labelOffsets': {'O': [-14, 18], 'A': [0, -12], 'B': [10, -10], 'C': [10, 18], 'D': [0, 20], 'E': [-10, 18], 'F': [-10, -10]},
    }


def preset_similar() -> dict:
    return {
        'width': 360,
        'height': 230,
        'points': {'A': [62, 176], 'B': [142, 72], 'C': [194, 176], 'D': [218, 176], 'E': [274, 102], 'F': [328, 176]},
        'polygons': [{'points': ['A', 'B', 'C']}, {'points': ['D', 'E', 'F'], 'fill': 'rgba(0,113,227,0.12)'}],
        'angles': [{'at': 'B', 'from': 'A', 'to': 'C', 'radius': 16, 'label': 'α'}, {'at': 'E', 'from': 'D', 'to': 'F', 'radius': 16, 'label': 'α'}],
        'texts': [{'text': '对应边成比例', 'at': [202, 204]}],
        'labelOffsets': {'A': [-10, 18], 'B': [0, -14], 'C': [8, 18], 'D': [-8, 18], 'E': [0, -14], 'F': [8, 18]},
    }


def preset_homothety() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'O': [78, 192], 'A': [136, 156], 'B': [162, 102], 'C': [208, 170], 'A1': [194, 132], 'B1': [242, 40], 'C1': [314, 160]},
        'polygons': [{'points': ['A', 'B', 'C']}, {'points': ['A1', 'B1', 'C1'], 'fill': 'rgba(0,113,227,0.12)'}],
        'segments': [{'from': 'O', 'to': 'A1', 'style': 'guide'}, {'from': 'O', 'to': 'B1', 'style': 'guide'}, {'from': 'O', 'to': 'C1', 'style': 'guide'}],
        'texts': [{'text': '位似中心 O', 'at': [118, 220]}],
        'labelOffsets': {'O': [-14, 18], 'A': [-10, 18], 'B': [0, -14], 'C': [10, 18], 'A1': [-10, 18], 'B1': [0, -14], 'C1': [10, 18]},
    }


def preset_trig() -> dict:
    return merge_dicts(preset_right_triangle(), {'angles': [{'at': 'A', 'from': 'B', 'to': 'C', 'radius': 24, 'label': 'θ'}], 'texts': [{'text': '对边', 'at': [266, 122]}, {'text': '邻边', 'at': [164, 194]}, {'text': '斜边', 'at': [166, 102]}]})


def preset_elevation() -> dict:
    return {
        'width': 360,
        'height': 240,
        'points': {'A': [72, 180], 'B': [264, 180], 'C': [264, 72], 'D': [330, 72]},
        'segments': [['A', 'B'], {'from': 'B', 'to': 'C', 'style': 'accent'}, ['A', 'C']],
        'rays': [{'from': 'C', 'to': 'D', 'extend': 10, 'style': 'guide'}],
        'angles': [{'at': 'A', 'from': 'B', 'to': 'C', 'radius': 24, 'label': '仰角'}],
        'markers': [{'type': 'right-angle', 'at': 'B', 'to': ['A', 'C'], 'size': 16}],
        'texts': [{'text': '水平视线', 'at': [316, 62]}],
        'hiddenPoints': ['D'],
        'labelOffsets': {'A': [-10, 18], 'B': [10, 18], 'C': [0, -14]},
    }


def preset_projection_views() -> dict:
    return {
        'width': 420,
        'height': 260,
        'points': {'solid': [98, 130], 'front': [314, 72], 'left': [314, 130], 'top': [314, 188]},
        'boxes': [
            {'id': 'solid', 'label': '立体图形', 'width': 120, 'height': 52, 'fill': 'rgba(0,113,227,0.12)'},
            {'id': 'front', 'label': '主视图', 'width': 108, 'height': 44, 'fill': 'rgba(52,199,89,0.12)', 'stroke': '#34c759'},
            {'id': 'left', 'label': '左视图', 'width': 108, 'height': 44, 'fill': 'rgba(255,159,10,0.14)', 'stroke': '#ff9f0a'},
            {'id': 'top', 'label': '俯视图', 'width': 108, 'height': 44, 'fill': 'rgba(175,82,222,0.14)', 'stroke': '#af52de'},
        ],
        'boxConnections': [
            {'from': 'solid', 'to': 'front', 'labelAt': 0.58, 'labelOffset': [0, -10]},
            {'from': 'solid', 'to': 'left', 'labelAt': 0.58, 'labelOffset': [0, -10]},
            {'from': 'solid', 'to': 'top', 'labelAt': 0.58, 'labelOffset': [0, -10]},
        ],
        'texts': [
            {'text': '从不同方向观察同一物体', 'at': [210, 32]},
            {'text': '空间 → 平面', 'at': [208, 234], 'color': '#6e6e73', 'size': 13},
        ],
        'hiddenPoints': ['solid', 'front', 'left', 'top'],
        'hiddenLabels': ['solid', 'front', 'left', 'top'],
    }


def preset_linear_overview() -> dict:
    origin = (86.0, 192.0)
    x_step = 28.0
    y_step = 22.0
    return {
        'width': 400,
        'height': 260,
        'grid': {'origin': list(origin), 'xMin': -2, 'xMax': 8, 'yMin': -2, 'yMax': 6, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': [
            {'points': sample_line_curve(origin, x_step, y_step, slope=1, intercept=0, x_min=-2, x_max=6, step=0.2, y_min=-2, y_max=6), 'stroke': '#34c759', 'strokeWidth': 3},
            {'points': sample_line_curve(origin, x_step, y_step, slope=1, intercept=2, x_min=-2, x_max=4, step=0.2, y_min=-2, y_max=6), 'stroke': ACCENT_STROKE, 'strokeWidth': 3},
        ],
        'texts': [{'text': 'b 决定与 y 轴交点，k 决定倾斜方向', 'at': [224, 30]}],
        'legendItems': [{'label': '正比例函数 y=x', 'stroke': '#34c759'}, {'label': '一次函数 y=x+2', 'stroke': ACCENT_STROKE}],
        'legendOrigin': [244, 56],
        'hiddenLabels': ['O'],
    }


def preset_linear_concept() -> dict:
    origin = (86.0, 192.0)
    x_step = 30.0
    y_step = 22.0
    a = graph_point(origin, x_step, y_step, 0, 1)
    b = graph_point(origin, x_step, y_step, 3, 4)
    return {
        'width': 400,
        'height': 260,
        'grid': {'origin': list(origin), 'xMin': -1, 'xMax': 8, 'yMin': -2, 'yMax': 6, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'A': [round(a[0], 2), round(a[1], 2)], 'B': [round(b[0], 2), round(b[1], 2)]},
        'polylines': [{'points': sample_line_curve(origin, x_step, y_step, slope=1, intercept=1, x_min=-1, x_max=5, step=0.2, y_min=-2, y_max=6), 'stroke': ACCENT_STROKE, 'strokeWidth': 3}],
        'texts': [{'text': '自变量 x 变化时，y 随之确定', 'at': [228, 30]}],
        'legendItems': [{'label': '函数图像 y=x+1', 'stroke': ACCENT_STROKE}, {'label': '样本点 A、B', 'stroke': BASE_STROKE, 'marker': 'point'}],
        'legendOrigin': [252, 64],
        'labelOffsets': {'A': [-10, -12], 'B': [10, -12]},
        'hiddenLabels': ['O'],
    }


def preset_linear_compare() -> dict:
    origin = (86.0, 192.0)
    x_step = 28.0
    y_step = 22.0
    return {
        'width': 400,
        'height': 260,
        'grid': {'origin': list(origin), 'xMin': -2, 'xMax': 8, 'yMin': -2, 'yMax': 6, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': [
            {'points': sample_line_curve(origin, x_step, y_step, slope=0.8, intercept=0, x_min=-2, x_max=7, step=0.2, y_min=-2, y_max=6), 'stroke': '#34c759', 'strokeWidth': 3},
            {'points': sample_line_curve(origin, x_step, y_step, slope=0.8, intercept=2, x_min=-2, x_max=4, step=0.2, y_min=-2, y_max=6), 'stroke': ACCENT_STROKE, 'strokeWidth': 3},
        ],
        'texts': [{'text': '正比例函数经过原点，一次函数可整体上移/下移', 'at': [218, 30]}],
        'legendItems': [{'label': 'y=0.8x', 'stroke': '#34c759'}, {'label': 'y=0.8x+2', 'stroke': ACCENT_STROKE}],
        'legendOrigin': [274, 64],
        'hiddenLabels': ['O'],
    }


def preset_linear_properties() -> dict:
    origin = (86.0, 192.0)
    x_step = 28.0
    y_step = 22.0
    p = graph_point(origin, x_step, y_step, 0, 2)
    q = graph_point(origin, x_step, y_step, 2, 4.4)
    return {
        'width': 400,
        'height': 260,
        'grid': {'origin': list(origin), 'xMin': -2, 'xMax': 8, 'yMin': -2, 'yMax': 6, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'P': [round(p[0], 2), round(p[1], 2)], 'Q': [round(q[0], 2), round(q[1], 2)]},
        'polylines': [{'points': sample_line_curve(origin, x_step, y_step, slope=1.2, intercept=2, x_min=-2, x_max=3.3, step=0.2, y_min=-2, y_max=6), 'stroke': ACCENT_STROKE, 'strokeWidth': 3}],
        'guides': [{'from': 'P', 'to': [p[0], origin[1]]}, {'from': 'Q', 'to': [q[0], origin[1]]}, {'from': 'Q', 'to': [origin[0], q[1]]}],
        'texts': [{'text': '直线向右上升 → k>0，P 是 y 轴截距', 'at': [220, 30]}],
        'legendItems': [{'label': '函数图像 y=1.2x+2', 'stroke': ACCENT_STROKE}, {'label': '虚线读坐标', 'stroke': GUIDE_STROKE, 'dashed': True}],
        'legendOrigin': [254, 64],
        'labelOffsets': {'P': [12, 16], 'Q': [10, -10]},
        'hiddenLabels': ['O'],
    }


def preset_linear_two_points() -> dict:
    origin = (86.0, 192.0)
    x_step = 28.0
    y_step = 22.0
    a = graph_point(origin, x_step, y_step, 0, 1)
    b = graph_point(origin, x_step, y_step, 2, 5)
    return {
        'width': 400,
        'height': 260,
        'grid': {'origin': list(origin), 'xMin': -1, 'xMax': 8, 'yMin': -2, 'yMax': 6, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'A': [round(a[0], 2), round(a[1], 2)], 'B': [round(b[0], 2), round(b[1], 2)]},
        'polylines': [{'points': sample_line_curve(origin, x_step, y_step, slope=2, intercept=1, x_min=-1, x_max=2.5, step=0.1, y_min=-2, y_max=6), 'stroke': ACCENT_STROKE, 'strokeWidth': 3}],
        'texts': [{'text': '两个已知点唯一确定一条直线', 'at': [214, 30]}],
        'legendItems': [{'label': '所求直线 y=2x+1', 'stroke': ACCENT_STROKE}, {'label': '已知点 A(0,1)、B(2,5)', 'stroke': BASE_STROKE, 'marker': 'point'}],
        'legendOrigin': [234, 64],
        'labelOffsets': {'A': [-10, -10], 'B': [10, -10]},
        'hiddenLabels': ['O'],
    }


def preset_linear_application() -> dict:
    origin = (86.0, 192.0)
    x_step = 30.0
    y_step = 18.0
    c = graph_point(origin, x_step, y_step, 0, 2)
    d = graph_point(origin, x_step, y_step, 4, 6)
    return {
        'width': 400,
        'height': 260,
        'grid': {'origin': list(origin), 'xMin': 0, 'xMax': 8, 'yMin': 0, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'C': [round(c[0], 2), round(c[1], 2)], 'D': [round(d[0], 2), round(d[1], 2)]},
        'polylines': [{'points': sample_line_curve(origin, x_step, y_step, slope=1, intercept=2, x_min=0, x_max=6, step=0.2, y_min=0, y_max=8), 'stroke': ACCENT_STROKE, 'strokeWidth': 3}],
        'texts': [{'text': '示例：总费用 = 单价 × 数量 + 固定费用', 'at': [218, 30]}],
        'legendItems': [{'label': '费用模型 y=x+2', 'stroke': ACCENT_STROKE}, {'label': '固定费用对应 y 轴截距', 'stroke': '#34c759'}],
        'legendOrigin': [236, 64],
        'labelOffsets': {'C': [12, 16], 'D': [10, -10]},
        'hiddenLabels': ['O'],
    }


def preset_quadratic_overview() -> dict:
    origin = (94.0, 194.0)
    x_step = 28.0
    y_step = 18.0
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -3, 'xMax': 7, 'yMin': -3, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': [
            {'points': sample_parabola_curve(origin, x_step, y_step, a=0.5, h=1, k=-1, x_min=-3, x_max=5, step=0.08, y_min=-3, y_max=8), 'stroke': ACCENT_STROKE, 'strokeWidth': 3},
            {'points': sample_parabola_curve(origin, x_step, y_step, a=-0.5, h=2, k=5, x_min=-1, x_max=5, step=0.08, y_min=-3, y_max=8), 'stroke': '#34c759', 'strokeWidth': 3},
        ],
        'texts': [{'text': 'a 决定开口方向，顶点决定位置', 'at': [226, 30]}],
        'legendItems': [{'label': 'a>0 开口向上', 'stroke': ACCENT_STROKE}, {'label': 'a<0 开口向下', 'stroke': '#34c759'}],
        'legendOrigin': [258, 64],
        'hiddenLabels': ['O'],
    }


def preset_quadratic_form() -> dict:
    origin = (94.0, 194.0)
    x_step = 28.0
    y_step = 18.0
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -3, 'xMax': 7, 'yMin': -3, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': [{'points': sample_parabola_curve(origin, x_step, y_step, a=1, h=2, k=-1, x_min=-1, x_max=5, step=0.08, y_min=-3, y_max=8), 'stroke': ACCENT_STROKE, 'strokeWidth': 3}],
        'texts': [{'text': '同一抛物线可写成一般式、顶点式等不同形式', 'at': [226, 30]}, {'text': 'y=x²-4x+3=(x-2)²-1', 'at': [244, 230], 'size': 13}],
        'legendItems': [{'label': '二次函数图像', 'stroke': ACCENT_STROKE}],
        'legendOrigin': [284, 64],
        'hiddenLabels': ['O'],
    }


def preset_quadratic_opening() -> dict:
    origin = (94.0, 194.0)
    x_step = 28.0
    y_step = 18.0
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -3, 'xMax': 7, 'yMin': -3, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': [
            {'points': sample_parabola_curve(origin, x_step, y_step, a=0.8, h=1, k=-1, x_min=-2, x_max=4, step=0.08, y_min=-3, y_max=8), 'stroke': ACCENT_STROKE, 'strokeWidth': 3},
            {'points': sample_parabola_curve(origin, x_step, y_step, a=-0.8, h=3, k=5, x_min=0, x_max=6, step=0.08, y_min=-3, y_max=8), 'stroke': '#34c759', 'strokeWidth': 3},
        ],
        'texts': [{'text': '系数 a 的正负决定开口方向', 'at': [218, 30]}],
        'legendItems': [{'label': 'a>0', 'stroke': ACCENT_STROKE}, {'label': 'a<0', 'stroke': '#34c759'}],
        'legendOrigin': [308, 64],
        'hiddenLabels': ['O'],
    }


def preset_quadratic_vertex() -> dict:
    origin = (94.0, 194.0)
    x_step = 28.0
    y_step = 18.0
    v = graph_point(origin, x_step, y_step, 2, -1)
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -3, 'xMax': 7, 'yMin': -3, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'V': [round(v[0], 2), round(v[1], 2)]},
        'polylines': [{'points': sample_parabola_curve(origin, x_step, y_step, a=1, h=2, k=-1, x_min=-1, x_max=5, step=0.08, y_min=-3, y_max=8), 'stroke': ACCENT_STROKE, 'strokeWidth': 3}],
        'guides': [{'from': [v[0], 50], 'to': [v[0], 230], 'style': 'guide'}],
        'texts': [{'text': '顶点是最值点，对称轴经过顶点', 'at': [218, 30]}],
        'legendItems': [{'label': '抛物线', 'stroke': ACCENT_STROKE}, {'label': '对称轴 x=2', 'stroke': GUIDE_STROKE, 'dashed': True}, {'label': '顶点 V(2,-1)', 'stroke': BASE_STROKE, 'marker': 'point'}],
        'legendOrigin': [250, 58],
        'labelOffsets': {'V': [14, 16]},
        'hiddenLabels': ['O'],
    }


def preset_quadratic_shift() -> dict:
    origin = (94.0, 194.0)
    x_step = 28.0
    y_step = 18.0
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -3, 'xMax': 7, 'yMin': -3, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': [
            {'points': sample_parabola_curve(origin, x_step, y_step, a=1, h=0, k=0, x_min=-2.5, x_max=2.5, step=0.08, y_min=-3, y_max=8), 'stroke': '#34c759', 'strokeWidth': 3},
            {'points': sample_parabola_curve(origin, x_step, y_step, a=1, h=2, k=1, x_min=-0.5, x_max=4.5, step=0.08, y_min=-3, y_max=8), 'stroke': ACCENT_STROKE, 'strokeWidth': 3},
        ],
        'texts': [{'text': '由 y=x² 平移得到 y=(x-2)²+1', 'at': [222, 30]}],
        'legendItems': [{'label': '原图像 y=x²', 'stroke': '#34c759'}, {'label': '平移后 y=(x-2)²+1', 'stroke': ACCENT_STROKE}],
        'legendOrigin': [226, 58],
        'hiddenLabels': ['O'],
    }


def preset_quadratic_application() -> dict:
    origin = (94.0, 194.0)
    x_step = 28.0
    y_step = 18.0
    m = graph_point(origin, x_step, y_step, 2, 4)
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -1, 'xMax': 6, 'yMin': -1, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'M': [round(m[0], 2), round(m[1], 2)]},
        'polylines': [{'points': sample_parabola_curve(origin, x_step, y_step, a=-1, h=2, k=4, x_min=-0.5, x_max=4.5, step=0.08, y_min=-1, y_max=8), 'stroke': ACCENT_STROKE, 'strokeWidth': 3}],
        'guides': [{'from': 'M', 'to': [m[0], origin[1]]}, {'from': 'M', 'to': [origin[0], m[1]]}],
        'texts': [{'text': '最值问题通常对应顶点处的最大值或最小值', 'at': [220, 30]}],
        'legendItems': [{'label': '应用模型抛物线', 'stroke': ACCENT_STROKE}, {'label': '最值点 M', 'stroke': BASE_STROKE, 'marker': 'point'}],
        'legendOrigin': [244, 58],
        'labelOffsets': {'M': [12, -10]},
        'hiddenLabels': ['O'],
    }


def preset_inverse_overview() -> dict:
    origin = (194.0, 132.0)
    x_step = 24.0
    y_step = 20.0
    positive = sample_inverse_curve(origin, x_step, y_step, k=4, x_min=-6, x_max=6, step=0.15, y_min=-5, y_max=5)
    negative = sample_inverse_curve(origin, x_step, y_step, k=-4, x_min=-6, x_max=6, step=0.15, y_min=-5, y_max=5)
    polylines = []
    for branch in positive:
        polylines.append({'points': branch, 'stroke': ACCENT_STROKE, 'strokeWidth': 3})
    for branch in negative:
        polylines.append({'points': branch, 'stroke': '#34c759', 'strokeWidth': 3})
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -6, 'xMax': 6, 'yMin': -5, 'yMax': 5, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': polylines,
        'texts': [{'text': 'k 的正负决定双曲线所在象限', 'at': [206, 28]}],
        'legendItems': [{'label': 'k>0，例如 y=4/x', 'stroke': ACCENT_STROKE}, {'label': 'k<0，例如 y=-4/x', 'stroke': '#34c759'}],
        'legendOrigin': [246, 56],
        'hiddenLabels': ['O'],
    }


def preset_inverse_basic() -> dict:
    origin = (194.0, 132.0)
    x_step = 24.0
    y_step = 20.0
    p = graph_point(origin, x_step, y_step, 2, 3)
    q = graph_point(origin, x_step, y_step, 3, 2)
    branches = sample_inverse_curve(origin, x_step, y_step, k=6, x_min=-6, x_max=6, step=0.15, y_min=-5, y_max=5)
    polylines = [{'points': branch, 'stroke': ACCENT_STROKE, 'strokeWidth': 3} for branch in branches]
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -6, 'xMax': 6, 'yMin': -5, 'yMax': 5, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'P': [round(p[0], 2), round(p[1], 2)], 'Q': [round(q[0], 2), round(q[1], 2)]},
        'polylines': polylines,
        'texts': [{'text': '当 xy=6 保持不变时，点会落在同一双曲线上', 'at': [210, 28]}],
        'legendItems': [{'label': '函数图像 y=6/x', 'stroke': ACCENT_STROKE}, {'label': '样本点 P、Q', 'stroke': BASE_STROKE, 'marker': 'point'}],
        'legendOrigin': [250, 56],
        'labelOffsets': {'P': [12, -8], 'Q': [12, -8]},
        'hiddenLabels': ['O'],
    }


def preset_inverse_features() -> dict:
    origin = (194.0, 132.0)
    x_step = 24.0
    y_step = 20.0
    branches = sample_inverse_curve(origin, x_step, y_step, k=4, x_min=-6, x_max=6, step=0.15, y_min=-5, y_max=5)
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -6, 'xMax': 6, 'yMin': -5, 'yMax': 5, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': [{'points': branch, 'stroke': ACCENT_STROKE, 'strokeWidth': 3} for branch in branches],
        'texts': [{'text': '双曲线靠近坐标轴但不会与坐标轴相交', 'at': [206, 28]}],
        'legendItems': [{'label': '双曲线分支', 'stroke': ACCENT_STROKE}, {'label': '坐标轴是渐近线', 'stroke': GUIDE_STROKE, 'dashed': True}],
        'legendOrigin': [252, 56],
        'hiddenLabels': ['O'],
    }


def preset_inverse_properties() -> dict:
    origin = (194.0, 132.0)
    x_step = 24.0
    y_step = 20.0
    positive = sample_inverse_curve(origin, x_step, y_step, k=5, x_min=-6, x_max=6, step=0.15, y_min=-5, y_max=5)
    negative = sample_inverse_curve(origin, x_step, y_step, k=-5, x_min=-6, x_max=6, step=0.15, y_min=-5, y_max=5)
    polylines = [{'points': branch, 'stroke': ACCENT_STROKE, 'strokeWidth': 3} for branch in positive]
    polylines += [{'points': branch, 'stroke': '#34c759', 'strokeWidth': 3} for branch in negative]
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -6, 'xMax': 6, 'yMin': -5, 'yMax': 5, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin)},
        'polylines': polylines,
        'texts': [{'text': 'k>0 时位于第一、三象限；k<0 时位于第二、四象限', 'at': [206, 28]}],
        'legendItems': [{'label': 'k>0', 'stroke': ACCENT_STROKE}, {'label': 'k<0', 'stroke': '#34c759'}],
        'legendOrigin': [306, 56],
        'hiddenLabels': ['O'],
    }


def preset_inverse_application() -> dict:
    origin = (194.0, 132.0)
    x_step = 24.0
    y_step = 16.0
    p = graph_point(origin, x_step, y_step, 2, 6)
    q = graph_point(origin, x_step, y_step, 4, 3)
    branches = sample_inverse_curve(origin, x_step, y_step, k=12, x_min=-6, x_max=6, step=0.12, y_min=-1, y_max=8)
    polylines = [{'points': branch, 'stroke': ACCENT_STROKE, 'strokeWidth': 3} for branch in branches]
    return {
        'width': 410,
        'height': 270,
        'grid': {'origin': list(origin), 'xMin': -1, 'xMax': 8, 'yMin': -1, 'yMax': 8, 'xStep': x_step, 'yStep': y_step},
        'points': {'O': list(origin), 'P': [round(p[0], 2), round(p[1], 2)], 'Q': [round(q[0], 2), round(q[1], 2)]},
        'polylines': polylines,
        'texts': [{'text': '实际应用中常表示“数量增大，单位量减小”', 'at': [210, 28]}],
        'legendItems': [{'label': '应用模型 y=12/x', 'stroke': ACCENT_STROKE}, {'label': '典型样本点', 'stroke': BASE_STROKE, 'marker': 'point'}],
        'legendOrigin': [246, 56],
        'labelOffsets': {'P': [12, -8], 'Q': [12, -8]},
        'hiddenLabels': ['O'],
    }


PRESETS = {
    'line-ray-segment': preset_line_ray_segment,
    'angle-measure': preset_angle_measure,
    'angle-bisector': preset_angle_bisector,
    'complementary-supplementary': preset_complementary_supplementary,
    'intersecting-angles': preset_intersecting_angles,
    'perpendicular': preset_perpendicular,
    'parallel-transversal': preset_parallel_transversal,
    'coordinate-point': preset_coordinate_point,
    'coordinate-polygon': preset_coordinate_polygon,
    'triangle-basic': preset_triangle_basic,
    'triangle-sides': preset_triangle_sides,
    'triangle-exterior': preset_triangle_exterior,
    'polygon-sum': preset_polygon_sum,
    'congruent': preset_congruent,
    'right-congruent': preset_right_congruent,
    'symmetry': preset_symmetry,
    'reflection': preset_reflection,
    'perpendicular-bisector': preset_perpendicular_bisector,
    'isosceles': preset_isosceles,
    'right-triangle': preset_right_triangle,
    'parallelogram': preset_parallelogram,
    'rotation': preset_rotation,
    'circle-basic': preset_circle_basic,
    'chord-arc': preset_chord_arc,
    'inscribed': preset_inscribed,
    'line-circle': preset_line_circle,
    'tangent-polygon': preset_tangent_polygon,
    'similar': preset_similar,
    'homothety': preset_homothety,
    'trig': preset_trig,
    'elevation': preset_elevation,
    'projection-views': preset_projection_views,
    'linear-overview': preset_linear_overview,
    'linear-concept': preset_linear_concept,
    'linear-compare': preset_linear_compare,
    'linear-properties': preset_linear_properties,
    'linear-two-points': preset_linear_two_points,
    'linear-application': preset_linear_application,
    'quadratic-overview': preset_quadratic_overview,
    'quadratic-form': preset_quadratic_form,
    'quadratic-opening': preset_quadratic_opening,
    'quadratic-vertex': preset_quadratic_vertex,
    'quadratic-shift': preset_quadratic_shift,
    'quadratic-application': preset_quadratic_application,
    'inverse-overview': preset_inverse_overview,
    'inverse-basic': preset_inverse_basic,
    'inverse-features': preset_inverse_features,
    'inverse-properties': preset_inverse_properties,
    'inverse-application': preset_inverse_application,
}


def load_geometry_spec(source: str) -> dict:
    spec = json.loads(source)
    if not isinstance(spec, dict):
        raise ValueError('geometry spec must be a JSON object')
    preset = spec.get('preset')
    if preset:
        if preset not in PRESETS:
            raise ValueError(f'unknown geometry preset {preset}')
        spec = merge_dicts(PRESETS[preset](), {key: value for key, value in spec.items() if key != 'preset'})
    if not isinstance(spec.get('points'), dict) or not spec['points']:
        raise ValueError('geometry spec requires non-empty points')
    return spec


def render_geometry_svg(source: str) -> str:
    spec = load_geometry_spec(source)
    points = point_map(spec)
    width = int(spec.get('width', 320))
    height = int(spec.get('height', 220))
    aria_label = escape(str(spec.get('title', '几何示意图')), quote=True)
    segments, segment_texts = render_segments(points, spec)
    rays, ray_texts = render_rays(points, spec)
    arcs, arc_texts = render_arcs(points, spec)
    angles, angle_texts = render_angles(points, spec)
    box_connections, box_connection_texts = render_box_connections(points, spec)
    body = [
        '<defs><marker id="geo-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto" markerUnits="strokeWidth"><path d="M 0 0 L 8 4 L 0 8 z" fill="#0071e3" /></marker></defs>',
        f'<rect {svg_attrs({"width": "100%", "height": "100%", "rx": 20, "fill": str(spec.get("background", "#fbfbfd"))})} />',
        *render_grid(spec),
        *render_guides(points, spec),
        *render_boxes(points, spec),
        *box_connections,
        *render_polygons(points, spec),
        *render_polylines(points, spec),
        *render_circles(points, spec),
        *render_lines(points, spec),
        *segments,
        *rays,
        *arcs,
        *angles,
        *render_right_angles(points, spec),
        *render_mid_marks(points, spec.get('ticks', []), spacing=10, length=9),
        *render_mid_marks(points, spec.get('parallelMarks', []), spacing=12, length=8),
        *render_points_and_labels(points, {**spec, 'texts': []}),
        *segment_texts,
        *ray_texts,
        *arc_texts,
        *angle_texts,
        *box_connection_texts,
        *render_legend(spec),
        *render_points_and_labels(points, {'points': spec['points'], 'hiddenPoints': list(points.keys()), 'hiddenLabels': list(points.keys()), 'texts': spec.get('texts', [])}),
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{aria_label}">'
        f'{"".join(body)}</svg>'
    )


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print('Usage: render_geometry.py <input.json> <output.svg>', file=sys.stderr)
        return 1
    input_path = Path(argv[1])
    output_path = Path(argv[2])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_geometry_svg(input_path.read_text(encoding='utf-8')), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
