"""지역 인기 순위(비공식): 지역 + 분류·메뉴 → 인기 장소 20곳을 별점·후기 수째."""
from __future__ import annotations

from . import detail, local_api
from .client import Client

# /places/trend-rank/meta 목록 (2026-12-12). 모르는 이름이면 그때 목록을 다시 받는다.
KNOWN = {"전체": "category_all", "한식": "category_korean", "양식": "category_western", "일식": "category_japanese",
         "중식": "category_chinese", "아시안": "category_asian", "카페": "category_cafe", "관광지": "category_travel",
         "문화시설": "category_culture", "숙소": "category_lodge", "공원": "category_park", "쇼핑": "category_shopping",
         "파인다이닝": "menu_finedining", "돈가스": "menu_katsu", "칼국수": "menu_kalguksu", "초밥": "menu_sushi",
         "떡볶이": "menu_tteokbokki", "피자": "menu_pizza", "햄버거": "menu_burger", "만두": "menu_dumpling",
         "짬뽕": "menu_champon", "쌀국수": "menu_ricenoodle", "마라탕": "menu_hotpot", "양꼬치": "menu_lambskewer",
         "회": "menu_sashimi", "빵": "menu_bread", "치킨": "menu_chicken", "장어": "menu_eel", "국밥": "menu_gukbap",
         "닭갈비": "menu_dakgalbi", "삼겹살": "menu_porkbelly"}
LEVELS = {"dong": 3, "gu": 2, "si": 1}


async def _category_value(c: Client, category: str) -> str:
    v = (category or "전체").strip()
    if v.startswith(("category_", "menu_")):
        return v
    if v in KNOWN:
        return KNOWN[v]
    meta = await c.place("/places/trend-rank/meta") or {}
    for m in meta.get("category_or_menu") or []:
        if v in (m.get("name"), m.get("value")):
            return m["value"]
    raise ValueError("category 는 다음 중 하나: " + ", ".join(KNOWN))


async def _regions_near(c: Client, location: str) -> list[dict]:
    pid = local_api.place_id_of(location)
    if not pid:
        pt = await local_api.resolve_point(c, location)
        pid = pt.get("id")
        if not pid:   # 좌표·주소면 그 근처 장소 하나를 공식 검색으로 찾는다
            for code in ("FD6", "CE7", "AT4"):
                r = await local_api.category(c, code, x=pt["x"], y=pt["y"], radius=500, size=1, sort="distance")
                if r["places"]:
                    pid = r["places"][0]["id"]
                    break
        if not pid:
            raise ValueError("그 근처에서 지역을 알아낼 장소를 찾지 못했습니다. 장소 이름이나 ID 로 주세요.")
    p = await detail.panel3(c, pid)
    regions = [r for r in (p.get("summary") or {}).get("regions") or [] if r.get("id")]
    if not regions:
        raise ValueError("지역 정보를 찾지 못했습니다")
    return regions


async def area_ranking(c: Client, location: str, *, category="전체", area_level="dong",
                       min_rating=None, min_review_count=None, limit=20) -> dict:
    value = await _category_value(c, category)
    regions = await _regions_near(c, location)
    depth = LEVELS.get(area_level, 3)
    region = next((r for r in reversed(regions) if r.get("depth", 0) <= depth), regions[-1])
    j = await c.place("/api/rank/places/search", params={"region": region["id"], "type": "path",
                                                          "category-or-menu": value, "limit": max(1, min(int(limit), 20))}) or {}
    items = []
    for i in j.get("items") or []:
        a = i.get("analyzed_info") or {}
        items.append({"rank": i.get("rank"), "id": str(i.get("confirm_id")), "name": i.get("name"),
                      "category": i.get("category_name"), "x": i.get("lon"), "y": i.get("lat"),
                      "rating": i.get("review_rating"), "review_count": i.get("review_count"),
                      "rank_change": a.get("rank_change"), "hot": a.get("hot_rank"),
                      "click_increase_pct": a.get("click_count_increase_rate"),
                      "route_increase_pct": a.get("dest_count_increase_rate"),
                      "thumbnail": i.get("thumbnail"),
                      "booking": [b.get("connect_type") for b in i.get("bizconnect_info_list") or []] or None})
    if min_rating is not None:
        items = [i for i in items if (i["rating"] or 0) >= float(min_rating)]
    if min_review_count is not None:
        items = [i for i in items if (i["review_count"] or 0) >= int(min_review_count)]
    return {"region": {"id": region["id"], "name": region.get("name")},
            "regions_available": [{"level": {1: "si", 2: "gu", 3: "dong"}.get(r.get("depth")), "name": r.get("name")}
                                  for r in regions],
            "category": value, "analyzed_at": j.get("analyzed_at"), "places": items}
