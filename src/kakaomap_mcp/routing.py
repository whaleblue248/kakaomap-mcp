"""길찾기: 공식 카카오맵(대중교통·도보·자전거)과 카카오모빌리티(자동차·다중 경유지·미래 운행)."""
from __future__ import annotations

import datetime as dt
from urllib.parse import quote

from .client import DAPI, NAVI, Client, KakaoError
from .quota import KST

MODES = ("car", "transit", "walk", "bicycle")
WALK_MODES = {"broad": "BROAD_FIRST", "shortest": "SHORTEST", "accessible": "ACCESSIBLE"}
BIKE_MODES = {"bike_only": "BIKE_ONLY", "shortest": "SHORTEST", "accessible": "ACCESSIBLE"}
PRIORITY = {"recommend": "RECOMMEND", "time": "TIME", "distance": "DISTANCE"}
AVOID = ("ferries", "toll", "motorway", "schoolzone", "uturn")


def link(mode: str, a: dict, b: dict) -> str:
    kind = {"car": "car", "transit": "traffic", "walk": "walk", "bicycle": "bicycle"}[mode]
    def seg(p):
        return f"{quote(str(p.get('name') or '지점'))},{p['y']},{p['x']}"
    return f"https://map.kakao.com/link/by/{kind}/{seg(a)}/{seg(b)}"


def api_for(mode: str, n_waypoints: int = 0, depart_at: str | None = None) -> str:
    """어느 API 를 한 번 부르는지 (무료량 미리 셈에 씀)."""
    if mode == "car":
        if depart_at:
            return "future"
        return "waypoints" if n_waypoints > 5 else "car"
    return mode


def _min(sec) -> float | None:
    return round(sec / 60, 1) if isinstance(sec, (int, float)) else None


async def transit(c: Client, a: dict, b: dict, *, detail=False) -> dict:
    j = await c.official("transit", f"{DAPI}/v2/routing/publictraffic",
                         params={"start_x": a["x"], "start_y": a["y"], "end_x": b["x"], "end_y": b["y"],
                                 "s_name": a.get("name") or "출발", "e_name": b.get("name") or "도착"})
    if j.get("status") not in (None, "OK"):
        raise KakaoError(f"대중교통 길을 못 찾음: {j.get('status')}")
    routes = []
    for r in (j.get("routes") or [])[:5]:
        pr = r.get("properties") or {}
        fare = pr.get("fare") or {}
        steps = []
        for s in r.get("steps") or []:
            sp = s.get("properties") or {}
            st = {"type": sp.get("type"), "minutes": _min(sp.get("time")), "distance_m": sp.get("distance")}
            if sp.get("type") in ("BUS", "SUBWAY"):
                stops = [x.get("name") for x in sp.get("stops") or []]
                st.update(lines=[f"{v.get('type') or ''} {v.get('name') or ''}".strip() for v in sp.get("vehicles") or []],
                          board=stops[0] if stops else None, alight=stops[-1] if stops else None,
                          stops=max(0, len(stops) - 1))
            if detail:
                st["path"] = (s.get("path") or {}).get("points")
            steps.append(st)
        routes.append({"type": pr.get("type"), "minutes": _min(pr.get("totalTime")), "distance_m": pr.get("totalDistance"),
                       "transfers": pr.get("transfers"),
                       "fare": {"value": fare.get("value"), "min": fare.get("min"), "max": fare.get("max")},
                       "steps": steps})
    props = j.get("properties") or {}
    return {"mode": "transit", "from": a.get("name"), "to": b.get("name"), "routes": routes,
            "link": props.get("landingURL") or link("transit", a, b)}


async def walk_or_bike(c: Client, mode: str, a: dict, b: dict, *, via=(), route_mode=None, detail=False) -> dict:
    table = WALK_MODES if mode == "walk" else BIKE_MODES
    p = {"start_x": a["x"], "start_y": a["y"], "end_x": b["x"], "end_y": b["y"]}
    if via:
        if len(via) > 5:
            raise ValueError("도보·자전거 경유지는 5곳까지")
        # shortcut: 경유지 여러 곳을 쉼표로 이어 보낸다(문서에 꼴이 분명치 않음), 실제 키로 확인한 뒤 고친다
        p["via_x"] = ",".join(str(v["x"]) for v in via)
        p["via_y"] = ",".join(str(v["y"]) for v in via)
    if route_mode:
        if route_mode not in table:
            raise ValueError("route_mode 는 " + ", ".join(table))
        p["route_mode"] = table[route_mode]
    j = await c.official(mode, f"{DAPI}/v2/routing/{mode}", params=p)
    if j.get("status") not in (None, "OK"):
        raise KakaoError(f"길을 못 찾음: {j.get('status')}")
    r = j.get("route") or {}
    pr = r.get("properties") or {}
    steps = [{"guidance": (s.get("properties") or {}).get("guidance"),
              "distance_m": (s.get("properties") or {}).get("distance"),
              **({"path": (s.get("path") or {}).get("points")} if detail else {})}
             for leg in r.get("legs") or [] for s in leg.get("steps") or []]
    return {"mode": mode, "from": a.get("name"), "to": b.get("name"), "minutes": _min(pr.get("totalTime")),
            "distance_m": pr.get("totalDistance"), "steps": [s for s in steps if s.get("guidance")][:40],
            "link": pr.get("landingUrl") or link(mode, a, b)}


def _depart(depart_at: str) -> str:
    """'2026-12-13 08:00' 또는 '202612130800' → YYYYMMDDHHMM (한국 시각, 지금 이후)."""
    s = "".join(ch for ch in depart_at if ch.isdigit())
    if len(s) != 12:
        raise ValueError("depart_at 은 'YYYY-MM-DD HH:MM'(한국 시각)")
    t = dt.datetime.strptime(s, "%Y%m%d%H%M").replace(tzinfo=KST)
    if t <= dt.datetime.now(KST):
        raise ValueError("depart_at 은 지금 이후여야 합니다")
    return s


async def car(c: Client, a: dict, b: dict, *, via=(), priority="recommend", avoid=(), alternatives=False,
              car_type=None, car_fuel=None, car_hipass=None, depart_at=None, detail=False) -> dict:
    if len(via) > 30:
        raise ValueError("경유지는 30곳까지")
    if priority not in PRIORITY:
        raise ValueError("priority 는 " + ", ".join(PRIORITY))
    bad = [x for x in avoid if x not in AVOID]
    if bad:
        raise ValueError("avoid 는 " + ", ".join(AVOID))
    api = api_for("car", len(via), depart_at)
    opt = {"priority": PRIORITY[priority]}
    if avoid:
        opt["avoid"] = "|".join(avoid)
    if alternatives:
        opt["alternatives"] = "true"
    for k, v in (("car_type", car_type), ("car_fuel", car_fuel), ("car_hipass", car_hipass)):
        if v is not None:
            opt[k] = str(v).lower() if isinstance(v, bool) else v
    if api == "waypoints":
        body = {"origin": {"x": str(a["x"]), "y": str(a["y"])}, "destination": {"x": str(b["x"]), "y": str(b["y"])},
                "waypoints": [{"name": f"wp{i}", "x": str(v["x"]), "y": str(v["y"])} for i, v in enumerate(via)],
                "priority": opt["priority"]}
        if avoid:
            body["avoid"] = list(avoid)
        j = await c.official(api, f"{NAVI}/v1/waypoints/directions", body=body)
    else:
        p = {"origin": f"{a['x']},{a['y']}", "destination": f"{b['x']},{b['y']}", "summary": "false", **opt}
        if via:
            p["waypoints"] = "|".join(f"{v['x']},{v['y']}" for v in via)
        url = f"{NAVI}/v1/directions"
        if api == "future":
            p["departure_time"] = _depart(depart_at)
            url = f"{NAVI}/v1/future/directions"
        j = await c.official(api, url, params=p)
    routes = []
    for r in j.get("routes") or []:
        if r.get("result_code") not in (0, None):
            routes.append({"error": r.get("result_msg")})
            continue
        s = r.get("summary") or {}
        fare = s.get("fare") or {}
        roads = [rd.get("name") for sec in r.get("sections") or [] for rd in sec.get("roads") or [] if rd.get("name")]
        seen = []
        for name in roads:
            if name not in seen:
                seen.append(name)
        item = {"minutes": _min(s.get("duration")), "distance_m": s.get("distance"),
                "taxi_fare": fare.get("taxi"), "toll": fare.get("toll"), "roads": seen[:15] or None}
        if detail:
            item["guides"] = [{"guidance": g.get("guidance"), "road_index": g.get("road_index")}
                              for sec in r.get("sections") or [] for g in sec.get("guides") or []][:60]
            item["vertexes"] = [rd.get("vertexes") for sec in r.get("sections") or [] for rd in sec.get("roads") or []]
        routes.append(item)
    if routes and all("error" in r for r in routes):
        raise KakaoError("자동차 길을 못 찾음: " + "; ".join(str(r["error"]) for r in routes))
    return {"mode": "car", "api": api, "from": a.get("name"), "to": b.get("name"), "depart_at": depart_at,
            "routes": routes, "link": link("car", a, b)}
