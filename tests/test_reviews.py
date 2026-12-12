import json

import pytest

from kakaomap_mcp import photos, reviews

BAD = ("FAKE_NICK", "FAKE_USER_ID", "FAKE_PROFILE", "FAKE_LIKER", "FAKE_BLOGGER", "FAKE_BADGE", "nickname",
       "map_user_id", "profile")


def test_kakaomap_reviews_no_author(client, run):
    r = run(reviews.kakaomap(client, "8025375", order="latest"))
    s = json.dumps(r, ensure_ascii=False)
    for bad in BAD:
        assert bad not in s
    assert r["summary"]["rating"] == 4.1 and r["summary"]["strengths"][0]["name"]
    assert r["reviews"][0]["text"].startswith("가짜 글") and r["reviews"][0]["rating"]
    assert r["summary"]["rating_distribution_of_read"]["based_on"] == len(r["reviews"])
    assert r["next_cursor"] == str(r["reviews"][-1]["review_id"])


def test_paging_passes_cursor(client, fake, run):
    run(reviews.kakaomap(client, "8025375", pages=2))
    reqs = [c for c in fake.calls if "/places/tab/reviews/kakaomap/" in c.url.path]
    assert len(reqs) == 2
    assert "previous_last_review_id" not in reqs[0].url.params
    assert reqs[1].url.params["previous_last_review_id"]
    assert reqs[0].url.params["order"] == "RECOMMENDED"
    n = len(fake.calls)
    run(reviews.kakaomap(client, "8025375", cursor="123"))       # 다음 쪽부터는 머리(meta)를 다시 안 부름
    assert [c.url.path for c in fake.calls[n:]] == ["/places/tab/reviews/kakaomap/8025375"]
    with pytest.raises(ValueError):
        run(reviews.kakaomap(client, "1", order="rating"))


def test_blog_reviews_no_blogger(client, run):
    r = run(reviews.blog(client, "8025375", cursor="2"))
    s = json.dumps(r, ensure_ascii=False)
    assert "FAKE_BLOGGER" not in s and "author" not in s
    assert r["reviews"][0]["link"] and r["page"] == 2 and r["blog_review_count"]


def test_photos_no_uploader(client, run):
    r = run(photos.photos(client, "8025375"))
    s = json.dumps(r, ensure_ascii=False)
    for bad in BAD:
        assert bad not in s
    assert r["counts"]["total"] and r["photos"][0]["url"] and r["next_cursor"] == "2"
    assert run(photos.photos(client, "8025375", type="FOOD"))["photos"] == []
