"""작은 자료(수십 쪽)에서 한국어와 영어로 찾기. 한국어는 두 글자씩 끊어 조사와 띄어쓰기 차이를 넘는다."""
from __future__ import annotations
import math
import re
from collections import Counter

_WORD = re.compile(r"[a-z0-9]+|[가-힣]+")
_STOP = {"the", "a", "an", "of", "for", "and", "to", "in", "is", "what", "who", "how", "do", "does", "i", "me", "with", "on", "by", "are", "it", "or", "about"}


def tokens(text: str) -> list[str]:
    out: list[str] = []
    for w in _WORD.findall(text.lower()):
        if "가" <= w[0] <= "힣":
            out += [w[i:i + 2] for i in range(len(w) - 1)] or [w]
        elif w not in _STOP:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


class Index:
    def __init__(self, docs: list[tuple[str, str]]):
        """docs: (제목처럼 무겁게 볼 글, 본문)"""
        self.docs = [Counter(tokens(b)) + Counter({t: 4 * n for t, n in Counter(tokens(h)).items()}) for h, b in docs]
        self.size = [sum(d.values()) or 1 for d in self.docs]
        self.mean = sum(self.size) / max(1, len(self.size))
        self.df = Counter(t for d in self.docs for t in d)

    def search(self, query: str, limit: int) -> list[int]:
        """찾은 순서. 물은 낱말의 3분의 1도 맞지 않는 것은 버린다."""
        q = list(dict.fromkeys(tokens(query)))
        n, scored = len(self.docs), []
        for i, d in enumerate(self.docs):
            hit = [t for t in q if d[t]]
            if not hit or len(hit) * 3 < len(q):
                continue
            s = sum(math.log(1 + (n - self.df[t] + .5) / (self.df[t] + .5)) * d[t] * 2.2 / (d[t] + 1.2 * (.25 + .75 * self.size[i] / self.mean)) for t in hit)
            scored.append((-s, i))
        return [i for _, i in sorted(scored)[:limit]]


def snippet(text: str, query: str, width: int = 240) -> str:
    flat = re.sub(r"\s+", " ", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", re.sub(r"[#*|`]|---", " ", text))).strip()
    marks = [flat.lower().find(w) for w in _WORD.findall(query.lower()) if w not in _STOP]
    at = min((m for m in marks if m >= 0), default=0)
    start = max(0, at - 60)
    cut = flat[start:start + width]
    return ("…" if start else "") + cut + ("…" if start + width < len(flat) else "")
