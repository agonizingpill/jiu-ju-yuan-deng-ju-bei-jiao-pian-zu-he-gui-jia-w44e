"""走台领片的配片规划。

单片透过率取该签条成分谱的重构曲线，叠片取各片逐波段相乘。
色差为四波段透过率向量与灯位目标曲线之间的欧氏距离。
"""

from itertools import combinations

BANDS = 4
EPSILON = 1e-12


def _round(value):
    return round(float(value) + 0.0, 6)


def profile_bands(weights, components):
    """按非负成分谱重构一条色片的四波段透过率，无法估算时返回 None。"""
    if not (isinstance(weights, (list, tuple)) and isinstance(components, (list, tuple))
            and len(weights) == len(components) and len(components) > 0):
        return None
    try:
        if any(float(weight) < 0 for weight in weights):
            return None
    except (TypeError, ValueError):
        return None
    bands = []
    for index in range(BANDS):
        try:
            value = sum(float(weight) * float(component[index])
                        for weight, component in zip(weights, components))
        except (TypeError, ValueError, IndexError):
            return None
        if not (value == value) or value < 0:
            return None
        bands.append(min(1.0, _round(value)))
    return bands


def stack_bands(sheets):
    """把若干单片的透过率逐波段相乘，得到叠片透过率。"""
    result = [1.0] * BANDS
    for bands in sheets:
        result = [a * b for a, b in zip(result, bands)]
    return [_round(x) for x in result]


def deviation(bands, target):
    """四波段透过率之间的色差（欧氏距离）。"""
    return _round(sum((a - b) ** 2 for a, b in zip(bands, target)) ** 0.5)


def _options(lamp, codes, sheets):
    target = lamp['target']
    limit = lamp['limit']
    found = []
    for size in (1, 2):
        for chosen in combinations(codes, size):
            bands = stack_bands([sheets[code] for code in chosen])
            color_gap = deviation(bands, target)
            if color_gap <= limit + EPSILON:
                found.append({'sheets': list(chosen), 'bands': bands, 'deviation': color_gap})
    found.sort(key=lambda option: (option['deviation'], option['sheets']))
    return found


def plan(lamps, sheets):
    """给整场灯位配片。

    lamps: [{'name': str, 'target': [4], 'limit': float}, ...]
    sheets: {色片签条号: [4], ...}，盒内剩余、仍可估算的单片。

    每盏一至两片，同一片不得分给两盏灯，色差不得超过该灯上限；
    在配齐整场的前提下使总偏差最小。配不齐返回 None。
    """
    if not lamps or not sheets:
        return None
    codes = sorted(sheets)
    options = [_options(lamp, codes, sheets) for lamp in lamps]
    if any(not found for found in options):
        return None

    floor = [min(option['deviation'] for option in found) for found in options]
    order = sorted(range(len(lamps)), key=lambda index: (len(options[index]), index))
    tail = [0.0] * (len(order) + 1)
    for position in range(len(order) - 1, -1, -1):
        tail[position] = tail[position + 1] + floor[order[position]]

    best = {'total': None, 'chosen': None}
    chosen = [None] * len(lamps)

    def search(position, used, total):
        if best['total'] is not None and total + tail[position] > best['total'] + EPSILON:
            return
        if position == len(order):
            if best['total'] is None or total < best['total'] - EPSILON:
                best['total'] = total
                best['chosen'] = list(chosen)
            return
        index = order[position]
        for option in options[index]:
            if used.isdisjoint(option['sheets']):
                chosen[index] = option
                search(position + 1, used.union(option['sheets']), total + option['deviation'])
        chosen[index] = None

    search(0, frozenset(), 0.0)
    if best['chosen'] is None:
        return None
    return [{'lamp': lamps[index]['name'], 'sheets': best['chosen'][index]['sheets'],
             'bands': best['chosen'][index]['bands'],
             'deviation': best['chosen'][index]['deviation']}
            for index in range(len(lamps))]
