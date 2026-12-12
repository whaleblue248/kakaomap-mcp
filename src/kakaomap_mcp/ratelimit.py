"""비공식 주소(place.map.kakao.com) 호출 조절: 하루 상한·동시 수·호출 사이 간격·403 차단기."""
from __future__ import annotations

import asyncio
import contextlib
import time

from . import config
from .quota import Quota


class DetailLimiter:
    def __init__(self, quota: Quota, *, daily: int | None = None, concurrency: int | None = None,
                 interval: float | None = None):
        self.quota = quota
        self.daily = config.detail_daily_limit() if daily is None else daily
        self.interval = config.detail_interval() if interval is None else interval
        self._sem = asyncio.Semaphore(config.detail_concurrency() if concurrency is None else concurrency)
        self._gap = asyncio.Lock()
        self._last = 0.0

    def remaining(self) -> int:
        return self.quota.detail_remaining(self.daily)

    @contextlib.asynccontextmanager
    async def slot(self):
        self.quota.detail_take(self.daily)      # 넘으면 QuotaExceeded
        async with self._sem:
            async with self._gap:
                wait = self._last + self.interval - time.monotonic()
                if wait > 0:
                    await asyncio.sleep(wait)
                self._last = time.monotonic()
            yield

    def trip(self, reason: str) -> None:
        self.quota.detail_block(reason)
