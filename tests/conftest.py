"""녹화한 가짜 응답으로 카카오를 흉내 낸다. 진짜 카카오는 부르지 않는다(키 없이 돈다)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import httpx
import pytest

from kakaomap_mcp.client import Client
from kakaomap_mcp.quota import Quota
from kakaomap_mcp.ratelimit import DetailLimiter

FIX = Path(__file__).parent / "fixtures"
FAKE_KEY = "0123456789abcdef0123456789abcdef"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
PANEL3 = {"8025375": "food", "900000777": "hosp", "18619553": "tour", "35026031": "cafe"}


def fx(name: str):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class FakeKakao:
    def __init__(self):
        self.calls: list[httpx.Request] = []
        self.override: dict[str, tuple[int, object]] = {}   # 경로 앞부분 → (상태, 본문)

    def paths(self, host: str | None = None) -> list[str]:
        return [r.url.path for r in self.calls if host is None or r.url.host == host]

    def handler(self, req: httpx.Request) -> httpx.Response:
        self.calls.append(req)
        path, host, q = req.url.path, req.url.host, req.url.params
        for pre, (st, body) in self.override.items():
            if path.startswith(pre):
                return httpx.Response(st, json=body) if body is not None else httpx.Response(st)
        if host in ("dapi.kakao.com", "apis-navi.kakaomobility.com"):
            assert req.headers.get("authorization") == f"KakaoAK {FAKE_KEY}"
        if host == "place.map.kakao.com":
            assert "authorization" not in req.headers
        table = {
            "/v2/local/search/keyword.json": lambda: fx("official_keyword.json") if q.get("query") != "없는곳"
            else {"meta": {"total_count": 0}, "documents": []},
            "/v2/local/search/category.json": lambda: fx("official_category.json"),
            "/v2/local/search/address.json": lambda: fx("official_address.json") if "중구" in q.get("query", "")
            else fx("official_address_empty.json"),
            "/v2/local/geo/coord2address.json": lambda: fx("official_coord2address.json"),
            "/v2/local/geo/coord2regioncode.json": lambda: fx("official_coord2region.json"),
            "/v2/local/geo/transcoord.json": lambda: fx("official_transcoord.json"),
            "/v2/routing/publictraffic": lambda: fx("official_transit.json"),
            "/v2/routing/walk": lambda: fx("official_walk.json"),
            "/v2/routing/bicycle": lambda: fx("official_walk.json"),
            "/v1/directions": lambda: fx("mobility_directions.json"),
            "/v1/future/directions": lambda: fx("mobility_directions.json"),
            "/v1/waypoints/directions": lambda: fx("mobility_directions.json"),
            "/v1/origins/directions": lambda: fx("mobility_origins.json"),
            "/v1/destinations/directions": lambda: fx("mobility_destinations.json"),
            "/v2/search/blog": lambda: fx("daum_blog.json"), "/v2/search/cafe": lambda: fx("daum_cafe.json"),
            "/v2/search/vclip": lambda: fx("daum_vclip.json"),
            "/places/reviews/kakaomap/meta": lambda: fx("place_review_meta.json"),
            "/places/tab/reviews/kakaomap/": lambda: fx("place_reviews.json"),
            "/places/tab/reviews/blog/": lambda: fx("place_blog.json"),
            "/places/tab/photos/": lambda: fx("place_photos.json"),
            "/places/trend-rank/meta": lambda: fx("place_rank_meta.json"),
            "/api/rank/places/search": lambda: fx("place_rank.json"),
            "/api/places/": lambda: fx("place_eventcards.json"),
        }
        if path == "/v2/maps/staticmap":
            return httpx.Response(200, content=PNG, headers={"content-type": "image/png"})
        m = re.match(r"^/places/panel3/(\d+)$", path)
        if m:
            return httpx.Response(200, json=fx(f"place_panel3_{PANEL3.get(m.group(1), 'food')}.json"))
        for pre, fn in table.items():
            if path.startswith(pre):
                return httpx.Response(200, json=fn())
        return httpx.Response(404, json={"msg": "unknown fake path " + path})


@pytest.fixture
def env(monkeypatch, tmp_path):
    for k in ("KAKAOMAP_ENABLE_PLACE_DETAIL", "KAKAOMAP_DETAIL_DAILY_LIMIT", "KAKAOMAP_DETAIL_CONCURRENCY",
              "KAKAOMAP_DETAIL_INTERVAL", "KAKAOMAP_QUOTA_RATIO", "KAKAOMAP_HTTP_BEARER", "KAKAO_REST_API_KEY_FILE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("KAKAO_REST_API_KEY", FAKE_KEY)
    monkeypatch.setenv("KAKAOMAP_QUOTA_STATE_FILE", str(tmp_path / "quota.json"))
    return tmp_path


@pytest.fixture
def fake():
    return FakeKakao()


@pytest.fixture
def client(env, fake):
    q = Quota()
    return Client(q, DetailLimiter(q, interval=0), transport=httpx.MockTransport(fake.handler))


@pytest.fixture
def run():
    import asyncio
    return lambda coro: asyncio.run(coro)
