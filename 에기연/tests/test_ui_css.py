import re

from kier_hub import ui


def test_korean_keep_all_beats_streamlit_default():
    # Streamlit의 p{word-break:break-word}가 단순 'p' 선택자보다 구체적이라
    # 한글이 어절 중간에서 끊겼다(라이브 모바일에서 발견). !important + .stApp 범위로 고정.
    assert re.search(r"\.stApp :is\([^)]*\bp\b[^)]*\)\{word-break:keep-all !important", ui.css())


def test_header_labels_never_wrap_on_mobile():
    # KIER CI가 가로로 길어 390px에서 '홍보허브'·'SAMPLE'이 두 줄로 꺾였다(캡처로 발견) → 줄바꿈 금지 + 모바일 로고 축소
    c = ui.css()
    assert ".kh-top .name{white-space:nowrap" in c and ".kh-tag{white-space:nowrap" in c
    assert re.search(r"@media \(max-width:720px\)\{[^@]*\.kh-top img\{height:26px", c)
