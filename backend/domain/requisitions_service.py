from sqlalchemy import select

from core.records import get, insert, need, scan
from domain.color_profiles_model import color_profiles
from domain.filter_boxes_model import filter_boxes
from domain.gel_curves_model import gel_curves
from domain.requisition_plan import plan, profile_bands
from domain.requisitions_model import requisitions


def _stored_order(conn, code):
    """读出已提交的同号领片单。

    本函数须在取得片盒行锁之后作为本事务的第一条非锁定读调用：InnoDB 的一致性
    读快照在首条非锁定读时建立，此时若并发同号单已随片盒锁提交，这里必能读到，
    从而重试拿到原配片而非撞主键；也避免对领片单做锁定读带来的跨盒间隙锁。
    """
    row = conn.execute(
        select(requisitions).where(requisitions.c.code == code)).mappings().first()
    return dict(row) if row is not None else None


def _lamp_requests(conn, data):
    seen = set()
    requests = []
    for lamp in data.lamps:
        need(lamp.name not in seen, f'灯位 {lamp.name} 重复')
        seen.add(lamp.name)
        if lamp.curve is not None:
            curve = get(conn, gel_curves, lamp.curve)
            need(curve['rechecked'], f'目标曲线 {lamp.curve} 尚未复测')
            target = curve['bands']
        else:
            target = lamp.target
        need(len(target) == 4 and all(type(x) in (int, float) and 0 <= x <= 1 for x in target),
             f'灯位 {lamp.name} 的目标曲线需四个在 0 到 1 内的透过率')
        requests.append({'name': lamp.name, 'target': list(target), 'limit': lamp.limit})
    return requests


def _box_sheets(conn, box):
    """盒内每个可估算的签条，按其成分谱还原单片的四波段透过率。

    优先用 NMF 成分谱重构；旧签条缺成分谱时退回其复测曲线的读数。
    """
    sheets = {}
    for code in box['contents']:
        profile = conn.execute(
            select(color_profiles).where(color_profiles.c.code == code)).mappings().first()
        if profile is None:
            continue
        bands = profile_bands(profile['weights'], profile['components'])
        if bands is None:
            curve = conn.execute(
                select(gel_curves).where(gel_curves.c.code == profile['curve'])).mappings().first()
            if curve is not None and curve['rechecked']:
                bands = curve['bands']
        if bands is not None:
            sheets[code] = bands
    return sheets


def submit_requisition(conn, user, data):
    """提交一张走台领片单。

    同一单号重试时返回原先那套配片，不再出盒；整场配不齐则一片也不出盒。
    先锁定片盒行，使同时提交的两场依次领片，晚领者按盒里剩下的色片重配整场。
    """
    box = get(conn, filter_boxes, data.box, lock=True)
    replayed = _stored_order(conn, data.code)
    if replayed is not None:
        return replayed

    lamps = _lamp_requests(conn, data)
    allocation = plan(lamps, _box_sheets(conn, box))
    need(allocation is not None, '盒内剩余色片配不齐整场，未出盒')

    issued = sorted({sheet for item in allocation for sheet in item['sheets']})
    contents = [code for code in box['contents'] if code not in issued]
    conn.execute(filter_boxes.update().where(filter_boxes.c.code == box['code'])
                 .values(contents=contents, space=box['space'] + len(issued)))

    row = {'code': data.code, 'box': box['code'],
           'lamps': [lamp.model_dump() for lamp in data.lamps],
           'allocation': allocation,
           'total_deviation': round(sum(item['deviation'] for item in allocation), 6),
           'status': 'issued'}
    insert(conn, requisitions, **row)
    return row


def list_requisitions(conn, user):
    return scan(conn, requisitions)


def read_order(conn, user, code):
    return get(conn, requisitions, code)
