"""도구 열두 개를 MCP 로 한 번씩 부른다(가짜 응답)."""
import json

import pytest

from kakaomap_mcp import server


@pytest.fixture
def srv(client, monkeypatch):
    monkeypatch.setattr(server, "_client", client)
    return server.server


def _text(res):
    return " ".join(getattr(c, "text", "") for c in res.content)


CALLS = [
    ("status", {}),
    ("place_search", {"query": "냉면", "near": "서울 중구 주교동 118-1", "min_rating": 4.0, "sort_by": "rating"}),
    ("category_search", {"category": "FD6", "x": 127.0, "y": 37.5}),
    ("area_ranking", {"location": "8025375", "category": "한식", "min_rating": 4.0}),
    ("place_detail", {"place": "900000777"}),
    ("place_reviews", {"place": "8025375", "order": "latest"}),
    ("place_reviews", {"place": "8025375", "source": "blog"}),
    ("place_photos", {"place": "8025375"}),
    ("route", {"origin": "126.9,37.5", "destination": "127.0,37.6", "mode": "car"}),
    ("route", {"origin": "126.9,37.5", "destination": "127.0,37.6", "mode": "transit"}),
    ("route", {"origin": "126.9,37.5", "destination": "127.0,37.6", "mode": "bicycle"}),
    ("meeting_point", {"people": [{"location": "126.98,37.56", "mode": "car"}, {"location": "127.0,37.57", "mode": "walk"}],
                       "candidates": ["126.99,37.565"]}),
    ("geocode", {"query": "서울 중구 주교동 118-1"}),
    ("geocode", {"x": 126.99, "y": 37.56}),
    ("web_search", {"query": "냉면", "source": "blog"}),
    ("map_image", {"places": ["126.99,37.565", "127.02,37.55"]}),
]


@pytest.mark.parametrize("name,args", CALLS, ids=[f"{n}-{i}" for i, (n, _) in enumerate(CALLS)])
def test_every_tool(srv, run, name, args):
    res = run(srv.call_tool(name, args))
    assert not res.is_error, _text(res)
    if name == "map_image":
        assert res.content[0].type == "image"
    else:
        assert "FAKE_NICK" not in _text(res)


def test_tool_count(srv, run):
    assert len(run(srv.list_tools())) == 12


def test_status_shows_warning_and_quota(srv, run):
    st = json.loads(_text(run(srv.call_tool("status", {}))))
    assert st["place_detail_enabled"] is True and "책임" in st["warning"]
    assert st["rest_api_key"] == "있음" and "stopped_apis" in st["quota"]


def test_bearer_guard(run):
    import httpx
    app = server.build_app(bearer="secret-token")
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as h:
            r1 = await h.post("/mcp", json={})
            r2 = await h.post("/mcp", json={}, headers={"Authorization": "Bearer wrong"})
            return r1.status_code, r2.status_code
    assert run(go()) == (401, 401)


def test_server_reports_version():
    assert server.server.version == server.__version__


def test_short_bearer_warns(monkeypatch, capsys):
    import uvicorn
    monkeypatch.setenv("KAKAOMAP_HTTP_BEARER", "short")
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: None)
    server.main(["--http"])
    assert "32자보다 짧습니다" in capsys.readouterr().err
