"""다음 검색(공식): 블로그·카페·웹·동영상·이미지. 블로그 이름·동영상 업로더 이름은 뺀다."""
from __future__ import annotations

import re

from . import detail, local_api
from .client import DAPI, Client, KakaoError

SOURCES = {"blog": "blog", "cafe": "cafe", "web": "web", "vclip": "vclip", "image": "image"}
_TAG = re.compile(r"<[^>]+>")


def _clean(s):
    return _TAG.sub("", s).replace("&quot;", '"').replace("&amp;", "&").replace("&#39;", "'") if isinstance(s, str) else s


def _doc(source: str, d: dict) -> dict:
    if source == "image":
        return {"image": d.get("image_url"), "thumbnail": d.get("thumbnail_url"), "width": d.get("width"),
                "height": d.get("height"), "site": d.get("display_sitename"), "page": d.get("doc_url"),
                "collection": d.get("collection"), "datetime": d.get("datetime")}
    out = {"title": _clean(d.get("title")), "url": d.get("url"), "datetime": d.get("datetime")}
    if source != "vclip":
        out["summary"] = _clean(d.get("contents"))
    if source in ("blog", "cafe", "vclip"):
        out["thumbnail"] = d.get("thumbnail") or None
    if source == "cafe":
        out["cafe"] = d.get("cafename")
    if source == "vclip":
        out["play_time_s"] = d.get("play_time")
    return out


async def place_query(c: Client, place_id: str) -> str:
    """장소 이름 + 동 이름으로 검색어를 만든다(상세가 꺼져 있으면 오류)."""
    p = await detail.panel3(c, place_id)
    s = p.get("summary") or {}
    regions = [r.get("name") for r in s.get("regions") or [] if r.get("depth") == 3]
    return " ".join(x for x in (s.get("name"), regions[0] if regions else None) if x)


async def search(c: Client, query: str | None, *, source="blog", place_id=None, sort="accuracy", page=1,
                 size=10) -> dict:
    if source not in SOURCES:
        raise ValueError("source 는 " + ", ".join(SOURCES))
    if sort not in ("accuracy", "recency"):
        raise ValueError("sort 는 accuracy 또는 recency")
    if place_id:
        pid = local_api.place_id_of(place_id) or await local_api.resolve_place_id(c, place_id)
        try:
            q = await place_query(c, pid)
        except KakaoError:
            q = None
        query = " ".join(x for x in (q, query) if x) or query
    if not query:
        raise ValueError("query 나 place_id 가 필요합니다")
    max_size = 80 if source == "image" else (30 if source == "vclip" else 50)
    j = await c.official(f"daum_{source}", f"{DAPI}/v2/search/{source}",
                         params={"query": query, "sort": sort, "page": max(1, min(int(page), 50)),
                                 "size": max(1, min(int(size), max_size))})
    meta = j.get("meta") or {}
    return {"query": query, "source": source, "total": meta.get("total_count"), "is_end": meta.get("is_end"),
            "page": page, "results": [_doc(source, d) for d in j.get("documents") or []]}
