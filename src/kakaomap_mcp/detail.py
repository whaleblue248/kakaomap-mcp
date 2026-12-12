"""장소 상세(비공식 panel3) → 묶음별 정보. 허용 목록에 있는 필드만 꺼낸다(작성자 정보·후기 원문은 여기서 안 냄)."""
from __future__ import annotations

from .client import Client

SECTIONS = ("rating", "strengths", "hours", "menu", "facilities", "basic", "find_way", "photo_counts",
            "visitors", "rank_awards", "ai_summary", "restrict", "medical", "all_hours", "benefits",
            "connects", "events", "entrances", "links", "themes")


async def panel3(c: Client, place_id: str) -> dict:
    return await c.place(f"/places/panel3/{place_id}") or {}


def _g(d, *path, default=None):
    for k in path:
        if not isinstance(d, dict):
            return default
        d = d.get(k)
    return default if d is None else d


def rating(p: dict) -> dict:
    s = _g(p, "kakaomap_review", "score_set", default={})
    return {"rating": s.get("average_score"), "review_count": s.get("review_count"),
            "total_score": s.get("total_score"), "photo_review_count": s.get("photo_count"),
            "blog_review_count": _g(p, "blog_review", "review_count")}


def quick(p: dict) -> dict:
    """검색 결과에 붙이는 짧은 것: 별점·후기 수·블로그 후기 수·지금 영업 여부."""
    r = rating(p)
    h = _g(p, "open_hours", "headline", default={})
    return {"rating": r["rating"], "review_count": r["review_count"], "blog_review_count": r["blog_review_count"],
            "open_now": {"OPEN": True, "CLOSED": False}.get(h.get("code")), "open_text": h.get("display_text")}


def _strength_names(p: dict) -> dict:
    return {d.get("id"): d.get("name") for d in _g(p, "kakaomap_review", "strength_description", default=[])}


def strengths(p: dict) -> list[dict]:
    names = _strength_names(p)
    counts = _g(p, "kakaomap_review", "score_set", "strength_counts", default=[])
    return [{"name": names.get(s.get("id"), s.get("id")), "count": s.get("count")} for s in counts]


def _days(days: list) -> list[dict]:
    out = []
    for d in days or []:
        on = d.get("on_days") or {}
        out.append({"day": d.get("day_of_the_week_desc") or d.get("day_of_the_week"),
                    "time": on.get("start_end_time_desc"),
                    "break": on.get("break_times_desc") or None,
                    "last_order": on.get("last_order_times_desc") or None,
                    "off": (d.get("off_days") or {}).get("off_days_desc") if d.get("off_days") else None})
    return [{k: v for k, v in x.items() if v} for x in out]


def hours(p: dict) -> dict:
    o = p.get("open_hours") or {}
    h, wk = o.get("headline") or {}, o.get("week_from_today") or {}
    add = o.get("headline_addition") or {}
    return {"now": h.get("display_text"), "now_info": h.get("display_text_info"),
            "open_now": {"OPEN": True, "CLOSED": False}.get(h.get("code")),
            "week": [x for per in wk.get("week_periods") or [] for x in _days(per.get("days"))],
            "note": wk.get("business_hours_desc") or add.get("business_hours_desc"),
            "days_off": wk.get("days_off_desc") or add.get("days_off_desc"),
            "extra": add.get("day_time_desc")}


def all_hours(p: dict) -> dict | None:
    a = _g(p, "open_hours", "all")
    if not a:
        return None
    return {"periods": [{"title": per.get("period_title"), "note": per.get("day_time_desc"),
                         "days": _days(per.get("days"))} for per in a.get("periods") or []],
            "days_off": a.get("days_off_desc"), "regular_off": a.get("all_days_off_info")}


def menu(p: dict) -> dict | None:
    m = _g(p, "menu", "menus")
    if not m:
        return None
    return {"type": m.get("menu_type"), "updated_at": m.get("items_updated_at"),
            "items": [{"name": i.get("name"), "price": i.get("price"), "recommended": i.get("is_recommend"),
                       "reasons": i.get("recommend_reasons") or None} for i in m.get("items") or []],
            "menu_photo_count": len(m.get("photos") or [])}


def facilities(p: dict) -> dict:
    a = p.get("place_add_info") or {}
    return {"flags": a.get("facilities"),
            "icons": [i.get("text") for i in a.get("store_facility_icons") or []],
            "tags": a.get("tags") or None,
            "parking": {"summary": _g(a, "simple_parking_infos", "summary"),
                        "texts": _g(a, "simple_parking_infos", "texts")},
            "details": [{"title": f.get("title"), "summary": f.get("summary"),
                         "items": [{"name": _g(i, "icon", "text"), "tag": _g(i, "tags", "text"),
                                    "values": [c.get("label") for c in i.get("contents") or []]}
                                   for i in f.get("items") or []]}
                        for f in a.get("full_detail_infos") or []],
            "chips": [s.get("text") for s in a.get("simple_detail_infos") or []] or None}


def basic(p: dict, place_id: str = "") -> dict:
    s = p.get("summary") or {}
    cat, addr, pt = s.get("category") or {}, s.get("address") or {}, s.get("point") or {}
    return {"id": s.get("confirm_id") or place_id, "name": s.get("name"),
            "status": s.get("status"),
            "category": [cat.get(k) for k in ("name1", "name2", "name3", "name4") if cat.get(k)],
            "address": addr.get("disp"), "road": addr.get("road"), "jibun": addr.get("jibun"),
            "zip": addr.get("base_zone_no"), "x": pt.get("lon"), "y": pt.get("lat"),
            "phones": [t.get("tel") for t in s.get("phone_numbers") or []],
            "payments": [x.get("image_keyword") for x in s.get("payments") or []] or None,
            "main_photo": s.get("main_photo_url"),
            "place_url": f"https://place.map.kakao.com/{s.get('confirm_id') or place_id}"}


def find_way(p: dict) -> dict | None:
    sub = _g(p, "find_way", "subway")
    if not sub:
        return None
    return {"station": sub.get("station_simple_name"), "exit": sub.get("exit_num"),
            "distance_m": sub.get("to_exit_distance"), "walk_min": sub.get("to_exit_minute"),
            "lines": [x.get("subway_line_icon_name") for x in sub.get("subway_list") or []]}


def visitors(p: dict) -> dict | None:
    v = p.get("visitor") or {}
    days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    by_day = {d: v.get(f"{d}_uv") for d in days if v.get(f"{d}_uv") and any(x >= 0 for x in v[f"{d}_uv"])}
    if not by_day and not v.get("max_uv"):
        return None
    return {"by_day_hourly": by_day or None, "max": v.get("max_uv"), "updated_at": v.get("updated_at")}


def rank_awards(p: dict) -> dict | None:
    tr = p.get("trend_rank") or {}
    out = {"menu_rank": {"name": _g(tr, "menu_rank", "name"), "rank": _g(tr, "menu_rank", "rank")}
           if tr.get("menu_rank") else None,
           "rank_text": tr.get("display_text"),
           "awards": [a.get("title") for a in p.get("award_trend_rank") or []] or None,
           "certifications": [{"title": c.get("title"), "source": c.get("source_name"), "link": c.get("source_link")}
                              for c in p.get("certification_infos") or []] or None,
           "badges": [b.get("text") for b in p.get("place_badge") or []] or None}
    return out if any(out.values()) else None


def ai_summary(p: dict) -> dict | None:
    a = p.get("ai_mate")
    if not a:
        return None
    return {"notice": "카카오 AI 가 만든 요약입니다",
            "title": _g(a, "summary", "title"), "points": _g(a, "summary", "contents"),
            "text": _g(a, "bottom_sheet", "summary"),
            "blog_keywords": [{"title": b.get("title"), "keywords": b.get("keywords")} for b in a.get("blog_summaries") or []],
            "price_level": _g(a, "price_level", "symbol")}


def restrict(p: dict) -> dict:
    r = p.get("restrict") or {}
    return {k: bool(_g(r, k, "is_restrict")) for k in ("review_read", "photo", "blog", "ranking") if k in r}


def medical(p: dict) -> dict | None:
    m = p.get("medical")
    if not m:
        return None
    h, e = m.get("hira") or {}, m.get("emergency_center") or {}
    return {"hira": {"type": h.get("medical_center_type"), "established_at": h.get("established_at"),
                     "doctors": h.get("doctor_count"),
                     "subjects": [{"name": s.get("subject_name"), "doctors": s.get("doctor_count")}
                                  for s in h.get("subjects") or []],
                     "devices": [{"name": d.get("device_name"), "count": d.get("count")} for d in h.get("devices") or []],
                     "good_evaluations": h.get("good_evaluations"),
                     "hours": [{"title": o.get("title"), "value": o.get("value")} for o in h.get("open_infos") or []],
                     "source": h.get("source_url")} if h else None,
            "emergency": {"available": e.get("emergency_available_yn") == "Y", "type": e.get("emergency_type"),
                          "center_type": e.get("medical_center_type"), "subjects": e.get("subject_names"),
                          "hours": [{"title": o.get("title"), "value": o.get("value")} for o in e.get("open_infos") or []],
                          "source": e.get("source_url")} if e else None}


def benefits(p: dict) -> list[dict] | None:
    b = p.get("benefits") or {}
    cs = b.get("all_coupons") or _g(b, "representative", "coupons", default=[])
    out = [{"text": _g(x, "benefit_info", "benefit_text"), "detail": x.get("contents"), "how": x.get("guide_text"),
            "kind": x.get("service_group_name"), "start": _g(x, "benefit_condition", "service_start_dttm"),
            "end": _g(x, "benefit_condition", "service_end_dttm"), "link": _g(x, "out_link1", "url")} for x in cs]
    return out or None


def connects(p: dict) -> list[str] | None:
    return [c.get("connect_type") for c in p.get("biz_connects") or []] or None


def events(p: dict) -> list[dict] | None:
    return [{"title": e.get("title"), "text": e.get("text"), "source": e.get("source_name"),
             "link": e.get("source_link")} for e in p.get("events") or []] or None


def entrances(p: dict) -> list[dict] | None:
    return [{"name": g.get("name"), "type": g.get("type"), "x": _g(g, "point", "lon"), "y": _g(g, "point", "lat")}
            for g in p.get("navi_guides") or []] or None


def links(p: dict) -> dict:
    s = p.get("summary") or {}
    rv = s.get("road_view") or {}
    return {"homepages": s.get("homepages") or None,
            "related": [x.get("url") for x in _g(s, "related_links", "primary_links", default=[])] or None,
            "regions": [{"depth": r.get("depth"), "id": r.get("id"), "name": r.get("name")} for r in s.get("regions") or []],
            "road_view": {"x": _g(rv, "point", "lon"), "y": _g(rv, "point", "lat")} if rv else None}


def themes(p: dict) -> list[dict] | None:
    return [{"title": (t.get("title") or "").replace("\n", " "), "description": t.get("description"),
             "views": t.get("view_count"),
             "places": [{"id": x.get("confirm_id"), "name": x.get("name"), "rating": x.get("review_score"),
                         "review_count": x.get("review_count")} for x in t.get("places") or []]}
            for t in p.get("themes") or []] or None


def build(p: dict, place_id: str, sections: list[str] | None = None) -> dict:
    want = [s for s in (sections or SECTIONS) if s in SECTIONS]
    fns = {"rating": lambda: {**rating(p), "strengths": strengths(p)}, "strengths": lambda: strengths(p),
           "hours": lambda: hours(p), "menu": lambda: menu(p), "facilities": lambda: facilities(p),
           "basic": lambda: basic(p, place_id), "find_way": lambda: find_way(p),
           "photo_counts": lambda: _g(p, "photos", "counts"), "visitors": lambda: visitors(p),
           "rank_awards": lambda: rank_awards(p), "ai_summary": lambda: ai_summary(p),
           "restrict": lambda: restrict(p), "medical": lambda: medical(p), "all_hours": lambda: all_hours(p),
           "benefits": lambda: benefits(p), "connects": lambda: connects(p), "events": lambda: events(p),
           "entrances": lambda: entrances(p), "links": lambda: links(p), "themes": lambda: themes(p)}
    out = {"id": place_id}
    for s in want:
        if s == "strengths" and "rating" in want:
            continue
        v = fns[s]()
        if v not in (None, [], {}):
            out[s] = v
    return out
