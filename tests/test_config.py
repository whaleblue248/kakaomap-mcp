import logging

import pytest

from kakaomap_mcp import config, local_api, server
from kakaomap_mcp.client import KakaoError

from conftest import FAKE_KEY


def test_public_defaults(env):
    assert config.detail_enabled() is True
    assert config.detail_daily_limit() == 500
    assert config.detail_concurrency() == 2
    assert config.detail_interval() == 0.5
    assert config.quota_ratio() == 0.95


def test_limits_capped(env, monkeypatch):
    monkeypatch.setenv("KAKAOMAP_DETAIL_DAILY_LIMIT", "100000")
    monkeypatch.setenv("KAKAOMAP_DETAIL_CONCURRENCY", "50")
    monkeypatch.setenv("KAKAOMAP_DETAIL_INTERVAL", "0")
    assert config.detail_daily_limit() == 1000
    assert config.detail_concurrency() == 3
    assert config.detail_interval() == 0.3


def test_key_from_file(env, monkeypatch, tmp_path):
    monkeypatch.delenv("KAKAO_REST_API_KEY")
    f = tmp_path / "k"
    f.write_text(FAKE_KEY + "\n")
    monkeypatch.setenv("KAKAO_REST_API_KEY_FILE", str(f))
    assert config.rest_api_key() == FAKE_KEY


def test_key_never_in_errors_or_status(client, fake, run, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    fake.override["/v2/local/search/keyword.json"] = (401, {"code": -401, "msg": "invalid key"})
    with pytest.raises(KakaoError) as e:
        run(local_api.keyword(client, "냉면"))
    assert FAKE_KEY not in str(e.value)
    monkeypatch.setattr(server, "_client", client)
    st = run(server.server.call_tool("status", {}))
    assert FAKE_KEY not in str(st)
    assert FAKE_KEY not in caplog.text


def test_no_key_message(env, monkeypatch, client, run):
    monkeypatch.delenv("KAKAO_REST_API_KEY")
    with pytest.raises(KakaoError, match="KAKAO_REST_API_KEY"):
        run(local_api.keyword(client, "냉면"))


def test_only_quota_file_is_written():
    """응답을 저장하지 않는다: 디스크에 쓰는 코드는 사용량 상태 파일(quota.py) 하나뿐."""
    import re
    from pathlib import Path
    src = Path(config.__file__).parent
    writers = {p.name for p in src.glob("*.py")
               if re.search(r"write_text|write_bytes|open\([^)]*['\"][wa]", p.read_text(encoding="utf-8"))}
    assert writers == {"quota.py"}


def test_httpx_request_urls_not_logged():
    import logging
    from kakaomap_mcp import client  # noqa: F401
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
