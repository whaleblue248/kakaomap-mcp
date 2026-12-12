"""환경 변수 읽기. 키 값은 어디에도 찍지 않는다(있는지만 말한다)."""
from __future__ import annotations

import os
from pathlib import Path

# 비공식 주소(place.map.kakao.com) 상한: 기본값과 넘을 수 없는 벽
DETAIL_DAILY_DEFAULT, DETAIL_DAILY_MAX = 500, 1000
DETAIL_CONC_DEFAULT, DETAIL_CONC_MAX = 2, 3
DETAIL_INTERVAL_DEFAULT, DETAIL_INTERVAL_MIN = 0.5, 0.3
QUOTA_RATIO_MAX = 0.95


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _secret(name: str) -> str:
    """NAME 이나 NAME_FILE(파일 경로)에서 읽는다. 없으면 빈 문자열."""
    v = _env(name)
    if v:
        return v
    f = _env(name + "_FILE")
    if f:
        try:
            return Path(f).read_text(encoding="utf-8").strip()
        except OSError:
            return ""
    return ""


def rest_api_key() -> str:
    return _secret("KAKAO_REST_API_KEY")


def http_bearer() -> str:
    return _secret("KAKAOMAP_HTTP_BEARER")


def detail_enabled() -> bool:
    return _env("KAKAOMAP_ENABLE_PLACE_DETAIL").lower() not in ("0", "false", "no", "off")


def _num(name: str, default: float, lo: float, hi: float) -> float:
    try:
        v = float(_env(name)) if _env(name) else default
    except ValueError:
        v = default
    return min(max(v, lo), hi)


def detail_daily_limit() -> int:
    return int(_num("KAKAOMAP_DETAIL_DAILY_LIMIT", DETAIL_DAILY_DEFAULT, 0, DETAIL_DAILY_MAX))


def detail_concurrency() -> int:
    return int(_num("KAKAOMAP_DETAIL_CONCURRENCY", DETAIL_CONC_DEFAULT, 1, DETAIL_CONC_MAX))


def detail_interval() -> float:
    return _num("KAKAOMAP_DETAIL_INTERVAL", DETAIL_INTERVAL_DEFAULT, DETAIL_INTERVAL_MIN, 60)


def quota_ratio() -> float:
    # 낮추기만 된다: 무료량보다 높여 유료로 넘어가는 설정은 없다
    return _num("KAKAOMAP_QUOTA_RATIO", QUOTA_RATIO_MAX, 0.0, QUOTA_RATIO_MAX)


def quota_state_file() -> Path:
    f = _env("KAKAOMAP_QUOTA_STATE_FILE")
    if f:
        return Path(f)
    base = Path(_env("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return base / "kakaomap-mcp" / "quota.json"
