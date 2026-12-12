import pytest

from kakaomap_mcp import local_api


def test_keyword_same_name(client, run):
    r = run(local_api.keyword(client, "중구 냉면", x=127, y=37.5, radius=99999))
    assert r["same_name"]["keyword"] == "냉면"
    assert r["places"][0]["id"] == "8025375" and r["places"][0]["distance_m"] == 300
    assert r["places"][0]["x"] == pytest.approx(126.9987)


def test_category_code_by_name_and_check(client, fake, run):
    run(local_api.category(client, "카페", x=127, y=37.5))
    assert fake.calls[-1].url.params["category_group_code"] == "CE7"
    with pytest.raises(ValueError):
        run(local_api.category(client, "XX9", x=127, y=37.5))
    with pytest.raises(ValueError):
        run(local_api.category(client, "FD6"))


def test_parse_coord_both_orders():
    assert local_api.parse_coord("126.99,37.56") == (126.99, 37.56)
    assert local_api.parse_coord("37.56, 126.99") == (126.99, 37.56)
    assert local_api.parse_coord("서울역") is None


def test_place_id_forms():
    assert local_api.place_id_of("8025375") == "8025375"
    assert local_api.place_id_of("https://place.map.kakao.com/8025375") == "8025375"
    assert local_api.place_id_of("우래옥") is None


def test_resolve_point(client, fake, run):
    assert run(local_api.resolve_point(client, "37.5,127.0"))["x"] == 127.0
    p = run(local_api.resolve_point(client, "서울 중구 주교동 118-1"))
    assert p["y"] == pytest.approx(37.5682)
    p = run(local_api.resolve_point(client, "가짜 냉면집"))        # 주소가 아니면 키워드 검색
    assert p["id"] == "8025375"
    p = run(local_api.resolve_point(client, "18619553"))            # 장소 ID 는 상세에서 좌표
    assert p["id"] == "18619553" and p["x"] and "/places/panel3/18619553" in fake.paths()
    with pytest.raises(ValueError):
        run(local_api.resolve_point(client, "없는곳"))


def test_address_fields(client, run):
    d = run(local_api.address(client, "서울 중구 주교동 118-1"))[0]
    assert d["road"]["zone_no"] == "04546" and d["jibun"]["h_code"]
