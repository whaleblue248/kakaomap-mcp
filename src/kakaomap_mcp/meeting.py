"""약속 장소 비교: 사람마다 출발지·이동 수단, 후보 장소들 → 후보마다 사람별 시간·요금, 가장 오래 걸리는 사람 시간순."""
from __future__ import annotations

import asyncio
import math

from . import enrich as enrich_mod
from . import local_api, routing
from .client import NAVI, Client, KakaoError
from .quota import QuotaExceeded

MAX_PEOPLE, MAX_CANDIDATES = 30, 10


def _km(a: dict, b: dict) -> float:
    dx = (a["x"] - b["x"]) * 88.8          # 위도 37도 근처 경도 1도 ≈ 88.8km
    dy = (a["y"] - b["y"]) * 111.0
    return math.hypot(dx, dy)


def plan_calls(people: list[dict], cands: list[dict]) -> tuple[dict[str, int], list[tuple]]:
    """부를 API 와 수를 미리 센다. 돌려줌: (API별 수, 할 일 목록)."""
    jobs: list[tuple] = []
    car = [i for i, p in enumerate(people) if p["mode"] == "car"]
    if len(car) == 1 and len(cands) > 1 and all(_km(people[car[0]], c) <= 10 for c in cands):
        jobs.append(("destinations", car[0], None))
    else:
        for ci, c in enumerate(cands):
            near = [i for i in car if _km(people[i], c) <= 10]
            if len(near) >= 2:
                jobs.append(("origins", tuple(near), ci))
            for i in car:
                if i not in near or len(near) < 2:
                    jobs.append(("car", i, ci))
    for i, p in enumerate(people):
        if p["mode"] in ("transit", "walk"):
            jobs += [(p["mode"], i, ci) for ci in range(len(cands))]
    needs: dict[str, int] = {}
    for j in jobs:
        needs[j[0]] = needs.get(j[0], 0) + 1
    return needs, jobs


async def meeting_point(c: Client, people_in: list[dict], *, candidates=None, candidate_query=None,
                        min_rating=None, min_review_count=None, max_candidates=5, max_calls=40) -> dict:
    if not people_in or len(people_in) > MAX_PEOPLE:
        raise ValueError(f"people 은 1~{MAX_PEOPLE}명")
    if not candidates and not candidate_query:
        raise ValueError("candidates(장소 목록)나 candidate_query(예: '조용한 한식') 중 하나가 필요합니다")
    people = []
    for i, p in enumerate(people_in):
        mode = p.get("mode") or "transit"
        if mode not in ("car", "transit", "walk"):
            raise ValueError("mode 는 car·transit·walk")
        pt = await local_api.resolve_point(c, p["location"])
        people.append({**pt, "name": p.get("name") or f"사람{i + 1}", "mode": mode})
    if candidates:
        cands = [await local_api.resolve_point(c, s) for s in candidates[:MAX_CANDIDATES]]
    else:
        cx = sum(p["x"] for p in people) / len(people)
        cy = sum(p["y"] for p in people) / len(people)
        r = await local_api.keyword(c, candidate_query, x=cx, y=cy, radius=3000, size=15)
        found, note = await enrich_mod.enrich(c, r["places"], min_rating=min_rating, min_review_count=min_review_count,
                                              sort_by="rating" if min_rating is not None else "accuracy")
        cands = [{"x": p["x"], "y": p["y"], "name": p["name"], "id": p["id"],
                  **{k: p.get(k) for k in ("rating", "review_count")}} for p in found[:max(1, min(max_candidates, MAX_CANDIDATES))]]
        if not cands:
            raise ValueError(f"사람들 가운데 근처에서 '{candidate_query}' 후보를 찾지 못했습니다")
    needs, jobs = plan_calls(people, cands)
    if len(jobs) > max_calls:
        raise QuotaExceeded(f"이 비교에는 API {len(jobs)}번이 필요해 max_calls({max_calls})를 넘습니다. "
                            "사람이나 후보를 줄이거나 max_calls 를 올리세요.")
    c.quota.ensure(needs)

    table: dict[tuple[int, int], dict] = {}

    async def run(job):
        kind, who, ci = job
        try:
            if kind == "destinations":
                p = people[who]
                j = await c.official("destinations", f"{NAVI}/v1/destinations/directions", body={
                    "origin": {"x": str(p["x"]), "y": str(p["y"])}, "radius": 10000, "priority": "TIME",
                    "destinations": [{"key": str(k), "x": str(cd["x"]), "y": str(cd["y"])} for k, cd in enumerate(cands)]})
                for r in j.get("routes") or []:
                    s = r.get("summary") or {}
                    table[(who, int(r.get("key")))] = {"minutes": routing._min(s.get("duration")), "distance_m": s.get("distance")} \
                        if r.get("result_code") == 0 else {"error": r.get("result_msg")}
            elif kind == "origins":
                cd = cands[ci]
                j = await c.official("origins", f"{NAVI}/v1/origins/directions", body={
                    "origins": [{"key": str(i), "x": str(people[i]["x"]), "y": str(people[i]["y"])} for i in who],
                    "destination": {"x": str(cd["x"]), "y": str(cd["y"])}, "radius": 10000, "priority": "TIME"})
                for r in j.get("routes") or []:
                    s = r.get("summary") or {}
                    table[(int(r.get("key")), ci)] = {"minutes": routing._min(s.get("duration")), "distance_m": s.get("distance")} \
                        if r.get("result_code") == 0 else {"error": r.get("result_msg")}
            elif kind == "car":
                r = await routing.car(c, people[who], cands[ci])
                best = r["routes"][0]
                table[(who, ci)] = {"minutes": best.get("minutes"), "distance_m": best.get("distance_m"),
                                    "taxi_fare": best.get("taxi_fare"), "toll": best.get("toll")}
            elif kind == "transit":
                r = await routing.transit(c, people[who], cands[ci])
                best = min(r["routes"], key=lambda x: x["minutes"] or 1e9) if r["routes"] else {}
                table[(who, ci)] = {"minutes": best.get("minutes"), "fare": (best.get("fare") or {}).get("value"),
                                    "transfers": best.get("transfers")}
            else:
                r = await routing.walk_or_bike(c, "walk", people[who], cands[ci])
                table[(who, ci)] = {"minutes": r.get("minutes"), "distance_m": r.get("distance_m")}
        except (KakaoError, QuotaExceeded) as e:
            targets = [(w, ci) for w in (who if isinstance(who, tuple) else (who,))] if ci is not None else \
                [(who, k) for k in range(len(cands))]
            for t in targets:
                table[t] = {"error": str(e)}

    await asyncio.gather(*(run(j) for j in jobs))
    rows = []
    for ci, cd in enumerate(cands):
        per = [{"person": p["name"], "mode": p["mode"], **table.get((i, ci), {"error": "결과 없음"})}
               for i, p in enumerate(people)]
        mins = [x["minutes"] for x in per if isinstance(x.get("minutes"), (int, float))]
        fares = [x.get("fare") or x.get("taxi_fare") or 0 for x in per]
        rows.append({"candidate": {k: cd.get(k) for k in ("name", "id", "x", "y", "rating", "review_count") if cd.get(k) is not None},
                     "max_minutes": max(mins) if len(mins) == len(per) else None,
                     "avg_minutes": round(sum(mins) / len(mins), 1) if mins else None,
                     "fare_sum": sum(f for f in fares if isinstance(f, (int, float))) or None,
                     "people": per})
    rows.sort(key=lambda r: (r["max_minutes"] is None, r["max_minutes"] or 0, r["avg_minutes"] or 0))
    return {"calls": needs, "ranking": rows,
            "note": "차는 택시 요금(taxi_fare), 대중교통은 카드 요금(fare)을 더한 값이 fare_sum 입니다."}
