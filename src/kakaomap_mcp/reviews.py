"""후기 원문(비공식). 허용 필드만 꺼낸다: 작성자 정보(닉네임·프로필·작성자 ID·레벨·팔로워·작성자 별점 평균)는 버린다.

후기 글의 저작권은 작성자에게 있다. 저장·재배포하지 않고 그 호출 안에서만 돌려준다.
"""
from __future__ import annotations

from collections import Counter

from .client import Client

ORDERS = {"recommended": "RECOMMENDED", "latest": "LATEST"}


def _kakao_review(r: dict, names: dict) -> dict:
    meta = r.get("meta") or {}
    return {"review_id": r.get("review_id"), "rating": r.get("star_rating"), "text": r.get("contents"),
            "registered_at": r.get("registered_at"), "updated_at": r.get("updated_at"),
            "likes": meta.get("like_count"), "owner_pick": bool(meta.get("is_place_owner_pick")),
            "strengths": [names.get(i, i) for i in r.get("strength_ids") or []] or None,
            "photo_count": r.get("photo_count"),
            "photos": [p.get("url") for p in r.get("photos") or [] if p.get("url")] or None}


def _blog_review(r: dict) -> dict:
    return {"title": r.get("title"), "summary": r.get("contents"), "registered_at": r.get("registered_at"),
            "link": r.get("origin_url"), "photo_count": r.get("photo_count"),
            "photos": [p.get("url") for p in r.get("photos") or [] if p.get("url")] or None}


async def kakaomap(c: Client, place_id: str, *, order="recommended", only_photo=False, cursor=None,
                   pages=1) -> dict:
    order_v = ORDERS.get(order)
    if not order_v:
        raise ValueError("order 는 recommended 또는 latest")
    pages = max(1, min(int(pages), 5))
    out: dict = {"id": place_id, "source": "kakaomap", "order": order}
    if cursor is None:       # 첫 쪽에서만 후기 칸 머리(읽기 제한)를 본다
        meta = await c.place(f"/places/reviews/kakaomap/meta/{place_id}") or {}
        rs = meta.get("restrict") or {}
        if rs.get("is_restrict"):
            out["restricted"] = rs.get("message") or True
    reviews, last, has_next, head = [], cursor, False, None
    for _ in range(pages):
        params = {"order": order_v, "only_photo_review": "true" if only_photo else "false"}
        if last:
            params["previous_last_review_id"] = last
        j = await c.place(f"/places/tab/reviews/kakaomap/{place_id}", params=params) or {}
        head = head or j
        names = {d.get("id"): d.get("name") for d in j.get("strength_description") or []}
        batch = [_kakao_review(r, names) for r in j.get("reviews") or []]
        reviews += batch
        has_next = bool(j.get("has_next")) and bool(batch)
        if not has_next:
            break
        last = batch[-1]["review_id"]
    s = (head or {}).get("score_set") or {}
    names = {d.get("id"): d.get("name") for d in (head or {}).get("strength_description") or []}
    dist = Counter(r["rating"] for r in reviews if isinstance(r["rating"], int))
    out["summary"] = {
        "rating": s.get("average_score"), "review_count": s.get("review_count"), "total_score": s.get("total_score"),
        "photo_review_count": s.get("photo_count"),
        "strengths": [{"name": names.get(x.get("id"), x.get("id")), "count": x.get("count")}
                      for x in s.get("strength_counts") or []],
        "rating_distribution_of_read": {"based_on": len(reviews), **{str(k): dist.get(k, 0) for k in range(5, 0, -1)}},
        "note": "카카오는 별점 분포를 주지 않습니다. 분포는 이번에 읽은 후기로만 센 값입니다(pages 로 더 읽을 수 있음).",
    }
    out["reviews"] = reviews
    out["next_cursor"] = str(reviews[-1]["review_id"]) if has_next and reviews else None
    return out


async def blog(c: Client, place_id: str, *, cursor=None) -> dict:
    page = max(1, int(cursor or 1))
    j = await c.place(f"/places/tab/reviews/blog/{place_id}", params={"page": page}) or {}
    reviews = [_blog_review(r) for r in j.get("reviews") or []]
    total = j.get("review_count")
    size = j.get("requested_page_size") or len(reviews) or 1
    more = bool(reviews) and (total is None or page * size < total)
    return {"id": place_id, "source": "blog", "blog_review_count": total, "page": page, "reviews": reviews,
            "next_cursor": str(page + 1) if more else None}
