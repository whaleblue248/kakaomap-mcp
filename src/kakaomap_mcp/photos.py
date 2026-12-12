"""장소 사진 목록(비공식). 사진 주소·종류·날짜만 준다. 올린 사람 정보는 버린다(사진 저작권은 올린 사람에게 있음)."""
from __future__ import annotations

from .client import Client


async def photos(c: Client, place_id: str, *, type: str | None = None, cursor=None) -> dict:
    page = max(1, int(cursor or 1))
    j = await c.place(f"/places/tab/photos/{place_id}", params={"page": page}) or {}
    items = [{"url": p.get("url"), "type": p.get("type"), "media": p.get("media_type"),
              "registered_at": p.get("registered_at"), "duration_s": p.get("duration") or None,
              "review_id": p.get("review_id")} for p in j.get("photos") or []]
    if type:
        items = [p for p in items if (p["type"] or "").upper() == type.upper()]
    return {"id": place_id, "counts": j.get("counts"), "page": page,
            "photos": [{k: v for k, v in p.items() if v is not None} for p in items],
            "next_cursor": str(page + 1) if j.get("has_next") else None}
