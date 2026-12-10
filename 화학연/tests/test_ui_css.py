import re

from krict_hub import ui


def test_korean_keep_all_beats_streamlit_default():
    # Streamlit의 p{word-break:break-word}가 단순 'p' 선택자보다 구체적이라
    # 한글이 어절 중간에서 끊겼다(라이브 모바일에서 발견). !important + .stApp 범위로 고정.
    assert re.search(r"\.stApp :is\([^)]*\bp\b[^)]*\)\{word-break:keep-all !important", ui.css())
