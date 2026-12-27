"""홈페이지 글 사본(.md)에서 창구에 담을 자료를 만든다. 사용: python scripts/build_data.py <홈페이지>/dist/public
회사가 이미 공개한 페이지만 담는다. 사본을 만들지 않은 쪽(협업 사례, 보도자료)은 여기에도 들어오지 않는다."""
import json, re, sys
from pathlib import Path

SITE = "https://unicupcompany.com"
KIND = [("/services/", "service"), ("/grants/", "service"), ("/training/", "service"), ("/survey/", "service"), ("/en/korea-brief/", "service"),
        ("/people/", "person"), ("/en/people/", "person"), ("/media/", "press"), ("/en/media/", "press"), ("/en/news/", "news"),
        ("/insights/", "article"), ("/en/insights/", "article")]
CATEGORY = {"선정·수상": "selections_and_awards", "책·글·논문": "publications", "위촉·심사": "appointments", "보도·인터뷰": "press", "공개 코드 기여": "open_source", "회사": "company"}


def front(text):
    head, body = text.split("\n---\n", 1)
    meta = dict(re.findall(r"^(title|url|description): (.*)$", head, re.M))
    return json.loads(meta["title"]), meta["url"], json.loads(meta["description"]), body.strip()


def record(body):
    items, category = [], None
    for line in body.splitlines():
        if line.startswith("## "):
            category = next((v for k, v in CATEGORY.items() if line[3:].startswith(k)), None)
        elif category and line.startswith("| ") and "---" not in line:
            when, what, where, proof = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:5]]
            if not what:
                continue
            ko, en = re.match(r"\*\*(.+?)\*\*\s*(.*)", what).groups()
            link = re.search(r"\]\((https?://.+)\)$", proof)
            items.append({"category": category, "date": when, "title_ko": ko, "title_en": en, "organization": where,
                          "evidence": "public source" if link else "copy on request", "source_url": link[1] if link else f"{SITE}/people/kyunghan-bae/record/"})
    return items


def main(dist):
    pages = []
    for f in sorted(Path(dist).rglob("*.md")):
        title, url, description, body = front(f.read_text(encoding="utf-8"))
        path = url.removeprefix(SITE)
        # 옛 커피 매장 시절 보도와 곧 끝나는 행사는 에이전트가 지금 이야기로 오해할 수 있어 뺀다. 보도 이력은 이력 목록에 있다.
        if re.match(r"/(en/)?media/|/events/", path):
            continue
        pages.append({"id": path, "title": title, "url": url, "kind": next((k for p, k in KIND if path.startswith(p)), "company"),
                      "lang": "en" if path.startswith("/en/") else "ko", "description": description, "text": body})
        if path == "/people/kyunghan-bae/record/":
            rec = record(body)
    out = Path(__file__).resolve().parents[1] / "app" / "data"
    out.joinpath("pages.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding="utf-8")
    out.joinpath("record.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(pages), "pages", len(rec), "records")


main(sys.argv[1])
