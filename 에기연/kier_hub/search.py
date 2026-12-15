"""통합 검색 — 띄어쓰기·가운뎃점·대소문자 차이를 흡수한 AND 검색 + 제목 우선 정렬.

왜 단순 부분일치가 아닌가: '에너지 연'·'에너지연', 'CO₂'·'CO2'처럼 표기만 다른 글이 빠지는 일이
홍보 담당자가 가장 자주 겪는 검색 실패다. 비교 전에 양쪽을 같은 규칙(norm)으로 접는다.
복잡도: 질의 1회 = O(N·T·L) (N 글 수 ~1,500, T 검색어 수, L 글 길이) — 이 규모에선 색인 없이 충분.
"""
from __future__ import annotations

import html
import re

import pandas as pd

from .text import norm

_PHRASE = re.compile(r'"([^"]+)"|(\S+)')


def parse_query(q: str) -> list[str]:
    """'AI "탄소 중립"' → ['ai', '탄소중립']. 따옴표 구는 한 덩어리로."""
    terms = [norm(a or b) for a, b in _PHRASE.findall(q or "")]
    return list(dict.fromkeys(t for t in terms if t))


def score(title: str, text: str, terms: list[str]) -> int:
    """모든 검색어가 제목 또는 본문에 있어야 일치(AND). 제목 일치 3점, 본문 일치 1점. 불일치 0."""
    s = 0
    for t in terms:
        if t in title:
            s += 3
        elif t in text:
            s += 1
        else:
            return 0
    return s


def search(df: pd.DataFrame, q: str) -> pd.DataFrame:
    """검색어가 없으면 원본 그대로(복사 없이). 있으면 관련도↓ → 날짜↓."""
    terms = parse_query(q)
    if not terms or df.empty:
        return df
    sc = [score(a, b, terms) for a, b in zip(df["search_title"], df["search_text"], strict=True)]
    out = df.assign(_score=sc)
    out = out[out["_score"] > 0]
    return out.sort_values(["_score", "date"], ascending=[False, False]).drop(columns="_score")


def highlight(text: str, q: str) -> str:
    """HTML 이스케이프 후 검색어를 <mark>로. 표기 변형까지 잡진 않는다(보조 표시일 뿐)."""
    words = sorted({(a or b).strip() for a, b in _PHRASE.findall(q or "")} - {""}, key=len, reverse=True)
    if not words:
        return html.escape(text or "")
    # 원문을 한 번에 쪼갠 뒤 조각마다 이스케이프 — 이스케이프된 문자열에 치환하면 '&amp;'가 깨진다
    parts = re.split("(" + "|".join(map(re.escape, words)) + ")", text or "", flags=re.I)
    return "".join(f"<mark>{html.escape(p)}</mark>" if i % 2 else html.escape(p) for i, p in enumerate(parts))
