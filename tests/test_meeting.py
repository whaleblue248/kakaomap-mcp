import pytest

from kakaomap_mcp import meeting
from kakaomap_mcp.quota import QuotaExceeded

P = [{"name": "가", "location": "126.98,37.56", "mode": "car"}, {"name": "나", "location": "127.00,37.57", "mode": "car"},
     {"name": "다", "location": "127.05,37.50", "mode": "transit"}]
C = ["126.99,37.565", "127.02,37.55"]


def _people():
    return [{"x": float(p["location"].split(",")[0]), "y": float(p["location"].split(",")[1]), "mode": p["mode"]} for p in P]


def test_plan_calls():
    cands = [{"x": 126.99, "y": 37.565}, {"x": 127.02, "y": 37.55}]
    needs, jobs = meeting.plan_calls(_people(), cands)
    assert needs == {"origins": 2, "transit": 2}                 # 차 두 사람은 후보마다 다중 출발지 1번
    one = [{"x": 126.98, "y": 37.56, "mode": "car"}]
    assert meeting.plan_calls(one, cands)[0] == {"destinations": 1}


def test_ranking(client, fake, run):
    r = run(meeting.meeting_point(client, P, candidates=C))
    assert r["calls"] == {"origins": 2, "transit": 2}
    assert len(r["ranking"]) == 2
    first = r["ranking"][0]
    assert first["max_minutes"] == 45.0 and len(first["people"]) == 3
    assert {x["person"] for x in first["people"]} == {"가", "나", "다"}


def test_refuses_before_calls(client, fake, run):
    with pytest.raises(QuotaExceeded, match="max_calls"):
        run(meeting.meeting_point(client, P, candidates=C, max_calls=3))
    assert not [c for c in fake.calls if c.url.host != "place.map.kakao.com"]
    client.quota.remaining("transit")
    client.quota._st["daily"]["transit"] = client.quota.limit("transit") - 1
    with pytest.raises(QuotaExceeded, match="transit 남은 1건, 필요 2건"):
        run(meeting.meeting_point(client, P, candidates=C))
    assert not [c for c in fake.calls if "/directions" in c.url.path or "routing" in c.url.path]


def test_candidate_query_with_rating(client, run):
    r = run(meeting.meeting_point(client, P[:1], candidate_query="냉면", min_rating=4.0))
    assert all(row["candidate"]["rating"] >= 4.0 for row in r["ranking"])
