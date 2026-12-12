import json

from conftest import fx

from kakaomap_mcp import detail


def test_food_sections():
    p = fx("place_panel3_food.json")
    out = detail.build(p, "8025375")
    assert list(out)[:2] == ["id", "rating"]                     # 별점이 맨 앞
    assert out["rating"]["rating"] == 4.1 and out["rating"]["review_count"] == 1731
    assert out["rating"]["blog_review_count"] == 1634 and out["rating"]["strengths"]
    assert out["hours"]["now"] and out["hours"]["week"]
    assert out["menu"]["items"][0]["price"]
    assert out["facilities"]["details"]
    assert out["basic"]["zip"] == "04546" and out["basic"]["place_url"].endswith("8025375")
    assert out["find_way"]["station"]
    assert out["ai_summary"]["notice"].startswith("카카오 AI")
    assert out["rank_awards"]["menu_rank"]["name"]
    assert out["themes"][0]["places"][0]["rating"]
    assert "medical" not in out and "benefits" not in out


def test_hospital_tour_cafe():
    h = detail.build(fx("place_panel3_hosp.json"), "900000777")
    assert h["medical"]["hira"]["doctors"]["total"] and h["medical"]["emergency"]["available"] is True
    assert h["entrances"][0]["type"] and h["events"][0]["source"]
    t = detail.build(fx("place_panel3_tour.json"), "18619553")
    assert t["all_hours"]["periods"][0]["title"] and t["all_hours"]["regular_off"]
    assert any(d["title"] == "입장 정보" for d in t["facilities"]["details"])
    c = detail.build(fx("place_panel3_cafe.json"), "35026031")
    assert c["benefits"][0]["text"] and c["connects"] == ["BENEFIT"] and c["basic"]["payments"]
    assert c["links"]["homepages"]


def test_allowlist_no_author_or_review_text():
    for name in ("food", "hosp", "tour", "cafe"):
        s = json.dumps(detail.build(fx(f"place_panel3_{name}.json"), "1"), ensure_ascii=False)
        for bad in ("FAKE_NICK", "FAKE_USER_ID", "FAKE_PROFILE", "FAKE_LIKER", "FAKE_BLOGGER", "가짜 글"):
            assert bad not in s, (name, bad)


def test_sections_filter():
    out = detail.build(fx("place_panel3_food.json"), "1", ["hours", "nope"])
    assert set(out) == {"id", "hours"}
