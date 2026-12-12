import json

from kakaomap_mcp import daum_search


def test_blog_hides_blogname(client, run):
    r = run(daum_search.search(client, "냉면"))
    s = json.dumps(r, ensure_ascii=False)
    assert "FAKE_BLOGNAME" not in s and "blogname" not in s
    assert r["results"][0]["title"] == "가짜 냉면 후기" and r["results"][0]["summary"] == '맛있는 "냉면"'


def test_vclip_hides_uploader(client, run):
    s = json.dumps(run(daum_search.search(client, "냉면", source="vclip")), ensure_ascii=False)
    assert "FAKE_UPLOADER" not in s and "author" not in s


def test_place_query(client, fake, run):
    r = run(daum_search.search(client, None, source="cafe", place_id="8025375", sort="recency"))
    assert r["query"].endswith("주교동") and r["results"][0]["cafe"]
    assert fake.calls[-1].url.params["sort"] == "recency"
