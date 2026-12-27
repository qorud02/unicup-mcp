import asyncio
import json
import os
import re
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from app import server
from app.find import tokens

run = asyncio.run
CLIENT = TestClient(server.app)
EVERYTHING = json.dumps([server.DOCS, server.SERVICES, server.RECORD, server.SERVER_CARD, server.AI_CATALOG], ensure_ascii=False)


@pytest.mark.parametrize("query,expected", [
    ("직원 AI 교육 영상 가격", {"/training/", "service:training-video"}),
    ("AI training video for staff", {"/training/", "service:training-video"}),
    ("Korean label rules for food import", {"/en/korea-brief/", "service:korea-brief"}),
    ("정부 지원금 찾아주는 서비스", {"/services/jiwon-biseo", "service:jiwon-biseo", "/grants/"}),
    ("소상공인 AI 도구 기관 도입", {"/", "service:ai-sajangnim-institution", "/contact"}),
    ("한글 양식 채우기", {"service:hwpfill"}),
    ("입찰 가격보다 중요한 것", {"/insights/bid-137-replay/"}),
    ("유니컵컴퍼니 연락처", {"/contact"}),
    ("AI사장님 요금", {"service:ai-sajangnim-institution", "service:ai-sajangnim-shop"}),
    ("가게 경사로 도면", {"repo:shop-entrance-ramp-drawings"}),
    ("배경한 대표는 누구인가요", {"/people/kyunghan-bae/"}),
    ("Who is Kyounghan Bae", {"/en/people/kyunghan-bae/", "/people/kyunghan-bae/"}),
])
def test_search_finds_the_right_page_in_the_first_three(query, expected):
    ids = [r["id"] for r in run(server.search(query))["results"]]
    assert expected & set(ids[:3]), ids


def test_search_says_nothing_matches():
    out = run(server.search("quantum chromodynamics lattice"))
    assert out["results"] == [] and "note" in out


def test_every_search_result_can_be_fetched():
    for d in server.DOCS:
        got = run(server.fetch(d["id"]))
        assert got["text"] and got["url"].startswith("https://"), d["id"]
    assert "error" in run(server.fetch("/no-such-page"))


def test_record_counts_match_the_public_page():
    out = run(server.search_record())
    assert out["count"] == 41
    assert sum(r["evidence"] == "public source" for r in out["items"]) == 28
    assert {r["title_ko"] for r in run(server.search_record("judge"))["items"]} >= {"국제 심사위원", "i-AWARDS KOREA 평가위원"}
    assert all(r["category"] == "selections_and_awards" for r in run(server.search_record(category="selections_and_awards"))["items"])


def test_services_and_prices():
    first = run(server.list_services("공무원 대상 AI 교육"))["services"][0]
    assert first["id"] == "training-video" and first["prices"][0]["price"] == 990000
    assert run(server.list_services("카페 리뷰 답글"))["services"][0]["id"] == "ai-sajangnim-shop"
    none = run(server.list_services("rocket engine"))
    assert none["count"] == 0 and "note" in none and len(none["services"]) == len(server.SERVICES)


def test_contact_covers_every_topic_and_sends_nothing():
    for topic in server.CONTACT:
        out = run(server.contact(topic))
        assert out["email"] == "info@unicupcompany.com" and "does not send" in out["note"]


PRIVATE = Path(os.environ.get("PRIVATE_PATTERNS", Path(__file__).parents[1] / "private_patterns.txt"))


def test_private_details_never_appear():
    # The words that must stay out are private too, so they live in a file that is not in this repository.
    patterns = [r"\b010[- ]?\d{4}[- ]?\d{4}\b", r"\d{6}-[1-4]\d{6}"]
    patterns += [p for p in PRIVATE.read_text(encoding="utf-8").splitlines() if p] if PRIVATE.exists() else []
    for pattern in patterns:
        assert not re.search(pattern, EVERYTHING), "a private pattern matched"
    assert re.search(r"1533-6774", EVERYTHING)  # 검사가 글을 실제로 읽는지 확인


def test_card_and_catalog_match_the_server():
    card = CLIENT.get("/mcp/server-card")
    assert card.headers["content-type"].startswith("application/mcp-server-card+json")
    assert card.json()["version"] == server.mcp._mcp_server.version and len(card.json()["description"]) <= 100
    assert CLIENT.get("/mcp/server-card", headers={"if-none-match": card.headers["etag"]}).status_code == 304
    entry = CLIENT.get("/.well-known/ai-catalog.json").json()["entries"][0]
    assert sorted(entry["capabilities"]) == sorted(server.mcp._tool_manager._tools)
    assert all(t.annotations.readOnlyHint for t in server.mcp._tool_manager._tools.values())


def test_pages():
    for path in ("/", "/llms.txt", "/robots.txt"):
        r = CLIENT.get(path)
        assert r.status_code == 200 and "{{" not in r.text


def test_tokens_cross_korean_particles():
    assert "교육" in tokens("교육을") and "교육" in tokens("AI교육영상")
