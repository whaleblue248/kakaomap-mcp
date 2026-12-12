"""카카오로 나가는 HTTP 한 곳. 공식 API 는 무료량을 세고, 비공식 주소는 상한·간격을 지킨다.

나가는 곳은 셋뿐이다: dapi.kakao.com, apis-navi.kakaomobility.com, place.map.kakao.com.
응답은 저장하지 않는다(그 호출 안에서만 쓰고 버림). 오류 글에 키 값을 넣지 않는다.
"""
from __future__ import annotations

import logging

import httpx

from . import config
from .quota import Quota, QuotaExceeded
from .ratelimit import DetailLimiter

DAPI = "https://dapi.kakao.com"
NAVI = "https://apis-navi.kakaomobility.com"
PLACE = "https://place.map.kakao.com"
ALLOWED_HOSTS = {"dapi.kakao.com", "apis-navi.kakaomobility.com", "place.map.kakao.com"}
UA = "Mozilla/5.0 (compatible; kakaomap-mcp)"

# httpx 는 INFO 로 요청 주소(검색어·좌표 포함)를 남긴다. 사용자가 찾은 것이 로그에 쌓이지 않게 끈다.
logging.getLogger("httpx").setLevel(logging.WARNING)

DETAIL_OFF = ("상세·후기·사진·순위(비공식 place.map.kakao.com)가 꺼져 있습니다. "
              "켜려면 KAKAOMAP_ENABLE_PLACE_DETAIL=1 (판단과 책임은 설치한 사람에게 있음, README 경고 참고).")


class KakaoError(Exception):
    pass


class Client:
    def __init__(self, quota: Quota | None = None, limiter: DetailLimiter | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        self.quota = quota or Quota()
        self.limiter = limiter or DetailLimiter(self.quota)
        self._transport = transport
        self._http: httpx.AsyncClient | None = None

    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(transport=self._transport, timeout=15.0, follow_redirects=False,
                                           headers={"User-Agent": UA})
        return self._http

    async def aclose(self) -> None:
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    # ── 공식 API ──
    async def official(self, api: str, url: str, *, params=None, body=None, raw: bool = False):
        key = config.rest_api_key()
        if not key:
            raise KakaoError("카카오 REST API 키가 없습니다. KAKAO_REST_API_KEY(또는 KAKAO_REST_API_KEY_FILE)를 "
                             "설정하세요(README '카카오 키 받기').")
        if httpx.URL(url).host not in ALLOWED_HOSTS:
            raise KakaoError("허용하지 않은 주소입니다")
        self.quota.take(api)                       # 넘으면 QuotaExceeded, 카카오를 부르지 않는다
        headers = {"Authorization": f"KakaoAK {key}"}
        if body is not None:
            r = await self.http().post(url, json=body, headers=headers)
        else:
            r = await self.http().get(url, params=params, headers=headers)
        if r.status_code == 200:
            return r.content if raw else r.json()
        detail = _err_text(r)
        if r.status_code == 429 or _err_code(r) == -10:
            self.quota.block(api, f"카카오가 한도 초과를 알림(HTTP {r.status_code})")
            raise QuotaExceeded(f"{api}: 카카오가 한도 초과를 알렸습니다. 오늘은 멈춥니다.")
        if r.status_code in (401, 403):
            raise KakaoError(f"카카오가 키를 거절했습니다(HTTP {r.status_code}: {detail}). 앱에서 '카카오맵 사용 설정'이 "
                             "켜져 있는지, 호출 허용 IP 에 이 서버가 들어 있는지 보세요.")
        raise KakaoError(f"카카오 API 오류(HTTP {r.status_code}): {detail}")

    # ── 비공식 주소(뒤쪽 데이터) ──
    async def place(self, path: str, params=None):
        if not config.detail_enabled():
            raise KakaoError(DETAIL_OFF)
        async with self.limiter.slot():
            r = await self.http().get(PLACE + path, params=params, headers={"Accept": "application/json"})
        if r.status_code == 204:
            return None
        if r.status_code == 403:
            self.limiter.trip("카카오가 403 으로 막음")
            raise KakaoError("카카오가 상세·후기 요청을 막았습니다(403). 오늘은 상세·후기를 끕니다. "
                             "계속 막히면 KAKAOMAP_ENABLE_PLACE_DETAIL=0 으로 끄세요.")
        if r.status_code != 200:
            raise KakaoError(f"장소 데이터 오류(HTTP {r.status_code})")
        return r.json()


def _err_text(r: httpx.Response) -> str:
    try:
        j = r.json()
    except ValueError:
        return r.text[:200]
    if isinstance(j, dict):
        code = j.get("code", j.get("errorType", ""))
        msg = j.get("msg", j.get("message", ""))
        return f"{code} {msg}".strip()[:300]
    return str(j)[:200]


def _err_code(r: httpx.Response):
    try:
        j = r.json()
    except ValueError:
        return None
    return j.get("code") if isinstance(j, dict) else None
