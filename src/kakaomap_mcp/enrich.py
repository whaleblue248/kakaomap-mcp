"""검색 결과에 별점·후기 수·영업 여부 붙이기(장소마다 상세 한 번, 비공식), 그리고 거르기·정렬."""
from __future__ import annotations

import asyncio

from . import config, detail
from .client import Client, KakaoError
from .quota import QuotaExceeded

SORTS = ("accuracy", "distance", "rating", "review_count", "blog_review_count")


def needs_detail(min_rating, min_review_count, min_blog_review_count, sort_by) -> bool:
    return any(v is not None for v in (min_rating, min_review_count, min_blog_review_count)) or \
        sort_by in ("rating", "review_count", "blog_review_count")


async def enrich(c: Client, places: list[dict], *, min_rating=None, min_review_count=None,
                 min_blog_review_count=None, sort_by="accuracy", enrich=True) -> tuple[list[dict], str | None]:
    """돌려줌: (장소 목록, 알림 한 줄 또는 None)."""
    if sort_by not in SORTS:
        raise ValueError("sort_by 는 " + ", ".join(SORTS))
    must = needs_detail(min_rating, min_review_count, min_blog_review_count, sort_by)
    if sort_by == "distance":
        places = sorted(places, key=lambda p: p.get("distance_m") if p.get("distance_m") is not None else 1e12)
    if not (must or enrich) or not places:
        return places, None
    if not config.detail_enabled():
        if must:
            raise KakaoError("별점·후기 수로 거르거나 줄 세우려면 상세 데이터가 켜져 있어야 합니다 "
                             "(KAKAOMAP_ENABLE_PLACE_DETAIL=1).")
        return places, None
    left = c.limiter.remaining()
    if left < len(places):
        if must:
            raise QuotaExceeded(f"상세 데이터 오늘 남은 {left}번, 필요 {len(places)}번이라 부르지 않았습니다.")
        return places, f"상세 데이터 오늘 남은 {left}번이라 별점을 붙이지 않았습니다."

    async def one(p):
        try:
            p.update(detail.quick(await detail.panel3(c, p["id"])))
        except (KakaoError, QuotaExceeded) as e:
            p["rating_error"] = str(e)
        return p

    places = list(await asyncio.gather(*(one(dict(p)) for p in places)))
    if min_rating is not None:
        places = [p for p in places if (p.get("rating") or 0) >= float(min_rating)]
    if min_review_count is not None:
        places = [p for p in places if (p.get("review_count") or 0) >= int(min_review_count)]
    if min_blog_review_count is not None:
        places = [p for p in places if (p.get("blog_review_count") or 0) >= int(min_blog_review_count)]
    if sort_by in ("rating", "review_count", "blog_review_count"):
        places.sort(key=lambda p: (p.get(sort_by) or 0), reverse=True)
    return places, None
