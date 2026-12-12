import pytest

from kakaomap_mcp import enrich, local_api
from kakaomap_mcp.client import KakaoError
from kakaomap_mcp.quota import QuotaExceeded


def _places(client, run):
    return run(local_api.keyword(client, "냉면"))["places"]


def test_filter_and_sort(client, fake, run):
    places = _places(client, run)
    out, note = run(enrich.enrich(client, places, min_rating=4.0, sort_by="review_count"))
    assert note is None and out
    assert all(p["rating"] >= 4.0 for p in out)
    counts = [p["review_count"] for p in out]
    assert counts == sorted(counts, reverse=True)
    assert len([p for p in fake.paths() if p.startswith("/places/panel3/")]) == len(places)   # 장소마다 한 번


def test_no_enrich_no_detail_calls(client, fake, run):
    places = _places(client, run)
    out, _ = run(enrich.enrich(client, places, enrich=False))
    assert "rating" not in out[0]
    assert not [p for p in fake.paths() if p.startswith("/places/")]


def test_detail_off(client, fake, run, monkeypatch):
    monkeypatch.setenv("KAKAOMAP_ENABLE_PLACE_DETAIL", "0")
    places = _places(client, run)
    out, _ = run(enrich.enrich(client, places))                   # 그냥 공식 결과만
    assert "rating" not in out[0]
    with pytest.raises(KakaoError, match="KAKAOMAP_ENABLE_PLACE_DETAIL=1"):
        run(enrich.enrich(client, places, min_rating=4))


def test_daily_limit_precheck(client, fake, run):
    places = _places(client, run)
    client.limiter.daily = 2
    with pytest.raises(QuotaExceeded, match="남은 2번, 필요 3번"):
        run(enrich.enrich(client, places, min_rating=4))
    assert not [p for p in fake.paths() if p.startswith("/places/")]
    out, note = run(enrich.enrich(client, places))                # 거르기가 없으면 별점 없이 돌려줌
    assert note and "rating" not in out[0]


def test_403_trips_for_day(client, fake, run):
    fake.override["/places/panel3/"] = (403, None)
    from kakaomap_mcp import detail
    with pytest.raises(KakaoError, match="403"):
        run(detail.panel3(client, "1"))
    n = len(fake.calls)
    with pytest.raises(QuotaExceeded, match="꺼짐"):
        run(detail.panel3(client, "1"))
    assert len(fake.calls) == n
    assert client.quota.summary()["place_detail_blocked"]
