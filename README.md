# Unicup Company MCP server

유니컵컴퍼니와 대표 배경한이 이미 공개한 사실을 AI 앱에서 바로 물어볼 수 있는 서버입니다. 서비스와 값, 이력과 근거, 문의 방법을 원문 주소와 함께 답합니다. 읽기만 하고, 물어본 내용은 저장하지 않습니다.

Ask an AI app about Unicup Company, a South Korean software company, and its founder Kyounghan Bae. Every answer comes from public pages and carries a link. Read-only, free, no sign-in.

- Server: `https://ai.unicupcompany.com/mcp` (Streamable HTTP)
- Page: https://ai.unicupcompany.com/

## 연결 (Connect)

```json
{"mcpServers": {"unicup-company": {"type": "http", "url": "https://ai.unicupcompany.com/mcp"}}}
```

## 도구 (Tools)

| Tool | What it answers |
|---|---|
| `search` | Finds public pages, services, repositories and record items by words, in Korean or English |
| `fetch` | Returns the full text of one item with its original address |
| `list_services` | What the company offers, for whom, and the published price |
| `search_record` | Selections, publications, appointments, press and open-source work of the founder, each marked with its evidence |
| `contact` | Which channel to use and what to write. It sends nothing |

물어볼 만한 것: "유니컵컴퍼니 교육 영상은 얼마예요?", "배경한 대표가 심사위원을 한 적이 있나요?", "How do I contact the company about a Korea market brief?"

## 직접 돌리기 (Run it)

```bash
pip install -r requirements.txt pytest httpx
PUBLIC_BASE=http://localhost:8000 uvicorn app.server:app --port 8000
python -m pytest
```

`scripts/build_data.py` rebuilds the data from the text copies of https://unicupcompany.com.

틀린 내용을 찾으면 info@unicupcompany.com 으로 알려 주세요.
