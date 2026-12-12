"""공식 로컬 API: 키워드·카테고리 검색, 주소↔좌표, 좌표→행정구역, 좌표계 변환. 그리고 '장소 아무거나' 풀기."""
from __future__ import annotations

import re

from .client import DAPI, Client, KakaoError

CATEGORIES = {
    "MT1": "대형마트", "CS2": "편의점", "PS3": "어린이집·유치원", "SC4": "학교", "AC5": "학원",
    "PK6": "주차장", "OL7": "주유소·충전소", "SW8": "지하철역", "BK9": "은행", "CT1": "문화시설",
    "AG2": "중개업소", "PO3": "공공기관", "AT4": "관광명소", "AD5": "숙박", "FD6": "음식점",
    "CE7": "카페", "HP8": "병원", "PM9": "약국",
}
COORD_SYSTEMS = ("WGS84", "WCONGNAMUL", "CONGNAMUL", "WTM", "TM", "KTM", "UTM", "BESSEL", "WKTM", "WUTM")
_COORD = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*$")
_PLACE_URL = re.compile(r"place\.map\.kakao\.com/(?:m/)?(\d+)")


def _doc(d: dict) -> dict:
    out = {"id": d.get("id"), "name": d.get("place_name"), "category": d.get("category_name"),
           "category_code": d.get("category_group_code") or None, "phone": d.get("phone") or None,
           "address": d.get("address_name"), "road_address": d.get("road_address_name") or None,
           "x": _f(d.get("x")), "y": _f(d.get("y")), "place_url": d.get("place_url")}
    if d.get("distance"):
        out["distance_m"] = int(d["distance"])
    return out


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _search_params(x, y, radius, rect, page, size, sort):
    p = {"page": max(1, min(int(page), 45)), "size": max(1, min(int(size), 15))}
    if x is not None and y is not None:
        p.update(x=x, y=y)
        if radius:
            p["radius"] = max(0, min(int(radius), 20000))
    if rect:
        p["rect"] = rect
    if sort in ("accuracy", "distance"):
        p["sort"] = sort
    return p


async def keyword(c: Client, query: str, *, x=None, y=None, radius=None, rect=None, category=None,
                  page=1, size=15, sort="accuracy") -> dict:
    p = {"query": query, **_search_params(x, y, radius, rect, page, size, sort)}
    if category:
        p["category_group_code"] = _cat(category)
    j = await c.official("keyword", f"{DAPI}/v2/local/search/keyword.json", params=p)
    return _search_out(j)


async def category(c: Client, code: str, *, x=None, y=None, radius=None, rect=None, page=1, size=15,
                   sort="accuracy") -> dict:
    if (x is None or y is None) and not rect:
        raise ValueError("category_search 는 좌표(x,y)나 rect 가 필요합니다")
    p = {"category_group_code": _cat(code), **_search_params(x, y, radius or 1000, rect, page, size, sort)}
    j = await c.official("category", f"{DAPI}/v2/local/search/category.json", params=p)
    return _search_out(j)


def _cat(code: str) -> str:
    code = code.strip().upper()
    if code not in CATEGORIES:
        names = {v: k for k, v in CATEGORIES.items()}
        code = names.get(code, code)
    if code not in CATEGORIES:
        raise ValueError("category 는 다음 코드 중 하나입니다: " + ", ".join(f"{k}({v})" for k, v in CATEGORIES.items()))
    return code


def _search_out(j: dict) -> dict:
    meta = j.get("meta") or {}
    sn = meta.get("same_name")
    return {
        "total": meta.get("total_count"), "pageable": meta.get("pageable_count"), "is_end": meta.get("is_end"),
        "same_name": {"region": sn.get("region"), "keyword": sn.get("keyword"),
                      "selected_region": sn.get("selected_region")} if sn else None,
        "places": [_doc(d) for d in j.get("documents") or []],
    }


async def address(c: Client, query: str, *, analyze_type="similar", page=1, size=10) -> list[dict]:
    j = await c.official("address", f"{DAPI}/v2/local/search/address.json",
                         params={"query": query, "analyze_type": analyze_type, "page": page, "size": min(size, 30)})
    out = []
    for d in j.get("documents") or []:
        a, ra = d.get("address") or {}, d.get("road_address") or {}
        out.append({
            "address": d.get("address_name"), "type": d.get("address_type"), "x": _f(d.get("x")), "y": _f(d.get("y")),
            "jibun": {k: a.get(k) for k in ("address_name", "region_1depth_name", "region_2depth_name",
                                            "region_3depth_name", "region_3depth_h_name", "h_code", "b_code",
                                            "mountain_yn", "main_address_no", "sub_address_no")} if a else None,
            "road": {k: ra.get(k) for k in ("address_name", "road_name", "underground_yn", "main_building_no",
                                            "sub_building_no", "building_name", "zone_no")} if ra else None,
        })
    return out


async def coord2address(c: Client, x: float, y: float, input_coord="WGS84") -> dict | None:
    j = await c.official("coord2address", f"{DAPI}/v2/local/geo/coord2address.json",
                         params={"x": x, "y": y, "input_coord": input_coord})
    docs = j.get("documents") or []
    if not docs:
        return None
    d = docs[0]
    return {"jibun": d.get("address"), "road": d.get("road_address")}


async def coord2region(c: Client, x: float, y: float, input_coord="WGS84") -> list[dict]:
    j = await c.official("coord2region", f"{DAPI}/v2/local/geo/coord2regioncode.json",
                         params={"x": x, "y": y, "input_coord": input_coord})
    return [{"type": "행정동" if d.get("region_type") == "H" else "법정동", "name": d.get("address_name"),
             "code": d.get("code")} for d in j.get("documents") or []]


async def transcoord(c: Client, x: float, y: float, src: str, dst: str) -> tuple[float, float]:
    src, dst = src.upper(), dst.upper()
    if src not in COORD_SYSTEMS or dst not in COORD_SYSTEMS:
        raise ValueError("coord_system 은 " + ", ".join(COORD_SYSTEMS) + " 중 하나")
    if src == dst:
        return x, y
    j = await c.official("transcoord", f"{DAPI}/v2/local/geo/transcoord.json",
                         params={"x": x, "y": y, "input_coord": src, "output_coord": dst})
    d = (j.get("documents") or [{}])[0]
    return float(d["x"]), float(d["y"])


# ── '장소 아무거나' 풀기: 장소 ID·장소 링크·좌표·주소·지명 ──

def parse_coord(s: str) -> tuple[float, float] | None:
    """'x,y'(경도,위도) 또는 '위도,경도'. 한국 범위로 순서를 알아낸다."""
    m = _COORD.match(s or "")
    if not m:
        return None
    a, b = float(m.group(1)), float(m.group(2))
    if 30 <= a <= 45 and 120 <= b <= 135:       # 위도,경도로 준 것
        a, b = b, a
    return a, b


def place_id_of(s: str) -> str | None:
    s = (s or "").strip()
    if s.isdigit():
        return s
    m = _PLACE_URL.search(s)
    return m.group(1) if m else None


async def resolve_point(c: Client, s: str) -> dict:
    """장소 ID·링크·좌표·주소·지명 → {'x','y','name','id'?}."""
    s = (s or "").strip()
    if not s:
        raise ValueError("위치가 비었습니다")
    xy = parse_coord(s)
    if xy:
        return {"x": xy[0], "y": xy[1], "name": s}
    pid = place_id_of(s)
    if pid:
        from . import detail   # 장소 ID 의 좌표는 상세(비공식)에만 있다
        p = await detail.panel3(c, pid)
        sm = p.get("summary") or {}
        pt = sm.get("point") or {}
        if not pt:
            raise KakaoError(f"장소 {pid} 의 좌표를 찾지 못했습니다")
        return {"x": pt["lon"], "y": pt["lat"], "name": sm.get("name") or pid, "id": pid}
    try:
        docs = await address(c, s, size=1)
    except KakaoError:
        docs = []
    if docs and docs[0]["x"] is not None:
        return {"x": docs[0]["x"], "y": docs[0]["y"], "name": s}
    r = await keyword(c, s, size=1)
    if not r["places"]:
        raise ValueError(f"'{s}' 의 위치를 찾지 못했습니다. 주소나 좌표(경도,위도)로 주세요.")
    p = r["places"][0]
    return {"x": p["x"], "y": p["y"], "name": p["name"], "id": p["id"]}


async def resolve_place_id(c: Client, s: str) -> str:
    pid = place_id_of(s)
    if pid:
        return pid
    r = await keyword(c, s, size=1)
    if not r["places"]:
        raise ValueError(f"'{s}' 장소를 찾지 못했습니다")
    return r["places"][0]["id"]
