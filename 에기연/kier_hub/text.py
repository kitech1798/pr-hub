"""텍스트 정규화 — 수집기와 검색이 같은 규칙을 쓰도록 한 곳에 둔다."""
from __future__ import annotations

import html
import re
import unicodedata

_WS = re.compile(r"\s+")
_TAGS = re.compile(r"<[^>]+>")


def clean_text(s: str | None) -> str:
    """HTML 엔티티·태그·NBSP·연속 공백 제거."""
    if not s:
        return ""
    s = html.unescape(_TAGS.sub(" ", s)).replace("\xa0", " ")
    return _WS.sub(" ", s).strip()


def norm(s: str | None) -> str:
    """검색 비교용: NFKC + 소문자 + 공백·가운뎃점·따옴표 제거.

    '에너지 연'·'에너지연', 'CO₂'·'CO2' 같은 표기 차이로 검색이 빗나가지 않게 한다.
    """
    s = unicodedata.normalize("NFKC", clean_text(s)).lower()
    return re.sub(r"[\s·‧∙'\"‘’“”]", "", s)
