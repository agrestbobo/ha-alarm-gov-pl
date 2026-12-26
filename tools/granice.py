"""Granice powiatów i województw dla mapy, uproszczone razem, żeby sąsiedzi się stykali.

Użycie: python3 tools/granice.py powiaty-medium.geojson wojewodztwa-medium.geojson
Pliki: https://github.com/ppatrzyk/polska-geojson (dane: Państwowy Rejestr Granic, GUGiK).
"""

from __future__ import annotations

from collections import defaultdict
import importlib
import json
import math
from pathlib import Path
import sys
import types

ROOT = Path(__file__).parents[1] / "custom_components/alarm_gov_pl"
sys.modules["agp"] = types.ModuleType("agp")
sys.modules["agp"].__path__ = [str(ROOT)]
logic = importlib.import_module("agp.logic")
WIDTH, STEP = 1000, 0.9  # szerokość rysunku i dokładność uproszczenia
WEST, NORTH, EAST, SOUTH, MIDDLE = 14.07, 54.86, 24.2, 48.98, 52.0
SCALE = WIDTH / ((EAST - WEST) * math.cos(math.radians(MIDDLE)))
RENAMED = {"powiat jeleniogórski": "powiat karkonoski"}


def rings(shape):
    many = (
        shape["coordinates"]
        if shape["type"] == "MultiPolygon"
        else [shape["coordinates"]]
    )
    for polygon in many:
        for ring in polygon:
            points = [(round(x, 6), round(y, 6)) for x, y in ring]
            clean = [p for p, q in zip(points, points[1:]) if p != q]
            if len(clean) > 2:
                yield clean


def inside(point, ring):
    x, y = point
    hit = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
    return hit


def project(point):
    lon, lat = point
    return (
        (lon - WEST) * math.cos(math.radians(MIDDLE)) * SCALE,
        (NORTH - lat) * SCALE,
    )


def area(points):
    return (
        sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
        / 2
    )


def center(points):
    size = area(points) * 6
    pairs = list(zip(points, points[1:] + points[:1]))
    x = sum((a[0] + b[0]) * (a[0] * b[1] - b[0] * a[1]) for a, b in pairs) / size
    y = sum((a[1] + b[1]) * (a[0] * b[1] - b[0] * a[1]) for a, b in pairs) / size
    return round(x), round(y)


def simplify(points):
    """Douglas-Peucker bez rekurencji."""
    keep, stack = {0, len(points) - 1}, [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (ax, ay), (bx, by) = points[first], points[last]
        length = math.hypot(bx - ax, by - ay)
        best, where = STEP, None
        for i in range(first + 1, last):
            x, y = points[i]
            off = (
                abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / length
                if length
                else math.hypot(x - ax, y - ay)
            )
            if off > best:
                best, where = off, i
        if where:
            keep.add(where)
            stack += [(first, where), (where, last)]
    return [points[i] for i in sorted(keep)]


def main(county_file, region_file):
    names = json.loads((ROOT / "powiaty.json").read_text(encoding="utf-8"))
    codes = {(code[:2], name): code for code, name in names.items()}
    codes |= {
        (code[:2], f"powiat {name}".lower()): code
        for code, name in logic.CITY_COUNTIES.items()
    }
    regions = {name: code for code, name in logic.VOIVODESHIPS.items()}
    where = [
        (regions[f["properties"]["nazwa"]], list(rings(f["geometry"])))
        for f in json.loads(Path(region_file).read_text(encoding="utf-8"))["features"]
    ]
    counties = {}
    for feature in json.loads(Path(county_file).read_text(encoding="utf-8"))[
        "features"
    ]:
        shape = list(rings(feature["geometry"]))
        big = max(shape, key=lambda ring: abs(area(ring)))
        # Punkt tuż przy brzegu większości, więc głosuje kilkanaście wierzchołków
        votes = defaultdict(int)
        for point in big[:: max(1, len(big) // 15)]:
            for code, border in where:
                votes[code] += any(inside(point, ring) for ring in border)
        name = feature["properties"]["nazwa"].lower()
        name = RENAMED.get(name, name)
        found = [
            codes[(code, name)]
            for code in sorted(votes, key=lambda c: -votes[c])
            if (code, name) in codes and votes[code]
        ]
        if not found:
            sys.exit(f"Nie wiem, który to powiat: {name} {dict(votes)}")
        counties[found[0]] = shape
    missing = set(codes.values()) - set(counties)
    if missing:
        sys.exit(f"Brakuje: {missing}")

    around = defaultdict(set)
    for shape in counties.values():
        for ring in shape:
            for a, b in zip(ring, ring[1:] + ring[:1]):
                around[a].add(b)
                around[b].add(a)
    arcs, sides, drawn = {}, defaultdict(set), {}
    for code, shape in counties.items():
        drawn[code] = []
        for ring in shape:
            knots = [i for i, p in enumerate(ring) if len(around[p]) != 2]
            start = knots[0] if knots else min(range(len(ring)), key=ring.__getitem__)
            ring = ring[start:] + ring[:start] + [ring[start]]
            cut = [i for i, p in enumerate(ring) if len(around[p]) != 2]
            cut = cut or [0, len(ring) - 1]
            parts = []
            for a, b in zip(cut, cut[1:]):
                arc = ring[a : b + 1]
                turned = arc[::-1]
                if arc[0] == arc[-1]:  # wyspa: ten sam obwód w obie strony
                    key, flip = tuple(min(arc, turned)), min(arc, turned) != arc
                else:
                    key, flip = tuple(min(arc, turned)), turned < arc
                if key not in arcs:
                    arcs[key] = [
                        (round(x, 1), round(y, 1))
                        for x, y in simplify([project(p) for p in key])
                    ]
                sides[key].add(code[:2])
                parts.append((key, flip))
            drawn[code].append(parts)

    def outline(parts):
        points = []
        for key, flip in parts:
            line = arcs[key][::-1] if flip else arcs[key]
            points += line[:-1]
        return points

    result = {}
    everyone = {**names, **logic.CITY_COUNTIES}
    for code in sorted(drawn):
        shape = [ring for ring in map(outline, drawn[code]) if len(ring) > 2]
        big = max(shape, key=lambda ring: abs(area(ring)))
        shape = [ring for ring in shape if ring is big or abs(area(ring)) > 2]
        flat = [[round(v * 10) for p in ring for v in p] for ring in shape]
        result[code] = [everyone[code].removeprefix("powiat "), *center(big), flat]

    borders = {}
    for region, name in logic.VOIVODESHIPS.items():
        # Zewnętrzne odcinki: po drugiej stronie jest inne województwo albo nic
        count = defaultdict(int)
        for code, shape in drawn.items():
            if code[:2] == region:
                for parts in shape:
                    for key, _ in parts:
                        count[key] += 1
        ends = defaultdict(list)
        outer = [key for key, number in count.items() if number == 1]
        for key in outer:
            ends[arcs[key][0]].append(key)
            ends[arcs[key][-1]].append(key)
        left, loops = set(outer), []
        while left:
            key = left.pop()
            line = list(arcs[key])
            while line[0] != line[-1]:
                following = next((k for k in ends[line[-1]] if k in left), None)
                if following is None:
                    break
                left.discard(following)
                more = arcs[following]
                line += (more if more[0] == line[-1] else more[::-1])[1:]
            loops.append(line[:-1])
        big = max(loops, key=lambda ring: abs(area(ring)))
        loops = [ring for ring in loops if ring is big or abs(area(ring)) > 2]
        path = ""
        for ring in loops:
            x, y = round(ring[0][0] * 10), round(ring[0][1] * 10)
            path += f"M{x / 10:g} {y / 10:g}"
            for px, py in ring[1:]:
                nx, ny = round(px * 10), round(py * 10)
                path += f"l{(nx - x) / 10:g} {(ny - y) / 10:g}"
                x, y = nx, ny
            path += "z"
        borders[region] = [name, path, *center(big)]

    height = math.ceil((NORTH - SOUTH) * SCALE)
    data = {
        "projekcja": [WEST, NORTH, math.cos(math.radians(MIDDLE)) * SCALE, SCALE],
        "powiaty": result,
    }
    (ROOT / "frontend/powiaty.json").write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    lines = [
        "// Granice województw: Państwowy Rejestr Granic (GUGiK). Plik utworzony przez tools/granice.py.",
        f'export const VIEW = "0 0 {WIDTH} {height}";',
        "// kod TERYT: [nazwa, kształt, środek x, środek y]",
        "export const SHAPES = {",
        *(
            f"  {json.dumps(code)}: {json.dumps(shape, ensure_ascii=False)},"
            for code, shape in borders.items()
        ),
        "};",
    ]
    (ROOT / "frontend/wojewodztwa.js").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


main(*sys.argv[1:])
