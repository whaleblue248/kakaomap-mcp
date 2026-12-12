import pytest

from kakaomap_mcp import routing

A, B = {"x": 126.9, "y": 37.5, "name": "집"}, {"x": 127.0, "y": 37.6, "name": "회사"}


def test_transit(client, run):
    r = run(routing.transit(client, A, B))
    best = r["routes"][0]
    assert best["minutes"] == 45.0 and best["fare"]["value"] == 1550 and best["transfers"] == 1
    sub = best["steps"][1]
    assert sub["lines"] == ["수도권 2호선"] and sub["board"] == "홍대입구" and sub["alight"] == "을지로4가"
    assert r["link"]


def test_car_api_switch(client, fake, run):
    r = run(routing.car(client, A, B))
    assert r["api"] == "car" and r["routes"][0]["taxi_fare"] == 15800 and r["routes"][0]["roads"] == ["세종대로", "한남대로"]
    assert fake.calls[-1].url.path == "/v1/directions"
    via = [{"x": 127.0 + i / 100, "y": 37.5} for i in range(6)]
    assert run(routing.car(client, A, B, via=via))["api"] == "waypoints"
    assert fake.calls[-1].url.path == "/v1/waypoints/directions" and fake.calls[-1].method == "POST"
    r = run(routing.car(client, A, B, depart_at="2099-01-01 08:00"))
    assert r["api"] == "future" and fake.calls[-1].url.params["departure_time"] == "209901010800"
    with pytest.raises(ValueError):
        run(routing.car(client, A, B, depart_at="2000-01-01 08:00"))
    with pytest.raises(ValueError):
        run(routing.car(client, A, B, avoid=["lake"]))


def test_walk_bike(client, fake, run):
    r = run(routing.walk_or_bike(client, "walk", A, B, route_mode="shortest"))
    assert r["minutes"] == 11.0 and r["steps"][0]["guidance"] == "직진"
    assert fake.calls[-1].url.params["route_mode"] == "SHORTEST"
    run(routing.walk_or_bike(client, "bicycle", A, B, route_mode="bike_only"))
    assert fake.calls[-1].url.path == "/v2/routing/bicycle"
    with pytest.raises(ValueError):
        run(routing.walk_or_bike(client, "walk", A, B, via=[A] * 6))
