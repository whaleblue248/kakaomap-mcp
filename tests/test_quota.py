import datetime as dt

import pytest

from kakaomap_mcp import local_api
from kakaomap_mcp.quota import DAILY_FREE, KST, Quota, QuotaExceeded


def test_stops_at_95_percent_without_calling_kakao(client, fake, run):
    q = client.quota
    limit = q.limit("transit")
    assert limit == int(DAILY_FREE["transit"] * 0.95) == 950
    q.remaining("transit")
    q._st["daily"]["transit"] = limit            # 한도 직전까지 썼다고 친다
    a, b = {"x": 127.0, "y": 37.5, "name": "a"}, {"x": 127.1, "y": 37.6, "name": "b"}
    from kakaomap_mcp import routing
    with pytest.raises(QuotaExceeded, match="내일 0시"):
        run(routing.transit(client, a, b))
    assert fake.calls == []                       # 카카오를 부르지 않았다
    with pytest.raises(QuotaExceeded):            # 그날은 계속 멈춤
        q.take("transit")


def test_state_survives_restart(env):
    q = Quota()
    q.take("keyword", 3)
    q2 = Quota()                                  # 다시 띄움
    assert q2.summary()["today"]["keyword"]["used"] == 3
    text = q2.path.read_text()
    assert "keyword" in text and "documents" not in text    # 날짜·API·수만


def test_ratio_cannot_be_raised(env, monkeypatch):
    monkeypatch.setenv("KAKAOMAP_QUOTA_RATIO", "5")
    assert Quota().ratio == 0.95
    monkeypatch.setenv("KAKAOMAP_QUOTA_RATIO", "0.5")
    assert Quota().limit("walk") == 500
    assert Quota(ratio=2.0).ratio == 0.95


def test_resets_at_kst_midnight(env):
    now = [dt.datetime(2026, 12, 12, 23, 59, tzinfo=KST)]
    q = Quota(now=lambda: now[0])
    q.block("car", "test")
    with pytest.raises(QuotaExceeded):
        q.take("car")
    now[0] = dt.datetime(2026, 12, 13, 0, 0, tzinfo=KST)
    q.take("car")
    assert q.summary()["stopped_apis"] == {}


def test_kakao_quota_error_blocks_for_day(client, fake, run):
    fake.override["/v2/local/search/keyword.json"] = (400, {"code": -10, "msg": "API limit exceeded"})
    with pytest.raises(QuotaExceeded):
        run(local_api.keyword(client, "냉면"))
    assert "keyword" in client.quota.summary()["stopped_apis"]
    n = len(fake.calls)
    with pytest.raises(QuotaExceeded):
        run(local_api.keyword(client, "냉면"))
    assert len(fake.calls) == n


def test_ensure_refuses_before_any_call(env):
    q = Quota()
    q.remaining("origins")
    q._st["daily"]["origins"] = q.limit("origins") - 1
    with pytest.raises(QuotaExceeded, match="남은 1건, 필요 2건"):
        q.ensure({"origins": 2})
