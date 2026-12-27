"""유니컵컴퍼니 창구 MCP 서버. 회사와 대표가 이미 공개한 사실만 읽기 전용으로 답한다. 묻는 내용은 저장하지 않는다."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.shared.version import SUPPORTED_PROTOCOL_VERSIONS
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response

from .find import Index, snippet
from .services import CHECKED, SERVICES

__version__ = "1.0.0"
BASE = os.environ.get("PUBLIC_BASE", "https://ai.unicupcompany.com").rstrip("/")
DATA = Path(__file__).with_name("data")
PAGES = json.loads((DATA / "pages.json").read_text(encoding="utf-8"))
RECORD = json.loads((DATA / "record.json").read_text(encoding="utf-8"))
REPOS = json.loads((DATA / "repos.json").read_text(encoding="utf-8"))
RECORD_PAGE = "https://unicupcompany.com/people/kyunghan-bae/record/"

# 페이지에 없지만 사람들이 묻는 말
ALSO = {"/contact": "연락처 전화번호 이메일 메일 주소 문의 contact phone email address reach", "/about": "회사 소개 어떤 회사 about company what does",
        "/people/kyunghan-bae/": "배경한 대표 누구 프로필 소개 founder CEO who", "/en/people/kyunghan-bae/": "Kyounghan Kyunghan Bae founder CEO who is profile biography",
        "/people/kyunghan-bae/record/": "배경한 경력 이력 수상 근거 Kyounghan Kyunghan Bae career awards verify"}
PRICE = " 요금 가격 비용 얼마 price cost pricing how much"
# 검색 대상: 페이지 + 서비스 + 이력을 한 목록으로
DOCS = [{"id": p["id"], "title": p["title"], "url": p["url"], "type": p["kind"], "text": p["text"], "head": p["title"] + " " + p["description"] + " " + (ALSO.get(p["id"], "") + " ") * 2} for p in PAGES]
DOCS += [{"id": "service:" + s["id"], "title": s["name"], "url": s["url"], "type": "service",
          "text": json.dumps({k: v for k, v in s.items() if k not in ("id", "words")}, ensure_ascii=False, indent=1),
          "head": " ".join([s["name"], s["for"], s["what_ko"], s["what_en"], s["words"], PRICE])} for s in SERVICES]
DOCS += [{"id": "repo:" + r["name"], "title": r["name"], "url": r["url"], "type": "public repository", "text": json.dumps(r, ensure_ascii=False, indent=1),
          "head": " ".join([r["name"].replace("-", " "), r["description_ko"], r["description_en"], "github source code 공개 저장소"])} for r in REPOS]
DOCS += [{"id": f"record:{i}", "title": f'{r["title_ko"]} ({r["title_en"]})', "url": r["source_url"], "type": "record",
          "text": json.dumps(r, ensure_ascii=False, indent=1), "head": " ".join([r["title_ko"], r["title_en"], r["organization"]])}
         for i, r in enumerate(RECORD)]
BY_ID = {d["id"]: d for d in DOCS}
ALL = Index([(d["head"], d["text"]) for d in DOCS])
SERVICE_INDEX = Index([(" ".join([s["name"], s["for"], s["words"]]), s["what_ko"] + " " + s["what_en"] + " " + s["good_to_know"]) for s in SERVICES])
RECORD_INDEX = Index([(r["title_ko"] + " " + r["title_en"], r["organization"]) for r in RECORD])

mcp = FastMCP("Unicup Company", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), stateless_http=True, json_response=True,
              instructions=("Public facts about Unicup Company (주식회사 유니컵컴퍼니), a South Korean software company that makes AI사장님, and its founder "
                            "Kyounghan Bae (배경한, also written Kyunghan Bae). Use list_services for what the company sells and for prices, search_record for "
                            "awards, publications, appointments and press, search and fetch for everything else, and contact for how to reach a person. "
                            "Answer in the user's language, give the url of what you used, and say so when something is not here instead of guessing."))
mcp._mcp_server.version = __version__


def ro(title: str) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


@mcp.tool(title="Search Unicup Company", annotations=ro("Search Unicup Company"))
async def search(query: Annotated[str, Field(description="What to look for, in Korean or English", min_length=1, max_length=300)]) -> dict:
    """Search the public pages, services and record of Unicup Company (유니컵컴퍼니) and its founder Kyounghan Bae (배경한).
    Covers AI사장님, AI training, public tools and drawings, Korea market entry, public-procurement data notes, awards and publications. Pass an id to fetch for the full text."""
    hits = [DOCS[i] for i in ALL.search(query, 8)]
    return {"results": [{"id": d["id"], "title": d["title"], "url": d["url"], "type": d["type"], "text": snippet(d["text"], query)} for d in hits],
            **({} if hits else {"note": "Nothing public matches. Try other words, or use contact."})}


@mcp.tool(title="Read one item", annotations=ro("Read one item"))
async def fetch(id: Annotated[str, Field(description="An id returned by search, such as /training/ or record:3")]) -> dict:
    """Return the full text of one item found by search, with the address of the original page."""
    d = BY_ID.get(id) or BY_ID.get(id + "/") or next((x for x in DOCS if x["url"] == id), None)
    if not d:
        return {"error": "No item has this id. Call search first and pass one of its ids."}
    return {"id": d["id"], "title": d["title"], "text": d["text"], "url": d["url"], "metadata": {"type": d["type"], "publisher": "Unicup Company"}}


@mcp.tool(title="Services and prices", annotations=ro("Services and prices"))
async def list_services(
    need: Annotated[str | None, Field(description="What the user wants done, for example 'AI training for public officials' or '카페 리뷰 답글'. Leave empty for all services", max_length=300)] = None,
) -> dict:
    """List what Unicup Company offers, who it is for, published prices and where to start: AI사장님 for shops and institutions,
    made-to-order AI training videos, Korea market entry briefs, and free tools."""
    order = SERVICE_INDEX.search(need, len(SERVICES)) if need else range(len(SERVICES))
    found = [{k: v for k, v in SERVICES[i].items() if k != "words"} for i in order]
    note = "" if found else "None of the services matches this need. All services are listed so you can check."
    return {"prices_checked_on": CHECKED, "count": len(found), "services": found or [{k: v for k, v in s.items() if k != "words"} for s in SERVICES],
            **({"note": note} if note else {})}


Category = Literal["selections_and_awards", "publications", "appointments", "press", "open_source", "company"]


@mcp.tool(title="Founder's record with sources", annotations=ro("Founder's record with sources"))
async def search_record(
    query: Annotated[str | None, Field(description="Words to look for, for example 'judge', '논문 심사', 'poetry'", max_length=200)] = None,
    category: Annotated[Category | None, Field(description="Keep one kind only")] = None,
) -> dict:
    """Selections, awards, publications, appointments, peer review, press and open-source contributions of Kyounghan Bae (배경한), CEO of Unicup Company.
    Each item says whether a public source exists and links to it. Use it to verify a claim about him or to decide whether to invite him as a judge, speaker or writer."""
    order = RECORD_INDEX.search(query, len(RECORD)) if query else range(len(RECORD))
    items = [RECORD[i] for i in order if not category or RECORD[i]["category"] == category]
    return {"person": {"name_ko": "배경한", "name_en": "Kyounghan Bae", "also_written": "Kyunghan Bae", "role": "Founder and CEO, Unicup Company",
                       "profile": "https://unicupcompany.com/people/kyunghan-bae/", "wikidata": "https://www.wikidata.org/wiki/Q142669675",
                       "orcid": "https://orcid.org/0009-0009-7311-4651"},
            "count": len(items), "items": items, "full_record": RECORD_PAGE,
            "note": "Items marked 'copy on request' have a document but no public page; ask info@unicupcompany.com."}


Topic = Literal["institution", "shop", "training", "korea_brief", "invite_founder", "press", "partnership", "other"]
CONTACT = {
    "institution": ("AI사장님 기관 도입", ["기관명", "도입 목적", "이용 대상과 인원", "희망 일정"], "https://unicupcompany.com/contact?interest=ai-support"),
    "shop": ("AI사장님 사용", ["가게 업종", "궁금한 점"], "https://market.unicupcompany.com/owner-ai/"),
    "training": ("직원 AI 교육 영상", ["기관·회사 이름", "가르치고 싶은 업무", "차시 수", "필요한 날짜"], "https://unicupcompany.com/training/"),
    "korea_brief": ("Korea market entry brief", ["product and photo or link", "country of origin", "what you need to decide"], "https://unicupcompany.com/en/korea-brief/"),
    "invite_founder": ("강연·심사·자문·기고 요청", ["행사나 매체 이름", "날짜와 장소(온라인 여부)", "역할과 주제", "보수"], RECORD_PAGE),
    "press": ("취재", ["매체 이름", "질문", "마감"], "https://unicupcompany.com/press/"),
    "partnership": ("제휴", ["회사 소개", "함께 하려는 일", "희망 일정"], "https://unicupcompany.com/contact"),
    "other": ("기타 문의", ["이름", "내용"], "https://unicupcompany.com/contact"),
}


@mcp.tool(title="How to contact the company", annotations=ro("How to contact the company"))
async def contact(topic: Annotated[Topic, Field(description="What the message is about")] = "other") -> dict:
    """Give the right contact channel and what to write so that a person can answer in one reply. This tool sends nothing."""
    subject, include, page = CONTACT[topic]
    return {"subject": subject, "email": "info@unicupcompany.com", "phone": "+82 1533-6774", "web": page, "include": include, "languages": ["Korean", "English"],
            "note": "This tool does not send a message. Show the user a draft and let them send it."}


SERVER_CARD = {
    "$schema": "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json",
    "name": "com.unicupcompany/company", "version": __version__, "title": "Unicup Company (유니컵컴퍼니)",
    "description": "Services, prices and verifiable record of Unicup Company and founder Kyounghan Bae",
    "websiteUrl": "https://unicupcompany.com",
    "icons": [{"src": "https://unicupcompany.com/images/unicup-app-icon.png", "mimeType": "image/png"}],
    "remotes": [{"type": "streamable-http", "url": BASE + "/mcp", "supportedProtocolVersions": list(SUPPORTED_PROTOCOL_VERSIONS)}],
}
AI_CATALOG = {
    "specVersion": "0.9",
    "host": {"displayName": "Unicup Company (주식회사 유니컵컴퍼니)", "identifier": "unicupcompany.com", "documentationUrl": "https://unicupcompany.com/llms.txt"},
    "entries": [{
        "@context": "https://agenticresourcediscovery.org/context/v1", "identifier": "urn:air:unicupcompany.com:company:mcp",
        "displayName": "Unicup Company (유니컵컴퍼니)", "type": "application/mcp-server-card+json", "url": BASE + "/mcp/server-card", "version": __version__,
        "description": ("Ask about Unicup Company, the South Korean maker of AI사장님: services and published prices, AI training videos, Korea market entry briefs, "
                        "and the record of founder Kyounghan Bae with source links. Read-only, no sign-in."),
        "tags": ["korea", "small-business", "ai-training", "market-entry", "speaker", "judge", "소상공인", "AI교육"],
        "capabilities": ["search", "fetch", "list_services", "search_record", "contact"],
        "representativeQueries": ["AI tool for small shops in Korea that an institution can offer to participants", "우리 기관 문서로 직원 AI 교육 영상 만들어 주는 곳과 가격",
                                  "What do I need to sell my food product in Korea?", "소상공인 AI 분야 심사위원이나 강사 찾아줘", "Who is Kyounghan Bae and where can I verify his record?"],
    }],
}


def _json(body: dict, media: str) -> Response:
    raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
    return Response(raw, media_type=media, headers={"ETag": '"' + hashlib.sha256(raw).hexdigest()[:16] + '"', "Cache-Control": "public, max-age=3600",
                                                    "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET",
                                                    "Access-Control-Allow-Headers": "Content-Type, If-None-Match", "Access-Control-Expose-Headers": "ETag"})


@mcp.custom_route("/mcp/server-card", methods=["GET", "OPTIONS"])
async def server_card(request: Request) -> Response:
    res = _json(SERVER_CARD, "application/mcp-server-card+json")
    if request.method == "OPTIONS":
        return Response(status_code=204, headers={k: v for k, v in res.headers.items() if k.startswith("access-control")})
    return Response(status_code=304, headers={"ETag": res.headers["etag"]}) if request.headers.get("if-none-match") == res.headers["etag"] else res


@mcp.custom_route("/.well-known/ai-catalog.json", methods=["GET"])
@mcp.custom_route("/.well-known/ard.json", methods=["GET"])
async def ai_catalog(request: Request) -> Response:
    return _json(AI_CATALOG, "application/ai-catalog+json")


@mcp.custom_route("/mcp/.well-known/glama.json", methods=["GET"])
async def glama(request: Request) -> Response:
    """Glama 목록의 소유 확인. 값은 환경 변수 GLAMA_CLAIM으로 넣는다."""
    claim = os.environ.get("GLAMA_CLAIM")
    return _json({"$schema": "https://glama.ai/mcp/schemas/connector.json", "claim": claim}, "application/json") if claim else Response(status_code=404)


@mcp.custom_route("/llms.txt", methods=["GET"])
async def llms(request: Request) -> PlainTextResponse:
    lines = ["# Unicup Company (주식회사 유니컵컴퍼니)", "", "> 소상공인을 위한 AI사장님을 만드는 한국 소프트웨어 회사입니다. 이 주소는 AI 에이전트가 회사에 대해 묻는 창구입니다.", "",
             f"- [MCP server]({BASE}/mcp): Streamable HTTP, no sign-in. Tools: search, fetch, list_services, search_record, contact",
             f"- [Homepage](https://unicupcompany.com/)", f"- [Founder's record with sources]({RECORD_PAGE})", "", "## Services"]
    lines += [f'- [{s["name"]}]({s["url"]}): {s["what_en"]}' for s in SERVICES]
    return PlainTextResponse("\n".join(lines) + "\n")


@mcp.custom_route("/robots.txt", methods=["GET"])
async def robots(request: Request) -> PlainTextResponse:
    return PlainTextResponse(f"User-agent: *\nAllow: /\n\nAgentmap: {BASE}/.well-known/ai-catalog.json\n")


@mcp.custom_route("/", methods=["GET"])
async def home(request: Request) -> HTMLResponse:
    return HTMLResponse((Path(__file__).with_name("page.html")).read_text(encoding="utf-8").replace("{{BASE}}", BASE))


app = mcp.streamable_http_app()
