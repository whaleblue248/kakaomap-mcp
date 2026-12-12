"""정적 지도 그림(공식): 장소 몇 곳(5곳까지)을 마커로 찍은 PNG."""
from __future__ import annotations

from .client import DAPI, Client


async def map_image(c: Client, points: list[dict], *, center: dict | None = None, level: int | None = None,
                    width=800, height=600, scale=1) -> bytes:
    if not points and not center:
        raise ValueError("places 나 center 가 필요합니다")
    if len(points) > 5:
        raise ValueError("마커는 5곳까지")
    width, height = max(1, min(int(width), 2048)), max(1, min(int(height), 1024))
    ctr = center or {"x": sum(p["x"] for p in points) / len(points), "y": sum(p["y"] for p in points) / len(points)}
    if level is None:   # 점들이 퍼진 만큼 대충 맞춘다
        span = max([abs(p["x"] - ctr["x"]) for p in points] + [abs(p["y"] - ctr["y"]) for p in points] + [0.0])
        level = next((lv for lv, lim in ((3, 0.003), (5, 0.012), (7, 0.05), (9, 0.2), (11, 0.8)) if span <= lim), 13)
    params = [("center", f"{ctr['x']},{ctr['y']}"), ("lv", str(max(1, min(int(level), 15)))),
              ("size", f"{width}x{height}"), ("scale", str(2 if int(scale) == 2 else 1)), ("format", "png")]
    for p in points:
        params.append(("markers", f"location:{p['x']},{p['y']}"))
    return await c.official("staticmap", f"{DAPI}/v2/maps/staticmap", params=params, raw=True)
