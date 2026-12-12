"""공식 API 무료량 세기. 무료량의 95%(낮추기만 됨)에 닿으면 그 API 를 그날 자정(한국 시각)까지 부르지 않는다.

상태 파일에는 날짜·API 이름·수만 적는다(카카오 응답은 넣지 않는다). 다시 띄워도 이어 센다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
from pathlib import Path
from typing import Callable

from . import config

KST = dt.timezone(dt.timedelta(hours=9))

# API 이름 → 하루 무료량 (카카오 디벨로퍼스·카카오모빌리티 가격표, 2026-12 기준)
DAILY_FREE: dict[str, int] = {
    "keyword": 100_000, "category": 100_000, "address": 100_000,
    "coord2address": 100_000, "coord2region": 100_000, "transcoord": 100_000,
    "transit": 1_000, "walk": 1_000, "bicycle": 1_000,
    "staticmap": 1_000,
    "car": 10_000, "waypoints": 5_000, "origins": 1_000, "destinations": 1_000, "future": 5_000,
    "daum_blog": 30_000, "daum_cafe": 30_000, "daum_web": 30_000, "daum_vclip": 30_000, "daum_image": 30_000,
}
MONTHLY_FREE = 3_000_000   # 카카오 디벨로퍼스 월 무료량(공식 API 합계로 셈, 보수적으로)


class QuotaExceeded(Exception):
    pass


class Quota:
    def __init__(self, path: Path | None = None, ratio: float | None = None,
                 now: Callable[[], dt.datetime] | None = None):
        self.path = path if path is not None else config.quota_state_file()
        self.ratio = config.quota_ratio() if ratio is None else min(ratio, config.QUOTA_RATIO_MAX)
        self._now = now or (lambda: dt.datetime.now(KST))
        self._lock = threading.Lock()
        self._st = self._load()

    # ── 상태 파일 ──
    def _load(self) -> dict:
        try:
            st = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(st, dict):
                return st
        except (OSError, ValueError):
            pass
        return {}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._st, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass   # 저장을 못 해도 메모리에서는 계속 센다

    def _roll(self) -> None:
        now = self._now()
        day, month = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m")
        if self._st.get("day") != day:
            self._st.update(day=day, daily={}, blocked={}, detail={"count": 0, "blocked": ""})
        if self._st.get("month") != month:
            self._st.update(month=month, monthly_total=0)
        self._st.setdefault("daily", {})
        self._st.setdefault("blocked", {})
        self._st.setdefault("detail", {"count": 0, "blocked": ""})
        self._st.setdefault("monthly_total", 0)

    # ── 공식 API ──
    def limit(self, api: str) -> int:
        return int(DAILY_FREE[api] * self.ratio)

    def remaining(self, api: str) -> int:
        with self._lock:
            self._roll()
            if api in self._st["blocked"]:
                return 0
            day_left = self.limit(api) - self._st["daily"].get(api, 0)
            month_left = int(MONTHLY_FREE * self.ratio) - self._st["monthly_total"]
            return max(0, min(day_left, month_left))

    def ensure(self, needs: dict[str, int]) -> None:
        """부르기 전에 필요한 수를 본다. 모자라면 아무것도 부르지 않고 QuotaExceeded."""
        short = [f"{api} 남은 {self.remaining(api)}건, 필요 {n}건" for api, n in needs.items()
                 if n > self.remaining(api)]
        if short:
            raise QuotaExceeded("오늘 무료 한도가 모자라 부르지 않았습니다: " + "; ".join(short)
                                + " (한국 시각 내일 0시에 풀림)")

    def take(self, api: str, n: int = 1) -> None:
        if api not in DAILY_FREE:
            raise KeyError(api)
        with self._lock:
            self._roll()
            if api in self._st["blocked"]:
                raise QuotaExceeded(f"{api}: 오늘 무료 한도에 닿아 멈춤({self._st['blocked'][api]}), "
                                    "한국 시각 내일 0시에 풀림")
            used = self._st["daily"].get(api, 0)
            if used + n > self.limit(api) or self._st["monthly_total"] + n > int(MONTHLY_FREE * self.ratio):
                self._st["blocked"][api] = "무료량의 {:.0%}".format(self.ratio)
                self._save()
                raise QuotaExceeded(f"{api}: 오늘 무료 한도에 닿음, 한국 시각 내일 0시에 풀림")
            self._st["daily"][api] = used + n
            self._st["monthly_total"] += n
            self._save()

    def block(self, api: str, reason: str) -> None:
        with self._lock:
            self._roll()
            self._st["blocked"][api] = reason
            self._save()

    # ── 비공식 주소(뒤쪽 데이터) 하루 수 ──
    def detail_take(self, limit: int) -> None:
        with self._lock:
            self._roll()
            d = self._st["detail"]
            if d.get("blocked"):
                raise QuotaExceeded(f"상세·후기 데이터가 오늘 꺼짐: {d['blocked']} (한국 시각 내일 0시에 다시 시도)")
            if d["count"] >= limit:
                raise QuotaExceeded(f"상세·후기 데이터 하루 상한 {limit}번에 닿음 (한국 시각 내일 0시에 풀림)")
            d["count"] += 1
            self._save()

    def detail_remaining(self, limit: int) -> int:
        with self._lock:
            self._roll()
            d = self._st["detail"]
            return 0 if d.get("blocked") else max(0, limit - d["count"])

    def detail_block(self, reason: str) -> None:
        with self._lock:
            self._roll()
            self._st["detail"]["blocked"] = reason
            self._save()

    def summary(self) -> dict:
        with self._lock:
            self._roll()
            used = self._st["daily"]
            return {
                "date_kst": self._st["day"],
                "stop_at": f"무료량의 {self.ratio:.0%}",
                "today": {api: {"used": used.get(api, 0), "free_left": max(0, self.limit(api) - used.get(api, 0))}
                          for api in DAILY_FREE if used.get(api)},
                "month_used": self._st["monthly_total"],
                "month_free_left": max(0, int(MONTHLY_FREE * self.ratio) - self._st["monthly_total"]),
                "stopped_apis": dict(self._st["blocked"]),
                "place_detail_calls_today": self._st["detail"]["count"],
                "place_detail_blocked": self._st["detail"].get("blocked") or None,
                "note": "같은 앱 키를 다른 곳에서도 쓰면 그 몫은 여기서 세지 못합니다.",
            }
